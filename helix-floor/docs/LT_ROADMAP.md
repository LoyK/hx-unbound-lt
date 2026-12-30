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

## State today (2026-12-29)

| Piece | State |
|---|---|
| Plain NAM A2 Lite for LT (`--lt`) | built, device-tested (user's LT, preset switch, captures) |
| Editor command 0x4f identify (with manifest `mf`) | built, device-tested (answers blocks/feat/`mf` 4096 B) |
| Screen mirror + poke/peek (`0x50` channel) | built, device-tested (probe ran through it) |
| Read-only eMMC probe (`floor_emmc_lt.py`) | done, device-measured twice (card `0x720000`; store/manifest areas blank) |
| Pedal / Layers / PAIR + NAM UI (`amp_list`, `violet`, `version_knob`) | **DONE on device (`V8_LOOKA` `b166b6f3…`, 2026-12-30)** — after fixing `+4` offset on LT `title_row.py` `POS`/`SIZE`/`MOVE`, all 4 NAM blocks (`380`, `768`, `516`, `572`) + `PAIR` + `NOSENT` + `LB_B0=2` + `NAM_AMP_LIST` (`amp_list_lt`, `AL_VENEER`) + `NAM_VIOLET` (`look_panel_nam_note_violet_lt`) + `NAM_VERSION_KNOB` (`version_knob_lt`) + Capture/Version Store + Look A boot cleanly, play NAM audio, and are live-verified in RAM via USB probe |
| NAM store (0x13), manifest (`mf`), Lite pool | **DONE on device (2026-12-21/22)** — `mf` validated, write path proven (3a), `BUSY` fixed (`0x2818b470`), `CACHE_BASE = 0xEE62C0` patched (`9799a81e…`); **existing and new profiles play**; diag scaffolding cleaned up; migrated User IR slots cleared by the user 2026-12-22 (free for real cab IRs now). **Version store (#89/#105) device-validated on LT (2026-12-22):** region `0x3C8100..0x3F0200` scanned blank on device; V5 identify answers `versions=1`, `mf ok` |
| Settings page, DSP meter display | **DONE on device (2026-12-22); V5b stale-bin fix (2026-12-28)** — DSP meter works; Settings fixed (`RECORDS = 0x284f0e34`, LT `TABLES`, Look A `PACK_AT`, `SET_STEP = 0x28129591`). On 2026-12-28 caught stale untracked `m4/settings_lt.bin` (`0x284ef98c`) in V5 (`f92f5800…`); reassembled & force-tracked all 5 missing LT `.bin`s, rebuilt `ART_LOOKA_V5b` (`b10256b8…`, Unicorn PASS) |
| Focus View, eMMC art, Boot Splash, Look A | **DONE on device (2026-12-22/29)** — Send to Floor completed (`live_bulk_lt`, PID-resolved tools): HXPC/HXPI/HXSB stores written (519 pictures + 25 scenes + 2nd Real Gear art pack), LT shows pictures; knob dials, QWERTY, amp picture assignment (`picture_of_name` list-scoped), NAM sound, DSP usage, Input meter (`Re-amp Src (USB 7)` = Guitar), and V5 (#100 page-number fix + version store) all device-confirmed. `NAM_TUNER_TRAILS` / `NAM_ART` / NAM Full remain gated off. **V6 (`29f3b067…`, device-validated 2026-12-29)** adds `NAM_NAMES` (533 models), `NAM_BLOCK_LOOK` (`block_look_lt`), `NAM_BRIDGE_PORT` (`bridge_port_lt`, `BP_STATE=1`, 466 lock takes), and `NAM_IR_FILTER` (`ir_filter[_lite]_lt`). **V7b (`5bfc62e1…`, merged onto `upstream/main` `7dbaa30`, device-validated 2026-12-29)** adds `title_row` (`title_row_lt`, halfword `b.w` patch), `io_art` (`io_art_lt`), live `model_names` toggle (`names_lt`), Look A first-time picker (`look_ask.h` LT twins), and updated `settings`/`focus_emmc`/`dsp_meter` (`plain_home` Focus-View Home fix) with full NAM Capture Store + Version Store + Look A confirmed live via USB probe |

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
**`0ce6f35a3a0e15dc7b7365786c1e024a`**).
**Follow-up (2026-12-22) after `30c9bd9a…` device test:** values still could not
be changed (open padlock remains the intentional Unbound tab icon). Fixed
`SET_STEP` in `LT_PRELUDE` from `0x28128ff1` (4-stack-arg wrapper for `r4 >= 0x100`)
to **`0x28129591`** (real 3-stack-arg `SET_STEP` called at `0x281576bc`).
Note `0x28129590` keeps the stock `flag=1` detent accumulator (`|delta| >= 4`);
knob press resets to default. Rebuilt into `ART_V2` (**`1af53a87…`**, with
`unbound_boot_lt.png` **"HELIX LT / UNBOUND"** splash) and `ART_LOOKA_V2`
(**`e7750c96…`**). Remaining: device retest (firm turn / press, Blocks/Paths,
reboot persistence, `0x4f` `"set"`, or live `RECORDS[58]` check via mirror if
needed) plus an LT-specific `settings_list.json` for the editor if needed.

## Phase 6: DSP meter display — DONE on device (2026-12-21)
Implemented in `dsp_meter.py` / `m4/floor_dsp_meter.s` (`m4/floor_dsp_meter_lt.bin`,
1,988 B, identical symbol map; Floor binary byte-identical). `build_floor2.py --lt`
now allows `NAM_DSP_METER=1`. Combined image:
`scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER.hxf` (MD5 **`8a4e212626353a8a7baec7c41ee611b6`**).
**Device result (2026-12-21): PASS.** NAM sound plays and DSP meters appear on
the LT Home View. Remaining optional: calibrate real LT NAM DSP cost vs
declared `3600`.

## Phase 7: Look A screens — built; DEVICE TEST PARTIAL (2026-12-22)
Implemented via `#ifdef LT_LOOK` guards across `m4/look_header.c`,
`m4/io_meter.c`, `m4/look_boot.c`, and `m4/look_panel.c` plus `NAM_LT=1`
support in `look_header.py`, `io_meter.py`, `look_panel.py`, `look_layout.py`,
`look_boot.py`, `stage_look.py`, and `auto/*_live.py`. Reuses committed
`m4/look_font.bin` and `m4/look_panel_far.bin` (`prebuilt_tables()`) — no
`Roboto-Bold.ttf` needed; `m4/m0_idle.s` (Seg 3) and `RESET_CALL` match LT
byte-identically; runtime view nodes are dereferenced from their `NODE_PTR`
globals instead of hardcoded heap addresses. All 4 Floor binaries remain
byte-identical (`m4/look_a.json`); all 4 LT binaries compile cleanly with zero
Floor address leaks. Full image (`ART_LOOKA_V2`, includes `SET_STEP` fix and
`unbound_boot_lt.png`):
`scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_LOOKA_V2.hxf` (MD5
**`e7750c9685d441387418ee678df354fb`**; supersedes `82015296…`), Unicorn M4
verified (`look_reset`, `lb_delay`, `check()`, `switch_on()`).
**Device test 2026-12-22 (user report):** WORKS: knob dials, QWERTY keyboard,
NAM sound and DSP usage (unchanged). OPEN: (1) Focus View not visible;
(2) amp pictures in the model list not visible; (3) Unbound settings and new
Preferences on page 2 still not changeable (`SET_STEP` fix alone insufficient);
(4) Input meter stays at 0.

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
- **Bridge port** (`NAM_BRIDGE_PORT`): **DONE on device (2026-12-29)** in `V6` (`29f3b067…`): `BP_STATE=1` (port `0x03F1` UP, `free_tasks_at_boot=21`, `lock_takes=466`; ready for PC link bridge).
- **Per-block looks (`NAM_BLOCK_LOOK`), IR/NAM slot filter (`NAM_IR_FILTER`), Real-gear names (`NAM_NAMES`):** **DONE on device (2026-12-29)** in `V6` (`29f3b067…`).
- **Metronome, browsing settings, NAM Full Note** (#86/#90/#93/#94):
  currently refused under `--lt`. **NAM Amp List (`NAM_AMP_LIST`), NAM Violet (`NAM_VIOLET`), and Version Knob (`NAM_VERSION_KNOB`)** are retargeted and built in **`V8_LOOKA`** (`c1dd7944…`, 2026-12-29; Unicorn M4 verified, hardware test pending).
- **Tuner Trails (`NAM_TUNER_TRAILS`, #91) & Metronome (`METRONOME=1`, #86):** **DONE on device (`V9_LOOKA` `e5e9a574…`, 2026-12-30)** — `tuner_trails.py` (`SITE = 0x2814DE78`, `TUNER_RET = 0x280E02EB`, `DSPMGR = 0x284EE4E0`, 627/627 PASS) + full `METRONOME=1` (`m0_click` Seg 3 identical, all 6 `PRESET_SITES`, `SNDB` @ `0x29830000`, `boot_stub` chaining `al_init` → `afb_init` → `mc_init`, LT no-scribble-strip `metro_mode` where footswitch-hold toggles click ON/OFF directly while keeping TAP LED ring blink, Global/Per-Preset settings, and HX Edit Metronome tile; Metronome + NAM + Look A + Home/Focus View confirmed on hardware).
- **Browsing (`BROWSE=1`, #90):** **Retargeted & Unicorn-M4-verified in `V10_LOOKA` (`42e705b9…`, 2026-12-30; device test pending)** — all 9 C/header files + `browse.py` (`143` verified LT hooks, `21,684 B` at `0x28050000`) + `stage_browse.py` + LT Look A variant `nam_note_violet_browse_lt` (`10,532 B`) built alongside all V9 features (Presets / Blocks / Chain browsing delay/click-to-load + Goes Back).
  **Version store** (#89/#105): adopted and retargeted in the `d2aa6b1`
  rebase (static; device range-scan + flash pending, LT_PORT.md protocol).
- **Art packs / picture store** (`0x400000` blank, proven): 2026-12-22 the Floor
  tools reach the LT (pid resolution + LT boot signature, live status ok — see
  LT_PORT.md); the bulk-send blocker (Floor `live_bulk` literals on the LT) is
  fixed offline the same day, live bulk smoke pending. Remaining: editor
  alignment (tools root + LT developer file), `art_map` LT twins, then a first
  Send (device write) + restart check.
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
