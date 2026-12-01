# RE Notes — 61u.key validation

## 1. String references (APPS.bin, `firmware/strings_1.1.2_APPS.txt`)

| String | Line(s) | Meaning |
|--------|---------|---------|
| `fs:/mcp/61u.key` | 94917 | internal NAND key path, checked first |
| `fs:/card0/61u.key` | 94918 | SD card key path, checked second |
| `lctsys/61s.dat` | 124178 | related file read in same function |
| `/61u.key` | 124179 | **CORRECTED 2026-09-29**: not a validation/suffix match — it is the LCT **write** target of the `+LCTUSBLOCK` AT command (§28) |
| `lctsys/imsi.dat` | 124170 | IMSI provisioning file nearby |
| `fs:/mcp/lctsys/61s.dat` | 220729 | absolute 61s.dat path |
| `..\..\apps\LCTUtility\src\OEM_LCTSystemCtl.c` | 171491 | source file of validation logic |
| `Could not start AEECLSID_AUXSETTINGS applet` | 90811 | DIAG enable path via AUXSETTINGS |
| `cannot find card0 usb.key` / `we found the usb.key in card0` | strings_61u lines 220-221 | parallel `usb.key` mechanism, same card0 pattern |

No `61u.key` references exist in AMSS.bin (modem side) — validation is
ARM11/BREW-side only. AMSS has the WMS/QMI stack (SMS path) but no key logic.

## 2. Validation function (`re/thumb_61u_func1.asm`)

- **STATUS 2026-09-27: the old disassembly does NOT match this firmware.**
  Byte patterns from `thumb_61u_func1.asm` (prologue `b5f0 b083 4606
  2800 d107`, magic compares `9728 ff38 0b38`, etc.) have **0 hits** in
  `1.1.2_APPS.bin`. That slice (`/tmp/thumb_61u_func1.bin`, base
  `~0x1078c8d0`) came from a different firmware version or a carved
  region — its address numbering does not map to this file
  (`0x1078c8d0 - 0x10000000 = fileoff 0x78c8d0` = garbage bytes here).
  Treat it as a *structural reference* (control flow shape) only.
- What the slice suggests (unconfirmed): `IFILEMGR_OpenFile` → `IFILE_Read`
  via vtable → format check → DIAG enable via AUXSETTINGS. Two near-identical
  halves = the two key paths (`/mcp` then `/card0`). No crypto visible.

## 2b. Ghidra project (2026-09-27)

- Install: `~/projects/dkwdrv_hacking/ghidra_install/ghidra_12.1_PUBLIC`
  (Ghidra 12.1, Java 21). Project: `re/ghidra/Zeebo61u` (**673 MB,
  gitignored** — regenerate: import `firmware/1.1.2_APPS.bin` as ELF,
  run auto-analysis; scripts in `re/ghidra_scripts/`).
- Import: ELF loader, `ARM:LE:32:v8`, entry `0x10000000`, 14 program
  headers. Auto-analysis completed (~22 min headless).
- Strings located (Ghidra vaddrs = file offsets via `0x76000→0x1013a000` seg):

  | String | Ghidra vaddr | File offset |
  |--------|--------------|-------------|
  | `fs:/mcp/61u.key` | `0x108d08a4` | `0x80c8a4` |
  | `fs:/card0/61u.key` | `0x108d08b4` | `0x80c8b4` |
  | `/61u.key` | `0x10aff2e4` | `0xa3b2e4` | (§28: consumed via `adr` by `+LCTUSBLOCK`, unlike the validation cluster) |
  | `lctsys/61s.dat` | `0x10aff29c` / `0x11267a40` | `0xa3b29c` / `0x11a3a40` |
  | `OEM_LCTSystemCtl.c` | `0x10e9fc4a` | `0xddbc4a` |

- **Open problem: no code xrefs.** `getReferencesTo()` on all string
  addresses returns empty, and a raw LE32 hunt for the string vaddrs
  finds **0 hits** in the file — the code never stores absolute pointers
  to these strings. Trailing dwords after the strings (e.g.
  `0x1141e4f8` after `card0/61u.key`) look like struct/table entries:
  access is likely via struct offsets or `movw/movt` pairs, not literals.
- Next: disassemble with capstone over exec segments hunting
  `movw/movt` immediates for the string addresses
  (low16 `0x08a4`/`0x08b4`/`0xf2e4`/`0xf29c`/`0x7a40`, high16
  `0x108d`/`0x10af`/`0x1126`), then decompile hits with
  `DecompileAt`-style postScript.
- **LESSON (2.1 dead end, kept for method): raw pattern hunts failed twice.**
  First the prologue bytes were searched with swapped endianness
  (`b5f0...` instead of file order `f0b5...`); after fixing that, the
  `movw/movt` hunt drowned in dual-mode false positives (ARM decode of
  Thumb code, e.g. `ldr r4,[pc]`+`movs` misread as `movweq r4`). The fix
  was letting Ghidra (which knows instruction boundaries) do the hunt:
  `re/ghidra_scripts/Hunt61u.java` checks every instruction's outgoing
  refs against data windows. **Key trick: refs point at literal-pool
  CELLS (e.g. `0x108d08a0`), not at the strings** — that is why
  `getReferencesTo(string)` was empty.

## 2d. VERDICT — validation cluster decompiled (2026-09-27)

Decompilations: `re/decomp_61u_cluster.c` (7 functions, Ghidra 12.1).

| Function | Role |
|----------|------|
| `FUN_108d06ee` | File open/read helper (IFILEMGR-style vtable calls, 76B stack buffer) |
| `FUN_108d07a0` | Thunk passing key-path cell into BREW dispatcher |
| `FUN_108d08d0` | **Main validation**: alloc checks, event gate `0x97`/`0x10a`, AUXSETTINGS enable via vtable `+0x54`, cleanup |
| `FUN_108d0a96` | Config plumbing (vtable `+0x2c`/`+0x44`), selects event code `0x10a`/`0x97` by flag bits |
| `FUN_108d0c10` | Event-code switch (`0x6d 0x76 0x97 0xa9 0xcf 0xda 0x10a` + `0x10a`-family), vtable `+0x6c`/`+0x70` dispatch |
| `FUN_108d0d44` | Wrapper calling `0c10(..., 0x10a, 0x97, ...)` |
| `FUN_1014e902`/`e744` | Generic BREW dispatcher/forwarder (many callers, not key-specific) |

### 2d-i. CORRECTION 2026-09-27 — content IS compared (SebaG20xx, GBAtemp)

