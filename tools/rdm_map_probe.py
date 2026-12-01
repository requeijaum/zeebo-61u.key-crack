#!/usr/bin/env python3
"""Decode the `/RDM_DEV_MAP` EFS file captured from a console or a dump.

Why: notes §53 established that the port map persists as this file at the root
of the modem EFS2, that its in-image descriptor lives at 0x17567728 (name at
+4, 0x18 slots at +0x14, 24-name table at 0x17567744), and that the content
cannot be rebuilt from the dump until the EFS2 journal is decoded. The format
itself is still unknown: this tool does not pretend to know it, it lays out
every plausible reading side by side so one captured file settles the question.

Expected capture (see docs/pedido_captura_rdm_map.md, Teste 7):
    dumps/rdm_dev_map_a.bin   port map as shipped
    dumps/rdm_dev_map_b.bin   after SIO Configuration > Port Map > Diag
Then:  python3 tools/rdm_map_probe.py dumps/rdm_dev_map_a.bin dumps/rdm_dev_map_b.bin

With TWO files the tool also does the diff -- that is the part that answers the
question. A positive looks like:

    DIFF @0x000  00 -> 06   NULL DEV -> USB SER1

i.e. the changed byte is at the slot index of the service and its new value is
the device id of the new selection (6 = USB SER1, 1 = UART1 ...). Only then can
the file be written back deliberately.

Read-only; no console interaction.
"""
import argparse
import pathlib
import sys

# 0x17567744 in 1.1.2_AMSS.bin: 24 char* into the 0x143b... name block (§48c).
DEV_NAMES = [
    "NULL DEV", "UART1", "UART2", "UART3", "USB MDM", "USB MMC", "USB SER1",
    "BT NA", "SMEM DS", "LSM CSD", "USB SER2", "BT SPP", "USB NET WWAN",
    "APPS uP DATA", "APPS uP DATA1", "APPS uP DATA2", "APPS uP DATA3",
    "APPS uP DATA4", "APPS DATA11", "3RD PARTY OS", "APPS NMEA",
    "BREW EX DATA", "BREW EX NOTI", "MAXDEV",
]
MAXDEV = len(DEV_NAMES)          # 24
NSERVICES = 0x11                 # rdm_assign_port accepts service < 0x11 (§52c)


def name_of(v):
    return DEV_NAMES[v] if 0 <= v < MAXDEV else f"<{v}>"


def dump(data, width=16):
    if not data:
        print("  (arquivo vazio, nada a despejar)")
        return
    for off in range(0, len(data), width):
        chunk = data[off:off + width]
        asc = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        print(f"  {off:04x}  {chunk.hex(' '):<{width * 3 - 1}}  {asc}")


def as_array(data, size, label):
    """Print one reading of the file, compressing repeated values.

    Returns True only when the reading is plausible AND not trivially all-zero:
    a zero-filled file is a real capture result (the map was never written) and
    must not be reported as "ok".
    """
    if len(data) % size or len(data) < size:
        return False
    vals = [int.from_bytes(data[i:i + size], "little") for i in range(0, len(data), size)]
    if all(v == 0 for v in vals) and size > 1:
        return False          # u8[] already carries the all-zero message
    plausible = all(v < MAXDEV for v in vals)
    if not plausible:
        return False
    if all(v == 0 for v in vals):
        print(f"  .. {label}: {len(vals)} x 0 = todo NULL DEV (arquivo zerado)")
        return False
    # group consecutive equal values so a 384-byte file prints in a few lines
    runs = []
    start = 0
    for i in range(1, len(vals) + 1):
        if i == len(vals) or vals[i] != vals[start]:
            runs.append((start, i - 1, vals[start]))
            start = i
    parts = []
    for a, b, v in runs:
        tag = f"{a}" if a == b else f"{a}-{b}"
        parts.append(f"[{tag}]={v}:{name_of(v)}")
    print(f"  ok {label}: " + " ".join(parts))
    return True


