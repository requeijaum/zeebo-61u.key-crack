#!/usr/bin/env python3
"""REX task ownership: which source module owns each `*_tcb` in the firmware.

Why: notes §54 found the REX task names in the images (`diag_tcb`, `ds_tcb`,
`ps_tcb`, `ftm_tcb`, `to_tcb`, `qvp_app_tcb`, `wlan_*_tcb`). A name alone is not
a topology. The asserts give one real edge of it: every `ASSERT(rex_self() ==
&X_tcb)` is compiled into a table record that also carries the **source file**
that raised it, so the record tells us which module owns that task.

Record format (measured, 20 bytes, stride 0x14), from the APPS image:

    +0x00  u32 token      file_id << 16 | line   (e.g. 0x1388065b -> line 1627)
    +0x04  u32 0x10       record kind
    +0x08  u32 string     "Assertion rex_self() == &ds_tcb failed"
    +0x0C  u32 file       "dstask.c"
    +0x10  u32 1

How to find a record without symbols: locate the assert string, then look for the
little-endian pointer to it; the record starts 8 bytes before that pointer.

What this does NOT give (be honest): the TCB **object address**. The assert is
table-driven -- code references the record through an index table, so the TCB
literal is not adjacent to the string. Getting the address needs the assert call
site (see the "next step" note printed at the end).

Usage:
    python3 tools/rex_topology.py firmware/1.1.2_APPS.bin
    python3 tools/rex_topology.py firmware/1.1.2_AMSS.bin
Read-only.
"""
import argparse
import re
import struct
import subprocess
import sys

ASSERT_RE = re.compile(rb"Assertion rex_self ?\( ?\) ?== ?&([a-z0-9_]{2,24}) failed")
REC_STR = 0x08          # string offset inside the record
REC_FILE = 0x0C         # source-file offset inside the record
REC_LEN = 0x14          # stride


class Img:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        out = subprocess.run(["readelf", "-W", "-l", path],
                             capture_output=True, text=True).stdout
        self.segs = []
        for line in out.splitlines():
            m = re.match(r"\s*LOAD\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)"
                         r"\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+([RWE ]{3,5})", line)
            if m:
                off, paddr, filesz = int(m.group(1), 16), int(m.group(3), 16), int(m.group(4), 16)
                self.segs.append((paddr, paddr + filesz, off))

    def foff(self, a):
        for s, e, o in self.segs:
            if s <= a < e:
                return o + (a - s)
        return None

    def pa(self, foff):
        for s, e, o in self.segs:
            if o <= foff < o + (e - s):
                return s + (foff - o)
        return None

    def cstr(self, a, maxlen=64):
        o = self.foff(a)
        if o is None:
            return None
        b = self.data[o:o + maxlen]
        end = b.find(b"\0")
        if end <= 0:
            return None
        s = b[:end]
        return s.decode("latin1") if all(32 <= c < 127 for c in s) else None

    def refs(self, addr):
        pat = struct.pack("<I", addr)
        out, i = [], 0
        while True:
            i = self.data.find(pat, i)
            if i < 0:
                return out
            out.append(i)
            i += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    a = ap.parse_args()
    img = Img(a.image)
    print(f"# {a.image}: {len(img.segs)} LOAD segment(s)")
    print("# TCB name        record      token      line   source file")
    rows = []
    for m in ASSERT_RE.finditer(img.data):
        name = m.group(1).decode()
        str_pa = img.pa(m.start())
        if str_pa is None:
            continue
        for r in img.refs(str_pa):
            rec_foff = r - REC_STR
            if rec_foff < 0:
                continue
            rec_pa = img.pa(rec_foff)
            if rec_pa is None:
                continue
            tok, kind, sptr, fptr = struct.unpack_from("<IIII", img.data, rec_foff)
            src = img.cstr(fptr) or "?"
            line = tok & 0xFFFF
            rows.append((name, rec_pa, tok, line, src, kind))
    rows.sort(key=lambda r: (r[0], r[1]))
    for name, rec_pa, tok, line, src, kind in rows:
        flag = "" if kind == 0x10 else f"  (kind {kind:#x} -- not an assert record)"
        print(f"  {name:14s} {rec_pa:#010x} {tok:#010x} {line:6d}   {src}{flag}")
    owners = {}
    for name, _, _, _, src, kind in rows:
        if kind == 0x10:
            owners.setdefault(src, set()).add(name)
    print("\n# por módulo:")
    for src in sorted(owners):
        print(f"  {src:22s} <- {', '.join(sorted(owners[src]))}")
    print("\n# TCB object address: nao sai daqui. O assert e' encadeado por uma tabela de "
          "indices,\n#   entao o literal do TCB nao fica ao lado da string. Proximo tecnica: "
          "achar o site\n#   de chamada do assert (referencia ao record) e ler o `cmp r0,rX` "
          "que o antecede.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