External RE (SebaG20xx, GBAtemp post #9) found the function we missed:
Ghidra never created functions in `0x108d07b0–0x108d08d0`, and we never
looked there. Forced-Thumb disassembly (`DumpThumb.java`) confirms
byte-for-byte (`re/gap_108d07c0_thumb.txt` if saved):

```
108d081c  push {r4,lr}              ; check_61u_key
108d081e  adr r0,[mcp_path]         ; "fs:/mcp/61u.key"
108d0820  bl resolve_test
108d0826  beq card0_check           ; mcp resolves -> continue
          ; FAIL-OPEN: mcp missing:
108d0828  movs r1,#6 / movs r0,#0 / blx result_setter  ; SUCCESS(0,6,ptr)
108d0834  adr r0,[card0_path] / bl resolve ; card0 must resolve (bne fail)
108d083e  adr r0,[mcp]  / bl FUN_108d06ee  ; read mcp  -> [r4+4]
108d0848  adr r0,[card0]/ bl FUN_108d06ee  ; read card0 -> [r4+8]
108d0850  null-check both
108d085a  mov r1,r0(card0) / mov r0,r2(mcp)
108d085e  blx strcmp                ; CONTENT COMPARED mcp vs card0
108d0862  cmp / bne fail
108d0866  movs r1,#6 / blx result_setter  ; MATCH -> SUCCESS(0,6,ptr)
108d0870  movs r1,#0 / blx result_setter  ; all other failures
```

Consequences (our old "no content check" verdict was WRONG):
- Validation = SD content must STRCMP-equal internal content. Our
  `61u.key.bad` (`AAAAAAAAAAAAAA`) will FAIL (≠ internal key) — test
  still worth running as confirmation, expectation flipped.
- **Fail-open explains the Hospital**: missing internal key → SUCCESS
  path → removing `mcp/61u.key` = permanent DIAG. Mystery solved.
  **CONFIRMED at instruction level (§30e)**: an unresolvable `mcp/61u.key`
  makes the resolve helper return `0x0d`, and `check_61u_key` reports code
  **6** — the same code the strcmp-equal path reports. Only "opened but NULL"
  and "strcmp mismatch" report code 0. (§30e also records a false start here
  and what the full chain is.)
- Keygen algorithm STILL TecToy-side (compare is mcp-vs-card0, never vs
  recomputed value; provisioning code absent from firmware). Unchanged.
- Timing side-channel is REAL (strcmp bails at first mismatch byte;
  SD content fully attacker-controlled) but impractical (ns diffs inside
  full boot; needs electrical probing at the compare). Documented,
  not pursued.
- Minor discrepancies vs our decomp: Seba reports heap fileSize+1 reads;
  our `06ee` decomp shows 76B stack + small mallocs — decompiler
  imprecision or a second read path; structure (not allocs) is what
  matters and it matches.
- **Stress-test 2026-09-27 (ours): resolve = `OEMFS_Test(%s)`** (log
  string at `0x10af1648`; literals are OEMFS structs). Polarity
  CONFIRMED: Test→0 continues to card0; nonzero (unresolvable, `0x0d`)
  → early `report(0,6)` = **fail-open**, same code as a strcmp match. Call chain verified to import-stub level
  (`bl`→ARM veneer `109834c8`→wrapper `11155860`→PLT-like `11133a60`).
  `result_setter@1079e4a0` = import thunk (PLT slot → `0x103693e8`;
  semantics still structural: match → `(0,6,ptr)`, other fails →
  `(0,0,ptr)`; **what the receiver does with 0 vs 6 is what settles
  fail-open, and that is still undecoded**).

## 2e. ARM11↔ARM9: validation is ARM11-only (2026-09-27)

- Cluster callees fully identified: BREW dispatcher (`1014e902`),
  apps-heap alloc/free (`10d6f944`/`11155878`, both via `112f41c0`
  allocator family), memset-like (`107c5c54`), event utils
  (`1014e89c`/`e744`/`e5f2`), ISHELL/IFILE vtable calls. **No
  WMS/ONCRPC/SMD/QMI among them.**
- `oncrpc`/`smd_*`/`modem` strings (e.g. `oncrpcsvc_auth.c` @
  `0x101a8650`, `smd_bridge_mtoa_svc.c` @ `0x1017dc30`) are referenced
  only from modem-client code (e.g. `FUN_101a849a`) — zero refs from the
  `0x108d0xxx` cluster (`RefsTo.java` with caller-range filter).
- `/mcp` + `/card0` are apps-side EFS/SD; AUXSETTINGS is an ARM11 BREW
  applet; DIAG USB mapping is apps-side. The modem is not in the loop.
- Residual: vtable targets resolve at runtime, so this is strong
  static evidence, not a proof. But there is zero positive evidence of
  modem involvement.
- Consequence for Phase 5: binary-SMS delivery (modem→RPC→ARM11) remains
  a valid *delivery* path for a key file, independent of validation.

## 2c. Old slice details (superseded, kept for control-flow shape only)

- Below describes `thumb_61u_func1.asm` in its *own* numbering
  (`~0x1078c8d0`, base `0x10000000`). None of these addresses or bytes
  occur in `1.1.2_APPS.bin` — do not cite them as locations.
- Prologue `push {r4-r7,lr} / sub sp,#12`; repeated BREW-style error branches
  calling `0x1083f22c` (likely `DBGPRINTF`/`AEECLSID` log) then cleanup via
  `0x1083f2d0` (release) / `0x1083f2c0` (alloc) — classic IFILEMGR open/read
  scaffolding, not crypto.
- Two near-identical halves: first uses struct offset `+44` (`0x2c`), second
  `+40` (`0x28`) — the two key paths (`/mcp` then `/card0`). Each half:
  open file → null checks → `IFILE_Read` via vtable (`ldr r3,[r2]; blx r3`)
  → validate buffer → enable DIAG via AUXSETTINGS vtable call (`+84 = 0x54`).
- Magic event codes compared as halfwords: `0x97`, then `0x97-0xFF-0x0B`;
  second half: `0xA9`, then `0xA9-0xFF-0x24`. These gate the AUXSETTINGS call.
- Verdict (slice only, unconfirmed on 1.1.2): the function checks key
  **presence + format**, then enables DIAG USB SER1 until reboot. No
  RSA/ECDSA/HMAC verify visible — the key↔console binding (if any) lives
  in the TecToy-side keygen tool (not in firmware).

## 3. Dead end: `re/thumb_61u_validation.asm`

- Disassembly starting at `0x10bff2f5` is **misaligned garbage**
  (`movs r1,r1`, `strh r0,[r0,#32]` …) — that address is mid-instruction,
  not a function entry. The PLAN.md reference to `~0x10bff2f5` as a "second
  ref" should be re-derived from the `61u.key` string xrefs in Ghidra
  (see §2b — currently zero resolved xrefs).

## 4. EFS2 / `61s.dat` status

- **CORRECTION (2026-09-27, wiki mirror): `61s.dat` is the SIM PIN, not key
  material.** TripleOxygen wiki (`docs/tripleoxygen_wiki_61s.md`): "Este
  arquivo contém o código PIN do SIM card de seu Zeebo. É um arquivo de
  texto contendo um número de 4 algarismos." It is read by nearby SIM code
  (`dsatparm.c`, next to `lctsys/imsi.dat`), not by the key check. Earlier
  "hash/salt/state" guesses in PLAN.md/README.md are retired.
- `nand.py` model (zeebx-emu): dirent `ref` indexes a `u32` page table;
  confirmed for `tectoy.ttf` (13/94 pages match known copy at base
  `0x4c23104`, then diverges — old generation; current map = base + journal).
- Raw scan of `firmware/part_EFS2APPS.bin`: **18 copies** of the `61s.dat`
  dirent, all with `ref=0x1bff8`. At the known table base the entry is
  `0xffffffff` (deleted). Content not recoverable from this generation.
- Prior recovery attempt lives on the SD card at
  `/media/.../zeebo/ROMs/debug_nand/_efs2_recovered/` (`efs2_tree.txt`,
  `chain_manifest.tsv`, dated 2026-09-11): `/lctsys` node found
  (`inode=0x67`) but with **no children recovered**; `mcp/` and `card0/`
  extractions are empty. Note: that tree maps `inode 0x1bff8` to
  `/mif/flixfile.dat` — generations are mixed, so inode↔name is not 1:1.
  No further EFS2 work planned: the file is just the SIM PIN.
- **Data scarcity explained** (hospital wiki): on unlock, the Hospital
  *removes* the `61u.key` so DIAG stays always on. Keys exist only on
  still-locked consoles and are harvestable solely via JTAG — hence ~10
  known pairs. Target locked-console owners (Telegram groups), not owners
  of already-unlocked consoles.
- Wiki mirrors archived in `docs/tripleoxygen_wiki_{61u,61s,diag_port,usbkey}.md`
  (source: `~/projects/zeebo/research/sources/tripleoxygen-wiki/`).

## 5. Data findings (10 pairs + 3 unpaired keys + 2 unpaired IMEIs)

- All BR IMEIs share TAC `35580002`; MX unit is `SQAAF…` hardware.
- Serial layout (observed): `[0:5]` plant (`BQAAF`/`SQAAF`) +
  `[5:16]` batch (`0150B215810`, `0150B214810`, `0250B212005`) +
  `[16:]` 7-digit unit sequence.
- Duplicate key `3ulp223EpFKhDT` for IMEIs `…098020`/`…084657` (common IMEI
  prefix 10 chars, common serial prefix 16 chars). Per Moon Sarito this may
  be a spreadsheet error — do NOT build on it.
- Batch hypothesis falsified at available granularity: unit prefix `24`
  maps to 4 different keys, prefix `18` to 2 different keys
  (`python3 tools/stats.py data/spreadsheet.csv --serials`).
- All IMEIs pass Luhn; keys are 14-char `[A-Za-z0-9]`, ~39/62 symbols used,
  no fixed per-position prefix (n=10, descriptive only).

## 6. Z-Wheel dead end (2026-09-27)

- `z-wheel-tt_game_info.db` / `z-wheel-asset_cache.db` (`~/.config/zeebx/cache/`):
  pure game catalog (`GAMEINFO(game_id, class_id, playcount, ...)`, 59 rows;
  `ASSETS(owner, dslid, type, version, path, ...)`, 114 rows). No keys,
  no unlock data.
- `tectoy.mod` (Z-Wheel binary, `mod/274755`, 2011): reads IMEI via
  `Util_GetConsoleIMEI(D)` and sends it as HTTP header `X-ZEEBO-IMEI:`
  (server-side account/DRM). **Zero `61u`/unlock/DIAG/AUXSETTINGS refs.**
  Z-Wheel never touches the key path — dead end for keygen, but confirms
  IMEI is readable from any BREW app (does not help: validation never
  reads it either).
- Modem EFS2 partition (5.5MB, 95 names via `nand.py nomes`): numeric NV
  items + `nvm`, **no `.db`, no `61u`/`61s`, no `lctsys`**. Nothing
  key-related on the modem side either — consistent with §2e (ARM11-only).
- Remaining SQLite on dumps (`tt_prefs.db` 401 gens, `tt_dlqueue.db` 400
  gens, both EFS2APPS): Z-Wheel prefs/queue family, same journal-replay
  blocker as `61s.dat`, low expected value. Not pursued.
- Live `tt_prefs.db` from zeebx emulation (`~/.config/zeebx/.../mod/274755/`):
  `PREFSINFO(name, strValue, dwValue, flags)` with UI prefs/alarms/points,
  no key material. Bonus artifact: `CreditServerURL =
  https://aquila.tectoy.com.br:8443/WSM/wsm?wsdl` (dead TecToy server).

## 7. Algorithm review — what we missed (2026-09-27)

Exhausted so far with NULL results: pairwise shared substrings ≥3 (none),
key-as-base62 vs IMEI numeric relation (random-looking mods), HMAC/SHA1
with 16 secrets, short salts, CRC32-substring probe, serial/IMEI prefix
grouping (falsified), Luhn (all pass, uninformative).

**The anomaly we overlooked: the key alphabet is NOT uniform.**
n=13 keys (182 chars): 40/62 symbols used vs 58.8 expected under uniform;
χ²=185 (df=61, 0.1% critical ≈100). Class split U/L/D = 101/47/34 vs
76.3/76.3/29.4 expected (χ²=20, df=2, 5% critical 6.0). Uppercase-heavy,
lowercase-starved. Missing: `57RSUXcdegijkmnoqrstvw`.
- NOT transcription bias: raw console files alone (n=3, 42 chars) show
  U/L/D = 26/10/6 (62% upper) — same direction, stronger.
- Positional (n=13): pos7 = 10U/0L/3D, pos12 = 11U/0L/2D (zero lowercase);
  P ≈ 0.001 each under uniform. pos1/pos6 lean lowercase. No fixed
  segments, no shared substrings — so NOT a structured multi-part format,
  just a biased draw.
- Rules out: uniform CSPRNG mod 62, uniform base64-filter, hex-digest
  remap (would lack G–Z/lowercase mix we DO see). Compatible with: custom
  PRNG with a biased/duplicate-heavy pool string, range-limited RNG +
  alnum filter (no exact range fits yet — digits present rules out pure
  A–y ranges), or factory tool quirk. Cause unknown.
- Does NOT advance IMEI→key derivation (no IMEI correlation found), but
  it is the first positive structural fact about the generator: any
  proposed algorithm must reproduce the uppercase bias. Confirm with more
  raw keys; the TecToy tool (Phase 4) would settle it instantly.

### 7b. Byte-domain analysis (2026-09-27, answers: timestamp? hash? strcmp?)

- Every key (13/13) decodes as base64 (`key+'=='`) to **exactly 10 bytes**.
  So a key = 80-bit value in a 14-char text encoding (padding stripped).
  Necessary-not-sufficient (any 14 alnum chars decode so), but it frames
  analysis in the byte domain.
- **Timestamp DEAD**: base62(key) as unix time (full/low32/high splits) →
  scattered dates 1976–2103, nothing in production years 2009–2011.
- **Byte stats = uniform random**: 65/130 high-bit bytes (50%), 0 zero
  bytes (n.s.), 101 distinct values ≈ 102 expected for 130 uniform draws.
  No CRC16 (CCITT-F/XMODEM) of first8 == last2. First bytes show no BCD
  IMEI structure. → **the 80-bit VALUE is uniform; the uppercase bias
  lives entirely in the ENCODING step** (bytes→chars).
- Encoding constraints collected: no `+/` ever (p≈0.003 if standard
  base64 → ruled out); first-char spread covers A–y (rules out base62 of
  the 80-bit integer, which forces first char ∈ A–F); per-chunk
  (base64-like, 6 bits/char) with a biased 64-entry table fits all
  observations, exact table unknown.
- Net: value = factory RNG 80 bits (+ DB, theory (b) strengthened);
  encoder = custom biased table. Neither is recoverable from firmware.
- **strcmp/file-lock in cluster: NONE.** Zero strcmp/strcpy/strlen/memcmp
  in all 7 decompiled functions. File ops are READS only
  (`FUN_108d06ee`: IFILEMGR-style open + 76B-stack-buffer read);
  **nothing in firmware WRITES `61u.key`** (factory-provisioned).
  ⛔ **REFUTED 2026-09-29 (§28): `+LCTUSBLOCK` writes `/61u.key` via the
  FS/RPC client at `0x10aff100`.** "Factory-provisioned" still holds for
  the *keygen* (no generator in the image) but not for the *write*.
  The only "lock/unlock" is the DIAG USB SER1 mapping via AUXSETTINGS
  (+0x54); no latch, no state file. Residual (thin): the read buffer is
  passed opaquely INTO the AUXSETTINGS call — AUXSETTINGS itself was not
  decompiled, so a content check there cannot be excluded statically;
  against it: 1.1.1 empty-`usb.key` precedent + no string ops anywhere
  in the cluster. Hardware garbage-key test settles it.
- User gut SUPERSEDED 2026-09-27: filename+location is NOT the whole
  trigger — SD content must strcmp-equal the internal key (§2d-i).
  Presence-only is DEAD; garbage-key test now predicts DIAG OFF.

## 8. zloader bypass analysis (2026-09-27)

## 9. DIAG race + unauthenticated-command fuzzing (2026-09-27)

Source: r/SBCGaming thread (UmaBatataFrita, ~2024):
`reddit.com/r/SBCGaming/comments/1c9y3po/...`
- RevSkills without key: crashes (expected — port not mapped).
- **DFS Port Manager occasionally "enters" the Zeebo at boot** (rare,
  timing-dependent) but yields no file access. Assessment: USB-level
  enumeration race (port visible before/while validation gates it), NOT
  authorization — the DIAG protocol layer still refuses. Still interesting:
  indicates a boot window where the port exists but the gate hasn't
  decided. A serial sniffer comparing failed vs "entered" sessions
  (commenter's suggestion) could reveal whether any command is honored
  pre-gate.
- Old Qualcomm drivers work (YUGA/Qualcomm naming irrelevant).
- Confirms independently: 1.1 + empty `usb.key` works, 1.2 doesn't,
  JTAG extracts or deletes the key.
- **New hardware-test avenue (no key needed, needs locked console + USB):**
  fuzz unauthenticated DIAG commands (VER, password/SPC-family with
  defaults like `000000`, EFS dir list) via QPST/QXDM or raw DIAG frames,
  especially inside the boot race window. CDMA-phones heritage (BitPim,
  LG VX9200 tools in `firmware-dumps/`) gives the command vocabulary.
  If any privileged command answers pre-gate or with default password,
  DIAG opens without keygen AND without JTAG.
- Modem evidence (AMSS strings): `SPCAuthKey`/`sPCAuthKey` NV items and
  "Password length mismatch between DIAG and CM" — SPC/password auth
  EXISTS in the modem DIAG; defaults untested. Also
  `gsdidiag_verify_pin` (SIM PIN via DIAG) present.
- Tool: `tools/diag_fuzz.py` (UNTESTED live): QCDM framing (CRC verified
  `0x29B1`, escape roundtrip self-tested), probes VERNO/ESN/0x3A +
  SPC/PASSWORD defaults (`000000 123456 654321 111111 123123`),
  `--dry-run` printable now, live mode needs pyserial + locked console.
  Response classes: valid vs `0x13` BAD-CMD vs TIMEOUT; anything else = lead.
- Fuzz-target shortlist (2026-09-27, verified 2026-09-27):
  `AT$QCDMG` on Modem interface (real Qualcomm cmd, DM-mode switch —
  generic, unconfirmed on Zeebo); DIAG SPC/password with `000000`/`123456`;
  `DIAG_VER_F`, EFS `opendir`/`readdir` pre-gate; download-mode `0x3A`
  (already known-good post-gate per KNOWLEDGE.md — try pre-gate).
- Tool inventory (verified): Zeebo-specific = RevSkills, Zeebx Emu,
  Open Zeebo Project (JTAG extraction). Generic Qualcomm/BREW ecosystem
  (usable vocabulary, not Zeebo tools): QPST/QXDM, `AT$QCDMG`,
  Brew-OS-Parser (forensics on BREW phone dumps), Brew Bot (API QA),
  Melange (Android BREW emu, no Zeebo GL support). Unrelated:
  `qualcomm_gbl_exploit_poc` (modern ABL/UEFI, not MSM7201A).

- zloader (`~/projects/zloader-build`, OpenZeebo 2012) = custom bootloader +
  NAND block patcher (`main.c`: find 16-byte pattern in flash → verify block
  SHA1 → `memcpy` patch → rewrite block; user confirms via power button/LED).
- Patch content (`zloader/patch/*.c`, per version incl. 1.1.2): 16-byte
  **code-signature-check bypasses** (conditional → unconditional branch,
  e.g. `\xc0\x46\x0e\xaa…` → `\x00\x25\x7d\xe0…`). No `61u`/DIAG/AUXSETTINGS
  refs anywhere in the tree (only unrelated `smem.h` DIAG-err defines).
- Conclusion: zloader neuters CODE SIGNING (run unsigned homebrew), it does
  NOT touch 61u.key validation. The Hospital's "DIAG always on" comes from
  elsewhere (patched APPS or key removal side-effect), not zloader. zloader
  is therefore **irrelevant to keygen** — closed as an avenue.

## 10. zeesms — Guilherme's SMS app (2026-09-27)

Source: `~/Downloads/Telegram Desktop/zeesms.zip` (287KB, src + status.md,
2026-09-26). Working BREW SMS send/receive (ISMS, `AEESMS_TYPE_TEXT`).
- Receives via `ISHELL_RegisterNotify(... AEECLSID_SMSNOTIFIER ...)` →
  `EVT_NOTIFY` → `ISMS_ReceiveMsg()`; handles `_SZ`/`_WSZ`/**`_BINARY`**
  payloads (`MSGOPT_PAYLOAD_BINARY` → raw bytes). **Binary-SMS receive
  at BREW level is proven working.**
- Writes files via IFILEMGR (`inbox.dat`, `smsdiag.txt`, app-relative;
  MIF privs `PLFile|PLNetwork|PLTapi`).
- **Phase 5 refined into two paths:**
  - (a) BREW-app receiver: binary SMS → app → `IFILEMGR_OpenFile(...,
    _OFM_CREATE)` the key file → reboot → DIAG. Needs the receiver
    INSTALLED → needs unlock/signing → useless against locked consoles
    (post-exploitation persistence at best).
  - (b) Modem-autonomous: special SMS (WAP-push, OTA, FOTA?) acted on by
    ARM9/AMSS itself, no app involved. Only path that works on LOCKED
    consoles. Requires AMSS WMS RE (`wms_msg_do_write` — what/where does
    it write? `wms_cfg_check_wap_push_message` behavior?). AMSS.bin
    imported + analyzed in `re/ghidra/` (same project); WMS targets
    (`wms_msg_do_write`, `wms_cfg_check_wap_push_message`, `SPCAuthKey`)
    strings located, xrefs pending.
- ONCRPC bridge (from zeebo-lle `data_services_net_rpc.md`, VERIFIED):
  WMS = `wms_svc.c`/`wms_clnt.c`, callback `0x31000003` (AMSS) / calls
  `0x30000003` (APPS) over SMD `RPCCALL`/`RPCRPY` channels. So APPS↔modem
  SMS transport exists both directions; incoming-SMS fan-out on a LOCKED
  console (which clients are registered besides stock apps?) is the open
  question for path (b). AMSS "unable to register" ONCRPC sites resolve
  in Ghidra (e.g. `FUN_16e4232e`); WMS log-string refs mostly absent
  (dead strings or computed refs) — deeper modem-task RE deferred until
  hardware exists to test against.

## 11. SDK cross-reference (2026-09-27)

SDK: `zeebo-emulator/testkit/shadow_inc/` (BREW 4.0.2) + `research/docs/sdk-extract/`.
- `DAT_108d089c` = `0x01001003` = **`AEECLSID_FILEMGR`** (`AEEClassIDs.h:64`).
  `FUN_108d06ee` creates the FileMgr instance — file-open helper confirmed
  by symbol, not just shape.
- ISHELL vtable mapped from `AEEIShell.h` (CreateInstance `+0x0C`,
  GetHandler `+0x84`, …). Cluster's `*(param_1+0x30)` calls at `+0x2c /
  +0x44 / +0x54 / +0x6c / +0x70 / +0x80` do NOT match ISHELL arg patterns —
  that object is a custom (LCT?) interface, identity open. REX/OKL4 sources
  (`zeebo-lle` notes reference) not yet mined for modem-task patterns —
  left for the AMSS round with hardware.

## 12. REX/OKL4 mining + non-ISHELL calls verdict (2026-09-27)

## 13. EMAPPLET + microkernel dumps (2026-09-27)

- Microkernel source (2nd copy, outside zeebo-lle):
  `~/projects/zeebo_weird_os/build/okl4-zeebo/okl4-2.1.1-fix7/`
  (6.8MB: `arch/ iguana/ pistachio/`; no REX inside — REX lives in
  zeebo-lle `refs/`). Same version as zeebo-lle notes. Infra, not target.
- **EMAPPLET confirmed in firmware** (`..\..\apps\EMApplet\EMApplet.c`,
  27 hits in APPS strings): `EMApplet_Memcpy` (incl.
  `CopyBrewAppletsIntoModEnand`), `EMApplet_Format Enand`,
  `EMApplet_CheckEnandFile/Test_SDCard`, LED/TV-out forms. Engineering
  applet reachable by button combo (ZL+Cima+3+Home per community; same
  combo shows IMEI per Moon Sarito) — NO key needed to OPEN it.
- **New hardware-test lead**: if `EMApplet_Memcpy` (SD→NAND,
  "Memory Copy installs unsigned apps" per briefing) skips signature
  verification, locked consoles accept unsigned content with NO key and
  NO DIAG. Test (Layo/OLX console): SD with `/mif`+`/mod/app` layout →
   EMAPPLET → Memory Copy → reboot → check. Caveat: briefing nests it
   under Field Test (DIAG-gated) — verify whether reachable directly.
- **Decompiled (2026-09-27): NO signature gate in the copy flow.**
  `FUN_10359fec` = pure byte-copy (open src mode 1 / dst mode 2-or-4,
  0x1e00-chunk read `+0xc` → write `+0x14`, byte-count verify, cleanup).
  Caller `FUN_1035a14a` = path builders + dir Test/MkDir (`+0x1c`/`+0x10`)
  → calls `59fec`. No crypto, no `.sig` handling in the flow. If the
  UI/form layer adds no check upstream, Memory Copy installs arbitrary
  SD content to NAND on a locked console — highest-value hardware test
  after the garbage-key test.
- LCT source: NONE on disk (openzeebo-repo has only zloader + python
  tools). Decompilation is the only source-level view; scripts:
  `WinHunt.java`, `RefsTo.java`, `DecompileAt/Raw.java` (all tracked in
  `re/ghidra_scripts/`).
- **Deep-dive (2026-09-27): literals resolved, no sig anywhere.**
  `DAT_1035a304` = `0x01001003` (FILEMGR again); `...308` = `0x1e01`
  (copy buffer size); `...30c/31c` = small event codes; `...310` = `'/'`
  (path builder); `...314/318` = log-string pointers. Callers of
  `1035a14a`/`59fec`: NONE (event-driven, like the key cluster).
  All 7 `.sig` occurrences in the binary resolve to UNRELATED functions
  (`1086893c`, `1098f380`, `10d4e9a4`) — zero in EMApplet code
  (`0x10359xxx–0x1035bxxx`). The copy engine AND its caller never touch
  signatures; a `.sig` gate could only hide in the event-driven form
  layer, untraceable statically without the event table. Hardware test
  stands as the decider.
- Briefing context (unverifiable locally, harmless): LCT=Longcheer ODM,
  internal names W800/Genie; JTAG = 10 pads, 2.6V dongle.

- REX RTOS surface fully known (`zeebo-lle/docs/rex-abstraction-layer.md`,
  from QSC1110 AMSS leak `refs/rex_qsc1110.h`): tasks (`rex_def_task`),
  signals bitmask (`rex_wait/set/clr_sigs`), timers, `oncrpc_rex.c` bridge.
  OKL4 2.1.1 source + ARM build in `refs/`. Relevance to keygen: NONE —
  validation lives at BREW level, above REX. Useful only for the deferred
  AMSS modem-task round (WMS dispatch runs as REX tasks).
- Non-ISHELL calls: `AUXSETTINGS`/`LCTUtility` absent from SDK headers AND
  `ZeeboDeveloperGuide0.97.md` — internal Longcheer OEM interface,
  unnameable from public sources. Slots stay structural
  (`+0x54` = DIAG-enable entry by behavior). Naming needs OEM source or
  runtime tracing on a live console (JTAG/DIAG) — parked.

## 14. SMS-hack proposal verdict (2026-09-27)

- Incoming SMS lands in modem NV store (`/sms/nv_gw_msg_data`,
  `/sms/nv_gw_msg_header` — modem EFS, NOT apps EFS) + client notify.
  No FOTA/OMA-DM/OTA-provisioning strings anywhere in AMSS.
- WAP push is detected and ROUTED (`WAP Push Message Detected! Routes
  Changed`, `wms_cfg_check_wap_push_message`) — to a push client
  (browser), never to a file write. No handler writes apps-EFS paths.
- **Verdict: modem-autonomous SMS→key-file has NO identified mechanism.**
  On locked consoles nothing converts an incoming SMS into
  `fs:/mcp|card0/61u.key`. Remaining theoretical: parser mem-corruption
  in SMS/WAP-push parsing (other phones had such CVEs) — needs deep RE +
  fuzzing + hardware + luck;   parked, not pursued.
- Standing remote/physical vectors (in value order): garbage-key SD test
  (FAIL predicts strcmp-confirm), EMAPPLET Memory Copy (unsigned install?),
  DIAG fuzz pre-gate, JTAG (certain, invasive).

## 15. Sibling baseband: HTC Dream radio (MSM7201A, 2026-09-27)

- Downloaded `ota-radio-2_22_19_26I.zip` (9.1MB) from archive.org
  (`HTC_Dream_Archive`; Dream = MSM7201A, same chip). `radio.img` 21MB
  raw + ELF@0x280080, AMSS strings present. Archived at
  `.../zeebo/firmware-dumps/ota-radio-2_22_19_26I.zip`.
- Same Qualcomm code family: `SPCAuthKey` + "Password length mismatch
  between DIAG and CM" verbatim as in Zeebo AMSS. No new SPC defaults
  visible in strings. NOT imported to Ghidra (same-family dup of our
  AMSS; burn the analysis time only if fuzzing stalls for vocabulary).
  Also available in same archive: `Radio_Dream_RC33`, `Radio_Sapphire`
  (HTC Magic = MSM7201A too).
- All three pulled + strings-compared (2026-09-27):
  `Radio_Sapphire_2_22_19_23.zip` + `Radio_Dream_RC33_1_22_14_11.zip`
  archived in `firmware-dumps/`. All share SPC machinery verbatim
  ("SPC CODE: Verified and valid" / "Not Verified", SPCAuthKey,
  password-mismatch). DIAG string diff Dream-vs-Zeebo = peripherals only
  (GPS diag, dancing-ports, QDSP) — no new unlock-relevant commands.
  No Ghidra import: same-family dup confirmed, diminishing returns.

## 16. Attack surface map (2026-09-27, post-correction)

Model: `check@081c` = resolve mcp → resolve card0 → read both (heap
fileSize+1, memset, bounded read — **no overflow**, verified in `06ee`
decomp; TOCTOU not exploitable, boot-time single-thread) →
`strcmp(mcp,card0)` → RDevMap RPC (`rdevmap_clnt.c`) → port map. ⚠ the
  "SUCCESS(0,6)" reading is **retired as a local code** (§32c/§33a): nothing
  branches on r1 here — it is RDevMap RPC argument 2.
  Fail-open iff mcp unresolvable — CONFIRMED: resolve failure yields report
  code 6, identical to a strcmp match (§30e).

| # | Vector | Needs | Status |
|---|--------|-------|--------|
| A1 | Correct key on SD | keygen/DB | BLOCKED (secret TecToy-side) |
| A2 | Garbage key (`61u.key.bad`) | locked console+SD | Predict FAIL; run as strcmp confirmation |
| A3 | Timing oracle via SD bytes | ns-precision boot timing | REAL but impractical; parked |
| A4 | Oversize/malformed key file | SD only | DEAD (bounded heap reads, verified) |
| A5 | EMAPPLET Memory Copy unsigned install | button access, Field-Test gating TBD | OPEN, high value |
| A6 | EMAPPLET overwrite `mcp/61u.key` + matching SD | dst-path control (form-built paths; shared builders `1079bff4/101d7f48`, form layer untraceable) | UNKNOWN, needs hardware |
| B1 | Delete/corrupt mcp key (fail-open) | EFS write (DIAG/JTAG/A6) | PROVEN structurally; needs a writer |
| C1 | DIAG fuzz pre-gate (race) | USB + locked console | OPEN (`diag_fuzz.py` ready) |
| C2 | SPC/password defaults | USB + locked console | OPEN (SPC machinery confirmed in AMSS) |
| D1 | zloader sig bypass | flash write (download/JTAG) | Works, but ≠ DIAG unlock |
| D2 | EDL 9008 (Seba #7) | USB cable + edl client | OPEN, cheap probe: if secure boot unfused → read/write NAND → patch strcmp directly (no keygen needed). Highest payoff-per-cost after A2 |
| D3 | Secure-boot fuse state | EDL probe or boot RE | UNKNOWN; qcsbl_auth entry located (§17) |
| E1 | TecToy tool/DB leak | luck/contacts | OPEN, highest payoff |
| E2 | More pairs (Layo/group) | people | OPEN |
| E3 | Duplicate `3ulp223` resolution | 03labs/Moon | OPEN (error vs reuse changes nothing structurally now) |
| F1 | SMS remote injection | — | CLOSED (§14: no modem-autonomous path) |
| G1 | JNE-crack (`bne@0864`→NOP, 2 bytes, file `0x80c864`) | NAND write to APPS code (download/JTAG/EDL); brick risk if APPS sig-verified | OPEN, exact bytes in §18 |
| G2 | Text Script auto-copy (`.dat` trigger) | SD + locked console; DIAG-gating TBD per wiki | OPEN, recipe in §19 |
| G3 | 1.1.x downgrade (empty `usb.key`) | 1.1.1 image + flash path (neither on disk) | PARKED |
| G4 | UART console (gpio45/46) | physical probing | OPEN for info/boot logs |

## 17. Boot chain: APPSBL/QCSBL/OEMSBL + auth entry (2026-09-27)

## 18. JNE-crack patch (2026-09-27, classic conditional-flip)

- Veneer `0x109834c8` is the SHARED libc strcmp (20+ callers) — do NOT
  patch it. Patch OUR call site only:
- **P1 (recommended, 2 bytes)**: `0x108d0864` (`bne →fail`) → NOP.
  File offset `0x80c864`: `04 d1` → `00 bf`. Effect: strcmp result
  ignored. ⚠ the "SUCCESS(0,6)" reading is **retired** (§32c) — the callee
  (`rdevmap_clnt.c`) does not *branch* on r1; it ships it as RDevMap RPC
  argument 2. 0 and 6 are different calls, just not a local pass/fail.
- P2 (1 byte, **assumption now dead — see §32c**): `0x108d0870` `movs r1,#0`
  → `movs r1,#6`. File `0x80c870`: byte `0x00`→`0x06`.
- P0 (4 bytes, equiv. to P1): `0x108d085e` BL-strcmp → `movs r0,#0; nop`
  (`b2 f0 34 ee` → `00 20 00 bf`). File `0x80c85e`.
- Single patch point suffices (one strcmp for both paths; gate at 08d0
  is event-only).
- **Delivery is the whole problem** (patch is trivial): needs NAND write
  to APPS code region — download mode / JTAG / EDL-unfused / EMAPPLET
  (only if it reaches raw APPS blocks, unlikely: app-level copy).
  Brick risk: if OEMSBL verifies APPS signature post-patch the console
  won't boot — zloader precedent (survives its own patches) suggests
  feasible, NOT proven for this spot. Test order on hardware: garbage-key
  (safe) → EDL probe → patch (last, JTAG recovery nearby).

- Partitions extracted (`nand.py`): APPSBL/QCSBL/OEMSBL1/OEMSBL2.
  APPSBL+QCSBL imported+analyzed in `re/ghidra/` (binary ARM LE base 0).
- APPSBL (384KB): secboot QCSBL flash-loader (`qcsbl_flash.c` debug paths,
  `0:APPS` labels); 97 strings, NO crypto/fuse strings — loader, not checker.
- QCSBL (256KB): **`qcsbl_auth.c` found**; `FUN_0000a41c` = auth entry
  (calls `FUN_0000d368` → `FUN_0000d220` verify, returns 0/1/2).
  Verify primitive + fuse gating NOT yet traced — that is a full
  secure-boot RE project of its own.
- OEMSBL1/2: "Skipped sbi verify since no callback provided" — verify
  skippable when callback NULL (worth remembering for EDL work).
- Scope verdict: boot-chain RE answers Seba #7's fuse question but does
  NOT advance keygen (validation is BREW-level, above secure boot —
  patching it never touches the boot chain). Parked; Ghidra programs kept
  for the EDL/fuse round if hardware arrives.

## 19. Text Script / factory auto-copy mechanism (2026-09-27)

Community claim (Moon Sarito + GBAtemp dev): a Notepad text script on SD
installs mifs+mods on ANY Zeebo, no key. Firmware says the skeleton is REAL:
- Trigger: `fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat`
  (single occurrence, file `0xa1f09` → vaddr `0x10165efa`).
- Same struct: `/mif`, `/mod` dir names + data dwords + `LCT_DebugMemo` tag.
- Logs: `fs:/mcp/lctsys/sdautocopy.log` (+`_back.log`).
- Nearby: `FUN_10165dea` (log/notify helper, no callers — event-driven,
  like everything in this binary). Reader function unlocated (no code
  refs to the struct; the `0x10165630/58` dwords decode as data, not code).
- The dev's "add mifs and mods to the script" maps 1:1 onto this struct:
  the `.dat` is almost certainly a manifest (file list) the console
  consumes at boot to copy SD→NAND. Format unknown.
- Gating unknown (key/DIAG-gated? boot-phase unconditional?). NOT yet
  resolved statically.
- **Hardware recipe (cheap, decisive, needs locked console + SD):**
  SD with `/longcheerzeebo/autocopysdcardinfotoenand.dat` (try: empty;
  then with `mif/<name>.mif` lines) + `/mif` + `/mod/<app>/` content
  (e.g. zeetris) → boot → observe installs / `sdautocopy.log` traces.
  If anything installs without DIAG, this beats every other vector.
- **RESOLVED 2026-09-27 (wiki `carregando_seu_codigo`): the `.dat` is a
  TRIGGER, not a manifest (empty file works). Flow: SD with
  `/mif/<app>.mif` + `/mod/<app>/{.mod,.sig,.bar}` → Appmgr → EMAPPLET →
  Field Test (needs DIAG mapped, or OpenOCD `field` cmd) → Memory Copy
  (LEDs blink) → reboot → Unlock to RUN. Auto-copy fires seconds after
  insertion IFF DIAG is active. `.sig` files are required present and
  COPIED, but our decomp shows no verification at copy time → enforcement
  is at RUN time (the code-sig check zloader patches). Coherent full model:
  install-time = no check, run-time = sig check, DIAG = gate for both
  Field Test and auto-copy. **Text Script is therefore NOT a DIAG bypass:
  it chains BEHIND the key.** Universal part = same `.dat` works on any
  console once DIAG is on (dev consoles always are).

## 20. Binary-exploitation audit (2026-09-27)

- `check_61u_key` reads: heap `fileSize+1` + memset + bounded read.
  No overflow, no TOCTOU (single-threaded boot). DEAD.
- `strcmp` shared-libc veneer chain: no bug class here. DEAD.
- `FUN_101d7f48` = **unbounded strcat** (find-NUL + copy). Used in
  EMAPPLET path building (`auStack_148`, 128B stack) appending `'/'` +
  basename (capped <0x80 by `FUN_10359810`'s `4<len<0x80` gate).
  Overflow iff prefix+1+basename > 128 — arithmetically reachable
  (e.g. 14-char prefix + 127-char name = 141), BUT basename input
  (`local_38`, malloc 0x80) provenance unresolved in decomp (no visible
  writer; possibly dropped by decompiler) and the name source (form
  selection vs SD dir listing) unknown. CANDIDATE, unconfirmed —
  needs   live debugging or form-layer RE. If SD filenames flow in,
  malicious SD = stack smash at copy time (pre-DIAG? gate TBD).
- `FUN_1079bff4`/`101d7f48` shared builders: shape unknown, not audited.
- Verdict: no confirmed memory-safety bug; one overflow CANDIDATE in
  EMAPPLET path building with two open facts (input source, exact
  layout). This is the only binary-exploitation lead in the project.
- **Deeper 2026-09-27: `1079bff4` = word-at-a-time strcpy** (uqsub8
  NUL trick), unbounded, used 5× binary-wide. In `1035a14a`:
  `strcpy(auStack_148[128], param_2)` — overflow iff
  `strlen(param_2) ≥ 128`, no basename needed. Frame: `sub sp,#0x12c`.
  `param_2` arrives from the event-driven form layer (no callers).
  Plausible attacker control: 200+ char SD directory/filenames (FAT LFN)
  IF the form copies SD-derived names into this path. Unproven statically.
- **PROVEN 2026-09-27 (`tools/prove_overflow.py`, Unicorn Thumb, real
  firmware bytes): `strcat@101d7f48` + `strcpy@1079bff4` with 200B input
  smash a canary past a 128B stack buffer (+86/+72 bytes over); 8B input
  leaves it intact. MECHANISM confirmed executable — only the TRIGGER
  (long name reaching `param_2`) stays open. (ASU/AxéSec pwn-track
  primitives — stack smash → PC — apply verbatim here: no SSP/ASLR/NX.)
- Other techniques swept: format-string (log fmts are static DATs —
  safe shape), integer overflow in sizes (needs 4GB file — no), heap
  read bounds (size+1 — safe), vtable confusion (no evidence).
- Honest bottom line: ONE unconfirmed stack-smash shape whose trigger
  needs hardware to test (long filenames on SD → watch for crash via
  LEDs/behavior; needs Field Test/DIAG or auto-copy gating first).
  Even on crash, weaponization needs JTAG debugging. Rank: below EDL,
  above timing-oracle.
- **Exploitability landscape 2026-09-27 (no SSP, no ASLR, no NX):**
  zero `stack_chk` strings; no `PT_GNU_STACK`; fixed ELF load addrs
  (= runtime addrs, confirmed by Ghidra mapping); era-typical RWX.
  Epilogues are `pop {...,pc}` → smashed saved-LR = direct PC control.
  Boot-time code ⇒ deterministic stack addresses every boot (no ASLR
  to defeat, no info-leak needed). **ROP unnecessary; ARM/Thumb
  confusion (BX bit0) is a spare tool, not a requirement — plain
  stack shellcode suffices IF the trigger is real.** The ONLY missing
  link remains triggerability (long filename → `param_2`).
- **Trigger decomposed 2026-09-27 (4 hops, status each):**
  H1 attacker plants 200+ char LFN name on SD — TRIVIAL, full control.
  H2 console reads the name into a buffer — EXPECTED (hotplug scan,
  auto-copy listing, or form listing all enumerate SD dirs; exact
  function unlocated, event-driven binary).
  H3 name flows into `FUN_10359880`/`1035a14a` path building — PLAUSIBLE:
  `10359880` does `strcpy(auStack_10c[128], path+10)` (strips `fs:/card0/`
  prefix, NO length check; callers: none found = event-driven) then two
  strcats into `local_8c[128]`; `1035a14a` does `strcpy(auStack_148[128],
  param_2)` + strcat basename. Every hop unbounded; every buffer 128B.
  H4 smashed saved-LR → PC — PROVEN executable (Unicorn).
  Single experiment closes H2+H3 together: SD with 200-char names in
  `/mif`+`/mod`+root → boot/insert → watch for crash (LED freeze, reboot
  loop, silence where logs were). No crash after auto-copy attempt =
  names never reach the builders (gated/sanitized) → candidate dead.
  Non-hardware path to confirm: zeebo-lle LLE boots real firmware —
  in principle reachable with a crafted SD image + crash observability;
  proposal for emulator folks, not executable here.
- RAM model: ARM11 apps memory local to the target (BREW stack);
  ARM9/modem separate, SMD shared region irrelevant here. No
  cross-core aspect to this bug class.

## 21. 50-technique sweep (2026-09-27)

Memory corruption: (1) stack overflow classic — CANDIDATE (strcpy shape §20);
(2) strcat variant — same candidate; (3) heap overflow — DEAD (bounded);
(4) heap metadata/unlink — PARKED (needs heap bug; allocator = `112f41c0`
family, unstudied); (5) UAF — PARKED (none found); (6) double-free — PARKED;
(7) uninit read (`local_38` malloc-no-visible-writer — info-leak shape at
best) — NOTE; (8) int overflow sizes — DEAD (needs 4GB); (9) signedness in
`0x1e00` loop counters — DEAD (byte-count check catches); (10–11) format
string incl `%n` — DEAD (static fmts); (12) off-by-one NUL — PARKED
(`+1` allocs show awareness, none spotted); (13) wild copy — DEAD;
(14) null deref — N/A (DoS only); (15–16) type/vtable confusion, uninit
fn-ptr — PARKED (no evidence).
Protections/bypass: (17) ASLR defeat — N/A; (18) ROP/NX — UNNECESSARY;
(19) SSP — N/A; (20) GOT/import-table overwrite (`0x115384a0` table
exists!) — PARKED behind primary write primitive; (21) FORTIFY/PAC/CFI/
(24) stack-clash — N/A era; (22–23) PAC/CFI — N/A ARMv6.
Logic/state: (26/30) TOCTOU stat→read — DEAD (single-thread);
(27) dir traversal via SD names — LIKELY NEUTRALIZED (`10359810`
basename-after-last-`/`) but unproven end-to-end — NOTE;
(28) fail-open abuse — PROVEN, needs writer; (29) version DOWNGRADE to
1.1.x (empty `usb.key`!) — OPEN if 1.1.1 image + flash path found
(neither on disk); (31) event injection — PARKED (needs exec);
(32) MIF priv confusion — DEAD-ish (load-time sig check);
(33) sig-verify bugs — PARKED (separate RE); (34) rollback protection —
see 29.
Side channels: (35) timing oracle — REAL/impractical; (36) power/EM —
PARKED (lab); (37) error/log oracle (`sdautocopy.log` deltas?) — NOTE
(1-bit max, same as DIAG on/off); (38) cache timing — N/A.
Physical: (39) JTAG — OPEN/certain/invasive; (40) EDL-unfused — OPEN/cheap;
(41) glitching — PARKED (lab); (42) cold-boot RAM — PARKED;
(43) chip-off NAND read — OPEN/certain/invasive;
(44) UART console (zloader notes: uart1 gpio45/46!) — OPEN if pads
reachable, may give boot interrupt + logs; (45) USB-stack fuzz — PARKED;
(46) peripheral-as-host — SPECULATIVE.
Protocol: (47) DIAG pre-gate fuzz — OPEN (tool ready); (48) SPC defaults —
OPEN; (49) AT$QCDMG — OPEN/unconfirmed; (50) SMS/WAP remote — CLOSED;
(51) browser (reksio/rocketweb) vuln → file write — PARKED (big scope).
 actionable now without console: 29 (needs image), 44 (needs
probing); with console: A2/A5/A6/C1/C2/D2/EDL/1.1.x-downgrade/UART.

## 22. Flash/downgrade without physical access (2026-09-27)

Short answer: NONE exists. Every flash path needs something physical:
- FOTA (`fs:/shared/FOTA2.delta` + `.commit`, FOTA partition, apply code
  adjacent in APPS): carrier-delivered deltas, signed; network dead.
  Local planting needs EFS write (= DIAG). Circular.
- Download mode / QPST flash: needs DIAG (key) or EDL-USB (physical).
- JTAG / chip-off / EDL: physical by definition.
- SD autocopy / EMAPPLET: writes game partitions (`/mod`, `/mif`),
  never firmware partitions — no evidence otherwise.
- Remote (no-touch): SMS closed (§14); TecToy servers dead
  (`aquila.tectoy.com.br:8443`); WAP push → browser only.
- 1.1.x downgrade (empty `usb.key`) still needs a flash path + the
  1.1.1 image (neither on disk). The IDEA is alive; the DELIVERY is
  the same unsolved problem as everything else.
- Net: with zero physical access, only keygen/DB-leak works. All
  software vectors in §16/§21 assume at least SD+USB physical.

## 23. Other scenes: is physical really required? (2026-09-27)

Survey: every software-only console entry exploits a PARSER reachable
pre-auth — soundhax (m4a tags), bannerbomb (channel banners), savegames,
browsers, fonts. Phones same story: QPST/BitPim = USB physical; MSM7201A
Androids rooted via recovery/fastboot = buttons+USB physical.
- Zeebo's pre-DIAG SD surface is TINY: `61u.key` (bounded heap read +
  strcmp — safe) and `.dat` EXISTENCE check (no content parse).
  No media library, no browser, no savegame parsing at boot. Scene
  pattern says: nothing to bite on pre-gate.
- Parser-rich surfaces (`.mod` headers with sizes, `.mif`, images,
  fonts like `zeebosplash.rgb565.raw` — raw blit, unexploitable) all sit
  BEHIND install (= DIAG-gated copy) or in NAND games. Circular.
- The SOLE pre-gate exception candidates (both need hardware to test):
  (a) auto-copy/Text-Script running its copy WITHOUT DIAG (wiki says
  gated — unverified statically); (b) a latent bug in the two pre-gate
  readers (both audited safe).
- Verdict: YES, modding this console needs physical (SD+USB minimum;
  JTAG for certainty). No remote/software-only path exists or is
  likely. The realistic ladder: SD-trigger (garbage-key/autocopy) →
  USB (EDL/DIAG-fuzz) → JTAG. Budget effort accordingly.

## 24. Cross-scene class mapping (2026-09-27)

Surveyed: PS3 (CFW/HAN/HEN, HTAB glitch, qCFW), Wii (Twilight/Banner/BlueBomb),
3DS (soundhax/ninjhax/browserhax), Switch (Fusée/PicoFly), PS2 (FMCB/FreeDVDBoot),
PSP/Vita (TIFF/saves), PS4/5 (PPPwn/WebKit/BD-JB), Xbox (007/RGH/BadUpdate),
iOS (checkm8/unc0ver/TrollStore), Android (DirtyPipe/QuadRooter/Drammer/GBL).
- TRANSFERS: USB-boot-mode story (Fusée/EDL — strengthens our EDL probe);
  downgrade (PS3Xploit v1 — same as our 1.1.x idea, same missing pieces);
  CoreTrust≈our load-time sig check (already modeled); glitch-the-branch
  as alternative to timing-oracle (same lab bucket, deterministic-ish).
- PARKED BEHIND INSTALL: save-game/TIFF/image parsers (ChickHEN class) —
  Zeebo parses `.mod`/images/fonts, but all post-install (= post-DIAG).
  Circular until install primitive exists.
- N/A HERE: browser exploits (no WebKit — reksio is a socket client);
  kernel exploits (no Linux — REX/OKL4); PPPoE/WiFi (no such hardware);
  Rowhammer (needs exec first); BD-Java (nothing equivalent);
  QuadRooter-class (needs app context = unlock first).
- NET: survey confirms the map (§16/§21) instead of adding vectors.
  No scene has a software-only entry without a pre-auth parser, and
  Zeebo's pre-auth parser surface stays the two audited-safe readers.

## 25. FAT/LFN attack surface + CVE corroboration (2026-09-27)

- SD stack: HCC FAT LFN (`HCC_FAT_LFN_UNI ver:3.23`, `hfat_lfn.c`),
  hotplug handler (`fs_hotplug_sd.c`), fixed shortname buffers guarded
  by `Assertion pos + FS_SHORTNAME_PREFIX_LEN < sizeof(static_name_key)`
  (assertions compile out in release → the guarded overflow goes live).
  LFN buffer pool (`f_lfnint`) with alloc/free-failure strings.
- **CVE-2026-6688 (June 2026, runZero): FatFs LFN downstream-caller
  overflow** — 255-char LFN into short fixed buffers (CWE-120, CVSS 7.6,
  PoC exists, AV:P = malicious media). Different lib (ChaN vs HCC) but
  IDENTICAL bug shape to our §20 candidate (unbounded strcpy/strcat of
  names into 128B stack). Industry validation that this pattern delivers
  code exec from a crafted SD.
- Our EMAPPLET path builders are exactly the "downstream caller" role;
  LFN strings/hotplug refs unlocated in code (event-driven, same story).
- Kill-chain sketch (all-SD, pre-auth IF auto-copy runs w/o DIAG):
  crafted FAT (255-char LFN entries + deep dirs) → hotplug/key-open
  parses names → 128B stack smash (§20 shape) → no SSP/ASLR/NX → shellcode.
  Every link except the last data-flow hop is verified present.
- If auto-copy turns out DIAG-gated after all, same SD still works the
  moment ANY parsing runs (key open parses FAT structures regardless).

## 26. IMEI read/write paths (2026-09-27)

- READ, layered, all NV-sourced: NV items `NV_ESN_I` + `NV_UE_IMEI_I`
  via `esn_imei_read()`; SUPS consumer (`OEMSUPPS_IMEI Called`,
  dispatcher `FUN_1125548c` returning status 0–4); modem-side own copy
  (MMGSDI). Fallback cascade: `NVRead IMEI failed → use default`,
  `LCT_SIMCardCtl_CheckValidity, DEFAULT_IMEI`, down to `IMEI: 000000`
  — console boots without programmed IMEI.
- WRITE: none in firmware (reads + defaults only). Devkit IMEI changes
  were external (QPST NV write / JTAG / factory tool). Kills any
  remaining fused-ID theory input-side too.
- Moon's GBAtemp summary (5 points) archived:
  `docs/moon_gbatemp_summary_2026-09-27.md`. Compatible throughout;
  duplicate-pair stance agrees with spreadsheet-error theory.

## 27. OEMFS dead strings vs live call — injection smell check (2026-09-27)

Prompt: zeebo-lle `SDCC_FIRMWARE_MAP.md` (OEMFS strings + assert table with
zero code refs in APPS image) + suspicion of DIAG-time injected code.
- Verified: `OEMFS_Open/Read/NativePath` + `OEMFS.c` = genuinely
  unreferenced in APPS (our `FindStr` agrees: only hit is the log-adjacent
  area, no code refs). Dead metadata — or code living in another image.
- BUT the live `OEMFS_Test(%s)` call (`FUN_10af1534`, our resolve step)
  goes through veneer `0x109834cc` → wrapper `0x11155860` → import stubs
  (`0x11133a60` family) — the EXACT same shared-import dispatch as the
  strcmp call. Normal shared-lib mechanism, nothing injected-shaped.
- Caveat (our own lesson): ref-absence can mean undecoded regions, not
  absence — but two independent measurements (theirs + ours) + the live
  call resolving through standard imports = no positive evidence for
  injection. Closest real thing remains nand.py's absent BREW extension
  `.mod`s (UI widgets, not FS).
- Verdict: smell unfounded; OEMFS_Test is an ordinary import. The dead
  strings stay unexplained but inert.

## 28. `+LCTUSBLOCK` / AT command surface (2026-09-29, external analysis re-derived)

Trigger: Moon Sarito posted 4 photos of an LLM's read of a RAM/NAND/IMEI dump
("LCT USB LOCK", "comandos AT"). Everything below was **re-derived
independently from `1.1.2_APPS.bin`** (capstone, no Ghidra), then compared.

### 28a. Verdict per claim

| Claim from the external analysis | Verdict |
|---|---|
| `+LCTUSBLOCK` handler reaches a FS/RPC write routine through `0x10b96b70` | **CONFIRMED** — `blx #0x10b96b70` @ `0x10aff22a`; PLT slot → resolved stub `0x10333789` |
| That handler writes `/61u.key` | **CONFIRMED** — `adr r0,#0x14c` @ `0x10aff194` → `0x10aff2e4` = `"/61u.key"`; 3 more `adr` in the same function resolve to the same string |
| `+LCTSN` handler at `0x10AFF360` | **CONFIRMED**, address exact |
| `+LCTSN=…,5` reads SN, `…,7` reads IMEI | **CONFIRMED** — `cmp r0,#5`→`0x10b96ef4`, `cmp r0,#7`→`0x10b96efc`; response via `adr r1,#0x98` → `0x10aff45c` = `+LCTSN:"%s"` |
| That handler **removes** `/61u.key` | **⛔ RETRACTED 2026-11-30 (§47a): it DOES.** The handler calls the `fs_remove` stub `0x10B96BB8` at `0x10AFF1C2` when the file exists, then writes. This row's original refutation ("shared macro pool, does not prove a call") was wrong because the stub had no name yet; `+DELETEIMSIFILE` (§47a) identifies it. |
| Provisioning interface, no keygen in the image | **CONFIRMED** (already our settled position, §2/§26) |

Its conclusion matches ours but the *evidence chain* is genuinely new: it is
an on-device **write primitive** for the key file, not just a read check.

### 28b. The AT command table (ATCOP)

The AT names at `strings_1.1.2_APPS.txt:235061+` are not a loose string list —
they are a **table of 0x2c-byte records** at foff `0x130c5bc`+ (vaddr
`0x113d05bc`+, segment `0x76000→0x1013a000`):

```
{ char name[16];
  u32 @+16 (0); u32 @+20 attrs; u32 @+24 (0);
  u32 @+28 param_tbl; u32 @+32 param_tbl2;
  u32 @+36 fn_ptr /* Thumb, bit0 set */; u32 @+40 }
```
stride `0x2c` (44 B). **The function pointer is at +36, not +32** — +28/+32
are param tables and reading +32 yields a plausible-looking `0x114503xx`
pointer, which is how two handler addresses in an earlier revision of this
table were wrong (see the correction below).

It is a stock **ATCOP/DSAT** command table — the LCT commands sit next to
`+FCLASS +ICF +IFC +IPR +CIMI +CGMR +GMI +GMM +GMR +GCAP +GSN +WS46 +DS +DR`.
So the AT processor lives in the **APPS image (ARM11)**, not the modem.

Extracted handlers. All of them read from **+36**; the five marked ✓ were
disassembled and confirmed instruction-by-instruction, the other six were
read from the table and each start-verified (`push {...lr}` at the address):

| Command | handler | | Command | handler |
|---|---|---|---|---|
| `+LCTUSBLOCK` | `0x10aff100` ✓ | | `+LCTSN` | `0x10aff360` ✓ |
| `+LCTSW` | `0x10aff33c` ✓ | | `+TESTINF2` | `0x10afeca4` ✓ |
| `+STORENEWPIN` | `0x10afef80` ✓ | | `+WRITEIMSIFILE` | `0x10afed2e` ✓ |
| `+DELETEIMSIFILE` | `0x10afee54` ✓ | | `+UIT` | `0x10aff318` |
| `+LCTUSBDISABLE` | `0x103611ee` | | `+LCTACTIVESIM` | `0x1036125c` |
| `+LCTSTOPTHESIM` | `0x1036128a` | | `+FCLASS` | `0x10afe796` |
| `+IFC` / `+DS` | `0x10afe650` | | `+GMI` / `+GSN` | `0x10360798` / `0x1036091c` |

**CORRECTION (2026-09-29, found by re-verification):** an earlier revision of
this table had `+TESTINF2 = 0x10aff3f4` and `+UIT = 0x10afeca4` — a one-row
shift from reading the fn pointer at +32. Both were wrong and are fixed above.
Nothing else in §28 depended on them.

`+TESTINF2` is worth a look: same shape as `+LCTUSBLOCK` (cmd id `0xb`, at
most one argument, takes one string of ≤ `0x80` bytes, then calls the same
FS/RPC family) — so it looks like a second file-writing command. Its target
path was not decoded.

The `0x10b96bXX` / `0x10b96efX` targets are **PLT slots** — ARM-mode
`ldr pc,[pc,#-4]` + inline offset (24 slots in `0x10b96b40`–`0x10b96c00`),
each loading an address relative to PC+8. Resolved targets:

| Call site | literal | → entry | prologue | used for |
|---|---|---|---|---|
| `0x10b96b98` | `0x10333d1d` | `0x10333d1c` | `push {r4,r5,r6,lr}` | fs nametest / status |
| `0x10b96bb8` | `0x10333b57` | `0x10333b56` | `push {r4,r5,lr}` | (error-path variant) |
| `0x10b96b40` | `0x1033368b` | `0x1033368a` | `push {r4,r5,r6,r7,lr}` | fs open |
| **`0x10b96b70`** | `0x10333781` | **`0x10333780`** | `push {r0..r7,lr}` | **fs write** (Moon's address, exact) |
| `0x10b96b50` | `0x103336f3` | `0x103336f2` | `push {r3..r7,lr}` | fs close |
| `0x10b965a8` | `0x1079c045` | `0x1079c044` | `push {r4,r5}` | strlen |
| `0x10b96edc` | `0x1079bcb9` | `0x1079bcb8` | `push {r0,r1,r2,r3}` | sprintf |
| `0x10b96ef4` | `0x10360f7b` | `0x10360f7a` | `push {r4,r5,r6,lr}` | SN read (mode 5) |
| `0x10b96efc` | `0x1036084b` | `0x1036084a` | `push {r0,r4..r7,lr}` | IMEI read (mode 7) |
| `0x10b96f04` | `0x10360ff5` | `0x10360ff4` | `push {r4,r5,r6,lr}` | SN write |
| `0x10b96f0c` | `0x10361135` | `0x10361134` | `push {r3..r7,lr}` | IMEI write |
| `0x10b96b30` | `0x10346b0d` | `0x10346b0c` | `push {r0,r1,r2,r4..r7,lr}` | FS resolve (used by `0x10aef9d0`) |
| `0x10b96e7c` | `0x1108d715` | `0x1108d714` | `push {r0,r1,r2,r4..r7,lr}` | AT number parser (LCTSN args) |
| `0x10b96e3c` | `0x1108d375` | `0x1108d374` | `push {r0,r1,r4,r5,r6,lr}` | token finalize |
| `0x10b96e44` | `0x1108d4ad` | `0x1108d4ac` | leaf | charset validator |

⚠ **All entries in this table were wrong until 2026-09-29 (§33a)** — the first
revision resolved them with a spurious `+8`, landing 6 bytes *inside* each
callee. Corrected here; 14 of 16 entries are start-verified against a `push
{...}` prologue, the other 2 (`0x1079c044` strlen, `0x1079bcb8` sprintf) also
have `push {r4,r5}` / `push {r0,r1,r2,r3}` prologues.

Same shape as §27's shared-import dispatch (`0x109834cc → 0x11155860` →
`0x11133a60` stubs): ordinary PLT indirection into the RPC/import region
around `0x1033xxxx`, nothing exotic. Note these are *PLT* slots, not the
long-branch veneers an initial Thumb-only scan suggested — that scan was
misdecoding the ARM half (exactly the caveat `tools/hunt_refs.py` documents).

The **slot encoding** is always ARM `ldr pc,[pc,#-4]`, but the **target's
mode comes from bit0 of (literal+8)**, not from the caller. Both PLTs
resolved land on Thumb (`0x10333780`, `0x103693e8`). I have assumed wrong
here three times — see §32a/§33a — so check the rule, don't trust the address.

### 28c. `+LCTUSBLOCK` decompiled semantics

```
[token+8] == 0xb           else → return 4
[token+0x40] <= 1          else → "Currently this is not supported" → return 4
arg = token+0xc; len = strlen(arg)
arg empty, or (arg[0] != '"' or arg[len-1] != '"')  → return 4
buf = malloc(len-1); memcpy(buf, arg+1, len-2)          // strip quotes
r0 = "/61u.key"                                        // 0x10aff2e4
  0x10b96b98(r0, 1, 0, resp)   // fs_nametest / status
  0x10b96bb8(r0, 0, resp)     // (error branch)
  fd = 0x10b96b40(r0, 0, &st, 0, &resp)
  0x10b96b70(fd, buf, strlen(buf), 0, &resp)   // ← the write (PLT → 0x10333780)
  if (written != resp.len) → return 4
  0x10b96b50(fd, 0, resp)                      // close
  free(buf)
```

So the command is `AT+LCTUSBLOCK="<content>"` → writes `<content>` verbatim
into `/61u.key`. **No key generation, no IMEI, no derivation** — a raw write.
Argument quoting is mandatory (0x22 at both ends) and max 1 argument.

### 28d. Path convention — the key inference

The same 5-RPC sequence appears in the sibling handlers, with **relative**
paths:

| Handler | path passed to the RPCs |
|---|---|
| `+WRITEIMSIFILE` ✓ | `lctsys/imsi.dat` (`0x10afef2c`) |
| `+STORENEWPIN` ✓ | `lctsys/61s.dat` (`0x10aff29c`) |
| `+LCTUSBLOCK` ✓ | `/61u.key` (`0x10aff2e4`) |

We already know the **absolute** form of the 61s.dat path is
`fs:/mcp/lctsys/61s.dat` (`0x11267a40`, §1). Therefore a relative path inside
this LCT subsystem resolves into the **internal `mcp` partition**, not `card0`.

⛔ **RETRACTED 2026-09-29 by §39b — do not act on the paragraph below.** The
premise is wrong: this image addresses `lctsys` under `fs:/lctsys`,
`fs:/card0/lctsys` *and* `fs:/mcp/lctsys`, so there is no single convention to
generalise from, and `/61u.key`'s leading `/` defers to a runtime "current
volume" with no file backing. §28d's inference is downgraded to **unresolved**;
the confirmation is a hardware item in `HARDWARE_TODO.md` tier B. The original
text is kept below so the error is traceable.

**Strong inference (not proof): `+LCTUSBLOCK` writes `fs:/mcp/61u.key`** — the
file `check_61u_key` reads *first* (`0x108d08a4`). If that holds, the
validation is defeated without ever knowing a real key: write a chosen value
to the internal key and place the same value on the SD card, and
`strcmp(mcp, card0)` (§2d-i) matches. That converts the keygen problem into a
write problem — but only if the AT channel is reachable (§28f).

Caveat: `lctsys/61s.dat` is app-relative, `/61u.key` has a leading slash. A
leading `/` plausibly means "root of the current card" — same partition, but
worth confirming on hardware rather than assuming.

### 28e. Methodology fix: why §2b found zero refs

The `dsatparm_exec_*` log strings **do** have absolute references, just not
the kind we looked for. They are reached through a **log-record table** of
20-byte records at vaddr `0x111ddf00` (foff `0x1119f00`), indexed by
`{u32 line, u32 record_ptr}` 8-byte pairs in the function's literal pool:

```
… 0x10aff2d8: 00000948  111ddf5c      ← {line 0x948, rec}
  0x10aff2e0: 00000952  111ddf70
  0x10aff2e4: 2f363175 …                ← "/61u.key\0\0\0\0" INLINE here
  0x10aff2f0: 00000961  111ddf84      ← array resumes
record @0x111ddf70 = {0x13880961, 8, 0x108a5fbc, 0x108a5c6a, 1}
                     ^ runtime ptr   ^ msg     ^ "dsatparm.c" ^ ?
```

⛔ **CORRECTED 2026-09-29 (§36c): there is no code side at all.** The 20-byte
structures do contain pointers to the strings, but *nothing* points at the
structures — verified with zero references in the NAND image *and* in the
relocated 1.1.2 RAM dump. They are log-message tables left behind by a build
with logging compiled out. So these strings are **not** a route to code, in
principle rather than by scanner limitation.

### 28f. Open: AT channel reachability (blocking)

Everything above is gated on one unanswered question: **which physical port
carries this ATCOP/DSAT parser, and does it need DIAG unlocked?**

- If AT arrives on the DIAG port → circular, useless: DIAG is exactly what the
  key gates.
- If there is a pre-DIAG path (UART pads, boot/shell UART, a factory header)
  → the write primitive is reachable and §28d becomes an unlock path.

Evidence found, inconclusive: `Invalid DTR change: UART1`,
`diagcomm_assign_port_cb`, `fail to return DIAG port`,
`NV_HS_USB_DIAG_ON_LEGACY_USB_PORT`, and `..\..\data\atcop\src\dsatsms.c`
(ATCOP sources compiled into APPS). Nothing yet ties the parser to a specific
UART. **Do not assume either way** — this is the single highest-value unknown
and it is a hardware/port question, not a static one.

Cheap hardware test, if an AT-capable port exists: `AT+LCTUSBLOCK="AAAA"` then
check whether a new `/61u.key` appeared. Non-destructive if aimed at a
throwaway file first (e.g. `+LCTUSBLOCK` on a console whose key is already
removed, which is fail-open/DIAG-on anyway — that console is the safe test
subject).

### 28g. Scope boundary (legal)

`+LCTSN` read (IMEI/SN on your own device) is fine for this project.
**`+LCTSN` write mode alters a radio identifier** — in Brazil that is
Lei 12.735/2012 (confirm the exact article before citing it), and similar
elsewhere. It is explicitly **out of scope** here: we are not interested in
writing IMEI/SN, only in reading the command table. Recorded so nobody
"verifies" that path on a real cellular device.

## 29. AT channel reachability — investigation and its limit (2026-09-29)

Follow-up to §28f. Tried to settle statically whether the ATCOP parser is
reachable **without** DIAG. Could not. Recording what was established, what
was ruled out, and the best-fit model.

### 29a. The AT table is data-only reachable

The §28b sub-table (`0x113d05bc`, 0x2c-byte records) is pointed to by two
**data** structures:

| Structure | Layout | vaddr |
|---|---|---|
| master A | 16 B: `{name, id, param_tbl, fn}` — only 4 records valid at this stride (`D`, `S0`, `+FCLASS`, `+CBST`, ids `0x3b94`…`0x3bbe`) | `0x10568468` |
| master B | 32 B: `{name, fn, subtable, fn2}` — includes `+FCLASS` group, `+CBST` group, `$QCSIMSTAT` | `0x11452a60` |

The `id` values (`0x3b94`, `0x3ba2`, `0x3bb0`, `0x3bbe`, `0x3bde`) look like
dispatch IDs. Note `+LCTUSBLOCK`'s check was `[token+8] == 0xb` — a
*sub-argument* selector, **not** the command ID; don't conflate the two.

**Neither master is referenced by an absolute pointer from executable code.**
A raw LE32 scan for all four addresses returns one hit, at `0x10a6bba8`, and
that one is a **false positive** — a `switch` jump table
(`cmp r2,#0x58/0x70/0x80/0xa0/0xf4` + branches) that merely happens to contain
the bit pattern.

So access is via relocated/offset indirection — the same blind spot as §2b and
§28e. **Absence of an absolute code ref is not absence of a code ref** (the
§27 lesson again, now hit for the third time on this image). Chasing it
further needs relocation-aware analysis in Ghidra, not more raw scans.

### 29b. What the surrounding code says

- `..\..\..\..\platform\cs\src\OEM\OEMSerialPort\msm\OEMSerialPort.c` +
  `OEMSerialPort` + `Serial Port Profile` — a serial-port abstraction compiled
  into APPS. Candidate UART transport for the AT parser.
- `..\..\services\diag\diagcomm_sio.c`, `diagcomm_fwd.c`, and the
  `diagcomm_dancing_assign_port_cb` / `diagcomm_assign_port_cb called in IDLE`
  / `fail to return DIAG port` strings — the Qualcomm **DIAG port multiplexer**
  ("dancing" = dynamic port assignment). DIAG is a *logical* port bound to a
  *physical* transport at runtime, so this is where a USB/UART/TCP binding would
  be decided. Not decoded.
- `LCT_PEKTest` (`LCT_PEKTest Create AEECLSID_CONFIG`, `CFGI_MOBILEINFO`,
  `CFGI_SUBSCRIBERID`, `AEE_DEVICEITEM_CARD0_INFO` model/serial,
  `tDownloadInfo.bBKey/szServer/nAuth/nPolicy`, `CFGI_FIRMWARE_ID`) — a
  **factory test/provisioning applet**. This independently confirms the LCT
  command family is the manufacturer provisioning surface, and that `+LCTSN`
  (IMEI/SN) belongs to it, consistent with §26 (IMEI via NV + sysconfig files).

### 29c. Best-fit model (UNCONFIRMED — do not build on it)

```
USB (rear device port) ──► CDC "Modem" interface ──► modem AT (AMSS)
                                                        │ RPC
                                                        ▼
                                          APPS-side dsatparm.c (ATCOP)
                                          ├─ standard GSM commands
                                          └─ OEM LCT commands ──► FS/RPC
                                                (+LCTUSBLOCK writes /61u.key)
```

This explains why `dsatparm.c` is compiled into APPS (ARM11) while the standard
GSM command set is there too: the modem parses, OEM commands are proxied down
to the ARM11 side, which then does the filesystem work.

The catch: the wiki (`docs/tripleoxygen_wiki_diag_port.md`) says the rear USB
port is **disabled from factory** and offers the **Modem** interface only in
*Download* mode (Diag + NMEA + Modem); *Trace* mode gives Diag only. And the
port must first be mapped to **USB SER1** — via the `61u.key`, or via the
AUXSETTINGS applet (BREW Appmgr, itself a JTAG-only path per the wiki).

⇒ **On that model the Modem interface, and therefore `+LCTUSBLOCK`, is
downstream of the very key we are trying to obtain.** Circular. Both candidate
channels (UART via `OEMSerialPort`, USB Modem CDC) appear to sit behind the
gate. **No static evidence was found for a pre-DIAG AT path** — absence of
evidence, not evidence of absence (§29a).

### 29d. What settles it

Only hardware, and cheaply:

1. Does the console enumerate a **Modem** USB interface *before* any key is
   present? If no, §29c holds and the AT avenue is dead for pre-auth use.
2. Is there an accessible UART (pads) carrying AT at boot? (Notes already list
   UART pads as an unexamined avenue — this makes it a priority.)
3. If an AT-capable port exists at all: `AT+LCTUSBLOCK="AAAA"` then look for a
   new `/61u.key`. Best done on a console that is **already fail-open**
   (internal key removed ⇒ DIAG permanently on per §2/§4), so the test cannot
   brick anything and the console is already unlocked.

Do not burn more time on raw byte scans of this image for the table ref — §29a
shows that path is exhausted without relocation-aware tooling.

## 30. Validation control flow resolved; fail-open confirmed (2026-09-29)

Follow-up to §28/§29. Built `tools/find_str_refs.py` (§28e asked for it) and
it immediately closed the longest-standing open item in this project.

### 30a. §2b's "no code xrefs" — SOLVED

§2b reported `getReferencesTo()` empty and a zero-hit LE32 hunt for
`fs:/mcp/61u.key`, `fs:/card0/61u.key`, and left "re-derive from string xrefs"
as future work. They were never missing. They are loaded with a plain **Thumb
`adr`** — a PC-relative form that is neither an absolute dword nor a
`movw`/`movt` pair, so both earlier methods were structurally blind to it:

```
tools/find_str_refs.py firmware/1.1.2_APPS.bin --str "fs:/mcp/61u.key"
  adr @0x108d07ae  fn~0x108d07a0
  adr @0x108d081e  fn~0x108d081c
  adr @0x108d083e  fn~0x108d081c
```

Lesson (third instance, cf. §27 and §29a): on this image, "no reference
found" means "my method cannot see that addressing form", never "no
reference". Addressing forms actually observed here: absolute dword in a
data table, `adr`, `ldr`-literal, `movw`/`movt` pair. (Dropped from this list
in §36c: "pointer-to-record" — the record tables exist but are dead data with
no code referencing them.)

### 30b. The three key functions, and who calls them

| Function | Role | Direct callers |
|---|---|---|
| `0x108d06ee` | open one key file (76B stack buffer, vtable `+0xc` read, `+0x1c` seek/close) | 2 — both inside `0x108d081c` |
| `0x108d081c` | path-check both, open both, cache in a global, `strcmp`, report | **1** — `@0x108d2694` in `fn~0x108d25c2` |
| `0x108d07a0` | compare the *cached* buffers, free both, report | **0** direct callers found |

`0x108d07a0` having no caller is a lead, not proof: `find_callers` only sees
direct `bl`/`blx` (see its docstring), and an indirect call through a
function-pointer table would be invisible. The two functions are near-clones
— same compare, same report codes — which is what you expect from one being
reachable through a vtable and the other called directly.

### 30c. `strcmp` confirmed by disassembly

The compare call target `0x109834c8` is an **ARM-mode** tail branch
(`b #0x101d7ec8`), which is why a Thumb-mode scan of that region looks like
nonsense — the same ARM/Thumb confusion `tools/hunt_refs.py` warns about.
`0x101d7ec8` is the classic ARM optimized `strcmp`: `uqsub8` byte-difference
accumulator, big-endian word compare, `rrx`-based sign fixup. 24 call sites
across the image. **The §2d-i model is confirmed at instruction level.**

### 30d. `check_61u_key` control flow (`0x108d081c`)

```
0x108d081c  push {r4,lr}
0x108d081e  adr  r0, "fs:/mcp/61u.key"
0x108d0820  bl   pathcheck          ; 0x10af1534
0x108d0824  cmp  r0, #0
0x108d0826  beq  +0x10              ; mcp path ok -> continue
            report(code 6); return
0x108d0834  adr  r0, "fs:/card0/61u.key"
0x108d0836  bl   pathcheck
0x108d083a  cmp  r0, #0
0x108d083c  bne  FAIL
0x108d083e  adr  r0, "fs:/mcp/61u.key"    ; bl 0x108d06ee
0x108d0846  str  r0, [g,#4]                ; g.mcpbuf
0x108d0848  adr  r0, "fs:/card0/61u.key"  ; bl 0x108d06ee
0x108d084e  str  r0, [g,#8]                ; g.cardbuf
0x108d0850  ldr  r2, [g,#4]
0x108d0852  cmp  r2, #0
0x108d0854  beq  FAIL            ; <<< mcp MISSING lands here
0x108d0856  cmp  r0, #0
0x108d0858  beq  FAIL            ; card0 missing -> same place
0x108d085e  blx  strcmp(mcpbuf, cardbuf)
0x108d0862  cmp  r0, #0
0x108d0864  bne  FAIL
            report(code 6); return
FAIL:       report(code 0); return
```

Both files must open non-NULL **and** match. There is no length check, no
charset check, no crypto — consistent with §2/§30c.

### 30e. Fail-open: CONFIRMED — and an earlier draft of this section was wrong

This section went through one false start, and the correction is the useful
part, so the wrong reasoning is kept below rather than deleted.

**What I first wrote (WRONG):** "a missing `mcp/61u.key` branches to the same
FAIL label as a strcmp mismatch, so fail-open is refuted." That was true only
of one of the two "missing" cases — the one where the path resolves but
`open` returns NULL. I had not traced the *resolve* branch at all. Both
`README.md` and `HANDOFF.md` were downgraded on that basis; both are restored
below.

**Full chain, traced end to end:**

```
check_61u_key 0x108d081c
  adr  r0, "fs:/mcp/61u.key"
  bl   0x10af1534                       ; resolve/test helper
  cmp  r0, #0
  beq  0x108d0834                       ; ==0  -> continue to card0 + strcmp
  movs r1, #6 / report(0,6) / pop       ; !=0  -> report 6, return

helper 0x10af1534
  bl   0x10aef9d0                       ; the real path resolve
  mov  r4, r0
  cmp  r4, #0
  beq  0x10af1568                       ; resolve FAILED
  ... fs_nametest RPC 0x10b96b98 into [sp+4],[sp+5] ...
  [sp+4]=0x0d ; return 13               ; <- the resolve-failed path

0x10aef9d0 (resolve)
  blx  0x10b96b30                       ; FS resolve RPC
  cmp  r0, #0
  bne  -> logs error, returns 0         ; nonzero RPC result = failure
```

So for an **absent** `mcp/61u.key`: resolve fails → helper returns **0x0d** →
`check_61u_key` takes the `!= 0` branch → `report(0, 6, …)`.

**`0x0d` is exactly the code the strcmp-equal path reports** (`movs r1,#6` @
`0x108d0868`). Both "keys match" and "internal key does not resolve" report
code 6; only "opened but NULL" and "strcmp mismatch" report code 0
(`0x108d0870`). **That is fail-open, and it holds.** The Hospital behaviour
is explained by it after all — no rival explanation needed.

The single direct caller ignoring the return value is *consistent* with this:
the decision is delivered through the report/event channel, not the return,
so a call site that does not branch on the return is not evidence against
fail-open. That inference of mine was also wrong.

**The `61u.key.bad` prediction is unchanged and correct**: garbage content ≠
internal content → strcmp mismatch → code 0 → no unlock.

### 30e-bis. What is still open (unchanged, pre-existing)

1. **What report code 6 vs 0 actually does.** → **MOOT, see §32c.** The
   callee (`rdevmap_clnt.c`, §32b) does not *branch* on `r1`; it ships it
   as RDevMap RPC argument 2 (§32c, corrected). "SUCCESS(0,6)" as a *local*
   code is retired; 0 vs 6 is real payload, interpreted wherever the RPC is
   served.
2. **Why a present, non-empty `mcp/61u.key` short-circuits.** → **RESOLVED
   in §31**: the `ldrb` was reading the first byte of the *resolve result
   buffer*, not file content, and the status goes through a translation
   table. Both "absent" and "present non-empty" return nonzero and take the
   same early `report(0,6)`. The strcmp is a narrower path than §30e
   implied. See §31c/§31d.

### 30f. `usb.key` — real lead, still undecoded

The 1.1.2 image carries a second, parallel mechanism, and it is not dormant:

| String | vaddr | Referencing site | Kind |
|---|---|---|---|
| `cannot find card0 usb.key` | `0x104f43e5` | `0x10c4cdd8` | data table |
| `we found the usb.key in card0` | (adjacent) | — | — |
| `cannot create usb.key` | `0x1120e293` | `0x102d6b20` | data table |
| `/mmc1/usb.key` | `0x10763d70` | `adr @0x10763af0` in `fn~0x107638ec` | **instruction** |
| `/usb.key` | `0x1120e2a1` | — | — |

`fn~0x107638ec` is in `fs_hotplug.c` (the `Assertion hdev->dev_state ==
DEV_UNMOUNT` / `fs_hotplug` strings are in that function) and builds
`/mmc1/usb.key` — a **raw block-device** path, so the hotplug path touches
`usb.key` directly, below the BREW filesystem. The two `data`-table hits sit
in what turned out to be branch/data tables whose indexing code is not
identified (`0x102d6b20` decodes as a table entry, not an instruction).

Why it matters: per the wiki an **empty `usb.key`** on the SD enabled the
diagnostic port on 1.1.1. If 1.1.2's check is presence-only, that is an
unlock needing no key at all. Our notes treat `usb.key` only as a
"parallel mechanism" (line 15) and the "presence-only" avenue as dead — but
that dead-ness argument was made about `61u.key`'s `strcmp`, never about
`usb.key` itself. **Untested, and cheap to test**: empty `usb.key` at the SD
root on a locked console. Recorded as open, not as a claim.

## 31. The status translation table — and why the strcmp is a *narrow* path (2026-09-29)

Follow-up to §30e-bis, which asked what `0x10af1534` actually returns. It does
**not** return the raw status: the return value goes through a translation
table, and decoding it changes the picture.

### 31a. `0x10aef9d0` (path resolve) — real contract

```
0x10aef9d0  push {r3,r4,r5,r6,r7,lr}
            r6 = path string
            r4 = global; r5 = r1 + [r4+4]*0xfc     ; rotating pool, 8 slots
            blx 0x10b96b30                          ; FS resolve RPC(path, slot, &st, 0xfc)
            cmp  r0, #0 ; beq 0x10aefa0c             ; RPC nonzero == FAILURE
            ...log... movs r0, #0 ; pop              ; -> returns 0
0x10aefa0c  rotate counter, log
0x10aefa30  mov r0, r5 ; pop                        ; -> returns pointer to 0xfc-byte slot
```

So: **returns 0 on failure, a pointer to a result buffer on success.** The
`ldrb r0,[r4]` test in the helper therefore reads the first byte of the
*resolve result buffer* — a device/type/handle byte, **not** file content.
That kills the reading in §30e-bis-2 that "a present, non-empty key
short-circuits", which had `ldrb` reading as if it were content.

### 31b. `0x10aefaa4` — the status → EE-code table

```
0x10aefaa4  movs r1, #0
            ldr  r2, [pc, #0x1f8]      ; table base = 0x11425440
loop:       lsls r3, r1, #3 ; adds r3, r3, r2 ; ldrb r3, [r3, #4]   ; key
            cmp  r3, r0 ; bne next
            ldr  r0, [r2, r1*8]         ; result dword            ; -> return it
next:       cmp  r1, #0x11 ; blo loop
            movs r0, #1 ; bx lr         ; default
```

Entry layout `{u32 result; u8 key; u8 pad[3]}`, 17 entries, scanned linearly.
Decoded values (all verified by reading the table at `0x11425440`):

| key | → result | | key | → result |
|---|---|---|---|---|
| `0x00` | 0 | | `0x13` | 261 `0x105` |
| `0x04` | 263 `0x107` | | `0x16` | 262 `0x106` |
| `0x05` | 256 `0x100` | | `0x07` | 256 `0x100` |
| **`0x06`** | **257 `0x101`** | | `0x0b` | 266 `0x10a` |
| `0x08` | 265 `0x109` | | `0x0a` | 266 `0x10a` |
| `0x09` | 258 `0x102` | | `0x03` | 266 `0x10a` |
| `0x0c` | 14 `0x0e` | | `0x1c` | 261 `0x105` |
| **`0x0d`** | **259 `0x103`** | | `0x1e` | 267 `0x10b` |

The `0x10x` values are **BREW `EE_*` error codes**, not small enums. This is
almost certainly the "event gate `0x97`/`0x10a`" the older notes (§2d-i)
referred to — `0x10a` is right here in this table, reached from keys `0x03`,
`0x0a`, `0x0b`. So that old "event gate" label was pointing at *this*
mechanism all along.

### 31c. Consequence: the strcmp is a narrow path, not the main one

`0x10af1534` returns `map(raw)` where raw is:
- `0x0d` when the resolve RPC failed → **returns 259**
- `6` when resolve OK, open status 0, nametest status 0, and the resolve
  buffer's first byte nonzero → **returns 257**
- `0` only when the resolve succeeded and all of those were zero → **returns 0**

Back in `check_61u_key`:

```
bl 0x10af1534 ; cmp r0,#0 ; beq continue
                -> report(0,6) ; return          ; r0 = 257 OR 259
continue:  ... card0 resolve, open both, strcmp ...
           equal -> report(0,6) ; return
           else  -> report(0,0) ; return
```

**Both an absent internal key (259) and a present non-empty one (257) take
the same early `report(0,6)` branch.** So the mcp key's *presence* is not
what selects the strcmp — only the narrow "resolve succeeded with an
all-zero status" state reaches the comparison at all.

§30e's conclusion survives and gets sharper: an absent `mcp/61u.key` and a
matching pair both report code 6, while a genuine mismatch and an
open-NULL report code 0.

### 31d. Interpretation, and the one thing still not known

If `report(0,6)` meant "unlock", then *every* console with a present non-empty
internal key would unlock without the SD key ever being compared — which
contradicts the entire premise of the project. So `report(0,6)` almost
certainly does **not** mean "unlock". The coherent reading:

> code 6 = *no comparison was performed* → the port state is whatever the
> persisted AUXSETTINGS Port Map says. The `61u.key` strcmp is a **narrow
> extra path** that only runs in the all-zero-status case, and code 0 =
> *compared and rejected*.

This is inference, not proof. It rests on (b) being untenable, which is an
argument from the project's own premise rather than from the code. Two things
would settle it:

1. **The consumer of the report codes** — `0x1079e4a0` is a PLT slot →
   `0x103693e8`; it ships `r1` ∈ {0,6} as RDevMap RPC arg 2. The open item
   is the *server* side of that RPC, not this function.
2. **The `0x97`/`0x10a` event gate** named in §2d-i — now localised to this
   table, so the consumer of `0x10a` is the same place to look.

If (1) shows code 6 → enable, then the strcmp is near-dead and the real
mechanism is the persistent Port Map, and the whole "needs the key" story
becomes a question about which path a given console takes. That would be a
larger rewrite than anything in §28–§31, and it is exactly why this stays
flagged as open rather than concluded.

## 32. `result_setter` is the **RDevMap RPC client** (2026-09-29; §32c corrected by §33a)

Closes most of §30e-bis-1 / §31d-1. The "result setter" the old notes
invented a meaning for is an identifiable Qualcomm service, and the success
code that was carried through every document turns out not to be a code.

### 32a. PLT resolution, done correctly this time

`0x1079e4a0` is an ARM PLT slot: `ldr pc,[pc,#-4]` + inline literal. The
literal is loaded **into PC directly** — it is not PC-relative, so there is
**no `+8`** (that form belongs to `add pc, pc, #imm`, a different PLT
variant). bit0 of the loaded value selects the target's instruction set:

```
0x1079e4a0  04 f0 1f e5   ldr pc,[pc,#-4]     ; loads from 0x1079e4a8
            e9 93 36 10   value  = 0x103693e9  ; bit0 set -> THUMB
            -> entry 0x103693e8  (push {r0,r1,r2,r4,r5,r6,r7,lr})
```

⚠ **I got this wrong three times in one session**, and the errors compounded:
1. assumed every PLT target is ARM (§28b);
2. assumed a Thumb caller keeps the target in Thumb;
3. added a spurious `+8`, which put **every** resolved address 6 bytes
   *inside* its callee — so §28b's whole table was wrong, and §32c's
   conclusion was drawn from the middle of a function.

Correct rule, one line: **`entry = literal & ~1`, mode = Thumb if `literal & 1`.
No offset at all.** Always start-verify the result against a `push {...lr}`
prologue; 17 of the 21 PLTs resolved in §33a land exactly on one, and the
other 4 are leaf functions. If your address is a few bytes into a function,
you have the `+8` bug.

### 32b. The function is `rdevmap_clnt.c`

`0x103693e8` loads the filename literal `rdevmap_clnt.c` for its error
logging. The whole `rdevmap` string inventory in the image:

```
rdevmap_null: No client for task %d
rdevmap_null: RPC call rejected, reject status = %d
rdevmap_null: Error on server side, error status = %d
rdevmapcb_null_0: XDR_MSG_SEND failed
```

`rdevmap` = **RDevMap**, Qualcomm's remote *device map* service: the RPC
service that maps SIO/port devices (DIAG, NMEA, modem/AT) onto transports.
`rdevmap_null:` is the client-side null-RPC stub, the same shape as the
`pm_strobe_*` RPC strings elsewhere in the image.

**This is the same subsystem the wiki's AUXSETTINGS path drives** ("SIO
Configuration > Port Map > Diag → USB SER1"). So `check_61u_key` does not
end in a local "set result" — it ends in an **RPC to the port-mapping
service**. That makes §31d's "the port state comes from the persisted Port
Map" hypothesis concrete rather than speculative.

### 32c. ⚠ `r1` is NOT dead — the tuple is the RDevMap RPC argument list

**This section originally claimed the opposite and was wrong.** It was written
against `0x103693f0`, which — per §33a — is *six bytes inside* the real entry.
The real entry is `0x103693e8`, and it saves the caller's arguments:

```
0x103693e8  push {r0, r1, r2, r4, r5, r6, r7, lr}
0x103693ea  sub  sp, #0x30
0x103693ec  mov  r7, r2          ; caller's r2 (the fmt string) -> r7
0x103693ee  mov  r6, r1          ; caller's r1 (arg 2)            -> r6
0x103693f0  blx  0x101da0c0      ; <- what I mistook for the entry
...
0x1036942a  ldr  r5, [pc, ...]   ; RPC program/interface id
0x10369438  movs r3, #2
0x1036943c  blx  0x101da0d0      ; RPC begin, 2 args
0x10369440  ldr  r1, [sp, #0x30] ; the caller's r0
0x10369444  blx  0x101da0d8      ; append arg 1
0x10369448  mov  r1, r6          ; <<<< the caller's r1 = RPC arg 2
0x1036944c  blx  0x101da0d8      ; append arg 2
0x10369450  mov  r0, r7          ; the caller's r2 (fmt)
0x10369452  blx  0x101da140      ; append string
```

`0x101da0c0/0x101da0d0/0x101da0d8/0x101da140` are themselves ARM import
thunks (`0x101daXXX` → tail-branch region `0x101d9bXX`) and resolve to
`0x10b2e85a` / `0x10b2d680` / `0x10b2d46c` / `0x10b2e874` — a lock, an
RPC-begin, an RPC-append-arg and an RPC-append-string. Classic XDR
marshalling.

**Corrected conclusion, in two parts:**

1. **"SUCCESS(0,6)" is still not a local success code.** Nothing on this
   side branches on 0 vs 6; the function is a marshaller. So the old reading
   "match → SUCCESS(0,6) → event gate" remains wrong as a *control flow*
   description.
2. **But 0 vs 6 is not meaningless either.** It is the **second argument of
   the RDevMap RPC**. The distinction between "keys match" and "internal key
   unresolvable" is carried into the service call, and the decision is made
   wherever the RPC is served.

So the honest statement is narrower than either of my previous two: the
caller-side tuple is RPC payload, not a return code and not dead. The
0-vs-6 semantics are still unknown — but they are now known to *be sent*,
which is progress over both earlier claims.

### 32d. What this leaves open (and it is now a *different* open item)

`r0` is 0 on the early and FAIL paths and the strcmp result (0) on the match
path, so `r0` is 0 in all three — but `r1` is 6 / 6 / 0, and per §32c that
*is* shipped as RPC argument 2. So the three calls differ in the payload even
though the first argument is uniformly 0.

⚠ **Over-stated, corrected in §37b:** "`r0` is 0" is a property of
`check_61u_key` only, not of the RDevMap API. The near-clone `0x108d07a0`
sends `r0 = 1` on the same "keys matched" event. `r0` is RPC argument 1 and
discriminates the caller, not the outcome. (→ **§40a**: argument 1 is the
*service* id; argument 2 is the *device* id.)

Next step is the RDevMap RPC interface id loaded at `0x1036942a` and the
server side of it, to learn what argument 2 = 6 vs 0 does. Note the server
may not be in this image at all: the `rdevmap_null:` strings are the
*client-side null-RPC* stubs, so the service may be a different process
entirely — which would also explain why the decision has never been visible
from the APPS side.

**Do not restate "event gate 0x97/0x10a" as a mechanism until that is
decoded.** `0x10a` is real (§31b, an `EE_*` code in the FS-status table), but
whether it gates the DIAG enable is still unestablished.

## 33. `+LCTSN` decoded, and a PLT bug that had corrupted §28/§32 (2026-09-29)

Two things: the `+LCTSN` investigation requested, and a methodology bug that
invalidated part of §28b/§32c. The bug is documented first because it changed
conclusions, not just addresses.

### 33a. The PLT resolution rule (and how I got it wrong)

`ldr pc, [pc, #-4]` loads the following word **into PC directly**. There is
**no `+8`** — that offset belongs to the `add pc, pc, #imm` PLT variant, a
different encoding. I used `literal + 8`, which put every resolved address
**6 bytes inside the callee** and produced three separate wrong conclusions:

- §28b's whole resolution table (now corrected, every entry start-verified);
- §32a's "the bit0 of literal+8 selects the mode";
- **§32c's "r1 is a dead argument"**, which was read off the middle of a
  function and is retracted.

The rule, verified on 21 PLTs:

> `entry = literal & ~1`; mode is Thumb if `literal & 1`.
> No offset. Always start-verify: of the 21 PLTs resolved in §33a, **19**
> begin with a `push {...}` prologue and 2 (`0x10b96e44 → 0x1108d4ac`,
> `0x101da0c0 → 0x10b2e85a`) begin with other instructions.

If a resolved address looks like the middle of a function, you have the `+8`
bug — which is exactly how it was caught. Third distinct PLT/veneer mistake
this session, after §28b and §32a. **The lesson is not "be careful with
PLTs"; it is that any indirection layer needs a positive verification step
(prologue check), not a plausible-looking decode.**

### 33b. `+LCTSN` structure

Handler `0x10aff360`, entry `push {r4,r5,r6,lr}`:

```
r6 = token (r2), r5 = response buffer (r3), r4 = 0
switch (token[8]):
  case 0xb:  mode-11 path
  case 7:    -> 0x10afe650  (tokenizer dispatch, see 33d)
  default:   return 4
```

Mode-11 path:

```
memset(global, 0, 0x43)              ; 0x43 = 67-byte global value buffer
r4 = parse_args_0x10afe6b0(token, &buf, &state)
if r4 != 0 -> return r4
if state[4] != 0:  WRITE path   (see 33c)
else:              READ path
   mode = state[0]
   if mode == 5: r4 = SN_read (0x10360f7a)      ; entry 0x10b96ef4
   if mode == 7: r4 = IMEI_read (0x1036084a)    ; entry 0x10b96efc
   if r4 == 0: sprintf(resp + used, '+LCTSN:"%s"', global)
```

All seven `ldr rX,[pc,#imm]` in the handler resolve to the **same** literal
`0x10aff458`, whose value `0x1434d881` is **outside every LOAD segment** — a
load-time-relocated pointer to the 67-byte global. So read and write share one
value buffer, and the only thing distinguishing SN from IMEI is *which of four
functions* is called. The U610 doc's `AT+LCTSN=0,5` (SN) and `AT+LCTSN=0,7`
(IMEI) match the mode selectors exactly; the leading `0` is not consumed here,
so it is handled by the generic tokenizer at `0x10afe6b0`.

Response format string `+LCTSN:"%s"` at `0x10aff45c` (confirmed by
`adr r1, #0x98` @ `0x10aff3c2`).

### 33c. The write path exists — documented, not pursued

`state[4] != 0` (i.e. an extra argument was supplied) routes to:

```
if mode == 5: SN_write    @ 0x10360ff4   (PLT 0x10b96f04)
if mode == 7: IMEI_write  @ 0x10361134   (PLT 0x10b96f0c)
```

Both are ordinary functions with normal prologues. **That is as far as this
goes, deliberately.** Writing a device's IMEI/SN alters a radio identifier,
which is a separate legal category from reading it (Lei 12.735/2012 and
equivalents elsewhere — confirm the exact article before citing). §28g keeps
this out of scope and that stands: the useful product of this section is that
the path *exists* in the image and is reachable by the same command, which is
a reason to keep the scope boundary, not to remove it.

### 33d. `0x10afe650` is a tokenizer, not a write path

Earlier (§28b) I noted `+DS`/`+DR`/`+LCTSN` share a pointer to `0x10afe650`
and guessed it was a shared sub-command. It is not specific to LCTSN: it
re-reads `token[8]` and dispatches on `1 / 0xb / 5 / 7` to four different
tokenizers (`0x10afe5ac`, `0x10afe484`, `0x10afe226`, `0x10afe10a`). The
`token[8] == 7` route lands in `0x10afe10a`, which validates input against a
character class — the literal `'(20,21,23-7E)'` at `0x10afe156`'s pool — and
appends a NUL terminator. **Generic AT argument tokenizing.** So
`AT+LCTSN` with `token[8] == 7` is not a hidden third mode.

## 34. RDevMap is cross-image; and `usb.key` is written by the AT layer (2026-09-29)

Two answers to open questions: where the RDevMap *server* lives (§32d), and
who creates `usb.key` (§30f).

### 34a. RDevMap: client in APPS, service in AMSS

§32d asked whether the port-mapping service is in this image. Split answer,
both halves verified:

| | image | evidence |
|---|---|---|
| client | **APPS** | `rdevmap_clnt.c`, `rdevmap_null:*`, `rdevmapcb_null_0: XDR_MSG_SEND failed`, `unable to register (RDEVMAPCBPROG, RDEVMAPCBVERS, sm)` |
| service | **AMSS** | `rdevmap_svc.c`, `rdevmap.c`, `sdevmap.c`, `unable to register (RDEVMAPPROG, RDEVMAPVERS, sm)` |

So `check_61u_key` → APPS `rdevmap_clnt.c` marshals the tuple → **RPC crosses
into the modem image** → AMSS `rdevmap_svc.c` serves it. The decision the
project has been unable to see from the APPS side is on the other side of
that RPC. (AMSS is also where `rex_*` assertions and the QMI/WMS stack live,
consistent with §2e's ARM11-only finding for the *key check* while the
*effect* is not ARM11-only.)

What the AMSS side says the service does — `rdevmap.c` strings:

```
rdm_assign_port called in ISR      rdm_notify called in ISR
rdm_close_device called in ISR     BT SPP
Invalid cmd: %d      wrong device: %d     wrong service: %d
Invalid DEVMAP State: %d                  wrong srv: %d
can't create efs file, %d        can't update mapping, %d
```

RDevMap is a **device → service → transport map, persisted in EFS** with
`rdm_assign_port` / `rdm_notify` as the mutators. That is precisely the
wiki's AUXSETTINGS "SIO Configuration > Port Map > Diag → USB SER1".

The validation strings matter: the RPC payload is validated as
**(cmd, device, service)**. So the APPS-side `r1` ∈ {0, 6} is far more
likely to be a **command selector** interpreted in AMSS than a boolean — which
fits §32c (it is shipped as argument 2 and nothing branches on it locally)
without needing the `SUCCESS(0,6)` reading that was retired. **Still an
inference**: pinning it down means finding the `cmd` switch in AMSS
`rdevmap.c`, which is the next task (§34c).

### 34b. `usb.key` is *created* by the AT layer

§30f found `cannot create usb.key` sitting in a data table and left the
consumer unidentified. The log records identify it:

| record | message | file | meaning |
|---|---|---|---|
| `0x102d6b0c` | `AT disable usb` | **`dsatact.c`** | an AT command that disables USB |
| `0x102d6b20` | `cannot create usb.key ` | **`dsatact.c`** | the AT layer creates `usb.key` |
| `0x102d6b34` | `AT active sim card` | **`dsatact.c`** | (neighbour) |
| `0x10c4cdd8` | `cannot find card0 usb.key ` | `fs_hotplug.c` | the **check**, on card0 |
| `0x10c4cdec` | `we found the usb.key in card0` | `fs_hotplug.c` | ditto, success branch |

`dsatact.c` is the DSAT **action** dispatcher — the same DSAT/ATCOP family as
`dsatparm.c` and the §28b command table. Its surrounding string pool is
unambiguously the GSM 27.007 interpreter:

```
Problem reading IMEI from NV       Problem reading ESN from NV
Problem reading sn from NV        IMEI not programmed in NV
sn not programmed in NV           Storing S registers & V.250 registers into NV
ATH cmd not in online_cmd_mode and +CVHU != 1
Processing command -- ATDI / ATDL        AT&S0 setting failed / AT&S1
Response too long for one DSM item       Dial string invalid in restricted mode
```

So there are **two** halves to `usb.key`, in different files:
`fs_hotplug.c` **checks** it on card0 and builds the raw block path
`/mmc1/usb.key` (the only *instruction* reference to any `usb.key` string,
`adr @0x10763af0` in `fn~0x107639da`), and `dsatact.c` **creates** it from an
AT command.

Two consequences:

1. The §30f question — is the 1.1.2 `usb.key` check presence-only? — is still
   open, but the check is now localised to `fs_hotplug.c` around the log
   records at `0x10c4cdd8` / `0x10c4cdec`, and the create path to
   `dsatact.c` around `0x102d6b20`.
2. **The AT surface is bigger than §28b showed.** Those 17 records were one
   sub-table; the master structures at `0x10568468` / `0x11452a60` point at
   least two (`0x113d05bc`, `0x113d507c`). `AT disable usb` is not among the
   17, so there are more command groups to map. The §28b "full AT surface"
   framing was too strong.

### 34c. Next tasks, in order

1. **AMSS `rdevmap.c` cmd switch** — the highest-value item: it decides
   whether `r1` = 6 vs 0 means "assign port" or "no-op", i.e. whether the key
   check *actively* enables DIAG. Needs the same log-record-table hop as
   §30a, on the AMSS side.
2. **`fs_hotplug.c` `usb.key` check** — presence vs content. Cheap once the
   function is located, and it is the test most likely to hand us a keyless
   unlock on 1.1.2.
3. **`dsatact.c` usb.key creator** — which AT command, and what it writes.
   Not pursued if it means writing identifiers; `usb.key` is not an identifier,
   so unlike §33c this one is in scope.
4. **Remaining AT sub-tables** — `0x113d507c` and whatever else the master
   structures reference.

## 35. `usb.key` reaches the SAME RDevMap state as a valid key — and one unknown remains (2026-09-29)

This is the most decision-relevant result of the session, and it is *almost*
complete. One value interpretation stands between it and a keyless unlock.

### 35a. The `usb.key` check, in `fs_hotplug.c`

`fn~0x107639da`, reachable and start-verified (`push {r4,lr}` @ `0x107639da`):

```
0x107639dc  ldr  r0, [pc,#0x108]     ; a relocated state struct
0x107639de  ldrb r1, [r0, #4]        ; a one-shot flag
0x107639e0  cmp  r1, #0
0x107639e2  bne  0x107639e8
0x107639e4  movs r0, #0 ; pop {r4,pc} ; not armed -> do nothing
0x107639e8  b    0x10763aec
...
0x10763aec  movs r1, #0
0x10763aee  strb r1, [r0, #4]         ; disarm (runs once)
0x10763af0  adr  r0, #0x27c           ; 0x10763d70 = "/mmc1/usb.key"   raw block path
0x10763af2  blx  0x105c2f7c           ; fs open        (PLT 0x112a116a)
0x10763af6  mov  r4, r0
0x10763af8  cmp  r4, #0
0x10763afa  bge  0x10763b0a           ; opened OK -> continue
0x10763afc  ... log ...
0x10763b08  pop  {r4,pc}              ; <<< NOT OPEN: return, no RDevMap call
0x10763b0a  ... log ...
0x10763b16  blx  0x105c2f84           ; fs close       (PLT 0x112a145a)
0x10763b1c  movs r1, #2
0x10763b1e  adr  r0, #0x268           ; 0x10763d88 = "/usb.key"        BREW path
0x10763b20  blx  0x105c2f7c           ; fs open
0x10763b24  cmp  r0, #0
0x10763b26  blt  0x10763b08
0x10763b28  blx  0x105c2f84           ; fs close
0x10763b2c  movs r2, #0
0x10763b2e  movs r1, #6               ; <<< arg2 = 6
0x10763b30  movs r0, #0
0x10763b32  blx  0x1079e4a0           ; RDevMap client
0x10763b36  movs r2, #0
0x10763b38  movs r1, #4               ; <<< arg2 = 4
0x10763b3a  movs r0, #1
0x10763b3c  blx  0x1079e4a0           ; RDevMap client
0x10763b40  pop  {r4,pc}
```

The two log arguments are relocated pointers `0x10c4cdd0` / `0x10c4cde4` (seen
at `0x10763d80` / `0x10763d84`), immediately adjacent to the §34b log records
at `0x10c4cdd8` = `cannot find card0 usb.key` and `0x10c4cdec` = `we found the
usb.key in card0`. So this is unambiguously the card0 `usb.key` check, and it
probes **both** the raw block path and the BREW path.

### 35b. The asymmetry that matters

⚠ **This section's table is instruction-accurate but its inference is
superseded.** See §36g (the `usb.key` check has zero callers on 1.1.2) and
§37b (a full census of all 22 RDevMap call sites shows argument 2 is
caller-dependent, so `6` is not a shared "success value"). Kept because the
decoding is correct and the negative result is what matters.

| condition | RDevMap calls |
|---|---|
| `usb.key` **absent** (open fails) | **none** — early `pop` at `0x10763b08` |
| `usb.key` **present** | `report(0, 6)` **then** `report(1, 4)` |
| 61u.key: strcmp match | `report(0, 6)` |
| 61u.key: mismatch | `report(0, 0)` |
| 61u.key: mcp unresolvable | `report(0, 6)` |

**`usb.key` being present drives argument 2 = 6 — the same value a valid
`61u.key` match produces.** And the three distinct values observed across the
image (0, 4, 6) confirm §34a's inference: argument 2 is a **state/command
selector**, not a boolean. (§37b sharpens this: `6` is not *the* success
value — the near-clone `0x108d07a0` reports `4` on the same matched event.)

So the two unlock routes converge on one RDevMap state. The wiki says an
empty `usb.key` opened the diagnostic port on 1.1.1, and the firmware that
implements that route is still in 1.1.2.

### 35c. The one thing that is not yet proven

Everything above is verified at instruction level. What is **not** established
is what the RDevMap service does with argument 2 = 6 — i.e. whether 6 is the
"port enabled" state. That is the same single unknown as §32d/§34c, and it is
the *only* thing between this section and a documented keyless unlock on
1.1.2.

Two ways to close it:

1. **AMSS `rdevmap.c`** — decode the `cmd` switch behind
   `Invalid cmd: %d` / `wrong device: %d` / `Invalid DEVMAP State: %d`.
2. **Hardware, and it is one file.** An empty `usb.key` at the SD root of a
   **locked** 1.1.2 console. If the port appears, the whole chain is confirmed
   end to end and no key is needed. If it does not, then argument 2 = 6 is not
   the enable state and the two routes only look similar.

Option 2 is the cheapest experiment the project has — cheaper than the
`61u.key` work, because it needs no valid key, no JTAG, and no AT channel.

### 35d. The AMSS side cannot be reached by raw scan (method note)

Tried and failed to reference the `rdevmap.c` log records at `0xd568f8`–
`0xd569c8` in AMSS: absolute dword over the whole file, Thumb `adr`, ARM
`add pc`, ARM `ldr [pc]`, and Thumb-2 `movw`/`movt` pairs. **All zero** — even
the whole-file data-pointer search, while the *string* addresses in the same
records do have data pointers. So the record table is reached through a
load-time-relocated base that is not present in the file.

⛔ **DISPROVED 2026-09-29 by the RAM dump (§36c).** It is *not* a relocated
base: the AMSS RAM is byte-identical to the AMSS image in every segment in
range — zero relocations. The real explanation is that these are log-message
tables from a build with logging compiled out, so the tables are dead data
that no code references. The Ghidra-import plan is unnecessary for this
question, and the log strings are a dead end in principle, not just for my
scanners.

## 36. TripleOxygen 1.1.2 RAM dump — acquired, and it DISPROVED two of my claims (2026-09-29)

Fausto (OpenZeebo / TripleOxygen) had a RAM dump from a 1.1.2 console
published. Got it, verified it, and it was worth more as a **disproof** than as
a source of pointers.

### 36a. What was downloaded

`https://www.tripleoxygen.net/files/devices/zeebo/dump/` →
`~/projects/zeebo-lle/dump/`, extracted with `7z`. Both RAM MD5s match
`ram/1.1.2/md5.txt` exactly:

| file | size | md5 | verified |
|---|---|---|---|
| `ram/1.1.2/0x00000000_0x01ffffff.7z` | 32 MB | `84490c487e2579c1ca6c1440491aecbf` | yes |
| `ram/1.1.2/0x10000000_0x17ffffff.7z` | 128 MB | `b5c747718e9b5dd2c8c1c70f999e3517` | yes |
| `regs/*` (5 files) | 268 KB | — | — |

Extracted timestamps are **2011-07-16**, matching the NAND images dated
2011-07-18 — same era, same device class.

**NAND not downloaded:** `zeebo-lle/nand/md5.txt` already contains exactly the
remote `dump/nand/1.1.2/md5.txt` hashes (`057fd078…`, `4027ffa2…`), so that
dump was already fetched and verified. Note the rendered directory listing
*truncates filenames* (the date column concatenates onto the name) — the real
names are `0xa8600000_34c` and `0xfffef000_fff`, not `…_34c2` / `…_fff2`.

### 36b. The relocation map (APPS)

The RAM slice maps 1:1 onto the ELF paddr space, so byte-comparing RAM against
`1.1.2_APPS.bin` yields the load-time relocations for free. Result:

| segment | paddr | diffs | reloc-looking |
|---|---|---|---|
| `0x1140c000` RWE | data/relro | 5691 | **483** |
| `0x1001c000` RW | | 54 | 20 |
| `0x10000000` RWE | | 359 | 2 |
| `0x1013a000` RE | **the big code/rodata segment** | **0** | 0 |
| all other code segments | | 0 | 0 |

**Every code segment is byte-identical to the file.** The ELF *is* what
executes. Relocations live only in `0x1140c000`+, and 154 of the 483 point
into `0x14300000` — an address range that exists in RAM but is **outside every
ELF segment**, i.e. `.bss`/heap allocated at runtime. Those are the live
objects the static image cannot see.

### 36c. ⛔ Disproof 1: the log-record tables are DEAD DATA

§28e claimed the `dsatparm` log strings are reached through a 20-byte
log-record table indexed by `{line, record_ptr}` pairs in the function's
literal pool. §30a then listed "pointer-to-record tables" as one of the five
real addressing forms on this image, and §35d guessed the tables were reached
via a load-time-relocated base that is absent from the file.

**All three are wrong.** With the relocated RAM in hand:

| target | ptrs in NAND image | ptrs in live RAM |
|---|---|---|
| the *string* `dsatparm_exec_lctusblock_cmd: fs_write success` (`0x108a5b4e`) | 1 (`0x1119fb4`) | 1 |
| the *record table* at `0x1119fb4` | **0** | **0** |
| the *string* `cannot find card0 usb.key` (`0x104f43e5`) | 1 (`0x10c4cdd8`) | 1 |
| that record (`0x10c4cdd8`) | **0** | **0** |
| record `0x102d6b20` (`cannot create usb.key`) | **0** | **0** |

The chain is `string ← record table ← nothing`. The record tables are the
terminus. Same on the modem side: the AMSS `rdevmap.c` record run
`0xd568f8`–`0xd569c8` has **zero** pointers into it anywhere in the 32 MB modem
RAM — while the strings inside those records *do* have their pointers (53 of
them, to `0x143bd00`–`0x143be00`).

This is the signature of **logging compiled out of the release build**: the
message tables and their strings stay in `.rodata`, but the code that would
index them is gone. So:

- The log strings are **not** a path to code. They are dead data with a
  filename and a message, and nothing more.
- §30a's list of addressing forms must drop "pointer-to-record"; what exists is
  pointer-to-record *as a data layout*, with no code side.
- §35d's "load-time-relocated base" is dead — the RAM dump, which was supposed
  to prove it, disproves it. **AMSS RAM is byte-identical to the AMSS image in
  every segment in range: zero relocations, zero diffs.**

That is the fourth and last of these corrections, and the most useful, because
it means the log strings that kept looking like breadcrumbs (§26, §28e, §30a,
§34b) are a dead end *in principle*, not just for my scanner.

### 36d. `usb.key` state, live

The one-shot state struct the check dereferences (`ldr r0,[pc,#0x108]` @
`0x107639dc`) is at paddr `0x1145982c` and is **live and armed**:

```
+00: 0x301  0x1  0x1  0x1388          (0x1388 = 5000, a timeout in ms)
+10: 0x1    0x104f4424  0x10000  0x11459b08
+20: 0x0    0x0  0x2  0xdead
+30: 0xdeaf 0x4  0x0  0x0
```

`0x104f4424` is the string **`/mmc1`** — so `/mmc1/usb.key` is *composed at
runtime* from the device prefix held in the struct, not hardcoded (the literal
`/mmc1/usb.key` in `.rodata` is a template). `0x11459b08` is a **function
pointer table** whose entries include `0x10763931` and `0x10763b91/95` — the
same `fs_hotplug.c` region as the check itself, so the `usb.key` check is a
*method on a mount/device object*, which is what §35a decoded it as.

`check_61u_key`'s cached open results (`g` at `0x1141e4f8`, `g+4` = mcp,
`g+8` = card0) are **both 0/NULL** in the live dump — the check had not run, or
neither key file existed, at dump time.

### 36e. The LCT/AT path never ran on this console

The 67-byte LCT value buffer (§33b) lives at `0x1434d881` — a runtime address
in the `0x14300000` region, present in RAM though outside the ELF. All 67 bytes
are **zero**. Combined with §29c's negative reachability result: the
`+LCTUSBLOCK` write primitive and the `+LCTSN` read path are present in the
image but **inert on this console**. That is consistent evidence for §29d's
"circular" reading, obtained independently of any hardware.

(Content deliberately not read: that buffer is the device's SN/IMEI, which is
out of scope per §28g. Population status is all this needed.)

### 36g. ⛔ §36d was WRONG in two ways — both audited at instruction level (2026-09-29)

The `usb.key` conclusion in §35/§36 was resting on two claims that do not
survive re-derivation. Both were mine and both are retracted here.

**Wrong #1 — the vtable.** §36d read "the check is a method on a mount/device
object" off a vtable dump. Slot-by-slot dump of all 32 words at `0x11459b08`
shows **no entry equals `0x107639da` or `0x107639db`**. The check is not a
method on that table, and "same `fs_hotplug.c` region as the table's other
entries" is proximity, not a call relationship. §36d's inference is void; the
fact that four objects point at `0x11459b08` (§36a) is unchanged and is a
separate observation.

**Wrong #2 — the check is dead code.** This is the bigger one, and it kills
§35b/§35c as a plan. `0x107639da` is a genuine function start (`10 b5` =
`push {r4,lr}`, preceded by `10 bd` = `pop {r4,pc}` from the previous
function), but:

```
python3 tools/refs.py firmware/1.1.2_APPS.bin 0x107639da
  # 0 hit(s) for 0x107639da in [0x10000000,0x1140c000)
```

Zero. No `bl`/`blx` from any Thumb call site in the whole text range, no ARM
`ldr pc,[pc,#-4]` PLT slot resolving to it, and no LE32 dword `0x107639da` or
`0x107639db` anywhere in the file. The same scanner, run against
`check_61u_key @ 0x108d081c`, correctly returns its one caller
(`bl @0x108d2694`) — so this is a real negative, not a tool failure.

So the `usb.key` presence check is **compiled in but unreferenced on APPS**. It
is not a vtable method (Wrong #1), so there is no dispatch slot feeding it
either. The `(0,6)` / `(1,4)` RDevMap pair in §35b therefore describes a path
that **no caller in 1.1.2 APPS can reach**. It is not a live unlock route on
this build.

Consequences, which reverse the plan's priority:

- The wiki's `usb.key` recipe targets **1.1.1**; on 1.1.2 the check that would
  consume it is unreachable, which is a far better explanation for
  "works on 1.1.1, not 1.1.2" than any theory about extra paths.
- The §35c hardware test (empty `usb.key` on a locked 1.1.2) is predicted to
  be a **no-op** and is not worth running as a keyless-unlock attempt.
- What is still live and worth testing is the `61u.key` route: `check_61u_key`
  has a real caller, and its `mcp`-absent fail-open (§32d) reaches the same
  `(0,6)` state.
- The RDevMap `arg2 = 6` unknown (§35c) is unchanged and still the blocker for
  claiming any keyless unlock, but it now only matters on the `61u.key` path.

**Still not established, do not assert:**

- Whether the one-shot flag at `[0x11459830]` is ever set. The struct at
  `0x1145982c` is live in RAM and `+04 = 1` (armed), and `+14` is the string
  `/mmc1` — but "armed" only means the *branch would* proceed if something
  called the function. Nothing does. The `+2c/+30` `0xdead`/`0xdeaf` words are
  still uninterpreted; do not call the struct "vestigial", call the *function*
  unreferenced, which is now proven.
- `0x1145982c` is in the APPS `RWE` segment: NAND file offset `0x139682c`,
  loaded into RAM. The RAM dump differs from the image there (`+00 0x301`
  versus `0`, `+0c 0x1388` versus `0`), so the live struct was initialized or
  changed at runtime. Its file-backed location does not mean the firmware
  writes it in any traced path.
- Whether `/mmc1` is NAND, SD, or a generic hotplug mount. `/mmc1` appears in
  a device-name enumeration next to `usb1`/`ftl1`, and `fs:/MMC1/sdtestfile.txt`
  exists separately. Do **not** write "internal NAND". (§36d's "composed at
  runtime from the device prefix" is also wrong: the code uses two complete
  literals, `/mmc1/usb.key` at `0x10763d70` and `/usb.key` at `0x10763d88`,
  with no prefix concatenation.)

### 36h. §36c's "logging compiled out" is also wrong — the log calls are live

§36c concluded the `fs_hotplug.c` log records are dead data from a build with
logging stripped, on the strength of zero data-pointer references. That
reasoning fails, because the records are reached the way §30a already
established for the `61u.key` strings: a **`ldr` from a literal pool inside the
function itself**, which is an *instruction* reference, not a data pointer.

```
find_str_refs.py --addr 0x10c4cdd0  ->  lit @0x10763b00  (+ dat @0x10763d80)
find_str_refs.py --addr 0x10c4cde4  ->  lit @0x10763b0e  (+ dat @0x10763d84)
```

And those two `lit` hits are exactly the `blx 0x105c2ef4` log calls in the
`usb.key` function (`cannot find card0 usb.key` at `0x10763b04`,
`we found the usb.key in card0` at `0x10763b12`). The records are properly
formed: `{id, flags, msg_ptr, file_ptr, enabled}` with `file_ptr` =
`0x104f446c` = `fs_hotplug.c` for all of them, and `+08`/`+1c` pointing at the
two messages.

`0x105c2ef4` is a real ARM PLT (`ldr pc,[pc,#-4]`, literal `0x1014e903` at
`+4`) resolving to `0x1014e902`, which allocates and formats — not a stub.

This is the **fifth** instance of the same lesson (§27, §29a, §30a, §2b), and
it is the reason §36c's "dead end in principle" has to be withdrawn wholesale:
zero data pointers never meant no code reference on this image. §36c's other
finding — AMSS RAM byte-identical to the AMSS image, zero relocations — is
unaffected and still stands.

### 36i. The log-record table is a *live* format, and `fs_hotplug.c` has an
assertion about mount state

Because §36h shows the log path works, the record set is worth reading as
data rather than dismissing. The three records at `0x10c4cdd0` /
`0x10c4cde4` / `0x10c4cdf8` include
`Assertion hdev->dev_state == DEV_MOUNTED failed` and
`Assertion !init_complete failed`, both tagged `fs_hotplug.c`. So the file's
own invariants are "handle mounted" and "init complete" — which is consistent
with a hotplug callback that only makes sense once a device is mounted, and
is a reason to expect the (unreferenced) check to have been *dispatched from a
callback* in some build configuration.

### 36f. What the dump did *not* settle

The §35c question — whether RDevMap argument 2 = 6 means "port enabled" — is
still open, and this dump does not answer it. The APPS side is now fully
understood (client marshals the tuple, §32c) but the service state lives on
the modem side, and the modem RAM is identical to the AMSS image, so there is
no extra runtime state to read.

**Superseded in part by §36g:** the §35c hardware test (empty `usb.key` on a
locked 1.1.2) is *not* the cheapest way to close this, and is predicted to
change nothing, because the function that would read `usb.key` has zero
callers in 1.1.2 APPS. The `usb.key` file remains worth creating for 1.1.1
compatibility, not as a 1.1.2 unlock attempt.

The remaining way to close the `arg2 = 6` question is the AMSS `rdevmap.c`
service switch, or a hardware test on the **live** `61u.key` path — e.g.
`mcp/61u.key` absent, which §32d/§33a show reaches the same `(0,6)` state via
a genuinely reachable caller (`bl @0x108d2694`).

## 37. Trigger search + the full RDevMap caller census (2026-09-29)

Attacking the two remaining "who/when" questions from the APPS side.

### 37a. The trigger chain is two more levels up, and it dies at the top

Walking outward from `check_61u_key` with `tools/refs.py`:

```
0x108d081c  check_61u_key
  <- bl @0x108d2694          (inside fn~0x108d25c2)
0x108d25c2
  <- bl @0x108d2e66          (inside fn~0x108d2c02)
0x108d2c02  <- NO bl/blx, and no LE32 pointer to it
0x108d2c03  <- LE32 at 0x108d4f18  (odd = Thumb-form function pointer)
```

So the chain is `0x108d2c02 → 0x108d25c2 → 0x108d081c`, and the top of it has
exactly one inbound reference of any kind: a **data pointer** at `0x108d4f18`
holding the Thumb-form address. That is the §36h pattern again — a table
reference, invisible to a caller scan.

**The top of the chain is not yet resolved, and I am not going to call it
live.** `0x108d4f18` has no *inbound* reference either: `find_str_refs
--addr 0x108d4f18` returns 0 hits, and a full-image LE32 sweep for any
pointer into `0x108d4e00–0x108d5200` returns only incidental code-word
matches (e.g. `0x810f38 → 0x108d4ead`, which is a `ldr` literal, not a
pointer). So there are two possibilities and I cannot yet distinguish them:

1. `0x108d4f18` is a **class/method descriptor**, dispatched indirectly from a
   computed base — in which case `check_61u_key` is reachable and the trigger
   is a vtable dispatch I have not located; or
2. it is a **stale/never-registered descriptor** in the same unreferenced
   cluster as the `usb.key` check.

Context that mildly favours (1): the surrounding words are not random. The
same word-run carries `Core_App_Load` (`0x108d4f20`) and the string
`fs:/MMC1/sdtestfile.txt` (`0x108d4ef8`), both real live subsystem strings,
and `0x1141e508` — a RAM address in the same `RWE` segment as the `61u.key`
global `g` at `0x1141e4f8`. A descriptor wired to a live subsystem looks more
like (1) than (2). **That is an argument, not evidence.** Next step for this
item is to find who loads the base of the region and indexes it, not to keep
adding function-pointer hits.

### 37b. Full census of RDevMap client call sites — the `arg2` value space

`tools/refs.py firmware/1.1.2_APPS.bin 0x1079e4a0` → **22 hits**, 19 distinct
`blx` sites after dedup. I hand-verified the four that matter to this project
against `tools/dis.py`; the rest are a raw register-arg census and are *not*
yet verified, so treat the table as a worklist.

Hand-verified (`r0`, `r1`, `r2` immediately before the `blx`):

| site | r0 | r1 | r2 | context |
|---|---|---|---|---|
| `0x108d07ea` | 1 | 4 | 0 | `fn~0x108d07a0`, the near-clone: after `strcmp == 0` |
| `0x108d0816` | 1 | 0 | 0 | tail of the preceding function, after a free/`0x109832d0` pair |
| `0x108d082e` | **0** | **6** | fmt | `check_61u_key`: mcp resolve returned nonzero (§30e fail-open) |
| `0x108d086a` | 0 | **6** | fmt | `check_61u_key`: `strcmp` matched |
| `0x108d0876` | 0 | **0** | fmt | `check_61u_key`: card0 resolve failed **or** strcmp mismatched |

Three things fall out of this that the older sections had slightly wrong or
underspecified:

1. **`r0` is not uniformly 0.** The clone at `0x108d07a0` and the tail at
   `0x108d0816` both send `r0 = 1`. §32d's "`r0` is 0 on all three paths" is
   true only of `check_61u_key`, and was over-stated as a general property.
   Per §32c `r0` is RPC argument 1, so **argument 1 discriminates the caller,
   not the outcome** — which is what you would expect if it is a
   device/port selector.
2. **The near-clone sends `r1 = 4` where `check_61u_key` sends `r1 = 6` for
   the same "keys matched" event.** So `4` is *not* simply "the success value"
   and `6` is not uniquely "unlock". §35b leaned on `6` being the shared
   success value; the census shows the value is caller-dependent, which
   weakens "6 = port enabled" further and strengthens the §34a reading that
   argument 2 is a **command/state selector interpreted server-side**.
3. **`0x108d0816` is a third outcome the older flow never mentioned**: a
   `r0=1, r1=0` report emitted after a teardown (`0x109832d0` twice, between
   two null checks on `g+8`). It is not part of `check_61u_key`, but it is in
   the same file and fires on the same global.

**Method warning, and it is a repeat of §27/§29a/§30a/§2b/§36h:** I first
tried to extract all 19 tuples with a backwards-scan script and it silently
printed `?` for every register, because the regex used `group(1)` where
`group(1)` was the *mnemonic* group and the register was `group(2)`. The
failure mode is a plausible-looking table of all-`?`, not an error. The four
rows above were then read by hand from the disassembly. **Do not trust any
bulk arg extraction on this image without spot-checking at least one row by
hand.**

### 37c. The interface id the client loads

`0x1036942a` (`ldr r5,[pc,#0x1d8]`) reads the literal at `0x10369606`, whose
value is `0x2a7c3000`. That value is **outside every APPS LOAD segment** — it
is a relocated pointer into the shared-memory region, so the RPC program /
interface id is only materialised at runtime and **is not readable from the
NAND image**. This is a concrete reason the §32d/§34a server-side question
cannot be closed from APPS alone, and it is the same lesson as §33b's
`0x1434d881`: relocated globals in the `0x14xxxxxx` range have no file
backing.

Net: the static route to `arg2` semantics runs through **AMSS `rdevmap.c`**
(or Ghidra against the modem image), not through more APPS scanning.

## 38. AMSS log records are *provably* dead — the log route to `arg2` is closed (2026-09-29)

Quick win 3 attempted: reach the `rdevmap.c` `cmd` switch through the
`Invalid cmd: %d` / `Invalid DEVMAP State: %d` validation strings, the way
§36h reached the APPS `fs_hotplug.c` records. It fails, and for a decisive
reason that finally **reconciles §36c**.

### 38a. The strings are there, and one is shared across subsystems

`Invalid cmd: %d` lives at `0x143bdbb` and appears as the `msg` field of
**eight** different log records, each tagged with a different source file:

| record | file |
|---|---|
| `0xd56b08` | `rdevmap.c` |
| `0x1374860` | `wms.c` |
| `0x13753f0` | `wmscfg.c` |
| `0x1375724` | `wmsdbg.c` |
| `0x16ebbc18` | `wmsdc.c` |
| `0x16f9d578` | `wmsdem.c` |
| `0x1707e180` | `wmsmsg.c` |
| `0x17350148` | `wmscm.c` |

So the string is a generic log message; the *rdevmap* one is the record at
`0xd56b08` (`id=0x100b5c, flags=0x8, msg=0x143bdbb, file=0x143bd5f, enabled=1`).
That detail matters: even if the log path were live, this string alone would
not localise the rdevmap switch.

### 38b. But no code loads the rdevmap record block at all

I built a **complete** `ldr rX,[pc,#imm]` index over every code segment of the
AMSS image — 291,233 literal-load sites across 224,445 distinct literal slots
— and asked how many point into the rdevmap record block `0xd568f8–0xd56c00`:

```
ldr-literal sites pointing into rdevmap record block: NONE
```

Zero, out of 291k. That is a far stronger negative than §35d's (which
searched one window) or §36c's (which searched data pointers). It also holds
against the addressing forms §36h proved necessary on APPS, because a
literal-pool `ldr` is precisely the form that made the APPS records reachable.

**Therefore the AMSS log records are dead data — logging really is compiled
out of the modem image.** §36c was *right about AMSS* and wrong only in
generalising that to APPS, where §36h found the records live after all. Both
halves are now settled by the same method applied to each image separately:

| image | log records | §36c's claim |
|---|---|---|
| APPS | **live** (§36h, `lit @0x10763b00` / `@0x10763b0e`) | wrong |
| AMSS | **dead** (§38b, 0 of 291,233 ldr-literal sites) | right |

### 38c. Consequence for the `arg2` question

The log strings were never a viable route into the `rdevmap.c` switch, and now
that is proven rather than suspected. The `Invalid cmd: %d` / `Invalid DEVMAP
State: %d` / `wrong device: %d` validation family **cannot** be used as
breadcrumbs, in either image.

So the remaining options for pinning down `arg2` are, in order of expected
payoff:

1. **Ghidra / manual RE of the AMSS `rdevmap` service function** — find the
   RPC handler by its program/version registration strings
   (`unable to register (RDEVMAPPROG, RDEVMAPVERS, sm)` at `0x143bd5f`'s
   neighbourhood) rather than through logging. This is the only real static
   route left.
2. **The RPC dispatch table**, if one can be located from the interface id
   structure — but §37c shows the APPS-side id (`0x2a7c3000`) is a relocated
   shared-memory pointer with no file backing, so this likely needs a RAM
   dump of the modem taken while a call is in flight.
3. **Hardware on the live `61u.key` path** — `mcp/61u.key` absent reaches
   `RPC(0,6)` via a reachable caller (§37a caveat: the top of the chain is
   still unresolved, so "reachable" is about the *function*, not proven
   execution).

None of these is a quick win. Items 1–2 are a separate RE project against the
modem image; item 3 needs the console. **The honest position is that the
`arg2` semantics is the one blocker the project cannot close with the tooling
currently in the repo, and it should stop being described as a quick win.**

## 39. `+LCTUSBLOCK`: the two open questions, and a tools.py bug (2026-09-29)

Pushed on §28's `+LCTUSBLOCK` open item. One real tool bug found, one question
answered negatively (with evidence), one question answered *structurally* (the
command table is now mapped).

### 39a. ⛔ Bug in `tools/refs.py` — the ARM PLT scan never matched anything

The ARM PLT stub is `ldr pc,[pc,#-4]` = `0xe51ff004`, and I had written the
match as `(w & 0xFFFF0000) == 0xE51FF000`. That is wrong: the offset lives in
the low 12 bits, so `0xe51ff004 & 0xFFFF0000` is `0xE51F0000`, not `0xE51FF000`.
**`scan_plt()` therefore returned zero matches, silently, forever.** Fixed to
`(w & 0x0FFFF000) == 0x051FF000`.

This matters for credibility, so all earlier negatives were re-run with the
fixed scanner:

| target | before (buggy) | after (fixed) | conclusion |
|---|---|---|---|
| `0x107639da` (usb.key check) | 0 | **0** | §36g holds |
| `0x108d2c02` (trigger top) | 0 | **0** | §37a holds |
| `0x108d2c03` | 0 | **0** | §37a holds |
| `0x108d25c2` | 1 | 1 | unchanged |
| `0x108d081c` (`check_61u_key`) | 1 | 1 | unchanged |
| `0x108d07a0` (near-clone) | 0 | **0** | still uncalled |
| `0x108d06ee` (key-file open) | 2 | **3** | new: ARM PLT `0x112df9b0` |

**Every §36g/§37a negative survives**, and they are now *stronger*, because the
PLT arm of the scan actually runs. The `+8` of extra hits is also real: the
thunk table at `0x112df9a0` is a run of `{literal, ldr pc,[pc,#-4]}` pairs that
tail-branches into the validation helpers — so `0x108d06ee` is imported through
a thunk as well as called directly twice inside `check_61u_key`.

### 39b. ❌ `+LCTUSBLOCK`'s `/61u.key` target partition is NOT statically
determinable — and the obvious inference does not survive

§28d inferred "relative ⇒ mcp" from `lctsys/61s.dat` (relative) sharing a file
with `fs:/mcp/lctsys/61s.dat` (absolute). I went looking for a general
convention and there isn't one. The full string inventory:

```
fs:/lctsys/            fs:/lctsys/autotestreport*.txt
fs:/card0/lctsys       fs:/mcp/lctsys/sdautocopy.log
fs:/mcp/lctsys/61s.dat  fs:/mcp/
lctsys/61s.dat  lctsys/imsi.dat  brew/lctsys/sysconfig/*.dat
/61u.key  fs:/mcp/61u.key  fs:/card0/61u.key
```

So `lctsys` is addressed under **three different roots** in this same image.
There is no single "relative means mcp" rule to generalise from. What actually
holds:

- For the two `lctsys/*` files that exist in both forms, the absolute form is
  `fs:/mcp/lctsys/...` — weak supporting evidence that the `lctsys` tree sits
  on mcp, but `fs:/lctsys` and `fs:/card0/lctsys` show other code disagrees.
- **`/61u.key` is not even the same convention** as its siblings. `+STORENEWPIN`
  passes `lctsys/61s.dat` (relative to cwd) while `+LCTUSBLOCK` passes
  `/61u.key`, whose leading `/` means *root of the current volume*. Whether the
  LCT applet's current volume is mcp or card0 is a runtime property with no
  file backing.
- `OEMefs_GetNativePath` is the OEMFS path-conversion API and would answer
  this directly, but in this image the name appears **only as a log string in
  `core_ui.c`** (`0x104dd91f` / `0x104dd966`, reached from `core_ui.c` log
  records) — it is not an importable symbol, so it gives no handle.

**Verdict: §28d's "strong inference" is downgraded to unresolved.** Do not
build a plan on "`+LCTUSBLOCK` writes `fs:/mcp/61u.key`" without hardware
confirmation. The cheap confirmation is unchanged and still valid: run
`AT+LCTUSBLOCK="AAAA"` and then look for `/61u.key` on *both* volumes.

### 39c. The AT command table is a shared name pool (structural, new)

While chasing the above, the registration mechanism turned out to be legible,
so it is recorded even though it does not answer §28f.

AT command names live in a **shared pool** at `0x113d0900–0x113d0b80`, entries
laid out as:

```
+16  name, NUL-padded inline
+00  0x00018122
+00  0x00010001
+00  ptr  (0x114e03xx — RWE RAM)
+00  ptr  (0x114e03xx — RWE RAM)
+00  handler pointer (Thumb, low bit set)
```

Confirmed by inspection: the `+LCTUSBLOCK` entry at `0x113d09dd` carries
handler `0x10aff100`, and `+STORENEWPIN` at `0x113d09b4` carries
`0x10afef80` — both matching the §28 handlers exactly.

Each `dsat*.c` module has its own registration function pointing into this
shared pool; e.g. `0x10536790` and `0x10536470` are `dsatvoice.c` registrars
(their literal pools carry `dsatvoice.c` at `0x105367ec`). The `+LCTUSBLOCK`
entry itself has **no dword reference to its address**, so the LCT registrar
must be reached through the `0x114e03xx` RAM indirection.

**Why this still does not close §28f.** Registration happening at init proves
the *parser* exists, not which *transport* carries it. The remaining hop —
ATCOP/DSAT registration down to a specific SIO/UART port — is exactly the
hardware/port question §28f already flagged. And there is a discouraging
signal in the strings: `diagcomm_assign_port_cb called in IDLE`
(`0x114449b`), `Invalid DTR change: UART1` (`0x11490c8`), and
`fail to return DIAG port` all point at DIAG-port assignment being entangled
with UART enumeration. If the parser only rides the DIAG port, the write
primitive is circular. **That must be tested on hardware, not assumed.**

### 39d. ⛔ The static `+LCTUSBLOCK` path is EXHAUSTED — both open questions are
hardware-only from here

Closing note on this investigation, and the reason the remaining work moved to
`HARDWARE_TODO.md` rather than staying in `HANDOFF.md`.

Both of §28f's open questions are now reduced to a single hardware command:

```
AT+LCTUSBLOCK="AAAA"
```

That one command answers **both**:

- **which volume** `/61u.key` resolves to — §39b proved this is not derivable
  from the image, because there is no path convention to generalise (three
  roots for `lctsys`) and the leading `/` defers to a runtime "current volume".
  The read is: look for the new file on **both** volumes.
- **which port** carries the parser — §39c proved registration is
  unconditional at init (so the command *exists*) but says nothing about the
  transport. The read is: does any port answer `AT`/`OK` while DIAG is locked.

**Nothing further can be learned about `+LCTUSBLOCK` from the firmware images
with the tooling in this repo.** Specifically, do not re-attempt:

- inferring the partition from sibling relative paths (refuted, §39b);
- using `OEMefs_GetNativePath` as a handle (it is only a `core_ui.c` log
  string, §39b);
- mapping the parser to a port via the `dsat*.c` registrars or the shared name
  pool (they stop at registration, §39c);
- treating `lctsys`'s three roots as a bug to be explained away (it is a real
  property of the image — other code genuinely addresses `fs:/lctsys` and
  `fs:/card0/lctsys`).

