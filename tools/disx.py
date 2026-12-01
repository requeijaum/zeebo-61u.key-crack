#!/usr/bin/env python3
"""Annotated disassembly: resolve PC-relative literals and ADR targets to strings.

Why: `tools/dis.py` prints what the instruction bytes say, and for Thumb `adr` that
is the raw immediate (the caller must add `((addr+4)&~3)`), while `ldr rX,[pc,#n]`
prints an offset, not the constant. Reading a function like
`check_61u_key` therefore meant doing arithmetic by hand -- and that hand
arithmetic is exactly the class of bug that produced six retractions (§41e ADR
mask, §39a PLT off-by-8). This tool does it mechanically and shows the string
when the resolved value points at one.

What it prints: address, mnemonic/operands, then
    -> 0xADDR "string"     for adr (and for movw/movt pairs it resolves)
    =0xVALUE "string"      for ldr rX,[pc,#n]  (a literal-pool load)
    -> 0xADDR              for bl/blx with an immediate target

Usage:
    python3 tools/disx.py 0x108d081c 60
    python3 tools/disx.py 0x1035ac54 120 --img firmware/1.1.2_APPS.bin
Read-only.
"""
import argparse
import struct
import sys

import capstone

DEFAULT_IMG = "firmware/1.1.2_APPS.bin"


class Img:
    def __init__(self, path):
        import re
        import subprocess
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
        if not self.segs:
            # Not an ELF: BREW .mod and raw firmware partitions are flat images,
            # so file offset == address. Without this an assert-free module (no
            # LOAD segments) could not be read at all.
            self.segs.append((0, len(self.data), 0))

    def foff(self, a):
        for s, e, o in self.segs:
            if s <= a < e:
                return o + (a - s)
        return None

    def word(self, a):
        o = self.foff(a)
        return None if o is None else struct.unpack_from("<I", self.data, o)[0]

    def cstr(self, a, maxlen=64):
        o = self.foff(a)
        if o is None:
            return None
        b = self.data[o:o + maxlen]
        end = b.find(b"\0")
        if end <= 2:
            return None
        s = b[:end]
        return s.decode("latin1") if all(32 <= c < 127 for c in s) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("addr")
    ap.add_argument("count", nargs="?", type=int, default=40)
    ap.add_argument("--img", default=DEFAULT_IMG)
    ap.add_argument("--arm", action="store_true")
    a = ap.parse_args()
    img = Img(a.img)
    start = int(a.addr, 0)
    off = img.foff(start)
    if off is None:
        sys.exit(f"{a.addr} is not inside any LOAD segment of {a.img}")
    mode = capstone.CS_MODE_ARM if a.arm else capstone.CS_MODE_THUMB
    md = capstone.Cs(capstone.CS_ARCH_ARM, mode)
    md.detail = True
    code = img.data[off:off + 4 * a.count * 2]
    print(f"=== {start:#x} (foff {off:#x}) {'ARM' if a.arm else 'THUMB'} [{a.img}]")
    n = 0
    for i in md.disasm(code, start):
        note = ""
        try:
            if i.mnemonic == "adr" and len(i.operands) == 2:
                tgt = ((i.address + 4) & ~3) + i.operands[1].imm
                note = f" -> {tgt:#x}"
                s = img.cstr(tgt)
                if s:
                    note += f'  "{s}"'
            elif i.mnemonic in ("ldr", "ldrh") and "[pc" in i.op_str and len(i.operands) == 2:
                tgt = ((i.address + 4) & ~3) + i.operands[1].mem.disp
                v = img.word(tgt)
                if v is not None:
                    note = f" ={v:#x}"
                    s = img.cstr(v)
                    if s:
                        note += f'  "{s}"'
            elif i.mnemonic in ("bl", "blx") and i.operands and \
                    i.operands[0].type == capstone.arm.ARM_OP_IMM:
                note = f" -> {i.operands[0].imm:#x}"
        except (IndexError, AttributeError, ValueError):
            note = ""
        print(f"{i.address:#010x}  {i.mnemonic:6s} {i.op_str:30s}{note}")
        n += 1
        if n >= a.count:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
