# Helix LT port: what is retargeted, proven, and still unknown

Branch `lt-port` (local). Static only; nothing here has been flashed to an LT.
The LT's 3.80.0 image is the Floor's relinked; `NAM_LT=1` (set by
`build_floor2.py --lt`) selects the LT constants in each module, Floor values
otherwise. Method per site: exact stock-byte pattern in the LT image plus
instruction/semantics check, as in `helix-lt-nam/docs/research/HELIX_LT_FIRST_LOOK.md`.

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

Device probing needed later (read-only first, editor closed, recovery stock
file at hand): read the card struct's sector count through the poke/RAM-run
stub (as `auto/floor_emmc.py` does on Floor, with LT READ `0x1000504c`);
scan-read (never write) the candidate ranges — `0x3b7607`, the gap around
`0x3c0000`, `0x400000`, `0x45fff0` — and record blank (all-0x00/all-0xff) vs
content hash; only then write a manifest-sized probe to `0x45fff0`, read it
back through the firmware read, and clear it. Until then the LT 0x4f sends
no `mf` and there is no 0x13 store on LT.

## Phase 4: settings / Look A inventory (nothing implemented)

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

Adjacent, not in Phase 4 scope: `screen_mirror` uses exactly the editor
cluster whose LT twins Phase 1 proved (`m4/screen_mirror.s` literals are the
same REGISTER/WRITER/REGALL set), so its retarget looks like pure address
substitution; it was not implemented because the plain LT build does not
need it. `fn1_*` (NAM Full facts, 11 literals) twins are not located and
Full is out of scope for the LT plain build.