The remaining static items are unrelated to `+LCTUSBLOCK` and stay in
`HANDOFF.md`: the AMSS `rdevmap` service function (§38c) and the
`check_61u_key` trigger (§37a). **So `+LCTUSBLOCK` is no longer a static
target at all — it is a hardware item, tier B, in `HARDWARE_TODO.md`.**

## 40. RDevMap decodificado: `arg2` é *device id*; e um handler AT vivo para `/usb.key` (2026-11-23)

Esta seção fecha o §38c e corrige o §37b, e aparece junto com a importação do
material do Z2Shell (`external/z2shell/`, cross-check em
`docs/z2shell_crosscheck.md`). Tudo abaixo foi verificado instrução a instrução
nesta imagem 1.1.2 — nenhuma conclusão vem do projeto externo.

### 40a. ⛔ `arg2 = 6` NÃO é código de status: é o *device id* do RDevMap

O §32c/§33a já tinham localizado o callee como `rdevmap_clnt.c`. Agora o
*procedimento* também está identificado, por uma prova interna: o literal pool do
stub `0x103693E8` carrega mensagens específicas do procedimento —
`"rdm_assign_port: No client for task %d"`, `"...RPC call rejected, reject status
= %d"`, `"...Error on server side..."`. O nome do procedimento está no binário.

