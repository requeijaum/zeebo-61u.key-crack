#!/usr/bin/env python3
"""Print the EFS2 directory tree of a partition inside a Zeebo NAND dump.

Why this exists: `nand.py nomes` (zeebx-emu) lists names but not paths, and the
recover tool in zeebulator insists on the EFS2APPS offset, so the modem EFS2
(0x1780000) could not be walked. Paths are what decide whether `RDM_DEV_MAP`
is a root file or lives under /nvm.

The dirent layout is the one already established from the dump (notes §7):
    u8 0x69 | u32 inode | u8 reclen | u8 type | u32 parent>>8 | u8 pad | name
`reclen` counts the name plus the five trailing bytes of the record.

Read-only. Association inode -> payload chain is still unsolved, so this tool
gives metadata only — names, types and paths, not file contents.

Usage:
    python3 tools/efs2_tree.py NAND --part 0x1780000 --filter 'RDM|nvm|diag'
    python3 tools/efs2_tree.py NAND --part 0x3220000 --filter '61|lct' --all
"""
import argparse
import re
import struct


def iter_dirents(data, start, end):
    i = start
    while i + 12 <= end:
        if data[i] != 0x69:
            i += 1
            continue
        inode, = struct.unpack_from("<I", data, i + 1)
        reclen = data[i + 5]
        dtype = data[i + 6]
        parent, = struct.unpack_from("<I", data, i + 7)
        if not (6 <= reclen <= 200) or data[i + 11] != 0:
            i += 1
            continue
        nlen = reclen - 5
        raw = data[i + 12:i + 12 + nlen]
        if len(raw) != nlen or not all(32 <= c < 127 for c in raw):
            i += 1
            continue
        yield inode, dtype, parent >> 8, raw.decode("ascii")
        i += 12 + nlen


def build_tree(dirents):
    by_inode = {}
    for inode, dtype, parent, name in dirents:
        by_inode.setdefault(inode, (name, parent, dtype))

    def path_of(inode, seen=()):
        if inode in seen or len(seen) > 40:
            return ""
        hit = by_inode.get(inode)
        if not hit:
            return ""
        name, parent, _ = hit
        if parent == inode or name in ("/", ".", ".."):
            return "/" + ("" if name == "/" else name)
        base = path_of(parent, seen + (inode,))
        if not base:
            return ""
        return base.rstrip("/") + "/" + name

    out = {}
    for inode, (name, parent, dtype) in by_inode.items():
        p = path_of(inode)
        if p:
            out.setdefault(p, (inode, dtype))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nand")
    ap.add_argument("--part", default="0x1780000", help="partition start (default: modem EFS2)")
    ap.add_argument("--size", default=None, help="partition size (default: rest of image)")
    ap.add_argument("--filter", default=None, help="regex over paths")
    ap.add_argument("--all", action="store_true", help="ignore --filter")
    a = ap.parse_args()
    data = open(a.nand, "rb").read()
    start = int(a.part, 16)
    end = start + int(a.size, 16) if a.size else len(data)
    end = min(end, len(data))
    dirents = list(iter_dirents(data, start, end))
    tree = build_tree(dirents)
    rx = re.compile(a.filter, re.I) if (a.filter and not a.all) else None
    shown = 0
    for path in sorted(tree):
        if rx and not rx.search(path):
            continue
        inode, dtype = tree[path]
        print(f"{path}\tinode=0x{inode:x}\ttype={dtype}")
        shown += 1
    print(f"# dirents={len(dirents)} paths={len(tree)} shown={shown}", flush=True)


if __name__ == "__main__":
    main()
