# Helix LT port: what is retargeted, proven, and still unknown

Branch `lt-port` (local), rebased onto upstream `d2aa6b1` (PR #105 version
store fix-ups; previously `0de8dec`). Device-validated on Helix LT
3.80.0: plain NAM A2 Lite, editor command `0x4f` (with manifest `mf`), screen
mirror/poke channel (`0x50`–`0x52`), eMMC read & write probes, and the NAM
store (`0x13`) + Lite pool (`CACHE_BASE = 0xEE62C0`), and **DSP meter
(`NAM_DSP_METER=1`)** (`8a4e2126…`). **Settings / Global Settings > Unbound**
(`settings.py` + `unbound_info` LT `set` variants) is built and under
investigation after a device report ("locked with a padlock, cannot change";
`ERASE_LABEL`/`PAINT_LABEL` fixed in `LT_PRELUDE`, `.hxf` rebuild pending
clarification). Phase 2 kernel variants (Pedal/Layers/PAIR), Focus View, and
Look A remain gated off.
The LT's 3.80.0 image is the Floor's relinked; `NAM_LT=1` (set by
`build_floor2.py --lt`) selects the LT constants in each module, Floor values
otherwise. Method per site: exact stock-byte pattern in the LT image plus
instruction/semantics check, as in `helix-lt-nam/docs/research/HELIX_LT_FIRST_LOOK.md`.

## Rebase onto da34c2d (2026-12-19)

Rebase (not merge) of the 9 lt-port commits onto `da34c2d`; backup branch
`backup/lt-port-pre-rebase` (`bc1c53c`) kept locally. One commit conflicted:
the 0x4f LT variant (`unbound_info.py`, `m4/unbound_info.s`), resolved by
keeping upstream's structure and variants — the `(fn6c, set_)` variant dict,
`with_set()`/`tail_keys()` and the `UI_SET` reply tail in the .s — and adding
the LT variant alongside: `_variant(fn6c, set_, lt)` returns the LT module
(asserting no FN6c/settings form), `table(..., mf=False)` counts
`tail_keys() - 1` (no `mf` head), and the .s keeps `UI_MF` guards around the
manifest read/length/send with `UI_SET` blocks independent of them. All other
commits applied clean (upstream did not touch the retargeted constant blocks,
`screen_mirror`, or the probe).

PR #90 disposition under `--lt`: everything new is mix-only upstream
(`METRONOME=1`/`BROWSE=1` in every `--mix`, refused in other builds), and a
plain build declares no settings, so `stage_main`'s
`bool(decl) == settings.has_module()` assert holds with the base info variant.
`--lt` now also refuses `METRONOME`/`BROWSE` explicitly (their Floor sites in
`stage_metro`/`stage_browse`/`settings` have no LT twins; same precedent as
the mirror spy variant). The upstream “set” info variants (388/400 B) are
Floor-only: the LT variant asserts no settings form. Nothing from PR #90 was
retargeted.

Verification after the rebase: `unbound_info --check` passes all five variants
(base/fn6c/set/fn6c-set byte-identical to upstream, LT 272 B unchanged);
Floor-mode `test_unbound_info` (incl. the new “set” test), `test_arm_guards`,
`test_ir_title`, `test_screen_mirror` PASS; LT-mode guards/ir_title (relay
cases)/screen_mirror PASS; `tests/test_lt_emmc_probe.py` +
emmc/manifest/chain subset 55 passed (same as pre-rebase). Rebuilt LT images
are **byte-identical** to the pre-rebase ones — PR #90 does not touch the
plain-build path: plain MD5 `0ebf0a26d713028575548c3ce5e16717` (payload
`d6e9c10e…`), plain+mirror `71cf4b532c92d60fc87cf8189df653fc` (payload
`12f2eac2…`), KernelCheck/`l6ia_verify`/partition guard/round-trip all OK.
The Phase 3 device run order below is unchanged.

## Rebase onto a38704a (2026-12-20)

Clean rebase (no conflicts; backup `backup/lt-port-pre-a38704a` kept).
PR #93 adds the version knob, the NAM amp list, “Used by NAM Full”, NAM
violet and Look A's NAM rail/tabs — all env-gated (`NAM_VERSION_KNOB`,
`NAM_AMP_LIST`, `NAM_FULL_NOTE`, `NAM_VIOLET`, default off outside their
builds). PR #94 turns them on in every upstream mix with F+L
(`nam_features`), and refuses any of them elsewhere. The plain LT build
is untouched: no `--mix`, nothing set, `stage_main`'s only change is
importing `version_knob_settings` (declarations, ENABLED off), and the
settings assert still holds. The NAM features' Floor sites
(`amp_list.py`, `version_knob.py`, `full_note.py`, Look A's NAM parts)
have no LT twins, so `--lt` refuses `NAM_AMP_LIST`, `NAM_FULL_NOTE`,
`NAM_VIOLET`, `NAM_VERSION_KNOB` (and `_KEEP`) explicitly — verified by a
refused invocation — on top of upstream's own refusal. Verification after:
`--check` all variants, Floor tests, LT-mode tests incl. screen_mirror
unicorn, and the probe/emmc subset (55 passed) all as before; both LT
images rebuilt **byte-identical** (plain `0ebf0a26…`, mirror
`71cf4b53…`; payloads `d6e9c10e…`/`12f2eac2…`), because none of PR #93/#94
reaches the plain path. Device probe run order unchanged.

## Rebase onto 0de8dec (2026-12-20)

Clean rebase (no conflicts; backup `backup/lt-port-pre-0de8dec` kept).
PR #96 (Look A DSP-meter rounding, ghost-dial wipe) and PR #99 (NAM-row
press fix) change only Look A prebuilt parts (`look_panel*.bin`/`.c`,
`look_header`, `look_boot` prebuilts), their tests, the web builder
references and the firmware map; PR #101 is docs-only (map line refs).
No LT-path file changed: `build_floor2.py`, `stage_main.py`,
`screen_mirror`/`floor_mirror.s`, `unbound_info`, `settings` and the
probe are all untouched, so the LT mirror binary (1572 B, `--check`
identical) and its poke/peek channel need no constant updates, and the
plain LT build cannot pick up Look A code. Verification after: all
variants of `unbound_info --check`, Floor tests, LT-mode tests incl.
screen_mirror unicorn, probe/emmc subset (55 passed) — all as before.
Both LT images rebuilt **byte-identical** (plain `0ebf0a26…`, mirror
`71cf4b53…`). Device probe run order unchanged.

## Rebase onto d2aa6b1 (2026-12-22)

Rebase (not merge) of the 65 `lt-port` commits onto `d2aa6b1` (19 upstream
commits past `0de8dec`; backup `backup/lt-port-pre-d2aa6b1` at `816661b`
kept locally; merge-base after: `d2aa6b1`). Fetched via the local origin
clone (`hx-unbound-floor`, itself fetched from GitHub). Follow-up commits:
tuner-trails refusal, stray-marker fix, regenerated bins/manifests (below).

### Per-commit disposition (pre-rebase analysis, then as resolved)

| Upstream | Disposition under `--lt` | Plain-path impact |
|---|---|---|
| `09b4f02` #89 version store + per-DSP Lite feed, `2fe1f55` merge | **Adopted, retargeted** (see sector/feed proof below). Every LT store bin regenerated; `store_table` gains `versions: 1`; `partition_guard.STORE_RESERVED` extended to `0x3F0200` (LT `INDEX` kept). Metronome prebuilt renames adopted (LT refuses `METRONOME` anyway). | None on plain/+mirror (byte-identical, below); store images change. |
| `e27a32a`/`0884e72` #91 Tuner Trails (+ `92aaef8` review follow-ups) | **Refused under --lt** (`NAM_TUNER_TRAILS` added to the refusal list; verified refusal). Its wrapper constants have no proven LT twins: the stock prologue pattern matches **three** LT sites (`0x28141184`, `0x2814de78`, `0x2814df28`; Floor site `0x281474e0+0x6b08` is none of them), the Floor DSP-manager literal `0x284e5758` has **zero** hits in stock LT (LT core ptr is `0x284ee4e0`), and the tuner-open return address is not located (LT tuner view/node differ: `NODE_PTR 0x28196b44`, `TUNER_RECTS 0x29726550`). On upstream mixes it lands in `STORE_MIX`/`MIX_BASE_ENV`; `--lt` builds take neither, and `stage_main`'s `tt` path stays `None` without the env. | None (env-gated; plain byte-identical). |
| `2323568`/`42dc506`/`9f7ab77`/`575978d` #92 `smoke.py` | **Adopted as-is** (new device tool under `floor/auto/`; no build path). It drives the shared poke tools, which resolve the LT by pid since `85113f1`. LT-specific smoke behaviour unverified (tons/tuner CC68 assumed as upstream documents). | None. |
| `5def401`/`4918087`/`aece16b` #100 Look A page-number fix | **Adopted** (see conflict note below). `page_number`/`page_letters` rewrite + `page_drawn` state + unconditional `draw()` call; LT defines it needs (`MARKER`, `FONT`, `SETTINGS_NODE 0x2818eef8`, `GS_ON`, `FB0`) already exist under `LT_LOOK`. | None (Look A only). |
| `2de0f72` merged-tree builder references/map/line_refs | **Adopted** (`floor-worker.js` references, `FIRMWARE_MAP*`, `line_refs.json` upstream regenerated). LT map failures unchanged in axis (below). | None. |
| `6c33bfb`/`0aaed20` #102 `settings_one_page` test + cites | **Adopted** (test file + map cites). Not runnable in this env: `test_look_panel.py` needs a built **Floor** image (none here; it crashes on an LT image at the Floor layout routine — Floor-addressed harness, not an LT panel defect). LT panel evidence: clean `-Wall -Werror` compile of the merged source (Floor + LT), LT `stage_look` build, and the device protocol below. | None. |
| `976e1e9` release/settings pins | **Adopted** (Floor MD5 pins; LT builds pin nothing there). | None. |
| `db94457` #103 integrate (regenerated) | **Adopted** (merge plumbing; regenerated parts covered by the regen below). | None beyond #89/#91/#100 above. |
| `47963fd`/`d2aa6b1` #105 version-store fix-ups | **Adopted, retargeted** with #89 (LIST clamp, `-65` on read error, DELETE `LDIRTY`, `fx_view` repair marking — all inside the same LT-regenerated cmd/emmc bins: lite LT cmd 7824 B, emmc lite LT 3908 B). | Store images only. |

**#89 sector math on LT (adopt, not gate):** LT card `0x720000` sectors
(device-measured twice); partitions end `0x3b7607` (table word-identical);
LT store `0x3C0000..0x3C8100` (device-validated); version region
`0x3C8100..0x3F0200` (641 files × `0x100`) ends before the picture store
`0x400000` (measured blank) and well inside the card; manifest `0x45fff0`
unaffected. **Feed constants proven on stock LT:** `BLOCK_DESC` LT twin
`0x2814F664` carries the exact upstream bytes `f0b5064697b00846`
(`check_host_stock` passes); `PRESET_OBJ` LT twin `0x2811B524` bytes
`32f098bc` (same `b.w` shape; the address is dsp_meter's already-proven LT
`PRESET_OBJ`). `VT` fits (`CAPBUF+RAW_BYTES 0x29FD9D2C ≤ VT 0x29FD9E00`,
`VT+0x19C ≤ TPLBUF`); no aligned stock-LT literal references
`SB+0x100..SB+0x1000` (6 unaligned mid-instruction false positives only).
Residual risk, stated plainly: the version range itself was **not**
device-scanned blank on this LT (neighbours were: store end, `0x400000`);
the flash protocol below scans it read-only **before** the first V5 flash
that could write versions. Existing v0.10.0 captures are untouched by the
region (volume 0 semantics unchanged).

### Conflicts encountered and resolutions (2 code, rest generated)

1. `partition_guard.py` — LT `INDEX 0x2811CCE4` kept; upstream
   `STORE_RESERVED` widened to `0x3F0200` adopted for both targets.
2. `unbound_info.py` — `MAX_TABLE 208` (upstream, for the `versions` key)
   adopted; LT variant machinery kept.
3. `nam_afb.py`/`m4/nam_afb.s` (LT store-bins commit) — upstream #89 feed
   (VT tables, `fd_types`/`fd_src`/`fd_vscan`) kept whole; LT guards added
   around the new `PRESET_OBJ`/`BLOCK_DESC` equates; `LT_EQUS` gained
   `PRESET_OBJ 0x2811B525`, `BLOCK_DESC 0x2814F665`; LT `STOCK` gained the
   `PRESET_OBJ` twin entry; `BLOCK_DESC` is LT-conditional. All other LT
   retargets (`BUSY 0x2818b470` via its later commit, boot hook `0x2811ae70`,
   `RC_DSP` records, `dsp_model_lock`→core `0x284ee4e0`) untouched.
