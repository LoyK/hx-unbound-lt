"""The ARM facts the record-reset hook builds on. Nothing here patches anything; every constant is pinned against the
stock image (Entry 0 disassembled with capstone; Entries 2, 4, 5) and the decoded DSP program. Firmware 3.80.0. ARM addresses are Thumb code addresses (even; add 1 to call). Tags: [verified] = read in
full and checked against the bytes offline; [inferred] = follows from what was read, not traced to the end; [unit] =
measured on the unit (the reads of 2026-12-04 and later).

ALLOC = 0x28117B2C (the fx-record allocator) [verified]. Arguments: r0 = appDsp, r1 = the DSP struct (this DSP's
0xB424-byte flow record), r2 = the block type (byte 0 of the descriptor). The descriptor itself is NOT an argument.
It keeps r0 in r6 and r1 in r5 and branches on r2 (0x10..0x12 and 0x21 take the big records 13, 14, 15; others the
first free of 0..n-1, then 13..15). It returns the record (r0), or 0 when none is free.
ALLOC_CALL_SITE = 0x28118924, the bl inside insertBlock 0x281188EC, stock bytes ff f7 02 f9 [verified]. At that bl:
r0 = appDsp (copied from r6), r1 = the DSP struct (insertBlock's own r1; no instruction on any path from the entry
writes it), r2 = the block type (ldrb from [r5] at 0x2811890E), r5 = the descriptor (insertBlock's 5th argument,
loaded at 0x281188F4 from [sp, #0x38] after a 9-register push and sub sp, #0x14; not written again), r8 = &record
(the 6th argument), r6 = appDsp, r3 / r7 = the position. A 0 result branches (0x2811892C) to the -0x13 return at
0x28118A98 with nothing loaded [verified]. The allocator's only other caller is 0x28118B54 (bl at 0x28118B9A), the
re-record step of replaceBlock (see COVERAGE).

REC_OFF(n), REC_INUSE, DSP_INDEX_OFF [verified]. In the DSP struct: byte +0 = the DSP index (appDsp init 0x28119CA4
stores its dsp argument there at 0x28119CD6); byte +0xAC4 = the number of normal records, 13 (the mov.w #0xd at
0x28125342); record n at +0xAF0 + n x 0x9F4 for n = 0..12 (the allocator's add.w #0xAF0 and addw #0x9F4) and at
+0x8C54, +0x9648, +0xA03C for 13, 14, 15 (the allocator reads their in-use words at +0x8C78, +0x966C, +0xA060; appDsp
init's second loop starts at +0x8C84 = record 13 + 0x30). In use = bit 0 of the record's word +0x24 (ldr [rec, #0x24],
ands #1). Record fields the reset touches: +0x2C the harness class symbol, +0x30 the fx.i slot node, +0x34 the
model sub-slot node, +0x4C the harness's bypassMode parameter id; +0x04 holds the DSP index once allocated.

FULL_SYMBOL [verified]: the descriptor is {byte +0 block type, word +4 model A's symbol, word +8 model B's}. The
block-cost getter 0x28134FB4 reads [desc + 4] and looks it up in Table 1 by symbol (0x28134E30); loadBlock 0x2811F2CC
loads that symbol's class into the first sub-slot. So the hook recognises the NAM block by [r5 + 4] == the NAM
model's symbol, the value stage_main.py gives Table 1's NAM row: Entry 4's words[2] of stage_main.NAME
('HD2_AmpNAMLite'; FULLNAM1 keeps the name and changes only the display name). It is 0x1094 (Table 1
row (0x1094, preset id 380, 0, cost 3600)); the build must take it from the image it builds (nam_symbol()), not from
this constant. Block type: the NAM browser items are copies of Clarity's (types 0x11, 0x12, 0x21); 0x28134FB4 charges
two models for types 0x10, 0x12, 0x20, 0x21 (mask 0xFFFA over type - 0x10), so with cost 7500 only the plain amp
type 0x11 fits beside the 1500 base [verified: read; the browser's behaviour inferred].

RESET_CALLS (RESET_STATUS = "pinned"): per borrowed record, in order, with dspIf = [appDsp + 0xC] + 4 and node =
[rec + 0x30]:
  1. appDspIf_findClassOption 0x28116754 (dspIf, node, 0x913 HD2_AppFxHarnessMono, &opt, 0)    [verified 0x28119DF2]
  2. appDspIf_loadClass 0x281167AC (dspIf, node, opt)                                           [verified 0x28119E0C]
  3. rec + 0x2C = 0x913                                                                         [verified 0x28119E1C]
  4. appDspIf_findParam 0x28116768 (dspIf, node, 0x917 bypassMode, rec + 0x4C)                  [verified 0x28119E30]
  5. appDspIf_findChild 0x28116718 (dspIf, node, 0x914 modelSlot, rec + 0x34)                   [verified 0x28119E4A]
  6. appDspIf_findClassOption (dspIf, [rec + 0x34], 0xEA HD2_AppNullModelMono, &opt, 0)         [verified 0x2811FEFC]
  7. appDspIf_loadClass (dspIf, [rec + 0x34], opt)                                              [verified 0x2811FF0C]
Steps 1-5 are appDsp init's body for each of records 0..12, byte for byte the same calls and arguments (read in full,
0x28119DBE..0x28119E60). Steps 6-7 are the null-model load releaseBlock 0x28116AF8 runs through 0x2811FE78 for IR
and cab-unit blocks, whose harness is the same 0x913 (so 0xEA is an option of its modelSlot). Each call returns < 0
on failure; the hook must then return 0 (the add fails with -0x13). Order matters: step 5 after step 2, because a
class load gives the slot new child nodes (the kernel's createMembers 0x1000CA1C makes them after every load
[verified: read]; that the old ones are dropped was not traced [inferred]); for fx.14 / fx.15 no sub-slot node exists
until step 2 has run [inferred: the ARM never loads a class there before].
What it does on the DSP: the kernel's loadClass 0x1000D78C -> instantiate 0x1000CAF8 always sends the load (0x13 from
the resource cache, else 0x03) and then 0x04 per member; no same-class early-out [verified: read]. Symbol 0x913 is
DSP class 0x600007 and 0xEA is 0x6000C9 (Entry 5 blobs' top types) [verified], i.e. exactly the two classes of
fn1_layout.BOOT_CLASS. So after steps 1-7 the record's harness table holds FxHarnessMono and its depth-2 table
NullModelMono, whatever it held before [inferred: the end state; the kernel's interlock checks those
class words on every call, so a wrong end state gives silence, not a corrupted weight].
fx.14 / fx.15: their DSP boot state is the same as fx.0..12's, FxHarnessMono + NullModelMono [unit: the
BOOT_CLASS read]; it comes from the root graph build at bring-up, not from the ARM: appDsp init's loop for records
13..15 (0x28119E78..0x28119EA8) only finds the slot node and stores symbol 0x2F2 (none) at +0x2C, and loads no class
[verified]. The same 7 steps reset them (fx.13..15 accept the four small harness classes [verified]).
Afterwards their +0x2C reads 0x913 instead of 0x2F2: loadBlock reloads the harness only when +0x2C differs from the
one it needs, so an amp later reloads AmpHarness and a mono effect reuses FxHarnessMono with the fresh sub-slot node
from step 5; both match the DSP [inferred from loadBlock's compare at 0x2811F2CC, read].
Not needed: +0x24 (the record is not in use; loadBlock clears its stereo bit 2 itself), +0x54 / +0x70 (the allocator
clears them on allocation), +0x9F0 (cleared on detach).

SEND_ORDER_NOTE: see the string below [inferred on the ARM side, verified on the DSP side].

CLASS_WORD_ORDER = "before" [verified: read]. A class load builds the new composite through sw:001792C5 (composite
ids: the descriptor = parsed composite table + 7 x (id - 0x600000)) -> sw:00179615 (marks it, zero-fills its H5
object-record range, resets the heap cursors in its frame) -> sw:001796F2, whose first stores after the frame saves
are member table word 0 (sw:0017973A), word 11 = the class descriptor (sw:0017973C, DM(M7, I5) with I5 = table + 12
and M7 = -1) and words 12..15 = -1. Only after that does it take heap space and bind each member (the first call is
sw:00179880; the init hooks run from sw:001799C1). So the member table's class word changes before any of the new
block's instance memory is written; the H5 records written before it are not borrowed. Residual: the walk
sw:00179FF2 (old primitives' +2 hooks) runs before the bind, on the old tree; for a record in boot state that is the
harness and null model, whose memory is outside the borrowed chunks [inferred from the chunk rule, unit-measured].

ZERO_COST_MODELS = () [verified, recomputed by the test]: stock Table 1 has 823 rows and none with cost 0; every one
of the 802 models with a browser item has a Table 1 row.

MODEL_KNOB_DEFAULT = 1 [verified]: the NAM model's slot-1 parameter 'Model' (pid 7) is the stock
HD2_ImpulseResponse2048Mono 'Index' record with its default kept (patch_amp.NAM_PARAMS default None): int, 1..128,
default 1; the HD2_AmpNAMLite record reads the same. With PLAY_SLOT 2, a new Full block starts in standby.

EP_DMA_STOCK_REFS = () [verified, recomputed by the test]: no decoded instruction of the stock DSP program (91,639,
both code areas) names 0x180B, 0x180C, 0x1820..0x1826 or 0x1830..0x1836 as an immediate or direct address, and no
32-bit data word of Entry 2's INIT_L32 blocks holds one. The stock's own 0x18xx accesses are 0x1800 (a MODE1 mask),
0x1801, 0x1812..0x1817, 0x181D, 0x181E, 0x1851, 0x1853, 0x1856. (Not covered: an address built at run time from
other values; none of the IOP-window immediates found is a DMA base.)

COVERAGE (a concern for the record-reset hook, not a fact it can ignore) [verified: read]. The hooked bl is reached by add,
paste onto an empty position, move to the other DSP and preset load (all through the add 0x28125C80). It is NOT
reached when a block is replaced in place by the Full model: replaceBlock 0x2811FF2C (the change dispatcher's path
for an occupied position, e.g. choosing "NAM A2 Full" for the only block on path 2: 1500 + X + 7500 - X = 9000
passes the cost pre-check) either reloads in the same record when the old block is an amp (types 0x11 / 0x12 ->
no allocator call at all; the Full block stays in that record, fx.13 or fx.14) or releases the record and calls the
allocator through 0x28118B54 (bl 0x28120002 -> 0x28118B54, bl 0x28118B9A -> ALLOC; there the descriptor is not in
a register). Without a reset there, the interlock refuses (NOT_BOOT) if any borrowed record holds a released block,
and the kernel reports WRONG_RECORD if the Full block landed in fx.14; the user's remedy is delete + add. A hook
site that sees every Full load is loadBlock 0x2811F2CC (appDsp, record, desc): its stock callers are 0x28116BB6
(reload in place), 0x28117CE8 (the allocator's eviction move), 0x28118936 (insert), 0x28120044 (replace).
"""