Os parâmetros também têm nome, do lado modem:

```
handle_app_opening(): calling rdm_assign_port service=%d, device=%d
handle_app_closing(): rdm_assign_port to RDM_NULL_DEV failed for service=%d
Assertion (device > RDM_FIRST_DEV) && (device < RDM_DEV_MAX) failed
Assertion RDM_SRV_USE_DEV(service, device) failed
```

Ou seja `rdm_assign_port(service, device[, cb])` — e `device` é um valor de um
enum validado por assertion, não um código de erro.

A tabela de nomes está no AMSS, em **`0x17567744`** (array de ponteiros, 24
entradas, começa em `NULL DEV` e termina em `MAXDEV`). Lida inteira:

| id | nome | id | nome |
|---|---|---|---|
| 0 | NULL DEV | 12 | USB NET WWAN |
| 1 | UART1 | 13 | APPS uP DATA |
| 2 | UART2 | 14 | APPS uP DATA1 |
| 3 | UART3 | 15 | APPS uP DATA2 |
| **4** | **USB MDM** | 16 | APPS uP DATA3 |
| 5 | USB MMC | 17 | APPS uP DATA4 |
| **6** | **USB SER1** | 18 | APPS DATA11 |
| 7 | BT NA | 19 | 3RD PARTY OS |
| 8 | SMEM DS | 20 | APPS NMEA |
| 9 | LSM CSD | 21 | BREW EX DATA |
| 10 | USB SER2 | 22 | BREW EX NOTI |
| 11 | BT SPP | 23 | MAXDEV |

A indexação é usada literalmente pelo getter do modem, Thumb em `0x16E07BFA`:

```
if (dev >= 0x18) { *out = 0; return 0; }      ; 0x18 = 24 = MAXDEV
name = table[dev]                             ; ldr [table + dev*4]
copia(out, name, 13)                          ; 13 = maior nome ("APPS uP DATA4")
```

**Consequência imediata:**

```
check_61u_key 0x108D081C   ->  rdm_assign_port(service=0, device=6 = "USB SER1")
clone 0x108D07A0           ->  rdm_assign_port(service=1, device=4 = "USB MDM")
```

E o caminho "código 0" é `device=0`, que a mesma tabela chama **NULL DEV**: ou
seja, o ramo de *mismatch* **desmapeia** a porta (`"rdm_assign_port to NULL with
service %d"`). A função não relata status nenhum — ela liga (USB SER1) ou
desliga (NULL DEV) o mapeamento do DIAG.

