# Zeebo 61u.key Crack

Reverse-engineering the Zeebo console's diagnostic unlock key (61u.key): how it is
validated, where it is stored, and which write/delete routes can open the DIAG port.

> **Estado atual: leia `STATE.md` primeiro.** Ele é autoritativo e cabe em uma página
> (o que está provado, com que evidência, o que é lenda, o que está morto). Este README
> descreve o repositório; `re/notes.md` é o registro histórico.

## Background

The Zeebo (MSM7201A-based console) enables its USB DIAG port when `fs:/card0/61u.key`
(the game SD card) and `fs:/mcp/61u.key` (the internal EFS copy, on the eNAND) exist and
are **byte-identical**. The key:

- is 14 alphanumeric characters (A-Za-z0-9), case-sensitive — a factory convention, not
  a validated format;
- is **not derived** from the IMEI: validation is a plain `strcmp` with no keygen in the
  image, and an arbitrary value is accepted (see `STATE.md` §1–§4);
- lives in Longcheer OEM code (`OEM_LCTSystemCtl.c` family), `check_61u_key` at
  `0x108D081C`.

## Project Structure

```
zeebo-61u.key-crack/
├── PLAN.md                 # Project plan (phases + verdict log)
├── STATE.md                # ★ estado atual, uma página, autoritativo
├── README.md               # This file
├── ELI5.md                 # check_61u_key explained simply (+ NAND/RAM map)
├── HARDWARE_TODO.md        # Everything blocked on a console/port/person
├── attic/                  # trilhas encerradas (keygen/stats/bruteforce) + por quê
├── HANDOFF.md              # Session handoff snapshot
├── BadZeeSIMCard/          # Systems-engineering design for the card-side route
│                           #   (Pi Pico USIM emulator -> GSTK -> RDevMap); English
│   ├── README.md           #   ConOps, context, constraints, document map
│   ├── REQUIREMENTS.md     #   IDs + verification method + acceptance
│   ├── ARCHITECTURE.md     #   decomposition, run sequence, design decisions
│   ├── INTERFACES.md       #   electrical, timing, APDU/STK, host channel
│   ├── HAZARDS.md          #   allowlist/interlocks (no transmission, ever)
│   ├── VV-PLAN.md          #   gates G0-G4 and the observation problem
│   ├── PROCEDURE.md        #   bench procedure (pre-flight/run/session end)
│   ├── TECHNOLOGY.md       #   platform/stack/BOM choices + versions
│   ├── IMPLEMENTATION.md   #   modules, contracts, build/test, honest gaps
│   ├── firmware/           #   core/ portable C (tested) + pico/ glue
│   ├── host/               #   bzsim python package + pytest
│   ├── spec/               #   constant sources (TS 31.111, ISO 7816-3)
│   ├── tools/              #   test.sh, build_firmware.sh
│   ├── RISK.md / ROADMAP.md
│   ├── annex/EVIDENCE.md   #   the GSTK + RDevMap firmware evidence
│   └── stimuli/            #   stimulus schema + menu-basic.json (G1)
├── 61u.key.bad             # 14xA negative control for hardware test
├── data/
│   ├── spreadsheet.csv     # 10 IMEI→Key pairs (gitignored, from Google Sheet)
│   ├── unpaired_keys.txt   # 3 keys, IMEI unknown (Telegram)
│   └── unpaired_imeis.txt  # 2 IMEIs, key unknown (Telegram)
├── re/
│   ├── notes.md            # RE findings (§1–§48, full record; STATE.md is authoritative)
│   ├── decomp_61u_cluster.c# Decompiled validation cluster (7 functions)
│   ├── ghidra_scripts/     # Headless Ghidra scripts (Find61u/Hunt61u/WinHunt/Decompile*/Callers/RefsTo/...)
│   ├── thumb_61u_func1.asm # Old slice (other version; structural ref only)
│   └── strings_61u_*.txt   # Filtered strings from firmware
├── tools/
│   ├── tests/golden.py     # ★ regression suite: 6 golden cases (run before trusting a zero)
│   ├── validate.py         # Format check + legacy hypothesis tests
│   ├── hunt_refs.py        # movw/movt encoding scan (see caveats in docstring)
│   ├── diag_fuzz.py        # QCDM/DIAG fuzzer (UNTESTED live)
│   ├── find_str_refs.py    # String/function reference finder (§30a)
│   │                        #   --str / --addr / --callers; ADR, LDR-literal,
│   │                        #   movw+movt, PLT. Use paddr (Qualcomm base).
│   ├── refs.py             # Caller finder (§36g): proves a function is
│   │                        #   reachable or not. Thumb BL/BLX + ARM PLT
│   │                        #   `ldr pc,[pc,#-4]`. Validated against
│   │                        #   check_61u_key's one real caller.
│   ├── audit_refs.py       # Exhaustive scan (§40c): LE32 pointer words in
│   │                        #   every LOAD segment + Thumb b/b.w/bl/blx +
│   │                        #   ARM b/bl/blx, N targets per pass. Slow
│   │                        #   (~2 min) but this is what closes a negative.
│   ├── dis.py               # Disassemble at paddr; --arm for ARM mode
│   ├── prove_overflow.py   # Unicorn proof: strcpy/strcat smash (needs unicorn)
│   └── make_evil_sd.py     # Malicious FAT32 SD image generator (--verify)
│                            #   (stats.py / bruteforce.py / gen_61u.py -> attic/, keygen is dead)
├── firmware/               # Symlinks to NAND images (+ extracted strings)
├── external/z2shell/       # Material importado do Z2Shell (origem, hashes e
│                            #   licença em PROVENANCE.md; auditoria em
│                            #   docs/z2shell_crosscheck.md)
├── external/upstream/       # Submódulo: SterTheStar/Z2Shell @ fa210ba (main)
└── docs/                   # TripleOxygen wiki mirrors + z2shell_crosscheck.md
```

## Quick Start

```bash
# ★ validate the tools before trusting any negative result
python3 tools/tests/golden.py           # 6 golden cases, ~5 min (scans 21 MB each)
python3 tools/tests/golden.py --slow    # + audit_refs census case, ~7 min

# Validate a key format
python tools/validate.py check "A1b2C3d4E5f6G7"

# DIAG fuzz frames without hardware
python tools/diag_fuzz.py --dry-run

# Is a function reachable? (0 hits = unreferenced, e.g. the 1.1.2 usb.key check)
python tools/refs.py firmware/1.1.2_APPS.bin 0x107639da
python tools/refs.py firmware/1.1.2_APPS.bin 0x108d081c

# Disassemble at paddr
python tools/dis.py 0x108d081c 40
```

## Key Findings (verified)

### Validation logic (APPS.bin 1.1.2, Ghidra decompiled)
- `check_61u_key @ 0x108d081c`: resolve mcp path → resolve card0 path →
  read both (heap `fileSize+1`, bounded) → **`strcmp(mcp_content,
  card0_content)`** → **RDevMap RPC** (the port-mapping service; §32b).
  Control flow and `strcmp` confirmed at instruction level (§30c/§30d); the
  key strings are loaded by `adr` (§30a — §2b's "no xrefs" was a tool blind
  spot, not a missing reference). ⚠ The old "SUCCESS(0,6) → event gate"
  reading is **retired** as a *local control-flow* description: nothing
  branches on `r1` here. But `r1` is not dead either — it is shipped as the
  second argument of the RDevMap RPC (§32c, corrected in §33a), so 0 vs 6 is
  real payload interpreted wherever the RPC is served. Unknown still (§32d).
  ⚠ Further narrowed in **§37b**: a census of all 22 RDevMap call sites shows
  argument 2 is **caller-dependent** — the near-clone `0x108d07a0` reports
  `4` on the same "keys matched" event where `check_61u_key` reports `6` — so
  `6` is not a shared "success/unlock" value. Argument 1 discriminates the
  caller (`r0`=0 here, `r0`=1 in the clone), not the outcome.
- **Fail-open: CONFIRMED at instruction level (§30e).** An unresolvable
  `mcp/61u.key` makes the resolve helper return `0x0d`, and `check_61u_key`
  then reports code **6** — the *same* code the strcmp-equal path reports.
  Only "opened but NULL" and "strcmp mismatch" report code 0. So removing
  `mcp/61u.key` (what the Hospital does) is enough for permanent DIAG. Still
  open: what report codes 6 vs 0 do downstream (the `0x97`/`0x10a` gate) and
  why a present non-empty internal key short-circuits (§30e-bis).
- No IMEI/serial/NV read, no crypto, no length/charset check. Keygen
  secret is TecToy-side only (provisioning code absent from firmware).
- **`arg2` decoded — it is the RDevMap *device id*, not a status code (§40a).**
  `check_61u_key` calls `rdm_assign_port(service=0, device=6)`, and device 6 is
  **"USB SER1"** in the AMSS `RDM_DEV_MAP` table (`0x17567744`, 24 entries,
  indexed by the getter `0x16E07BFA`). The near-clone calls
  `(service=1, device=4 = "USB MDM")`. So the check ends by assigning DIAG to
  USB SER1 — the literal wiki path. §37c (the interface id is a relocated
  shared-memory pointer) remains true, but it no longer blocks anything.
- The trigger for the check is **two levels up** and not yet closed (§37a):
  `0x108d081c ← 0x108d25c2 ← 0x108d2c02`, and `0x108d2c02` has exactly one
  inbound reference of any kind — a data pointer at `0x108d4f18` (Thumb-form),
  which itself has no inbound reference. Unresolved: live vtable dispatch vs
  stale descriptor.
- ARM11-only: no modem/RPC involvement (`re/notes.md` §2e).

### Data (10 pairs + 3 unpaired keys + 2 unpaired IMEIs)
- Duplicate key `3ulp223EpFKhDT` for 2 IMEIs (possible spreadsheet error).
- Batch hypothesis falsified at available granularity.
- Key alphabet NON-uniform (uppercase bias, χ²-confirmed); 80-bit value
  uniform, bias lives in the encoding step. No timestamp/CRC structure.
- `61s.dat` = SIM PIN (4 digits), unrelated. Wiki mirrors in `docs/`.

### Closed avenues
zloader (sig bypass only), Z-Wheel (no key refs), modem EFS (NV only),
SMS remote injection (no modem-autonomous path), sibling MSM7201A
basebands (same SPC family), presence-only validation (dead: strcmp
exists), overflow via key file (bounded reads).

### `usb.key` (TripleOxygen recipe) — closed on 1.1.2
The wiki's empty-`usb.key`-on-SD trick is documented for **1.1.1**. The
firmware consumer of that file on 1.1.2, `fn~0x107639da` in `fs_hotplug.c`, is
**present but unreferenced**: zero `bl`/`blx` callers in the whole APPS text
range, no PLT slot, no pointer to it anywhere in the image, and it is not a
vtable method. So on 1.1.2 the check cannot run, and creating the file is
predicted to do nothing. Two earlier claims about it are retracted: the
"vtable method" reading (no such entry at `0x11459b08`) and "path composed at
runtime" (two complete literals are used). See `re/notes.md` §36g.

**↻ §40b: a third consumer is alive — in the AT table.** `0x103611EE` does
`adr r0,"/usb.key"` and is referenced exactly once in the image: the Thumb
pointer `0x103611EF` at `0x113D0950`, which is the AT entry **`+LCTUSBDISABLE`**.
Its success path ends in `[shell+0x54](3, arg, 0x7000)` — the same port-map hook
AUXSETTINGS uses. So the hotplug path is dead, but `usb.key` itself is not: it is
reachable from AT. Open: whether `0x112A116A` opens/creates the file or only
formats it for the log.

### Open avenues (need hardware or people)
See **`HARDWARE_TODO.md`** for the full list — it is organised by access tier
(A: SD/USB only → E: needs another person), gives each test a pre-registered
prediction and a reading for *both* outcomes, and records the dependency
order. Short version:

**Top hardware test:** locked console with `mcp/61u.key` removed, to test the
confirmed fail-open (§30e) on a path that is live by reference
(`bl @0x108d2694`). The reading is now unambiguous: success = `assign(0,
USB SER1)` applied (§40a); failure = the trigger never ran (§37a) or the
assignment was overwritten. **No static blocker remains on this route.**

AT write primitive: `AT+LCTUSBLOCK="<content>"` writes the content **verbatim**
into `/61u.key` — no keygen, no derivation. ⚠ **Which partition that is, is
unresolved** (`re/notes.md` §39b): §28d's "relative ⇒ internal mcp" inference
was downgraded, because this image addresses `lctsys` under `fs:/lctsys`,
`fs:/card0/lctsys` *and* `fs:/mcp/lctsys`, and `/61u.key`'s leading `/` means
"root of the current volume", which has no file backing. If the channel *is*
reachable without DIAG, and the target turns out to be the internal key, then
writing a chosen value there plus the same on the SD defeats
`strcmp(mcp, card0)` with no keygen. Two blockers, both hardware-only: which
volume `/61u.key` resolves to, and which port carries the parser. See
`HARDWARE_TODO.md`.

**↻ §40b adds a better sibling:** `+LCTUSBDISABLE` drives `/usb.key` and the
port-map hook directly, which makes "which volume" moot — the question reduces to
"does any port answer AT before DIAG". See `HARDWARE_TODO.md` test 2b.

All hardware-dependent work is tracked in **`HARDWARE_TODO.md`**, which also
records what a null result would and would not prove. Also open: EMAPPLET Memory Copy (no sig gate in copy
flow), Text Script auto-copy (DIAG-gated per wiki), DIAG fuzz pre-gate +
SPC defaults (`tools/diag_fuzz.py` ready), garbage-key confirm test
(`61u.key.bad`, predicts FAIL), JNE-crack (`04d1→00bf` at file
`0x80c864`, needs NAND write), EDL 9008 probe (top payoff if unfused),
more pairs/keys (Layo, Telegram), TecToy tool/DB leak, timing oracle
(impractical), UART pads, 1.1.x downgrade (no image).

See `re/notes.md` §16 for the ranked 14-vector attack surface map.

## Resources

- **TripleOxygen Wiki**: https://www.tripleoxygen.net/wiki/console/zeebo/61u.key
- **Spreadsheet**: https://docs.google.com/spreadsheets/d/1Rd9UGbUBCqipReINDDyM0gFQITxU_hE3l5IxNtlvLV8
- **GBAtemp thread** (SebaG20xx's strcmp discovery): https://gbatemp.net/threads/im-trying-to-figure-out-a-more-practical-and-easy-way-to-unlock-jailbreak-zeebo-consoles.653809/
- **NAND Images**: `~/projects/zeebo-lle/nand/` (symlinked in `firmware/`)
- **Z2Shell (SterTheStar)**: https://github.com/SterTheStar/Z2Shell — RE do shell
  Z-Wheel e exploit por arquivo de dados (`.qxm`/`.qxa`). Material reproduzível
  importado em `external/z2shell/` (licença em `PROVENANCE.md`, auditoria em
  `docs/z2shell_crosscheck.md`).

## License

Research/educational purposes only. Zeebo is abandoned hardware.