import os

LT = os.environ.get("NAM_LT") == "1"
_D_ALLOC = 0x6B48 if LT else 0     # LT shift in appDsp / insertBlock / IF_* (verified against stock LT Entry 0)

# ---------------------------------------------------------------------------------------------- allocator, call site
INSERT_BLOCK = 0x281188EC + _D_ALLOC
ALLOC = 0x28117B2C + _D_ALLOC
ALLOC_ARGS = {"r0": "appDsp", "r1": "dsp_struct", "r2": "btype"}
ALLOC_CALL_SITE = 0x28118924 + _D_ALLOC
ALLOC_CALL_SITE_BYTES = bytes.fromhex("fff702f9")         # bl ALLOC (same relative offset on Floor and LT)
ALLOC_FAIL_TARGET = 0x28118A98 + _D_ALLOC                 # beq.w at ALLOC_CALL_SITE + 8 -> the -0x13 return
OTHER_ALLOC_CALL_SITES = (0x28118B9A + _D_ALLOC,)         # in REPLACE_RERECORD; not the hooked site
DESC_LOAD = 0x281188F4 + _D_ALLOC                         # ldr r5, [sp, #0x38]: insertBlock's 5th argument
DESC_REG_AT_SITE = 5                                      # r5 = the descriptor at ALLOC_CALL_SITE
BTYPE_LOAD = 0x2811890E + _D_ALLOC                        # ldrb r2, [r5]
# [lo, hi): every instruction on the paths from insertBlock's entry to the bl (entry .. tbb; the four tbb targets;
# the type range check for 0x17..0x21)
INSERT_PATHS = tuple((a + _D_ALLOC, b + _D_ALLOC) for a, b in (
    (0x281188EC, 0x28118906), (0x2811890A, 0x28118924), (0x28118A16, 0x28118A22), (0x28118A74, 0x28118A8A)))

