#!/usr/bin/env python3
"""Decode the `/RDM_DEV_MAP` EFS file captured from a console or a dump.

Why: notes §53 established that the port map persists as this file at the root
of the modem EFS2, that its in-image descriptor lives at 0x17567728 (name at
+4, 0x18 slots at +0x14, 24-name table at 0x17567744), and that the content
cannot be rebuilt from the dump until the EFS2 journal is decoded. The format
itself is still unknown: this tool does not pretend to know it, it lays out
every plausible reading side by side so one captured file settles the question.

Expected capture (see docs/dia_do_console.md, Teste 7):
    dumps/rdm_dev_map_before.bin   port map as shipped
    dumps/rdm_dev_map_after.bin    after SIO Configuration > Port Map > Diag
Then:  python3 tools/rdm_map_probe.py dumps/*.bin

What a positive looks like: one byte (or one u16/u32 slot) changes between the
two captures and the changed value equals the device id of the new selection
(6 = USB SER1, 1 = UART1 ...). That identifies both the slot index = service
number and the encoding. Only then can the file be written back deliberately.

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
    for off in range(0, len(data), width):
        chunk = data[off:off + width]
        asc = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        print(f"  {off:04x}  {chunk.hex(' '):<{width * 3 - 1}}  {asc}")


def as_array(data, size, label):
    if len(data) % size or len(data) < size:
        return False
    vals = [int.from_bytes(data[i:i + size], "little") for i in range(0, len(data), size)]
    plausible = all(v < MAXDEV for v in vals)
    tag = "ok " if plausible else "?? "
    print(f"  {tag}{label}: " + " ".join(f"{v}:{name_of(v)}" for v in vals))
    return plausible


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--raw", action="store_true", help="always print the hex dump")
    a = ap.parse_args()
    for path in a.files:
        data = path.read_bytes()
        print(f"\n=== {path}  ({len(data)} bytes)")
        if a.raw or len(data) <= 128:
            dump(data)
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
                print("  ?? nenhum layout reconhecido — guarde o arquivo e o hexdump acima")
    return 0


if __name__ == "__main__":
    sys.exit(main())
