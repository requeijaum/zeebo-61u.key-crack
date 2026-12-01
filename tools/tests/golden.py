#!/usr/bin/env python3
"""Regression suite for the reference-finding tools.

Why this exists (re/notes.md §48i): four tool bugs produced four published and
later retracted conclusions -- the ARM PLT off-by-8 (§39a, §40f), the Thumb ADR
immediate mask with 11 bits instead of 8 (§41e), querying a function address
with the Thumb bit set (§46i), and a PLT veneer decoded as a branch (§47e).
Every one of them would have been caught by the cases below, which are all
*measured* results from notes, not guesses.

Rule this encodes: a negative result from our own tool is not evidence until the
tool is validated against a known positive. Each case therefore pins both a
positive and a negative.

Usage:
    python3 tools/tests/golden.py            # fast set (~3 min)
    python3 tools/tests/golden.py --slow     # + audit_refs case (~6 min total)
    python3 tools/tests/golden.py -k refs    # only cases whose name matches

Exit code 0 = all passed. Non-zero = at least one regression.
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "firmware/1.1.2_APPS.bin"

# (name, tool, argv, expected_hits, expected_hit_addrs, note, flags...)
CASES = [
    (
        "data/acl-blob-contiguous",
        "internal:acl_blob",
        [],
        0,
        [],
        "§48a: /card0 line has no refs of its own because it ends a blob",
    ),
    (
        "data/rdm-map-probe-diff",
        "internal:rdm_map_probe",
        [],
        0,
        [],
        "Teste 7: the probe must diff two captures and name the changed device (§53)",
    ),
    (
        "data/rdm-svc-map-16-procs",
        "internal:rdm_svc_map",
        [],
        0,
        [],
        "§52: RDEVMAP dispatcher keeps 16 procedures and default 0x172e2500",
    ),
    (
        "data/rex-topology-owners",
        "internal:rex_topology",
        [],
        0,
        [],
        "§54: assert records give the module that owns each REX task",
    ),
    (
        "data/disx-resolves-adr",
        "internal:disx",
        [],
        0,
        [],
        "§41e: ADR/literal must resolve mechanically, not by hand",
    ),
    (
        "refs/check_61u_key-has-one-caller",
        "refs.py",
        [IMAGE, "0x108D081C"],
        1,
        ["0x108d2694"],
        "live path: fail-open rides this call (notes §30b, §40c)",
    ),
    (
        "refs/usbkey-is-unreachable",
        "refs.py",
        [IMAGE, "0x107639DA"],
        0,
        [],
        "§36g: zero callers on 1.1.2 -- the wiki recipe is 1.1.1-only",
    ),
    (
        "refs/copy-routine-has-one-caller",
        "refs.py",
        [IMAGE, "0x1035B082"],
        1,
        ["0x1035dd3e"],
        "§45j was wrong; caught by querying the EVEN address (§46i)",
    ),
    (
        "find_str_refs/blob-start-is-referenced",
        "find_str_refs.py",
        [IMAGE, "--addr", "0x102F9438"],
        2,
        ["0x112efb10", "0x112efb54"],
        "a blob is reached via its FIRST line (lit + table pointer)",
    ),
    (
        "find_str_refs/blob-interior-is-not",
        "find_str_refs.py",
        [IMAGE, "--addr", "0x102F956D"],
        0,
        [],
        "the /card0 ACL line has zero own refs -- not proof it is unused (§48a)",
    ),
    (
        "find_str_refs/card0-key-three-adrs",
        "find_str_refs.py",
        [IMAGE, "--str", "fs:/card0/61u.key"],
        3,
        ["0x108d07c4", "0x108d0834", "0x108d0848"],
        "the SD side of the strcmp, plus the near-clone that reads it too",
    ),
    (
        "audit_refs/fs_remove-census",
        "audit_refs.py",
        [IMAGE, "0x10B96BB8"],
        11,
        ["0x10AFF1C2"],
        "§47a; count includes one PLT veneer false positive (§47e)",
        "slow",
    ),
]

HITS_RE = re.compile(r"(\d+)\s+hit\(s\)")
# find_str_refs prints "  lit @0x112efb10 ..."; refs.py prints "  0x108d2694  bl".
# Accept both -- the missing "@" was a real false FAIL on the first run.
ADDR_RE = re.compile(r"@?0x([0-9a-fA-F]{6,8})")

APPS_BASE = 0x100C4000  # foff = paddr - this (see tools/dis.py header)


def check_acl_blob():
    """The ACL blob is ONE contiguous object reached at its first line.

    Notes §48a: the /card0 line (0x102F956D) has zero references of its own -- it is
    the last line of a blob that starts at 0x102F9438. This pins that shape so a
    future "zero refs, therefore unused" claim has to confront it.
    """
    blob_start = 0x102F9438
    card0_line = 0x102F956D
    want_paths = ["/", "/mif", "/mod", "/sys", "/sys/priv", "/sys/download",
                  "/shared", "/ringers", "/address", "/card0"]
    data = Path(ROOT / IMAGE).read_bytes()
    off = blob_start - APPS_BASE
    chunk = data[off:off + 0x200]
    lines = chunk.split(b"\x00")
    problems = []

    got = []
    for raw in lines[: len(want_paths)]:
        text = raw.decode("latin1")
        m = re.match(r"^0x([0-9A-F]{8}) = .*:(/\S*)$", text)
        if not m:
            problems.append("line %d not in ACL shape: %r" % (len(got), text))
            break
        got.append((m.group(2), m.group(1), text))
    if [g[0] for g in got] != want_paths:
        problems.append("paths %r != %r" % ([g[0] for g in got], want_paths))

    if got and got[-1][0] == "/card0":
        if got[-1][1] != "0101414E":
            problems.append("card0 flags %s != 0101414E" % got[-1][1])
        # contiguity: the card0 line must begin exactly where the blob says
        card_off = off + chunk.index(b"0x0101414E")
        if card_off + APPS_BASE != card0_line:
            problems.append("card0 line at 0x%08X, expected 0x%08X"
                            % (card_off + APPS_BASE, card0_line))
    else:
        problems.append("/card0 is not the last line of the blob")

    return problems


def check_rdm_map_probe():
    """The capture probe must decode AND diff two captures.

    Teste 7 (docs/pedido_captura_rdm_map.md) is useless if the probe only prints
    layouts: the whole finding is "which byte changed". This case builds the two
    captures in a temp dir (all zeros vs byte 0 = 6 = USB SER1), runs the tool the
    way the doc says, and requires the diff line that names both devices.
    """
    import tempfile

    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        a = Path(tmp) / "a.bin"
        b = Path(tmp) / "b.bin"
        a.write_bytes(bytes(384))
        buf = bytearray(384)
        buf[0] = 6
        b.write_bytes(bytes(buf))
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "rdm_map_probe.py"), str(a), str(b)],
            cwd=ROOT, capture_output=True, text=True,
        )
        out = proc.stdout + proc.stderr
        if proc.returncode != 0:
            problems.append("probe exit %d" % proc.returncode)
        if "DIFF" not in out:
            problems.append("no DIFF section for two files")
        if "@0x000" not in out or "00 -> 06" not in out:
            problems.append("diff did not report offset 0x000 as 00 -> 06")
        if "NULL DEV -> USB SER1" not in out:
            problems.append("diff did not translate values to device names")
        if "zerado" not in out:
            problems.append("all-zero capture not reported as zeros (still claims ok)")
    return problems


def check_rdm_svc_map():
    """The RDEVMAP dispatcher decode must stay at 16 procedures and one default.

    notes §52: dispatcher 0x172e2450 has a 16-entry byte table at 0x172e2470 and
    falls through to 0x172e2500. The tool once printed "0 procedures" because of
    two bugs (raw Thumb ADR immediate, wrong cmp for nprocs) -- this pins the fix.
    """
    problems = []
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "rdm_svc_map.py"),
         "--img=firmware/1.1.2_AMSS.bin"],
        cwd=ROOT, capture_output=True, text=True,
    )
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        problems.append("tool exit %d" % proc.returncode)
    if "16 procedures" not in out:
        problems.append("did not report 16 procedures")
    if "0x172e2500" not in out:
        problems.append("default case 0x172e2500 missing")
    if "0x172e22d8" not in out:
        problems.append("procedure 2 (0x172e22d8) missing from the table dump")
    return problems


def check_rex_topology():
    """The REX task ownership decode must keep diag/ftm and their modules.

    notes §54: asserts are 20-byte records carrying token/file/string, so the
    source module that owns each `*_tcb` is recoverable without symbols. If this
    case fails, the record layout or the regex drifted.
    """
    problems = []
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "rex_topology.py"), "firmware/1.1.2_AMSS.bin"],
        cwd=ROOT, capture_output=True, text=True,
    )
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        problems.append("tool exit %d" % proc.returncode)
    for want in ("diag_tcb", "ftm_tcb", "diagpkt.c", "diagbuf.c", "ftm_task.c"):
        if want not in out:
            problems.append("missing %s" % want)
    return problems


def check_disx():
    """The annotated disassembler must resolve ADR and literal-pool loads.

    §41e/§39a: hand arithmetic on Thumb ADR and on the PLT produced retractions.
    This case pins the mechanical version: disassembling the gate must show the
    internal-key path string and the OEMFS_Test call target.
    """
    problems = []
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "disx.py"), "0x108d081c", "10"],
        cwd=ROOT, capture_output=True, text=True,
    )
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        problems.append("tool exit %d" % proc.returncode)
    if "fs:/mcp/61u.key" not in out:
        problems.append("adr not resolved to the internal key path")
    if "0x10af1534" not in out:
        problems.append("bl target (OEMFS_Test) missing")
    return problems


def run_case(case):
    name, tool, argv, want_n, want_addrs, note = case[:6]
    if tool.startswith("internal:"):
        t0 = time.time()
        fn = {"internal:acl_blob": check_acl_blob,
              "internal:rdm_map_probe": check_rdm_map_probe,
              "internal:rdm_svc_map": check_rdm_svc_map,
              "internal:rex_topology": check_rex_topology,
              "internal:disx": check_disx}[tool]
        problems = fn()
        return name, not problems, problems, time.time() - t0, note
    cmd = [sys.executable, str(ROOT / "tools" / tool), *argv]
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    dt = time.time() - t0
    out = proc.stdout + proc.stderr

    problems = []
    if proc.returncode != 0:
        problems.append("tool exit %d" % proc.returncode)

    found = [int(m) for m in HITS_RE.findall(out)]
    if not found:
        problems.append("no 'N hit(s)' line in output")
    else:
        # last N-hit line is the total for the single-target invocations used here
        got_n = found[-1]
        if got_n != want_n:
            problems.append("hits %d != expected %d" % (got_n, want_n))

    got_addrs = {a.lower().replace("0x", "") for a in ADDR_RE.findall(out)}
    for a in want_addrs:
        if a.lower().replace("0x", "") not in got_addrs:
            problems.append("missing hit address %s" % a)

    return name, not problems, problems, dt, note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", dest="filter", default=None)
    ap.add_argument("--slow", action="store_true",
                    help="also run the audit_refs case (~2 min on its own)")
    args = ap.parse_args()

    cases = [c for c in CASES if not args.filter or args.filter in c[0]]
    skipped = [c for c in cases if "slow" in c[6:] and not args.slow]
    cases = [c for c in cases if "slow" not in c[6:] or args.slow]
    if not cases:
        print("no case matches %r" % args.filter)
        return 2

    failures = 0
    print("golden reference-tool suite -- %d case(s), image %s\n" % (len(cases), IMAGE))
    if skipped:
        print("skipped (use --slow): %s\n" % ", ".join(c[0] for c in skipped))
    for case in cases:
        name, ok, problems, dt, note = run_case(case)
        status = "PASS" if ok else "FAIL"
        print("%-4s %-42s %5.1fs  %s" % (status, name, dt, note))
        for p in problems:
            print("       - %s" % p)
        failures += 0 if ok else 1

    print("\n%d/%d passed" % (len(cases) - failures, len(cases)))
    if failures:
        print("REGRESSION: a tool result changed. Do not trust new negatives from")
        print("that tool until this suite is green again (notes §48i).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
