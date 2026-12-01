#!/usr/bin/env python3
"""Map every RDevMap RPC procedure in the AMSS image (branch a5-rdevmap-efs).

Why: notes §38b/§48j concluded the `rdevmap.c` log block has no inbound
references, so the service could only be reached with Ghidra. The block is
dead, but the *registration* is not: `rdevmap_svc.c` keeps a live `adr` to
"unable to register (RDEVMAPPROG, RDEVMAPVERS, sm)" and its registration call
`svc_register(xprt, RDEVMAPPROG, RDEVMAPVERS, dispatch, proto)` in the
literal pool points straight at the generated dispatcher. That dispatcher
is a byte offset table over `rq_proc` 0..0xf, one case per procedure.

This tool decodes the dispatcher's case table, then for each procedure lists
  * direct call targets (bl / blx reg excluded),
  * literal-pool and ADR references, annotated with the printable string
    they point at,
  * whether the function touches the RDM_DEV_MAP table or an EFS string.

Usage:
    python3 tools/rdm_svc_map.py                  # summary per procedure
    python3 tools/rdm_svc_map.py --dis 12         # disassemble procedure 12
    python3 tools/rdm_svc_map.py --img PATH --disp 0x172e2450
"""
import argparse
import re
import struct
import subprocess

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM
from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_REG_PC

DEFAULT = "/home/rafaelfrequiao/projects/zeebo-lle/nand/1.1.2_AMSS.bin"


class Img:
    def __init__(self, path):
        self.path = path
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

    def read(self, a, n):
        o = self.foff(a)
        return None if o is None else self.data[o:o + n]

    def word(self, a):
        b = self.read(a, 4)
        return None if not b or len(b) < 4 else struct.unpack("<I", b)[0]

    def cstr(self, a, maxlen=96):
        b = self.read(a, maxlen)
        if not b:
            return None
        end = b.find(b"\0")
        if end < 3:
            return None
        s = b[:end]
        if all(32 <= c < 127 or c in (9, 10, 13) for c in s):
            return s.decode()
        return None


def adr_target(x):
    """Capstone leaves Thumb ADR's immediate unresolved (it prints `#0xc`).

    ADR is `ADD Rd, PC, #imm8*4`, target = align(addr+4, 4) + imm. Reading
    `operands[1].imm` directly gives the raw immediate and quietly points at
    the wrong place — the same class of bug the project already retracted
    twice (notes rule 3).
    """
    return ((x.address + 4) & ~3) + x.operands[1].imm


def dispatcher_cases(img, disp, thumb=True):
    """Decode the byte-offset case table of the svc dispatcher.

    Pattern: `adr r3, T` then `cmp r0, #N` / `bhs default` /
    `ldrb r3,[r3,r0]` / `adds r3,r3,r3` / `add pc,r3`, with each case body a
    short `bl` to the procedure wrapper. Returns (cases, default).
    """
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if thumb else CS_MODE_ARM)
    md.detail = True
    code = img.read(disp, 0x200)
    ins = list(md.disasm(code, disp))
    nprocs = None
    table = None
    default = None
    idx_bhs = None
    for i, x in enumerate(ins):
        if x.mnemonic == "adr" and table is None and x.operands[1].type == ARM_OP_IMM:
            table = adr_target(x)
        if x.mnemonic == "bhs" and x.operands and x.operands[0].type == ARM_OP_IMM:
            default = x.operands[0].imm
            idx_bhs = i
            break  # the table dispatch is the first bhs in the prologue
    if idx_bhs is not None:
        # nearest `cmp r0, #N` before the bound check, not the first one in the body
        for x in reversed(ins[:idx_bhs]):
            if x.mnemonic == "cmp" and "r0" in x.op_str:
                nprocs = x.operands[1].imm
                break
    if table is None or nprocs is None:
        raise SystemExit("did not find the case table (is this the dispatcher?)")
    cases = {}
    bodies = [(x.address, x.operands[0].imm) for x in ins
              if x.mnemonic == "bl" and x.operands and x.operands[0].type == ARM_OP_IMM]
    add_pc = next((x for x in ins if x.mnemonic == "add" and "pc" in x.op_str), None)
    for proc in range(nprocs):
        off = img.read(table + proc, 1)
        if not off:
            continue
        tgt = add_pc.address + 4 + off[0] * 2
        candidates = [(a, b) for a, b in bodies if a >= tgt]
        if candidates:
            cases[proc] = candidates[0][1]
    return cases, default


def walk(img, start, limit=0x800):
    """Disassemble one function and collect calls, literals, ADR strings."""
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    md.skipdata = True
    code = img.read(start, limit)
    calls, strs, literals = [], [], []
    end = start
    for x in md.disasm(code, start):
        end = max(end, x.address + x.size)
        if x.mnemonic in ("bl", "blx") and x.operands and x.operands[0].type == ARM_OP_IMM:
            calls.append(x.operands[0].imm)
        if x.mnemonic in ("ldr", "ldr.w"):
            for op in x.operands:
                if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
                    lit = (x.address + 4) & ~3
                    v = img.word(lit + op.mem.disp)
                    if v is not None:
                        literals.append((x.address, v))
                        s = img.cstr(v) or img.cstr(v & ~1)
                        if s:
                            strs.append((x.address, v, s))
        if x.mnemonic == "adr" and x.operands[1].type == ARM_OP_IMM:
            t = adr_target(x)
            s = img.cstr(t)
            if s:
                strs.append((x.address, t, s))
        if x.address > start and x.mnemonic.startswith("pop") and "pc" in x.op_str:
            break
        if x.address > start and x.mnemonic == "bx" and "lr" in x.op_str:
            break
        if x.address > start and x.mnemonic == "b" and x.operands and x.operands[0].type == ARM_OP_IMM:
            # tail call
            calls.append(x.operands[0].imm)
            break
    return calls, strs, literals, end


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--img", default=DEFAULT)
    ap.add_argument("--disp", default="0x172e2450")
    ap.add_argument("--dis", type=int, default=None, help="disassemble procedure N")
    ap.add_argument("--n", type=int, default=120)
    a = ap.parse_args()
    img = Img(a.img)
    disp = int(a.disp, 16)
    cases, default = dispatcher_cases(img, disp)
    print(f"dispatcher {disp:#x}: {len(cases)} procedures, default {default and hex(default)}")
    if a.dis is not None:
        target = cases[a.dis]
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        md.detail = True
        md.skipdata = True
        for i, x in enumerate(md.disasm(img.read(target, a.n * 4), target)):
            if i >= a.n:
                break
            print(f"  {x.address:08x}  {x.bytes.hex(' '):<20} {x.mnemonic:8} {x.op_str}")
        return
    for proc in sorted(cases):
        t = cases[proc]
        calls, strs, lits, end = walk(img, t)
        print(f"\n=== proc {proc:2d} -> 0x{t:x}  (~{end - t:#x} bytes)")
        print("    calls:", " ".join(f"{c:#x}" for c in calls))
        for addr, v, s in strs:
            print(f"    str @{addr:#x} -> {v:#x} {s[:78]!r}")


if __name__ == "__main__":
    main()
