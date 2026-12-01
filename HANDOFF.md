# Handoff snapshot — atualizado 2026-12-01

Living docs: `STATE.md` (autoritativo, uma página — leia primeiro),
`README.md` (descrição do repo), `PLAN.md` (phases + verdict log),
`ELI5.md` (plain-language walkthrough of `check_61u_key`),
`HARDWARE_TODO.md` (catálogo do que está bloqueado) e `docs/dia_do_console.md`
(roteiro executável de bancada). `re/notes.md` (§1–§53g) é o registro histórico.
This file is a pointer, not a copy.

**Sem console físico desde 2026-12-01.** Os testes de bancada estão bloqueados na
origem; o único pedido vivo para terceiros é `docs/pedido_captura_rdm_map.md`
(duas capturas do `RDM_DEV_MAP`, 10 min, reversível).
External material imported from Z2Shell: `external/z2shell/` (origem, hashes e
licença em `PROVENANCE.md`); auditoria em `docs/z2shell_crosscheck.md`.

## Settled (do not re-investigate without new evidence)

- Validation = `check_61u_key@0x108d081c`: resolve mcp → resolve card0 →
  read both → **strcmp(mcp, card0)** → **RDevMap RPC**. ARM11-only.
  Keygen secret factory-side only. strcmp confirmed at instruction level
  (§30c). Both files must be present.