Isso **fecha o §38c** (não há "switch do rdevmap.c" a decodificar: 6 não é
comando nem estado, é o device) e **explica o §37b** (4 vs 6 não é "sucesso
diferente": são dois devices; 0 vs 1 são dois serviços). Também dá sentido
literal ao caminho do wiki que este projeto citava desde o começo — *AUXSETTINGS
> SIO Configuration > Port Map > Diag > "USB SER1"* é, no código,
`assign_port(service, USB SER1)`. E o fail-open (§30e) passa a ter significado
concreto: chave interna ausente → `assign(0, USB SER1)`, o mesmo que um par de
chaves igual.

**O terceiro argumento.** `check_61u_key` passa `r2 = 0x108D07A1` (o clone com
bit0 Thumb), carregado da palavra única em `0x108D08CC`; o clone passa `0`. O
stub resolve esse ponteiro numa tabela com limite de `0xC8` (`0x10B2E874`)
antes de serializar, e existe o stub irmão `rdm_assign_port_cb_type_clnt_0` —
leitura provável: **callback de conclusão**, registrado por id. Consequência para o §39a:
"`0x108D07A0` uncalled" continua verdadeiro para *chamada direta*, mas o
endereço **é** referenciado (como 3º argumento) e o código pode executar.

**Aberto ainda:** (a) nome dos serviços — não há tabela de nomes equivalente e a
inferência "service 0 = DIAG" é forte mas não provada; (b) se `assign_port`
persiste o mapa ou exige o ciclo open/close (`"srv: %d fail to open port"`,
`"Open and close callbacks not registered"`).

### 40b. Tabela AT: layout exato, e `+LCTUSBDISABLE` toca `/usb.key`

O §39c tinha o layout "aproximado". Com endereços alinhados, ele é:

```
[nome inline][padding até 8][id u32][flags u32][p1 u32][p2 u32][handler Thumb]
```

Confirmado nos dois pares conhecidos: `+STORENEWPIN` em `0x113D09B0` → handler
`0x10AFEF81` em `0x113D09D4`; `+LCTUSBLOCK` em `0x113D09DC` → `0x10AFF101` em
`0x113D0A00`.

Procurando um **terceiro** consumidor de `/usb.key` (o hotplug do §36g está morto,
mas a string aparece em três lugares), achei `0x103611EE`:

```
0x10361206  movs r1, #0x40
0x10361208  adr  r0, "/usb.key"          ; 0x103612CC
0x1036120A  blx  0x112A116A              ; wrapper varargs (log/format?)
0x1036120E  cmp  r0, #0
0x10361210  bge  0x10361220
...
0x10361224  bl   0x1033088C              ; core_ui.c:0xbde -> [shell+0x54](3, arg, 0x7000)
```

e esse handler é referenciado **exatamente uma vez** no binário inteiro:
palavra `0x103611EF` em `0x113D0950` — a entrada **`+LCTUSBDISABLE`**.

`0x1033088C` é código de `core_ui.c` (log `"*dbgprintf-%d* %s:%d"`, arquivo
`..\..\apps\core\core_ui.c`, linha `0xBDE`) e termina em `blx [r0+0x54]` com
`(cmd=3, arg, flags=0x7000)` — **a mesma vtable+0x54** que o §2d-i descreve como
"AUXSETTINGS enable".

O que isso muda: na 1.1.2 o `usb.key` não é consumido no hotplug (provado morto,
§36g + §40c); **o consumidor vivo é um comando AT**. Isso não fecha o §28f
(transporte do parser AT segue desconhecido), mas troca o alvo: em vez de
adivinhar a partição de `/61u.key`, o teste vira "o parser AT responde antes do
DIAG?" e a consequência é um caminho conhecido.

**Não fechado:** se `0x112A116A` é `open/create` do arquivo ou apenas formatação
da string. É o próximo item estático (o wrapper salva `r0-r3` para montar a
lista de argumentos; o 4º argumento vem de `[sp+0x1c]`).

### 40c. Censo com scanner superset — os negativos agora são "sem referência estática"

`tools/refs.py` só cobre Thumb `bl/blx` e slot PLT ARM. Ele **não** vê tail-call
(`b`/`b.w`), branch ARM, nem ponteiro de função em tabela — e é justamente um
ponteiro de dados sem instrução que sustenta o §37a. Criei `tools/audit_refs.py`:
uma passada por imagem, N alvos, cobrindo (1) palavra LE32 em todo offset par de
todo segmento LOAD, (2) `bl/blx/b/b.w` Thumb, (3) `b/bl/blx` ARM.

Resultados (1.1.2 APPS, 2026-11-23):

| alvo | ponteiros | branches | leitura |
|---|---|---|---|
| `0x108D081C` check_61u_key | 0 | 1 (`bl @0x108D2694`) | confirma §30b |
| `0x107639DA` usb.key hotplug | 0 | 0 | §36g **reforçado** (sem tail-call, sem ponteiro) |
| `0x108D2C02` topo do trigger | 1 (`@0x108D4F18` → `0x108D2C03`) | 0 | §37a como escrito |
| `0x108D25C2` | 0 | 1 (`bl @0x108D2E66`) | dentro de FUN_108d2c02 (único prólogo no intervalo) |
| `0x103611EF` handler AT | 1 (`@0x113D0950`) | 0 | §40b |
| `0x10165CF0` check do marcador de autocópia | 1 (`plt-lit @0x10983560`) | 0 | **corrigido em §40f**: a 1ª versão usou `0x10AD5CF0` (endereço errado) e concluiu "morto" |

Limite declarado na ferramenta: registro de callback em runtime (`blx rN`,
vtable construída em execução) não aparece — "zero hits" prova ausência de
referência **estática**, não ausência de execução.

**Bug colateral corrigido:** `tools/find_str_refs.py` ainda usava `lit + 8` no
braço PLT — exatamente o erro que o §32a retratou e que o §39a corrigiu só no
`refs.py`. Agora usa `entry = lit & ~1` (com fallback `|1` para alvo Thumb ímpar).

### 40d. Correções ao material importado do Z2Shell

Registro para quem for usar `external/z2shell/`; detalhe em
`docs/z2shell_crosscheck.md`:

1. **"`usb.key` checado no mount" (confiança ALTA) — errado.** `0x10C4CDD0`,
   `0x10C4CDE4` e `0x10C4CDF8` são **registros de log** (`{id, flags, msg, file
   "fs_hotplug.c", enabled}`), não handlers; estão **dentro** do APPS.bin (foff
   `0xB88DD0`), não "fora"; a "tabela" em `0x10763D80` tem **zero** referências e
   a região `0x10763D70+` é ilha de dados; e `0x10763D40` (citado como "função de
   polling") é meio de função. O consumidor vivo está no §40b (AT), não aqui.
2. **Autocópia do SD: os dois lados erraram o endereço.** O scan de ponteiro do
   Z2Shell buscou `0x100A1CF1`; esta auditoria buscou `0x10AD5CF0`. `0xA1CF0` é
   *file offset* e o paddr correto é **`0x10165CF0`** — que **tem** referência
   (PLT `0x1098355C`, chamado em `0x108D2BE0`). Ou seja, a conclusão "sem
   chamador" de ambos estava errada; o teste do marcador no SD **não** está
   morto. Correção detalhada no §40f.
3. **`flixfile.dat`:** o arquivo real tem **737 bytes com CRLF**; o artefato do
   repo é o mesmo conteúdo com LF (**708 bytes**), apesar do guia mandar conferir
   737. `external/z2shell/flixfile/make_flixfile.py` extrai do dump do usuário e
   preserva CRLF.
4. **"PWN=True" do v8 é armado pelo harness** (objeto de playback e alvo montados
   à mão; o passo 5 chama o slot direto). No emulador real a matriz dá
   `PWN=False` em 25+ execuções. O `README.md` deles (PARCIAL) é a versão correta.
5. **"Sem ASLR/DEP"** é premissa, não achado: o heap `rw+exec` citado é o do
   emulador, não o do console.

O que se sustenta do material externo: o bug QX (`0x3B750`, `count*0x9C` sem
bound contra o blob), a cadeia loader → StructInit → MatAnim/StreamFixup →
resolver (reproduzida aqui em Linux, Unicorn 2.1.2: `out[0]-values = 0x40`, float
`777.5`, canary `0x51CCE7EC`), o `flixfile.dat` como seletor de applet de boot e
o pipeline `payload.mod` (applet BREW real, HELLO/WORLD no frame de evidência).

### 40e. O que foi importado

`external/z2shell/` (POCs com `TECTOY_MOD` por env, `payload/` sem o binário,
`flixfile/make_flixfile.py`, duas evidências) + `docs/z2shell_crosscheck.md`.
Ver `external/z2shell/PROVENANCE.md` para origem, hashes e **aviso de licença**
(o upstream não tem LICENSE: não publicar `external/` sem permissão do autor).

### 40f. Auditoria do próprio §40 — dois erros meus e um bug de ferramenta (mesma data)

Revisão feita depois do commit `f9fb814`, checando o que eu tinha afirmado.
Três coisas estavam erradas.

**(1) Aritmética de paddr: a autocópia do SD NÃO está morta.**
`0xA1CF0` é *file offset*; o paddr é `0x10165CF0`, não `0x10AD5CF0` como eu
escrevi (errei a soma: `0x2BCF0` virou `0x9BCF0`). No endereço certo:

```
0x10165CF0  <- 1 hit: plt-lit @0x10983560 -> 0x10165CF1
            (literal do thunk ARM em 0x1098355C: ldr pc,[pc,#-4])
```

e o thunk é chamado de `0x108D2BE0`, dentro de `FUN_108D2BCA`:

```
108D2BCA  push {r4,lr}
          ... log ...
108D2BE0  blx  0x1098355C     ; check_marker() -> 1/0
108D2BE4  cmp  r0,#0 ; beq fim
108D2BE8  movs r0,#0
108D2BEA  blx  0x10983564     ; stub -> 0x10369A86 (loga "rdevmap_clnt.c")
108D2BEE  cmp  r0,#0 ; beq fim
108D2BF2  ... [r4+0xC] -> vtable [+0x14](literal, 0, adr-string)
```

`FUN_108D2BCA` tem **1** referência: ponteiro Thumb `0x108D2BCB` em
`0x108D31C4`. A cadeia do marcador existe e é chamada, e depois fala com um
cliente do `rdevmap_clnt.c` — mas o topo é um ponteiro de dados em tabela, o
**mesmo padrão do §37a**. Status correto: *alcançável por referência, execução
no boot não provada*. Nem morto (como eu disse), nem vivo (como o teste
sugere): é o que o teste 4b mede agora.

O check em si (`0x10165CF0`) confirma a leitura do Z2Shell: cria o IFileMgr
(classe `0x01001003`) e chama `[vtable+0x1c]` com
`"fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat"`, devolvendo 1 em
sucesso.

**(2) `refs.py`: o braço PLT reportava o stub 8 bytes antes.** O cálculo era
`la = a + 8 + off` com `off = imm` e teste de bit invertido; para `0xE51FF004`
(U=0, imm=4) o literal está em `a+4`, não em `a+12`. Por isso
`refs.py 0x103693e8` imprimia `0x1079e498`/`0x11130228` onde os thunks reais são
`0x1079e4a0`/`0x11130230`. A contagem de alvos estava certa, mas o endereço
reportado não — e foi esse endereço errado que me levou a escanear o thunk
errado na autocópia. Corrigido (`la = a + 8 ± imm12` conforme U).

Nota sobre o §39a: aquela tabela mistura endereço de stub com endereço de
literal (o layout real é `[literal][stub]`, com o literal 4 bytes **depois** do
stub — ex.: stub `0x112DF9AC`, literal `0x112DF9B0` → `0x108D06EE`). Não use
aqueles números como endereço de stub; rode a ferramenta de novo.

**(3) "0 hits" para a string do marcador foi alvo errado.** Busquei
`0x10165F09` (meio da string); o `adr` aponta para o início, `0x10165EF0`
(`fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat`). Sexta ocorrência da
lição do §2b/§27/§29a/§30a/§36h, agora no meu próprio trabalho: **zero hits num
endereço de string não prova nada quando o alvo não é o início da string.**

**(4) Menor:** no §40a escrevi "tabela de 200 entradas" para `0x10B2E874`; o
código compara com `0xC8` antes de logar erro — é um limite, não
necessariamente o tamanho da tabela.

**O que não mudou** (re-checado nesta revisão): o registro de log em
`0x10694030` é `{id 0xA7, flags 0x10, msg "rdm_assign_port: No client for task
%d", file "rdevmap_clnt.c"}` — a identificação do stub `0x103693E8` como
`rdm_assign_port` segue de pé; a tabela `RDM_DEV_MAP` em `0x17567744` e o getter
`0x16E07BFA` idem; o handler AT `+LCTUSBDISABLE` idem.


## 41. Superfície de rede: o que o console ainda puxa, e por que "banner bomb" não fecha hoje

Pergunta de 2026-11-23: existe oportunidade tipo *banner bomb* do Wii via web?
Quais endpoints a Z-Wheel puxa? (RebQuaker controla alguns domínios.) Este
§ responde o que está medido e separa o que falta medir.

### 41a. Inventário de endpoints e artefatos (1.1.2)

| Alvo | Onde está medido | Transporte / gate |
|---|---|---|
| `aquila.tectoy.com.br:8443/WSM/wsm?wsdl` | `tt_prefs.db` do app (`CreditServerURL`), não no módulo | SOAP sobre **TLS** |
| `service.tectoy.customs.ats_connection.com` | dentro do `tectoy.mod` (namespace SOAP) | não é host de conexão |
| host de download | `DOWNLOAD_SERVER` `0x1035d960`, `NV_BREW_SERVER_I` `0x1035d558`, `CFGI_DOWNLOAD` `0x10166fd0`/`0x108a0048` | config/NV, não string de módulo |
| catálogo e itens | `fs:/sys/download/dlc%lu.cat`, `msg%lu.cat`, `%lu/*.sig`, `dlacks.bin`, `lock`, `reregister.dat`, `autoupgrade.dat` | **`.sig` por item** |
| ads | `http://%s/ads/ads.txt` `0x109911b0`, `getADStxt`, `X-BREWADS`/`X-BREWADSHMAC` `0x101ed020`, `fs:/sys/download/adscert.der` `0x112ebe84`, `EADSAUTHBAD` `0x101543a0` | HTTP + HMAC + cert de ads |
| Qualcomm app facility | `s.qualcomm.com/servlet/AppFac?action=getFreeApp&AppId=%lu` `0x10988a3d`, `CertFac` `0x101efb30` | HTTP |
| telemetria OEM | `http://66.179.182.77` + `/cgi-bin/upload.cgi` (config do OEM) | HTTP, **IP cru** (DNS não muda nada) |
| proxy HTTP | `PROXYADDRESS/PROXYPORT/PROXYNAME/PROXYPASSWORD` `0x10e8796c..` | config (precisa escrita) |

O `tectoy.mod` em si **não carrega host nenhum**: ele lê IMEI
(`Util_GetConsoleIMEI`), manda `X-ZEEBO-IMEI:` e usa a URL de crédito que vem do
prefs. Zero `ads.txt`, zero `X-BREWADS`, zero `banner` no módulo do shell.

### 41b. O que controle de domínio **não** abre

- **SOAP de crédito**: TLS na 8443, e a imagem carrega cadeia de CA com
  AIA/CRL/OCSP da Verisign — hijack de domínio não passa sem validação de
  certificado quebrada.
- **Downloads**: `.cat` + `.sig` por item. O `.sig` é da família de assinatura da
  plataforma (a mesma que valida `.mod`/`.mif`); DNS não forja assinatura.
- **Ads**: HMAC (`X-BREWADSHMAC`) no request e `adscert.der` na imagem. O lado
  da **resposta** é a incógnita — é onde a oportunidade viveria.
- **Telemetria**: IP literal, então não há domínio para controlar.

### 41c. O bloqueio decisivo é o transporte, não o servidor

O único uplink é o modem 3G do MSM7201A; o APN vem do `flixfile.dat`
(`tectoy.claro.com.br`) e não existe mais. O código WLAN na imagem é
reference design da Qualcomm, o hardware não tem rádio WiFi. Ou seja: mesmo com
todos os domínios na mão, o console precisa (a) registrar em alguma rede 2G/3G
viva e (b) ter APN roteável. **Teste de hardware que decide tudo**: console
ligado com o SIM original → registra? aparece `Connecting`? Sem isso, toda a
superfície web é teórica.

### 41d. Onde um "banner bomb" ainda poderia existir (se houver rede)

1. **Ads**: se a resposta não for autenticada, um servidor controlado entrega
   `ads.txt` + banner forjado; o parser do shell (RollerWidget/imagem, ou o QX
   do §40/§39) é o alvo. É o análogo mais próximo do banner bomb — **mas o §41g
   não achou elo entre o shell e o cliente de ads**, então hoje é hipótese sem
   premissa.
2. **Itens de download**: mesmo com o `.cat` assinado, os arquivos de mídia
   (QX/imagem) são parseados pelo shell. Falta medir se cada payload tem `.sig`
   *verificado* ou se só o catálogo é assinado.
3. **Conteúdo remoto de jogo** (ex.: `import.php` do Zeeboids): payload sem
   assinatura, mas o parser é do próprio título.

### 41e. Correção: era bug da minha ferramenta, não "module blob"

A primeira versão deste § dizia que `/ads/ads.txt`, o AppFac e `DOWNLOAD_SERVER`
davam 0 refs porque o código mora em blob de módulo com `adr` relativo à base.
**Errado.** O `find_str_refs.py` decodificava o ADR Thumb com máscara de imediato
de 11 bits (`0x7FF`) em vez de 8 (`0xFF`). Os bits 10-8 do encoding são o
registrador de destino, então o alvo saía deslocado por `Rd << 10` e toda
referência ADR carregada em r1..r7 era perdida — só as que iam em r0 apareciam.
Como o caminho do §2b usava r0, o bug passou despercebido.

Corrigido nesta rodada e validado contra um positivo conhecido: o ADR do marcador
em `0x10165D16` (que antes dava 0 hit) agora aparece. Com a correção, o `ads.txt`
**tem** referência:

```
adr @0x1099104C   fn~0x10990FDA   ->  'http://%s/ads/ads.txt'
```

Essa função também referencia `http://` (`0x10991164`), `getADStxt`
(`0x1099117C`) e `/servlet/AppFac?action=` (`0x10991188`), e chama dois helpers
(`0x107C5CFC`, `0x10BC1AE0`) — é uma camada de despacho que reconhece padrão de
URL e escolhe o provedor. Também foi acrescentada uma passada ARM (literal pool
`E59F....` e `add/sub rX,pc,#imm`), que antes simplesmente não existia.

Continuam com 0 refs `s.qualcomm.com/...AppFac` (`0x10988A3D`) e
`DOWNLOAD_SERVER` (`0x1035D960`): esses vêm de tabela/config, não de `adr`.

Lição, de novo a mesma: **resultado negativo de ferramenta própria não é prova**
enquanto a ferramenta não for validada contra um positivo conhecido. Duas das
minhas conclusões nesta sessão (§39a, PLT off-by-8, e esta) foram bugs de
scanner, não propriedades do alvo.

### 41f. Próximas medições, em ordem de custo

1. Hardware: o console registra em alguma rede hoje? (decide o resto)
2. Quem chama o cliente de ads: blob no Ghidra na base certa, ou log da URL
   formatada no emulador.
3. A resposta de ads é autenticada? (uso de `EADSAUTHBAD`/HMAC no recv)
4. Ler `NV_BREW_SERVER_I` e `CFGI_DOWNLOAD` num dump: qual host, `http://` ou
   `https://`.
5. O `.sig` de `fs:/sys/download/%lu/` cobre mídia ou só o módulo/catálogo.

### 41g. `fn~0x10990FDA` lida inteira: é construtor de URL, não cliente HTTP

Desmontada do começo ao fim (`0x10990FDA`–`0x1099110A`+). O que ela faz:

```
10990FEA  r7 = 0x400                     ; tamanho do buffer
10990FF0  blx malloc(0x400)              ; buffer do resultado
10990FFC  memcmp(arg, "http://", len)    ; 0x10991164
10991014  strstr(arg, "/servlet/AppFac?action=")   ; 0x10991188
10991026  r0 = [ctx+0x210] -> vtable[0x18]() -> flag
          flag == 1: snprintf(buf, 0x400, "http://%s%s%s",
                              ctx+0x164, "/servlet/AppFac?action=", "getADStxt")
          flag != 1: snprintf(buf, 0x400, "http://%s/ads/ads.txt", ctx+0x164)
```

Duas conclusões que mudam a leitura de antes:

1. **Ela não vê resposta nenhuma.** Só monta a URL; o host vem de
   `ctx+0x164` (buffer dentro do objeto de contexto) e o transporte/parse ficam
   no chamador. Então "validar HMAC/cert" não pode ser respondido aqui.
2. **Ela tem 0 referências estáticas**, mesmo com o scanner corrigido
   (`audit_refs` 0 hits, `find_str_refs` só a si mesma). Ou é alcançada por
   tabela de dispatch montada em runtime (o nome `getADStxt` é literalmente um
   nome de provedor), ou é código morto do reference design.

Estado da hipótese de "banner bomb" por ads: **sem evidência de que o shell peça
ads.** O `tectoy.mod` não tem `ads.txt`, `X-BREWADS`, `adscert` nem `banner`
(0 ocorrências); os banners da loja são assets do catálogo, não anúncio. O canal
de ads existe na plataforma, mas não há elo provado até o shell.

O que fecharia: (a) rodar o shell no emulador e observar se sai algum
`GET /ads/ads.txt`; (b) achar a tabela de dispatch de provedores por nome.
Sem isso, a superfície remota volta a ser catálogo (`.sig` por item) e SOAP de
crédito (TLS) — as duas trancadas, além do transporte morto (§41c).

## 42. O que a Z-Wheel consulta em disco e em USB (medido no `tectoy.mod` 274755)

Pergunta de 2026-11-23. Varredura de strings do próprio módulo do shell (590 048
bytes). Resposta curta: **lê arquivos e cria interface USB HID de joystick, mas
não olha o cartão SD nem armazenamento USB de massa.**

### 42a. Sistema de arquivos (só três raízes)

| Caminho | Papel |
|---|---|
| `fs:/mcp/mod` | diretório de módulos (listagem) |
| `fs:/~0x01070798/zeeboprefs.dat` | preferências do app (lê e grava) |
| `fs:/~0x01070798/tectoyli.brf` | recurso `.brf` do app |
| `fs:/shared/zbupdater/updt_rollback/rollbackinfo.dat` | info de rollback do updater |
| `fs:/shared/zeebotelem.log` | log de telemetria (grava) |

Classes/APIs que aparecem no módulo: `AEECLSID_FILEMGR` (IFileMgr),
`AEECLSID_LCT_SIMCARDCTL` (controle de SIM da Longcheer),
`IDOWNLOAD_Enum` (fila de download), `ISHELL_CreateInstance`/`StartApplet`,
`IHID_GetDeviceInfo`, `ISHELL_SetTimer`.

**Nenhuma** ocorrência de `card0`, `fs:/card0`, "mass storage" ou hotplug de
cartão. O caminho do SD não é do shell — é da plataforma (§41).

### 42b. Os seis assets QX que o shell carrega (nomes nus, resolvidos na pasta do app)

```
slidemodel.qxm     slidebanner.qxt    slideanim.qxa
stage_stage_map.qxt  stage_top_model.qxm  stage_top_anim.qxa
```

Extensões que o módulo conhece: `.qxm .qxa .qxt .bmp .jpg .png .brf .dat .db
.mod .xml .txt .log`. Ou seja: o **parser QX do §39/§40 roda sobre arquivos
locais da própria pasta do shell** — `slidemodel`/`slidebanner` (carrossel) e
`stage_top_*` (palco da roda).

### 42c. USB: HID de joystick, não armazenamento

`Joystick.c` registra `"Unable to create USB HID interface"` e o módulo importa
`IHID_GetDeviceInfo`. Existem strings `Joystick`/`Keyboard`. Não há path de
armazenamento USB.

### 42d. Consequência para o ataque

O que o shell parseia no boot vem de `fs:/mcp/mod/274755/` (a própria pasta). Se
a autocópia do SD (§41) rodar, é exatamente `/mod` que ela escreve — então um
`.qxm` forjado no cartão cairia onde o shell lê. **Esse é o elo que faltava entre
o §41 e o §39/§40**: não é o shell que lê o cartão; é o caminho de cópia da
plataforma que copia para a pasta que o shell lê.

Efeito colateral de USB HID: o shell aceita dispositivo HID externo. É superfície
de injeção de entrada, não de parse — vale como linha separada, de prioridade
baixa.

## 43. Stack USB do Zeebo: host de verdade, HID genérico e o que isso abre

Pergunta de 2026-11-23: dá para fazer algo com a stack USB, tipo ROP? Resposta:
**a imagem 1.1.2 tem stack USB *host* completa, com driver HID genérico que
parseia report descriptor vindo do dispositivo** — é superfície pré-autenticação
e de controle total do atacante. O go/no-go é hardware.

### 43a. Evidência de host stack viva em APPS

| String | Endereço | O que prova |
|---|---|---|
| `Assertion "usbhost_register(): Ran out of client IDs."` | `0x10425DA4` | API `usbhost` com tabela de clientes |
| `Assertion usbhost_ioctl_functions[...] != 0 failed` | `0x10425E3C` | tabela de ioctls por tipo de dispositivo |
| `usbhub_init_hub: selfpowered=%d, parent=%p` | `0x102F8F20` | driver de **hub** (aceita hub externo) |
| `ehci_is_pipe_enabled: pipe 0x%x is %s` | `0x103C73B8` | driver **EHCI** com log |
| `hsu_host_al_hid.c` | `0x108E90C8` | HSU host, camada HID |
| `HID_GEN ATTACH: Fetchng report descriptor: %d` | `0x104F87B1` | busca o **report descriptor** do dispositivo |
| `HID_GEN ATTACH: %d reports found in the report descriptor` | `0x104F8C20` | **parseia** o descriptor |
| `..\..\apps\staticextensions\oem\src\OEMHID.c` | `0x1071DC44` | ponte OEM → `IHID` (o que o BREW vê) |

O registro de log do attach está em `0x10C4FE28` e é carregado por
`fn~0x10771B08` (`lit @0x10771DEE`) — esse é o **HID_GEN attach**: aloca
contexto, copia descritores e chama `0x1079E7E4` para obter o report
descriptor, logando "Unable to get report descriptor %d" no erro.

HW: o controlador de host é o EHCI em `0xA0800000` (registrado na página de
hardware do site).

### 43b. A cadeia até o shell

dispositivo USB → EHCI → `usbhost`/`hub` → HID_GEN attach (`0x10771B08`) →
report descriptor parseado → `OEMHID` → `IHID` → `Joystick.c` do `tectoy.mod`
("Unable to create USB HID interface", §42c).

Ou seja: o shell monta joystick HID; se ele aparece via USB, o parse do
descriptor acontece **antes de qualquer autenticação** e com bytes que o
atacante escolhe.

### 43c. Por que ROP é plausível aqui

- Sem ASLR/PIE: a imagem APPS carrega em endereço fixo (`0x1013a000`+), e o
  site já publica esse mapa.
- 22 MB de código ARM/Thumb ⇒ fartura de gadgets (já usamos trechos disso nos
  POCs do §40).
- O atacante controla **dois** canais: o report descriptor (até 64 KB pedidos
  por `GET_DESCRIPTOR`) e o stream de relatórios que vem depois.
- Nada disso passa por chave, DIAG ou rede: só precisa de um dispositivo USB.

### 43d. O que falta (e é honesto: é caça a bug, não uma tarde)

1. **Hardware**: o Zeebo tem porta host ligada (VBUS/ID)? Teste de 5 minutos:
   plugar teclado/joystick USB e ver se enumera — o log oposto é
   "Unable to create USB HID interface".
2. **O stack está ativo ou é reference design?** Presença de log não prova
   execução; a mesma dúvida do §41c sobre WLAN.
3. **Onde está o bug** no parse: candidatos clássicos são contagem de itens do
   report descriptor, report IDs fora de faixa, e `wLength` mentido no
   `GET_DESCRIPTOR` (buffer fixo × tamanho declarado).
4. A outra porta (device mode, papel `USB SER1`) fica na **AMSS** (ARM9), não na
   ARM11 — exploit ali é outro alvo, com ponte por SIO/SMD.

### 43e. Comparação com as outras rotas

| Rota | Pré-auth? | Precisa de | Custo |
|---|---|---|---|
| Autocópia SD (§41) | sim, se rodar | cartão + execução no boot | baixo, mas elo não provado |
| Web/ads (§41) | — | rede 3G viva | morto por transporte |
| **USB host HID (§43)** | **sim** | **um dispositivo USB** | **caça a bug no parser** |
| QX (§39/§40) | sim | arquivo na pasta do shell | corrupção provada, hijack não |

O USB é a única rota física que não depende de escrever nada na flash nem de
rede: você pluga um aparelho e o console parseia o que ele mandar.

## 44. BadSIM (cartão controlado por Pico): STK completo na AMSS e por que essa rota é a mais direta

Pergunta de 2026-11-23: "ou então um BadSIMCard com RPi Pico?" A AMSS 1.1.2
**implementa o terminal STK inteiro** (serviço GSTK), com um arquivo por comando.
Isso é superfície que o cartão controla, offline, sem rede e sem chave.

### 44a. Evidência (strings na AMSS, com endereço)

| String | Endereço |
|---|---|
| `gstk_proactive_cmd.c` | `0x16E51518` |
| `Unable to find expected proactive cmd rsp 0x%x` | `0x16E51598` |
| `Received Proactive cmd` | `0x16EE2488` |
| `Slot 0x%x App: USIM, Sending Terminal Profile to UICC` | `0x16FC4789` |
| `ERR in sending Terminal Profile` | `0x16EE24EE` |
| `Could not allocate memory for open channel req` (BIP) | `0x16FC70CB` |
| `MMGSDI: OPEN CHANNEL REQ FAILURE: %x` | `0x1719E5E5` |
| `gstk_envelope_rsp.c` / `gstk_polling.c` / `gstk_provide_local_info.c` | `0x00C4A8BC` / `0x00C4BB0C` / `0x00C4C0B0` |

Ou seja: proactive command, terminal profile, envelope (SMS-PP), polling,
provide local information e BIP/open channel — todos presentes. Os parsers de
TLV que recebem os bytes do cartão são exatamente o alvo.

### 44b. Por que essa rota é a mais direta de todas

`rdm_assign_port` mora na **AMSS** (mesmo CPU do GSTK, ARM9). O `check_61u_key`
na APPS só pede o mapeamento por RPC; quem aplica é o modem. Então:

    bug no parser do GSTK  ->  execução na AMSS  ->  rdm_assign_port(0, USB_SER1)
    ->  DIAG ligado, sem chave, sem APPS, sem cartão SD

É o único caminho em que o alvo do exploit e o efeito desejado estão no mesmo
espaço de endereçamento. As outras rotas (QX, USB host, autocópia) dão ARM11 e
depois precisam do RPC.

### 44c. O que o Pico precisa fazer

- ISO 7816 T=0 no fio (CLK, RST, I/O, VCC/GND, 3 V/1,8 V): emular ATR, responder
  APDUs, expor um FS mínimo (MF/DF/EF) e injetar um proactive command.
- Não precisa de rede: STK roda depois do init do cartão, offline.
- Cuidado de escopo: **não** usar `SEND SMS`, `SET UP CALL` ou `OPEN CHANNEL` para
  fora — transmitir custa dinheiro e é teste de RF (fora de escopo, ver
  HARDWARE_TODO). Para o primeiro teste, só `SET UP MENU`/`DISPLAY TEXT`.

### 44d. Primeiro teste (risco zero, 10 minutos)

Pico emulando um cartão com um único `SET UP MENU` benigno. Se o console mostrar
o menu do cartão na tela, o caminho STK está vivo e vale auditar o parser. Se não
mostrar nada, ou o cartão nem inicializa (ATR/voltagem) ou o produto desabilita
STK — e a rota morre barata.

### 44e. O que falta

1. Hardware: o SIM é slot acessível ou soldado (M2M)? (define se o Pico entra em
   série ou se precisa intervenção).
2. O ATR/voltagem que o modem aceita (MMGSDI loga falhas de card init).
3. Auditar no Ghidra da AMSS: dispatcher de `gstk_proactive_cmd` e o parser de TLV
   (tamanhos, comandos compostos, `terminal profile` de 32 bytes, envelope).
4. Não existe emulador de modem no projeto: teste só em hardware real
   (`zeebx` emula APPS, não AMSS).

## 45. Interface de cartão SD: inventário do stack (APPS) e o que ele abre

Pergunta de 2026-11-23: "temos algo com a interface de SDCard?" Sim — o stack
inteiro está na imagem APPS, não na AMSS, e a montagem é `card0`.

### 45a. Driver SDCC presente e completo

| String | Endereço | O que indica |
|---|---|---|
| `sdcc_api.c` | `0x1030D2DD` | camada de API do controlador |
| `sdcc_read failed` | `0x1030D2CB` | caminho de leitura de bloco |
| `sdcc_write failed` | `0x10B1B5E4` | caminho de escrita |
| `sdcc_erase failed` | `0x10B1B5FC` | comando de erase |
| `sdcc_sdio.c` | `0x104ED020` | suporte SDIO além de memória |
| `sdcc_sdio_write error, SDCC status = 0x%x.` | `0x10921424` | status do controlador logado |
| `sdcc_util.c` / `sdcc_debug.c` | `0x10A8FFB2` / `0x10A8FFA5` | utilitários e debug |
| `sdcc_get_pnm_info =%s` / `return=%s` | `0x103573E4` / `0x1035E818` | identificação da placa |
| `sdcc_get_mclk: Unknown drive no.` | `0x10EC7730` | clock por *drive* |
| `sdcc_clk_regime_reset: Unknown drive no.` | `0x10EC7754` | regime de clock por drive |
| `->driveno < max_sd_slots failed` | `0x10C781CD` | asserção: existe `max_sd_slots` |
| `Found SD card after %dth retry` | `0x10EC8278` | laço de detecção com retry |
| `Found SDHC card after %dth retry` | `0x10EC8254` | mesmo laço, variante SDHC |

O log de detecção tem **1 referência**: `adr @0x10EC814A` dentro de
`fn~0x10EC7F76`. Essa função recebe o índice de slot em `r0`, rejeita índice
`>= 4`, calcula a entrada do slot com passo `0x6C` (`muls r5, r4, #0x6c`) e
mexe em bits de clock/máscara do registrador de controle antes de tentar o
cartão. Ou seja: até 4 slots endereçáveis, com init por slot e retry — não é um
driver de brinquedo.

FS: as strings de rótulo `FAT12   `, `FAT16   `, `FAT32   ` estão em
`0x10766D38`/`0x10766D44`/`0x10766D50`. **Não há exFAT** na imagem, então o
cartão tem de ser FAT clássico.

### 45b. O cartão é montado como `card0`

| Caminho | Endereço |
|---|---|
| `card0/` | `0x102E33BC` |
| `card0/mif` | `0x10359EC4` |
| `card0/lctsys` | `0x10359EE0` |
| `card0/mod` | `0x10359EF4` |
| `card0/mod/274755` | `0x1035B2EC` |
| `card0/img` | `0x10508D94` |
| `card0/DCIM` | `0x10536EFC` |
| `card0/sdtestfile.txt` | `0x10355E48` |
| `card0/nandspeed.txt` | `0x10356D00` |
| `card0 usb.key ` (fragmento) | `0x104F43F1` |
| `fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat` | `0x10166EF0` (string start; ver §45g) |

`card0/mif` tem **0 referências estáticas** — os subcaminhos são concatenados
em runtime a partir de `card0/`, então procurar cada um isoladamente não acha o
chamador. O marcador de autocópia continua com a referência única já registrada
no §40f (`Thumb ptr 0x108D2BCB @0x108D31C4`).

### 45c. Há um modelo de sessão de cartão no APPS

`CardInsert` (`0x1120AB32`), `CardSessionModel_Remov` (`0x1120AFB8`) e
`CardSessionModel_CleanupCardInsert` (`0x1120B272`) indicam uma sessão criada na
inserção e limpa na remoção. Duas mensagens de licença mencionam inserir o
cartão (`0x10612398`, `0x106123DD`) — **não resolvido** se falam do SD ou de um
cartão de licença herdado do BREW.

### 45d. Onde NÃO está

A AMSS não tem `sdcc`, `sdio` nem `sdcard`: os hits de `sdcc` lá são `sdcch`
(canal de sinalização) e os de `mmc` são mobilidade (`mmconn`, `mmcoord`). O
shell (`tectoy.mod`) também não tem `card0` (§42). Conclusão: o SD é território
da **plataforma**, exatamente como a autocópia do §41 — o shell só vê arquivos
que já foram copiados para `/mod`, `/mif` e afins.

### 45e. O que isso muda

- A rota SD já tinha dois testes desenhados: **4b** (cartão com só o marcador) e
  **8** (LFN hostil, via `tools/make_evil_sd.py`, UNTESTED). O inventário acima
  dá o mapa que faltava entre "plataforma lê o cartão" e "arquivo aparece em
  `/mod`".
- Restrição prática nova: FAT16/32 apenas, até 4 slots, inicialização com retry
  — um cartão que não responde ao primeiro comando ainda é tentado de novo.
- Superfície: parser de FAT + nomes LFN + cópia para NAND rodando **antes** de
  qualquer chave, no boot, com bytes que vêm de fora do console.

### 45f. Aberto

1. O slot existe e está ligado no hardware desta versão? (código não prova solda
   nem VBUS/detect.)
2. A autocópia roda neste build? (teste 4b.)
3. O caminho LFN tem overflow alcançável? (teste 8 + `tools/prove_overflow.py`.)
4. As mensagens "Insert the card" são do SD ou de um DRM de cartão legado?
5. Qual o tamanho máximo de cartão aceito pelo driver (SDHC presente, SDXC não
   mencionado).

### 45g. Retratação: o "marker check" do §40f não é o que estava escrito

O job de referências devolveu **0 hits** para o marcador. Investigando:

- O endereço que eu publiquei em §45b (`0x10165EF4`) era um **match interior**: a
  string começa em `0x10166EF0` e é `fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat`
  (com prefixo `fs:`, 48 bytes, NUL-terminado).
- Nem `0x10166EF0`, nem o token solto `autocopysdcardinfotoenand` (`0x10165F09`)
  têm qualquer referência absoluta na imagem: 0 hits nos dois.
- O §40f dizia que o marcador tinha "1 hit, `plt-lit @0x10983560 -> 0x10165CF1`,
  stub `0x1098355C`, chamado em `0x108D2BE0`". `0x10165CF1` é **código** (Thumb),
  não string: o veneer aponta para uma função, não para o caminho. A identificação
  dessa função como "check do marcador" era minha suposição e está **retratada**.
- O que existe de verdade é o log da própria funcionalidade: `fs:/mcp/lctsys/sdautocopy.log`
  (`0x1035A2AC`, 5 referências — 3 `adr` em `fn~0x10359F4A`, 1 `lit` em
  `fn~0x1035AC54`, 1 entrada de tabela em `0x1035AE7C`) e
  `fs:/mcp/lctsys/sdautocopy_back.log` (`0x1035A2CC`).
- `fn~0x10359F4A` recebe um argumento, testa um handle global em `[r4+8]` e, se
  nulo, abre o log com fallback para o nome `_back`.
  **Correção:** "não tem chamador" era artefato de ferramenta — `refs.py` procura
  ponteiro absoluto e não decodifica `bl`. `find_str_refs.py --callers` acha 1:
  `bl @0x10359FDC` dentro de `fn~0x10359F9C`, um wrapper que formata a mensagem
  (0x102076C0) e chama o logger. Lição: para código usar `--callers`; ponteiro
  absoluto só vale para dados.
- A tabela em `0x1035AE00` é o blob de mensagens do módulo de cópia:
  "DeleteFullOrder /mod returned error=%d" (id 0x1C07), "CreateDirectory /mif
  return error=%d" (0x1C0A), "CreateDirectory /mod return error=%d" (0x1C0C),
  seguidos dos ponteiros `fs:/mcp/lctsys/sdautocopy.log` (0x1035A2AC),
  `_back` (0x1035A2CC) e `0x10359EF0`, e depois "CopyBrewAppletInto…" (id 0x1C12).
  Ou seja: a operação copia *applet* do cartão para `/mod`.

Consequência prática: a rota de autocópia **não tem elo provado** hoje. O teste 4b
continua valendo (é barato), mas o sinal a procurar não é só "apareceram arquivos":
as strings acima dão o caminho do log que a própria cópia escreve em `/lctsys`.
Atenção: esse log **não é observação ao vivo** num console travado — ele mora na
partição interna, então serve como confirmação a posteriori (dump de NAND, ou
depois do porto aberto), não como sinal de bancada.

### 45h. Artefato: `tools/bad_sd.py` e as imagens verificadas

- `tools/bad_sd.py` substitui `make_evil_sd.py`: gera FAT32 em dois layouts
  (`super` = VBR no setor 0, `mbr` = partição no setor 32) e **verifica antes de
  escrever**. O tool antigo produzia uma MBR que o `fsck.fat` não reconhecia, então
  nenhuma imagem dele podia ser checada por leitor independente.
- Verificação com dois leitores independentes: `fsck.vfat -n` (cadeias FAT, entradas
  de diretório, checksums de LFN) e `mdir` (mtools). Imagens atuais:
  `probe` 40ad1ece…, `probe+key` d59e5709…, `lfn` 0970b474…, `lfn-mbr` 7fd82c6f…
  (completos em `BadSDCard/README.md`).
- Mecanismo reexecutado com os nomes extraídos **da nossa imagem**:
  `python3 -P tools/test_evil_unicorn.py out/lfn-mbr.raw` → 3/3 nomes longos
  estouram buffer de 128 B via `strcpy@0x1079BFF4`/`strcat@0x101D7F48`. O harness
  imprimia "trigger segment PROVEN"; corrigido para dizer que o mecanismo é
  provado e o **gatilho não**.
- Pegadinha registrada: `tools/dis.py` sombreia o módulo `dis` da stdlib, então
  qualquer script em `tools/` que importe algo que chegue em `inspect` (unicorn)
  precisa de `python3 -P`. Foi o que quebrou o harness na primeira tentativa.

### 45i. O módulo de cópia tem nome: `EMApplet_Memcpy`

Strings do módulo identificadas por varredura (`find_str_refs --addr`):

- `EMApplet_MemcpyForm_Delete` `0x1035B28C`
- `CopyBrewSystemIntoEnand finish return nErr=%d` `0x1035AF10`
- `CopyBrewAppletsIntoModEnand nErr = %d` `0x1035AF74`
- `Enter CopyBrewAppletsIntoEnand Format Enand:` `0x1035B21C`
- **origem**: `fs:/card0/mod/274755` `0x1035B2E8`
- destino/log: `fs:/lctsys` `0x1035AEFC`

Leitura: a cópia pega o applet do **slot `mod/274755` do cartão** e instala na
partição interna — não varre nomes arbitrários. Por isso o perfil `applet` do
`tools/bad_sd.py` planta o nome longo exatamente em `/mod/274755/`.

Hipótese (UNVERIFIED): o prefixo `EM` e o texto "Return EMApplet_Memcpy" sugerem
comando de *engineering mode*, isto é, invocação manual por EM/DIAG e não
automática no boot. Se for isso, o cartão sozinho não dispara a cópia, e a rota SD
depende de chegar ao DIAG — o que rebaixa o BadSDCard de "entrega keyless" para
"entrega pós-DIAG". Fecha-se olhando quem chama `0x1035AC54`/`0x10359F9C`: as
varreduras `--callers` e a busca por ponteiro Thumb não acharam chamador,
consistente com despacho por tabela de comandos.

### 45j. Onde a cópia lê o cartão, e por que ela não é estática

Medições novas (`find_str_refs --addr`, varredura de palavra no binário inteiro):

- `fs:/card0/mod/274755` `0x1035B2E8` → **1 ref**: `adr @0x1035B1EA` em
  **`fn~0x1035B082`**. Essa função carrega `[r4+0xC]` (um objeto), pega
  `[vtable+8]` e chama `metodo(path_do_cartao, &struct)` — é a chamada de cópia
  passando o caminho do cartão como primeiro argumento.
- `fn~0x1035B082` (a cópia): **⛔ corrigido em §46i (2026-11-30): tem 1 chamador**,
  `bl @0x1035DD3E` dentro do stub `0x1035DD36` (que por sua vez não tem nenhuma
  referência estática). A versão original desta linha dizia "0 chamadores BL, 0
  ponteiros de dados" no binário
  inteiro. Só é alcançável por `blx` de registrador ou por vtable.
- `fn~0x1035AC54` (orquestrador, o que loga "Enter CopyBrewAppletsIntoEnand" e
  "CopyBrewSystemIntoEnand finish"): **2 ponteiros** — `0x1035B300` e `0x1035F0D4`.
- Em `0x1035B2D0..0x1035B2E7` há um **descritor de 6 palavras** —
  `{0x01015952, fn~0x1035B048, fn~0x1035AFFA, 0x114500FA, 0x000050C8, 0x10C3D044}` —
  imediatamente antes da string do caminho do cartão. Cara de descritor de
  job/módulo (ponteiros de função + caminho), não de literal pool.

**Retratação:** eu tinha lido que `fn~0x1035B304` chamaria o orquestrador porque a
palavra `0x1035AC55` está em `0x1035B300`, logo antes dela. Errado: pool de
literais fica no **fim** da função, não no começo da próxima, e `0x1035B304` é uma
rotina de teardown (zera `[r4+0xC]`/`[r4+0x1C]` e chama destrutores virtuais).

Consequência para o cartão: nada no binário **inicia** a cópia — nem no boot, nem
por referência estática. Ou o item é despachado por EM/DIAG (hipótese §45i, ainda
UNVERIFIED), ou o chamador está fora deste segmento. Em ambos os casos, um cartão
sozinho não tem como disparar a cópia por si.

## 46. Conversa de grupo 2026-11-30: o que confirma, o que corrige e o que pedir

Thread do grupo "zeebo eterno" em que Moon Sarito repassa as lendas da 61u.key e
Kaio (RebQuaker) pergunta qual é o problema real. Registro do que é útil, mapeado
no nosso registro. Nada aqui muda o núcleo estático.

### 46a. A fonte primária já está importada, com dois detalhes que importam

O link postado (`openzeebo.forumeiros.com/t9`, TripleOxygen, fev/2011) é a origem
de `docs/tripleoxygen_wiki_61u.md`. Dois pontos que valem reter:

- a sequência tem **14 caracteres alnum case-sensitive**;
- a chave no cartão ativa a porta **até o próximo reboot** — só a remoção da
  chave interna é permanente (fail-open, §30e). Confere com o código.

O fórum também registra que a cópia automática do cartão **só toca `/mod` e
`/mif`**, e que "o 61u.key fica fora do alcance, na pasta lctsys". Isso fecha,
por fonte primária, a ideia de semear/apagar a chave via
`autocopysdcardinfotoenand.dat` — coerente com §45g/§45j.

### 46b. "61u.key global" (relato de dois funcionários Qualcomm)

Uma chave única só abriria qualquer console se (a) o pool de chaves for pequeno e
reusado, ou (b) o console estiver em fail-open — e nesse estado ele não precisa de
chave nenhuma. O relato é, portanto, compatível com consoles de teste cuja chave
interna foi apagada, não com uma chave-mestra. n=10 com 1 colisão
(`3ulp223EpFKhDT`, tratada no PLAN.md como possível erro de transcrição) não
decide entre as duas leituras. Teste barato: colisão de chave no corpus, à medida
que entrarem pares novos.

### 46c. O que a conversa erra ou simplifica

- **"no boot ele lê a key e um arquivo que formata a eNAND"** (Pedro): o marcador
  existe, mas §45g/§45j não acharam iniciador estático; a cópia lê
  `fs:/card0/mod/274755` e loga em `fs:/mcp/lctsys/sdautocopy.log`. Acima: nem o
  fórum nem o binário sustentam a cópia como vetor da chave.
- **"meu eu desbloquei sem jtag / subi a imagem e ela sumiu"** (Rafael Melo): o
  próprio relato descreve depois a troca da eNAND por adaptador SD (soprador). É a
  rota de hardware, não a da chave. A correção de Pedro está certa.
- **"sem eNAND cai direto no BREW"** (Layo): é o único "forçar BREW" conhecido, e
  é **mecânico, não lógico** — a seleção de applet vem de `fs:/lctsys/flixfile.dat`
  (interno, 737 B CRLF). Cartão SD não participa dessa decisão.
- **Plano do Moon** (chave → DIAG → editar `flixfile.dat` → BREW): correto no
  encadeamento, mas depende da porta já aberta, e não substitui o zloader. Com
  DIAG + RevSkills o acesso é a arquivos; execução de código continua sendo outro
  passo.

### 46d. O caminho que a conversa não vê: escrever a chave, não gerá-la

Gerar a chave é irrelevante se pudermos **sobrescrevê-la** com um valor conhecido:
`+LCTUSBLOCK` grava `61u.key` (§28) e o parser AT é registrado incondicionalmente
no init (§39c). Se o transporte for pré-auth, `AT+LCTUSBLOCK="<14 chars>"` mais o
mesmo arquivo no cartão faz o strcmp passar sem nunca ler a chave original —
chave única por console deixa de importar. Bloqueios: partição alvo (§39b) e
transporte (§28f). É o Tier B #2 do HARDWARE_TODO. O outro caminho, fail-open por
remoção (Tier B #1), a comunidade já fez por hardware.

### 46e. Pedidos concretos que a thread habilita

1. **Rafael Melo**: qual imagem/cartão foi gravado na "3.1.1" e se ainda existe.
   Se ela omite ou zera `/lctsys/61u.key`, é o gatilho de fail-open já pronto, sem
   solda.
2. **Tex Pine**: nome/plataforma do programa IMEI→key, e se ele **gravava** na
   eNAND (provisionamento, dentro da EFS em `/mcp`) ou **gerava** do IMEI (keygen).
   Essa resposta decide se
   vale continuar procurando algoritmo.
3. **Funcionários Qualcomm**: uma amostra da "global key" + IMEI do console em que
   ela funcionou. Sem isso a lenda não é testável.

### 46f. Pedro (19:15): "criei minha própria chave, coloquei dentro do console, e ela travou o console como se fosse a original"

É o dado mais forte da thread inteira, e ele **corrobora o plano do §28d** sem
depender de nenhuma inferência nossa: o valor interno é arbitrário, o que importa é
o par interno↔cartão, não a procedência da chave. Estaticamente isso já era
sabido — `+LCTUSBLOCK` é escrita crua, sem validação nem derivação (§28c:
`malloc`, `memcpy` do argumento entre aspas, `write`, comparação só com
`written == resp.len`).

O que falta para o relato valer como prova: **por onde ele escreveu**. Três
possibilidades com consequências opostas:

| método | consequência |
|---|---|
| AT/serial (`AT+LCTUSBLOCK="..."`) | **desbloqueio keyless resolvido** — dispensa JTAG, dispensa ler a chave, dispensa gerador |
| imagem/eNAND editada offline e regravada | nada novo: exige solda, que já é rota conhecida |
| app BREW com privilégio | não fecha, porque ele mesmo diz que leitura retorna 0 por aplicação |

O relato de "só pode ser acessada via porta serial" é coerente com o que o binário
mostra: o único consumidor vivo de `/61u.key` é o handler AT (§28c), que usa RPC de
FS (`0x10b96b40/70/50`), não a API de arquivos do BREW. Nenhum caminho por app foi
encontrado até hoje, então o "0 informações" dele é esperado, não anomalia.

Perguntas a fazer (nesta ordem, e a #2 é a que decide):
1. Como você escreveu a chave — comando AT, diag/RevSkills, imagem editada, JTAG?
2. Depois de escrever, um cartão com **a mesma chave** abriu a porta de
   diagnóstico? Se sim, o unlock keyless está provado.
3. "Travou o console" significa o quê — brickou, passou a exigir a chave, ou só
   não abriu a porta?
4. Você conseguiu ler o valor de volta (para saber se persistiu no mesmo lugar que
   o `check_61u_key` lê)?

### 46g. O email do Tex Pine (19/11/2026, print postado por Moon): o que ele diz de fato

Print do Gmail, `Tiago Tex Pine <tex@texpine.com>`, 19 nov 2026 13:34. Tex foi
Producer do Zeeboids. Trecho que importa:

> "Se bem me lembro, essa key eu lembro que no fundo no fundo era um sistema de
> serial number, tipo aqueles de CDs antigos sabe? Só que mais sofisticado e no
> nível do hardware."

**O que ele NÃO diz** — e a thread está atribuindo a ele: não há nenhuma menção a
programa IMEI→key, a ferramenta online, nem a chave global. A "confirmação do
programa" que o Moon atribui ao Tex nessa conversa não está neste email. O email
descreve a *natureza* da chave, não o processo de provisionamento.

**Leitura técnica.** "Serial number de CD antigo" é o modelo de provisionamento:
o número é **atribuído e gravado** no produto, e existe uma base do fabricante que
o associa ao item — não é calculado pelo console. "No nível do hardware" fecha com
o que já sabemos: não é um arquivo comum do FS visível por aplicação (Pedro: leitura
por app retorna 0), e o único consumidor vivo do lado de escrita é um handler AT
(§28c). Isso é coerente com provisionamento em fábrica + base de dados, que é
exatamente o modelo que os emails de ex-devs em `docs/` sustentam.

**Não contradiz o §2d-i.** O `check_61u_key` continua sendo um `strcmp` entre a
cópia interna e a do cartão, sem keygen no APPS. "Serial" descreve o que a string
*é* na fábrica, não o que o console faz com ela: no console ela só funciona como
segredo compartilhado entre a cópia interna (eNAND, volume `/mcp`) e a do cartão SD
(`card0`).

**Consequência de estratégia:** mais um voto contra caçar gerador por IMEI, e a
favor das duas rotas de escrita (fail-open e `+LCTUSBLOCK`, §46d/§46f).

**Segundo item do email:** ele confirma que a tentativa de port era de **Dreamcast**
e morreu na contagem de polígonos, e considera "qualquer game de PS1/N64 ou
anterior" viável — responde a pergunta do Shideravan na thread, mas **sem citar o
título**.

Perguntas para o Tex (ele respondeu uma vez; é a única fonte viva de processo de
fábrica):
1. A 61u.key era gravada na eNAND (EFS, volume `/mcp`) por uma estação da linha de
   montagem, ou havia geração depois? Sempre a mesma para um lote?
2. A base da Tectoy ligava a chave ao IMEI? Em que sistema (interno da Tectoy, ou
   algo da Qualcomm/BREW)?
3. Qual era o jogo de Dreamcast que tentaram portar?

### 46h. Pedro responde o teste decisivo (21:04)

> "Eu tirei a chave original, fiz uma chave qualquer, coloquei pelo revskill e o
> video game bloqueou a porta diagnostico, voltou a fica bloqueado como original e
> colocando a mesma chave no SD liberava a porta diag de novo"

Leitura:

- Confirma em hardware o que o §2d-i diz no nível da instrução: o que vale é o
  **par** interno↔cartão. A string não tem validação de formato nem de procedência
  — 14 alnum é convenção de fábrica, não checagem.
- Confirma também que a área é escrevível por ferramenta de DIAG (RevSkills), e
  que é escrevendo ali que se controla o estado. Isso **pressupõe a porta já
  aberta** — o experimento dele não é um caminho keyless.
- Distingue os dois estados de falha, e isso importa: **ausente → fail-open**
  (§30e, porta aberta e permanente); **presente e diferente → fechada**. O caso
  dele é o segundo, então não contradiz o fail-open.
- O que continua faltando é o mesmo de sempre: um caminho de escrita (ou remoção)
  que funcione com a porta fechada.

### 46i. Auditoria desta sessão — erros meus e lacunas (2026-11-30)

1. ⛔ **§28 está errado: `+LCTUSBLOCK` chama `fs_remove`.** Ver §47. A retratação
   de §28 ("no fs_remove call in +LCTUSBLOCK") se apoiava em não ter identificado
   o stub `0x10B96BB8`; com ele identificado, o handler **apaga antes de gravar**.
2. ⛔ **§45j está errado: a rotina de cópia tem chamador.** `bl @0x1035DD3E`
   (dentro do stub `0x1035DD36`) tem `0x1035B082` como alvo. **O `refs.py` funciona
   e acha esse hit** — rodado em `0x1035B082` devolve `1 hit`. Rodado em
   `0x1035B081` (bit Thumb ligado) devolve `0`. A frase "0 chamadores BL" do §45j é
   consistente com ter consultado a forma ímpar: **consultar alvo de função sempre
   nas duas paridades**. O stub chamador, por sua vez, não tem referência estática
   (varredura de LE32 em toda a imagem: único ponteiro da faixa `0x1035DD20-0x1035DD50`
   é `0x1035E134 → 0x1035DD4B`, o stub vizinho). Então a conclusão "não se inicia
   sozinha" sobrevive; a frase não.
3. **Meu §46c herdou o erro (1)**: escrevi "nada no binário inicia a cópia". Correto:
   existe um chamador, num stub que ninguém referencia.
4. **Meu §46f exagerou**: "o único consumidor vivo de `/61u.key` é o handler AT".
   O handler AT é o único **escritor**; o **leitor** é `check_61u_key`.
5. **Lacuna: o inventário de `card0` nunca foi feito.** São **16 caminhos
   nomeados** com referência viva no APPS (varredura completa em §47d), não "os 3
   arquivos" que a thread repete. A maioria é de mídia/teste de fábrica, mas a
   afirmação está errada como inventário.
6. **Ambiguidade em aberto:** a "versão 3.1.1" do Rafael Melo não foi resolvida
   (§46e) — pode ser BREW, pode ser firmware, pode ser o nome do cartão que ele
   gravou.
7. **Contradição interna da thread, não resolvida:** Pedro diz "pode só excluir a
   key também... desbloqueio por software" e, na mesma conversa, "não dá pra
   acessar via aplicação". As duas coisas só se reconciliam se o "por software"
   dele for por DIAG/RevSkills. Vale perguntar antes de citar.

## 47. `+LCTUSBLOCK` apaga `/61u.key` antes de gravar — `fs_remove` identificado (2026-11-30)

Retratação da retratação: §28 dizia que `+LCTUSBLOCK` **não** remove a chave, com
base em não haver `fs_remove` no handler. Não havia porque o stub estava sem nome.

### 47a. Como o stub de remoção foi identificado

A tabela AT (`0x113D08D4–0x113D0A00`) tem 15 comandos. Um só é de remoção, e o
nome diz o que faz: **`+DELETEIMSIFILE`** (entrada `0x113D0900`, handler
`0x10AFEE54`). O handler inteiro:

```
0x10AFEE5A  [r2+8] == 1                    ; 1 argumento
0x10AFEE60  [r2+0x40] <= 1                 ; senão "não suportado" → 4
0x10AFEE86  adr r0, "lctsys/imsi.dat"      ; 0x10AFEF2C — caminho FIXO
0x10AFEE8A  blx 0x10B96B98                 ; fs nametest(path, 1, 0, &st)
0x10AFEE96  se st[0]==0 && st[1]!=0 →
0x10AFEEB6    blx 0x10B96BB8               ; ← a remoção
0x10AFEEBA  st[0]==0 → return 0, senão return 4
```

Não há `open`, `write` nem `close` em nenhum ponto dessa função. Um comando
chamado DELETE, que não abre nem grava, só pode estar removendo:
**`0x10B96BB8` = `fs_remove`**. Censo do stub: **11 hits**, que se decompõem em
**8 call sites em handlers `dsatparm`** — `0x10AF0CA8`, `0x10AF0CC4`, `0x10AFEDAE`,
`0x10AFEEB6`, `0x10AFF044`, `0x10AFF1C2`, `0x10AFF41A`, `0x10AFF424` —, **2 call
sites num outro subsistema** (`0x10CCC24E`, `0x10CCC384`, que montam caminho com
`0x10D81B28` antes de remover) e **1 falso positivo**: `0x10B97176` é um veneer PLT
(`ldr pc,[pc,#-4]`), não um chamador — `audit_refs.py` decodifica o veneer ARM como
branch Thumb. Ver §47e.

### 47b. O que `+LCTUSBLOCK` faz de fato

```
0x10AFF190  blx 0x10B96B98        ; fs nametest("/61u.key")   path @0x10AFF2E4
0x10AFF19E  ldrb st[0x10]; ldrb st[0x11]
            st[0]==0 && st[1]!=0  → log id 0x961 → blx fs_remove(path) @0x10AFF1C2
            senão                 → log id 0x966 → pula a remoção
0x10AFF1DA  ... segs/malloc/open/write com o argumento do AT
```

Ou seja: **apaga e depois grava**. A frase de §28 ("no fs_remove call in
`+LCTUSBLOCK`") está retratada; a inferência de §28d (escrita crua, valor
controlável) segue de pé, com um passo a mais.

### 47c. O que isso muda

1. Não é "escrita por cima": é **substituição**. Quem manda o comando não precisa
   saber nem possuir a chave atual — o valor antigo é destruído antes.
2. Se o `open`/`write` falhar **depois** da remoção, o console fica **sem chave**,
   que é exatamente o fail-open do §30e. Um comando AT malformado pode, em tese,
   ser o próprio desbloqueio. Isso torna o Tier B #2 mais informativo e não só mais
   fácil: a predição "se falhar no meio, fica fail-open" é testável.
3. Não muda o bloqueio: partição alvo (§39b) e transporte (§28f) continuam sem
   prova. Nada aqui mostra alcançabilidade com a porta fechada.
4. Risco novo de bancada: em console que já esteja fail-open, o comando é inócuo;
   em console travado, se o AT responder, o efeito colateral é perder a chave —
   que é o objetivo, mas convém saber antes de digitar.

### 47d. Inventário de `card0` — 16 caminhos nomeados, não 3

Varredura completa (`find_str_refs` por string, 1.1.2 APPS) sobre 25 strings
distintas que contêm `card0`: **16 caminhos concretos**, mais a raiz de montagem
(`fs:/card0`, `fs:/card0/`) e duas linhas de log (§36g). Contagem de referências,
não prova de leitura em boot.

| caminho | adr | lit | dat | leitura |
|---|---|---|---|---|
| `fs:/card0/61u.key` | 3 | – | – | validação (§2d-i) |
| `fs:/card0/lctsys` | 1 | 1 | 1 | raiz lctsys do cartão (§39b) |
| `fs:/card0/mif`, `fs:/card0/mod` | 2/1 | 1/1 | 1/1 | alvos da cópia (§45i) |
| `fs:/card0/mod/274755` | 1 | – | – | origem da cópia (§45j) |
| `fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat` | 1 | – | – | marcador (§40f/§45g) |
| `fs:/card0/img` (+`/img/`) | 6 | 3 | 4 | mídia |
| `fs:/card0/media` | 5 | 27 | 18 | mídia |
| `fs:/card0/MISC` | 5 | 11 | 5 | mídia |
| `fs:/card0/DCIM` | 1 | 3 | 1 | câmera |
| `fs:/card0/raw`, `fs:/card0/ycbcr` (+`/`) | 3/3 | – | 1/1 | pipeline de imagem |
| `fs:/card0/videophone` | 2 | 2 | 1 | vídeo/PoC |
| `fs:/card0/media/tmpaud.qcp` | 1 | 4 | 4 | áudio QCELP temporário |
| `fs:/card0/nandspeed.txt` | 3 | – | – | **teste de fábrica** (`fn~0x10356AC4`) |
| `fs:/card0/sdtestfile.txt` | 4 | 1 | 1 | **teste de fábrica** de SD |
| `"we found the usb.key in card0"`, `"cannot find card0 usb.key "` | – | – | 1 | logs do §36g |

Consequência: a afirmação repetida na thread ("ele lê apenas 3 arquivos") é
falsa como inventário. Os dois de teste (`nandspeed.txt`, `sdtestfile.txt`) e o
`tmpaud.qcp` nunca tinham aparecido no nosso registro e são candidatos naturais a
"coisa que o console faz com o cartão sem precisar da porta aberta" — execução
não medida.

### 47e. Segunda auditoria (mesma data) — o que estava impreciso e o que foi confirmado

**Confirmado por desmontagem** (o que faltava para o §47b não ser leitura de
pseudocódigo):

```
0x10AFF190  blx 0x10B96B98              ; fs nametest("/61u.key")
0x10AFF19E  st[0]==0 && st[1]!=0 → remover
0x10AFF1C2    blx 0x10B96BB8            ; fs_remove("/61u.key")
0x10AFF1F0  blx 0x10B96B40              ; fs open("/61u.key", 0, …)
0x10AFF1F6  se st[0x10]!=0 → 0x10AFF25E ; erro → return 4, arquivo já apagado
0x10AFF218  … blx 0x10B965A8 (strlen) → write
```

A ordem remoção→open é literal, então a consequência do §47c #2 (falha de open
depois do delete = console sem chave = fail-open) segue o fluxo real, não uma
suposição.

**Imprecisões minhas, corrigidas:**

1. §47a dizia "11 chamadas, todas no cluster `dsatparm`". Errado: 8 são handlers
   `dsatparm`, 2 são de outro subsistema (`0x10CCC24E`, `0x10CCC384`) e 1 é
   **falso positivo** — `0x10B97176` é um veneer PLT (`04 f0 1f e5` =
   `ldr pc,[pc,#-4]`), que o `audit_refs.py` decodifica como branch Thumb.
   **Regra nova:** hit "thumb" dentro de tabela de veneers não é chamador; conferir
   com `dis.py` antes de contar.
2. §47d dizia "18 caminhos". São **16 nomeados**, mais a raiz de montagem e os dois
   logs do §36g.
3. §46i item 2 culpava o `refs.py` por não ver `bl`. Ele vê: `0x1035B082` → 1 hit.
   A forma ímpar (`0x1035B081`) → 0 hits. A lição é de **paridade de consulta**, não
   de ferramenta.

**Nuance que faltava no §46g:** "o único escritor é o handler AT" vale para código
*da imagem*. O serviço de FS do DIAG (o que o RevSkills usa — caso do Pedro) é um
segundo escritor que não passa por AT nenhum. Isso não abre nada com a porta
fechada, mas a frase precisa desse escopo.

**Achado estrutural novo:** a tabela de stubs em `0x1035DD20-0x1035DD50` tem um
descritor vizinho em `0x1035E130`:

```
1035E130  01015952 1035DD4B 1035940B 114500EC 000050C9 114500FA 000050C8
```

precedido do texto UTF-16 "Format Enand" em `0x1035E110`. O ponteiro é para o stub
**vizinho** (`0x1035DD4B` → `0x1035DD4A`), não para o nosso (`0x1035DD36`). Ou seja:
o conjunto é o **conjunto de comandos do módulo de cópia/EMApplet** (formatar eNAND,
apagar `/mod`, criar dirs, copiar system, copiar applets), e o único item com
referência estática é o de formatar. O de copiar applets continua sem referência —
consistente com §45i (despacho por tabela/comando) e não com "código morto".

**Continua incerto (declarado):** que `st[0]==0 && st[1]!=0` signifique "existe" é
inferência pelo handler irmão `+DELETEIMSIFILE`; o struct de status do nametest não
foi resolvido campo a campo.

## 48. `+LCTUSBDISABLE` não é sobre a chave — ele chama o caminho de *enable* da porta (2026-11-30)

O §40b deixou duas perguntas: (a) o handler `0x103611EE` abre ou só formata
`/usb.key`? (b) o que ele faz no fim? Desmontado inteiro, ele é curto:

```
103611F4  log
10361200  [token+8] == 1            ; campo de token (mesmo campo que o +LCTUSBLOCK
                                    ; compara com 0xb) — NÃO é contagem de argumentos
10361206  movs r1,#0x40
10361208  adr  r0,"/usb.key"      ; 0x103612CC
1036120A  blx  0x112A116A         ; wrapper de FS -> devolve handle (>=0) ou erro
10361220  blx  0x10AF9C62         ; (só no sucesso) despacho de lista
10361224  bl   0x1033088C         ; SEMPRE — parte de core_ui.c
```

E o fim de `0x1033088C` (que referencia `..\..\apps\core\core_ui.c` e
`*dbgprintf-%d* %s:%d`) é:

```
103308B4  ldr r0,[r0]
103308B6  movs r1,#3
103308C0  movs r3,#7 ; lsls r3,#3+9   -> 0x7000
103308C4  blx  [r0+0x54]
```

Ou seja: `[+0x54](3, arg, 0x7000)` — **exatamente a chamada que o §2d-i identifica
como o enable da porta via AUXSETTINGS**. O comando AT termina fazendo o mesmo
call que o "Port Map > Diag".

Consequências:

1. `+LCTUSBDISABLE` **não depende de chave nenhuma** e não escreve em `61u.key`.
   Se o AT estiver alcançável, ele é candidato a unlock *direto* — mais simples
   que o `+LCTUSBLOCK` (que exige o par com o cartão). A ressalva é honesta: o
   call pode apenas **reler um Port Map persistido** (§31d) em vez de habilitar;
   e nada aqui prova que ele rode com a porta fechada (§28f).
2. O `/usb.key` aberto com flag `0x40` é pré-requisito de **nada**: a chamada de
   enable acontece nos dois ramos (sucesso e erro do open). Então a hipótese
   "usb.key 1.1.1" continua morta (§36g) e o arquivo é efeito colateral.
3. Flag `0x40` em `0x112A116A` não foi resolvida (vários chamadores passam `0` e
   leem do handle; `0x40` é compatível com create/O_CREAT do BREW, mas isso é
   inferência). O que está provado é que ela não gateia o enable.

### 48a. Achado paralelo: existe uma ACL de volumes no APPS

Em `0x102F956D` há um blob textual com uma entrada por volume:

```
0x00000000 = r  /    :/
0x00000000 = r  /  r :/mif
0x00000000 = r  /    :/mod
0x00000000 = r  /  r :/sys
0x00000000 =    /    :/sys/priv
0x00000000 =    /    ;0x00000020 = rw / rw :/sys/download
0x00000000 = r  /  r ;0x00000040 =  - / +w :/shared
0x00000100 = r  / rw :/ringers
0x00000200 = r  / rw :/address
0x0101414E = r  / rw :/card0
```

É consumido por código que se identifica como `FSACL.c` (a string `FSACL.c:366`
está no pool literal da função `0x112EF9E0`, que recebe a linha `:/` e um buffer).
**Detalhe de referência que faltava:** a linha do `/card0` (`0x102F956D`) tem **0
referências próprias** — ela é a *última* linha de um blob contíguo que começa em
`0x102F9438` (a linha `:/`), e é esse início que tem 2 referências (`lit` em
`fn~0x112EF9E0` + um ponteiro de tabela). Contiguidade verificada: do início do
blob até `:/card0` só existem as 10 linhas, terminadas em NUL. Mesma lição do
§2b/§40f: procurar linha a linha num blob só encontra o início.

Duas leituras possíveis, e não decidi entre elas: (a) é uma tabela de política
parseada em runtime, ou (b) é o texto de log que descreve uma tabela compilada.
Nos dois casos o dado é o mesmo: **`/card0` tem `r / rw` e flags `0x0101414E`;
`/mcp` não aparece na lista.**

Isso dá uma explicação candidata para o "app com privilégio de sistema não lê a
chave" do Pedro (§46f): a leitura passa por uma camada de ACL por volume, e a
raiz onde a chave mora não está na lista pública. Não é prova — é a primeira pista
estrutural para aquele sintoma.

Blob irmão em `0x102F1090` (mesma família, sem a linha `/sys/priv`), consumido por
`0x105E0114` — provavelmente a variante de outra revisão de firmware.

### 48b. Censo de `rdm_assign_port` por (serviço, dispositivo) — a lista de trabalho do §37b

Era o "22-site census" prometido e nunca tabulado. O stub é `0x103693E8`; ele é
alcançado por dois veneers (`0x1079E4A0`, `0x11130230`) e tem 2 chamadas diretas.
Extraindo `r0`/`r1` de cada call site do veneer `0x1079E4A0` (23 hits):

| site | função | serviço (r0) | dispositivo (r1) |
|---|---|---|---|
| `0x10763B32` | `fn~0x107639DA` (**o `usb.key` morto**, §36g) | 0 | **6** |
| `0x10763B3C` | `fn~0x107639DA` | 1 | 4 |
| `0x108D07BE`, `0x108D07EA` | `fn~0x108D07A0` (clone) | 1 | 4 |
| `0x108D0816` | `fn~0x108D07A0` | 1 | 0 |
| `0x108D082E` | `check_61u_key` (§2d-i) | 0 | **6** |
| `0x108D086A`, `0x108D0876` | `check_61u_key` | 0 | 6 / 0 |
| `0x108D59B6` | `fn~0x108D573C` | 0 | (var) |
| `0x108D5AEE` | `fn~0x108D5AC6` | 1 | 3 |
| `0x108D5C9E` | `fn~0x108D5B10` | 0 | `[r4+0x14]` |
| `0x108DA2C0` | `fn~0x108DA22E` | 0 | 0 |
| `0x108DA2F8` | `fn~0x108DA22E` | 5 | 0 |
| `0x108DA322` | `fn~0x108DA22E` | 4 | 5 |
| `0x108DA35A`, `0x108DA38C`, `0x108DA3BE` | `fn~0x108DA22E` | 1 / 0 / 5 | (var) |
| `0x108DC372` | `fn~0x108DC350` | 4 | 0 |
| `0x108DC4C8` | `fn~0x108DC414` | 1 | 0 |
| `0x108DC4DC`, `0x108DC4E6`, `0x108DC4F0` | `fn~0x108DC414` | `[r4+0xC]` | 8 / 2 / 2 |

Leituras:

1. **`(serviço 0, dispositivo 6)` aparece em três lugares**: `check_61u_key`, o
   `fn~0x107639DA` que é inalcançável (§36g) e um ramo de `check_61u_key` que
   devolve 0. Ou seja, a "porta de diagnóstico" tem uma única atribuição útil, e
   ela é exatamente a que a chave gateia.
2. **`fn~0x108DA22E` é o aplicador de mapa de portas** (recebe objeto, testa
   `arg1==0`, e então emite a sequência `(0,0)`, `(5,0)`, `(4,5)`, …). É o
   candidato a ser o que o AUXSETTINGS chama; se for, o §48 (o call do
   `+LCTUSBDISABLE`) cai aqui.
3. **Pendente declarado:** o censo do segundo veneer `0x11130230` estourou o
   timeout da ferramenta e não foi feito — pode haver sites fora do cluster
   `0x108D`.

Correção de escopo: `rdm_assign_port` só **atribui**. Nada nesta tabela diz que a
atribuição persiste entre boots; o "mapa persiste" do §31d continua hipótese.

### 48c. `RDM_DEV_MAP` completa — 24 nomes, e o ramo de "não bateu" é `NULL DEV`

O §40a parou em "device 6 = USB SER1" porque só achou esse nome. A tabela inteira
está na AMSS em `0x17567744` (foff `0x11C0744`), 24 ponteiros para uma tabela de
nomes na região `0x143BC00`:

| # | nome | # | nome |
|---|---|---|---|
| 0 | **NULL DEV** | 12 | USB NET WWAN |
| 1 | UART1 | 13 | APPS uP DATA |
| 2 | UART2 | 14 | APPS uP DATA1 |
| 3 | UART3 | 15 | APPS uP DATA2 |
| 4 | USB MDM | 16 | APPS uP DATA3 |
| 5 | USB MMC | 17 | APPS uP DATA4 |
| 6 | **USB SER1** | 18 | APPS DATA11 |
| 7 | BT NA | 19 | 3RD PARTY OS |
| 8 | SMEM DS | 20 | APPS NMEA |
| 9 | LSM CSD | 21 | BREW EX DATA |
| 10 | USB SER2 | 22 | BREW EX NOTI |
| 11 | BT SPP | 23 | MAXDEV |

Confirmações e correções:

1. **`6 = USB SER1` confirmado por outro caminho** (ponteiro `0x143BC27` → string
   `"USB SER1"`, única ocorrência na imagem). §40a estava certo.
2. **`4 = USB MDM`**, o dispositivo do quase-clone `fn~0x108D07A0` — coerente.
3. **`0 = NULL DEV`.** Isso resolve uma ambiguidade do §48b: o ramo de "chave
   diferente" do `check_61u_key` não fica inerte — ele chama
   `rdm_assign_port(serviço 0, NULL DEV)`, isto é, **desatribui a porta**. É a
   explicação em instrução do que o Pedro viu em bancada (§46h): gravar uma chave
   diferente re-bloqueia, porque o boot seguinte atribui NULL DEV ao serviço 0.
4. `5 = USB MMC` e `12 = USB NET WWAN` são outros transportes USB nomeados na
   mesma tabela — candidatos para o transporte do AT (§28f) que ninguém tinha
   listado.

Estrutura do `check_61u_key` (`0x108D081C`–`0x108D087A`, corpo curto: os helpers
fazem o trabalho), agora com os branches:

```
108D081E  adr "fs:/mcp/61u.key"  (0x108D08A4) → bl 0x10AF1534
108D0826  se != 0 → assign(0, 6) e RETORNA        ← fail-open do interno
108D0834  adr "fs:/card0/61u.key" (0x108D08B4) → bl 0x10AF1534
108D083C  se != 0 → NULL DEV                       ← cartão ausente fecha
108D083E  adr mcp   → bl 0x108D06EE   ; lê interno  → [r4+4]   (§2d-i)
108D0848  adr card0 → bl 0x108D06EE   ; lê cartão   → [r4+8]   (§2d-i)
108D085E  blx 0x109834C8              ; compara os dois buffers
108D0864  bne → 108D0870              ; diferente
108D0866  assign(0, 6)  e retorna     ; igual → porta aberta
108D0870  assign(0, NULL DEV)         ; diferente → porta fechada
```

**Não identificado:** `0x10AF1534`, chamado duas vezes com o caminho e testado
contra zero — descrevo como "checagem de acesso/abertura do caminho", mas o nome
real não foi resolvido.

Isto é a tabela de **dispositivos** (`arg2`). Os nomes dos **serviços** (`r0` = 0,
1, 4, 5) continuam sem tabela encontrada — a frase "no name table found" do §40a e
do HANDOFF se refere a eles e segue válida.

Nuance que corrige a leitura do HANDOFF ("both files must be present"): presença
dos dois é necessária para o *match*, mas os modos de falha são **opostos** —
interno inutilizável ⇒ abre; cartão inutilizável ⇒ fecha. Um cartão com chave
errada não apenas "não abre": ele **fecha ativamente**.

**Caveat de ferramenta:** para a AMSS, o mapa de segmentos que o
`find_str_refs.py` imprime dá base `0xAA4000` para a região dos nomes, mas os
ponteiros da tabela só fecham com base `0xA9C000` (diferença de `0x8000`). Os
nomes são auto-consistentes (cada ponteiro cai no início exato de uma string), então
a tabela acima vale; o mapa impresso para essa região **não** vale. Anotar antes de
confiar em qualquer outro endereço dessa faixa.

### 48d. Terminologia: eNAND, volume, card0 e imagem são quatro coisas

Correção de vocabulário que vinha solta nos §§46–48 ("NAND" usado como sinônimo de
tudo). São objetos distintos, e confundi-los muda o que um teste significa:

| objeto | o que é | onde aparece no nosso material |
|---|---|---|
| **eNAND** | o chip BGA soldado na placa — o armazenamento interno físico. É o "enand" da comunidade (o que o Layo e o Rafael Melo tiram com soprador) | a chave mora **dentro** dele, não "na NAND" em geral |
| **volume `/mcp`** | a EFS montada sobre a eNAND; é a raiz onde vive `fs:/mcp/61u.key` (confirmado no literal `0x108D08A4`) | `+LCTUSBLOCK` escreve aqui (partição alvo ainda não resolvida, §39b) |
| **`card0`** | o cartão SD do slot de jogos, FAT32 | é a outra ponta do strcmp: `fs:/card0/61u.key` (`0x108D08B4`) |
| **imagem** | dump de partição: `firmware/1.1.2_APPS.bin`, `1.1.2_AMSS.bin`, `part_EFS2APPS.bin` | é código/EFS serializado em arquivo, não o chip nem o volume ao vivo |

Três consequências práticas:

1. **"gravar na NAND" é ambíguo e deve ser evitado.** Gravar `61u.key` é uma
   operação de *arquivo na EFS* (volume `/mcp`); o JNE-crack do §18 é uma escrita
   *crua de código* no offset `0x80c864` da partição APPS. São caminhos e riscos
   diferentes, e o teste que valida um não valida o outro.
2. **Adaptador SD no lugar da eNAND não é o cartão de jogo.** Quando o chip é
   substituído, o cartão passa a *ser* o armazenamento interno — o que se grava nele
   é a EFS interna (incluindo `/mcp`), não `card0`. É por isso que a "imagem" que o
   Rafael Melo subiu "fez a chave sumir": a imagem dele simplesmente não continha
   `/mcp/61u.key`, e a ausência dessa cópia é o fail-open do §30e. `card0` continua
   sendo o outro slot.
3. **A regra antiga continua valendo** (§36d): não chamar `/mmc1` de "NAND interna".
   `/mmc1` aparece ao lado de `usb1`/`ftl1` numa enumeração de dispositivos e ainda
   não foi resolvido como NAND, SD ou hotplug genérico.

Na thread do grupo, "cartão" é usado para os dois slots — quando alguém disser
"coloquei a chave no cartão", perguntar **qual**: o de jogo (`card0`, o que o
strcmp lê) ou o adaptador no lugar da eNAND.

### 48f. `0x10AF1534` tem nome: `OEMFS_Test` — e ele fecha a semântica do `check_61u_key`

O helper chamado duas vezes dentro do `check_61u_key` (uma com o caminho interno, uma com
o do cartão) loga com o formato `"OEMFS_Test(%s)"` (`0x10AF164C`, `adr` em `0x10AF1548`).
É a API de teste de caminho do OEMFS:

```
10AF1548  log "OEMFS_Test(%s)"
10AF1550  bl 0x10AEF9D0          ; resolve o caminho (FS resolve RPC 0x10B96B30)
10AF1556  se resolveu == 0 →
10AF156A    movs r0,#0xd ; st[4] = 0x0D   ; NÃO RESOLVEU (13)
10AF1562  senão: blx 0x10B96B98            ; fs nametest(resolvido, 1, 0, &st)
10AF1570  lê st[4]; se != 0 → fim
10AF1576  lê st[5]; se == 0 → fim
10AF157C  lê [resolvido]; se == 0 → fim
10AF1582  senão st[4] = 6                  ; existe, mas com ressalva
```

Leitura: **st[4] = status/erro, st[5] = existe**. Retorno 0 = "abriu e existe".

No `check_61u_key` (`0x108D081C`), o teste é `if (OEMFS_Test(path) != 0)`. Então:

- cópia interna que **não resolve** → `0x0D` → `!= 0` → o ramo que atribui **USB SER1**
  e retorna: é o fail-open, agora com o nome da função e o código de erro que o produz.
- cópia do cartão que não resolve → mesmo `0x0D` → ramo `NULL DEV` (fecha).

Isso fecha o item A3 do backlog e remove a última peça sem nome do núcleo.

### 48g. Censo de `rdm_assign_port` completo (backlog A2) — 30 sites, e um deles é UART

O §48b ficou com o segundo veneer pendente (`0x11130230`, o `audit_refs` estourava o
timeout). Rodado com folga: **5 sites**.

| site | função | serviço (r0) | dispositivo (r1) |
|---|---|---|---|
| `0x1107529E` | `fn~0x1107527E` | `[r4+0xC]` | **1 = UART1** |
| `0x110753E8`, `0x110753F4` | `fn~0x110753A0` | 0 / — | `[r4+0x10]` |
| `0x11088FD4` | `fn~0x11088E44` | `[r4+0x24]` | `[sp]` |
| `0x1126D290` | `fn~0x1126D270` | 8 | 0 |

Total agora: 23 (veneer 1) + 5 (veneer 2) + 2 diretas = **30 call sites**. Fora do cluster
`0x108D`, o mais interessante é `fn~0x1107527E`: recebe um objeto, lê `[+0x10]` (um id de
dispositivo, `sxtb`), guarda o resultado de `0x11130228` em `[+0x19]` e chama
`rdm_assign_port([+0xC], [+0x10])` — ou seja, **os dois campos vêm da configuração do
objeto**, não de constantes. Prova que o mapa é configurável em runtime, mas não diz por
quem.

### 48h. Transporte do AT (backlog A8): o que foi descartado hoje

Três rotas de rastreio foram fechadas, e isso é resultado:

1. **A tabela AT não tem referência direta.** Nem a base (`0x113D0700`), nem a entrada
   `+LCTUSBLOCK` (`0x113D09DC`), nem a base do segmento: **0 hits** em varredura de
   palavra LE32, `adr`, `lit`, `movw/movt` e veneer. Ela é alcançada por ponteiros
   *internos*: `0x105364E8 → 0x113D0A08`, `0x1053653C → 0x113D0B5C`, etc. — um array de
   descritores dentro do módulo `dsatvoice` (strings `dsatvoice.c` em `0x10536514`), que
   por sua vez é referenciado por tabelas de função em `0x111307xx`.
2. **O log da própria registro é morto.** `"Registering command handlers with ATCOP: inst=%d
   dir=%d reg_rc=%d"` (`0x1030B46C`) tem 1 referência: um ponteiro `dat` para o registro
   em `0x102E1CB4` — e **esse registro tem 0 referências**. Mesmo padrão do §38b: não dá
   para achar o código pelo log.
3. **O mapa é configurável** (§48g), então "qual transporte carrega o AT" é decisão de
   configuração em runtime, não uma constante no binário.

Conclusão honesta: **o transporte não é determinável estaticamente com o que temos.**
Os candidatos são os dispositivos da `RDM_DEV_MAP` (§48c): UART1/2/3, USB MDM, USB MMC,
USB SER1, USB SER2, BT SPP. Isso rebaixa o item A8 de "2–4 dias de análise" para
"**teste de bancada**" — o que, na prática, é a mesma conclusão do `STATE.md` §6, agora
com a evidência de que a análise estática já deu o que tinha de dar nesse eixo.

### 48i. Suíte de regressão das ferramentas e os quatro bugs que ela fixa

`tools/tests/golden.py` existe porque quatro bugs de scanner produziram quatro conclusões
publicadas e depois retratadas — cada um seria pego por um caso-ouro:

| bug | caso que pega |
|---|---|
| PLT off-by-8 (§39a, §40f) | `find_str_refs/blob-start-is-referenced` (lit + dat) |
| máscara de ADR com 11 bits (§41e) | `find_str_refs/card0-key-three-adrs` |
| consulta na paridade errada (§46i) | `refs/copy-routine-has-one-caller` (`0x1035B082` even) |
| veneer lido como branch (§47e) | `audit_refs/fs_remove-census` (`--slow`) + o caso de blob |

Mais dois casos de "forma de dado": `data/acl-blob-contiguous` (blob referenciado pelo
início, §48a) e `find_str_refs/blob-interior-is-not` (a linha do `/card0` com zero
referências próprias). Regra operacional: **antes de publicar um negativo, rodar a suíte.**

### 48j. Backlog A5: o `rdevmap` persiste o mapa em EFS — pista real, e a parede

O módulo `rdevmap.c` da AMSS tem, no mesmo bloco de strings (`foff 0x99FC..0x99FE..`):

```
can't create efs file, %d      fs_open: errcode %d     no efs file opened
can't update mapping, %d       fs_close: errcode %d    Open and close callbacks not registered
null open_func                 null close_func         srv: %d fail to open port
Assertion RDM_SRV_USE_DEV(service, device) failed
rdm_assign_port called in ISR
```

Leitura: o servidor de RDevMap **cria/abre um arquivo EFS e atualiza um mapeamento**
(serviço→dispositivo) a partir dele. Isso é a persistência do mapa de portas — a
hipótese do §31d.

A parede, medida hoje: os registros de log dessas mensagens estão no bloco
`0xd568F4`–`0xd56C00` (o registro de `fs_open: errcode %d` começa em `0xd568E8`, três
palavras antes do bloco que o §38b varreu), e **nenhum deles tem `ldr` que o carregue** —
mesmo resultado do §38b. Ou seja, o log está compilado fora e não serve de âncora para
achar o código que faz o `fs_open`.

Consequência: o A5 deixa de ser quick win. Para seguir é preciso sessão de descompilador
sobre a região do `rdevmap` na AMSS (Ghidra), procurando chamadas de `fs_open`/`fs_write`
e a constante de caminho — 2–3 dias, e não há garantia de que o caminho seja uma string
estática.

### 48k. Quem chama `check_61u_key`: a **inicialização do cartão SD** (backlog A9, parcial)

O único chamador (`bl 0x108D081C` em `0x108D2694`) está dentro de `fn~0x108D25C2`, uma
máquina de estados que loga:

```
0x108D25CC  adr r0 → "Initialization"
0x108D261A  adr r0 → "Initialization CardStatus = %d"
0x108D25FC  adr r0 → "Initialization pin_status = %d"
0x108D2690  blx 0x1098353C        ; operação de cartão
0x108D2694  bl  0x108D081C        ; <<< check_61u_key
```

Leitura: a checagem da chave **roda na sequência de init do cartão**, não num applet
separado. Consequências:

1. A hipótese do §45i (a cópia disparada por EM/DIAG) **não vale para a checagem** — ela
   está no caminho de cartão. Pode continuar valendo para a cópia.
2. O check tende a rodar também em **inserção a quente** do cartão, não só no boot, porque
   é o handler de init que a detecta. Isso é predição nova e testável em bancada:
   **inserir o cartão com a chave certa num console já ligado pode abrir a porta sem
   reboot.**
3. O ramo de erro do `OEMFS_Test` (§48f) é o que roda quando não há cartão: o console
   ainda passa pela init, testa `fs:/card0/61u.key`, não resolve, e fecha a porta.

# 49. Ferramentas de DIAG (RevSkills / EFS Tool): triagem de 2026-11-30

## 49a. RevSkills 2.04 é **empacotado** — decompilação estática não é viável

`revskills2.04.zip` (7,76 MB, mirror do tripleoxygen) contém um único `setup.exe`
(NSIS 2.46). Extraído com `7z`, entrega:

- `RevSkills.exe` — 2.563.208 B, PE32 MFC (msvcp100/mfc100), **entropia 7,99** na seção
  de código, nomes de seção apagados/aleatórios (`izusqmtm`, `ndrbycll`), `.idata` de
  0x200 B. Zero strings legíveis de `efs`, `diag`, `zeebo` em ASCII **e** em UTF-16.
  Conclusão: empacotado/criptografado (classe Themida/WinLicense). Análise estática
  custaria dias e provavelmente esbarra em anti-debug.
- Configs legíveis: `config/devlist.xml`, `crypto.xml`, `keyemu.xml`, `goldcard.xml`,
  `partition.xml`, `publickeys.xml`, `sp.xml` e **`nvitems.xml` (241 KB, com itens
  `NV_BREW_CARRIER_ID_I`, `NV_BREW_PLATFORM_ID_I`, `NV_BREW_BKEY_I`, `NV_BREW_SERVER_I`,
  `NV_BREW_DOWNLOAD_FLAGS_I`, `NV_BREW_AUTH_POLICY_I` …)**.
- `RevSkills.chm` (2 MB) extraível com `7z`: documenta funções de nível firmware —
  *Extract EFS* (EFS2/EFSSuper/CEFS, só na versão Pro), *Rip EFS Partition from Flash*,
  *Find AKey/SSDA/SSDB*, e busca de referências C++ por nome de arquivo.

## 49b. O oráculo do protocolo é aberto: `qc_diag` do mesmo autor

RevSkills é do bkerler; o `qc_diag.py` dele (repo `bkerler/edl`, **GPLv3**) implementa
exatamente o cliente de EFS sobre DIAG. Formato do pacote (fato de protocolo):

```
4B | efsmethod | subcomando | 00 | payload
    0x13 = padrão   0x3E = alternativo   (o cliente testa qual responde)
subcomandos: 0 HELLO, 1 QUERY, 2 OPEN, 3 CLOSE, 4 READ, 5 WRITE, 6 SYMLINK,
             7 READLINK, 8 UNLINK, 9 MKDIR, 10 RMDIR, 11 OPENDIR, 12 READDIR,
             13 CLOSEDIR, 14 RENAME, 15 STAT, 16 LSTAT, 17 FSTAT, 18 CHMOD,
             ... PREP_FACT_IMAGE / FACT_IMAGE_START
erros do servidor: 0x40000001 "inconsistent state" … 0x4000000C "unavailable info"
```

Ler esse arquivo é legal e barato; **copiar código para o nosso repo o tornaria GPLv3**.
Regra: usar como referência de protocolo, escrever implementação própria.

## 49c. O lado servidor existe no AMSS do Zeebo — e há um gate de SPC

- Nomes de partição no AMSS (tabela em `foff 0x85FB6`): `0:ALL`, **`0:EFS2APPS`**,
  `0:MIBIB`, `0:SIM_SECU…`. O EFS que o APPS vê (o `/mcp` da chave) é servido pelo
  AMSS — coerente com os stubs RPC de FS do APPS (`0x10B96B30` resolve, `0x10B96B98`
  nametest).
- Strings de SPC no AMSS: **`SPC CODE:  Verified and valid`**, `MMGSDI: SPC CODE: Not
  Verified`, `SPCAuthKey`. Ou seja, o caminho de verificação de *Service Programming
  Code* existe neste build.
- O wiki da LPC descreve o fluxo do RevSkills para BREW e diz que, quando arquivos saem
  com 0 byte, "isso se resolve digitando o **SP Code de 16 dígitos e o SPC de 6** na aba
  CODE". Consequência para nós: **a escrita de EFS pela porta DIAG pode estar atrás do
  SPC, não só da porta.**

## 49d. Pergunta que isso gera (uma mensagem, não uma semana)

Pedro gravou `61u.key` via RevSkills em 2026-11-30. Se a escrita de EFS exige SPC, ele
teve de passar por isso. Duas perguntas a ele:

1. O RevSkills pediu **SPC / SP Code** para escrever o arquivo? Qual valor?
2. A escrita foi em `/mcp/61u.key` ou em outro caminho?

Se a resposta for "não pediu nada", o gate de SPC não se aplica ao Zeebo e a premissa
"DIAG ⇒ escrita em EFS" ganha evidência [D] forte. Se pediu, o SPC entra na lista de
alvos — e `000000`/`0000` costuma ser o default de fábrica.

# 50. Resposta do Pedro (2026-11-30 22:35): sem SPC, e a chave está na raiz

## 50a. [D] RevSkills não pede SPC

> "Revskill não pede nada, eu só acesso os arquivos internos por ele e é isso"

Isso remove o gate de SPC da lista de riscos (§49c) para as operações que ele fez
(listar, ler e **gravar** arquivo interno — ele já tinha escrito a chave). Não prova que
*toda* escrita passa sem SPC, mas prova que a escrita de arquivo no EFS pela porta DIAG
não exige SPC neste console. A premissa central ("porta ⇒ escrita em EFS") passa a ter
[D] direto, não inferência.

Ressalva honesta: ele acessou com a porta **já aberta**. Continua em aberto se o
*primeiro* acesso precisaria de algo mais — mas não há razão para supor que sim.

## 50b. [D]+[I] `mcp` é a **raiz do EFS**, não um subdiretório — e isso reconcilia tudo

Pedro: *"61u.key fica já raiz da Nand"*. Isso parecia contradizer o nosso
`fs:/mcp/61u.key`, até cruzar com o blob de ACL (`0x102F9438`), que lista:

```
:/   :/mif   :/mod   :/sys   :/sys/priv   :/sys/download
:/shared   :/ringers   :/address   :/card0
```

e **não** lista `mcp`. Mas as strings do APPS mostram `fs:/mcp/mod` e `fs:/mcp/mif` —
os mesmos `mod` e `mif` da ACL. Conclusão: **`fs:/mcp/` é o nome BREW da raiz do EFS**
(`/`), e `mcp` nunca foi um diretório real.

Consequências:

1. `fs:/mcp/61u.key` = **`/61u.key` no EFS** = exatamente o que o Pedro vê na raiz pelo
   RevSkills. As duas fontes concordam.
2. O blob de 10 linhas **não está incompleto** (§48a ficou com essa dúvida): `mcp` não
   aparece porque é o `/`. A linha `:/` com flags `r`/`r` é a que governa o volume `mcp`.
3. O Teste 6 (apagar a chave) é apagar `/61u.key` no EFS — sem SPC, sem caminho
   `mcp/` intermediário.
4. A cópia do cartão para a raiz do EFS é a mesma operação que o `check_61u_key` compara:
   interno = `/61u.key` (volume `mcp`), cartão = `/card0/61u.key`.

# 51. Os dois últimos itens estáticos do backlog: o que a estática entregou e o que não

## 51a. Subsistema EFS (19) do DIAG: já está provado por uso, não precisa de estática

Tentei confirmar no binário que o AMSS implementa o handler do subsistema 19, por três
caminhos — tabela de despacho por subsistema (varredura de tabelas de ponteiros), tabela
de comandos `{id, handler}` e strings de erro do EFS2. Nenhum convergiu:

- As maiores tabelas de ponteiros de código na AMSS ficam em `0x17569–0x17579` (144, 120,
  119, 92, 73, 69, 67, 66, 65, 64 entradas). Nas duas de ~64/65 entradas, os índices 19 e
  20 apontam para o mesmo handler default — não são despacho de subsistema.
- Não existe tabela `{cmd, handler}` de 8 bytes com comandos crescentes.
- As strings de erro do EFS2 (`"inconsistent state"`, `"too many open files"`…) são do
  **cliente**; o servidor devolve só os códigos `0x4000000x`, então a ausência delas na
  AMSS não prova nada.

Conclusão honesta: **não é preciso provar por estática.** O Pedro usa o RevSkills
diariamente para listar e gravar arquivos internos — isso *é* o subsistema EFS
funcionando. O item está fechado por evidência de campo, não por leitura de binário.

## 51b. Subsistema `PortMapSettings` (20): improvável neste build, e desnecessário

A string do APPS `"Port Map Changed, Please Reset the Phone"` (`0x10BE9621`, zero
referências — é um registro de log morto) diz o essencial: **mudar o mapa é persistido e
só vale depois de reiniciar**. É a mesma coisa que o `check_61u_key` faz quando chama
`rdm_assign_port` — persiste um mapa que o boot relê.

E a AMSS **não tem nenhuma string** de "port map"/"portmap" (as únicas ocorrências do
projeto estão no APPS), o que torna improvável que este build exponha o subsistema 20 do
DIAG. Mesmo que expusesse, não precisaríamos dele: o mecanismo real é a persistência, e
essa é a pergunta do A5/A11.

Ou seja: dos dois itens estáticos que eu tinha como "decidem caminho", um já estava
respondido por campo (19) e o outro é uma variação do A5 (20). **Não há mais item estático
capaz de decidir o projeto.** O que sobra é Ghidra no `rdevmap` (A5) e bancada.

# 52. RDevMap: o serviço, os 16 procedimentos e o proxy APPS↔AMSS (2026-11-30)

Sessão da branch `a5-rdevmap-efs`. O §48j tinha concluído que só Ghidra acharia o
`rdevmap` porque os registros de log não têm `ldr`. Isso continua verdade para o **log**;
não era verdade para a **registração** do serviço, que tem `adr` vivo.

## 52a. O serviço RDEVMAP está localizado — sem Ghidra [I]

O registro de log `unable to register (RDEVMAPPROG, RDEVMAPVERS, sm).` aparece duas vezes
na AMSS: `0x170a2de3` (só ponteiro de record) e `0x172e2750` (**`adr` vivo** em
`0x172e263a`, dentro de `fn~0x172e25dc`). A função de registro monta a chamada:

```
0x172e25f0  svctcp/svcudp_create(0,0)        -> r4 (xprt)
0x172e2614  ldr r1, [0x172e2744] = 0x30000010   ; prog
0x172e2616  ldr r3, [0x172e2748] = 0x172e2451   ; dispatch (Thumb, bit0)
0x172e261c  blx 0x17252bac                       ; svc_register(xprt, prog, 0, dispatch, -3)
```

`0x172e2450` é o dispatcher gerado: lê `rq_proc` (`[xprt+8]`), compara com `0x10`, indexa
a tabela de bytes em `0x172e2470` (`ldrb`/`adds r3,r3,r3`/`add pc,r3`) e o default
`0x172e2500` é o `svcerr_noproc`. Os 16 procedimentos:

```
proc 0 0x172e2404   proc 4 0x172e2070    proc 8  0x172e1bca   proc 12 0x172e1420
proc 1 0x172e23b4   proc 5 0x172e1f00    proc 9  0x172e1b1e   proc 13 0x172e1374
proc 2 0x172e22d8   proc 6 0x172e1e78    proc 10 0x172e18f4   proc 14 0x172e12c8
proc 3 0x172e21fc   proc 7 0x172e1cea    proc 11 0x172e1738   proc 15 0x172e121c
```

**`0x30000010` = RDEVMAPPROG, confirmado pelo lado do cliente** [I]: o stub do APPS que o
§32b identificou (`fn~0x103693e8`, o callee do PLT `0x1079e4a0`) carrega esse literal em
`0x1036942a`. É o programa que o `check_61u_key` chama.

## 52b. O serviço da AMSS não abre porta: ele delega ao APPS [I]

Cada caso do dispatcher é um wrapper gerado: `svc_getargs` (3 args), leitura do resultado
via ops do xprt, e delegação. Exemplo, **proc 2** (`0x172e22d8`):

```
0x172e22e4  blx 0x17253854        ; svc_getargs(arg1)
0x172e2304  blx 0x17253854        ; svc_getargs(arg2)
0x172e2326  blx r2 (xprt->ops[0x60]); svc_getargs(arg3)
0x172e233e  ldr r0, [0x172e1fa3]  ; handler local (Thumb)
0x172e2344  blx 0x17335d1c        ; chama o handler com (xprt, arg)
```

O handler `0x172e1fa2` tem as strings `rdm_assign_port_cb_type_clnt_0: RPC call rejected`
(`0x172e2028`) e `... Error on server side` (`0x172e2050`) — é um stub de **cliente**, e
o programa que ele chama é `0x31000010` (`lit @0x172e1fc6`). O mesmo padrão aparece no
**proc 12**: `lit 0x31000010 @0x172e1694` e logs `rdm_srv_func_ptr_multi_dev_type_clnt_0`.

Do outro lado, `0x31000010` é **servido pelo APPS**: `fn~0x1036b0a0` (arquivo
`rdevmap_clnt.c`, `0x103692b4`) registra `prog=0x31000010` com dispatch `0x1036af36`
(`lit @0x1036b0d6`/`0x1036b0d8`), e o APPS tem `rdm_assign_port_cb_type_svc_0` (lado
serviço) além dos clientes.

Leitura: o RDEVMAP da AMSS é um **proxy**. A atribuição de device é executada no lado
APPS, onde estão o controle físico dos devices e o menu `SIO Configuration > Port Map`
(`"Port Map"`, `"Changing Port Map Device, Please Wait"`, `"Port Map Changed, Please
Reset the Phone"`). Nome do programa `0x31000010` = **RDEVMAPCB** é [H] — a evidência é
de papel (serviço no APPS, cliente na AMSS), não de header.

## 52c. A implementação viva do rdm fica em `0x16e06xxx` — e não toca em EFS [I]

```
0x16e073fc  rdm_assign_port(service, device, cb)
            0x16e07428  cmp r5,#0x11     ; service < 17
            0x16e07408  cmp r4,#0x18     ; 0 < device < 24
            0x16e0744a  bl 0x16e073d2    ; RDM_SRV_USE_DEV(service) -> máscara
            0x16e07478  grava {1, service, 0, service, device, cb@+8} no estado global
            0x16e0748c  bl 0x16e06fb4    ; open/close da porta
            0x16e0749a  bl 0x16e072f8
            0x16e074a8  blx r3 = cb(-1, service, 0)  quando a atribuição falha
```

`0x16e06fb4` é o open/close de porta: valida `(port_cmd, device, service)`, exige o
estado `RDM_OPENING/CLOSING/INIT` coerente (`Assertion (port_cmd == RDM_OPEN_PORT) ...`),
indexa a tabela por serviço (stride 16) e chama `open_func`/`close_func` registrados
(+4/+8) — é a origem de `null open_func`, `null close_func`, `Open and close callbacks
not registered`. `0x16e074ae` inicializa `state=4` se estiver zero, sob lock
(`0x16e9b04c/54/5c`). O getter de nome de device (`0x16e07bfa`) usa `RDM_DEV_MAP`
(`0x17567744`, 24 ponteiros para o bloco `0x143b…`).

**O negativo que importa:** varrendo `0x16e06000–0x16e08000`, os únicos callees fora do
cluster são Rex/log/IPC (`0x16e9axxx`, `0x16ef0xxx`, `0x16fde8xx`, `0x170634xx`). **Não há
`fs_open`/`fs_write`/`fs_close` nem path literal nesse cluster.** A persistência em EFS
não está na implementação viva do rdm.

## 52d. As strings de EFS do §48j pertencem a uma segunda cópia do `rdevmap.c`

O bloco `0x143b…` (nomes de device + `can't create efs file, %d` `0x143bd88` +
`fs_open/fs_close: errcode` `0x143be3d`/`0x143be28` + `srv: %d fail to open port`
`0x143c2f6`) tem asserts **com parênteses**; a cópia de `0x16e07258`/`0x16e07694` tem os
mesmos asserts **sem parênteses**. São compilações diferentes do mesmo arquivo. O prólogo
de 16 bytes de `rdm_assign_port` aparece **uma única vez** na imagem (`0x16e073fc`), então
a cópia de `0x143b` não é gêmea byte-a-byte — não foi localizada nesta sessão.

A5 continua aberto, com alvo novo, em ordem:

1. **APPS** — se o `AUXSETTINGS` (SIO Configuration > Port Map) persiste o mapa, é lá que
   se escreve; é o candidato mais forte depois de 52b, e é o único lado com as strings de
   menu e com o serviço de callback.
2. **A segunda cópia do `rdevmap.c`** (`0x143b…`), cujo log foi compilado fora e que não
   tem âncora estática.

Não confundir os vizinhos que apareceram no caminho: `ports.cfg` e
`fs:/~0x0101730f/devalias.txt` são do **BTILPortMgr** (Bluetooth, `BTILDispatcher\
BTILPortMgr.c`), e `Persistence.db` é do framework BREW. Nenhum é o mapa do RDM.

## 52e. Ferramenta, e duas armadilhas de ferramenta

`tools/rdm_svc_map.py` (novo) decodifica a tabela de casos do dispatcher, lista os 16
procedimentos e anota `bl`/literais/strings de cada um; `--dis N` desmonta o wrapper.

- **Capstone não resolve Thumb `ADR`**: `operands[1].imm` é o imediato cru (`0xc`), não o
  alvo. O alvo é `align(addr+4,4) + imm`. A ferramenta usa `adr_target()`; com o valor cru
  a tabela de casos sai vazia — foi o primeiro "0 procedures" desta sessão.
- **`tools/dis.py --img PATH` (com espaço) era ignorado em silêncio**, porque só
  `--img=PATH` era lido e o argumento seguinte virava endereço. Corrigido: aceita as duas
  formas.
- **OOM:** desmontar segmento inteiro (~18 MB) com `capstone detail=True` derrubou o
  gateway do Hermes por OOM (5,6 GB RSS, `oom-kill`). Para censo de chamadas, decodificar
  `BL`/`BLX` em numpy por máscara de halfword, em chunks; foi assim que se localizou a API
  de EFS: PLT `0x17064820/28/30/40` → wrappers `0x174fb0da/e8/f8/fa`, com **6 call sites**
  (`0x17051078…0x17051104`, o código de `/sfs`).

## 52f. Pista nova: o DIAG no USB pode ser um item de NV, não o mapa

Ainda em 52d (2º candidato), apareceram duas strings de `hsu_conf_sel_nv.c` no pool da
AMSS (`0x175583f3` e `0x175584a8`):

```
*_nv_diag_on_legacy_port_read(): Couldn't read NV_HS_USB_DIAG_ON_LEGACY_USB_PORT from NV
*_dev_comp_read/write(): ... NV_HS_USB_CURRENT_COMPOSITION_I ...
```

São os nomes de itens de NV que decidem **se o DIAG vai para a porta USB legada** e qual é
a composição USB corrente. Zero referências absolutas a essas strings — mas elas estão no
pool de strings de `hsu_conf_sel_nv.c`, e pool empacotado/indexado não se comporta como
literal: não tratar como "morto" (regra 1).

Se o Zeebo honrar `NV_HS_USB_DIAG_ON_LEGACY_USB_PORT`, existe uma rota keyless que não
passa pelo mapa: NV vive em EFS (`/nvm/...`), e o Pedro já grava arquivo interno pela porta
aberta. Falta o número do item (o `#define`) — a busca é no código que chama `nv_read`
perto desse pool, ou na tabela de nomes do DIAG (`nvitems.xml` do RevSkills), que não está
neste repositório.

# 53. A5 fechado na metade que faltava: o mapa é o arquivo `RDM_DEV_MAP` [D]+[I]

Caminho: o `nvitems.xml` do RevSkills (baixado do mirror do tripleoxygen, `config/`, 4398
itens) não tinha o nome `NV_HS_USB_DIAG_ON_LEGACY_USB_PORT`, mas tinha
**`NV_DIAG_PORT_SELECT_I` id 425**. Fui ver se o item 425 estava provisionado na EFS do
modem e achei outra coisa, melhor.

## 53a. A EFS do modem tem um arquivo com o nome do mapa

Partição `EFS2` (0x1780000, 5376 KB — `nand.py particoes`). A árvore de diretórios, lida
com o `tools/efs2_tree.py` novo (ver 53c), mostra na raiz:

```
/RDM_DEV_MAP        inode/ref 0x4d   type 5     30 dirents (30 páginas de 2 KB)
/nvm   /apps   /export   /sfs   /SUPL   /CGPS_ME   /CGPS_PE
/pdp_profiles   /sms   /UimReset.Txt   /pbm_phone_uid.dat   /.efs_private
/nvm/num:  itens 2560..2648 (+ /nvm/num/946, /nvm/num/0)
raiz também: .DIAGCFG (4x), .DIAGINTMP
```

**`RDM_DEV_MAP` existe como arquivo na raiz da EFS do modem, reescrito 14 vezes** — o
sistema é log-estruturado e cada gravação deixa uma geração. É o artefato que o
`can't create efs file, %d` (`0x143bd88`) do `rdevmap.c` cria. [D] dirent do dump.

## 53b. O descritor do mapa está na AMSS — e o cluster rdm fala com ele por IPC [I]

Em `0x17567728` há uma estrutura que fecha com a tabela de nomes:

```
0x1756772c  char*  "RDM_DEV_MAP"      <- nome do arquivo
0x17567730  0
0x17567734  ff18 ff00                 <- estado/flags (lido como bytes)
0x17567738  0x18 (24)                 <- MAXDEV / nº de slots
0x17567744  char*[24]                 <- NULL DEV, UART1..USB SER1(6)..MAXDEV
```

O endereço `0x17567728` é carregado por quatro pontos do cluster rdm:
`0x16e06d54`, `0x16e06dd4`, `0x16e07188` e `0x16e078a4`. E aqui está o porquê do negativo
do §52c: esses pontos **não chamam EFS**; eles conversam com uma fila do Rex
(`0x16e9b024/0x16e9b02c/0x16e9b034`, com `r0 = [0x1756772c+4]`), ou seja, a EFS é de
**outro task** — o "componente rdm" — e o mapa que o cluster vê é a cópia espelhada por
IPC (`rdm_comp_cb_func_ptr`, `rdm_completion_cb_func_ptr`). Isso explica de uma vez o §52c
(sem `fs_*`) e o §34b (as strings de EFS no `rdevmap.c`).

## 53c. `tools/efs2_tree.py` (novo) e o formato do dirent

O dirent do EFS2, conferido contra o dump:

```
<nome> 'i' <u32 ref> <u8 reclen> <u8 tipo> <u16 x> <u16 pai> <u8 0>
reclen = len(nome) + 5
raiz = ref 0x40; /nvm ref 0x47; /nvm/num ref 0x48
```

Os `u16` do campo de 4 bytes são `(x, pai)`; ler como um `u32` e deslocar 8 bits dá o pai,
que foi como o parser do zeebulator acertou. Ref não é único (há registros repetindo 0x40),
então a árvore usa `(pai, ref)`. O tool não monta conteúdo: o vínculo inode → cadeia de
páginas continua não resolvido (journal do EFS2), e é o que falta para ler o
`RDM_DEV_MAP` do dump.

## 53d. Três negativos que economizam bancada

1. **NV_DIAG_PORT_SELECT (425) não está provisionado** nesta EFS: só existem 2560–2648.
   A pista do §52f perde força para este build — a decisão de porta mora no
   `RDM_DEV_MAP`, não num item de NV nomeado.
2. **Não há `61u.key` no dump 1.1.2** em EFS nenhuma: a string aparece 3 vezes
   (`0x24cc8ac`, `0x24cc8be`, `0x26fb2e5`), todas no código do APPS, zero como nome de
   arquivo. Ou a chave é provisionada depois da imagem, ou o Pedro gravou a dele.
   Consequência para a bancada: no console com esta imagem, o `OEMFS_Test` do caminho
   interno não resolve e o **fail-open do §2 é o que roda** — é exatamente o Teste 6.
3. `NV_HS_USB_DIAG_ON_LEGACY_USB_PORT` não está no `nvitems.xml` do RevSkills 2.04; é
   string de log do `hsu_conf_sel_nv.c` e não dá para citá-la como item sem o header.

## 53e. Tentativas de tirar o payload do dump — e por que falharam

Antes de mandar isso para a bancada, três tentativas de ler o conteúdo do `RDM_DEV_MAP`
direto do dump, todas negativas (registro para não repetir):

1. **Registros de dados inline.** O EFS2 guarda item pequeno no próprio registro:
   `nome + 'n' + ff 01 + conteúdo` — é assim que `/nvm/num/1014`, `/1014_1` etc. aparecem
   no dump. O `RDM_DEV_MAP` só tem registros `nome + 'i'` (30 ocorrências, todas dirent);
   **nenhum** registro `n`. Logo, o conteúdo dele não é inline: é grande demais e usa
   cadeia de páginas.
2. **Blocos de 512 B que pareçam mapa** (cabeça com valores < 24, cauda zerada): dois
   candidatos isolados, nenhum repetido nas gerações — não é o mapa.
3. **Inode 0x4d a 512 B de alinhamento**: zero blocos. O `ref` do dirent é número de
   inode, não página — confirmado pelo fato de ser sempre 0x4d nas 30 gerações.

O que falta é o journal do EFS2 (A5b) ou a captura com a porta aberta (Teste 7 do
`docs/dia_do_console.md`). Para o Teste 7 já existe `tools/rdm_map_probe.py`, que lê a
captura, tenta os layouts plausíveis (u8/u16/u32 por serviço, pares service→device) e
traduz cada valor pelo nome da tabela de 24 devices.

4. **O conteúdo são ids, não nomes.** Varrendo toda a partição do modem por `USB SER1`,
   `NULL DEV`, `UART1`, `APPS uP DATA`: zero ocorrências. O arquivo não guarda a tabela de
   nomes (ela fica só na AMSS, `0x143b…`/`0x17567744`); guarda ids numéricos.
5. **Tamanho provável.** A tabela espelhada em RAM (`0x17765958`, lida por
   `0x16e07188`+ com `lsls r0,r0,#4`) tem passo de **16 bytes** × 24 slots = **0x180
   (384 B)**. Se o arquivo for essa tabela serializada, o teste 7 deve capturar ~384 B;
   capturas muito menores (24/48 B) indicam u8/u16 por serviço, sem os campos extras.

## 53f. EFS2 do modem: o superbloco, e o plano do A5b

Primeiros bytes da partição `EFS2` (0x1780000), em claro:

```
+0x000  b6 81 01 00   u32 0x000181B6   (contagem/crc; não é tamanho: 98742 B)
+0x004  00 00 00 00
+0x008  80 00 00 00   0x80            (bloco/página?)
+0x010  01 00 00 00 01 00 00 00
+0x018  80 3d d5 12 (x2)               (carimbo de sequência?)
+0x040  ce 00 00 00                   (nº de inodes/páginas?) + run de 0xFFFFFFFF
+0x080  <segunda cópia do slot, 0xD0 no +0xC0>
```

Duas cópias espaçadas de 0x80 = A/B de superbloco. A `EFS2APPS` (0x3220000), ao contrário,
começa com **entropia alta** — não é o mesmo layout; não assumir simetria entre os dois
volumes. (Os dirents do APPS aparecem em claro mais adiante, o que também mostra que
"criptografia" não é a explicação para o começo aleatório.)

Estado do A5b, depois de três abordagens:

1. **Busca por estrutura do mapa (384 B = 24 × 16)** em páginas de 2 KB: 908 candidatas,
   todas páginas livres (zeros) ou cadeias 13,14,15,16,17. Não distingue.
2. **Inode 0x4d perto de tamanho 24/384/512**, alinhado ou não: zero pares.
3. **Records inline**: o EFS2 usa `nome + 'n' + ff 01 + conteúdo` para valores pequenos
   (confirmado em `/nvm/num/1014`, `/1014_1`); `RDM_DEV_MAP` só tem `'i'` (dirent).

Plano mínimo para fechar A5b (não tentado ainda, ~1 dia):

1. Achar a **tabela de inodes**: o diretório-raiz (inode 0x40) tem dados na página 1
   (os dirents de 0x800–0xFFF). Procurar o registro do inode 0x40 que aponta para a
   página 1 dá a forma do inode (campos + lista de páginas).
2. Com a forma, resolver o inode 0x4d (`RDM_DEV_MAP`) e listar as páginas do arquivo.
3. Se a lista estiver numa geração antiga (o caso do `tectoy.ttf` no `nand.py`), reproduzir
   o journal só para essa lista — não o sistema inteiro.
4. Se falhar: Teste 7 com console (captura antes/depois) resolve o formato em 10 minutos.

O que **não** vale repetir: procurar o conteúdo por heurística de bytes; procurar o inode
por (0x4d, tamanho); assumir que o arquivo guarda nomes de device.

## 53g. O EFS2 do modem, decodificado até onde deu — e o que isso diz do mapa

Três primitivas, todas lidas do dump:

**1. Registro de diretório/arquivo** (7 bytes de cabeçalho + nome + marcador):

```
<u8 reclen> <u8 tipo> <u16 x> <u16 pai> <u8 0> <nome> <'i'|'n'>
reclen = len(nome) + 5      tipo 5 = entrada, 7 = entrada com dados
'i' → <u32 ref>            (dirent: ref = inode)
'n' → \xff\x01 <conteúdo>  (dados inline)
```

**2. Dados inline**: no modem, só existem para `/nvm/num/*` e `CGPS_PE` — 1395 registros,
pais 0x48 (num) e 0x4E (CGPS_PE). Os itens aparecem como `4791n ff 01 31 31 31 31...`
(content 8 bytes), `4259n ff 01 03 00 00 00` (4 bytes). É a prova de que arquivo pequeno
não usa página.

**3. Registro de inode (journal)**: magia **0xA7B93EA0**, tipo 6:

```
+0x00 a0 3e b9 a7     magia
+0x04 06 00 00 00     tipo 6
+0x08 ff ff ff ff
+0x0C <u32 tamanho>   ex.: 0xC2A, 0xE31, 0xE38, 0xE3C (cresce)
+0x10 <u32 inode>     ex.: 0x40 (modem) / 0x60 (APPS) = inode da RAIZ do volume
+0x14 <u32 flags>     ex.: 0
+0x18 <u32 0> + 0x1C.. run de 0xFFFFFFFF
```

Há **35** no volume do modem e **todos carregam o inode da raiz** (0x40), com tamanho
crescente (0xC2A → 0xE3C = 3644 B): é o journal das atualizações do diretório-raiz. No
`EFS2APPS` são 1363, e **todos** carregam 0x60 — que é o inode da raiz do APPS na mesma
árvore (`/	inode=0x60`). Ou seja: este journal registra **diretório**, não arquivo.

Teste que fecha a leitura: o `tectoy.ttf` tem inode `0x180FC` (dirent em `0x134092C`), e
**não existe** registro com esse valor — nenhum dos 1363 tem inode de arquivo. Arquivo
grande não aparece neste journal; a lista de páginas dele mora em outro lugar.

**Consequência para o `RDM_DEV_MAP`** — e a leitura honesta é mais estreita do que a
primeira versão desta seção dizia:

- o dirent dele existe: **30 dirents, em 30 páginas de 2 KB distintas**;
- **não existe registro `n`** com esse nome → não é dado inline (e arquivo da raiz nunca
  é: os 1395 registros inline do volume são todos de `/nvm/num` e `CGPS_PE`);
- a ausência de "registro de inode 0x4D" **não prova nada**: este journal só registra
  diretório — a `tectoy.ttf` (inode 0x180FC) também não tem registro nenhum, e existe.

**Retratação:** a primeira versão desta seção concluiu "o arquivo está vazio". O passo
acima invalida a conclusão: ausência de registro de inode não é ausência de conteúdo.
O que se pode afirmar é só isto — **o conteúdo do mapa não está localizado no dump**.
Segue em aberto se ele está vazio (criar do zero) ou se tem 384 B que não sabemos achar
(sobrescrever); as duas hipóteses pedem a captura do Teste 7.

A pergunta operacional continua **"quem pode gravar na EFS do modem"** — a única escrita
conhecida (`+LCTUSBLOCK`, §47a) é no volume `mcp` do APPS.

O que continua não resolvido: a lista de páginas de um arquivo grande (nenhum registro de
inode com páginas apareceu neste volume; para isso o alvo é o `EFS2APPS`, onde a
`tectoy.ttf` tem lista conhecida e serve de caso-ouro).

## 54. Tarefas REX: quem é dono de cada TCB (topologia por módulo)

O binário não tem símbolos, mas os asserts dão a primeira aresta real da topologia:
todo `ASSERT(rex_self() == &X_tcb)` vira um **registro de 20 bytes** que carrega também o
**arquivo-fonte** que o disparou. Formato medido (APPS e AMSS):

```
+0x00 u32 token = file_id << 16 | linha      (ex.: 0x1388065B -> linha 1627)
+0x04 u32 0x10                                (tipo: registro de assert)
+0x08 u32 string "Assertion rex_self() == &ds_tcb failed"
+0x0C u32 file   "dstask.c"
+0x10 u32 1
passo 0x14
```

Achado por `tools/rex_topology.py`: localiza a string, acha o ponteiro LE32 para ela, e o
registro começa 8 bytes antes. Resultado (ambos os processadores):

| TCB | módulo que o afirma (APPS) | módulo (AMSS) |
|---|---|---|
| `diag_tcb` | `diagbuf.c`, `diagpkt.c` | `diagbuf.c`, `diagpkt.c` |
| `ds_tcb` | `dstask.c`, `ds_qmi_svc.c` | — |
| `ps_tcb` | `ps_utils.c`, `ps_arp.c`, `ps_ip6_sm.c`, `ps_lan_llci.c`, `lan_llc_1x.c` | `ps_utils.c`, `ps_arp.c`, `ps_lan_llci.c` |
| `ftm_tcb` | — | `ftm_task.c` (linha 449) |
| `qvp_app_tcb` | `qvpapp_task.cpp` | — |
| `wlan_cp_tcb` | `wlan_cp_task.c` | — |
| `wlan_trp_tcb` | `wlan_trp.c` | — |
| `wlan_sec_tcb` | `lan_llc_1x.c` | — |

Leituras:

1. **`diag_tcb` é a tarefa do DIAG em si** — `diagpkt.c` (pacote/frame QCDM) e `diagbuf.c`
   (buffer de saída). Ela existe nos **dois** processadores, com o mesmo dono. Ou seja: o
   "DIAG" que a chave abre não é um serviço do APPS chamando o modem — são duas tarefas,
   uma por processador, e a chave decide o mapeamento de porta da que está no APPS (§48).
2. `ftm_tcb` só no AMSS, dono `ftm_task.c` = **Factory Test Mode** como tarefa própria do
   modem. É o par natural do EMApplet do lado APPS (§13).
3. O que ainda **não** saiu: o **endereço do objeto TCB**. O assert é encadeado por uma
   tabela de índices (`0x1035fd30` no APPS aponta para os registros), então o literal do
   TCB não fica ao lado da string. Caminho para fechar: achar o site de chamada do assert
   (referência ao registro via tabela) e ler o `cmp r0, rX` que o antecede — é lá que está
   `&X_tcb`.
4. Falso positivo tratado: alguns candidatos vêm com `kind != 0x10` (meio de estrutura);
   o tool marca e não conta como dono.

## 55. S2 — o `EMApplet_Memcpy` escreve em três destinos fixos, não em caminho livre

Resposta negativa, e ela fecha a esperança de "copiar a chave pela UI": o destino **não
vem de campo**. `fn~0x1035ac54` (arquivo `..\..\apps\EMApplet\EMApplet.c`, linhas
`0x1C05`–`0x1C12`) faz, em ordem:

```
fs:/mcp/mif   -> 1035aa40 (DeleteFullFolder)  -> log "DeleteFullFolder /mif return nErr=%d"
fs:/mcp/mod   -> 1035aa40 (DeleteFullFolder)  -> log "DeleteFullFolder /mod return nErr=%d"
fs:/mcp/mif   -> 1035a958 (CreateDirectory)   -> log "CreateDirectory /mif return nErr=%d"
fs:/mcp/mod   -> 1035a958 (CreateDirectory)   -> log "CreateDirectory /mod return nErr=%d"
fs:/mcp/lctsys/sdautocopy.log  -> 10355c12 (logger)
fs:/card0/mod -> 1035a4fa (cópia)             -> log "CopyBrewAppletsIntoModEnand finish"
fs:/lctsys    -> (variante de sistema)        -> log "CopyBrewSystemIntoEnand finish"
```

Ou seja: fonte fixa `fs:/card0/mod`, destino fixo `/mif`, `/mod` (e `/lctsys` para a cópia
de sistema). As flags `[obj+0x31*32+0x18]`/`[+0x19]` são checkboxes de *quais* cópias
rodar, não o caminho. Consequências:

1. **Não existe** "Memory Copy com caminho arbitrário" → não dá para plantar `/61u.key` na
   raiz da EFS por essa via.
2. O que **existe** é instalação de conteúdo arbitrário do SD dentro de `/mod` (apaga a
   pasta inteira antes), sem uma única checagem de assinatura no fluxo — confirmado de novo
   aqui, não só no §13. Isso vale como *instalação*, e só vira execução se o loader
   (AEE) não verificar assinatura do `.mod` — pergunta em aberto, e agora é a única.
3. Efeito colateral perigoso: a cópia **apaga** `/mod` e `/mif` antes. Não é um teste para
   console que se queira preservar.

## 56. S1 — a leitura das duas chaves é size-aware; não há overflow no gate

`fn~0x108d06ee` é o leitor que o gate chama para cada cópia:

```
sub sp,#0x50 ; memset(sp,0,0x4c)
blx 0x10983524 (x2)                 ; obtém a fábrica de FILEMGR
ldr r3,[r0,#8] ; blx r3             ; abre com flags 0x01001003 (mesmo literal do §13)
ldr r3,[r1,#0xc] ; blx r3 (r2=sp)   ; GetFileSize -> tamanho em [sp+8]
ldr r0,[sp,#8] ; adds r0,#1 ; blx 0x109832c0   ; malloc(tamanho + 1)
memset(buf, 0, tamanho+1) ; read(handle, buf, tamanho)
```

O buffer é **alocado com o tamanho do arquivo** (mais o NUL), nunca um buffer fixo, e o
retorno do malloc é testado. Portanto:

- **não existe** overflow por `61u.key` gigante — a hipótese morre aqui, com instrução;
- pior caso é falha de alocação (tratada) ou consumo de memória por arquivo enorme;
- o `strcmp` seguinte (`0x109834c8`) recebe dois buffers NUL-terminados por construção
  (memset de `size+1`), então nem string sem terminador vira leitura fora do buffer.

Isso **rebaixa** a rota "bug no parser da chave": o caminho do gate é dos mais limpos do
binário. O gate em si (`0x108d081c`) é só: Test(interno) → fail-open se não resolve →
Test(cartão) → fechado se não resolve → lê as duas → `strcmp` → `assign(0,6)` ou `(0,0)`.

## 57. S3 — espaço por segmento: modelo forte, prova ainda indireta

O que está medido: a contagem de syscalls L4e por imagem mostra **todos** os dez números
usados, em ambos os processadores (`ipc` 972/1325, `schedule` 246/27, `space_control`
57/36, `map_control` 45/42 …). Ou seja: os dois segmentos manipulam espaços de verdade,
não é um kernel decorativo.

O que **não** está provado: que as tarefas REX de um mesmo segmento compartilham um único
espaço. A evidência a favor é de API, não de instrução: `rex_def_task(tcb, stack, tamanho,
pri, func, arg)` não recebe espaço, e o `rex.h` não tem noção de espaço — o isolamento
aparece um nível acima (Iguana cria os espaços no boot, segundo o `zeebo-lle`). Fechar
isso exige os **endereços dos TCBs** (§54, pendente) para comparar os ranges de stack e ver
se caem todos no mesmo par VA→PA.

Até lá, tratar como modelo, não fato: "um bug em qualquer tarefa do APPS = APPS inteiro"
é provável, não medido.

## 58. A assinatura de código do BREW existe, e tem uma camada de policy por classe

Procurando a resposta para "o loader verifica o `.mod`?", o mapa que saiu (tudo string de
`Assertion`/log com endereço, então é estrutura [S], não instrução):

| módulo | evidência | o que é |
|---|---|---|
| `src\CodeSigVerify.c` | `0x101e9ce4` (2874), `0x101e9d0c` (2909), `0x101f43a4` (909), `0x105ce400`–`0x105ce454` (2777–2780), `0x107b44ec` (852), `0x107b4504` (869) | verificador de assinatura de código |
| `src\BREWSigVerify.c` | `0x103e44d0` (626), `0x1041bdf4` (795), `0x1041be0c` (812) | camada BREW sobre o verificador |
| `src\CodeSigPolicy.c` | `0x107a7efc` (596), `0x107a7f90` (198) | **política** (quem precisa de assinatura) |
| mensagem | `Sig failed (%d), unloading %s` `0x101e92c4` | falha **descarrega** o módulo |
| mensagem | `Application digital signature failure.  (%d)` `0x104b873c` | texto de UI do erro |
| mensagem | `%s has been recalled and removed from your phone.` `0x104b8769` | lista de revogação ativa |

Ou seja: não é um `if` solto — é uma pilha de três módulos, com revogação ("recalled") e
texto de erro próprio. Qualquer rota de "instalar `.mod` sem assinatura" tem que passar por
ela.

**O achado colateral, e provavelmente o mais útil**: junto dos asserts do
`CodeSigPolicy.c` há um conjunto de caminhos e mensagens de *override* de módulo:

```
fs:/~/                                  fs:/card0/
fs:/~0x0103809c/                        fs:/~0x0103809d/
"error %d in IModMgr_Override for class: %d"
"error %d in IModMgr_OverrideClass for class: %d"
```

Os dois caminhos `fs:/~0x0103809c/` e `fs:/~0x0103809d/` são **derivados do class ID**
(0x0103809C e 0x0103809D são classes BREW do próprio sistema). Isso é o mecanismo de
**override de classe**: o gerenciador de módulos pode carregar um módulo diferente para uma
classe, a partir de um diretório por classe — e a policy é justamente o que decide se esse
override precisa de assinatura.

O construtor do caminho é `fn~0x107a6864`, e ele escolhe pelo argumento:

```
0x107a6f0c  cmp r7,#0x41          ; 0x41 = 'A'
0x107a6f0e  bne 0x107a6f14
0x107a6f10  adr r4,"fs:/~/"       ; modo 'A' -> raiz de override genérica
...
0x107a6f20  adr r4,"fs:/~0x0103809c/"   ; senão -> diretório por class id
```

Três consequências:

1. A pergunta "assinatura é verificada em `/mod`?" agora tem endereço: é o caminho
   `AEECShell` → `IModMgr_Override*` → `BREWSigVerify`/`CodeSigPolicy`.
2. O override por classe é uma superfície que não estava no mapa do projeto: se a policy
   isenta override local (é plausível: override é mecanismo de patch de fábrica), então
   existe um jeito **legítimo** de trocar o código de uma classe do sistema — sem exploitar
   memória.
3. Isso também explica por que o EMApplet copia para `/mod` sem assinatura: copiar não é
   carregar. A verificação seria no *load*, não na cópia — coerente com tudo o que já se
   sabia, agora com os nomes dos módulos.

O que **falta** para fechar (não feito nesta rodada): ler o `CodeSigPolicy` e ver quais
condições levam a "não exigir assinatura" (listas de classe, flag de serviço digital,
presença de arquivo de policy), e confirmar quem chama `BREWSigVerify` no load de um módulo
de `/mod`. É a diferença entre "instalar não roda" e "instalar roda".

## 59. O ponto de decisão da assinatura: dois padrões de atributo pulam a falha

Continuação da caça (pedido: "tente tudo"). O bloco `0x101e9xxx` é o **verificador**
(`CodeSigVerify.c`), e dentro dele está a decisão:

```
0x101e95f4  fn~ (r0 = lista de módulos, r1 = contexto)
   ...      percorre [lista+0x44] entradas de 0x18 B em [lista+0x48],
            casa por class id (0x101da810) e guarda entry[0x14] em [0xB8+ctx]
   ...      chama o carregador por PLT: 0x101dc39c / 0x101dc3a4
0x101e9700  ldr r0,[sp] ; ands r0,r1
0x101e9704  movs r1,#3  ; lsls r1,#0xe   -> r1 = 0x0000C000
0x101e9708  cmp  r0,r1
0x101e970a  beq  0x101e971c             ; (atrib & 0xC000) == 0xC000  -> ACEITA
0x101e970c  movs r1,#0xf ; lsls r1,#0xc  -> r1 = 0x0000F000
0x101e9712  ands r0,r1
0x101e9714  movs r1,#7  ; lsls r1,#0xd   -> r1 = 0x0000E000
0x101e9718  cmp  r0,r1
0x101e971a  bne  0x101e9724             ; != 0xE000 -> cai na falha
0x101e971c  movs r0,#1 ; strb r0,[0xB5+ctx]   ; marca "ok" e PULA a falha
0x101e9722  b    0x101e9792
0x101e9724  ...  bl 0x101e924c  ("Sig failed (%d), unloading %s")
```

Leitura: o verificador não é binário — ele aceita **dois padrões do campo de atributos**
(`0xC000` e `0xE000`, ou seja bits 15-14 e 15-13) sem passar pelo caminho de falha, marcando
um byte de estado em `[0xB5+ctx]`. Qualquer outro padrão cai em
`fn~0x101e924c` → "Sig failed (%d), unloading %s" → módulo descarregado.

Isso é exatamente o tipo de decisão que a rota "instalar `.mod` sem assinatura" precisaria
atravessar: se esses bits vierem do **header do `.mod`** (e não de uma tabela assinada), um
módulo pode se declarar de uma categoria aceita. É a hipótese mais forte do projeto até
agora — e a mais perigosa de afirmar sem prova.

Estado honesto (o que NÃO está provado):

- não está provado que este bloco seja o caminho de load de módulo de `/mod` (ele processa
  uma lista de módulos com class id; pode ser a lista de boot do sistema);
- não está provado que `[sp]` nesse ponto seja o atributo vindo do header do arquivo;
- não está provado que o crypto (RSA/hash) não aconteça antes, em `fn~0x101e924c` ou nos
  PLTs `0x101dc39c`/`0x101dc3a4`.

Próximo passo curto e decisivo: ler `fn~0x101e924c` (o reporter) e o PLT `0x101dc39c`, e
ver se ali há verificação criptográfica; e achar quem preenche `[sp]` antes de `0x101e9700`.

### 59b. A cadeia de verificação, resolvida até o fim

Os PLTs resolvem assim (palavra imediatamente após o stub `ldr pc,[pc,#-4]`):

```
0x101dc354 -> 0x10D4E9A5   verificador (é um dos três ".sig" do §13!)
0x101dc35c -> 0x109AA431   logger (printf)
0x101dc364 -> 0x10F467D5   unload do módulo
0x101dc39c -> 0x10F465A1   abre/parseia o arquivo de assinatura
0x101dc3a4 -> 0x10D4E891   verificação propriamente dita
```

E `fn~0x101e924c` (o reporter) é:

```
[0xB6+ctx] == 1 ? -> sai (já tratado)
bl PLT 0x101dc354   ; verifica
se retorno == 0 -> sucesso: [r5+0x24] & 2 -> marca [0x4C+r4]=1 e chama 0x101ea90c
se retorno != 0 -> "Sig failed (%d), unloading %s" ; PLT 0x101dc364 (unload)
```

O verificador `0x10D4E9A4` (Thumb) faz, na ordem:

```
copia a string ".sig" (0x10C54F2C, 24 B) para o stack
0x10d438d4(module+0xe8)            ; resolve base/caminho do módulo
0x10f465a0(module, module->8, ..., ".sig", ...)   ; abre o .sig AO LADO do módulo
0x10d4e890(...)                    ; verifica a assinatura contra o conteúdo
```

Se o `.sig` **não** abre, o fluxo vai para `0x10d4ea1c`, que consulta outra coisa
(`src\CoService.c:1470`, constante `0x1020726`) e **pode** cair em `0x10d4ebb2` (falha).
Ou seja: a assinatura é um arquivo **separado**, `nome.sig`, ao lado do `.mod` — não um
bloco dentro do `.mod`.

Isso reorganiza a hipótese de bypass em duas, e as duas são testáveis:

1. **Atributo** (`0xC000`/`0xE000`): o caminho curto que pula a verificação inteira. Depende
   de o campo vir do header do arquivo (não provado).
2. **`.sig` forjado/ausente**: se a ausência do `.sig` for tratada como "não assinado,
   permitido" em alguma categoria, basta não fornecer o arquivo — não precisa de chave
   nenhuma, só de saber qual categoria o loader aceita. O caminho `CoService.c:1470` é onde
   essa decisão mora.

Ambas continuam **hipótese** até alguém rodar um `.mod` no console (ou o LLE bootar).

### 59c. Os três cortes: um corrigido, dois ainda abertos

**(a) De onde vem o campo de atributos.** Não vem de um `ldr` do header. A chamada que
antecede a decisão passa os parâmetros **na pilha**, e o slot que depois é testado é o
primeiro argumento dessa chamada:

```
0x101e9648  ldr r0,[r5,#0x44]      ; contagem
0x101e964a  mov r3, sp
0x101e964c  stm r3!, {r0, r1, r2}  ; [sp]=cnt, [sp+4]=ctx+0xD0, [sp+8]=ctx+0xE8
0x101e964e  adds r2, #0x14
0x101e9652  ldr r1, [r5, #0x60]
0x101e9654  ldr r3, [r5, #0x48]
0x101e9656  blx 0x101dc3a4         ; -> 0x10D4E890 (verificador)
...
0x101e9700  ldr r0,[sp]            ; <- slot que a chamada pode escrever
```

Leitura corrigida: o padrão `0xC000`/`0xE000` é **out-param do verificador** (o tipo que o
arquivo de assinatura declara / o resultado da verificação), não um campo qualquer lido do
`.mod`. A hipótese "pôr os bits no header do `.mod`" **cai** — o que se controla é o
`.sig`, ou o que o verificador reporte sobre ele.

**(b) O caminho "sem `.sig`"** (`0x10D4EA1C`) chama `0x10D438A4(obj, 0x1020726, &out)` e
pode terminar em `0x10D4EBB2` (falha). `0x1020726` **não é ponteiro de string** (não resolve
para texto) — é um id/constante de propriedade, então essa decisão é do serviço (`CoService.c:1470`),
não uma tabela de strings. Continua aberta.

**(c) O algoritmo** em `0x10D4E890` não é hash inline: começa com dois getters por id
(`0x10D438A4` com `0x1020717`), uma chamada de vtable `[r0+0x28]`, e inicializa um contexto
de 0x20 bytes em `0x10BAD870` (memset 0x20 + campos). O crypto está **delegado**; dizer
"é RSA/SHA" seria chute. Aberto.

Consequência prática: a pergunta deixou de ser "o header tem um bit mágico?" e passou a ser
"**o que o parser do `.sig` aceita declarar**". Isso é mais estreito — e, para um teste de
bancada, mais fácil de materializar (um `.sig` mínimo com o tipo certo), mas não é resposta
fechada.

## 60. A rota `.mod` está fechada — corroborada pelo próprio Z2Shell

O repositório tem uma cópia do Z2Shell (`external/upstream/Z2Shell`) com amostras reais, e
ela fecha a pergunta que eu estava perseguindo:

```
tectoy.mod   "BREW" +0x0C = 1     tectoy.sig 2712 B ("Zeebo, Inc." em +0x20)
payload.mod  "BREW" +0x0C = 2     (sem .sig)
```

E, no `poc/TESTE_HARDWARE.md` e no `ANALISE_Z2SHELL.md`, a rota homebrew clássica exige
**JTAG**, com o endereço do patch por versão:

```
1.1.0: mww phys 0x10d43c0c 0xe07d2500
1.1.1: mww phys 0x109943d4 0xe07d2500
1.1.2: mww phys 0x10d4ea1c 0xe07d2500      <-- EXATAMENTE o endereço do §59b
```

`0xe07d2500` **não** é um `MOV r0,#0` (eu errei esse decode primeiro): gravado no endereço
`0x10d4ea1c` ele é lido em **Thumb** como dois meios-words, `00 25` + `7d e0`:

```
0x10d4ea1c  movs r5, #0        ; status = 0  (sucesso)
0x10d4ea1e  b    0x10d4eb1c    ; pula para o epílogo de sucesso
```

No verificador o registrador de status é o **r5** (`adds r5, r0` em toda a função), então o
patch força "sucesso" e desvia do caminho de erro. Hoje, nesse mesmo endereço, está
`mov r8,r8` (nop) seguido de `add r2,sp,#0x38` — o começo do ramo de erro (o que eu li no
§59b como `0x10D4EA1C`). Depois do patch, `ANALISE_Z2SHELL.md` §197 registra: "o carregador
aceita `.sig` qualquer".

Duas conclusões, ambas verificadas de forma independente:

1. **A verificação é real e é obrigatória.** Não existe caminho de `.mod` sem assinatura
   sem um patch de código em RAM; e o patch não persiste (repete a cada boot).
2. **A rota do EMApplet não é entrada, é saída.** Copiar `.mod` para `/mod` funciona, mas o
   load só ocorre se a assinatura for válida — ou se alguém já tiver escrito na RAM do
   verificador. Isso exige o que o projeto ainda não tem: uma primitiva de execução.

O que sobra, e agora está nítido: **dado, não código**. O shell assinado (`tectoy.mod`) lê do
EFS, no boot, arquivos que o EMApplet copia do SD sem checagem nenhuma — `.qxm`, `.qxm` de
animação, `.qxt`, `.ttf`, `.bmp`, `.mif`. Um bug em qualquer um desses parsers dá execução
**antes** de qualquer verificação de assinatura, dentro de um processo já assinado. É a
Fase 3 do Z2Shell (`poc/qxm_exploit.qxm`) e é o que o trilho BadSDCard deste projeto já
vinha montando por outro ângulo.

Cadeia final, com o que está medido e o que falta:

```
SD /mod/274755/stage_top_model.qxm corrompido      [SD -> EFS: livre, medido §55]
  -> EMApplet Memory Copy copia para fs:/mcp/mod   [medido §55]
  -> boot: tectoy.mod (assinado, já carregado) parseia o .qxm  [Z2Shell Fase 3]
  -> bug de parser => execução no APPS             [NÃO PROVADO - é o alvo]
  -> patch 0x10d4ea1c em RAM (MOV r0,#0)           [medido, upstream]
  -> instalar/rodar .mod próprio                   [medido, upstream]
  -> RDEVMAP assign(0,6) => DIAG aberto            [medido, gate §56]
```

O elo que falta é **um único bug de parser**. Tudo o mais na cadeia já está demonstrado — por
mim aqui (SD→EFS, gate, RDEVMAP) ou pelo upstream (patch e execução).

## 61. O bug de parser: contagem do `.qxm` sem limite → overflow de heap

Fonte: decompilação do `tectoy.mod` em `~/projects/zeebo-betterzwheel/out/tectoy_decomp.c`
(Ghidra, base 0x10000; **vaddr − 0x10000 = offset no arquivo**). Funções confirmadas pela
`docs/function-map.md`.

Cadeia de chamada do carregador de modelo (tipo 1 = `.qxm`):

```
FUN_0005b824  (dispatcher: 1 = modelo, 2 = animação, 0 = "já em memória")
  -> FUN_0005bef4   (QXResourceMgr.c, "load model")
     -> FUN_0005c1ec  lê o arquivo: abre, size >= 0xc, lê 0xc, confere magic
                      (FUN_000549d4), aloca e lê o resto  -> blob
     -> FUN_0005b248  objeto de modelo (0x2c B), guarda blob
     -> FUN_00058658  parse do blob (QXModelSerialize.c)
```

O parse é **in-place**: o próprio blob é a estrutura, e o parser troca "offsets" por
ponteiros andando um cursor (`FUN_0004b45c`, `FUN_0004b750`, `FUN_0004ba68`). O trecho
decisivo, em `FUN_00058658`:

```c
uVar1 = *(ushort *)(iStack_28 + 4);        /* COUNT vem do arquivo (blob+4)  */
if (uVar1 != 0) {
  ...
  *(uint *)(iStack_28 + 0xc) = uStack_24;  /* array de ponteiros = cursor    */
  uStack_24 = (uint)uVar1 * 4 + uStack_24; /* avança count*4                 */
}
...
do {
  ...
  *(uint *)(*(int *)(iVar4 + 0xc) + uVar6 * 4) = uVar5;   /* ESCRITA        */
  uVar6 = uVar6 + 1;
  uVar5 = uVar5 + 0x44;
} while (uVar6 < *(ushort *)(iVar4 + 4));                  /* count do arquivo */
```

Três fatos medidos no decomp:

1. **O buffer é alocado com o tamanho declarado do arquivo** (`FUN_0005c1ec`:
   `iVar6 = size - *(int*)hdr - 0xc`, `alloc(iVar6)`, `read(iVar6)`).
2. **O parser nunca recebe o fim do buffer.** `FUN_00058658` só leva `&cursor`, e **não
   localizei** comparação entre o cursor e o limite da alocação em nenhum dos cinco pontos
   da cadeia (a ausência, aqui, não prova ausência — é o mesmo cuidado do §53g).
3. **A contagem que controla a escrita é `ushort` lida do próprio arquivo** (`blob+4`), e o
   laço escreve `count` ponteiros de 4 bytes no array cuja base é o **cursor depois da
   caminhada de hierarquia** — não `blob+0x34`: `FUN_0004b45c` deixa o cursor em `blob+0x34`
   e `FUN_0004b750` soma `hierarchy_count * 0x9c` (mais `meta_count * 0x10`, se houver), então
   no arquivo de fábrica (`h = 4`) a base real é `blob + 0x2A4`. O ponteiro fica em
   `blob+0x0C`.

Logo, um `.qxm` curto com `count` grande faz o laço escrever **além do fim do heap**: são
`count * 4` bytes de ponteiros `blob+offset` (valores crescentes, alinhados a 4) a partir da
base do array de materiais — o cursor após a hierarquia (`blob+0x2A4` no arquivo de fábrica;
o campo `blob+0x0C` guarda esse ponteiro). O tamanho do excesso é escolhido pelo `count` do
arquivo — de poucos bytes até ~256 KB (o campo é `ushort`, máximo 0xFFFF).

Analogamente, `FUN_0004b750` multiplica contagens (`hierarchy count * 0x9c`,
`meta count * 0x10`) para avançar o cursor, com inteiro de 32 bits e sem teto — o mesmo
defeito de classe, e um `count` grande basta para tirar o cursor do buffer.

O que isso **não** prova, e é o próximo passo: qual porção do heap fica adjacente (o alvo do
overflow) e se o padrão "ponteiros crescentes" pode virar algo melhor que um crash — num
paradigma in-place, o adversário que controla `count` controla o *tamanho* do estouro, não
os bytes. Se o heap tiver um objeto cujo primeiro campo seja usado como ponteiro chamado,
`blob+off` já é um valor válido e leva a fluxo de execução dentro do blob — **é aí que a
hipótese precisa ser testada**.

Superfície de exploração, sem console: o arquivo entra por SD, o EMApplet copia para
`fs:/mcp/mod/274755/` (§55), e o shell **assinado** o parseia no boot. Não depende de
assinatura, de DIAG, nem de JTAG.

Ferramenta: `tools/disx.py` agora aceita imagem crua (sem ELF) — sem isso, `tectoy.mod` não
tinha como ser lido por ele (offset = endereço).

## 62. Bancada zeebx 0.6.0: o campo é consumido, o estouro não é observável

Primeira rodada real, `zeebx-headless 0.6.0` (o `zeebx` do `~/.local/bin` é 0.3.3, não
serve), pacote Z-Wheel Brazil, vídeo `none`, dump PNG, 40–45 s por variante. Passos em
`docs/qxm_poc.md`. Contagem de quadros distintos **exaustiva** (hash de todos os quadros):

| variante | alteração | quadros | distintos | estabiliza no quadro | fim |
|---|---|---|---|---|---|
| base | — | 1674 | 145 | 1673 (não estabiliza) | carrossel 3D animado ("Doom RPG (patched)") |
| pocA | `count` (arq. `0x7C`) = 0x2000 | 2486 | 4 | 470 | tela branca estática |
| pocB | `count` = 0xFFFF | 1929 | 3 | 469 | tela branca estática |
| pocC | magic `XXXX` | 1923 | 3 | 461 | tela branca estática |

Retificação: a primeira versão desta tabela trazia "15" e "3", tirados por **amostragem** de
quadros (`fs[::n//60]`) e apresentados como exatos. A contagem acima é exaustiva; os valores
antigos estavam subestimados. A conclusão não muda, mas o dado era impreciso — e um dado
impreciso num documento que se quer verificável é pior que a ausência do dado.

Correção de layout, medida: o blob **não** começa em `0x18`; começa em `0x0C + hdr[0]`
(`hdr[0] = 0x6C` no arquivo de fábrica) = **`0x78`**. Contagem de materiais em `0x7C`,
hierarquia em `0x80`, ambas `4` de fábrica.

Leitura honesta: o campo é consumido (mudar só ele muda o comportamento), mas o emulador
**não distingue** estouro de erro limpo — pocA, pocB e o controle de magic inválido terminam
no mesmo quadro, sem crash (o heap do HLE é grande e contíguo). Portanto "tela branca" não é
prova do overflow, e não serve como corroboração do `TESTE_HARDWARE.md` do Z2Shell.

### Por que isso é o "King Kong" do Zeebo

A analogia é exata no que importa: o alvo não é a chave nem o gate — é **parser de mídia
dentro de um binário já assinado e já rodando**. Nada de assinatura, DIAG ou JTAG para
entrar; o dado entra por SD e o shell o consome no boot. É a mesma classe do save do King
Kong no 360: o exploit mora no *conteúdo*, não no código.

A diferença que decide o próximo passo: lá o ataque era ao parser de save; aqui o alvo é a
**cadeia de asset 3D** (modelo/hierarquia/material), que o renderer consome depois de
parseada — e as estruturas parseadas vivem **dentro do blob do atacante**. Isso é o ponto
"GPU/3D" da analogia: o renderer despacha por ponteiros de objeto (`IModel`, `ITransform`,
`IMEffect` — vtables em `FUN_00050954`, 25 chamadas indiretas), e as estruturas de material
(0x44 B, no blob) carregam campos que o caminho de render lê. Se algum desses campos for
usado como ponteiro de objeto, o atacante aponta para dentro do próprio arquivo — objeto
falso, vtable falsa, alvo de chamada escolhido.

Ordem de trabalhos que isso impõe:

1. **provar a escrita fora do blob** (o que o emulador não mostrou): build próprio do zeebx
   com vigilância de store no heap além do fim da alocação;
2. **ver o que fica adjacente** ao blob no alvo e no emulador (a diferença de heap é justamente
   o que o HLE esconde);
3. **achar no renderer um campo de material usado como ponteiro/vtable** — é o que transforma
   "escrita de tamanho controlado" em "objeto falso chamado".

Superfícies de configuração que apareceram no caminho (todas candidatas, nenhuma testada):

```
fs:/sys/brewconfig.dat        fs:/sys/download/autoupgrade.dat
fs:/sys/download/reregister.dat   fs:/sys/priv/prefs.dat
brew/lctsys/sysconfig/cursyscfg.dat   brew/lctsys/sysconfig/oldsyscfg.dat
lctsys/imsi.dat   lctsys/61s.dat   /lctsys/flixfile.dat
LCT_PEKTest tDownloadInfo.nPolicy = %d      (0x10167104)
App LicensePolicy fail...                   (0x103e9598)
```