# ---------------------------------------------------------------------------------------------- the DSP struct
DSP_STRUCT_SIZE = 0xB424
DSP_INDEX_OFF = 0
N_FX_OFF, N_FX, N_FX_IMM_SITE = 0xAC4, 13, 0x28125342
REC_SIZE = 0x9F4
_REC_BIG = {13: 0x8C54, 14: 0x9648, 15: 0xA03C}
REC_INUSE = (0x24, 0)                                      # (word offset, bit)
REC_DSP_OFF = 0x04
REC_HARNESS_OFF, REC_SLOT_OFF, REC_SUBSLOT_OFF, REC_BYPASS_PID_OFF = 0x2C, 0x30, 0x34, 0x4C


def REC_OFF(n):
    """Record n's byte offset in the DSP struct (n = 0..15)."""
    if 0 <= n < N_FX:
        return 0xAF0 + n * REC_SIZE
    if n in _REC_BIG:
        return _REC_BIG[n]
    raise ValueError(f"no fx record {n}")


# ---------------------------------------------------------------------------------------------- appDsp init
INIT_DSP = 0x28119CA4
INIT_DSP_INDEX_STORE = 0x28119CD6                          # strb r6 (the dsp argument), [r4] (the struct)
INIT_REC_LOOP = 0x28119DBE                                 # records 0..n-1: r7 = rec + 0x34 (INIT_REC_PTR_BIAS)
INIT_REC_PTR_BIAS = 0x34
INIT_BIG_LOOP = (0x28119E78, 0x28119EAA)                   # records 13..15: findChild only, +0x2C = SYM_NONE

