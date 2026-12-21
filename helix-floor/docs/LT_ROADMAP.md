# Helix LT Unbound: the road from the plain NAM build to feature parity

Goal: the LT runs the same HX Unbound feature set as the Floor — NAM blocks from the
capture store, the identify query with manifest, settings page, DSP meter, Look A —
on the LT's own stock 3.80.0 image. This file is the plan; `LT_PORT.md` is the log of
what is done and proven. ("Done" below means built for LT and statically verified;
device-tested is said explicitly where it happened.)

## Ground rules (learned so far)

- **Static first, flash last.** Every phase: byte guards + unicorn/emulator tests +
  `l6ia_verify` + partition guard + LT round-trip, then a device smoke test. A phase
  is not done until it is device-tested or explicitly marked static-only.
- **Recovery rehearsal gates every flash.** FS 6+12 update mode + stock LT reflash,
  proven on the unit before the first experimental image and after any scare.
- **Unproven stays refused.** Under `--lt`, anything without LT twins is refused at
  build time (spy mirror, METRONOME/BROWSE, the four NAM features, version knob) —
  never silently built with Floor constants.
- **Probes run fresh after power-on.** The LT's SDRAM boot pattern decays with
  runtime (18 bad words in 768 KB fresh, ~20k single-bit flips after hours); live
  poke/peek work must run soon after boot, editor closed.
- **Rebase is a regression tripwire.** After each upstream batch: rebase, retest,
  rebuild; the plain and plain+mirror MD5s must stay byte-identical unless the
  upstream change legitimately reaches the plain path (then the diff is explained).

## State today (2026-12-21)