4. `m4/look_panel.c` (LT Look A commit, #100) — pure adjacency: upstream
   `page_drawn`/`page_number` block and the LT `COMMAND_NODE`/`TITLES`
   `#ifdef LT_LOOK` block both kept; unconditional `draw()` call kept.
   LT `PACK_AT` (`0x284f0e34…`) and `picture_of_name` list-scoping
   (later commit) auto-merged clean against #100.
5. `look_a*.json`/`browse.json` + `look_panel*.bin` (Settings commit,
   picture-scope commit) — both sides had regenerated hashes. Took the
   upstream side to finish the replay, then **regenerated everything from
   the merged `look_panel.c`** (next paragraph); no binary was hand-picked
   as final.

### Regenerated artifacts (follow-up commits)

- Floor panels: `look_panel.py` plain + `--variants` (all 8 variant pairs
  + their `look_a_*.json` manifests via `write_nam_manifest`), then
  `browse_prebuilt.py --prebuild` (browse pair + `browse.json` inputs).
  Plain panel 10880 B (upstream #100 size), far 53276 B (+28 B = the LT
  picture-scope delta, matching variant deltas +24/+28).
- LT plain panel: `NAM_LT=1 look_panel.py` → `look_panel_lt.bin` (10820 B)
  / `look_panel_far_lt.bin` (53332 B) on disk (gitignored *.bin, as before;
  far tables extracted from the new Floor far bin).
- `look_a.json`: panel/far parts MD5 refreshed, `sources` recomputed via
  `stage_look.sources_md5()`; header/font/meter parts unchanged (verified
  identical MD5s); `boot_lt` preserved.
- LT store bins (`NAM_LT=1 nam_store.py --assemble --update-symbols`,
  `nam_afb.py` host LT): cmd lite LT 7824 B, emmc lite LT 3908 B,
  cmd LT 6772 B, emmc LT 3600 B, host LT 4188 B (+ symbol maps).
  `nam_title` LT and `unbound_info` LT variants reassembled byte-identical.
  Floor `--check` for store/AFB/title/info passes in both modes (the LT
  guard-only `.s`/`.py` changes do not move Floor bins).

### Verification

- `check_stock` on stock LT Entry 0 (`Helix_LT_v3.80.0_0x7d01f5efb.hxf`):
  `nam_store`, `nam_afb` (+ `check_host_stock` incl. the new feed
  constants), `screen_mirror`, `dsp_meter` all PASS; settings/mirror/meter
  behaviour covered by the script suites below.
- Script suites after: `test_unbound_info` (Floor and `NAM_LT=1`) OK,
  `test_screen_mirror` LT ALL PASS, `test_settings_lt` OK,
  `test_arm_guards`/`test_ir_title` PASS, `test_live_bulk` OK,
  upstream `test_tuner_trails` 627 cases OK (stock check skipped, no Floor
  stock here), `browse_prebuilt --check` PASS (fixes a pre-rebase failure).
- Pytest LT subset (`test_lt_emmc_probe`, `test_lt_emmc_write_probe`,
  `test_floor_lt_connection`, `test_floor_lt_bulk`, `test_lt_settings`,
  `test_lt_store_diag`): **52 passed, 1 skipped** before and after
  (the skip is `HX_LT_HXF` unset; with it set, `test_lt_settings` 2 passed).
- Pre-existing failures: `test_floor_web_build` ×3 (LT bins unlisted,
  references fingerprint) + `test_firmware_map` ×4 — same axes before and
  after; line-ref problems 447 → 450 (LT line shifts on the already-stale
  LT map; code-check problems unchanged at 11). Counts: before 8 failed /
  81 passed / 11 skipped (incl. the browse fresh-compile failure, now
  fixed by the regeneration); after **7 failed / 82 passed / 11 skipped**.
  Store-version/look-panel Floor-image tests (`test_store_versions`,
  `test_look_panel` settings tests, `test_fn_release` pins) need a Floor
  stock/image, unavailable in this env; they skipped or are inapplicable
  exactly as before the rebase.

### Rebuilt images (scratch/; KernelCheck PASS, `l6ia_verify` ALL OK, partition guard fits, container round-trip OK, live.json MD5 matches where a sidecar exists)

| Image | MD5 before | MD5 after | Why |
|---|---|---|---|
| plain | `d09f772f…` | **`d09f772fdb9c34ec83cd42151e716d13`** | byte-identical: no upstream commit reaches the plain path |
| plain+mirror | `65ac8f07…` | **`65ac8f07af70c51307b734ede1d4f6d3`** | byte-identical, same reason |
| plain store | `f2aae9db…` | **`c85671c692c2c928adc631135bf0baab`** | #89/#105 store bins (cmd 7824 B @`0x100113dc`, emmc 3908 B @`0x1001326c`, host 4188 B @`0x100141b0`, table 143 B @`0x1001520c` with `versions:1`) |
| mirror store | `4d82618d…` | **`5ec4f48696a6a26f428e684206da5015`** | same store change on the mirror base (table 150 B) |
| ART_LOOKA_V5 (new) | V4 `5312c3be…` | **`f92f5800df0f1102f409812661024e2f`** | V4 recipe on the new base, plus upstream #100 page-number fix, #89/#105 version store/feed, LT picture-scope (carried); seg1 ends `0x10090f84` (124 B below reserve); incorporates #89, #91 (refused — no trails wrapper in image), #92 (tool only), #100, #102/#103 plumbing, #105 |

V5 base recipe (unchanged switch set): store set + `NAM_SCREEN_MIRROR=1`
`NAM_DSP_METER=1` `NAM_FOCUS_VIEW=1` `NAM_EMMC_ART=1`
`NAM_SPLASH=<unbound_boot_lt.png>`, `--lt`, then `NAM_LT=1 LOOK_COMPILE=1
stage_look.py` on top. No switch-set change was needed upstream.

### V5 flash + test protocol (device; recovery rehearsed first)

1. Read-only pre-scan (fresh boot, editor closed): confirm the version
   range `0x3C8100..0x3F0200` blank-ish via the LT eMMC probe (`scan`
   samples) — abort if it holds LT data (it should be all zero on a unit
   that never ran a version store). Existing captures (volume 0) must
   still list/play afterwards regardless.
2. Flash V5 (`f92f5800…`) with recovery rehearsed (FS 6+12 + stock LT
   file), non-NAM preset loaded first, editor/updater closed at flash.
3. Settings: Global Settings > Unbound page numbers — enter Unbound
   ("Page 1 of 6"), back to Displays: the stale page text must be gone
   (#100). Change a setting, reboot, confirm persistence. Check the
   editor's identify now carries `store.versions == 1` if the editor
   shows it.
4. NAM: `NAM_Test` listen (existing captures play; Put a new capture,
   reboot, confirm it still plays — the new feed's per-DSP picks).
5. Pictures: model list (amp pictures are the **right** gear — the
   list-scoping fix), Focus View visible; tuner spot-check with Trails on
   in a path1→path2 preset (stock behaviour expected: **no** trails fix
   on LT — trails will still cut; that is the refused #91, not a
   regression). Input meter: `Re-amp Src (USB 7)` = Guitar check stands.

## Phase 1: plain NAM A2 Lite + editor command 0x4f (built)

`build_floor2.py <stock LT .hxf> --lt` builds the plain 2-NAM-per-DSP image
(nam_floor5, cost 3600) with 0x4f, KernelCheck PASS, `l6ia_verify` ALL OK.
LT constants: heap A −0xa words, heap B and the free tail −0xe, primitive
0x128's PM handler −7 words, Table 1 code +0x6998, Table 2 +0x5a8,
browser/subcategory +0x6998, cave/seg0 `0x100112A8`, guard trampoline
`0x2813BA08` and returns +0x6998/+0x6b44..48, title sites with the relay
dispatcher (site A is 2 mod 4 on the LT), segment 1 −0x20, partition-table
index `0x2811CCE4` (records word-identical to the Floor's).

0x4f (`unbound_info`, LT variant `m4/unbound_info_lt.bin`, `UI_MF=0`):
REGALL `0x280eeb3c`, REGISTER `0x280ee744`, WRITER/PREFIX_LEN/PREFIX
`0x280edb18/3c/60`, PREFIX_RESET `0x280edb84`, REPLY_HEAD `0x280edbc8`
(all Floor +0x5a8, exact stock bytes; the getters' stream offsets −8/−0xc/−0x64
confirm the roles), REGALL_A/B `0x280f0ad0`/`0x280f074c` (the trampoline's two
`bl` targets), REGALL_REST `0x280eeb46`, LOCK/UNLOCK `0x10089128`/`0x10089148`
(seg1 −0x20, exact patterns), NO_PARAMS `0x280f7df4` (a stock-used
`movs r0,#0; bx lr` leaf: semantics identical to the Floor's check, identity
as the Floor twin unproven but immaterial). No `mf`: the LT manifest sector
is not proven (Phase 3); the editor handles a missing `mf`.

## Phase 2: kernel variants (smoke-built for LT, all pass)

Same `--lt` build with the variant's switches in the environment (all other
stages identical; KernelCheck and `l6ia_verify` inside each build):

| Variant | Switches | Result |
|---|---|---|
| NAM Pedal | `NAM_PEDAL=1 NAM_PAIR=1 NAM_NOSENT=1` | builds, MD5 `f8e2c523c9003036166e065d0ea999b5` |
| Lite16/Lite14 layers | above + `NAM_LAYERS=1` | builds, MD5 `788f94606bb25912b9d96568526ac6c2` |
| PAIR cost | `NAM_PAIR=1 NAM_NOSENT=1 NAM_DSP_COST=3250 NAM_LB_B0=2` | builds, MD5 `ea1c9ed2c045a1694c3d61c1347dc129` |

No Floor-only constants remained in these paths: the variant code is SHARC
asm over `nam_floor`/`nam_floor2` regions (retargeted) and Entry 4/5 model
work by name (the LT's model DB differs only in models 0/1). Preset ids
768/516/572 are free on the LT too (asserted in `stage_main.tables`).
Not statically verifiable: per-variant DSP cost calibration and sound on LT
hardware (the Floor numbers are carried over).

## Phase 3: NAM store / manifest on LT: NOT proven, not implemented

Candidates, with static evidence:

- The LT partition table is the Floor's word for word (records verified in
  stock LT Entry 0, index `0x2811CCE4`): partitions end at sector `0x3b7607`
  on both. So the Floor store areas are outside every LT partition too:
  capture store `0x3c0000..0x3c8100` (`nam_store.BASE_SEC..END_SEC`),
  picture store `0x400000..`, manifest `0x45fff0` (8 sectors).
- LT eMMC read/write are at the **same** addresses as the Floor's
  (`0x1000504c` / `0x10005194`, disassembled: card struct `0x10080000`,
  block shift at +0x248, sector-count bounds check at +0x250, the “lock”
  call at +0x50 in both). The firmware itself bounds-checks every transfer
  against the card's sector count.

Load-bearing unknowns (device-side, cannot be settled from the images):

1. The LT card's sector count (runtime word at card struct +0x250). The
   Floor's `0x760000` was read from one Floor unit; an LT may carry a
   different eMMC. Sectors `0x3c0000`/`0x45fff0` must be inside the LT card.
2. Whether sectors past `0x3b7607` are blank/unused on a stock LT. On the
   Floor this was sampled (~80 points read blank, 2026-11-14). LT stock
   Entries 11–14 differ from the Floor's, so LT-specific data past the
   partitions cannot be excluded statically.
3. `stage_store`'s remaining Floor sites (boot hook, tables-in-SDRAM hole
   allocator on the LT's Entry 2 copy, the store modules' other firmware
   calls) each need LT twins; none were located in Phase 3.

The probe itself is now built (below, “Screen mirror / poke channel” and
`auto/floor_emmc_lt.py`). What it still cannot settle statically, and what
gates the next step, is exactly unknowns 1–2 above, answered on the device:

**Device-side run order (read-only; do not skip steps):**

1. Install the LT plain+mirror image (`Helix_LT_v3.80.0_NAM2_INFO_MIRROR.hxf`,
   MD5 `71cf4b532c92d60fc87cf8189df653fc`) with Line 6 Updater in Offline
   Mode. First confirm the unit and the mirror work (screen in HX Edit
   Unbound / `auto/floor_mirror.py`) and that stock recovery works
   (footswitches 6+12 at power-on, then the stock LT file) **before**
   trusting any probe result. HX Edit closed (or the HX_LINK bridge).
2. `python auto/floor_emmc_lt.py sectorcount` — expect a count ≥ `0x45fff8`
   (the manifest must be inside the card). Abort the store plan if smaller.
   The tool first refuses unless the SDRAM window's top 64 KB still holds
   the boot pattern; a refusal means stop and rethink the window, not retry.
3. `python auto/floor_emmc_lt.py scan` — defaults `0x3b7606` (control: the
   last partition sector, expect DATA), `0x3b7607`, `0x3c0000`, `0x400000`,
   `0x45fff0`, 64 sectors each, blank-00/blank-ff/DATA with MD5. Also scan
   neighbours the results suggest (e.g. `0x3c8100`, sectors just below
   `0x400000`) before concluding any range is unused.
4. Only if 2–3 show the card large enough and the candidate ranges blank:
   a manifest-sized write probe (a separate, reviewed step — not in this
   tool): write 8 sectors at `0x45fff0`, read them back through READ, then
   clear them. Only after that, enable `mf` in the LT 0x4f and consider the
   0x13 store retarget (unknown 3 remains either way).

Until a write probe is reviewed and run, the LT 0x4f sends no `mf` and
there is no 0x13 store on LT.

## Screen mirror / poke channel for LT (built)

`screen_mirror.py` LT variant (`m4/floor_mirror_lt.bin`, same size/symbols as
the Floor's; Floor binary byte-identical): registers 0x52 (mirror), 0x51
(remote input) and 0x50 (peek/poke, `fm_peekset` incl. the live poke). LT
twins, all by exact pattern/semantics in stock LT Entry 0: the editor cluster
as 0x4f's (REGALL `0x280eeb3c` +0x5a8, REGISTER `0x280ee744`, WRITER/PREFIX_LEN/
PREFIX `0x280edb18/3c/60`, RESET `0x280edb84`, REPLY_HEAD `0x280edbc8`,
REGALL_A/B `0x280f0ad0/0x280f074c`, LOCK/UNLOCK `0x10089128/0x10089148`);
POST `0x2808b4fc` (exact 8-byte pattern `f8b505461148124e`, unique);
CLOCK `0x10009bec` (exact pattern, `movs r0,#1; b.w` timer read);
SLEEP `0x100896fc` (seg1 −0x20, exact pattern); FB0 `0x285accd8` (the caller
of the seg0 LCD init at `0x10003360` via its PLT slot: struct field +0x54,
with 800×480 in the same struct). Not built for LT: the spy variant
(POST_A/POST_B literals unproven; `NAM_MIRROR_SPY` is refused under `--lt`).
LT unicorn test (`test_screen_mirror.py` under `NAM_LT=1`) passes: registration,
frames, peek window, live poke, remote input.

`auto/floor_emmc_lt.py` is the read-only probe above: LT PID `0x424A` through
a shared `hx_ctl.HxCtl` into the unchanged `floor_poke`/`floor_peek` (byte-by-byte
poke, no bulk/live.json needed), LT READ `0x1000504c`, card struct `0x10080000`.
Window SDRAM `0x29C00000..0x29C60000` (stub `0x29C02000`, buffer `0x29C20000`),
measured on a real LT 2026-12-21: the Floor's window (`0x29F00000..`) does not
work on the LT — its guard region holds a deterministic boot header word
(`0xD5555555` at `0x29F53880`), so the pattern check always refuses there. A
post-boot bad-word map of the LT's SDRAM (313 non-pattern words total) picked
this window (guard, stub and buffer areas clean); run the probe soon after a
power-on, because the pattern decays with runtime (18 bad words in a 768 KB
frame fresh after boot, ~20k single-bit flips after hours). The tool
runtime-refuses unless the never-written top 64 KB
(`0x29C50000..0x29C60000`) still holds the boot pattern; a refusal means reboot
and retry promptly, not poke anyway. Measured on two fresh boots (preset 1A):
card sector count `0x720000`, and `0x3b7606`/`0x3b7607`/`0x3c0000`/`0x400000`/
`0x45fff0` all blank (64 sectors each), sector 0 reads DATA as a sanity control.
`sectorcount` copies
card+0x250 into the buffer with a stub (peek windows reach SDRAM only; the
card struct is in local SRAM). There is no write function and no eMMC write
address in the tool (tested). Offline tests: `tests/test_lt_emmc_probe.py`
(fake poke/peek over a fake card: sectorcount, read, scan classes, past-end
error, dirty-window refusal, no-write-path).

## Phase 3a/3b/3c progress (2026-12-21, static; no device interaction this round)

**3a write-probe tool (built, offline-tested, RUN on device 2026-12-21: write path proven).**
`auto/floor_emmc_lt_probe_write.py` (separate from the read-only probe, which
stays read-only): reuses `LTProbe`'s poke/peek path; asserts fresh-boot guard
clean, sector count re-read ≥ `0x45fff8`, manifest sectors all-zero, write
clamped to `[0x45fff0, +8)` — all before any eMMC write. Writes the documented
pattern (`0x4C540000 | s<<8 | i`), read-back compares (mismatch: left on card,
reported, not zeroed), then zeros and verifies. `--dry-run` does asserts+plan
only. Offline: `tests/test_lt_emmc_write_probe.py` (8 tests, fake card) +
read-only probe tests still pass. **Run on device 2026-12-21** (fresh boot,
preset 1A, HX Edit closed): `--dry-run` passed all asserts, then the real run
wrote the pattern through the firmware WRITE, read it back byte-identical
(md5 `9e181642…`), zeroed the 8 sectors and verified all-zero — the LT eMMC
write path is proven end-to-end and the manifest sectors are restored blank.

**3b `mf` enabled for LT (implemented, device-validated 2026-12-21).**
MFBUF research: a pool-referenced literal scan of stock LT Entry 0 finds no
aligned SDRAM buffer references at/above `0x29830000` except the stock-globals
cluster ending ~`0x2982b8b0` (the Floor's sdram-top boundary `0x29822b44`
relinked, +~0x6900; single odd refs above are data/false positives, examined).
The Floor's MFBUF sits in that same unreferenced top region. For the LT the
chosen buffer is `0x29C04000`, inside the device-measured pattern-clean probe
window frame (`0x29C00000`) and clear of the probe's stub/buffer/guard writes;
the manifest sector `0x45fff0` and card `0x720000` are device-measured. LT
`unbound_info` now assembles with `UI_MF=1` + that MFBUF (308 B, same symbols
as base); LT unicorn test passes incl. the manifest read into MFBUF. New
images: plain `d09f772fdb9c34ec83cd42151e716d13`, plain+mirror
`65ac8f07af70c51307b734ede1d4f6d3` (both KernelCheck/`l6ia_verify`/partition
guard/round-trip OK). **Device-validated 2026-12-21:** the plain+mirror `mf`
image (`65ac8f07…`) was flashed; the 0x4f reply now carries `mf` (4096 B)
parsing as state `none` (blank manifest, as expected after 3a zeroed the
sectors), `identify: true`; the editor's own `floor_firmware.detect()` answers
from the unit (`source=floor`, NAM A2 Lite 3600, `store=None` until 3c). The
user's settings have `floorFirmwareAsk` back on. A long-session soak (repeated
identifies across preset switches) remains a worthwhile extra check, but the
MFBUF evidence (literal scan + measured-clean window + two device identifies)
holds so far. The user cleared the migrated User IR slots afterwards
(2026-12-22) — the NAM captures now live only in the store (and the PC
library), the IR slots are free for real cab IRs.

**3c store groundwork (constants proven, build not wired).** Every `nam_store`
FW site has a unique exact-pattern LT twin in stock LT Entry 0: RJFS×6 + CRC
at Floor+0x6b08, memcpy/memset in the seg2 tail, mutex veneers by their LT
lock literals (lock `0x2815d100`, unlock `0x2815d2b8`, try `0x2815d480`),
reply writers at editor-cluster +0x5a8, micros/register as Phase 1, EMMC
read/write at the same VAs (LT sha256 pairs computed). `nam_afb` boot hook:
BOOT_FUNC `0x2811ae24`, BOOT_CALL `0x2811ae6a`, BOOT_SITE `0x2811ae70`
(identical 8 tail bytes). `stage_main`'s tables-in-SDRAM copy: LT Entry 2 copy
`(0x28000000, 0x2807bd98)`, MD5 `4c43964b…` verified against stock. Implemented
as `NAM_LT`-conditional constants in `nam_store.py`/`nam_afb.py`/`stage_main.py`
(verified: `check_stock` passes on stock LT; Floor constants unchanged).
Not located at that point: `IR_MUTEX_A`, `RC_DSP` records, `REPAIR_BLOCK`,
`nam_title`'s join sites, and most of `nam_afb.STOCK`. Store module bins were
**not** split for LT yet (`nam_store.assemble` refused under `NAM_LT`); the
store stayed refused under `--lt`. (Superseded by the next paragraph.)

**3c complete (static): store-on LT image built.** Remaining twins found by
pattern+semantics: `RC_DSP` `(0x28162abc, 0x2816cf64)` (bring-up passes both to
the record fn; exact Floor 0xA4A8 spacing), `IR_MUTEX_A 0x28196c5c`
(moderate-high confidence: the mutex locked around the 128-slot IR table copy
in stock IR code, lock/unlock pair — the one constant implemented on
semantic evidence rather than an exact-pattern delta), `nam_afb.STOCK`
(app/busy getters `0x28093508`/`0x28093514` + literals, `dsp_model_lock`
`0x28144fd4` → core ptr `0x284ee4e0`, cork/lookup/release/upload and
`dspCtl_msg11` unique seg0 hits at the −0x5c8 seg0 delta, `ui_addListenerNamed`
`0x2808c228` on prologue+name-copy semantics); `nam_title` joins
(NAMED_JOIN `0x280ac816`, EMPTY_JOIN `0x280ac93e` — beq target with exact
empty-text semantics) and `ir_title` EMPTY/B_REDRAW/CTX_FN/PARAM_FN.
Not located: the DSP client vtable's msg11 slot instruction and
`REPAIR_BLOCK` (test-counted, never runs; neither is on the store-on path).
LT bins built (`nam_store` cmd/emmc +lite LT, AFB host LT, `nam_title` +lite
LT, info LT-FN6c with the store table; `--check` passes for both targets,
Floor bins byte-identical). `--lt` allows the store switch set
(BUILD: `NAM_STORE_CMD/EMMC/TABLES_SDRAM` + lite set; incomplete sets refuse
cleanly in `stage_store`). Images (KernelCheck/`l6ia_verify`/partition
guard/round-trip OK): plain store **`758d7fb5c30ed2464caa9f8499e8e3b5`**,
plain+mirror store **`4aa8582598420836f5d1699ea403a2e0`** (placement in the
cave hole: cmd `0x100113dc` 6052 B, emmc `0x10012b80` 3356 B, host
`0x1001389c` 3392 B, table `0x100145dc`, title `0x100146dc`, boot hook
`0x2811ae70 → 0x100143a1`, nc_feat 9; hole 55312 B with 40748 B free below
the info/filter rooms; Entry 2 unchanged at 5360 B spare). Non-store LT
images unchanged (`d09f772f…`/`65ac8f07…`). **Device test pending** (see
roadmap): flash, editor Put on Floor, play, reboot, confirm survival.

## Store silence diagnosis (2026-12-21, static; device diag prepared, not run)

Symptom: 0x13 ops verify 17 migrated captures, `presetUsage` sees slot 119,
but no store capture plays (same captures played from IR slots on IR-mode
builds). Ranked hypotheses after static analysis:

- **Ruled out:** boot-hook placement (LT boot func head pattern unique, site
  at head+0x4C with identical tail bytes, single app-init caller, trampoline
  + `afb_ncinit` word verified in the built image); `ui_addListenerNamed`
  candidate `0x2808c228` (21 stock callers; body copies the name to
  listener+0x11, checks class byte +0x10 ≤ 6, inserts into the per-class list
  — exactly the struct `afb_init` fills; stock registrations in the
  APP_STARTED setter fn use it identically); APP_STARTED/BUSY addresses
  (setters write 1 to both in LT boot code); kernel pool variant
  (`pool_entry2_check` asserted at build); record format (editor verified
  through the same core; header words sane); SB placement (`0x29FC0000` is
  above the LT stock top ~`0x29830000`, no aligned references there).
- **Prime suspect: the boot hook does not fire (or `afb_boot` bails on
  `r4 < 0`)**, so `nc_init` never runs: `SB_MAGIC`/`SB_FN_LITE` stay zero,
  `fd_on` false forever, feed dead — while editor ops still work because
  host ops mount lazily (`store_idle`'s own comment). Indistinguishable
  statically from: APP_STARTED staying 0, listener registration failing at
  runtime, DSP capacity/valid words making `fd_cap`/`fd_rec` refuse, or
  `IR_MUTEX_A` try-locks always busy in the feed path. `auto/lt_store_diag.py`
  (read-only, offline-tested) reads SB state, flags, listener struct,
  `nc_boot`, DSP record cap/valid/count, `IR_MUTEX_A` and slot 119's header
  in one fresh-boot run (preset 1A, editor closed) and discriminates:
  `MAGIC=0` → boot hook; `APP_STARTED=0` → tick gate; listener handler
  mismatch → registration; capacity/valid bad → `fd_cap`/`fd_rec`;
  `TREADY=0`+DIRTY → idle classify; mutex owner stuck → IR_MUTEX_A.
  No fix was statically provable this round; no image change. (Resolved in
  round 2 below.)

**Round 2 (device diag run, then static): root cause proven — BUSY byte was
the wrong neighbour.** Diag readings (fresh boot, `4aa85825…`): SB_MAGIC/FN_LITE/
MOUNT/TREADY all correct, APP_STARTED=1, listener exact, `nc_boot="BOOT"`,
both DSP capacities already capped to POOL_CAP (`0x3bca80`, so `fd_cap` ran
and RC_DSP records are right), counts 770/848 entries, valid=1, IR_MUTEX_A
free, LDSP=`0x101` (both capped, neither flag-table-cleared). Slot 119's
sector is the rJFS record area (`len 0x2080` = HDR+8192 ✓, seq 1); the CE
header sits at +0x18 in the current copy, which the editor's verified
read-back already proved. The gate that never opens is in `fd_msg` →
`core_enter`: it requires the BUSY byte == 0, and our LT host bin read byte
`0x2818b471` — a never-cleared init latch (setter `strb 1` only, no clearer,
measured 1 at idle). The real busy byte is its neighbour **`0x2818b470`**:
getter at `0x2809352c` plus a set-value accessor at `0x28093550` whose
callers set 0/1 around work (textbook busy guard). With 471 baked in,
`fd_msg` always returned core-busy: CLEAR never sent (LDSP cleared bits
stayed 0), feed starved, total silence — while editor ops (no `core_enter`)
worked. Fix: `LT_EQUS` BUSY `0x2818b471 → 0x2818b470` (and the STOCK busy
getter/literal), LT host bin rebuilt, diag tool now reads both bytes. New
images (KernelCheck/`l6ia_verify`/partition guard/round-trip OK): plain
store **`f2aae9db3be0cc10f5be7d011ac09be0`**, +mirror store
**`4d82618dc802b8b1fcd3439927316448`**; non-store images unchanged
(`d09f772f…`/`65ac8f07…`). **Device retest pending:** flash the +mirror
store image, fresh boot, editor closed → diag should show LDSP with cleared
bits (`0x505`) within seconds, then Put/play/reboot as before.

**Round 5 (IR-kernel DIAG image built, device A/B pending).** Bypass:
`HX_LT_DIAG_IRKERNEL=1` + `NAM_LT=1` relaxes only the `NAM_LITE_POOL` term of
`stage_store.rule()` (loud DIAG print; default builds unaffected — all four
production MD5s rebuilt byte-identical: plain `d09f772f…`, +mirror
`65ac8f07…`, plain store `f2aae9db…`, +mirror store `4d82618d…`).
Diag image `Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_IRKERNEL_DIAG.hxf`
MD5 **`bec2b4139d0bd49359e6e882cbe7e5c1`** (scratch): same ARM store modules,
placements and 0x4f store table as the pool build; Entry 2 carries the IR
kernel (IR_FLAG immediate ×6, POOL_FLAG absent — mirrored check on the pool
image shows POOL_FLAG ×1), same Entry 2 size/room (0x7eb10, 5360 spare).
Recipe: store switch set as round 4 minus `NAM_LITE_POOL`, plus
`HX_LT_DIAG_IRKERNEL=1`, `NAM_SCREEN_MIRROR=1`, `--lt -o <name> …DIAG.hxf`.
**A/B protocol (do not clear IR slots first — captures must still be in
slots 40/111–119):** flash with recovery rehearsed, preset without NAM during
flash, editor closed at flash time; boot NAM_Test (setlist 3, preset 40,
Model 119) and listen. Plays → pool read path confirmed at fault (DSP cache
base/descriptor hunt next; the IR copies then get cleared only after the
pool path works). Still silent → fault is wider than the pool (kernel
placement/block path on LT; compare Entry 2 placements and Model semantics
next). Suite after the bypass: all established tests pass (probe subset 64).
**Device result 2026-12-21: PLAYS.** With the DIAG image flashed (IR slots
untouched), NAM_Test sounds and NAM amp switching works — the pool read path
is confirmed at fault (DSP cache base/descriptor, prime suspect
`CACHE_BASE=0xEE64FC` carried over from the Floor DSP program). The diag
image's feed still pushes to the pool (diag: LCNT=70/LFAIL=0/LDSP=0x505);
the IR kernel ignores it. Warning: on the DIAG image the editor's Put on
Floor still targets the store (silent) — newly put captures do not play
until the pool path works; the migrated captures play from their IR copies.
Next hunt: the LT DSP cache-manager base (msg11 handler / flag-check sites
in LT Entry 2), then a production store image with the corrected base.

**Round 6 (static): LT cache base not derivable with available tooling; no
production change.** Searches in stock LT Entry 2 (swapped payload):
imm24 BE/LE ±0x800 around `CACHE_BASE 0xEE64FC` (nothing within ±0x20, no
value with ≥3 hits near it), u32LE data words in the same window (none),
neighbours ±64 B of all `0x400000` words (DSP insn words only, no base+size
descriptor), IR_FLAG-relative deltas (`CACHE_BASE−IR_FLAG`, `POOL_FLAG−IR_FLAG`,
`POOL_CAP`, cache-end truncated — all absent), and Heap C end `0xED7000`
(present ×1, same value) with Heap 6/7/IR immediates at identical Floor
values in the manager-init region (`0x297318`, `0x2af64c`, `0x2af982`).
Conclusion: every DM layout anchor that *is* present matches Floor, so the
cache base is most likely also unchanged — which moves suspicion from the
base constant itself to how the LT DSP program maps/exposes the cache
window (page/bank configuration set at DSP init, not locatable without a
SHARC disassembler; ssim.py's decoder is execution-bound and no linear
disassembler exists in the repo). The kernel side is fully determined by
`nam_floor.py` constants (`POOL_FLAG=CACHE_BASE+POOL_CAP`, `POOL_TOP`
arithmetic identical both targets; `pool_entry2_check` passed). **Cheapest
decisive experiment (recommended, one flash):** a beep-diag pool kernel —
patch the pool kernel's flag check to beep the slot-119 flag word's value
(1/2/error beeps via the existing beep infrastructure, nam_floor5d-style) in
an otherwise production store+mirror image. Flag reads 0 → kernel-side base/
window wrong (then a Δ sweep on POOL_FLAG/TOP, candidates −0xA words (heap A
DM delta) first, is the follow-up); flag reads nonzero but silent → data
placement/format (manager offset semantics). Building that kernel variant is
next round's work; do not guess-patch production constants on current
evidence.

**Round 7 (beep-diag kernel built, device listen pending).** No new kernel
code: `HX_LT_DIAG_BEEP=1` (LT-scoped, store builds only) selects the existing
`nam_floor5d` beep kernel in `build_floor2.py` (same selection point as the
`--diag` test image; `NAM_DIAG=1` set early, so KernelCheck is skipped by the
established diag precedent — the beeps replace silence by design, and the
build's `pool_entry2_check` still ran and passed: "n_chk reads R1 = 0x12a2f7c,
R2 = 0x12a37fb"). Image `Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_BEEP_DIAG.hxf`
MD5 **`f010b75633f28473bf2713ab1d289615`** (scratch): production ARM modules/
placements/0x4f table identical, Entry 2 0x7ece0 (4896 B spare vs 5360).
Beeps (nam_floor5d SLOW_BEEPS): short 1.5 kHz beeps ~0.5 s apart, repeating
the first failure since boot, ~1.4 s pause between repeats:
**5 beeps** = no model (pool flag check failed: kernel-side base/window
wrong); **9 beeps** = ran the model but output exactly 0.0 (flag read OK,
data placement/format wrong); **1/2/4/6/7/8** = DMA/channel failures during
load/play; **normal amp sound, no beeps** = capture plays (pool path works —
then the production image's silence would implicate its kernel specifically,
but the kernels differ only by the beep patches, so this outcome would point
back at a production-build-specific difference); **no beep + silence** =
kernel not called for the block. Protocol: flash with recovery rehearsed,
load a non-NAM preset first, editor/updater closed at flash; then fresh boot
→ NAM_Test (Model 119) → listen and count. Volume down first (beeps can be
loud). Report the beep count/pattern and whether amp sound follows. All four
production images rebuilt byte-identical after the bypass (`d09f772f…`,
`65ac8f07…`, `f2aae9db…`, `4d82618d…`); suite green (probe subset 64).

**Round 8 (device beep result + static derivation attempt).** Device
(beep-diag `f010b756…`, NAM_Test): **5 beeps** (+1 quieter) = nam_floor5d
code 5, "no model": the kernel's pool flag check read flag word 0 for slot
119. That rules in a kernel-side flag-read miss (base/window/descriptor) and
rules out data-format-only faults (those reach code 9 or play garbage).
Flag-check site located precisely (`tools/sharc/nam_multi_kernel.asm`
n_chk, lines 311-324): `R1 = IR_FLAG; R1 += R0 (Model−1); I3 = R1;
R1 = DM(0, I3); if 0 → n_none`, then `IR_TOP + (Model−1)<<11` sig checks
(0.5 / 3.0 / 1871/1024). In the pool build IR_FLAG/IR_TOP are
`POOL_FLAG=0x12A2F7C` / `POOL_TOP=0x12A37FB` (from `CACHE_BASE=0xEE64FC` +
`POOL_CAP=0x3BCA80`); the LT kernel blob carries the same immediates
(build-time `pool_entry2_check` confirms exactly those two words differ from
the IR kernel). Host side agrees by construction (push offsets are
cache-relative; manager adds its own base). Searches for the LT manager base
in stock LT Entry 2, all empty: imm24 BE/LE ±0x800 around `0xEE64FC`,
u32LE data words in the window, ±64 B neighbours of all `0x400000` words,
IR-relative deltas and cache-end/gap immediates. Every DM layout anchor that
*is* present matches Floor (`0x297318` Heap6, `0x2af64c` Heap7, `0x2af982`
IR_FLAG ×5, `0x328000`/`0xed7000` Heap C in the manager-init region), so the
base is most likely *computed* (page/bank setup) rather than a literal —
not derivable without a SHARC disassembler (none in repo; ssim's decoder is
execution-bound). **Recommended single experiment (next round, one flash):**
a multi-probe beep kernel (nam_floor5d + one patch at the n_chk flag load,
gated on Model−1 == 118): try flag bases {current 0x12A2F7C, −0xA words
(heap-A delta), −0xE words (heap-B delta)} in order; first nonzero sets
DIAG = 21/22/23 (that many beeps, repeating) then jumps n_none; none →
existing code 5. Read: 21 = flag present at current base (data-side fault —
next: TOP/format), 22/23 = base found (patch production `CACHE_BASE` by that
Δ — kernel and pool constants only, host offsets are cache-relative and
unaffected), 5 = none of the three (window/page configuration hunt next).
Do not guess-patch production on weaker evidence.

**Round 9 (multi-probe beep kernel built, device listen pending).**
`nam_floor5mp.py`: nam_floor5d + one patch at the n_chk flag load
(`nam_multi_kernel.asm:311-316` region), gated on Model−1 == 118 (slot 119):
try `POOL_FLAG`, `POOL_FLAG−0xA` words, `POOL_FLAG−0xE` words (DM word
units) in order; first nonzero sets DIAG 21/22/23 and jumps via `m_fail`
(first-failure latch, nam_floor5d idiom); none → existing code 5. Other slots
unchanged (`mp_keep`). Selection: `HX_LT_DIAG_MULTIPROBE=1` + LT + store
switches (loud DIAG banner; `NAM_DIAG=1` early). `pool_entry2_check` adapted
for the diag variant only (probe loads are n_chk's own instruction; the
−10/−14 are separate arithmetic — accepted imm24 pairs documented in code;
production check unchanged). KernelCheck skipped per diag precedent (the
probe reads DM words the simulator does not populate with pool data; the
check's equality proof is the adapted pool_entry2_check above). Image
`Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_MULTIPROBE_DIAG.hxf` MD5
**`bc5ca3efda50b80887662f7033115378`** (scratch): production ARM modules/
placements/0x4f table identical, Entry 2 0x7edac (4692 B spare vs 5360),
`l6ia_verify` ALL OK, partition guard fits, round-trip OK. Production images
rebuilt byte-identical (`d09f772f…`, `65ac8f07…`, `f2aae9db…`, `4d82618d…`);
suite green (probe subset 64). **Listen protocol:** flash multiprobe image
(recovery rehearsed, non-NAM preset first, editor/updater closed at flash,
volume down — 21–23 beeps at ~0.5 s spacing ≈ 12 s, repeating) → fresh boot →
NAM_Test (Model 119) → count beeps. **21** = flag present at current base
→ data-side fault next (TOP/format/manager offset). **22** = base −0xA words
(heap-A delta): patch production `CACHE_BASE` by −0xA (kernel constants
only). **23** = base −0xE words (heap-B delta): same fix at −0xE. **5** =
none of the three → window/page hunt or DSP disassembler project. Report
the count (+ any amp sound, expected none).

**Round 11 (static root-cause fix — `LT CACHE_BASE = 0xEE62C0` found in stock Entry 2; probe2 superseded).**
Extracting the stock LT Entry 2 copy (`seg2`, MD5 `4c43964b…`) and properly unpacking SHARC `tag=5` 48-bit instructions across 32-bit LDR word boundaries (`((w[k] << 16) | (w[k+1] >> 16))`) reveals the entire LT resource-cache manager (`0x27518..0x27e04`):

- **`CACHE_BASE = 0x00EE62C0`** (4×: `0x27620`, `0x277a0`, `0x27db8`, `0x27e04`; **−0x23C / −572 words** below Floor's `0x00EE64FC`; 16-word aligned)
- `CACHE_WORDS = 0x00400000` (4×: `0x27588`, `0x275fc`, `0x2778c`, `0x27d70`)
- `CACHE_BASE + CACHE_WORDS = 0x012E62C0` (5×: `0x27518`, `0x27738`, `0x27888`, `0x27980`, `0x27cac`), plus `+0x400 = 0x012E66C0` (5×) and `+0x800 = 0x012E6AC0`
- Base construction at `0x277a0..0x277c4`: `0x00ED9000 + 0x0000D2C0 = 0x00EE62C0`

**Why earlier static scans missed it:** in SHARC LDR `tag=5` blocks, a 32-bit immediate inside a 48-bit instruction is split across two consecutive 32-bit words (e.g. `0x0f1400ed` / `0x70001114` for `0x00ED7000`), so raw contiguous byte scans in `scratch/lt_cachebase_scan*.py` never saw `0x00EE62C0` (or even `0x00ED7000`). In addition, `lt_cachebase_scan.py` searched only ±0x800 around `0xEE64FC` and `lt_cachebase_scan3.py` had its `BE`/`LE` byte-order logic swapped.

**Why round 9 (`multiprobe`) beeped 21 @119 and 5 @126:**
- LT **`POOL_FLAG`** = `0xEE62C0 + 0x3BCA80` = **`0x12A2D40`** (Floor: `0x12A2F7C`)
- LT **`POOL_DATA`** (slot 1) = **`0x12A2DC0..0x12A35BF`**, **`POOL_TOP`** = **`0x12A35BF`** (Floor: `0x12A37FB`)
- Floor's `POOL_FLAG + 118` (`0x12A2FF2`) lands at offset `0x232` *inside LT slot 1's audio data*, so `multiprobe`'s `!= 0` check hit nonzero capture data and gave a false-positive **21**; Floor's `POOL_TOP + (118<<11)` missed Model 119's real top by `+0x23C` words, failing the sig check on every slot (code 5 on beep-diag, total silence in production).

**Fix:** `nam_floor.py` now sets `CACHE_BASE = 0xEE62C0 if LT else 0xEE64FC` and updates the end assertion to `0x12E2DC0 if LT else 0x12E2FFC`. ARM-side modules (`nam_afb.py`/`nam_afb.s`) use only cache-relative offsets (`POOL_CAP = 0x3BCA80`, `POOL_DATA = POOL_CAP + 128`) and need **no change**. `probe2` (`3fea5651…`) is superseded — no need to flash it. *(Future Phase 8 note: NAM Full's `MODEL_BASE` / `fn6c_checks.py` reserve bounds will shift by the same −0x23C words to `0x12E2DC0..0x12E62C0`.)*

**Rebuilt image (device-validated 2026-12-21: PASS):**
- `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_EE62C0.hxf` — MD5 **`9799a81e4bda2795315ec61a5909fdf0`** (payload `4f480ba54fe0b30186b82d4af5a8ec2b`).
- Verified offline: `KernelCheck` PASS (steady mean 34,877), `pool_entry2_check` confirms `n_chk` reads `R1 = 0x12a2d40`, `R2 = 0x12a35bf` (IR slots `0x2af982`, `0x2b0201`), Entry 2 `0x7eb10` B (5,360 B spare), `l6ia_verify` ALL OK, partition guard fits, `test_arm_guards.py` PASS, `test_ir_title.py` PASS, `test_lite_pool_wiring.py` PASS (6/6), Floor `nam_floor.py --check` PASS.
- **Device result 2026-12-21: PASS.** Both existing NAM store captures and **newly added profiles** play on the Helix LT.
- **Cleanup:** removed the temporary diagnostic scaffolding now that the store + Lite pool work on hardware: `HX_LT_DIAG_BEEP`, `HX_LT_DIAG_MULTIPROBE`, `HX_LT_DIAG_PROBE2` (`build_floor2.py`, `stage_kernel.py`), `HX_LT_DIAG_IRKERNEL` (`stage_store.py`), and `nam_floor5mp.py` / `nam_floor5mp2.py`. Updated `build_floor2.py`'s `--lt` docstring/banner (manifest `mf` is enabled). Remaining optional hardening checks: reboot persistence and clearing migrated User IR slots + re-testing.

**Round 10 (multiprobe device result reconciled; probe2 built).** Device
(multiprobe `bc5ca3ef…`, still flashed): slot 119 → **21 beeps loud, then a
quieter repeat, then it repeats**; neighbour **Model 126** (Lichtlaerm
Prometheus, migrated IR126 → store, editor panel confirms Model 126
selected) → **clean repeating 5-beep pattern**. **Probe-equivalence audit
(round-9 probe faithful):** at `n_chk` the kernel has already done
`R0 = DM(7,I0)` (Model knob 1..128) and `R0 = R0 − 1` (`n_int`), bounds
0..127; the probe gate compares that same `R0` to 118 and candidate 0 then
executes the kernel's own instructions verbatim (`R1 = IR_FLAG; R1 += R0;
I3 = R1; R1 = DM(0,I3)` — absolute DM index register, word units, no
off-by-one: the decrement belongs to both). So 21 proves the flag word AT
the kernel's exact address (`POOL_FLAG+118`) was nonzero when NAM_Test ran
on the multiprobe image. **Code-5 caveat (correction to rounds 7–9
wording):** in nam_floor5d all three `n_none` entries (model out of range,
flag 0, TOP sig mismatch) beep the same code 5 — code 5 is "no model", not
flag-specific (and `n_none` does not latch DCAUSE; it beeps per call via
DIAG). **Timing/latch verdict:** the production kernel does NOT latch a
missing model per instance — `n_zero` sets `P_SIGN = 0`, so the very next
call rechecks (also every `SIGCHK_N=64` calls, and immediately on a knob
write via `DM(3,I0)`). A load-before-feed artifact therefore cannot explain
persistent production silence; at most it explains an early round-7 code 5.
Feed timing: boot classify pushes stale numbers ascending (`fd_scan`:
lowest set bit first), one tick-unit each (READ / data / flag-on per DSP);
the 17 migrated slots complete within seconds of APP_STARTED (device diag:
LMIR set at 1A within seconds). Round-7's load wait is unrecorded, so its
code 5 stays ambiguous between flag-not-yet-pushed and sig fail; the
multiprobe session (long after boot) is not ambiguous for the flag.
**Host-vs-kernel index arithmetic (verbatim, shift refuted in our code):**
host (`nam_afb.s fd_work`) flag-off/on offset = `POOL_CAP−1 + n`
(`ldr r1,=(POOL_CAP-1); add r1,r6`, r6 = 1-based store number from LSTEP)
→ cache-relative `POOL_CAP+(n−1)`, data at `POOL_DATA+(n−1)<<11`; kernel
flag = `POOL_FLAG+(Model−1)` with `POOL_FLAG = CACHE_BASE+POOL_CAP`, top =
`POOL_TOP+(Model−1)<<11` with `POOL_TOP = CACHE_BASE+POOL_DATA+0x7FF`.
Identical `(n−1)` terms on both sides, and `fd_bit` confirms LMIR bit =
number−1 (word `(n−1)>>5`, bit `(n−1)&31`): LMIR word3 `0x6fffc000` =
numbers 111–124, 126, 127 — 125 (the migration-blocked duplicate) absent,
118/119/120/126 present. A pure slot shift in either module is therefore
refuted by the code; the residual shift suspect is the LT stock DSP cache
manager placing uploads at `base+offset+1` word (flags then read
predecessor-shifted AND data tops land one word high, sig fails) — only a
device probe can see it. LMIR tracks host-side flag-on acceptance (bit set
only after the flag-on `fd_msg` returns ≥0, `nam_afb.s w_on`), set at boot
for every fed slot — flags are NOT on-demand (boot pushes precede any
preset/block demand; `fd_scan` needs only a title-known stale number), so
the on-demand explanation for 126 is refuted too. **Most consistent
explanation:** flags reach the kernel address with identity indexing
(119 flag nonzero ✓), but the TOP sig words at the kernel's tops do not
match (126: flag present → `n_none` at the sig stage → code 5; production:
same sig fail on every slot → `n_none`/`n_zero` sounds like silence, picker
swaps included). Any coherent slot shift predicts wrong-or-right capture
audio, not total silence, so production silence itself already points at
sig-stage failure (or data one word/slot away from every kernel top).
**Payload check:** the diag card copies' payload0–3
`[0.5, −0.5, 3.0, 2^e]` are the ir head (`nam_lite.head`: words 0/2/4 =
0.5/3.0/1871/1024 — exactly the kernel's three sig compares, read reversed
at the slot top after `fd_rev`), i.e. `store_read_lite`'s CE-header skip is
correct on LT; a header-size disagreement would put header garbage there,
not the head floats. **Probe2 built** (`nam_floor5mp2.py`, shared `mp2_sig`
subroutine to fit the kernel regions; `HX_LT_DIAG_PROBE2=1` + LT + store,
loud DIAG banner, `NAM_DIAG=1` early — KernelCheck skipped per diag
precedent, `pool_entry2_check` diag-aware acceptance extended to PROBE2
with production check unchanged). Image
`Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_PROBE2_DIAG.hxf` MD5
**`3fea5651d88d131a5e204ecb91439fef`** (scratch): production ARM modules/
placements identical, `l6ia_verify` ALL OK, partition fits (Entry 2
0x7ee30, 4560 B spare), round-trip OK. Gate Model−1 == 118 only (other
slots production path, so Model 126 still beeps 5 as control):
flag[118]==0 → code 5 path; sig ok at `POOL_TOP+118<<11` → **24**;
sig ok one word higher → **27** (manager +1-word placement: fix = kernel
`POOL_FLAG`/`POOL_TOP` +1 word); both fail → flag[125]: nonzero → **21**
(identity flags, data absent at kernel tops: manager data placement/
window hunt), zero → **29** (+1-word pattern with data not at +1 either).
**Listen protocol:** flash probe2 (recovery rehearsed, non-NAM preset
first, editor/updater closed at flash, volume down), fresh boot → **wait
60 s on the non-NAM preset** (feed completes in seconds; the wait removes
the round-7 ambiguity) → NAM_Test (Model 119) → count beeps (24 ≈ 12 s,
29 ≈ 15 s at ~0.5 s spacing, repeating) → report count (+ any amp sound,
expected none). Production images rebuilt byte-identical (`d09f772f…`,
`65ac8f07…`, `f2aae9db…`, `4d82618d…`); suite green (probe subset 64).

**Round 4 (diag v2 on device): feed healthy, break is DSP-side of the push.**
Readings on the BUSY-fixed image: LDSP=`0x505`, LCNT=70, LFAIL=0, LMIR bits
for slot 119 set on both DSPs, LSTALE/LDIRTY drained, core state=2,
BUSY470=0 stable — the ARM feed (boot → tick → idle classify → READ →
flag-off/data/flag-on pushes) works end to end on LT. Slot 119's CE headers
parse clean in both copies (fmt 2, kind 2, idx 119, plen 8192, LITE_SIG
payload). The built image's kernel carries the pool immediate (pool kernel
confirmed in-image; non-store image carries only IR_FLAG). Prime remaining
suspect: the DSP cache base (`CACHE_BASE 0xEE64FC` in `nam_floor.py`, from
the Floor DSP program's msg11 handler) differs on LT — the kernel would read
pool flags/data at the Floor DM base while the LT DSP cache manager places
uploads at its own base. Searched and **not found** in stock LT Entry 2:
imm24 BE/LE of the Floor base ±0x800, u32LE data words in the same window,
neighbours of `0x400000` words, and IR_FLAG-relative delta immediates
(`CACHE_BASE−IR_FLAG`, `POOL_FLAG−IR_FLAG`). The DSP program has no
disassembler in the repo, so the manager's base constant couldn't be read
off directly. Decisive device experiment (next round, do not clear IR slots
first): an IR-kernel A/B build (store-on image with the pool kernel off —
needs a rule bypass in `stage_store` for the experiment only): if NAM_Test
plays from its still-present IR slot 119, the pool read path (cache base /
pool format) is at fault; if still silent, the fault is wider (kernel
placement/block path). IR-slot UX from the same session is intended editor
behaviour, not firmware: migration copies and never clears IR slots; freeing
them is Workbench Floor slots → tick migrated slots → Clear… (held only
while the store's last LIST doesn't show the capture at that number).

**Round 3 (device diag after the BUSY fix): feed runs, captures still silent.**
Diag on the fixed image: LDSP=`0x505` (both capped + flag-tables cleared),
BUSY(…470)=0, counts grew 770→848, valid=1 — so `fd_cap`/`fd_clear` and the
MSG11 sends they use all succeed; slot 119's sector is the rJFS record area
(`len 0x2080`, seq 1; CE header at +0x18 in the current copy, editor-verified).
Static trace of the remaining chain: mount marks every number LDIRTY
(`nc_moved`), `fd_fold`→LSTALE under IR mutex A, `fd_scan` picks ready-DSP
stale numbers by title-cache kind, `fd_work` READs via `store_read_lite`
(hs_lite checks: fmt 2, kind 2 layer ∈ {0,16,14}, idx, plen 8192, HCRC — the
editor-written records pass these through the same core at PUT/LIST time),
then flag-off → data (2048 words at `POOL_DATA+(n−1)·0x800`) → flag-on, all
via `fd_msg`. The vtable msg11-slot instruction is **not** on this path
(`fd_msg` calls `dspCtl_msg11` directly; the slot site is a stock init fact).
Kernel pool variant is proven by the build-time `pool_entry2_check`.
Remaining discriminators are in diag v2 (`lt_store_diag.py`): LCNT (successful
sends), LFAIL (refusals), LSTEP, LDIRTY/LSTALE/LMIR bits for slot 119, core
state byte, BUSY sampling, and both slot-header copies parsed. LCNT=0+LFAIL>0
→ READ/send refusals; LMIR set + LCNT>0 → DSP-side pool read is the fault;
LSTALE bit 119 clear + LCNT=0 → scan/kind gate. **Device run pending**
(fresh boot, preset 1A, editor closed; current diag already prints all of
these). IR-slot complaints are editor-side intended behaviour, not firmware:
migration copies and never clears IR slots by design
(`floor_lite_migration.py`); freeing them is Workbench Floor slots → check
the migrated slots → Clear… (held back only while the store's last LIST
doesn't show the same capture at that number). The 13:33:45 trace
`nativeScriptError … 'request' of null` is an editor JS error during a slots
session, not an LT firmware path; no LT-specific gate was found in the
editor's liteStore/IR code (driven by the 0x4f store table, same as Floor).

## Phase 5 & 6 implemented (2026-12-21, static + built; device test pending)

**DSP meter (`dsp_meter.py`, `m4/floor_dsp_meter.s` → `m4/floor_dsp_meter_lt.bin`):**
- All `.equ` firmware literals guarded with `.ifndef`; Floor `m4/floor_dsp_meter.bin`
  is **byte-identical** (1,988 B; `dsp_meter.py --check` + `test_dsp_meter.py` PASS).
- LT twins (verified by exact stock bytes/disassembly in stock LT Entry 1):
  `POST = 0x2808b4fc` (`POST_A = 0x2817bb80`, `POST_B = 0x2817bb48`),
  `PAINT_LIT = 0x28093c48`, `PAINT = 0x280d72e5`, `HOME_VIEW = 0x281935c0`,
  `IMG_WIDGET_PAINT = 0x2808e650`, `IMG_LOOKUP = 0x2808ada8`,
  `IMG_DRAW = 0x2808cc0c`, `SEL_BLOCK = 0x2810afc8`, `MEMSET = 0x2815c894`,
  `PRESET_OBJ = 0x2811b524`, `BLOCK_DESC = 0x2814f664`, `GET_VALUE = 0x28157188`,
  `TEXT_FN = 0x28094784`, `DSP_MODEL = 0x284ee4e0`, `DSP_LOCK = 0x28144fd4`,
  `DSP_UNLOCK = 0x28144fec`, `BLOCK_MAP = 0x28146e50`, `NODE_CONT = 0x28146e24`,
  `BLOCK_NODE_LK = 0x2812403a`, `WLOCK = 0x2808ef1c`, `WUNLOCK = 0x2808ef28`,
  `FB0 = 0x285accd8`.
- `m4/floor_dsp_meter_lt.bin` assembled (1,988 B, identical symbol map);
  `dsp_meter.check_stock` PASS on stock LT Entry 1.

**Settings / Global Settings > Unbound (`settings.py`, `m4/settings.s` → `m4/settings_lt.bin`, `unbound_info` LT `set` variants):**
- All `.equ` literals and the 3 switch jump tables (`turn`, `press`, `repaint`)
  guarded; Floor `m4/settings.bin` (2,672 B) and all 4 Floor `unbound_info*.bin`
  variants stay **byte-identical**.
- Key LT findings:
  - `COUNTS = 0x280c42ac`, **`STOCK_COUNTS = (3, 2, 2, 1, 1, 1)`** (3 Ins/Outs
    pages instead of Floor's 4).
  - **Zero `WORD_IDS` collisions** with LT Global Settings pages; Preferences
    page 2 has 3 empty slots (`0x280c42d6`, `0x280c42d8`, `0x280c42da`;
    `RESERVED_SLOTS = (0x280c42d8, 0x280c42da)`).
  - `icon_patch` (Entry 8/9 Info padlock) and all category icon indices
    (`fs_dim7`/`fs_lit7`/`fs_icons7`) match LT verbatim.
  - `LIMITS = 0x281553c4`, `RESET = 0x28101414`, `TEXT = 0x28094784`,
    `SAVED = 0x28157e04`, `BOOT_STATE = 0x282ce4d8`, `RECORDS = 0x284ef980`,
    `MENU = 0x2818e99c`, `CTX = 0x2812cae1`, `SET_STEP = 0x28129591` (fixed from `0x28128ff1` in V2 below),
    `SETTER = 0x28157275`, `REDRAW = 0x2808a49d`, `SET_TITLE = 0x280cd8e5`,
    `GRID_MAP = 0x280c48a8`, `GRID_X/ICON_Y/LABEL_Y = 0x28083714/2c/44`.
  - All 9 `TAB_HOOKS` are **4-byte aligned** with zero interior branch targets
    (`fs_show7` shifted 2 B earlier to `0x280c4644`, which is its actual branch
    target and executes `movs r1, #1`). All 14 `TAB_CODE` patches at `+0x438`.
  - Built `m4/settings_lt.bin` (2,672 B, identical symbol map) and
    `unbound_info_lt_set.bin` (388 B) / `unbound_info_lt_fn6c_set.bin` (400 B);
    `test_unbound_info.py` PASS under both Floor and `NAM_LT=1` (incl. `"set"`).
- **Combined image built (device test pending):**
  `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER.hxf` — MD5
  **`8a4e212626353a8a7baec7c41ee611b6`** (payload `1763cdac5271ce7558780eecaa700eba`).
  Store + Lite pool (`0x12a2d40` / `0x12a35bf`, `KernelCheck` PASS, steady mean
  34,877), mirror `1572 B` at `0x1001ec40`, DSP meter `1988 B` at `0x1001f82c`
  (`seg0` ends `0x1fff0`, 16 B left), settings `0x1001db84..0x1001e6f0` (37,692 B
  hole free), info `0x1001e6f0..0x1001e8c8` (`fn6c set`), Entry 9 padlock
  patched, `l6ia_verify` ALL OK, `test_arm_guards` / `test_ir_title` PASS.
  `build_floor2.py --lt` now allows `NAM_DSP_METER=1` (`NAM_FOCUS_VIEW` stays
  refused).
- **Device test (2026-12-21) on `8a4e212626353a8a7baec7c41ee611b6`:**
  - **NAM sound: PASS** (store captures play).
  - **DSP meter: PASS** (displayed on the LT Home View).
  - **Settings / Global Settings > Unbound: NEEDS FOLLOW-UP.** User reported
    *"Unbound Settings sind mit einem Schloss gelockt, ich kann sie nicht ändern"*
    (note: the open padlock icon itself is intentional — `settings.padlock`
    replaces stock Info pictures `690`/`691`/`435`).
- **Settings LT audit & fix (2026-12-21, after device report):**
  - Unicorn-tested the built `8a4e2126…` Entry 0: `fs_limits(58)`, `fs_gv(0xcc/0xcd)`,
    `fs_lg(0xcc)`, `fs_cls(0xcc)`, `fs_lab(0xcc)`, `fs_text(0xcc)`, `SLOT_ID(cat=6)`,
    `fs_step(0xcc, -4, 1)`, `fs_turn(0xcc, +4)`, and `fs_press(0xcc)` all **PASS**
    (`fs_step`/`fs_turn` call `SETTER(58, ...)` and toggle bit 0; note LT's
    `SET_STEP` detent accumulator triggers at `|delta| >= 4` with `flag=1`).
  - Full `bl` + epilogue audit of `LT_PRELUDE` against stock LT Entry 0 caught
    **four wrong addresses**:
    - `ERASE_LABEL`: `0x2808dea5` → **`0x2808de71`** (`menu_paint` `0x280c4520`)
    - `PAINT_LABEL`: `0x2808df61` → **`0x2808dea5`** (`menu_paint` `0x280c4540`)
    - `REPAINT_DONE`: `0x280c3685` (was `case 0`: `ldrb r2, [r0, #0xb]`!) →
      **`0x280c3679`** (`pop.w {r3, r4, r5, lr}; movs r1, #1; movs r0, #0; b.w REDRAW`)
    - `REPAINT_NONE`: `0x280c39b5` (mid-instruction!) → **`0x280c3991`**
      (exact `bhi.w` target from `0x280c3656`)
  - Reassembled `m4/settings_lt.bin` (`2,672 B`, identical symbol map); Unicorn
    verified `fs_repaint(cat=6, id=58/0xcc)`, `fs_repaint(cat=7)`, and `fs_paint7`
    all PASS.
  - **Fixed image built (device retest pending):**
    `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_FIX.hxf` — MD5
    **`0ce6f35a3a0e15dc7b7365786c1e024a`** (payload `ac94e8578f95197ad3d6423aab0b3967`).

**Custom graphics without Look A (`NAM_FOCUS_VIEW`, `NAM_EMMC_ART`, `NAM_SPLASH`; 2026-12-21):**
- **Focus View (`NAM_FOCUS_VIEW=1`):** uses `dsp_meter.py`'s already-verified LT
  `POST` hook (`0x2808b4fc → dm_event`).
- **`focus_emmc` (`NAM_EMMC_ART=1`, `m4/focus_emmc.s` → `m4/focus_emmc_lt.bin`, 2,652 B):**
  - Guarded `.equ` literals + `.if LT_STORED` branch in `fe_stored`; Floor
    `m4/focus_emmc.bin` remains **byte-identical** (`2,652 B`, `--check` PASS).
  - LT twins (verified in stock LT Entry 0): `SEL_BLOCK = 0x2810afc9`,
    `MEMSET = 0x2815c895`, `PRESET_OBJ = 0x2811b525`, `BLOCK_DESC = 0x2814f665`,
    `READ = 0x1000504d` (same), `PARAM_FN = 0x28141451`, `FP_STOCK_PAINT = 0x280d72e5`,
    `STORED_WORD = 0x281f73f8` (`[+0]` = active setlist `0..7`, `[+4]` = active
    preset `0..127` from `0x2810c1e8`/`0x2810dd9a`, combined via `setlist*128 + preset`).
  - Zero aligned stock-LT references in `0x29900000..0x29f00000` outside read-only
    data tables (`0x2800xxxx..0x2806xxxx`), so `HDR`/`STB`/`CACHE`/`BGCACHE`/`TBL`
    stay at their Floor SDRAM addresses.
  - Placed after LT Segment 1 at **`0x1008ba18`** (`0x3008 + 2652 B`). Unicorn
    verified `fe_stored(setlist=2, preset=5)` → slot index `261` (`42`).
- **Boot Splash (`NAM_SPLASH`, `stage_splash.py`):**
  - Under `NAM_LT=1`, patches **`HelixLT_Splash` (image `370`, 800×350,
    `STOCK_MD5 = 1d0926b94565574970057f1b6c61b077`)** in Entry 9 in place.
    (Image `371` is `HelixRack_Splash`, `372` is `Helix_Splash`.)
- `build_floor2.py --lt` now allows `NAM_FOCUS_VIEW`, `NAM_EMMC_ART`, and
  `NAM_SPLASH` (`NAM_BLOCK_LOOK`, `NAM_ART`, `NAM_BRIDGE_PORT`, Look A stay refused).
- **Combined image built (no Look A; device-tested 2026-12-22):**
  `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART.hxf` — MD5
  **`30c9bd9a9d0f64fd96a3bb49b7bcc0bd`** (payload `24187fd1cd2c3e80be8526a15adbf25e`,
  47,844,515 B). Store + Lite pool + Mirror + DSP-Meter + fixed Settings +
  Focus View + eMMC Gear Art/Block Icons + `unbound_boot.png` splash.
  `KernelCheck` PASS (steady mean `34,877`), `test_arm_guards`, `test_ir_title`,
  partition guard, `stage_splash`, `settings.read_blob`, Entry 9 image `370` &
  padlock `435`, and `POST` Focus hook all PASS.
  Device feedback on `30c9bd9a…`: splash, art, Focus View, DSP meter, and NAM
  sound look good; **Unbound Settings still could not be changed** (open padlock
  remains intentional as the Unbound tab logo) and user requested **"HELIX LT"**
  on the boot splash.

**Settings `SET_STEP` fix + LT boot splash (`ART_V2`, 2026-12-22):**
- **`SET_STEP` fix in `settings.py` `LT_PRELUDE`:**
  - Previously `0x28128ff1`, which is the 4-stack-arg wrapper called at
    `0x2815773e` for `r4 >= 0x100` (reads uninitialized `[sp+0xc]`).
  - Corrected to **`0x28129591`**, the real 3-stack-arg `SET_STEP` called at
    `0x281576bc` (matches `m4/settings.s`). Reassembled `m4/settings_lt.bin`
    (`2,672 B`, identical symbol map); Floor `settings.py --check` PASS.
  - Note: the open padlock icon over stock Info pictures `690`/`691`/`435` is
    intentional (Unbound tab icon, not a read-only lock). Also note `0x28129590`
    keeps the stock detent accumulator (`flag=1` only steps once accumulated
    `|delta| >= 4`); pressing the knob resets to default. If values still resist
    on hardware, inspect `RECORDS[58]` (`0x284f029c`) live via HX Unbound /
    screen mirror.
- **LT-branded boot splash (`splash/make_unbound_boot.py --lt`):**
  - Added `--lt` flag rendering **"HELIX LT"** instead of **"HX FLOOR"** above
    **"UNBOUND"** (800×350), saved to `splash/unbound_boot_lt.png` and patched
    into Entry 9 image `370`.
- **Rebuilt without-Look-A image (`ART_V2`, device test pending):**
  `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_V2.hxf` — MD5
  **`1af53a87b0472ddb9e6b0367c3a07ccd`** (`47,844,094 B`, payload
  `67ebfd9fc2c60ddda46e2607a47b3b7d`). Verified `0x28129591` present in Entry 0,
  container/HEAD/dinf MD5 & partition guard PASS.

## Phase 7: Look A audit (not started; scope quantified)

Static scan of Look A sources found **236 firmware address lines** across
`m4/look_header.c`, `m4/io_meter.c`, `m4/look_boot.c`, `m4/look_reset.s`, and
`m4/m0_idle.s`, plus **124 unique firmware literals** inside `m4/look_panel.c`
alone. Additional blockers before porting Look A to LT:
1. No `Roboto-Bold.ttf` (`LOOK_FONT`) in workspace (needed by `stage_look.py --prebuild`).
2. Depends on Focus View (`focus_emmc.py` patch sites / `NAM_FOCUS_VIEW`) and
   LT-specific UI layout (no scribble strips, different switch/I/O strip).
3. `m0_idle.s` hooks Segment 3 (audio core) — requires careful LT Segment 3
   verification.

### Look A LT port — BUILT & Unicorn-verified (2026-12-22, device test pending)

Every earlier blocker resolved cleanly:
1. **`m4/look_font.bin` (56,096 B) is already committed** (pure glyph bitmaps,
   zero firmware addresses), and `look_panel.py` extracts the drawings and
   name font from the committed `m4/look_panel_far.bin` via `prebuilt_tables()`
   — **`Roboto-Bold.ttf` (`LOOK_FONT`) is not required** for LT builds.
2. **Segment 3 (`m4/m0_idle.s`, audio core) matches LT 100% byte-identically:**
   `M0_START_CALL = 0x200034b4` (`bl 0x200007a8`),
   `M0_STOP_LITERAL = 0x200009b8` (`0x200045c9`),
   `M0_END_AT = 0x200009a6` (`012003b0`), and all four RAM literals (`ctx`,
   `ring`, `ring_end`, `data`) match Floor unchanged. `RESET_CALL =
   (0x10000118, 0x10000144)` is also identical on LT.
3. **Runtime heap nodes resolved dynamically:** instead of hardcoding Floor's
   malloc'd linked-list node addresses (`0x28175328..0x281753c0`), LT Look A
   reads each view's `NODE_PTR` global at runtime:
   - `HOME`: `NODE_PTR = 0x28194f7c` (`view = 0x281935c0`, `handler = 0x280d7a59`, `paint = 0x280d72e5`)
   - `MODELS`: `NODE_PTR = 0x28190434` (`view = 0x2818f008`, `handler = 0x280cbf95`, `paint = 0x280cbdd5`)
   - `PRESETS`: `NODE_PTR = 0x281934a4` (`view = 0x28192128`, `handler = 0x280d1a0d`, `paint = 0x280d1935`)
   - `SETTINGS`: `NODE_PTR = 0x2818eef8` (`view = 0x2818e99c`, `handler = 0x280c4569`, `paint = 0x280c44e9`)
   - `EDIT`: `NODE_PTR = 0x28191fb8` (`view = 0x28191724`, `EDIT_KEYS_SLOT = 0x2819174c`, `EDIT_KEYS_STOCK = 0x280cfdfd`)
   - `TUNER`: `NODE_PTR = 0x28196b44` (`view = 0x28196ae0`, `TUNER_RECTS = 0x29726550`)
   - `COMMAND`: `NODE_PTR = 0x281867c0` (`COMMAND_ICONS = 0x2819e750`, `TITLES[0] = 0x2819e720`)
   - `GEQ`: `NODE_PTR = 0x2818e948` (`view = 0x2818e860`, `GEQ_RACK = 0x2818e8f8`, `TITLES[1] = 0x2818e91c`, `GEQ_VALUES = 0x284ef720`)
4. **All `#ifdef LT_LOOK` constants verified against stock LT bytes:**
   - `look_header.c`: `SNAP_NOW = 0x28196655`, `SNAP_NAMES = 0x28195252`,
     `IO_PICTURES = 0x280d7fec` (all 30×6 groups match), `IN_TYPE = 0x281403bd`,
     `OUT_TYPE = 0x28140549`, `TICK = 0x2815d2c9`, `FB0 = 0x285accd8`,
     `DSP_MODEL = 0x284ee4e0`, `DSP_LOCK/UNLOCK = 0x28144fd5/0x28144fed`,
     `GET_VALUE = 0x28157189`, `WLOCK/WUNLOCK/DIRTY = 0x2808ef1d/0x2808ef29/0x2808ef0d`,
     `SEL_BLOCK = 0x2810afc9`, `PRESET_OBJ = 0x2811b525`, `BLOCK_DESC = 0x2814f665`.
   - `io_meter.c`: `LOOP_A = LOOP_B = 0x280a22bf` (single 1 ms delay call in LT's
     footswitch loop at `0x280a22ba: bl 0x2815d028`).
   - `look_boot.c`: `TASK_CREATE = 0x2815d259`, `TASK_START = 0x2815d089`,
     `DELAY = 0x2815d029`, `TCB = 0x10086258`, `SCREEN0 = R32(NODE_PTR)` (with
     NULL guard in `tick()`), `STATE60 = 0x2818b404`, `POST = 0x2808b4fd`,
     `DELAY_SLOT = 0x2815d02c` (`0x100896fd`), `PRESENT_LITERAL = 0x2815d3e4`
     (`0x100032f9`), `TEXT_LITERAL = 0x28094788`, `VALUE_FN = 0x28157188`,
     `SLOT_AT = 0x280c42d8`.
   - `look_panel.c`: all 8 setter prologues verified verbatim (`text 0x2808e0e8`,
     `image 0x2808e75c`, `rect 0x2808eb98`, `size 0x2808ec08`,
     `slider 0x2808db48`, `fill 0x2808cff8`, `picture 0x2808e650`,
     `window 0x280d12f4`); `PANEL = 0x281bfca4..0x281c0b64`; `PAGE_BYTE = 0x2818b406`;
     `REDRAW = 0x2808a49d`; `FAV_COUNT/GET/OBJ = 0x280b1f85/0x280b2065/0x280b2c71`;
     `MODEL_TABLE/COUNTS = 0x2813abb8/0x2813ace8`; `TYPE_COUNTS/NAMES = 0x2813ae18/0x2813ae64`;
     `TYPE_BITS = 0x284ef3e8`; `EDIT_CHAR/DELETE = 0x280cfb95/0x280cfcd5`;
     `INPUT/OUTPUT_NAMES = 0x28082efc/0x2808333c`; `GS_PLACES = 0x28083714`;
     `GS_MAP = 0x280c48a8`; `PACK_AT = 0x284ef980 + 0x28*58 + 0xc`.
   - `stage_look.py` / `look_layout.py`: `SEG01_BASES = (0x10000000, 0x10088A10)`,
     `SEG23 = ((0x28000000, 0x15D630), (0x20000000, 0x66C4))`,
     `BLOB_AT = 0x2815D630`, `look_layout.find()` matches `30c9bd9a…`
     (`FE_CFG = 0x1008c298`, `FILL_AT = 0x1001fc54`, `PROBE_AT = 0x1008c464`,
     `WIPE_AT = 0x1008c440`, `WIPE_WORD = 0x1008c40c`, `PICTURE_AT = 0x1008c09c`).

5. **Compiled binaries & byte-identity:**
   - Floor (verified against `m4/look_a.json`): `header 6,096 B` (`15adbb37…`),
     `meter 4,272 B` (`c70b8dd3…`), `panel 10,884 B` (`6de909e2…`),
     `far 53,012 B` (`98a0c26a…`) — **all 4/4 byte-identical**.
   - LT (`-DLT_LOOK=1`, `-Wall -Werror`, zero Floor address leaks):
     `m4/look_header_lt.bin` (`6,096 / 6,208 B`, `02cf7236…`),
     `m4/io_meter_lt.bin` (`4,292 / 8,192 B`, `30457629…`),
     `m4/look_panel_lt.bin` (`10,808 / 10,944 B`, `cf758389…`),
     `m4/look_panel_far_lt.bin` (`53,068 / 65,536 B`, `cb3b92e8…`).

6. **Images built & verified:**
   - Superseded pre-`SET_STEP` / `HX FLOOR`-splash build:
     `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_LOOKA.hxf`
     (MD5 `8201529659076bfb0fd987c8068500ad`, built on `30c9bd9a…`).
   - **Current Look A LT image (`ART_LOOKA_V2`):**
     `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_LOOKA_V2.hxf`
     — **MD5 `e7750c9685d441387418ee678df354fb`** (`47,919,895 B`; payload MD5
     `3a8541919568636edad2a48a0c1481a2`), built via `NAM_LT=1 LOOK_COMPILE=1
     stage_look.py` on top of `ART_V2` (`1af53a87…`: Store + Mirror + DSP-Meter +
     `SET_STEP`-fixed Settings + Focus View + eMMC Gear Art + `unbound_boot_lt.png`
     splash img 370 + Look A).
   - Segments: `0x10000000: 0x1fff0`, `0x10088a10: 0x8568` (ends `0x10090f78`, `136 B` below `RESERVE`), `0x28000000: 0x17c570` (`126,784 B` SDRAM parts blob), `0x20000000: 0x6754`.
   - Verification: container/HEAD/dinf MD5 & partition guard PASS; Entries 1..15 byte-identical to `ART_V2`; `0x28129591` (`SET_STEP`) present in Entry 0; `settings.mark_shown(look_a)` (`0xcf` → `0xd0`, `0xd1` → `0xd2` at `0x1001e629`/`0x1001e639`) PASS; Unicorn `look_reset` copied all 4 SDRAM parts byte-identically and called `ZERO(0x2815d630, 0x285accd8)`; Unicorn M4 (`UC_MODE_THUMB | UC_MODE_MCLASS`) `lb_delay` non-FS passthrough + `NODE_PTR=0` guard + tick-3000 `TASK_CREATE` + full `check()` (0 errors) + `switch_on()` (all 4 nodes, 8 setters, `PRESENT`, `POST`, `TEXT`, `SLOT_AT`, Focus View patches, `io_meter`, 4 Home redraw events) all PASS.
   - **Device test 2026-12-22 (`e7750c96…`, `ART_LOOKA_V2`): PARTIAL — open items.**
     Works: knob dials, QWERTY keyboard, NAM sound (store captures) and DSP
     usage meter still work (`Look A` header/cards/screens render).
     Does NOT work yet (reported by user):
     1. **Focus View not visible** — the Look A Focus View screen/patch does not
        show (need: is the Focus View entry in the view cycle? `look_boot`/
        `dsp_meter` `POST`/`dm_event` patches vs the LT `focus_emmc_lt` sites;
        check `switch_on` nodes / `Focus View` path with Look A active).
     2. **Amp pictures in the model list not visible** — model list shows no
        gear pictures under Look A (vs `eMMC art` working on `30c9bd9a…` under
        non-Look-A; suspect Look A's model-list paint path (`look_panel`
        model tiles) does not pick up the LT `focus_emmc`/image store pictures
        or the `TYPE_BITS`/picture index table on LT).
     3. **Unbound settings and new Preferences on page 2 still not changeable**
        — the `SET_STEP` fix did not resolve it on device (the value still does
        not change when turned; investigate `RECORDS[58]` write path, `SETTER`
        call, the knob's `SET_STEP`/`fs_step` gating on the LT, and the
        Preferences page 2 slots `0x280c42d6/…`).
     4. **Input meter stays at 0** — Look A's `io_meter` reads no input level
        (`IO_PICTURES`/meter input site mismatch on LT; check `io_meter.c`
        input level buffer/address and `IN_TYPE`/`LOOP_A` twins).
     NAM sound and DSP usage unaffected (still work).

## Phase 4 (original inventory — Settings/Meter above superseded)

LT twin status for every group below: **not located**. Phase 1 proved deltas
only for the table code (+0x6998 at `0x2813xxxx`), the editor cluster
(+0x5a8 at `0x280exxxx–0x280fxxxx`), seg1 (−0x20) and seg0 (same base).
Settings/Look sites sit in `0x2808xxxx–0x280cxxxx` and `0x2814xxxx`, where no
delta is proven; the relink delta drifts with address, so each site needs its
own pattern match (the stock bytes are in the tables cited) plus, for
trampoline windows, a fresh “free of branch targets” check on the LT image.

Settings (`settings.py`, `m4/settings.s`, `docs/SETTINGS.md`,
`docs/settings_list.json`):

- Trampolines: LIMITS `0x2814EA2C`, RESET `0x280FA758`, TEXT `0x280941C0`,
  SAVED `0x281514A4`, Globals reader `0x280FA8E8` (`STOCK` bytes given).
- Grid/category pages: `PAGE_LITERALS` (18 literal words, `0x280C2Dxx–0x280C3Dxx`),
  `STOCK_TITLE_PTRS` at `0x280C3EBC`, `GRID_MAP 0x280C4450`,
  `GRID_X/ICON_Y/LABEL_Y 0x28083618/30/48`, `TAB_CODE` (15 in-place patches),
  `TAB_LITERALS`, `TAB_HOOKS`/`TAB_STOCK` (9 trampoline windows).
- `m4/settings.s`: 72 distinct Floor firmware literals (windows and join
  points), every one needing an LT twin and a window-safety recheck.
- Entry 8/9 icon patch (`icon_patch`): picture indices/sizes from the image
  itself, likely LT-safe as-is, but the Info pictures' presence on LT is
  unverified.

Look A (`stage_look.py`, `look_boot.py`, `look_header.py`, `look_panel.py`,
`look_layout.py`, `m4/look_reset.s`, `m4/look_a.json`): needs the DSP meter
first (`dsp_meter.py`: 25 Floor literals incl. the `dm_paint` sites, none
located on LT), then Focus View's reader sites inside the meter module
(`focus_emmc.SEG1` LT twin is proven, its patch sites are not), the seg1-tail
placement (`stage_main.LOOK_A 0x1008CD00` / `RESERVE 0x10091000` against the
LT seg1 end `0x1008BA18`: plausibly −0x20, unproven), and per-layout
prebuilt modules keyed to Floor layouts. Effort: large; depends on the meter
retarget.

Adjacent, since built: `screen_mirror`'s LT retarget (see “Screen mirror /
poke channel” above; spy variant excluded). `fn1_*` (NAM Full facts,
11 literals) twins are not located and Full is out of scope for the LT
plain build.


## Look A LT: Focus View / amp pictures static investigation (2026-12-22, no fix committed)

Worktree `C:\Users\David\hx-unbound-lt-fix-focus`, branch
`lt-fix-looka-focus-art`, base `4b33f74`. No source commits were made; only
this note. All harnesses are gitignored under `scratch/`. Images reproduced
byte-identically from `scratch/stock_lt.hxf` (MD5
`7505704bd858864e38147e776b3cb7b2`): ART_V2 `scratch/art_v2_rebuild.hxf`
(`1af53a87b0472ddb9e6b0367c3a07ccd`), Look A
`scratch/looka_v2_rebuild.hxf` (`e7750c9685d441387418ee678df354fb`).

### Checked / emulated

- Look A image parts verified against `m4/` bins: header `look_header_lt.bin`
  at `0x1008cd00`, panel `look_panel_lt.bin` at `0x1008e540`, boot image
  `0x29f60000` equals a fresh compile (13288 B, MD5 `84544740`), far code at
  `0x29f90000`, io_meter `0x29f70000`, font `0x29f80000`.
- Unicorn full-path harness (`scratch/emu_lt_looka_paint.py`,
  `scratch/emu_lt_focus.py`): boot redraw drives
  `lh_paint -> dm_paint -> fe_pre -> fe_hook -> focus_fill -> fe_img`; Focus
  View paint draws picture `0x2211` at centre row 177 after the Look A
  `switch_on` patches (`FILL_AT`, `PICTURE_AT`, `WIPE_AT`, `PROBE_AT`,
  `BG_AT`, `FE_CFG`). The `dm_event` path toggles `dm_cfg+2` and calls
  `focus_fill` on both frame buffers; it works in emulation with synthetic
  state.
- Stock LT model-list code verified: `SEL_BLOCK` `0x2810c248` (setter
  `0x2810c274`, caller `0x2810afcc`), view fields `+0x4f` category / `+0x51`
  type / `+0x54` chosen model per DSP, view constructor `0x280cc838`
  (`MODELS` widgets `view+0x113c`), model-list paint `0x280cbdd4`, name copy
  `0x2812d7f4`, model tables at `0x2813abb8` (19x4 lists, max 94 entries).
- Look A far code verified: `stored_picture` `0x29f932c8` (sector s 1..38,
  id<N, NAM marker skip 1912, map `[144+2*id]`), `picture_of_name`
  `0x29f9348e`, `row_name` `0x29f93330`, `model_grid` `0x29f91872`,
  `empty_selected` `0x29f92c00`.
- Built a real HXPI header from the user's `floor-send.json` with
  `floor_look.captures_plan` + `floor_emmc_art.icons_build(36)`: S=36, N=833,
  412 pictures, spp=6, NAM marker at 1784 = 380; all 1056 model-table entries
  map to valid pictures. Emulating `lp_models` with this store
  (`scratch/emu_lt_models_real.py`) draws non-background card pictures in
  column 0 and column 2, using realistic model-name buffers.
- `picture_of_name` matches by name over the flattened table and returns the
  first hit: all 94 names in the Amp list (cat 12, list 48) are found earlier
  in list 44 (Cabs), so column-2 lookup by name would show the wrong picture
  for every amp (e.g. WhoWatt 100 pid 44 -> pid 809), not a missing picture.
- `look_a_running()` in `auto/floor_look.py` and `auto/floor_emmc_art.py`
  compares the first 16 boot bytes at `0x29f60000` with Floor's prebuilt
  `look_boot_1001fb34/fedc.bin`; LT Look A's boot starts `00f0c3bc...`, so it
  returns False and `floor_look.py send` writes stock geometry (HXPC size
  256, 288-row bg) even with Look A running (firmware rows/centre patches
  still run).

### Ruled out / not supported

- Missing code or wrong addresses in the Look A Focus View chain and the
  model-grid picture chain on the built image; all key sites disassemble and
  emulate as intended on the LT image.
- Wrong icon mapping table: the real HXPI store has valid pictures for every
  model pid, including all Amps.
- GRID=1 fallback culprit: Look A's `PACK_AT` reads the LT high-ID table at
  `0x284f029c` and `setting()` returns false (defaults GRID=1/KB=1), so GRID
  is already on.

### Ranked hypotheses

1. **Focus View not visible (device state differs from emulation).**
   `lp_home` hides Focus View while `empty_selected()` is true and
   `*focus == 1`; `empty_selected` returns 1 only when block-descriptor bytes
   1..5 are `0xffffffff`. Device likely has such a descriptor (empty/default
   selected block or I/O special path), or `dm_cfg`/HDR read in `focus_fill`
   fails on the device store, or the stock page/present paint path (not
   modeled in Unicorn) overwrites rows 61..300 after `lh_paint`.
2. **Amp pictures missing (device store/view state).** Either `ICONS`
   (`0x29a00000`) is not populated with a valid HXPI on the device (store
   written with stock geometry by `look_a_running()==False`, missing/blank
   HXPI, or sector mismatch), or `dm_cfg+2` tile-skip / `fi_state` is set in
   the real paint, or the stock model-list `MODELS` widget string pointers on
   device fall outside the `0x28000000..0x29ffffff` range so `row_name` drops
   cards. The `picture_of_name` duplicate-name bug is real but would show
   wrong pictures, not absent ones, unless the lookup fails validation for
   another reason.

### Exact next experiment (device, read-only)

With Look A running, peek and save:
`0x1008c298` (`FE_CFG` -> `dm_cfg`), `*(dm_cfg)`, `*(dm_cfg+2)`,
`0x29a00000` first 32 bytes (HXPI magic/S/N/pics/spp) and
`map[pid]` for a visible Amp, `0x281faee8+0xd8/+0xdc` (SEL_BLOCK block id/DSP
index) plus descriptor bytes at that block, `0x2818f008+0x43/+0x4f/+0x51/+0x54`
(model-list view state), and FB0 (`0x285accd8`) crops: rows around 177 for
Focus View, and the column-2 card-0 rectangle for the model list. Compare with
the Unicorn harness output. If the descriptor bytes are `0xffffffff` or FB0
has the picture before a later overwrite, hypothesis 1 is confirmed; if
`0x29a00000` lacks `HXPI` or has stock 256/288 geometry, fix the LT store
geometry/`look_a_running()` check first.

Discriminating quick check for the tooling defect: read the HXPC/HXPI header
words on device and print what `floor_look.plan()` emits for the same
`floor-send.json` (`size 256, rows 288` today) vs what Look A `PACK_AT`/far
scan expects.

### Files left in the worktree (all under ignored `scratch/`)

`emu_lt_looka_paint.py`, `_dbg_paint.py`, `emu_lt_looka_event.py`,
`emu_lt_models.py`, `emu_lt_models_real.py`, `emu_lt_focus.py`,
`check_lt_model_ids.py`, `dis_lt_panel.py`, `scan_view_fields.py`,
`real_icons/hxpi.bin`, and the reproduced `.hxf` images above. No tracked
changes except this section.

## Look A LT: Settings fix (proven, merged) and Input-meter finding (2026-12-22)

Both branches from the parallel debug subagents were reviewed; the Settings
fix is merged into `lt-port` (`81b343e`), the Focus/amp-pictures notes above
as `c269dc2`.

### Settings: wrong LT record table (proven against stock LT Entry 0)

`settings.py` pointed `RECORDS` at the LT's *high*-ID table `0x284ef980`
(IDs 0xFA..0x17D); the pack-word IDs (0x39..0x84: 57..132) live in the LT's
*low*-ID table **`0x284f0e34`** (IDs 0x00..0x88, 137 records), which the stock
setter path (`0x28157c80` init, `limits_get 0x28157548`, `getval 0x28155c38`,
setter `0x281563ce`, literal `0x28157604`/`0x28156434`) uses. So the stock
setter wrote word 58 to `0x284f0e34 + 0x28*58 + 0xc = 0x284f1750`, while
`fs_step`/`fs_gv` read the untouched fake slot `0x284ef980 + 0x28*58 + 0xc =
0x284f029c` — knob moved, value never changed. Unicorn with the real stock LT
code showed it (`fs_gv` 1 before, 2 after the fix). Also fixed: `TABLES`
category pointers (`Ins/Outs 0x280C4270`, `Preferences 0x280C42C4`,
`MIDI/Tempo 0x280C4294`, `Footswitches 0x280C4264`, `EXP Pedals 0x280C4258`,
`Displays 0x280C424C`), Look A `PACK_AT` in `m4/look_panel.c` (same wrong
table -> `0x284f0e34 + 0x28*58 + 0xc`), manifest hashes. `SET_STEP
0x28129591` and `SETTER 0x28157275` verified correct. Floor binaries
byte-identical. Commit `81b343e`; tests: `tests/test_lt_settings.py` (2), new
`test_settings_lt.py` (+stock), suite subset 43 passed. CI/pre-existing
failures left: `test_floor_web_build.py::test_data_files_listed` (LT bin not in
web builder list), `test_firmware_map.py` (map not updated for LT commits).

**Combined image (all fixes so far):**
`scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_LOOKA_V3.hxf` —
MD5 **`2b964ba58506c23e68e912241f3203b9`** (47,919,892 B; payload
`22e8a0dc84e9245be13b6215af905486`), built from `lt-port` sources (identical
to the `lt-fix-settings` build; `l6ia_verify` ALL OK, partition guard 0,
round-trip OK, Entries 1..15 identical to ART_V2, settings blob marked
`0xCF→0xD0`, `0xD1→0xD2`). **Device test 2026-12-22: PASS** — Unbound settings
and Preferences page 2 are changeable (values persist); the remaining
Look-A gaps are unchanged (Focus View/amp pictures, see above).

### Input meter at 0: code is right, check `Re-amp Src (USB 7)`

Output bars move on device (ring alive; hypothesis 2 ruled out). `io_meter.c`
`sample()` reads 6 frames x 8 channels per ring entry: `s[f]`/`s[f+1]` = USB
record 1/2 (main output), `s[f+6]` = USB record channel 7 = the dry tap set by
Global Settings > Ins/Outs > `Re-amp Src (USB 7)` (fed from analog Guitar In
when set to Guitar; not the preset's USB 7 input block, needs no PC stream).
On the LT the labels and M0 seg3/ring addresses are unchanged; tile/type path
is consistent (Guitar picture group = 2). Most likely cause: `Re-amp Src (USB
7)` is `Variax`/`Variax Mags` on the unit. Check/set to **Guitar** and watch
the input bar; if already Guitar, record USB 7 on a PC to discriminate routing
vs code. No code change; diagnostic image (not needed for this check):
`lt-fix-looka-iometer` branch `b593f5c`, `…_IOMETER_DIAG.hxf` MD5 `8466ef0d…`
(throwaway bar floors), not merged.

### Look A pictures: the eMMC stores were never written (measured 2026-12-22)

Step-1 check (editor logs + firmware load chain + on-device reads):

- Editor: `floor-seen.json` = `{ok:false, why:not-connected, message:"No Floor
  on USB (error: no 0e41:4248 device found…)"}`; `floorLook read` has been
  `not-connected` at every start since 2026-12-14; **no `floor-sent.json`**
  exists (no send ever completed); `floor-send.json` has only plan data.
  Root: `helix-floor/floor/auto/floor_poke.py:62` hardcodes
  `hx_ctl.HxCtl(pid=0x4248, …)` (Floor PID) and `UsbLink(pid=None)` only
  auto-detects Stomp PIDs — on the LT (`0x424A`) the tool exits "no
  0e41:4248 device found", which `floor_look.connect()` maps to
  `why="not-connected"`. Reproduced by running `floor_look.py status --json`
  (HX_LINK=usb) with the editor's `.venv` python. Upstream `d2aa6b1` has no
  LT PID handling either (grep `0x424A` in `helix-floor/floor/auto` = none).
- Firmware load chain (correct, proven in code): `fe_img` reads `STORE`
  (`0x400000`, HXPC, 12 header sectors -> HDR `0x29900000`) once and latches
  `fe_state=2` (no store) on magic mismatch; `fh_icons` reads `ICON_STORE`
  (`0x440000`, HXPI, 10 header sectors -> TBL `0x29a00000`, then pictures)
  once and latches `fi_state=2`; `fe_stored` reads `STORED_SEC 0x45fffe`
  (HXSB) into STB. No store -> nothing drawn, ever (until restart).
- On-device read-back (fresh boot, read-only via `floor_emmc_lt.LTProbe.read`,
  through the firmware READ): sectors `0x400000` (HXPC), `0x440000` (HXPI)
  and `0x45fff0` (manifest, already known blank) are **all zero** — the
  picture/icon stores were never written to this LT's eMMC. Peek meanwhile:
  `0x29a00000` all-zero (ICONS never loaded, consistent), `FE_CFG->dm_cfg =
  0x1001fedc`, `*dm_cfg = 0x10201`, MODELS view fields plausible
  (`+0x43=2 +0x4f=12 +0x51=0 +0x54=18`), SEL fields `id=5 dsp=0`, FB0 row 177
  all zero.

Conclusion: Focus View and amp pictures are missing because nothing was ever
sent — the editor's Floor steps cannot reach the LT at the USB layer
(`0x4248` hardcode; secondarily `look_a_running()` does not know the LT boot
signature, so even a connected send would use stock 256/288 geometry instead
of Look A's). Fix order: (1) Floor tools: accept LT PID (env `HX_PID` or both
PIDs in `UsbLink`/`Poke`, plus `floor_look`/`floor_emmc_art` geometry via the
LT boot signature); (2) editor: run the same `floor_look.py status` path on
LT (its `device_path()` already accepts both PIDs); (3) then "Send to Floor"
with Look A geometry writes HXPC/HXPI/HXSB, and the firmware draws them.
Known separate bug (would show wrong pictures, not missing ones):
`picture_of_name` first-name-match (`look_panel.c:1681`) — all Amp names hit
Cabs list 44 first.

## Floor tools reach the LT: pid resolution + LT boot signature (2026-12-22)

Fixes implemented and live-verified read-only (no sends, no eMMC writes).
Commits on `lt-port`: `85113f1` (pid), `031299d` (boot_lt), `ccb61ae` (tests).

### Root cause (confirmed in code, then live)

- `floor_poke.Poke`, `floor_peek.Peek`, `floor_mirror.Mirror`, `floor_input`
  and `floor_info.main` opened `HxCtl(pid=0x4248)`; `UsbLink(pid=None)` only
  auto-detected Stomp PIDs. On the LT (`0x424A`) that is "no 0e41:4248 device
  found", which `floor_look.connect` maps to `why="not-connected"` — the
  editor's recorded state since 2026-12-14 (its `floor-seen.json`).
- `look_a_running()` compared the boot at `0x29f60000` only against the Floor
  prebuilts, so a connected LT send would still have used stock geometry.

### PID resolution design

One resolver, `hx_dfu_reboot.resolve_pid(pid, found, env)`, now used by
`UsbLink` when pid is None: an explicit pid is returned unchanged (so
`HxCtl(pid=0x4248)` callers mean the Floor exactly as before); else `HX_PID`
(hex, `0x`-prefixed or bare) wins; else the single editor device among the
enumerated Line 6 ids {Stomp 4246, Floor 4248, LT 424A, Stomp XL 4253} wins
(Stomp pid=None users keep working). Several candidates stop with the
existing "several Line 6 devices; pick one with --pid" error (now "or
HX_PID"); none stops listing the four pids. Trade-off, intended: a Floor and
an LT both plugged in is now an error until `HX_PID`/`--pid` picks one,
where the Floor tools silently took the Floor before. The five tools above
take `pid=None` by default (plumbed as a `pid=` argument); spy/reboot/demo
scripts keep their explicit Floor pid. The bridge link ignores pid as before.

### LT boot signature

No committed LT boot binary existed. The LT boot blob at `0x29f60000` was
extracted from the scratch ART_LOOKA_V3 image (identical in V2) and
recompiled from current sources (`look_boot.boot(..., lt=True)` with the LT
layout read from that image): byte-identical, so its symbols are proven for
the built image — `lb_status` LT `0x29f60fd0` (Floor `0x29f60f58`),
`lb_ticks` `0x29f60fd4`, `lb_background` `0x29f60fd8`, `lb_delay`
`0x29f6098a`, head `00f0c3bc84b044f67c760120c2f61906`, 13288 bytes.
Committed as `m4/look_boot_lt.bin` + a `boot_lt` entry in `m4/look_a.json`
(separate key: the LT `dm_cfg` `0x1001fedc` collides with a Floor variant
key, and `boot` keys are dm_cfg addresses other code parses as hex).
`look_a_running()` iterates `boot` then `boot_lt` and reads that variant's
`lb_status`; optional injected peek for tests. Floor entries unchanged.

### Tests (offline) and live read-only verification

- New `tests/test_floor_lt_connection.py` (19 tests): resolver over fake
  device lists (Floor only, LT only, Stomp/XL kept, other Line 6 ids ignored,
  both → error, none → error, `HX_PID` override incl. bare hex, bad `HX_PID`,
  explicit pid untouched), tool-default pid plumbing (fake `HxCtl`), and
  `look_a_running` with a fake peek (LT head at the LT `lb_status` on/off,
  Floor head at the Floor `lb_status` on/off, unknown head → stock, LT bin
  MD5/head pinned).
- Subset before: 170 passed / 7 failed. After: 189 passed / same 7 failed —
  `test_floor_web_build.py` (data list, store modules, references) and
  `test_firmware_map.py` (constants, build flags, whole check, line refs;
  line-ref problem count 434 → 438 from line shifts in the edited files).
  All pre-existing on this branch, per LT_PORT.md above.
- Live (HX Edit closed, `HX_LINK=usb`, this repo as `HX_UNBOUND_FLOOR`,
  read-only status, identical under the editor `.venv` and this repo's
  `.venv`): the LT enumerates as `0e41:424a`, and `floor_look.py status
  --json` answers a `status` event, exit 0: `via "emmc"`, `store false`,
  `icons false`, `manifest_state "none"`, `verified true`, firmware
  identify true, version 1, names "helix", feat
  `[mirror, meter, focus, art, store, store_emmc]`, `artPacks true`.
  `look_a_running()` against the live LT returns True (LT head +
  `lb_status` 2), so a send would take the Look A geometry branch.
- Editor adapter (offline import of `floor_send.seen_from_status` /
  `floor_side` on that live answer): `ok true`, no `why` (not
  `not-connected`), `store false`, `manifest_state "none"`, `verified
  true`, `firmware.blocks false`; `floor_side` source "read". With the tools
  pointed at this repo that is the headline `no-store` / chip `behind`
  ("Floor is behind · no pictures yet", card "Your Floor has no pictures
  yet"); `floor_pictures` stays None (no manifest).

### What remains for an actual Send

1. Editor alignment (not done this round): the editor settings have no
   `floorTools`, so its tools root is still the sibling upstream clone
   (`hx-unbound-floor`, without this fix) — point it at this repo; and no
   developer file is configured (`floorLiveJson`/`HX_LIVE_JSON` unset, no
   Downloads `*.live.json`), which status does not need but a send's bulk
   transfer does (`fm_ptr` from the LT build's `.live.json`). Assumed, not
   proven by status: the unit runs ART_LOOKA_V3, whose `.live.json`
   `fm_ptr` is `0x1001f024`; a send would fail safe with
   `why="no-developer-file"` if that assumption is wrong.
2. Geometry: fixed for sends — live `look_a_running()` is True, so
   `floor_look.send` takes the Look A branch (background 248 rows, picture
   size capped at 240). Offline `plan` on the user's `floor-send.json`:
   411 pictures of 240 px, 25 backgrounds, icons, 242 pieces / 60.2 MB
   (the plan command forces the Look A branch; the live check above is the
   send-path proof, plus the fake-peek tests).
3. Packs: `floor-send.json` is present with plan/packs data; art-pack
   download state was not re-verified beyond editor readiness (which
   complained only about the developer file). `art_map` has no LT handling
   yet; the offline plan above built pictures from the editor resources, but
   the LT model/icon mapping is unverified until a Send is read back on the
   unit. Send over USB with HX Edit closed (the LT firmware has no bridge
   port in feat; Phase 9).
4. First Send is a device write (next round): blank sectors pass `probe()`,
   headers cleared first / written last, then a restart loads HXPC/HXPI
   once. The separate `picture_of_name` wrong-picture bug remains open.

## LT bulk-send fix: the Floor's live_bulk patched the wrong table (2026-12-22, offline)

Symptom (from the editor's "Send to Floor" on the LT, after the pid fix above
let the tools reach the unit): the first store read failed with
`read 0x400000 x 1: the stub did not run (no result)`. `0x400000` is the
picture store's first sector; `floor_emmc.read` raises that message when the
read stub's result word still holds `PENDING` after the call — i.e. the stub
bytes never reached RAM. Root cause is the bulk write underneath it:
`floor_poke.enable_bulk` uploads `m4/live_bulk.bin` and makes it command
`0x50`'s params check, but that stub hardcodes the Floor's editor table.
set_check wrote the stub's address into the Floor slot
(`0x281c98c4`, a word that is not any LT table entry), so on the LT the real
`0x50` check was never replaced, every bulk chunk was copied nowhere, and the
read stub upload silently did nothing. (Byte-by-byte pokes still worked —
the read-only status path above is byte-wise — which is why only bulk
transfers were dead.)

Per-literal Floor → LT, every value re-verified independently in stock LT
Entry 0 (`Helix_LT_v3.80.0_0x7d01f5efb.hxf`) on 2026-12-22:

| Literal | Floor | LT | Provenance in stock LT Entry 0 |
|---|---|---|---|
| editor table base | `0x281c927c` | `0x281d0624` | REGISTER (`0x280ee744`) `ldr r6,[pc,#0x1c]` at `0x280ee74e` loads the pool word at `0x280ee76c`, which reads `0x281d0624`. REGISTER is `cmp r0,#0x7b; bhi …; add.w r5,r0,r0,lsl#2; lsls r5,r5,#2` (r5 = cmd×20), memcpy 12 B to table+r5+4, `strb` cmd at table+r5 — entry {cmd, handler, check, 0}. The table sits in zero-init SDRAM past seg2's file end (`0x2815d630`), boot-filled, so the base is proven by the literal, not by file contents. |
| cmd `0x50` check slot | `0x281c98c4` | `0x281d0c6c` | base + 20×`0x50` + 8 (the check is the triplet's 2nd word). Same arithmetic on the Floor numbers lands on the known Floor slot, cross-checking the method. |
| NO_PARAMS (restore value) | leaf `0x280f77fc`, thumb `0x280f77fd` | leaf `0x280f7df4`, thumb `0x280f7df5` | bytes at the LT leaf are `00207047` (`movs r0,#0; bx lr`), semantics identical to the Floor's; the thumb pointer `0x280f7df5` occurs 10× as a stock literal in seg2's registration code (`0x280f59c8…0x280f638c`), i.e. stock registers it as a check. Matches the proven LT mirror/info variants (`screen_mirror.py`/`unbound_info.py` LT preludes already use `0x280f7df5`). |

Fix commits on `lt-port` (local only; nothing flashed, no device touched):

- `ad3c651` — `live_bulk.s` guards the two literals (`.ifndef` defaults keep
  the Floor values); `asm_live.py --lt m4/live_bulk.s` assembles
  `m4/live_bulk_lt.bin` (104 B) with the LT prelude. The committed Floor
  `live_bulk.bin` is untouched (same git blob before/after; MD5
  `86f8ac28…` as before) and reassembles byte-identical.
- `b9522a7` — `floor_poke` picks the bin by the connected unit's pid:
  `bulk_bin(pid)` returns the LT bin only on `0x424A`; `Poke._pid()` resolves
  explicit pid → session pid (`HxCtl.pid`, set from `UsbLink.pid` =
  `dev.idProduct`, or the link's opened device) → `HX_PID` override →
  `None` (Floor bin, as before — e.g. through the bridge, where no USB pid
  is seen; set `HX_PID=0x424A` there). Explicit-pid callers are untouched.
- `0a238ec` — tests (below).

Bulk-path address audit on LT (no change made): `BULK_AT 0x29f00800` (+104 B
ends `0x29f00868`), `floor_emmc` `STUB 0x29F02000` (asserted
`STUB+0x100 <= BUF`), `BUF 0x29F20000` with `MAX` = 512 sectors ending
exactly at `0x29F60000` (exclusive) — none of these collide with LT Look A
(boot `0x29f60000`, io_meter `0x29f70000`, font `0x29f80000`, far
`0x29f90000`, per `m4/look_a.json`). One residual, documented not changed:
the Floor window `0x29F00000..` is not pattern-clean on the LT (the
`0xD5555555` header word at `0x29F53880`, inside BUF's span only for
transfers over ~412 sectors — that is why `floor_emmc_lt` uses the measured
`0x29C00000..0x29C60000` window). No pool-referenced literal in stock LT
points into the Floor window (re-scanned 2026-12-22; the single apparent hit
is a mid-instruction false positive), and `floor_emmc` readback-asserts its
stub/data before every call, so the window stays until a live failure proves
part of it live on the LT; the `0x29C` window is then the pid-guarded fix.

Tests (offline): `tests/test_floor_lt_bulk.py` (19 passed — LT bin on
`0x424A`, Floor bin on `0x4248`/Stomp/`None`, explicit pid and `HX_PID`
precedence, bins differ only in the slot/NO_PARAMS words, embedded bins ==
committed bins, both reassemble from `live_bulk.s` incl. the `--lt` CLI;
Floor bin MD5 unchanged) and `helix-floor/floor/test_live_bulk.py` emulator
run on both bins against their own slots (OK). Relevant subsets before and
after: link/look/emmc/probe/store files 231 passed + 16 passed (13 + 5
skipped: `HX_FLOOR_HXF` unset), same as baseline; the pre-existing
`test_floor_web_build` ×3 and `test_firmware_map` ×4 failures are untouched
by this fix and were not re-run.

Live protocol for the next round (device write round; do not skip steps):

1. Fresh boot, preset 1A; HX Edit **and** Line 6 Updater closed (direct USB;
   if the `HX_LINK` bridge is used instead, set `HX_PID=0x424A` — the bridge
   path has no pid, see above). `HX_LIVE_JSON` pointing at the LT image's
   `.live.json` (`fm_ptr` source for `enable_bulk`).
2. Read-only bulk smoke: `python auto/floor_emmc.py read 0x400000 1 <file>`
   — this enables bulk (must upload the LT bin) and reads one sector through
   the bulk path. Expect 512 zero bytes (sector `0x400000` measured blank)
   and **no** "the stub did not run".
3. Only then the real Send. Abort criteria: the same "stub did not run"
   error, or any freeze — power-cycle the unit and stop; do **not**
   Resume-loop. The bulk stub is RAM-only (command `0x50`'s check in SDRAM):
   a reboot clears it, nothing is installed by the smoke.

**Device result 2026-12-22:** bulk smoke passed (sector `0x400000` read 512
zero bytes through the bulk path); a first Send attempt failed with
`not-connected`-style USB claim errors because a stale send window from the
earlier failed attempt still held the interface (killed; lesson: close failed
send windows before retrying). The real Send then completed (519 pictures +
25 scenes, 72.9 MB): the HXPC/HXPI/HXSB stores are written, and the LT shows
pictures (Focus View / amp pictures visible per user). The editor's
`floorLook` reading now reports ok; `picture_of_name`'s first-hit behaviour
(wrong-capture pictures for amps) remains as a known separate bug to check on
the list (spot-check a few amps against their names).

**Author rewrite (2026-12-22):** the 72 LT commits on `lt-port` were rewritten
from the machine's old global identity (`David <david@users.noreply.github.com>`,
which GitHub linked to a different account named David) to
`LoyK <3369222+LoyK@users.noreply.github.com>`; tree unchanged, merge-base with
upstream `d2aa6b1` preserved, force-pushed to `LoyK/hx-unbound-lt`. Hash
citations in older sections are pre-rewrite/pre-rebase history and may not
resolve on this branch anymore. Global git identity on this machine is LoyK
now; the editor change (floorPid -> HX_PID) lives on `LoyK/hx-edit-unbound`
branch `lt-floor-look`.

**Version-store region blank check (device, 2026-12-22, read-only):** samples
at `0x3C8100`, `0x3CFF00`, `0x3D8100`, `0x3E8100`, `0x3F0100`, `0x3F01C0`
(64 sectors each, via `floor_emmc_lt.py scan` on a fresh V4 boot) all read
blank `0x00` (md5 `bb7df04e…`) — the #89 version region
`0x3C8100..0x3F0200` is unused on this LT, V5 flash cleared.
**V5 device result (2026-12-22):** identify answers with `store.versions=1`
and `mf` parses `ok` (manifest from the 2026-12-22 send, 519 pictures @240,
25 scenes, `look_a:true`, persisted across the flash); user reports V5 looks
good overall (page number gone, NAM sound, Focus View/pictures).

**Amp-picture fix (2026-12-22, built, device test pending):** `picture_of_name`
in `m4/look_panel.c` now searches the row's own list first
(`listed()` -> `4*cat+type`, passed as `only_list`), then falls back to the
global search; `row_name` passes the current list. The global first-hit made
every Amp row show a Cab picture (the LT's Cabs list sorts before its Amps;
e.g. WhoWatt 100 pid 44 resolved to pid 809). Floor/LT panel+far bins
regenerated, `look_a*.json`/`browse.json` manifests refreshed, Floor
behaviour: own-list first (correct where the global hit was already right).
Combined image `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_LOOKA_V4.hxf`
MD5 **`5312c3bec8b3231914a0b3659680aec0`** (on `base_v3` + Settings fix +
store/meter/art/splash + rebuilt panel; container unpacks, live.json MD5
matches, partition fits). Focus View visibility itself is unchanged by this
fix (it was the empty store; now written — recheck on device with V4).

**Input meter device result (2026-12-22):** after setting
Global Settings > Ins/Outs > `Re-amp Src (USB 7)` = Guitar, the input bar
moves (overview) — the dry-tap hypothesis confirmed; no code change needed.
**Second art pack — Real Gear with names (2026-12-22):** sent successfully,
pictures look good on device (user report).

**PAGE-left button: works as designed (device-proven 2026-12-22).** User
follow-up: the physical PAGE LEFT button sticks and needs a firmer press —
that explains the intermittent registrations (byte decremented only on some
presses) and the "dead left" perception; no firmware fault. Polling
view A (`0x2818b406`) with the panel topmost (block move-selected, Focus off):
PAGE RIGHT increments (0→1, repeatedly) and PAGE LEFT decrements (1→0) — both
directions proven on device. In Focus/expanded view, on Home itself and at GS
top level the stock handlers ignore codes 6/7 by design (and at page 0 LEFT
clamps), which matched the original "left dead everywhere" report: the
presses happened in those states. Paging guidance: panel visible → PAGE◀▶;
Focus/expanded → exit Focus (joystick press) or joystick navigation;
GS top → enter the category first (joystick press on tile), then PAGE◀▶
(clamp 0..2). No code fix; regression net is `test_lt_page_keys.py`
(`lt-fix-pageleft` 52c8c36+6633de3, merged as a65d874+a7d33ec).

**PAGE-left button: works as designed (2026-12-22, no code fix).** Device
polls (A `0x2818b406` / GS-cat `0x2818e84e`, editor closed) plus the Unicorn
harness (`test_lt_page_keys.py`, stock LT afeec/DEC/INC and Look A
`moved()`/`lp_hkeys`/`lp_keys`/`lp_ekeys` chains) prove: with the knob panel
topmost (Home, Focus off, block moved-to but not joystick-pressed), PAGE
RIGHT increments and PAGE LEFT decrements (poll: 0→1 at 78.8 s, 1→0 at
90.1 s). In Focus/expanded view, on Home itself and at GS top level the stock
handlers ignore codes 6/7 by design — there, paging is via joystick up/down
(virtualized PAGE_LEFT/RIGHT in picker/strip states). Inside a GS category,
PAGE◀/▶ page the category byte (clamp 0..2) as stock. LT `PAGE_BYTE`
(`0x2818b406` = view `0x2818b3a4`+0x62), key codes 6/7 and the #100 merge are
all verified correct; the original report came from pressing PAGE keys in
states that ignore them. Tests: `test_lt_page_keys.py --stock` all sections
OK (merged from `lt-fix-pageleft` as `a65d874`+`a7d33ec`, BVIEW/BB5B4 defs
restored after the cherry-pick merge dropped them).

### PAGE-left investigation — summary and open point (2026-12-22)

Report: "PAGE left button does not work on my LT" (right always works). The
user's visible observation stands: on screen, PAGE LEFT never pages back in
any state tried, while PAGE RIGHT visibly pages forward (e.g. Amp+Cab edit
3→4). The byte-level evidence obtained with read-only peeks (editor closed)
on ART_LOOKA_V5:

- View A (`0x2818b3a4`, page `+0x62` = `0x2818b406`, pages `+0x63`): PAGE
  RIGHT increments repeatedly in panel state (v1: 0→1 twice;
  v6: 0→1 at 78.8 s; v8: 0→1 at 55.3/147.8/235.1 s). PAGE LEFT decrements
  the byte in panel state (v6: 1→0 at 90.1 s with `pages` constant;
  v8: 1→0 at 60.8/153.4 s, both coincident with the known paint-transient
  rewrite of `+0x63` to 0). Later long stretches show no movement because
  the panel was not topmost (Focus/expanded/home grid navigation — joystick
  moves block selection there, panel inactive with `pages=0`).
- View B (`0x2818b584`, page mirror `+0x5d`): stayed 0 in panel-A sessions
  (mirror copy runs only when `92e38(2)` gates equal — B is not the active
  view there, by design).
- GS category byte (`0x2818e84e`): never moved in any poll — the poll
  sessions never actually entered a GS category view (GS top ignores 6/7).

Static side (all proven against stock LT Entry 0 + Unicorn on the built LT
bins, `test_lt_page_keys.py` incl. the strips-state section `00e10ed`):
`PAGE_BYTE` twin, key codes 6/7, `moved()` pass-through, `lp_keys`
forwarding, afeec latches, DEC/INC with real helpers (92e10/92e38/92f64),
pages-gate (`page < pages-1` caps INC), B-view own paging on 0x27/0x28, GS
category `c2bf4` clamp 0..2 — all symmetric and correct as far as the
harness models. No code fix was shipped (nothing provable); the one link no
harness can model is the real framework dispatch order/topmost selection
against the Look A strips paint.

**Open point (visible behaviour):** in the strips/edit state the user still
sees no backward paging on PAGE LEFT, while the stock byte can decrement
without the visible strip page following. Remaining hypothesis: in strips
state `afeec` is not reached for physical 6/7 (`lp_keys` forwards to stock
`cb7bc`, which ignores them), so strips page only via joystick
up/down virtualization. The designed fix for that branch (forward physical
6/7 from `lp_keys` to afeec/DEC on LT only, Floor bins unchanged) is ready
but must be proven by one device session entered in the strips state
(Amp+Cab edit with parameter strips visible, joystick DOWN ×3 while polling
A.page: increments there would exonerate dispatch; rows advancing without
A.page moving proves the branch). Until then: PAGE buttons page in the
panel state (Focus off, block move-selected), joystick up/down pages in
picker/strips states, and inside GS categories after entering them.

### Stale `settings_lt.bin` regression fix & tracked LT `.bin`s (`V5b`, 2026-12-28)

Audit of built LT modules caught `NAM_LT=1 settings.py --check` failing:
`m4/settings_lt.bin` on disk (timestamped before `3d2069d`) was untracked
under `helix-floor/.gitignore` (`*.bin`) and still held the old `RECORDS + 0xc`
literal `0x284ef98c` at `+0x4a8` instead of `0x284f0e40` (`0x284f0e34 + 0xc`).
As a result, `ART_LOOKA_V5.hxf` (`f92f5800…`) accidentally embedded the stale
settings binary (unlike V3/V4, which had `0x284f0e40`).

- Reassembled `m4/settings_lt.bin` (`2,672 B`; `NAM_LT=1 settings.py --check`
  PASS for both Floor and LT) and force-tracked the five previously untracked
  LT ARM binaries (`settings_lt.bin`, `floor_dsp_meter_lt.bin`,
  `focus_emmc_lt.bin`, `unbound_info_lt_set.bin`, `unbound_info_lt_fn6c_set.bin`)
  so future rebases/checkouts cannot silently pick up stale on-disk binaries.
- Rebuilt V5b from the same recipe:
  - Base (`V5b_base`): `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_V5b_base.hxf`
    — MD5 **`d285d94d16cb01939d580e14c19671b3`** (`47,847,677 B`, payload `32bd3cfc8a8d8fa831785c7fe044d226`).
  - Look A (`ART_LOOKA_V5b`): `scratch/Helix_LT_v3.80.0_NAM2_INFO_MIRROR_STORE_METER_ART_LOOKA_V5b.hxf`
    — MD5 **`b10256b84eb4da58b6ba6e080913c5b5`** (`47,919,817 B`, payload `668ef4a3f3d46768d1f6c6794304a1d1`).
- Verified: `0x284f0e40` present (`0x284ef98c` absent), `SET_STEP = 0x28129591`
  present, V5b boot blob byte-identical to committed `m4/look_boot_lt.bin`
  (`13,288 B`), Unicorn M4 (`look_reset`, `lb_delay`, `check()`, `switch_on()`,
  `settings.mark_shown(look_a)`) ALL PASS.

### Four static Quick Wins retargeted & combined (`V6`, 2026-12-28; device-validated 2026-12-29)

Enabled under `build_floor2.py --lt` (`NAM_LT=1`), all Floor binaries byte-identical (`--check` PASS):

1. **`NAM_NAMES` (Real-Gear names, `stage_main.rename`):**
   - Already table-relative (`TAB2_BASE_PTR`, `TAB2_CNT_INSN`, `BLIST_PTR_TAB`, `BLIST_CNT_TAB`).
   - Verified `helix-floor/names/real_names.csv` against stock LT Entry 4: **533 / 533 models found** (0 missing), renaming 533 Table 2 rows and 751 browser items.
2. **`NAM_BLOCK_LOOK` (`m4/block_look.s` → `m4/block_look_lt.bin`, `300 B`; Floor `292 B` unchanged):**
   - Guarded `.equ` literals + `.if LT_STORED` branch in `fe_block` (`STORED_WORD = 0x281f73f8`, `[+0]*128 + [+4]`, matching `focus_emmc_lt`).
   - All three `focus_emmc_lt.bin` patch offsets (`FE_NAM_SLOT 0x4c4`, `FE_STORED_CALL 0x6ea`, `FE_PICK_SITE 0x62c`) match verbatim.
   - Unicorn M4 verified `fe_choose`/`fe_pick` on `setlist=2, preset=5` (`stored=261`, `pid=42` → `scene=3, pic=7`). Placed at `0x1008c474` after `focus_emmc_lt`.
3. **`NAM_BRIDGE_PORT` (`m4/bridge_port.s` → `m4/bridge_port_lt.bin`, `632 B`; Floor `632 B` unchanged):**
   - All LT twins verified against stock LT Entry 0: `REGION` (`0x28078000..0x2807a800`, `REGION_MD5 = 1696d4bae0c6893f5cbc3a92c7225a40`), boot call `SITE = 0x2811c510`, `EDIT_INIT = 0x280e9628`, `SERVICES = 0x280f8054` / `SERVICE_TABLE = 0x280f805c`, `CTOR/HEARTBEAT/OPTION/BIND/LISTEN` at `+0x6be0` (`0x281123d4..`), `VT = 0x28112a18` (`VT_FLUSH = 0x28112a24`, `FLUSH = 0x28111c39`), `PREFIX_RESET = 0x280edb84` (`HEADS = 0x281d04bc`), `REPLY_FUNCS` (`0x280edcac`/`0x280edf08`/`0x280ee16c`/`0x280ee3ac`), `UNLOCK_SITES` (`+0x5f8` → `0x2815d2b8`), `TASKS = 0x10086258`, `LOCK/UNLOCK/CURRENT/TASK_NEW/TASK_START` veneers verified.
   - `bridge_port.check_stock` / `apply` / `verify` PASS on stock LT Entry 0; Floor `test_bridge_port.py` PASS.
4. **`NAM_IR_FILTER` (`m4/ir_filter.s` → `m4/ir_filter_lt.bin` `784 B`, `m4/ir_filter_lite_lt.bin` `804 B`; Floor `784`/`804 B` unchanged):**
   - All 6 LT patch sites & literals verified in stock LT Entry 0: `VENEER = 0x2815d160` (`KERNEL_SEND = 0x1000d9d9`), `WINDOW = 0x281517c8` (`STEP_FN = 0x28129591`, `STEP_RET = 0x281517d1`), `ASSIGN = 0x2814f41c` / `ASSIGN1 = 0x2814f424` (`ASSIGN_BODY = 0x2814f2a1`), `CORE = 0x2814e760` (`CORE_REST = 0x2814e769`), `CORE7 = 0x2814e82c` (`CORE7_REST = 0x2814e835`), `CORE_ADJUST = 0x28151acd`.
   - Adds Global Settings > Unbound page 2 (`0xce ir_filter.enabled`).

**Combined V6 images (built & Unicorn-verified; device test pending):**
- Base (`V6_base`): `scratch/Helix_LT_v3.80.0_NAM2_V6_base.hxf` — MD5 **`f18213417c8a58993c472855a9a2aa29`** (`47,842,363 B`, payload `faa3d58174acaa8872579ff1b64510c9`).
- Look A (`V6_LOOKA`): `scratch/Helix_LT_v3.80.0_NAM2_V6_LOOKA.hxf` — MD5 **`29f3b067390b50344e86cb65a3616460`** (`47,917,052 B`, payload `3d7be97db8f1d804231bee353f861026`).
- Verified: `KernelCheck` (34,877), `l6ia_verify`, `test_arm_guards`, `test_ir_title`, `bridge_port.verify`, `0x284f0e40` + `0x28129591` present, V6 boot blob byte-identical to `m4/look_boot_lt.bin`, Unicorn M4 (`look_reset`, `lb_delay`, `check()`, `switch_on()`, `settings.mark_shown(look_a)`) ALL PASS.
- **Device result (2026-12-29, `V6_LOOKA` `29f3b067…`): PASS.**
  - Read-only USB probe (`pid=0x424a`): `0x4f` answers `feat=['mirror', 'meter', 'focus', 'art', 'irfilter', 'real', 'blk', 'store', 'store_emmc']`, `store.versions=1`, `mf=ok`, `set=316 B`; Bridge Port `BP_STATE (0x28078498)`: `state=1` (port `0x03F1` UP), `err=0`, `free_tasks_at_boot=21`, `lock_takes=466`; Settings low-ID records: `rec[57]=0x5e700000`, `rec[58]=0x50000000`, `rec[60]=0x2f400007`; NAM Store `SB_MAGIC=FN6C`, `SB_TREADY=1`; Look A boot header `00f0c3bc…` & `DELAY_SLOT=0x29f6098b` confirmed.
  - User confirmed on hardware: boot OK, NAM sound plays, real-gear names, IR/NAM filter, Settings, Look A, Focus View all look good. (Note: HX Edit cannot open USB directly while HX Edit Unbound holds USB exclusively — `0x03F1` is the firmware half for the PC link bridge.)

### Merge of `upstream/main` (`7dbaa30`, 274 commits / PRs #111–#130) & `V7` build (2026-12-29)

Merged `upstream/main` (`7dbaa30`) into `lt-port` (backup branch `backup/lt-port-pre-7dbaa30` at `c82880b`). Every Floor binary remains 100% byte-identical (`--check` PASS across all 13 Floor modules). All new unconditional/automatic upstream modules and Look A hooks were retargeted to verified stock LT Entry 0 twins:

1. **`title_row.py` / `m4/title_row_lt.bin` (`3,404 B`, PR #112, unconditional at `0x28030000..0x28031000`):**
   - `HOME_MD5 = f68fc12a03cba671dc49948c0193fffb`; all 38 LT twins verified in stock LT Entry 0.
   - **Halfword-aligned `SITE = 0x280abff2` (`2 mod 4`):** `site_patch()` emits `b.w tr_entry` + `nop; nop` (`00bf00bf`) on LT instead of Floor's word-aligned `ldr.w pc, [pc, #0]; .word target` (verified via Capstone disassembly against `V7_LOOKA.hxf`: `b.w #0x28030018; nop; nop`).
2. **`io_art.py` / `m4/io_art_lt.bin` (`39,985 B`, PR #128, automatic with `NAM_EMMC_ART=1` at `0x28035000..0x28040000`):**
   - `#ifdef LT_IO_ART` guards for all 6 C addresses (`HOME_MD5 = 0f2918296522473351350e5ea3100c81`).
3. **`model_names.py` / `m4/names_lt.bin` (`768 B`, PR #117+, automatic with `NAM_NAMES` at `0x28020000..0x28029000`):**
   - `#ifdef LT_NAMES` guards (`HOME_MD5 = b451832e944bb54d32a89edf876bebcc`, `SITE = 0x2809379a`, `SETTINGS_INIT = 0x28157c80`, `MODELS_NODE = R32(0x28190434u)`, `LAYER = 0x2818b390u`, `PANEL = 0x2818b3a4u`); enables live Default/Real model names toggle (`0xe8 names.models`).
4. **Updated `dsp_meter` / `focus_emmc` / `ir_filter` / `nam_store` / `nam_afb` / `screen_mirror` LT binaries:**
   - `m4/floor_dsp_meter.s` (`1,988 B`): added `KNOB_LAYER = 0x28194f7c` (`LT_KNOB_LAYER = 1`), `REQUEST = 0x2808a49d`, `PANEL_MODE = 0x2818b404`, LT `NOTICE = (0x280d6a24, 0x280d6a52, ab2fd38fe2e0f048489f251782c8e6c1)`. Fixed `plain_home` `LT_KNOB_LAYER` null-pointer check (`cmp r2, #1; blo ph_out` instead of `cbz`, which left `Z=1`/`eq` when `r2==0`).
   - `m4/focus_emmc.s` (`2,736 B`): added `REQUEST`, `SET_PICTURE = 0x2808e6e9`, `PICTURES_AT = 0x284f17f0`; used Thumb-16 `adr r2, fe_scene` under `.if LT_STORED` so `.org 0x880` fits without altering Floor bytes.
   - `m4/ir_filter.s` (`892 B` / `940 B` lite): added `BLOCK_DESC = 0x2814f665`.
   - Reassembled `nam_store_cmd_lite_lt.bin` (`8,136 B`), `nam_store_emmc_lite_lt.bin` (`3,916 B`), `nam_afb_host_lt.bin` (`4,196 B`), `floor_mirror_lt.bin` (`1,572 B`).
5. **Look A (`m4/look_boot.c`, `m4/look_ask.h`, `m4/look_panel.c`) zero-leak audit & LT twins:**
   - `look_boot.c` + `look_ask.h` (first-time Default/Look A screen picker): `LAYER = 0x2818b390u`, `SURE = 0x281867c4u`, `ASK_PAD = 0x2808bd74u`, `PATHS_PAINT = 0x2808a49du`, `SET_GLOBAL = 0x28157275u`, `GLOBALS = 0x2812cae1u`.
   - `look_panel.c` (all PR #112–#130 additions guarded with `#ifdef LT_LOOK`): `TURN_SLOT = 0x2818f010u`, `TURN_STOCK = 0x280cbcd1u`, `PL_VIEW = 0x28192128u`, `CAT_INFO = 0x280ff490u`, `FN_FAV_HAS = 0x280b1fa9u`, `FN_W_IMG_SET/TXT_SET/TXT_COL/TXT_BOLD/IMG_ID` (`0x2808e991/e475/e4a9/e4d9/e6e9`), `NAM_VIEW = 0x2818f008u`, `FN_ML_SELECT = 0x280c9771u`, `FN_ML_REFRESH = 0x280ca021u`, `FN_CAT_GET = 0x280fef39u`, `PAINT_FRAME = 0x28179f64u`, `DIRTY/WLOCK/WUNLOCK` (`0x2808ef0d/ef1d/ef29`), and all 5 `VIOLET_HOOK` setters (`0x2808e160/dd70/dcb0/dce0/eb68`).

**Combined V7b images (with full NAM Capture Store + Version Store + Lite Pool, built, Unicorn-M4-verified, and device-validated 2026-12-29):**
- Note: initial `V7` build (`fa1f25d8…`) booted cleanly on LT (bridge port `state=1`, `title_row` / `io_art` / `model_names` / `settings` 672 B live-verified; First-Time Picker `look_ask.h` live-validated on hardware: `rec[58] 0x50000000 -> 0x50000001`, `rec[62] 0x50000000 -> 0x50002400`, `0x4f` switched live from `'line'` to `'real'`, `lb_status=2`, `DELAY_SLOT=0x29f70009`), but omitted `stage_store` because `NAM_TABLES_SDRAM=1 NAM_STORE_CMD=1 ...` were not set in the shell. Rebuilt as **`V7b`** with the full store switch set (`NAM_TABLES_SDRAM=1 NAM_STORE_CMD=1 NAM_STORE_EMMC=1 NAM_STORE_LITE=1 NAM_LITE_POOL=1 NAM_STORE_TITLE=1 NAM_RELEASE=1`):
- Base (`V7b_base`): `scratch/Helix_LT_v3.80.0_NAM2_V7b_base.hxf` — MD5 **`9a5de74f2fc03a388ba5ba437d4d7895`** (`47,833,530 B`, payload `8aa38862c957e96cd1b382c125d84295`; Lite pool `0x12a2d40..0x12a35bf`, FN6c `0x4f` info).
- Look A (`V7b_LOOKA`): `scratch/Helix_LT_v3.80.0_NAM2_V7b_LOOKA.hxf` — MD5 **`5bfc62e17dbee0e633a9ea9d92447710`** (`Entry 0 0x18792c -> 0x1ab704; SDRAM parts 128,220 B; boot code at 0x29f60000`).
- Verified: ALL 13 Floor `--check` + ALL 13 LT `--check` PASS; `test_settings_lt.py` PASS; `test_lt_page_keys.py` PASS; `test_screen_mirror.py` PASS; `test_unbound_info.py` PASS; Floor `test_bridge_port.py` & `test_block_look.py` PASS; Unicorn M4 (`UC_MODE_THUMB | UC_MODE_MCLASS`) full boot on `V7b_LOOKA.hxf` — **both `asked=1` (`lb_status=2`, `node.paint=0x1008e5d1`, `DELAY_SLOT=0x29f70009`) and `asked=0` First-Time Picker (`lb_status=6` → `ASK_PAD 0x2808bd74` → `ask_paint` → `PATHS_PAINT 0x2808a49c` → `lb_status=2`) 100% PASS**.
- **Device result (2026-12-29, `V7b_LOOKA` `5bfc62e1…`): PASS.**
  - Read-only USB probe (`pid=0x424a`): `0x4f` answers `feat=['mirror', 'meter', 'focus', 'art', 'irfilter', 'real', 'blk', 'store', 'store_emmc']`, `store={fmt:2, n:128, versions:1, kinds:[1,2,3], put_max:960}`, `mf=4096 B ("HXMF")`, `set=664 B`; Look A active (`lb_status=2`, `lb_ticks=3000`, `lb_bg=1`, `DELAY_SLOT=0x29f70009`, `node.paint=0x1008e5d1`, `pic_hook=0x1008e579`); `title_row` (`tr_colour=0x7b63ff`, `SITE=b.w tr_entry; nop; nop`), `io_art`, `model_names` (`NAM1`), and `bridge_port` (`state=1, err=0, free_tasks=21`) all live-confirmed; persisted settings `rec[58]=0x50000001` (`asked=1`), `rec[60]=0x2f4001c7`, `rec[62]=0x50002400`.

### Phase 4 (`NAM_PEDAL` / `NAM_LAYERS` / `NAM_PAIR` / `NAM_NOSENT`) + NAM UI (`NAM_AMP_LIST` / `NAM_VIOLET` / `NAM_VERSION_KNOB`) (`V8`, 2026-12-29)

Retargeted the NAM UI modules and enabled the full Phase 4 DSP model set (`NAM A2 Lite` 380, `NAM Pedal` 768, `NAM Lite 16` 516, `NAM Lite 14` 572, `PAIR` + `NOSENT`) alongside Capture Store + Version Store + Lite Pool + Look A under `build_floor2.py --lt` (`NAM_LT=1`). All 13 Floor binaries remain 100% byte-identical (`--check` PASS).

1. **`amp_list.py` / `m4/amp_list.s` → `m4/amp_list_lt.bin` (`3,428 B`, Floor `3,404 B` unchanged):**
   - Guarded `.equ` constants + `LT_NODES` (`MODELS_NODE = 0x28190434`, `cmp r0, #0; beq f_not; ldr r0, [r0]`) + `LT_STORED` (`STORED_WORD = 0x281f73f8`, `[+0]*128 + [+4]`).
   - LT `SYMBOL_PID = {0x1093: 380, 0x1096: 768, 0x1098: 516, 0x109A: 572}` (shifted `-1` vs Floor), `BLOCK_MD5 = daa9acbcdd9045087f11950f243ff8c5`.
   - Placed at `BLOCK_FREE = 0x28048000` (with `ITEMS_AT = 0x28040000`, `NAMES_AT = 0x280418f0`, `CALLS_AT = 0x28042f80`); boot hook patches `nam_afb` host's `afb_ncinit` word (`0x100152f0`) directly to `al_init` (`0x28048001`); appends 5th reset-copy part `AL_VENEER` at `0x29fa1800` (`['0x28048591', '0x28048595', '0x28048723', '0x280487fb']`).
2. **`version_knob.py` / `m4/version_knob.s` → `m4/version_knob_lt.bin` (`9,060 B`, Floor `8,984 B` unchanged):**
   - Guarded all 65 `.equ`s, added `.macro LD_PIDX reg` (Floor: `PRESET_IDX`; LT: `[+0]*128 + [+4]` via `r12` at all 9 sites) and `LT_NODES` dereference at `SCREEN0` (`0x28194f7c`).
   - Placed at `HOME = 0x28043000..0x28048000` (`HOME_MD5 = 5593dac60e958bf7a849292011f4974b`), all 32 LT `STOCK` byte checks verified, `PRESENT_CALL` (`0x2808a392`) → `bl 0x28044b7c` (`vk_frame`), `check_windows` (`seg2_len = 0x15D630`) & `check_params` & `verify_e0` PASS.
3. **`look_panel.py` + `stage_look.py` + `build_floor2.py`:**
   - Compiled LT Look A NAM+violet variant (`m4/look_panel_nam_note_violet_lt.bin` `10,584 B`, `m4/look_panel_far_nam_note_violet_lt.bin`, `m4/look_a_nam_note_violet_lt.json`).
   - Enabled `NAM_AMP_LIST`, `NAM_VIOLET`, `NAM_VERSION_KNOB` (and `NAM_LOOK=1` directly inside `build_floor2.py --lt` before `amp_list`/`version_knob`).

**Combined V8 images (built & Unicorn-M4-verified; ready for hardware test):**
- Phase 4 smoke (`V8a_base` / `V8a_LOOKA`, without NAM UI):
  - `scratch/Helix_LT_v3.80.0_NAM2_V8a_base.hxf` — MD5 **`20c8c44cd31e3f7cbf7c22a22eb3d977`**
  - `scratch/Helix_LT_v3.80.0_NAM2_V8a_LOOKA.hxf` — MD5 **`2ba311cb0d4571f89c194ea1dd5b0f05`**
- Full V8 (`V8_LOOKA`, Phase 4 + Capture/Version Store + Look A + `NAM_AMP_LIST` + `NAM_VIOLET` + `NAM_VERSION_KNOB` + `NAM_LB_B0=2` + `NAM_DSP_COST=3250` + all V7b features):
  - **`title_row.py` NAM-preset freeze fix (2026-12-29):** Hardware test on initial `V8` (`c1dd7944…`), `V8a`, and `V8c` froze immediately whenever any NAM preset was opened. Root cause: LT `POS` (`0x2808E2BC`), `SIZE` (`0x2808E2CC`), and `MOVE` (`0x2808E0EC`) in `title_row.py` were off by `+4` bytes (jumping mid-function and skipping `push {r4, r5, lr}` in `MOVE` → immediate stack corruption / hardfault on any NAM block). Fixed to exact stock LT entry points `POS = 0x2808E2B8`, `SIZE = 0x2808E2C8`, `MOVE = 0x2808E0E8`, reassembled `m4/title_row_lt.bin` (`3,404 B`, Floor `title_row.py --check` byte-identical PASS), and rebuilt `V8_LOOKA`:
  - `scratch/Helix_LT_v3.80.0_NAM2_V8_LOOKA.hxf` — MD5 **`b166b6f3fd0d4a9c253a3a999a0a346d`** (`47,916,966 B`, payload `300669a2f6aacc892e5ecf091c29f30f`, Entry 2 `4,736 B` spare, `KernelCheck` PASS steady mean `33,220` insns, Lite pool `0x12a2d40..0x12a35bf`).
- Verified: ALL 13 Floor `--check` PASS (byte-identical); LT `title_row.py --check`, `amp_list.py --check` & `version_knob.py --check` PASS; `test_settings_lt.py` & `test_lt_page_keys.py` PASS; `test_nam_pedal.py` & `test_nam_layers.py` SHARC sim PASS under `NAM_LT=1`; Unicorn M4 (`UC_MODE_THUMB | UC_MODE_MCLASS`) on `V8_LOOKA.hxf` (`b166b6f3…`): `title_row_lt` fixed `POS`/`SIZE`/`MOVE` verified, `look_reset` unpacked all 5 SDRAM parts (incl. `AL_VENEER` at `0x29fa1800`), `PRESENT_CALL` → `vk_frame`, `nam_afb.afb_ncinit` → `al_init`, `lb_delay` ×3000 → `check()` (19/19) → `switch_on()` (`DELAY_SLOT=0x29f70009`, `home_node.paint=0x1008e5d1`, `pic_hook=0x1008e579`) PASS.
- **Device result (2026-12-30, `V8_LOOKA` `b166b6f3…`): PASS.**
  - Hardware: boots cleanly and plays NAM presets without freeze (`title_row.py` `+4` fix resolved the crash).
  - Read-only USB probe (`pid=0x424a`): `amp_list_lt` live (`ITEMS=0x28040000`, `anchor=0x2800e9a8`, 4 NAM types, `vk_assign=0x28043de5`, `card_picture=0x29f91005`), `AL_VENEER` (`0x29fa1800`: `0x28048591/595/723/7fb`), `version_knob_lt` live (`vk_sb=0x29fc0000`, `vk_state=000001000000000b`), `bridge_port_lt` (`state=1, err=0, free_tasks=21, locks=15`), `SB_MAGIC=FN6C`; HX Edit Unbound `floorFirmwareSeen` detected `namCost=3250, pedal=true, lite16=true, lite14=true`.

### `NAM_TUNER_TRAILS` retargeted + HX Edit Link Bridge PC setup (`V9a`, 2026-12-30)

1. **`tuner_trails.py` (`NAM_TUNER_TRAILS=1`, PR #91):**
   - Verified all 3 LT twins in stock LT Entry 0: `SITE = 0x2814DE78` (stock `f0b583b004460f46`; `+0x505c`, `STRIDE = 0xB424` identical), `TUNER_RET = 0x280E02EB` (`0x280e02e6: bl 0x2814de78`, next `ldr r3, [sp, #0xc]` → `TRAILS_SP = 0x14` identical; `0x280e02d6` reads Global Setting `0x85`), `DSPMGR = 0x284EE4E0` (from `ENGINE` `0x28142eec`).
   - `test_tuner_trails.py` **627/627 PASS** for both Floor (byte-identical) and LT.
   - Combined image `scratch/Helix_LT_v3.80.0_NAM2_V9a_LOOKA.hxf` — MD5 **`e8dd24e3313928b06840213112121de0`** (`47,917,130 B`, wrapper `100 B` at `0x1001fd74`, Unicorn M4 PASS).
2. **HX Edit Link Bridge (PC side, `hx-edit-unbound` rebased onto `origin/main` `39098c5b`):**
   - Installed pinned `link-bridge/WinUSB.dll` (`link-bridge-2026-12-07`, SHA-256 `59a385dbc4f2f3b4378a1bc0bdf1ab1265ded81f8343382a23c02fca341785df`) and enabled `"linkBridge": true` in `%LOCALAPPDATA%\HX Edit NAM\settings.json`.
3. **`METRONOME` (`METRONOME=1`, PR #86) retargeted & device-validated in `V9_LOOKA` (2026-12-30: PASS):**
   - **M0 audio click engine (`m0_click.py`):** Helix LT Segment 3 (`0x20000000..0x200066c4`) is 100% identical to Floor — `GAP = 0x20006754..0x20006800` (`172 B`), `TX_POINTER = 0x20009518`, `TX_FROM = 0x200009bc` work unchanged.
   - **M4 tempo/beat engine (`m4/metro_m4.s`, `metro_m4.py`):** LT twins `HOOK_AT = 0x280DDDB4` (`tapTempo_onTap`), `CUR_PRESET = 0x2811b525`, `CORE_BPM = 0x28141895`, `TUNER_NODE = 0x28196b44` (dereferenced pointer on LT via `#ifdef LT_METRO`).
   - **Per-preset Beats/Accent storage (`m4/metro_preset.c`, `metronome.py`):** All 6 `PRESET_SITES` (`0x28104840`, `0x2810491c`, `0x28104644`, `0x2810d640`, `0x2810d990`, `0x2810da08`) and all 13 stock symbols (`SEEK`, `READ`, `EDITED`, `PAINT`, `REPLY`, `REPLY_ERROR`, `LOADING`, `FILE_OBJ`, `COMMANDS`, `STOCK_RECEIVE`, `STOCK_LOAD`, `STOCK_GET`, `STOCK_PUT`, tail `0x28102621`) verified in stock LT Entry 0.
   - **LT no-scribble-strip mode (`m4/metro_mode.c`, `metro_mode.py`, `m4/metro_core.c`):** Because Helix LT has no OLED scribble strips, `#ifdef LT_METRO` makes scribble-strip drawing a no-op and skips Floor-only `FSP_AT`/`SEND_LIT` hooks; holding the chosen Metronome footswitch (`enter()`) toggles `D.run ^= 1` (click ON/OFF) directly, while keeping **full TAP LED ring blink** (`RING_RGB = 0x2808a5b8`, `RING_MODE = 0x2808a640`, `TAP_PERIOD = 0x280ddc94`, `TAP_RING_ON = 0x280ddcc8`, `TAP_STOP = 0x280ddd28`, `TAP_RUNNING = 0x281c0ee4`, `TAP_LAST = 0x281c0ee0`, `TAP_COLOUR = 0x280de0ac`, `UI_MUTEX = 0x2817a318`, `UI_SEM = 0x2817b474`, `RINGS = 0x2817b338`, `RING_DIRTY = 0x2817b32c`, `RING_ANY = 0x2817b328`), `POST_AT/LIT = 0x2808b4fc/0x2808b500`, `DROP = 0x2817dc2c`, `SCAN = (0x2808b670, 0x2808b750)`, and Global Settings > Unbound > Metronome + HX Edit Metronome tile.
   - **Boot stub & reset-copy integration (`stage_metro.py`, `amp_list.py`, `build_floor2.py`):** `BLOB_AT = 0x2815D630`, `ZEROED_END = 0x285AC000`, `POST_A/B = 0x2817BB80/0x2817BB48`; sound bank `SNDB` (`550,176 B`, 8 sounds) appended as 6th reset-copy part to SDRAM `0x29830000..0x298b6520` (clean gap between LT stock top `~0x2982b8b0` and `MFBUF 0x29c04000`); `stage_metro`'s `boot_stub` (`0x100191ec`) reads `afb_ncinit` from current `e0` so it chains `al_init` (`0x28048001` → `nc_init`) + `afb_init` (`0x10015129`) + `mc_init` (`0x10018211`).
   - **Combined `V9_LOOKA` image (all device-validated V8 features + `NAM_TUNER_TRAILS=1` + `METRONOME=1`):**
     - `scratch/Helix_LT_v3.80.0_NAM2_V9_LOOKA.hxf` — MD5 **`e5e9a574a6e530d77577ff8b5696ccc1`** (`48,385,904 B`, payload `2d2e321743276701f77b58f88803926e`, Entry 0 `0x233c38 B` of `0x400000`, Entry 2 `4,736 B` spare, `KernelCheck` PASS `33,220` insns, `l6ia_verify` ALL OK).
     - **Verified:** Floor `metronome.build` (`12,780 B`, 27 syms), `amp_list.py --check` (Floor + LT), `title_row.py --check` (Floor + LT), `test_tuner_trails.py` (627/627), `test_settings_lt.py`, `test_lt_page_keys.py` ALL PASS. Unicorn M4 (`UC_MODE_THUMB | UC_MODE_MCLASS`) on `V9_LOOKA.hxf`: `title_row_lt` fix, `tuner_trails`, `m0_click`, all 6 `PRESET_SITES`, `boot_stub` (`0x2811ae70` → `0x100191ec` chaining `al_init`/`afb_init`/`mc_init`), `look_reset` unpacking all 6 SDRAM parts (`AL_VENEER` + `SNDB` @ `0x29830000`, `n=8`), Look A `switch_on()` (`lb_status=2`, `DELAY_SLOT=0x29f70009`, `home_node.paint=0x1008e5d1`, `pic_hook=0x1008e579`), and `mc_init()` (`TAP_AT 0x280dddb4` → `0x100160a9`, Floor `FSP_AT` untouched) ALL PASS.
     - **Device result (2026-12-30, `V9_LOOKA` `e5e9a574…`): PASS.** Boots cleanly, NAM presets load & play, Home/Focus View works, **Metronome confirmed working on hardware**; read-only USB probe confirmed `POST_LIT=0x1008e5dd`, `lb_status=2`, `DELAY_SLOT=0x29f70009`, `RECORDS 0x284f17f0=0x50002400`, `TAP_AT=0x100160a9`, `SNDB @ 0x29830000 (n=8)`, `BOOT_SITE -> 0x100191ed`, `BP_STATE=1`, `SB_MAGIC=FN6C`.
4. **`BROWSE` (`BROWSE=1`, PR #90) retargeted & device-validated in `V10b_LOOKA` (2026-12-30: PASS):**
   - Retargeted all 9 C/header files (`m4/browse_rows.h`, `m4/browse_meter.c`, `m4/browse_core.c`, `m4/browse_draw.c`, `m4/browse_presets.c`, `m4/browse_chain.c`, `m4/browse_draw_chain.c`, `m4/browse_picker.c`, `m4/browse_wheel.c`) under `#ifdef LT_BROWSE` (`browse_rows.h` under `#if defined(LT_BROWSE) || defined(LT_LOOK)`), plus `browse.py`, `stage_browse.py` (`PLACE_MD5 = f373f3bad4d141407ff0f0462373b771`), `amp_list.py` (`nam_note_violet_browse_lt`), and `build_floor2.py`.
   - Verified all **143 LT hook sites** (16 `PRESET_HOOKS`, 2 `DRAW_HOOKS`, 30 `PICKER_HOOKS`, 38 `WHEEL_HOOKS` — LT compiler tail-merged the two `set_output` calls into `0x280929ca`, 49 `CHAIN_MOVES` at exact `+0x67c`, 6 `CHAIN_HOOKS`, 2 `CHAIN_DRAW_HOOKS`) and all ~150 C symbols/globals (`NOW = 0x10009bec`, `LISTS = R32(0x2808c288)`, `CHAIN_POSITION/HALF = 0x281fafc0/c4`, `CHAIN_GRID = 0x281934a8`, `CHAIN_HELD/TURNED = 0x2818eefc/fd`, `BW_SWITCHES/CONTROLLERS = 0x2818b70c/0x281868a0`, `TITLE_*` at `+0x670`, `INPUT/OUTPUT_NAMES/PICTURES` at `+0xfc`, pointer-dereferenced `PRESET_PAINT_IS_STOCK`/`PICKER_PAINT_IS_STOCK`) against stock LT Entry 0.
   - Compiled LT Look A browsing variant `m4/look_panel_nam_note_violet_browse_lt.bin` (`10,532 B`), `m4/look_panel_far_nam_note_violet_browse_lt.bin`, and `m4/look_a_nam_note_violet_browse_lt.json`.
   - **Combined `V10_LOOKA` image (all device-validated V9 features + `BROWSE=1`):**
     - `scratch/Helix_LT_v3.80.0_NAM2_V10_LOOKA.hxf` — MD5 **`42e705b9acb79d1ff137b55d9782b776`** (`48,396,157 B`, payload `e762da8eb60517136f5be2c15882c2ed`, Entry 0 `2,310,868 B`, Entry 2 `4,736 B` spare, `KernelCheck` PASS `33,220` insns, `l6ia_verify` ALL OK).
     - **Device bug & fix (`V10b_LOOKA`, 2026-12-30):** On hardware, `V10_LOOKA` froze immediately when switching into the Preset Menu with Browse `Presets / Load = 0.5 s`. Root cause (reproduced in Unicorn M4 as `UC_ERR_READ_UNMAPPED` @ `0x2808e19c`): in `m4/browse_draw.c` (`#ifdef LT_BROWSE`), `LABEL_STYLE` (`0x2808e4d8`) and `LABEL_COLOUR` (`0x2808e4a8`) pointed to the `text_list` wrappers (`text_list_set_picked` / `text_list_set_row_colour`) instead of the text-label setters `0x2808e190` / `0x2808e160` — so on the first faded paint (`preset_faded=1`), `fade_rows()` passed a label widget to `text_list_set_picked`, which dereferenced `[label + 0x20]` + `picked * 0x30` → HardFault. Full LT Browse address audit caught two more `#ifdef LT_BROWSE` bugs: `m4/browse_wheel.c` `CATEGORY_INFO` pointed to the category table data (`0x280ff490`) instead of the lookup function (`0x280fef38`), and `m4/browse_draw_chain.c` `CH_FRAME(n)` base was `0x285acdb0` instead of LT `FB0 = 0x285accd8` (+`0xd8`). Fixed all three, rebuilt **`scratch/Helix_LT_v3.80.0_NAM2_V10b_LOOKA.hxf`** — MD5 **`b7ad278aa23aadfab9c0079ef319dc52`** (`48,395,603 B`, payload `f067c8a8f5205fb6741a53d63850c179`), and verified in Unicorn M4 (`V10_LOOKA` reproduces crash @ `0x2808e19c`; `V10b_LOOKA` executes real `LABEL_STYLE`/`LABEL_COLOUR`, `br_draw_presets`, 0.5 s `br_ticked` → `PRESET_LOAD(0, 1)`, and `CATEGORY_INFO(2)` cleanly).
     - **Verified:** Floor `m4/browse.bin` 100% byte-identical (`21,672 B`), Floor `amp_list.py --check` & `test_tuner_trails.py` (627/627) PASS; LT `browse` module (`21,684 B`, `BRW1` @ `0x28050000`, all 143 hooks patched, `branch_targets` & `hxf_ram.app_segments` PASS); Unicorn M4 on `V10_LOOKA.hxf`: `look_reset` unpacking all 6 SDRAM parts (`nam_note_violet_browse_lt` + `AL_VENEER` + `SNDB`), Look A `switch_on()` (`lb_status=2`, `DELAY_SLOT=0x29f70009`), `mc_init()`, and `br_at_load` (`0x2810b064` → `br_count_preset_load` → `0x2810b068`) ALL PASS.

### NAM A2 Full AFB: BUSY byte correction (2027-01-01)

The Floor's busy byte is `0x2818A325`, and `m4/metro_core.c` / `m4/metro_preset.c` confirm it is the preset-loading
byte (`LOADING`). Its LT twin is `0x281916C9` (same files under `LT_METRO`), so Phase 8's retarget of `LT_EQUS`/`STOCK`
(`nam_afb.py`) and `fullnam_route.BUSY` to `0x281916C9` is the semantically correct one. The Phase 3c LT host binary still
embedded `0x2818B470`: that byte is a different busy guard (getter `0x2809352C` + setter `0x28093550`, one caller at
`0x280B2F9E`), not the preset-loading byte; `0x2818B471` is a never-cleared init latch. After commit `a33bef4` put the host
back into the `NAM_LT=1` `nam_afb.py --check`/`--assemble` variant set, `--check` failed on that stale literal
(`0x2818B470` in the bin vs `0x281916C9` from current source). Fix: rebuilt `m4/nam_afb_host_lt.bin` with
`NAM_LT=1 python nam_afb.py --assemble --update-symbols` (only the 3-byte literal changed; `nam_afb_lt.bin` /
`nam_afb_lite_lt.bin` unchanged, `--check` passes for all three LT variants). `auto/lt_store_diag.py` now reads
`BUSY = 0x281916C9`; `LATCH471` stays as the old latch reading.
- **Device validation (`V10c_LOOKA`, 2027-01-01): PASS.** Built `scratch/Helix_LT_v3.80.0_NAM2_V10c_LOOKA.hxf` via `build_lt.py` (`48,395,604 B`, payload MD5 `9529b572820ef6124a86dc6fcb2e74c3`, file MD5 `f91c51d07baa9a496867553fd985e4ed`, `KernelCheck` PASS `33,220` insns, `l6ia_verify` ALL OK). Read-only SDRAM peek probe on live Helix LT confirmed `APP_STARTED=1`, `BUSY(0x281916c9)=[0, 0, 0]`, `CORE_PTR=0x284e9148 (state=2)`, `RC_DSP0`/`RC_DSP1` capped to `0x3bca80` (`valid=1`, `cnt=855/854`), `SB_MAGIC=FN6C`, `mount=1`, `TREADY=1`, `LDSP=0x505`, `LCNT=154`, `LFAIL=0`, `LMIR0=38` / `LMIR1=38`; preset switching and NAM A2 Lite capture playback confirmed working on hardware.