def as_named_services(data):
    """If the file stores {service, device} pairs, print them by index."""
    n = len(data) // 2
    if not n:
        return
    pairs = [tuple(data[i:i + 2]) for i in range(0, len(data) - 1, 2)]
    if all(s < NSERVICES and d < MAXDEV for s, d in pairs) and any(d for _, d in pairs):
        print("  ok  leitura alternativa em pares (service, device):")
        for s, d in pairs:
            print(f"        service {s:2d} -> {name_of(d)}")


def decode(path):
    data = path.read_bytes()
    print(f"\n=== {path}  ({len(data)} bytes)")
    if not data:
        print("  ?? arquivo vazio (0 byte): nada a decodificar. Isso já é um resultado --")
        print("     significa que o mapa ainda não foi escrito neste console.")
        return
    if not any(data):
        print(f"  .. arquivo todo zerado ({len(data)} bytes de 0x00): todo serviço em NULL DEV.")
        print("     Também é resultado: mapa criado como zeros (porta fechada em todos).")
        return
    dump(data, width=16) if len(data) <= 128 else None
    found = False
    for size, label in ((1, "u8[]"), (2, "u16[]"), (4, "u32[]")):
        found |= as_array(data, size, label)
    # tolerate a header: retry from offsets 1..16
    if not found:
        for skip in range(1, min(17, len(data))):
            for size, label in ((1, "u8[]"), (2, "u16[]")):
                if as_array(data[skip:], size, f"{label} @+{skip}"):
                    found = True
                    break
            if found:
                break
    as_named_services(data)
    if not found:
        names = [n for n in DEV_NAMES if n.encode() in data]
        if names:
            print("  ok  contém nomes de device:", ", ".join(names))
        else:
            print("  ?? nenhum layout reconhecido -- hexdump acima, arquivo preservado")


def diff(path_a, path_b):
    a = pathlib.Path(path_a).read_bytes()
    b = pathlib.Path(path_b).read_bytes()
    print(f"\n=== DIFF {path_a} -> {path_b}")
    if len(a) != len(b):
        print(f"  tamanho mudou: {len(a)} -> {len(b)} bytes (isso já diz que o arquivo foi reescrito)")
    n = min(len(a), len(b))
    changed = [i for i in range(n) if a[i] != b[i]]
    if not changed:
        print("  nenhum byte mudou -- ou o Port Map não foi aplicado, ou o arquivo não é o mapa.")
        return
    print(f"  {len(changed)} byte(s) mudaram:")
    for i in changed:
        va, vb = a[i], b[i]
        extra = ""
        if va < MAXDEV and vb < MAXDEV:
            extra = f"   {name_of(va)} -> {name_of(vb)}"
        print(f"    @0x{i:03x}  {va:02x} -> {vb:02x}{extra}")
    for size, label in ((2, "u16"), (4, "u32")):
        slots = sorted({i // size for i in changed if i % size == 0})
        if slots:
            detail = []
            for s in slots[:8]:
                va = int.from_bytes(a[s * size:(s + 1) * size], "little")
                vb = int.from_bytes(b[s * size:(s + 1) * size], "little")
                detail.append(f"{label}[{s}] {va:#x}->{vb:#x}" +
                              (f" ({name_of(va)} -> {name_of(vb)})"
                               if va < MAXDEV and vb < MAXDEV else ""))
            print("  alinhado como " + ", ".join(detail))
    if len(changed) == 1:
        print("  ==> um único byte mudou: índice = serviço, valor = device (formato u8[]).")
    elif len(changed) <= 4:
        print("  ==> poucos bytes: provável slot u16/u32 ou header + slot.")
    else:
        print("  ==> muitos bytes: pode ser reescrita inteira (mesmo conteúdo com data) ou outro formato.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--raw", action="store_true", help="despeja o hexdump sempre")
    a = ap.parse_args()
    for path in a.files:
        data = path.read_bytes()
        if a.raw and data:
            print(f"\n=== {path}  ({len(data)} bytes)")
            dump(data)
            found = False
            for size, label in ((1, "u8[]"), (2, "u16[]"), (4, "u32[]")):
                found |= as_array(data, size, label)
            if not found:
                print("  ?? nenhum layout reconhecido")
            continue
        decode(path)
    if len(a.files) == 2:
        diff(a.files[0], a.files[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
