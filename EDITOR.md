# Floor firmware and editor pairing

The maintained desktop companion is **[HX Edit Unbound](https://github.com/Suddl3/hx-edit-unbound)** (formerly hx-edit-nam). Its current branch is `main`; the `floor` branch is an older source preview retained only for history. The direct installation guide is **[FLOOR-SETUP.md](https://github.com/Suddl3/hx-edit-unbound/blob/main/docs/FLOOR-SETUP.md)**.

We keep the firmware here and desktop workflow there. That lets Suddl3 and savedadodo (Red Dragon) preserve the Floor's tested workflow while reviewing upstream features on their merits. We continue crediting the source projects and contributing useful fixes upstream. A fork is a maintained integration boundary, not a claim to have written the underlying editor or NAM engine.

## Current released contract — December 9, 2026

| Component | Version/contract |
| --- | --- |
| Official desktop prerequisite | Windows Line 6 HX Edit 3.82 and drivers |
| Official firmware input | Helix Floor 3.80.0, built locally; never distribute a patched `.hxf` |
| NAM block | Normal `HD2_AmpNAMLite`, preset ID 380, original eight parameters |
| Floor editor | [HX Edit Unbound v0.8.2](https://github.com/Suddl3/hx-edit-unbound/releases/tag/v0.8.2) or later from `main` |
| Setup/documentation channel | [`setup.ps1` and `start.ps1`](https://github.com/Suddl3/hx-edit-unbound/blob/main/docs/FLOOR-SETUP.md) on editor `main` |
| Converter | `andreidevs/helix-lt-nam` tools at `c948347`; not LT firmware for the Floor |

The setup guide gives the clone, dependency and launch commands. Clone `main`, run `setup.ps1` once, and use `start.ps1` from then on. Use your own TONE3000 account and publishable key. The scripts make a working copy of the installed official HX Edit; they do not install or flash Floor firmware.

The editor supports the normal NAM A2 Lite block, the shortened-layer blocks below, and NAM Pedal workflows from v0.7.9. That means it can identify the models and move a matching capture version between them; it does not prove that every firmware flag combination has run on hardware. The editor's current README still marks NAM Pedal firmware as untested. `NAM_555` / `--e555` remains outside this contract.

The old `floor` branch, Candidate 53, `--floor-library`, and Candidates 54–57 were source-preview installation paths. They are retained only as history and are not current installation targets. Existing clones can move to `main` with the migration commands in the editor setup guide.

## NAM Lite 16 / NAM Lite 14 (`NAM_LAYERS=1`) — November 29, 2026

A build with `NAM_LAYERS=1` skips the layers a light capture leaves empty (IR word 7 = layers / 32) and adds two blocks beside NAM A2 Lite. Without the flag the build is unchanged (the all-on mix stays byte-identical to `main`).

| Block | Symbol | Preset ID | DSP cost | Plays |
| --- | --- | --- | --- | --- |
| NAM Lite 16 | `HD2_AmpNAMLite16` | 516 | 2800 | captures distilled to 16 layers (`nam_refine --layers 16`) |
| NAM Lite 14 | `HD2_AmpNAMLite14` | 572 | 2575 | captures distilled to 14 layers |

A full capture on either block plays silence, by design. The costs are measured on a unit: one call takes 0.857 / 0.787 of NAM A2 Lite's cycles (meter build, 47.4K / 40.7K / 37.3K cycles), times 3250.

Pair it with HX Edit Unbound [v0.7.6](https://github.com/Suddl3/hx-edit-unbound/releases/tag/v0.7.6) or later. It reads the blocks and their costs from the Floor's 0x4f reply and offers each capture's **Light** (16) and **Lighter** (14) versions, putting each on its matching block. An older editor does not know blocks 516 / 572.

## Newer firmware options and the editor

### NAM Pedal

HX Edit Unbound v0.7.9 or later can switch a selected NAM block to NAM Pedal for a Pedal capture version and back again, while preserving the block's knobs. The firmware option remains experimental and off by default. The editor workflow is implemented, but its current README says the NAM Pedal firmware pairing has not been tested on hardware.

### IR / NAM slot filter (`NAM_IR_FILTER=1`)

This firmware option changes knob stepping and the first slot chosen when a model is added on the Floor. The editor does not need a special pairing change: slot values sent directly by the editor, presets, or snapshots are accepted as-is. The editor still verifies and manages the chosen slot itself.

### NAM tables in SDRAM (`NAM_TABLES_SDRAM=1`)

This changes where the firmware stores its model tables and frees code-cave space. It does not change model IDs, parameters, captures, or the editor protocol, so it needs no editor-side option.

### Look A, Floor art, and `.live.json`

**New screens (Look A)** is a firmware-builder preview option and requires the builder's DSP meter / Focus View option. HX Edit Unbound v0.8.0 or later can send the Floor's gear pictures, capture pictures, scenes, and later look changes from its **Art packs** / **Floor look** pages.

The first send or a write needs the small `*.live.json` developer file downloaded beside the built firmware. It records the addresses and firmware hash for that exact build; do not reuse one from another image. Reading the Floor's current art status uses the firmware's identify query and does not need this file. The editor asks for the file when a write needs it.

Look A and the art workflow have more limited hardware coverage than the normal NAM editor contract. Keep the builder and editor warnings: the current builder mixes were emulator-tested, an earlier Look A build ran on one Floor, and the editor's full art send is documented as experimental.

## Updating and cooperating

- Each maintainer uses this pairing document and the linked setup guide, rather than independently choosing the newest firmware and editor from unrelated repositories.
- Review upstream releases/commits before an integration batch and record adopt/adapt/defer decisions. No automatic merge or scheduled watcher is configured.
- Preserve the NAM sidebar, preview restoration, current-preset Clear protection and installed-slot verification when integrating a new editor feature.
- Changes to model IDs, parameter types/order, capture format or DSP variants need a paired editor change and explicit compatibility evidence.
- Record source commit, build flags and local firmware hash with hardware results. Keep author-reported and independently reproduced results distinct.
- Close all editors before using direct-USB research/mirror tools. Do not flash or change a working unit merely because documentation or a source PR was merged.

## Short collaborator note

> I'm keeping a Floor-focused HX Edit fork so the NAM workflow stays consistent with HX Unbound Floor, while still bringing in useful upstream features and contributing fixes back. Use the released editor from `main` and follow [our current setup guide](https://github.com/Suddl3/hx-edit-unbound/blob/main/docs/FLOOR-SETUP.md); older `floor`-branch previews and Candidate builds are history, not installation targets.