| Piece | State |
|---|---|
| Plain NAM A2 Lite for LT (`--lt`) | built, device-tested (user's LT, preset switch, captures) |
| Editor command 0x4f identify (with manifest `mf`) | built, device-tested (answers blocks/feat/`mf` 4096 B) |
| Screen mirror + poke/peek (`0x50` channel) | built, device-tested (probe ran through it) |
| Read-only eMMC probe (`floor_emmc_lt.py`) | done, device-measured twice (card `0x720000`; store/manifest areas blank) |
| Pedal / Layers / PAIR LT builds | built + static checks pass; **not device-tested yet** |
| NAM store (0x13), manifest (`mf`), Lite pool | **DONE on device (2026-12-21)** — `mf` validated, write path proven (3a), `BUSY` fixed (`0x2818b470`), `CACHE_BASE = 0xEE62C0` patched (`9799a81e…`); **existing and new profiles play**; diag scaffolding cleaned up (remaining optional checks: reboot persistence + clearing migrated User IR slots) |
| Settings page, DSP meter display | **DSP meter DONE on device (2026-12-21); Settings fix built** — `0ce6f35a…` fixes `REPAINT_DONE`/`REPAINT_NONE`/`ERASE_LABEL`/`PAINT_LABEL` in `LT_PRELUDE` (Unicorn PASS; device retest pending) |
| Focus View, eMMC art, Boot Splash | **Built statically (2026-12-21), device test pending** — `30c9bd9a…` (`NAM_FOCUS_VIEW`, `NAM_EMMC_ART` / `focus_emmc_lt.bin` at `0x1008ba18`, `NAM_SPLASH` image `370`, plus fixed Settings); Look A / `NAM_BLOCK_LOOK` / `NAM_ART` / NAM Full remain gated off |

## Phase 3 remainder: store and manifest (the next work)

### 3a. Manifest write-probe — DONE on device (2026-12-21)
`auto/floor_emmc_lt_probe_write.py` built + offline-tested (8 tests):
fresh-boot guard, sectorcount re-read ≥0x45fff8, manifest must read all-zero,
write clamped to the 8 sectors, pattern→compare (mismatch left in
place)→zero→verify, `--dry-run` included. **Run on device:** dry-run asserts
passed; the real run wrote the pattern through the firmware WRITE, read it back
byte-identical, zeroed it and verified all-zero — the LT eMMC write path is
proven end-to-end, manifest sectors restored blank.

### 3b. Enable `mf` in the 0x4f reply — DONE, device-validated (2026-12-21)
LT `MFBUF = 0x29C04000` (inside the measured-clean probe window frame; no
aligned stock-LT references at/above 0x29830000 except the stock-globals
cluster ending ~0x2982b8b0), `UI_MF=1`, unicorn-verified incl. manifest read.
Images rebuilt (plain `d09f772f…`, +mirror `65ac8f07…`) and the +mirror image
flashed on the LT: the 0x4f reply carries `mf` (4096 B) parsing as blank
manifest; the editor's `detect()` answers from the unit (`source=floor`), and
`floorFirmwareAsk` is back on. Remaining: a long-session soak across preset
switches for extra MFBUF confidence (opportunistic, not gating 3c).

### 3c. NAM store core (command 0x13) — DONE on device (2026-12-21)
All twins found and implemented as `NAM_LT` constants (verified by
`check_stock` on stock LT): `nam_store` FW (RJFS×6/CRC +0x6b08, memcpy/memset,
veneers, reply writers, micros/register, EMMC same VA), AFB boot hook
(`0x2811ae70`), `nam_afb.STOCK` (getters, model lock → core `0x284ee4e0`,
cork/lookup/release/upload, msg11, listener), `RC_DSP` records
(`0x28162abc`/`0x2816cf64`), `IR_MUTEX_A` (`0x28196c5c`, moderate-high
confidence), `nam_title` joins. Not located (not on the path):
`REPAIR_BLOCK`, the vtable msg11-slot instruction. LT bins built (cmd/emmc
+lite, AFB host, title +lite, info LT-FN6c store table); `--lt` allows the
store switch set. Fixed round-2 root cause: `BUSY` was `0x2818b471` (latch)
instead of `0x2818b470`. On device: 0x13 verified 17 migrated captures,
`presetUsage` sees slot 119, ARM feed proven healthy (`LDSP=0x505`,
`LCNT=70`, `LFAIL=0`).

### 3d. Lite pool and feed — DONE on device (2026-12-21)
Root cause found statically in stock LT Entry 2 (`tag=5` 48-bit LDR decode,
`LT_PORT.md` Round 11): LT `CACHE_BASE` is **`0x00EE62C0`** (−0x23C words vs
Floor's `0x00EE64FC`), giving `POOL_FLAG = 0x12A2D40` and `POOL_TOP = 0x12A35BF`.
Patched in `nam_floor.py`; rebuilt `Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_EE62C0.hxf`
(MD5 **`9799a81e4bda2795315ec61a5909fdf0`**).

**Device result (2026-12-21): PASS.** Existing NAM store captures **and** newly
added profiles play on the Helix LT.

**Cleanup completed:**
- Removed temporary diag flags `HX_LT_DIAG_BEEP`, `HX_LT_DIAG_MULTIPROBE`,
  `HX_LT_DIAG_PROBE2` (`build_floor2.py`, `stage_kernel.py`),
  `HX_LT_DIAG_IRKERNEL` (`stage_store.py`), and `nam_floor5mp.py` /
  `nam_floor5mp2.py`.
- Updated `build_floor2.py`'s `--lt` docstring/banner and `LT_PORT.md` header.

**Remaining optional follow-ups:**
1. Confirm reboot persistence for a newly Put capture (and `mf` across switches).
2. Clear migrated User IR slots via Workbench Floor slots → Clear…, then re-test
   `NAM_Test` (proves audio comes purely from the pool).
3. Rebuild the plain (no-mirror) store image and tripwire images (plain +
   plain+mirror without store); commit the `CACHE_BASE` fix + cleanup.
4. Run full `pytest` + `unicorn` suite in a venv with `pytest` and `unicorn`.

## Phase 4 (immediately after 3d): device-test Phase 2 kernel variants
Test **Pedal**, **Layers (Lite 16 / Lite 14)**, and **PAIR (`3250`, `LB_B0=2`)**
on hardware — both standalone (existing `*_p2.hxf` images) and **combined with
the store** (`CACHE_BASE = 0xEE62C0`):
- Confirm each block plays its capture class from the store and from both DSPs.
- Sanity-check CPU headroom / no audio dropouts or USB freezes (Floor cost
  numbers are carried over, not yet calibrated on LT).
- Note: if a combo fails, fix before moving on to UI/Full work.

## Phase 5: settings page — built, device follow-up open (2026-12-21)
Implemented in `settings.py` / `m4/settings.s` (`m4/settings_lt.bin`, 2,672 B)
and `unbound_info.py` (`unbound_info_lt_set.bin` / `unbound_info_lt_fn6c_set.bin`).
Verified: `STOCK_COUNTS = (3, 2, 2, 1, 1, 1)`, zero `WORD_IDS` collisions,
Entry 8/9 `icon_patch` passes unchanged, all 9 `TAB_HOOKS` 4-byte aligned,
`test_unbound_info.py` PASS under both Floor and `NAM_LT=1`.
**Device test (2026-12-21) on `8a4e2126…`:** inside `Unbound: DSP Meter` the
values could not be changed (open padlock icon itself is intentional). Root
cause found in `LT_PRELUDE`: `REPAINT_DONE` pointed at `0x280c3685` (`case 0`,
`ldrb r2, [r0, #0xb]`!) instead of `0x280c3679` (`pop {r3,r4,r5,lr} -> REDRAW`),
and `REPAINT_NONE` was mid-instruction (`0x280c39b5` instead of `0x280c3991`);
also fixed `ERASE_LABEL` (`0x2808de71`) and `PAINT_LABEL` (`0x2808dea5`).
Rebuilt `m4/settings_lt.bin` (Unicorn `fs_repaint`/`fs_paint7` PASS) and
`scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_FIX.hxf` (MD5
**`0ce6f35a3a0e15dc7b7365786c1e024a`**). Remaining: device retest (toggle
Blocks/Paths, reboot persistence, `0x4f` `"set"`) plus an LT-specific
`settings_list.json` for the editor if needed.

## Phase 6: DSP meter display — DONE on device (2026-12-21)
Implemented in `dsp_meter.py` / `m4/floor_dsp_meter.s` (`m4/floor_dsp_meter_lt.bin`,
1,988 B, identical symbol map; Floor binary byte-identical). `build_floor2.py --lt`
now allows `NAM_DSP_METER=1`. Combined image:
`scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER.hxf` (MD5 **`8a4e212626353a8a7baec7c41ee611b6`**).
**Device result (2026-12-21): PASS.** NAM sound plays and DSP meters appear on
the LT Home View. Remaining optional: calibrate real LT NAM DSP cost vs
declared `3600`.

## Phase 7: Look A screens — audited (2026-12-21), not started
Depends on Phase 6 (device-validated) and Focus View (`focus_emmc.py` LT sites).
Audit: 236 firmware address lines across `look_header.c` / `io_meter.c` /
`look_boot.c` / `look_reset.s` / `m0_idle.s` + 124 unique literals in
`look_panel.c`; requires `LOOK_FONT` (`Roboto-Bold.ttf`, not in workspace),
Segment 3 (`m0_idle.s`) LT check, and LT layout (no scribble strips, different
switch/I/O layout). Largest remaining phase.

## Phase 8: NAM Full (FN6c)
Depends on Phase 3d (store + Lite pool working on device; the built-in table is
blank). Open questions to settle statically first:
- **Known LT reserve shift (−0x23C words from `CACHE_BASE = 0xEE62C0`):** update
  `nam_full2_floor.py`'s `MODEL_BASE` (`0x12E2FFC` → `0x12E2DC0`) and
  `fn6c_checks.py`'s reserve bounds (`0x12E2FFC..0x12E64FC` → `0x12E2DC0..0x12E62C0`).
- **LT Entry 2 room:** the plain store build leaves 5,360 bytes spare in Entry 2 —
  Full's images/tables-hole placement must be re-proven for LT.
- **ARM tail:** retarget the FN6c ARM tail's LT twins and the Full-only fallback image.
Biggest risk item in the plan; schedule after store, variants, and meter are boring.

## Phase 9: the long tail (each small, do opportunistically)
- **Spy mirror variant** (POST_A/POST_B literals unproven).
- **Bridge port** (`NAM_BRIDGE_PORT`) so the editor and tools can share the link on LT.
- **Metronome, browsing settings, version knob, NAM features** (#86/#90/#93/#94):
  currently refused under `--lt`; retarget or keep refused per upstream motion.
- **Art packs / picture store** (`0x400000` blank, proven): needs 3b (manifest, done)
  plus `art_map` LT twins; delivers gear pictures on the unit.
- **Custom/real-gear names**: the model list is the Floor's 863 minus the two DSP
  models, so the names data should carry over; verify the name-table sites on LT.

## Recommended order from here
1. **Optional Phase 3 wrap-up** (reboot persistence check, clear migrated IR slots & re-test, rebuild plain store + tripwires, commit)
2. **Phase 4** (Pedal, Layers, PAIR — with store enabled)
3. **Phase 6** (DSP meter — smallest high-value UI win, reuses `helix-lt-nam` sites, enables LT cost calibration)
4. **Phase 5** (settings page — LT `settings_list.json` + site twins) & **Phase 9 quick wins** (custom names, art packs)
5. **Phase 7** (Look A) and **Phase 8** (NAM Full, with `MODEL_BASE = 0x12E2DC0`)

## Standing routine (until parity)
After every upstream merge batch: rebase `lt-port`, rerun the suite (Floor+LT unit
tests, unicorn, `--check` variants), rebuild both tripwire images, record MD5s in
`LT_PORT.md`. Drift is expected to stay small while upstream touches mix-only code;
treat any plain-path byte change as a stop-and-explain event.

## Risks and unknowns carried forward
- LT Entry 2 room for Full (Phase 8) and SDRAM allocation surprises (any phase that
  places new tables in SDRAM needs a fresh badmap, `LT_PORT.md` Phase 3 method).
- The `0xEE62C0` shift (−0x23C words) shows LT DSP addresses can differ slightly even
  when SDRAM heaps match Floor — verify every remaining Floor-derived DSP constant
  against LT Entry 2 with properly unpacked `tag=5` 48-bit LDR decoding.
- Mirror FB0 correctness assumes the stock LCD init (fallback never taken with it);
  a future LT stock revision could change that — the byte guards will catch it.
- Upstream velocity: new features land weekly; unretargeted ones stay refused under
  `--lt`, so the LT never silently lags into a broken state, only a limited one.