# ---------------------------------------------------------------------------------------------- DSP interface
APPDSP_IF_OFF, DSPIF_ADD = 0xC, 4                          # dspIf = [appDsp + 0xC] + 4
IF_FIND_CHILD = 0x28116718 + _D_ALLOC                      # (dspIf, node, name symbol, &node out)
IF_FIND_CLASS_OPTION = 0x28116754 + _D_ALLOC               # (dspIf, node, class symbol, &option out, 0)
IF_FIND_PARAM = 0x28116768 + _D_ALLOC                      # (dspIf, node, param symbol, &param id out)
IF_LOAD_CLASS = 0x281167AC + _D_ALLOC                      # (dspIf, node, option)
SYM_FX_HARNESS_MONO, SYM_MODEL_SLOT, SYM_BYPASS_MODE, SYM_NULL_MODEL_MONO, SYM_NONE = 0x913, 0x914, 0x917, 0xEA, 0x2F2
CLASS_OF = {SYM_FX_HARNESS_MONO: 0x600007, SYM_NULL_MODEL_MONO: 0x6000C9}   # symbol -> DSP class (Entry 5)
BOOT_14_15 = (0x600007, 0x6000C9)                          # fx.14 / fx.15 boot state on the DSP = fx.0..12's
NULL_MODEL_LOADER = 0x2811FE78
RELEASE_NULL_CALL = 0x28116B18                             # releaseBlock's bl NULL_MODEL_LOADER


def _call(step, fn, args, evidence, source, what, tag="verified"):
    return {"step": step, "fn": fn, "args": args, "evidence": evidence, "source": source, "what": what, "tag": tag}


# args: "dspif" = [appDsp + 0xC] + 4; "node" = [rec + 0x30]; "subslot" = [rec + 0x34]; "&opt" = a stack word;
# "rec+0x4C" / "rec+0x34" = addresses in the record. evidence = the stock instruction making the same call or store.
RESET_STATUS = "pinned"
RESET_CALLS = (
    _call("harness option", IF_FIND_CLASS_OPTION, ("dspif", "node", SYM_FX_HARNESS_MONO, "&opt", 0), 0x28119DF2,
          "init", "option index of HD2_AppFxHarnessMono in the fx.i slot"),
    _call("load harness", IF_LOAD_CLASS, ("dspif", "node", "opt"), 0x28119E0C,
          "init", "load FxHarnessMono into fx.i (DSP: 0x13 / 0x03, then 0x04 per member)"),
    _call("harness symbol", None, ("rec+0x2C", SYM_FX_HARNESS_MONO), 0x28119E1C,
          "init", "record the harness class symbol"),
    _call("bypass param", IF_FIND_PARAM, ("dspif", "node", SYM_BYPASS_MODE, "rec+0x4C"), 0x28119E30,
          "init", "the harness's bypassMode parameter id into the record"),
    _call("model sub-slot", IF_FIND_CHILD, ("dspif", "node", SYM_MODEL_SLOT, "rec+0x34"), 0x28119E4A,
          "init", "the new modelSlot node into the record"),
    _call("null model option", IF_FIND_CLASS_OPTION, ("dspif", "subslot", SYM_NULL_MODEL_MONO, "&opt", 0), 0x2811FEFC,
          "release", "option index of HD2_AppNullModelMono in modelSlot"),
    _call("load null model", IF_LOAD_CLASS, ("dspif", "subslot", "opt"), 0x2811FF0C,
          "release", "load NullModelMono into modelSlot (explicit: does not rely on the harness's default member)"),
)