- **"SUCCESS(0,6) → event gate" is RETIRED (§32c).** That tuple came from an
  external decompilation and was never verified. The callee is
  `rdevmap_clnt.c` (RDevMap = Qualcomm's port-mapping RPC — the same service
  the wiki's AUXSETTINGS "Port Map > Diag" path drives, §32b) and it never
  branches on `r1` locally, and `r0` is 0 on all three call paths. But `r1`
  is *not* dead: it is RDevMap RPC argument 2 (§32c corrected by §33a). So
  0 vs 6 is payload for the service, not a local gate. **Do not restate it
  as a local success code.**
- **Fail-open CONFIRMED at instruction level (§30e)**: unresolvable
  `mcp/61u.key` → resolve helper returns `0x103` → same early branch as a
  matching pair. Only "opened but NULL" and "strcmp mismatch" take the other
  path. Explains the Hospital key-removal. Note the strcmp is a *narrow*
  path (§31c): a present internal key with a nonzero resolve-status byte
  never reaches the comparison.
- **`arg2` DECODED (§40a) — §32d/§36f/§38c are CLOSED.** `check_61u_key` calls
  `rdm_assign_port(service=0, device=6)`, and device 6 is **"USB SER1"** in the
  AMSS `RDM_DEV_MAP` table (`0x17567744`, 24 entries, indexed by the getter
  `0x16E07BFA`, which rejects `>= 0x18`). The near-clone calls
  `(service=1, device=4 = "USB MDM")`. So `6` was never a status code: §37b's
  caller-dependence is two different *devices* on two *services*, and fail-open
  means "assign USB SER1 to service 0" — literally the wiki's Port Map > Diag >
  USB SER1. Full `RDM_DEV_MAP` (24 names, incl. `0 = NULL DEV`) in `re/notes.md`
  §48c — and note that the mismatch branch assigns **NULL DEV**, i.e. it actively
  closes the port. Still unknown: the service **names** (no name table found) and
  whether `assign_port` persists the map or needs the open/close cycle.
- **⛔ AMSS log records are PROVABLY dead (§38b); the log→`arg2` route is
  closed.** A complete `ldr [pc,#imm]` index of the modem image (291,233 sites,
  224,445 literal slots) yields **zero** references into the rdevmap record
  block `0xd568f8–0xd56c00`. §36c was right about AMSS and wrong only in
  generalising to APPS (where §36h found the records live). Both images are
  now settled separately — **do not retry the `Invalid cmd: %d` breadcrumbs in
  either image.** Also note `Invalid cmd: %d` (`0x143bdbb`) is shared by 8
  records across `rdevmap.c` + 7 `wms*.c`, so it could not have localised the
  switch anyway.
- **⛔ `tools/refs.py` had a real bug, now fixed (§39a).** The ARM PLT match
  `(w & 0xFFFF0000) == 0xE51FF000` never matched anything — the offset is in
  the low 12 bits, so the correct test is `(w & 0x0FFFF000) == 0x051FF000`.
  The PLT arm of the scan had been silently returning zero. **All §36g/§37a
  negatives were re-run with the fix and all still hold** (`0x107639da` → 0,
  `0x108d2c02` → 0), so those conclusions are now stronger, not weaker.
  `0x108d06ee` gained a real third reference (ARM PLT `0x112df9b0`).
- **⚠ `+LCTUSBLOCK`'s target partition is UNRESOLVED (§39b).** Do not assume
  it writes `fs:/mcp/61u.key`. The image addresses `lctsys` under three
  different roots, and `/61u.key`'s leading `/` means "root of the current
  volume" with no file backing. `OEMefs_GetNativePath` — the API that would
  settle it — appears only as a `core_ui.c` log string, not an importable
  symbol.
- **AT command names are a shared pool (§39c)** at `0x113d0900–0x113d0b80`;
  entries carry their handler inline (`+LCTUSBLOCK` → `0x10aff100`,
  `+STORENEWPIN` → `0x10afef80`). Each `dsat*.c` module registers into it.
  This proves the parser is registered unconditionally at init, but **not**
  which transport carries it — §28f stays open. Layout refined in §40b
  (`[name][pad to 8][id, flags, p1, p2, handler]`), and the same table holds
  `+LCTUSBDISABLE` → `/usb.key`.
- **↻ The SD auto-copy marker check is LIVE-BUT-UNPROVEN, not dead (§40f).**
  `0x10165CF0` (the `fs:/card0/longcheerzeebo/autocopysdcardinfotoenand.dat`
  check — *not* `0x10AD5CF0`, a paddr I got wrong in the first pass) is imported
  via the ARM PLT `0x1098355C` and called from `0x108D2BE0` inside
  `FUN_108D2BCA`, which then calls an `rdevmap_clnt.c` stub. `FUN_108D2BCA` has
  one reference: the Thumb data pointer `0x108D2BCB` at `0x108D31C4` — the same
  "reachable by reference, execution unproven" shape as §37a. The SD-marker
  hardware test is back on (test 4b).
- **`arg2` is the RDevMap *device id* (§40a) — that is why §37b saw "caller
  dependence".** The 22-site census was right that the value varies; it is not a
  status code: `check_61u_key` sends `(service=0, device=6 = "USB SER1")` and the
  near-clone `(service=1, device=4 = "USB MDM")`. Argument 1 is the **service**
  id (`r0`=0 vs 1), not a caller discriminator. §32d's "`r0` is 0 on all paths"
  stays corrected, and the census is still the worklist for the other services.
- **The RPC interface id is NOT in NAND (§37c).** `0x1036942a` loads
  `0x2a7c3000`, a relocated shared-memory pointer outside every APPS LOAD
  segment. More APPS scanning will not settle `arg2` — but the *procedure name*
  (client literals) and the AMSS `RDM_DEV_MAP` did: §40a.
- **Trigger not closed (§37a).** `check_61u_key ← 0x108d25c2 ← 0x108d2c02`.
  The top has one inbound reference of any kind: a Thumb-form data pointer at
  `0x108d4f18`, which itself has no inbound reference. Live vtable dispatch
  vs stale descriptor is unresolved — do not assume it runs.
- **⛔ The `usb.key` check is UNREACHABLE on 1.1.2 APPS (§36g).**
  `fn~0x107639da` is a real function start but has **zero** callers: no
  `bl`/`blx` in the whole text range, no ARM PLT slot, no LE32 pointer to
  `0x107639da`/`0x107639db` anywhere in the file. The same scanner finds
  `check_61u_key`'s caller correctly, so this is a real negative.
  **Do not plan a keyless `usb.key` unlock on 1.1.2.** The wiki recipe is
  1.1.1-only, and the reason it fails on 1.1.2 is most likely that the
  consuming code is no longer wired up — not that extra paths are required.
  Two earlier claims are also retracted: the check is **not** a vtable method
  (no `0x107639da` in the 32 slots at `0x11459b08`), and `/mmc1/usb.key` is
  **not** composed at runtime (two complete literals are used).
- **↻ But a *third* `usb.key` consumer is LIVE — in the AT table (§40b).**
  `0x103611EE` does `adr r0,"/usb.key"` and is referenced exactly once in the
  whole image: the Thumb pointer `0x103611EF` at `0x113D0950`, i.e. the AT entry
  **`+LCTUSBDISABLE`**. Its success path ends in `[shell+0x54](3, arg, 0x7000)`,
  the same vtable slot §2d-i calls the AUXSETTINGS enable. Open: whether
  `0x112A116A` (a varargs wrapper) opens/creates the file or only formats the
  string. This does **not** close §28f (AT transport).
- **⛔ "Log strings are a dead end" is WITHDRAWN (§36h).** The log records
  are reached by a **`ldr` from a literal pool inside the function** — an
  instruction reference, not the data pointer I searched for. `0x10c4cdd0`
  and `0x10c4cde4` are live (`lit @0x10763b00` / `@0x10763b0e`), and the
  `blx 0x105c2ef4` log emitter resolves to a real formatter at `0x1014e902`.
  Fifth instance of the same lesson (§27, §29a, §30a, §2b, §36h): **zero
  data pointers never means no code reference on this image.** §36c's
  AMSS-RAM-identical finding still stands; its "dead end in principle" does not.
- **`+LCTUSBLOCK` / `+LCTSN` are inert on this console (§36e).** The 67-byte
  LCT value buffer at `0x1434d881` is all-zero in the live dump, so the AT
  path never ran — independent support for §29d's "circular" reading.
- `61s.dat` = SIM PIN. zloader/Z-Wheel/modem-EFS/SMS-remote/presence-only/
  overflow = closed. Sibling MSM7201A radios = same SPC family.
- **Superseded**: "nothing in firmware writes `61u.key`" — `+LCTUSBLOCK`
  writes it (§28). Keygen is still factory-side; the *write* is in the image.
- JNE-crack bytes: P1 `04d1→00bf` at file `0x80c864` (§18; needs NAND write).
- Text Script = factory auto-copy (empty `.dat` trigger, DIAG-gated,
  sig-at-run-time). EMAPPLET copy flow has no sig gate.
- FAT/LFN: HCC lib + CVE-2026-6688 pattern; strcpy shape PROVEN executable
  under Unicorn (`tools/prove_overflow.py`); trigger (long name → param_2)
  open. Evil-SD generator committed UNTESTED (`tools/make_evil_sd.py`).
- Ex-dev emails archived (`docs/`): external provisioning, NV IMEI.
- Data: 10 pairs + 3 unpaired keys + 2 unpaired IMEIs. Batch falsified.
  Alphabet bias (uppercase) confirmed, cause unknown.

## Open

**All hardware- and people-blocked work is tracked in `HARDWARE_TODO.md`**
(tiers A–E, pre-registered predictions, dependency order, and what a null
result would and would not prove). The short version:

- **Tier A, no writes:** observe the boot-time DIAG port window; `usb.key`
  control (predicted no-op, §36g); `61u.key.bad` garbage-key control
  (predicts FAIL).
- **Tier B, the two that matter:** deleted-`mcp/61u.key` fail-open confirm
  (top priority — rides a path live by reference, `bl @0x108d2694`); and
  `AT+LCTUSBLOCK="AAAA"`, which resolves *both* remaining `+LCTUSBLOCK`
  blockers at once (target volume, and which port carries the parser).
- **Tier C/D:** JNE-crack (`04d1→00bf` at NAND `0x80c864`); EMAPPLET/Text
  Script copy gating; DIAG fuzz (`tools/diag_fuzz.py`, UNTESTED).
- **Tier E:** fresh key/IMEI pairs; TecToy tool/DB leak; UART pads; 1.1.x
  downgrade image.

One standing caution that makes null results ambiguous, carried into
`HARDWARE_TODO.md`: the **trigger is not closed** (§37a — the function is
reachable by reference, execution unproven). The second caution is gone:
`arg2` is the RDevMap **device id** (§40a), and `6` = USB SER1.

### Still open, but *static* (not in HARDWARE_TODO.md)

1. `+LCTUSBLOCK` reachability, if it turns out the parser is **not** pre-auth
   on any port — then this is no longer a hardware item at all and the avenue
   is dead. §28f/§39c. Its sibling **`+LCTUSBDISABLE` → `/usb.key`** (§40b) makes
   this the same question with a better-outcome branch.
2. **`0x112A116A` (§40b)** — is the `+LCTUSBDISABLE` handler actually opening or
   creating `/usb.key`, or only formatting the string for the log? Next static
   item; does not need hardware. Alongside it, small: the RDevMap **service
   names** (§40a) — no name table found.
3. **The `check_61u_key` trigger** (§37a) — needs whoever loads the base of the
   `0x108d4e00` region and indexes it. Unchanged by §40.

Out of scope on purpose: `+LCTSN` **write** mode (alters a radio identifier —
Lei 12.735/2012). Read-only use, or not at all. See §28g.

## Resume commands

```bash
cd /home/rafaelfrequiao/projects/zeebo-61u.key-crack
git log --oneline -5 && git status --short
cat STATE.md                      # ★ leia isto primeiro (autoritativo)
python3 tools/tests/golden.py     # valide as ferramentas antes de qualquer negativo
python tools/diag_fuzz.py --dry-run
# string/function reference finder (ADR, LDR-literal, movw/movt, PLT, callers)
python tools/find_str_refs.py firmware/1.1.2_APPS.bin --str "usb.key" \
    --callers 0x108d081c
# caller finder: proves a function is (un)reachable. Validated: returns the
# real caller of check_61u_key, and zero for the unreferenced usb.key check.
python tools/refs.py firmware/1.1.2_APPS.bin 0x107639da
python tools/refs.py firmware/1.1.2_APPS.bin 0x108d081c
# disassemble at PADDR (the third readelf LOAD column, what Ghidra loads)
python tools/dis.py 0x10763af0 40
# Ghidra (673MB project, gitignored): re/ghidra/Zeebo61u
```

## Memory pointers (other agents/hosts)

- Hermes `MEMORY.md`: Ghidra location + `0x1078c8d0` ref — STALE
  (correct: cluster `0x108d06ee–0x108d0d80`, this repo `re/notes.md` §2d-i).
- Prime agent sessions: emulator work only, nothing on 61u.key.
