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
| Editor command 0x4f identify (no manifest) | built, device-tested (answers blocks/feat) |
| Screen mirror + poke/peek (`0x50` channel) | built, device-tested (probe ran through it) |
| Read-only eMMC probe (`floor_emmc_lt.py`) | done, device-measured twice (card `0x720000`; store/manifest areas blank) |
| Pedal / Layers / PAIR LT builds | built + static checks pass; **not device-tested yet** |
| NAM store (0x13), manifest (`mf`) | `mf` enabled + device-validated; write path device-proven (3a); ARM feed device-proven healthy; IR-kernel A/B **plays**; multiprobe **21 @119 flag-nonzero + 5 @126** (index shift refuted in code; sig-stage failure prime suspect) → **probe2 image built (`3fea5651…`), listen next (24/27/21/29/5; wait 60 s before NAM_Test)** |
| Settings page, DSP meter display, Look A, NAM Full | inventoried for LT (`LT_PORT.md` Phase 4); no twins located; gated off |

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

### 3c. NAM store core (command 0x13) — built static, device test pending
All twins found and implemented as `NAM_LT` constants (verified by
`check_stock` on stock LT): `nam_store` FW (RJFS×6/CRC +0x6b08, memcpy/memset,
veneers, reply writers, micros/register, EMMC same VA), AFB boot hook
(`0x2811ae70`), `nam_afb.STOCK` (getters, model lock → core `0x284ee4e0`,
cork/lookup/release/upload, msg11, listener), `RC_DSP` records
(`0x28162abc`/`0x2816cf64`), `IR_MUTEX_A` (`0x28196c5c`, moderate-high
confidence), `nam_title` joins. Not located (not on the path):
`REPAIR_BLOCK`, the vtable msg11-slot instruction. LT bins built (cmd/emmc
+lite, AFB host, title +lite, info LT-FN6c store table); `--lt` allows the
store switch set. Store-on images built (plain `758d7fb5…`, +mirror
`4aa85825…`; hole 55312 B, 40748 B free; Entry 2 still 5360 B spare).
**Device test pending:** flash a store image, editor Put on Floor a capture,
play it from the store, reboot, confirm survival. Store layout: capture
store `0x3c0000..0x3c8100` (blank, inside the `0x720000`-sector card, write
path proven by 3a).

### 3d. Lite pool and feed
`NAM_LITE_POOL` + AFB feed (`nam_afb`, lite kernels F0L) on LT: retarget the feed's
firmware calls the same way, verify Lite captures play from the pool. Depends on 3c.

## Phase 4 (any time, cheap): device-test the Phase 2 variants
Flash the already-built Pedal, Layers and PAIR LT images one at a time (recovery
rehearsed, preset without NAM first), confirm each block plays its capture class.
No new code expected; any failure becomes a focused fix. This closes the only
"built but unproven on hardware" gap in the kernel line.

## Phase 5: settings page
- Generate the LT settings list: the Floor's `settings_list.json` comes from the
  Floor firmware's settings pool (`scripts/settings_list.py`); the LT needs the
  equivalent extraction from LT stock (its Global Settings differ: no scribble
  strips, fewer I/O categories).
- Find LT twins site by site: the 5 trampolines, `PAGE_LITERALS`, `TAB_*` tables,
  the 72 literals in `m4/settings.s` (inventory in `LT_PORT.md` Phase 4). The relink
  delta drifts with address, so expect per-site pattern matching, then byte guards.
- Editor side: the settings page reads the Floor's list; ship the LT list keyed by
  device id so only LT-relevant settings are offered.

## Phase 6: DSP meter display
Retarget `fn_meter` / `m4/floor_dsp_meter.s` hooks for LT. Do not start from zero:
andreidevs' `helix-lt-nam` already carries an LT DSP meter
(`tools/features/dsp_meter.py`, `src/m4/dsp_meter.s`) — compare sites and reuse
what is proven there. The plain LT build's declared cost (3600) vs measured (~2700)
is the known cosmetic gap this closes properly via the 0x4f blocks table (already
live) plus the on-unit meter.

## Phase 7: Look A screens
Depends on Phase 6 (meter first, upstream's own ordering) and on the mirror channel
(done). LT specifics: same 800x480 LCD (FB0 proven), but no scribble strips and a
different switch/I/O layout — Focus View and header layouts need LT variants, and
the gear pictures (Floor photos stretched) need an LT pass. `look_panel` is the
biggest single C module in the upstream tree; expect the longest phase.

## Phase 8: NAM Full (FN6c)
Depends on Phase 3c (the store pushes Full captures; the built-in table is blank).
Open questions to settle statically first: LT Entry 2 room (the plain build leaves
5,384 bytes spare there — Full's images/tables-hole placement must be re-proven for
LT), the FN6c ARM tail's LT twins, and the Full-only fallback image. Biggest risk
item in the plan; schedule last, after store and meter are boring.

## Phase 9: the long tail (each small, do opportunistically)
- **Spy mirror variant** (POST_A/POST_B literals unproven).
- **Bridge port** (`NAM_BRIDGE_PORT`) so the editor and tools can share the link on LT.
- **Metronome, browsing settings, version knob, NAM features** (#86/#90/#93/#94):
  currently refused under `--lt`; retarget or keep refused per upstream motion.
- **Art packs / picture store** (`0x400000` blank, proven): needs 3b (manifest) plus
  `art_map` LT twins; delivers gear pictures on the unit.
- **Custom/real-gear names**: the model list is the Floor's 863 minus the two DSP
  models, so the names data should carry over; verify the name-table sites on LT.

## Standing routine (until parity)
After every upstream merge batch: rebase `lt-port`, rerun the suite (Floor+LT unit
tests, unicorn, `--check` variants), rebuild both tripwire images, record MD5s in
`LT_PORT.md`. Drift is expected to stay small while upstream touches mix-only code;
treat any plain-path byte change as a stop-and-explain event.

## Risks and unknowns carried forward
- LT Entry 2 room for Full (Phase 8) and SDRAM allocation surprises (any phase that
  places new tables in SDRAM needs a fresh badmap, `LT_PORT.md` Phase 3 method).
- The eMMC write path is proven only after 3a; until then nothing writes to it.
- Mirror FB0 correctness assumes the stock LCD init (fallback never taken with it);
  a future LT stock revision could change that — the byte guards will catch it.
- Upstream velocity: new features land weekly; unretargeted ones stay refused under
  `--lt`, so the LT never silently lags into a broken state, only a limited one.