# ---------------------------------------------------------------------------------------------- descriptor, NAM model
DESC_BTYPE_OFF, FULL_SYMBOL_OFF, DESC_MODEL_B_OFF = 0, 4, 8
FULL_BTYPE = 0x11
FULL_SYMBOL_SOURCE = ("Entry 4", "stage_main.NAME", "words[2]")
NAM_NAME = "HD2_AmpNAMLite"
FULL_SYMBOL_T2 = 0x1093 if LT else 0x1094                  # HD2_AmpNAMLite's string index when stage_model adds it first
BLOCK_COST, MODEL_COST = 0x28134FB4, 0x28134E30
TWO_MODEL_BTYPES = (0x10, 0x12, 0x20, 0x21)


def nam_symbol(image, name=NAM_NAME):
    """The NAM model's symbol (Entry 4 words[2]) in an .hxf / L6IA image: FULL_SYMBOL's value for that image."""
    import os
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    from upstream import TOOLS
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import patch_amp as pa
    data, _ = pa.load_l6ia_from_any(image)
    m = pa.find_model(pa.parse_entry3_full(pa.get_entry_swapped(data, 4)), name)
    if m["name"] != name:
        raise ValueError(f"{name} not in {image}")
    return m["words"][2]


# ---------------------------------------------------------------------------------------------- FN6a: three NAM models
# 380 = NAM A2 Lite keeps HD2_AmpNAMLite (so nam_symbol()'s
# default is LITE's symbol on FN6a); Full and the engine get their own names. Every FN6a builder takes the symbols by
# NAME from the image (fn6a_symbols) and the ids from Table 1, and asserts neither Full nor the engine is Lite's.
FN6A_LITE_NAME, FN6A_FULL_NAME, FN6A_ENGINE_NAME = NAM_NAME, "HD2_AmpNAMA2Full", "HD2_AmpNAMEngine"
FN6A_PIDS = dict(lite=380, full=383, engine=517)
# NAM Full with every NAM block (FN_ALL_BLOCKS): NAM Pedal, NAM Lite 16 and NAM Lite 14 beside the three, with
# their fixed preset ids (stage_main's; the editor's catalog and saved presets name them). FN_ALL_BLOCKS is the one
# constant; every builder reads it through fn_all_blocks() when it is called (stage_model, stage_full, stage_main, the
# PRE rebuilds): on (the release) NAM Full's build has the six models; off the build is the three-model one, byte for
# byte. On needs the DSP side that runs those blocks beside NAM Full (image L with the Pedal and layer code), which
# only the lite profiles build: the fallback profile without the lite store stays the three-model build whatever the
# constant says (fn_all_blocks).
FN_ALL_BLOCKS = True
FN_ALL_NAMES = dict(pedal="HD2_AmpNAMPedal", l16="HD2_AmpNAMLite16", l14="HD2_AmpNAMLite14")
FN_ALL_PIDS = dict(FN6A_PIDS, pedal=768, l16=516, l14=572)
FN6A_LITE_SYMBOL = FULL_SYMBOL_T2                          # 0x1094: HD2_AmpNAMLite's string index (stage_model adds it first)
# The three symbols stage_model gives on stock 3.80.0 (build_floor2.py --full): the listing demos' symbols
# (fullnam_route.demo_place). The builders read them from the image (fn6a_symbols); test_fn_release checks the build's.
FN6A_SYMBOLS = dict(lite=FN6A_LITE_SYMBOL, full=0x1096 if LT else 0x1097, engine=0x1098 if LT else 0x1099)


def fn_all_blocks(env=None):
    """The switch in force: FN_ALL_BLOCKS in a build of NAM Full (NAM_FULL=1) in a lite profile (fn_profile.LITE: the
    store holds Lite / Pedal captures), never in the fallback profile without it (NAM_FN_FULL_ONLY=1), whose build stays
    the three-model one byte for byte, and never without NAM Full (such a build may set NAM_LITE_POOL too). Read from env
    (os.environ) when called: NAM_FN_FULL_ONLY in the build's own process; NAM_FULL and NAM_LITE_POOL in its stages."""
    if not FN_ALL_BLOCKS:
        return False
    import os
    import fn_profile
    env = os.environ if env is None else env
    full = env.get("NAM_FULL") == "1" and not fn_profile.full_only(env)
    return full and env.get("NAM_LITE_POOL") == fn_profile.LITE["NAM_LITE_POOL"]


