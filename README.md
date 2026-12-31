# HX Unbound Floor

Custom firmware for the **Line 6 Helix Floor (3.80.0)**, built by patching your own copy of Line 6's stock firmware file on your own computer. Part of the [HX Unbound](https://github.com/Suddl3/hx-unbound) community.

**[Open the firmware builder](https://suddl3.github.io/hx-unbound-floor/floor-web/)** (Chrome or Edge, on a computer).

> **Unofficial and experimental.** Not affiliated with, endorsed by or supported by Line 6 or Yamaha Guitar Group. Installing modified firmware is at your own risk and may void your warranty. No firmware is distributed here, and a built file must never be shared. Rehearse the [recovery](helix-floor/README.md#install-and-recovery) before you install anything.

## Helix LT (this branch)

This fork's `lt-port` branch is the **Helix LT** port of the Floor firmware below: the same features, retargeted site by site to the LT's relinked stock image (`NAM_LT=1`, set by `build_floor2.py --lt`). Everything Floor-specific in the rest of this README (the web builder, the Floor stock file and its MD5, the Floor build commands) does **not** apply to the LT — use this section instead. The full, dated porting log with per-module evidence is [helix-floor/docs/LT_PORT.md](helix-floor/docs/LT_PORT.md).

**Status on a real Helix LT (3.80.0), as of 2026-12-30 (V10b):**

| Feature | State |
|---|---|
| NAM A2 Lite, NAM Pedal, NAM Lite 16, NAM Lite 14 (Phase 4 kernel set) | Device-validated (V8) |
| NAM Capture Store + Version Store + Lite Pool (editor `0x13`, `0x4f` identify with `mf`/`versions`) | Device-validated (V7b) |
| Look A screens (incl. Focus View, gear pictures, NAM violet, amp list) | Device-validated (V7b/V8) |
| DSP meter/numbers, Global Settings > Unbound, screen mirror/poke channel | Device-validated |
| Title row, I/O pictures (`io_art`), live model names (Line 6 / real gear) | Device-validated (V7b) |
| Version Knob (two knobs, snapshot keep) | Device-validated on LT (V8) |
| IR/NAM slot filter, block look, bridge port (PC link, port `0x03F1`) | Device-validated (V6/V7b) |
| Tuner Trails | Retargeted, tests pass (in V9/V10 images) |
| Metronome (per-preset beats/accent, TAP ring on LT) | Device-validated (V9) |
| Browsing settings (delayed/on-press loading) | Device-validated (V10b, incl. Preset-Menu freeze fix) |
| **NAM A2 Full (FN6c, `--lt --full`)** | **Retargeted and builds, but not yet functional/device-validated — do not rely on it** |
| Clock-stop fix, folder art (`NAM_ART`) | Refused on `--lt` (no LT twins); Powercab volume not tested on LT |

**Build (V10b, the current device-validated image).** You need your own stock **Helix LT** file `Helix_LT_v3.80.0_0x7d01f5efb.hxf` (MD5 `7505704bd858864e38147e776b3cb7b2`), Python 3.10+ with the dev requirements plus ziglang at the pinned version (`pip install -r requirements-dev.txt ziglang==0.17.1`; the ARM modules assemble through `python -m ziglang`). Roboto-Bold is **not** needed for an LT build (the LT Look A parts take the font tables from the committed far part). One `--lt` run builds everything, Look A included — `LOOK_COMPILE=1` must be in the environment or the integrated Look A step will refuse the prebuilt Floor parts:

```powershell
# PowerShell (Windows)
$env:PYTHONUTF8="1"; $env:LOOK_COMPILE="1"
$env:NAM_TABLES_SDRAM="1"; $env:NAM_STORE_CMD="1"; $env:NAM_STORE_EMMC="1"
$env:NAM_STORE_LITE="1"; $env:NAM_LITE_POOL="1"; $env:NAM_STORE_TITLE="1"; $env:NAM_RELEASE="1"
$env:NAM_SCREEN_MIRROR="1"; $env:NAM_DSP_METER="1"; $env:NAM_FOCUS_VIEW="1"; $env:NAM_EMMC_ART="1"
$env:NAM_SPLASH="C:/path/to/hx-unbound-lt/helix-floor/floor/splash/unbound_boot_lt.png"
$env:NAM_NAMES="C:/path/to/hx-unbound-lt/helix-floor/names/real_names.csv"
$env:NAM_BLOCK_LOOK="1"; $env:NAM_BRIDGE_PORT="1"; $env:NAM_IR_FILTER="1"
$env:NAM_PEDAL="1"; $env:NAM_PAIR="1"; $env:NAM_NOSENT="1"; $env:NAM_LAYERS="1"
$env:NAM_DSP_COST="3250"; $env:NAM_LB_B0="2"
$env:NAM_AMP_LIST="1"; $env:NAM_VIOLET="1"; $env:NAM_VERSION_KNOB="1"; $env:NAM_LOOK="1"
$env:NAM_TUNER_TRAILS="1"; $env:METRONOME="1"; $env:BROWSE="1"
New-Item -ItemType Directory -Force scratch | Out-Null
python helix-floor/floor/build_floor2.py Helix_LT_v3.80.0_0x7d01f5efb.hxf --lt -o scratch/Helix_LT_v3.80.0_NAM2_V10b_LOOKA.hxf
```

```bash
# bash: same variables, exported, then the same command
export PYTHONUTF8=1 LOOK_COMPILE=1 NAM_TABLES_SDRAM=1 NAM_STORE_CMD=1 NAM_STORE_EMMC=1 \
  NAM_STORE_LITE=1 NAM_LITE_POOL=1 NAM_STORE_TITLE=1 NAM_RELEASE=1 NAM_SCREEN_MIRROR=1 \
  NAM_DSP_METER=1 NAM_FOCUS_VIEW=1 NAM_EMMC_ART=1 NAM_BLOCK_LOOK=1 NAM_BRIDGE_PORT=1 \
  NAM_IR_FILTER=1 NAM_PEDAL=1 NAM_PAIR=1 NAM_NOSENT=1 NAM_LAYERS=1 NAM_DSP_COST=3250 \
  NAM_LB_B0=2 NAM_AMP_LIST=1 NAM_VIOLET=1 NAM_VERSION_KNOB=1 NAM_LOOK=1 \
  NAM_TUNER_TRAILS=1 METRONOME=1 BROWSE=1
export NAM_SPLASH=$PWD/helix-floor/floor/splash/unbound_boot_lt.png
export NAM_NAMES=$PWD/helix-floor/names/real_names.csv
mkdir -p scratch
python helix-floor/floor/build_floor2.py Helix_LT_v3.80.0_0x7d01f5efb.hxf --lt -o scratch/Helix_LT_v3.80.0_NAM2_V10b_LOOKA.hxf
```

Notes: do **not** set `NAM_FULL_NOTE=1` for this build (it asserts NAM Full + Look A mix letter `L`, which an `--lt` build is not). Dropping feature flags from the list builds smaller images (plain `--lt` with no flags is the plain NAM A2 Lite build); `--lt` refuses `--mix` and the still-unretargeted `NAM_CLK_STOP`/`NAM_ART`. A correct V10b build ends with KernelCheck PASS, `l6ia_verify` ALL OK and this payload MD5: `f067c8a8f5205fb6741a53d63850c179` (the `.hxf` file MD5 can differ in container padding).

**Install on the LT.** Install with Line 6 Updater (Offline Mode, choose the built file); a web error on the Updater's last page is harmless once it reports success or the unit restarts. Leave the LT on a preset **without** a NAM block before installing, so a bad build still boots NAM-free (see [Install and recovery](helix-floor/README.md#install-and-recovery)). After any install the LT starts on a factory setlist and stock Global Settings reset to defaults (the Unbound feature settings keep theirs). To go back: hold footswitches **6 + 12** while powering on (update mode), then install the stock LT 3.80.0 file; presets survive. Store captures go on the LT with HX Edit Unbound's Put on Floor (the LT-aware editor is the `lt-floor-look` branch of [LoyK/hx-edit-unbound](https://github.com/LoyK/hx-edit-unbound); it recognises the LT at USB `0x424a`, settable via `HX_PID`/`floorPid`); stock HX Edit can silently drop NAM blocks when it rewrites or backs up a preset — keep your own records. Rehearse recovery before the first install, and never share a built `.hxf`.

## New screens (Look A)

The Floor's own screens in [HX Edit Unbound](https://github.com/Suddl3/hx-edit-unbound)'s style, with input and output level meters and a QWERTY keyboard for names. Pictures from a Helix Floor, stretched to the shape of its screen.

Every build of the [firmware builder](https://suddl3.github.io/hx-unbound-floor/floor-web/) has it; **Global Settings > Unbound: Interface** on the Floor switches between Look A and Line 6's screens (Default), and the Floor asks once at the first start. On a PC, [`helix-floor/floor/stage_look.py`](helix-floor/floor/stage_look.py) adds it to a built image. It has run on a Floor with the NAM store, the NAM Lite blocks and NAM Full (the builder's mixes `SPMNLI` and `MNLFI`). Note your Global Settings before installing: an install resets the stock ones to their defaults ([feature settings](helix-floor/docs/SETTINGS.md) keep theirs). Its gear pictures (block tiles, model list, Focus View) come from a picture store loaded separately from a PC: see [Gear pictures on the Floor](helix-floor/docs/PICTURES.md). With the DSP meter, Global Settings has a seventh category, Unbound ([feature settings](helix-floor/docs/SETTINGS.md)): Look A then shows its cards four a row, each picture over its name; the Global Settings picture below shows the six stock categories.

| | |
|---|---|
| ![Home screen with block tiles, knob dials and level meters](helix-floor/docs/look-a/home.png)<br>Home | ![Focus View with the pedal's picture](helix-floor/docs/look-a/focus-view.png)<br>Focus View |
| ![Model list as a grid of pictures](helix-floor/docs/look-a/model-grid.png)<br>Model list | ![Preset list in two columns](helix-floor/docs/look-a/preset-list.png)<br>Preset list |
| ![Input settings as channel strips](helix-floor/docs/look-a/input.png)<br>Input | ![Output settings as channel strips](helix-floor/docs/look-a/output.png)<br>Output |
| ![Merge settings as channel strips](helix-floor/docs/look-a/merge.png)<br>Merge | ![QWERTY keyboard on the Rename Preset screen](helix-floor/docs/look-a/keyboard.png)<br>Rename and Save |
| ![Global Settings as cards](helix-floor/docs/look-a/global-settings.png)<br>Global Settings | ![Command Center as cards](helix-floor/docs/look-a/command-center.png)<br>Command Center |
| ![Global EQ curve](helix-floor/docs/look-a/global-eq.png)<br>Global EQ | |

## Firmware and editor

**This repository owns the Floor firmware. The maintained editor companion is [HX Edit Unbound](https://github.com/Suddl3/hx-edit-unbound)** (formerly hx-edit-nam). Start with [EDITOR.md](EDITOR.md) for the compatible source preview and installation instructions. Do not assume an upstream editor ZIP or a private development candidate is our current Floor editor.

The firmware builds on [savedadodo's Floor port](https://github.com/savedadodo/helix-floor-nam-lite/tree/helix-floor), with its history and attribution retained. The port's README is kept as [README_FLOOR_NAM.md](README_FLOOR_NAM.md). Current build, feature options, install and recovery are in [helix-floor/README.md](helix-floor/README.md).

Merged source includes the PAIR kernel option, custom model names, DSP timing/headroom tools and an **opt-in screen mirror**. Defaults remain conservative: DSP cost 3600; screen mirror disabled. Cost 3250 findings apply to the PAIR layout. Author-reported hardware tests and later offline hardening are distinguished in [REVIEW-2026-11-12.md](REVIEW-2026-11-12.md). Merging source does not authorize or perform a firmware flash.

We maintain the Floor experience across these two repositories, selectively bring in useful upstream features, and offer reusable fixes back. Firmware and editor versions remain separate and are paired by an explicit model/parameter contract; see [EDITOR.md](EDITOR.md).

This repository exists to take the Floor further than NAM, the way [HXtra](https://github.com/wisemandenny/hxtra) took the HX Stomp further: new functionality on the Floor's UI and control processor, not only on its DSPs.

## What we want to build

| Goal | State |
|---|---|
| Keep NAM A2 Lite on the Floor working and in step with the Floor port | Inherited, builds from `main` |
| A feature engine for the Floor's main program (small, self-checking patches, one module per feature), modelled on HXtra's | Not started. HXtra's tooling is on the [`integration/hxtra-tooling`](../../tree/integration/hxtra-tooling) branch to port from |
| A metronome | In every build of the web builder and of `build_floor2.py --mix`; Off until it is switched on at the Floor (Global Settings > Unbound: Metronome) |
| Browsing settings: presets, models and chain blocks load after a chosen delay or on a press, not on every move | In every build of the web builder and of `build_floor2.py --mix`; each is at Default until it is changed at the Floor (Global Settings > Unbound: Browsing). Tested on a Floor with Look A; with the original screens in the emulator only |
| Powercab volume: an expression pedal sets the master volume of Powercab cabs on L6 Link | In every build of the web builder and of `build_floor2.py --mix`; Off until a cab's Vol Source is set at the Floor (Global Settings > Unbound: Powercab). Ran on a Floor with two Powercab 112 Plus cabs on EXP 3; EXP 1 and EXP 2 in the current build in the emulator only |
| More menu options on the NAM blocks, for amp and pedal captures | Not started, scope to be written down |
| A maintained Floor editor, NAM library and TONE3000 workflow | [HX Edit Unbound](https://github.com/Suddl3/hx-edit-unbound) and its [setup guide](https://github.com/Suddl3/hx-edit-unbound/blob/main/docs/FLOOR-SETUP.md): NAM library, TONE3000 browsing, capture artwork, DSP meter and Level presets (a test build, exercised on one Floor) |

The plan, in order, is in [ROADMAP.md](ROADMAP.md). How to work here is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Where this comes from

Each project keeps its own ownership and licence. This repository does not replace any of them.

| Project | Owner | What it is to us |
|---|---|---|
| [hx-stomp-nam-lite](https://github.com/nocaseguy/hx-stomp-nam-lite) | nocaseguy (Derek Bui) | The foundation: the NAM A2 Lite kernel in SHARC assembly, the SHARC assembler and simulator, the `.hxf` tools. Its README is kept as [README_UPSTREAM.md](README_UPSTREAM.md). |
| [helix-floor-nam-lite](https://github.com/savedadodo/helix-floor-nam-lite/tree/helix-floor) | savedadodo | The Helix Floor port (`helix-floor/`, `floor-web/`). `main` here starts from its `helix-floor` branch with the full commit history. |
| [HXtra](https://github.com/wisemandenny/hxtra) | wisemandenny | Custom firmware for the HX Stomp on the same foundation: the feature engine, the main-program patches and the research notes this project learns from. HX Stomp only: its patches do not apply to the Floor as they are. |
| [HX Edit NAM](https://github.com/andreidevs/hx-edit-nam) | andreidevs | Editor upstream; features are reviewed and selectively brought into [our Floor editor fork](https://github.com/Suddl3/hx-edit-unbound). Existing attribution and licence remain intact. |

HX Unbound Floor is to helix-floor-nam-lite what HXtra is to hx-stomp-nam-lite: a separate project layered on top of it. Fixes to the Floor's NAM kernel and DSP work that the plain NAM port can use are offered back to that repository.

This is a standalone repository with imported history, not a GitHub fork, so GitHub does not list it in the hx-stomp-nam-lite fork network. The lineage is in the commit history and in this table.

## Build

**In the browser:** the [firmware builder](https://suddl3.github.io/hx-unbound-floor/floor-web/) builds the firmware from your own
stock file: one firmware with everything in it (mix `SMNLFIV`), the NAM store and NAM Full included. Its one box, **Keep my captures in User IR slots**,
off by default, builds `SPMNLV` instead: no NAM store, no NAM Full and no IR filter (they do not all fit without the store).
That box is temporary: it is there for this release only and is planned to go away with the next firmware release.
What the screens show is set on the Floor, in Global Settings > Unbound ([feature settings](helix-floor/docs/SETTINGS.md)).
The page's source is [floor-web/](floor-web/index.html), published by the manual `pages` workflow. Any other mix of options is
for developers: `build_floor2.py --mix`.

**The NAM store.** Unless the box is ticked, the NAM blocks play the capture at their Model number in the Floor's
NAM store, not in a User IR slot; with it ticked they play captures from User IR slots. Store captures go on the Floor with
[HX Edit Unbound](EDITOR.md)'s NAM store support (Put on Floor); stock HX Edit cannot do it (see
[EDITOR.md](EDITOR.md#nam-store-builds-and-stock-hx-edit)). On a Floor coming from an IR-slot build, captures still in User IR
slots are silent until the editor's Lite migration (Review, then Move) has moved them into the store (each to the number of its
slot where it can, and it tells you which Model to set where it cannot): get it before you install a store build, and run
the migration before you play those presets. Restart the Floor afterwards, so that the model list shows the moved captures by
name. The User IR slots keep their copies. The builder's converter makes User IR `.wav`
files, for the build with the box ticked.

**A NAM block's title.** In every build, the knob panel's title of a selected NAM block reads `NAM Lite`, `NAM Full`,
`NAM L16`, `NAM L14` or `NAM Pedal`, then the capture's name. For the four amp types the name starts at one place, so a
Version knob step changes the word and leaves the name where it is. The word and the title's icon are in NAM's colour: the
Amp icon for the four amp types and a pedal outline for the Pedal; with Look A and a picture store a capture's own
picture takes the icon's place. A NAM block's chain tile, where it would show the plain amp box (a capture without a
picture, or a build without pictures), shows an amp box with its type (Lite, Full, L16, L14) or a pedal with NAM, in
NAM's colour and dimmed as the stock tiles are when bypassed. Look A's model list shows the same drawings for the NAM
models and for captures without a picture ([`title_row.py`](helix-floor/floor/title_row.py)). The Favorites list shows a
favorite made of a NAM block with the title's icon. HX Edit shows the blocks as before.

**On a PC:** you need Python 3.10+, `capstone`, and your own Line 6 stock `Helix_Floor_v3.80.0_0x7d01f5efb.hxf` (MD5 `805caa03e8a30fd6ff7892f32ed5a9f4`):

```bash
PYTHONUTF8=1 python helix-floor/floor/build_floor2.py path/to/Helix_Floor_v3.80.0_0x7d01f5efb.hxf -o Helix_Floor_v3.80.0_NAM2.hxf
```

Details, install and recovery: [helix-floor/README.md](helix-floor/README.md).

## Maintainers

[Suddl3](https://github.com/Suddl3) and [savedadodo](https://github.com/savedadodo). Questions and discussion: the Discord linked from the [HX Unbound hub](https://github.com/Suddl3/hx-unbound).

## Licence

GNU General Public License v3 or later, as the projects it builds on. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