def fn6a_names():
    """{lite, full, engine} -> the FN models' internal names; with fn_all_blocks() also {pedal, l16, l14}
    (FN_ALL_NAMES)."""
    names = dict(lite=FN6A_LITE_NAME, full=FN6A_FULL_NAME, engine=FN6A_ENGINE_NAME)
    return dict(names, **FN_ALL_NAMES) if fn_all_blocks() else names


def fn6a_symbols(image):
    """{lite, full, engine} (with fn_all_blocks() also {pedal, l16, l14}: fn6a_names) -> their symbols (Entry 4 words[2]
    by internal name) in an .hxf / L6IA image. Asserts they all differ and that Full / the engine are not Lite's (nor
    0x1094)."""
    syms = {k: nam_symbol(image, n) for k, n in fn6a_names().items()}
    fn6a_check(syms)
    return syms


def fn6a_check(syms, pids=None):
    """The B1 guard on a {lite, full, engine[, pedal, l16, l14]} symbol dict (and, given, the preset ids: FN6A_PIDS, or
    FN_ALL_PIDS for the six models)."""
    assert len(set(syms.values())) == len(syms) >= 3, f"FN6a: Lite / Full / engine share a symbol: {syms}"
    for k in ("full", "engine"):
        assert syms[k] not in (syms["lite"], FN6A_LITE_SYMBOL), f"FN6a: the {k} symbol {syms[k]:#x} is Lite's"
    if pids is not None:
        assert set(pids) == set(syms) and pids in (FN6A_PIDS, FN_ALL_PIDS), \
            f"FN6a: preset ids {pids}, expected {FN6A_PIDS} or {FN_ALL_PIDS} for the symbols {sorted(syms)}"


# ---------------------------------------------------------------------------------------------- coverage
LOAD_BLOCK = 0x2811F2CC
LOAD_BLOCK_CALL_SITES = (0x28116BB6, 0x28117CE8, 0x28118936, 0x28120044)
REPLACE_BLOCK = 0x2811FF2C
REPLACE_RERECORD, REPLACE_RERECORD_CALL = 0x28118B54, 0x28120002

# ---------------------------------------------------------------------------------------------- message order
LINK_CHANNELS_INIT = 0x2810BF34
LINK_ROUTE_CALLS = (0x281157E6, 0x281157F4)                # {0x100} -> DSP 0's link, {0x200} -> DSP 1's
SEND_ORDER_TAG = "inferred"
SEND_ORDER_NOTE = (
    "Messages to one DSP arrive in send order. ARM [inferred]: each DSP has one control client in the kernel's DSP "
    "manager writing to one link channel (0x210 for DSP 1; boot routes {0x200, mask 0xFF} to DSP 1's link at "
    "0x281157F4), through one message-stream port whose cork holds queued messages and whose uncork flushes them "
    "(0x2810BCA0, 0x1001068C); no reordering step was found, but the port's queue was not read instruction by "
    "instruction. Stock depends on the order itself: a class load (0x13 / 0x03) is followed at once by 0x04 messages "
    "that the DSP refuses unless the parent built by that load is ready, and neither is waited for (replies of kind "
    "-2 are not awaited) [verified: read]. DSP [verified: read]: the host thread sw:001780A8 reads one incoming ring "
    "and handles one message at a time, replying before it reads the next header. So the reset's loads are applied "
    "on DSP 1 before the Full block's own harness and model loads that the stock insert sends after the hook returns.")

# ---------------------------------------------------------------------------------------------- DSP-side order
CLASS_WORD_ORDER = "before"
CW_BIND, CW_COMPOSITE, CW_FUNC = 0x1792C5, 0x179615, 0x1796F2    # sw: addresses (the listing's)
CW_TABLE0_WRITE, CW_CLASS_WRITE = 0x17973A, 0x17973C
CW_FIRST_MEMBER_CALL = 0x179880

# ---------------------------------------------------------------------------------------------- recomputed checks
ZERO_COST_MODELS = ()
MODEL_KNOB_DEFAULT = 1
MODEL_KNOB_RANGE = (1, 128)
MODEL_KNOB_SOURCE = ("HD2_ImpulseResponse2048Mono", "Index")
EP_DMA_REGS = (0x180B, 0x180C) + tuple(range(0x1820, 0x1827)) + tuple(range(0x1830, 0x1837))
EP_DMA_STOCK_REFS = ()
