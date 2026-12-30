#!/usr/bin/env python3
"""FN6b island (route B). Imports fn6a_island (never edits it): FN6a's unhook, poll, sentinel, chain helpers and pins are
reused; the island text, its data layout, its room and its contracts are this module's.

    python fn6b_island.py            the report: labels, room table, data, kinds, boot spec, entries

ROUTE B: the busy pre-check is KEPT; HV0..HV5 are FREED (the kernel build NOPs the six `CALL HVk` in KCODE on
both DSPs: hv_free()); UI0 / isl_unk / PL / NSIL are OUT. The island starts at PATCH_PM (ISLAND = PATCH_PM: record
word 5 changes from FN6a's PATCH_PM + 6). Room: the span holds code_room() = 100 instructions below D = 8 data words;
the island is 99 of them, which in the HV-inclusive count (FN6a's 100 included HV0..HV5) is 105 of 106:
103 for route B + 2 for the sticky busy record BZ (isl_bz, after the grow).
Route A (busy out, NSIL out, HV0..HV5 kept, ISLAND = PATCH_PM + 6) is assembled for the record: 99 of 100.

The island in FN6b (both routes; route B shown):
  ISLAND     save R0..R2 in SV0..SV2, L0 = 0, classify the tag: FULL_TAG -> K_F, LIM_TAG | n -> K_L, else silent
             (FN6b: an unknown tag is not counted; NSIL is gone, its word holds BZ)
  isl_k      MODE = the call's kind -> ISL_OWN, else isl_for
  ISL_OWN    the own-kind tail: SEEN = BLOCK_CTR, R0..R2 back, JUMP KENTRY (the F0L dispatcher's Full path too)
  isl_for    (NEW, the head test) MODE = GROWK (an F0L variant resident) -> JUMP F0L_DISP
  ISL_FOR1   (the dispatcher's leave re-enters here) route B: the busy pre-check FIRST (moved ahead of the quiet test,
             0 instructions: it now guards the grow too); the quiet test (Full never waits, K2) whose fail goes to
             isl_gr (NEW) instead of silence; TX_FREE (DSP 1); DSP 0 leaving F: CALL UNHOOK
  isl_go     MODE = SW, then ISL_GW
  ISL_GW     (NEW entry) SENT = R0 (the invalid sentinel: SW for a swap, 0 for a grow), TCB0's EI = R1, the chain,
             the poll (POLL_MAX 1,660), off, the sentinel check, the flush, MODE = R1, SEEN = BLOCK_CTR
  ISL_SIL    16 zeros through I2, R0..R2 back, RTS (no count)
  isl_gr     (NEW, the grow) a quiet-failed call (only a Lite call can fail it): ROLE 0 and MODE K_F (R0 = ROLE +
             MODE - K_F = 0) -> R1 = GROWK, JUMP ISL_GW with R0 = 0. Else silent.
  isl_bz     (NEW, route B) the busy pre-check's branch: BZ (0xB73B4, FN6a's NSIL word) = DMAC0 AND
             ISL_BUSYM, then ISL_SIL. Sticky: the last busy hit since power-on (0 = never). The host reads it.

Design choices (all cost 0 instructions):
  D1  The grow enters at ISL_GW, after `MODE = SW`, not at isl_go. MODE stays K_F through the grow: a grow never
      writes image F's live words, so image F is whole whatever the chain does. A cut / timed-out grow
      leaves MODE = K_F: Full keeps playing and the next Lite call retries the grow. Entering at isl_go, a failed
      grow would leave MODE = SW with LP0 still hooked (the grow runs hooked); the next swap would then skip the unhook (ROLE +
      MODE = SW is not K_F): chain L would overwrite EP0 under a live LP0 callback (sim control "grow_go").
  D2  The grow's invalid sentinel is 0 (no kind code, not SW), from R0 = ROLE + MODE - K_F (a subtraction, not a
      COMP). SENT = 0 after a call means "a grow started and did not complete"; SW: a swap did not complete.
      Without it a same-variant regrow cut before its last run passes on a stale SENT = K_F0Lx (sim control
      "grow_noinv").
  D3  Route B's busy pre-check sits at ISL_FOR1's head, before the quiet test, so the grow and the dispatcher's leave
      (it re-enters at ISL_FOR1) are guarded as the swap is (ISL_GW's contract: channel 0 idle). Without the
      move the quiet-fail branch would bypass it.
  D4  isl_gr is placed after ISL_SIL's RTS (nothing falls into it). Placed before the silence block, a
      completed swap to F would fall through into it and start a grow at once.
  D5  GROWK is the FIRST span data word (0x9B958) so MODE and TCB0 keep FN6a's addresses (0x9B959.. ; host reads
      unchanged).
  D6  The unknown tag goes straight to ISL_SIL (NSIL is out); FN6a's release island counted it.

GROWK (the F0L variant to grow / resident): span data, boot value K_F0L14. Read by the island at the head test (MODE
  = GROWK -> F0L_DISP) and at isl_gr (the grow's target R1). Written ONLY by the F0L dispatcher's regrow row, always
  together with MODE = K_F. Its values are K_F0L13 / K_F0L14: the DDR2 address of that variant's grow chain table,
  the value the grow's sentinel run writes into SENT, and MODE's value while that variant is resident. Invariant:
  MODE is one of K_F, K_L, SW, GROWK; MODE = GROWK only after a grow to GROWK completed (SENT checked).
FSEEN / the census (I0_L, C_L) / the adopt TCB: tail words (tail_layout()'s layout, persistent size from
  B0), zeroed by every grow's tail run (FSEEN 0 = "no Full call since the grow"), written by the dispatcher only. The
  island never reads or writes them.

A1 for the F0L relink, fn6b_f0l (pins-free, no FULLNAM / stage / build import): LABELS (route B), labels(route), f0l_equs(kinds),
  DADDR, DATA, D, SPAN, SENT, SCR, CHAIN_SLOT, NT_MAX, POLL_MAX, SW, N_QUIET, QMASK, K_F0L14_FN6A, KINDS_PLACEHOLDER,
  K_F0L13_B1 (0x2A2077, or 0x2A207F with 192-word slots in image L: K_F0L13_ROWS; fn6b_images.K_F0L13), KINDS_FN6B
  (the stage build's kinds), F0L_DISP (0x92640 =
  LKA_PM: B0's dispatcher entry in both variants; every default here), tail_layout(), GROW_ALLOWED, GROW_RUNS_PLAN.
For the kernel build (C1, nam_full2_floor under NAM_FN6B=1): compose(), hv_free() (the six NOPs carry labels FN6B_HVNOPk),
  hv_nop_check(); for G2 / B1: check_f0l_disp(), check_hv_nops(), hv_sites(), check_k_f0l13_b1()
  (K_F0L13_B1 == fn6b_images.K_F0L13, clean child).
"""
import collections
import functools
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import fn6a_island as FI  # noqa: E402  (pins-free at import: upstream, sasm, fn2_layout, t2_layout)

L, tl, sasm = FI.L, FI.tl, FI.sasm

# ================================================================== A1: what B0 / B / C / G import (pins-free)
ROUTE = "B"                                   # the route the stage build uses
ROUTES = ("A", "B")
HV_FREE = {"A": False, "B": True}             # route B: HV0..HV5 freed (C1 NOPs the six CALL HVk in KCODE)
VARIANT = "FN6b"

# kept from FN6a (the same objects)
SPAN, SENT, SCR, NT_MAX, CHAIN_SLOT, SW, N_QUIET, QMASK, M_QUIET = (FI.SPAN, FI.SENT, FI.SCR, FI.NT_MAX,
                                                                      FI.CHAIN_SLOT, FI.SW, FI.N_QUIET, FI.QMASK,
                                                                      FI.M_QUIET)
FULL_TAG, LIM_TAG, P_LIM, KENTRY, BUSYM = FI.FULL_TAG, FI.LIM_TAG, FI.P_LIM, FI.KENTRY, FI.BUSYM
R2P, TCB0_LAST, HV_USED = FI.R2P, FI.TCB0_LAST, FI.HV_USED
Q_SNAP, Q_CNT, Q_SVI, Q_SVL = FI.Q_SNAP, FI.Q_CNT, FI.Q_SVI, FI.Q_SVL   # the unhook's drain words (FN6a's)
POLL_MAX = 1660                               # DMAC0 reads before a swap / grow is given up (island word 61,
                                              # PM 0x92613). Unit: 632..638 reads a swap (5 TCBs): 2.6x below.
                                              # A read costs ~16.6 cycles on the chip (inferred: a swap's ~10.5K
                                              # / 635 reads, not measured), so a time-out is ~27.6K. The hot block,
                                              # a Lite served first (image L: up to 56.7K on the unit) + stock's
                                              # rest (~61.5K) + one time-out, is ~146K of DSP 0's 150K and reaches
                                              # it at ~19.1 cycles a read (+15 %); two time-outs + stock: ~118K. The
                                              # slowest healthy sim chain (1,351 reads) is 1.23x below; at ~14.3
                                              # cycles a read, 1.06x. Every margin rests on the inferred 16.6. The F0L
                                              # adopt copy keeps its own bound (fn6b_f0l.ADOPT_POLL).

# span data: GROWK first (D5), then FN6a's MODE / TCB0 at FN6a's addresses
DATA = ["GROWK"] + list(FI.DATA)
D = len(DATA)                                 # 8: code_room() stays 100 for D = 7..9
H4_DATA = ["SEEN", "SV0", "SV1", "SV2", "BZ"]  # BZ (route B): the sticky busy record, in FN6a's NSIL word
                                              #   0xB73B4 (UI0 / PL, 0xB73B5..6, unused in FN6b)
H4D = FI.H4D                                  # 0xB73B0
DADDR = dict({n: SPAN[1] - D + k for k, n in enumerate(DATA)}, **{n: H4D + k for k, n in enumerate(H4_DATA)})
H4D_RANGE = (H4D, H4D + len(H4_DATA))
# The debug twin's poll record: FN6a's PL word (H4D + 6 = 0xB73B6, outside H4D_RANGE: no island data,
# no boot word, unused in FN6b) gets the poll's count left at a completed swap or grow, in the debug kernel only
# (apply_poll_record). POLL_MAX - PL = the DMAC0 reads the chain took; the host reads DM(PL) on either DSP. The release
# keeps the flush's NOP.
PL = H4D + 6
PL_OLD = ("    R0 = MODE2;                         // stock's flush, verbatim (KCODE2): the cache off around it\n"
          "    BIT SET MODE2 0x10;\n"
          "    NOP;\n"
          "    FLUSH CACHE;\n")
PL_NEW = PL_OLD.replace("    NOP;\n", f"    DM({PL:#x}) = R2;                  // (debug twin) the poll's count left (POLL_MAX - polls): "
                                     f"the NOP's slot\n")


def apply_poll_record(text):
    """The debug twin's poll record: in ISL_OFF's flush (`R0 = MODE2; BIT SET MODE2 0x10; NOP; FLUSH CACHE;`, after the
    chain finished and SENT checked) the NOP -> `DM(PL) = R2;`. One instruction in the same slot (FLUSH CACHE still
    comes one instruction after the cache disable), the same cycles; no PC moves; R2 = the poll's count left. A
    timed-out or failed chain never reaches it (PL keeps the last completed one). nam_full2_floor applies it to the
    composed kernel when nam_full_floor.DEBUG (NAM_FN_OVERLAY set); never in the release."""
    assert text.count(PL_OLD) == 1, "fn6b_island: the island's flush (ISL_OFF + 6 .. + 9) is not there once"
    return text.replace(PL_OLD, PL_NEW)


def poll_record_pm(syms):
    """The poll record's PM address: ISL_OFF + 8 (R0 = 0, DMAC0, the time-out branch, SENT, COMP, the branch,
    R0 = MODE2, BIT SET, then the NOP's slot)."""
    return syms["ISL_OFF"] + 8
assert all(DADDR[n] == FI.DADDR[n] for n in FI.DATA + H4_DATA[:4]), "MODE / TCB0 / SEEN / SV moved from FN6a's addresses"
assert DADDR["BZ"] == FI.DADDR["NSIL"] == 0xB73B4
assert DADDR["GROWK"] == SPAN[1] - 8 and DADDR["MODE"] == SPAN[1] - 7 and TCB0_LAST == DADDR["TCB0_II"]

K_F0L14_FN6A = 0x29BFFB                       # FN6a's F0L reserve: K_F0L14 (B1)
Kinds = collections.namedtuple("Kinds", "k_f k_l k_f0l13 k_f0l14")
# FN6a's built K_F / K_L (unchanged in FN6b, B2), K_F0L14 = the reserve; K_F0L13 a PLACEHOLDER (B1 fixes it after the
# append: FN6a's append end 0x29E613 + 2 grow images 2 x 3,220 + 2 adopt sources 2 x 1,441)
KINDS_PLACEHOLDER = Kinds(0x29BFA0, 0x29BFD1, 0x29E613 + 2 * 3220 + 2 * 1441, K_F0L14_FN6A)
# K_F0L13 as fn6b_images builds it (fn6b_images.K_F0L13 = kind_f0l13(after), fixed from sizes).
# A literal here so the kernel / json never import fn6b_images (the relink conflict); check_k_f0l13_b1() compares it
# with fn6b_images' in a clean child (G2). K_F0L13 AND QMASK = 0x11, as K_F0L14's.
# One value per slot size of the staged image L (fn6a_island.IMAGE_L_SLOT; fn6b_images.LAYOUT_ROWS): with 192-word
# slots FN6a's append ends 8 words higher, and G13's chain table with it. K_F, K_L and K_F0L14 are the same in both.
K_F0L13_ROWS = {190: 0x2A2077, 192: 0x2A207F}
K_F0L13_B1 = K_F0L13_ROWS[FI.IMAGE_L_SLOT]
KINDS_FN6B = Kinds(0x29BFA0, 0x29BFD1, K_F0L13_B1, K_F0L14_FN6A)    # the stage build's four kinds
assert all(k & QMASK == QMASK for k in K_F0L13_ROWS.values())
assert K_F0L13_B1 & QMASK == QMASK == K_F0L14_FN6A & QMASK
# F0L_DISP: B0's dispatcher entry, pinned at LK1_PRE's first instruction = LKA_PM in BOTH variants (fn6b_f0l:
# build_variant asserts syms["F0L_DISP"] == the LK1_PRE run's first PM, which runs() asserts == LKA_PM). The default of
# every function here and the value C1 composes. G2 checks it against the built F0L images with check_f0l_disp().
F0L_DISP = L.LKA_PM
assert F0L_DISP == (0x92638 if L.LT else 0x92640) and F0L_DISP != L.LKB_PM
# The island simulations' STUB dispatcher sat in LKB. LKB_PM holds Lite hot code (p_f) in a real F0L image,
# so this address is for those sims only: compose() and check_f0l_disp() refuse it.
SIM_STUB_DISP = L.LKB_PM


def __getattr__(name):
    """F0L_DISP_PLACEHOLDER (LKB_PM) was removed (it is live Lite code in F0L). The old name answers only for
    the island simulations' stub, with a warning; nothing in this module defaults to it any more."""
    if name == "F0L_DISP_PLACEHOLDER":
        import warnings
        warnings.warn("fn6b_island.F0L_DISP_PLACEHOLDER is SIM_STUB_DISP (LKB_PM, the island sims' stub dispatcher), "
                      "not F0L_DISP; real builds use F0L_DISP 0x92640", stacklevel=2)
        return SIM_STUB_DISP
    raise AttributeError(f"module 'fn6b_island' has no attribute {name!r}")

# the grow chain's geometry: dead runs on DSP 0 + the tail + SENT. B owns the contents; these bounds are
# what check_grow_chain() lets a grow write.
TAIL = (0xB7038, H4D)                         # DSP 0's H4 tail below the island's H4 data (888 words)
_WL_LO, _WL_HI = L.REGIONS["R3"][0] + L.GUARD, L.FN_BASE
_IO_LO = L.E_DATA_END
_IO_N = min(192, SPAN[0] - _IO_LO)
_R3_HI = L.REGIONS["R3"][1] - (1 if L.LT else 0)
GROW_RUNS_PLAN = (("R1", 0xE73F8, 1752), ("LKB", L.LKB_NW, 84), ("W_LIST", _WL_LO, _WL_HI - _WL_LO),
                  ("IO_WRNG", _IO_LO, _IO_N), ("R3B", SPAN[1], _R3_HI - SPAN[1]),
                  ("TAIL", TAIL[0], 874), ("SENT", SENT, 1))
GROW_ALLOWED = (("R1", 0xE73F8, L.EP0_NW), ("LKB", L.LKB_NW, L.LKB_NW_END), ("W_LIST", _WL_LO, _WL_HI),
                ("IO_WRNG", _IO_LO, _IO_LO + _IO_N), ("R3B", SPAN[1], L.REGIONS["R3"][1]), ("TAIL", TAIL[0], TAIL[1]),
                ("SENT", SENT, SENT + 1))
assert len(GROW_RUNS_PLAN) == NT_MAX and all(any(lo <= d and d + n <= hi for _, lo, hi in GROW_ALLOWED)
                                              for _, d, n in GROW_RUNS_PLAN)
assert _IO_LO + _IO_N <= SPAN[0] and L.EP0_NW == 0xE7AD0 and L.LKB_NW_END == 0xE7FFE


def tail_layout(n_persist=865):
    """The DSP 0 tail: [persistent n_persist][I0_L, C_L, FSEEN][adopt TCB 6] from 0xB7038, below the island's
    H4 data. n_persist: B0's measured persistent size (865). The grow's tail run writes all of it."""
    a = TAIL[0] + n_persist
    t = dict(PERSIST=(TAIL[0], a), I0_L=a, C_L=a + 1, FSEEN=a + 2, ADOPT_TCB=(a + 3, a + 9), END=a + 9,
             RUN=(TAIL[0], a + 9 - TAIL[0]))
    assert t["END"] <= H4D, f"the tail ({t['END'] - TAIL[0]} words) reaches the island's H4 data {H4D:#x}"
    return t


def check_kinds(kinds):
    """A2 (check_kinds_fn6b): K_F / K_L as FN6a (K2's mask); K_F0L13 / K_F0L14 distinct from K_F, K_F - 1, K_L, SW and
    0 (the head test MODE = GROWK, the ROLE + MODE test, the sentinel's invalid values SW / 0), every pair of chain
    tables CHAIN_SLOT apart, and never a call kind (the classify yields K_F / K_L only)."""
    k_f, k_l, k13, k14 = kinds
    FI.check_kinds(k_f, k_l)
    bad = {k_f, k_f - 1, k_l, SW, 0}
    assert k13 not in bad and k14 not in bad and k13 != k14, "F0L kinds collide with K_F / K_F - 1 / K_L / SW / 0"
    ks = sorted(kinds)
    assert all(b - a >= CHAIN_SLOT for a, b in zip(ks, ks[1:])), "chain tables overlap (TCB0 copies CHAIN_SLOT)"
    assert all(0 < k < 1 << 32 for k in kinds)
    return True


check_kinds_fn6b = check_kinds


def kind_f0l13(after):
    """B1: K_F0L13 = the first DDR2 word >= after (G13's chain table goes after the append; no mask applies to it)."""
    return after


def check_k_f0l13_b1(timeout=600):
    """G2: K_F0L13_B1 (the kernel's / json's literal) == fn6b_images.K_F0L13 and KINDS_FN6B == fn6b_images.KINDS,
    read in a clean child (no NAM_* / FN6B_* env), so the caller never imports fn6b_images. Returns the child's kinds."""
    env = {k: v for k, v in os.environ.items() if k in ("NAM_FULL_A2", "NAM_FN_OVERLAY", "NAM_LT") or not k.startswith(("NAM_", "FN6B_"))}
    # the child gets this process's slot-size row (fn6a_island.IMAGE_L_SLOT) by value (the child does not see the
    # profile); it also computes K_F0L13 for every row from sizes (fn6b_images.layout_row)
    code = (f"import json, fn6a_island as A; A.IMAGE_L_SLOT = {FI.IMAGE_L_SLOT}; import fn6b_images as I; k = I.KINDS; "
            "print(json.dumps([I.K_F0L13, k.k_f, k.k_l, k.k_f0l13, k.k_f0l14, "
            "{str(n): I.layout_row(n)[0] for n in I.ROWS}, I.IMAGE_L_SLOT]))")
    r = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env, capture_output=True, text=True,
                       timeout=timeout)
    assert r.returncode == 0, f"fn6b_images did not import in a clean child: {r.stderr[-2000:]}"
    k13, *ks, rows, slot = json.loads(r.stdout.strip().splitlines()[-1])
    assert slot == FI.IMAGE_L_SLOT, f"the child's slot-size row {slot} != this process's {FI.IMAGE_L_SLOT}"
    assert {int(n): k for n, k in rows.items()} == K_F0L13_ROWS, \
        f"K_F0L13_ROWS != fn6b_images.layout_row's {rows}: update the literals"
    assert k13 == K_F0L13_B1, f"K_F0L13_B1 {K_F0L13_B1:#x} != fn6b_images.K_F0L13 {k13:#x}: update the literal"
    assert tuple(ks) == tuple(KINDS_FN6B), \
        f"KINDS_FN6B {[hex(x) for x in KINDS_FN6B]} != fn6b_images.KINDS {[hex(x) for x in ks]}"
    return Kinds(*ks)


# ================================================================== the island text
def isl_pm(route=ROUTE):
    """ISLAND's PM address: PATCH_PM under route B (HV0..HV5 freed), PATCH_PM + 6 under route A (FN6a's)."""
    assert route in ROUTES
    return L.PATCH_PM + (0 if HV_FREE[route] else HV_USED)


def code_room():
    """Instructions the span holds below the D data words (incl. HV0..HV5 when they are kept): 100 for D = 8."""
    return (SPAN[1] - SPAN[0] - D) // 3 * 2


def island_code(route=ROUTE, grow_entry="gw", grow_invalidate=True):
    """The island text from PATCH_PM (no .section line). route: "B" (busy kept, HV freed) or "A" (busy out, HV kept).
    The two flags are for the sims' CONTROL islands only: grow_entry="go" enters the grow at isl_go (MODE = SW;
    design choice D1's hole); grow_invalidate=False enters it past the SENT write (D2's hole)."""
    assert route in ROUTES and grow_entry in ("gw", "go")
    hv = "" if HV_FREE[route] else "".join(f"HV{k}: RTS;\n" for k in range(HV_USED))
    busy = """    R0 = DM(DMAC0);                     // channel 0 busy: silent, try again next call (route B: kept, and
    R2 = ISL_BUSYM;                     //   ahead of the quiet test so the grow is guarded too, D3)
    R0 = R0 AND R2;
    IF NE JUMP isl_bz;                  //   busy: the sticky record BZ, then silent
""" if route == "B" else ""
    bz = """// ---- route B: the sticky busy record. BZ = DMAC0 AND ISL_BUSYM at the last busy hit (host read)
isl_bz:
    DM(I_BZ) = R0;
    JUMP ISL_SIL;
""" if route == "B" else ""
    g_to = {"gw": "ISL_GW" if grow_invalidate else "isl_gw1", "go": "isl_go"}[grow_entry]
    return hv + """
// ---- every NAM call (stock: I0 instance DM, I1 in, I2 out, I3 the call-list entry; the PC stack holds stock's return)
ISLAND:
    DM(I_SV0) = R0;
    DM(I_SV1) = R1;
    DM(I_SV2) = R2;
    L0 = 0;                             // (the kernels zero L0 too; a pre-modify wraps by L on the chip)
    R0 = DM(P_LIM, I0);                 // the kind tag, set by every FN6 NAM model's member init
    R1 = FULL_TAG;
    COMP(R0, R1);
    R1 = K_F;
    IF EQ JUMP isl_k;
    R0 = LSHIFT R0 BY -8;
    R2 = LIM_HI;                        // LIM_TAG | n: the high 24 bits
    COMP(R0, R2);
    R1 = K_L;
    IF NE JUMP ISL_SIL;                 // an unknown tag: never a kernel, never a swap (FN6b: not counted)
isl_k:                                  // R1 = the call's kind (the DDR2 address of its image's chain)
    R0 = DM(I_MODE);
    COMP(R0, R1);
    IF NE JUMP isl_for;
ISL_OWN:                                // (K6) the resident kind (and the F0L dispatcher's Full path): SV0..SV2 saved
    R0 = DM(BLOCK_CTR);
    DM(I_SEEN) = R0;
    R0 = DM(I_SV0);
    R1 = DM(I_SV1);
    R2 = DM(I_SV2);
    JUMP KENTRY;
// ---- a foreign call (or any call while an F0L variant is resident)
isl_for:                                // (K6) R0 = MODE, R1 = the call's kind; SV0..SV2 saved
    R2 = DM(I_GROWK);                   // FN6b: MODE = GROWK -> the F0L dispatcher (in the grown words)
    COMP(R0, R2);
    IF EQ JUMP F0L_DISP;
ISL_FOR1:                               // (K6) R1 = the call's kind (K_F / K_L); SV0..SV2 saved. The dispatcher's leave
""" + busy + """    R0 = DM(BLOCK_CTR);                 // A Lite call waits until the resident kind has been quiet for N_QUIET
    R2 = DM(I_SEEN);                    //   blocks; a Full call never waits (K2: Full priority)
    R0 = R0 - R2;
    R2 = QMASK;
    R2 = R1 AND R2;                     // K2: K_F AND QMASK = 0, K_L AND QMASK = N_QUIET + 1 (unsigned)
    COMPU(R0, R2);
    IF LT JUMP isl_gr;                  // FN6b: a quiet-fail (only a Lite call) may grow F0L
    R0 = DM(ROLE);
    R2 = DM(TX_FREE);                   // DSP 1 (ROLE 1) with its link TX not idle (1): SEND_BUF may be in flight
    R2 = R0 - R2;
    IF GT JUMP ISL_SIL;
    R2 = DM(I_MODE);                    // DSP 0 leaving F (ROLE 0 + MODE K_F): the drain and unhook first
    R0 = R0 + R2;
    R2 = K_F;
    COMP(R0, R2);
    IF NE JUMP isl_go;
    CALL UNHOOK;                        // EP0's spare: resident whenever MODE = F on DSP 0. R0 = 0: go
    R0 = PASS R0;
    IF NE JUMP ISL_SIL;
// ---- the swap: one chain from TCB0 (it brings the image's chain into its scratch), bounded wait, flush
isl_go:                                 // (K6) R1 = the target kind; channel 0 idle; DSP 0 unhooked
    R0 = SW;
    DM(I_MODE) = R0;                    // neither kernel is whole from here until the flush
ISL_GW:                                 // (K6) R0 = the invalid sentinel (SW: a swap; 0: a grow, MODE stays K_F)
    DM(SENT) = R0;                      // the sentinel invalid until this chain's last word lands (A3, D2)
isl_gw1:
    DM(I_TCB0_EI) = R1;                 // the target's chain table
    R0 = DFLSH;                         // (HRM, as fn_rst1: flush, CP 0, enable with CHEN, then CP)
    DM(DMAC0) = R0;
    R0 = 0;
    DM(CPEP0) = R0;
    R0 = DEN_CHEN;
    DM(DMAC0) = R0;
    R0 = CP0;
    DM(CPEP0) = R0;
    R2 = POLL_MAX;
isl_pl:
    R2 = R2 - 1;
    IF EQ JUMP isl_off;
    R0 = DM(DMAC0);
    R0 = FEXT R0 BY 20:5;               // DMAS (20), CHS (21), 22, 23, EXTS (24): any up = still loading or running
    IF NOT SZ JUMP isl_pl;              //   (FEXT sets SZ only: AZ is R2's; P3b 2026-12-07, unit-verified poll)
isl_off:
    R0 = 0;
    DM(DMAC0) = R0;
    IF EQ JUMP ISL_SIL;                 // R2 reached 0: timed out. MODE stays SW (swap) / K_F (grow); the next call retries
    R0 = DM(SENT);                      // A3: idle is not done. The chain's last word = the target's kind code?
    COMP(R0, R1);
    IF NE JUMP ISL_SIL;                 // no: MODE stays SW (swap) / K_F (grow); the next call retries
    R0 = MODE2;                         // stock's flush, verbatim (KCODE2): the cache off around it
    BIT SET MODE2 0x10;
    NOP;
    FLUSH CACHE;
    MODE2 = R0;
    DM(I_MODE) = R1;
    R0 = DM(BLOCK_CTR);
    DM(I_SEEN) = R0;
// ---- silence: 16 zeros through I2 (FN6b: not counted)
ISL_SIL:                                // (K6) SV0..SV2 saved, I2 stock's output; R0..R2 free
    L2 = 0;
    R0 = 0;
    LCNTR = 16, DO isl_zl UNTIL LCE;
isl_zl: DM(I2, 1) = R0;
    R0 = DM(I_SV0);
    R1 = DM(I_SV1);
    R2 = DM(I_SV2);
    RTS;
// ---- FN6b: the grow (after the RTS: nothing falls into it). A quiet-failed call is a Lite call while the resident
//      kind is live; on DSP 0 with MODE K_F (Full plays) it grows image F into F0L (variant GROWK)
isl_gr:                                 // R1 = K_L; SV0..SV2 saved
    R0 = DM(ROLE);
    R2 = DM(I_MODE);
    R0 = R0 + R2;
    R2 = K_F;
    R0 = R0 - R2;                       // 0 only on DSP 0 with MODE K_F; R0 = 0 is the grow's invalid sentinel (D2)
    IF NE JUMP ISL_SIL;
    R1 = DM(I_GROWK);                   // the target: the F0L variant's grow chain (its kind code)
    JUMP """ + g_to + """;                    // MODE stays K_F through the grow (D1)
""" + bz + """ISL_END:
"""


def _equ(d):
    return "".join(f".equ {k}, {v:#x}\n" for k, v in d.items())


def island_equs(kinds, f0l_disp=F0L_DISP, unhook=None):
    """The island's equates (FN6a's, with FN6b's DADDR, POLL_MAX and kinds; F0L_DISP; UNHOOK only for a standalone
    pins-free assembly, else the unhook's own label)."""
    k_f, k_l, k13, k14 = kinds
    d = dict(FI.island_equs(k_f, k_l), POLL_MAX=POLL_MAX, K_F0L13=k13, K_F0L14=k14, F0L_DISP=f0l_disp,
             **{f"I_{n}": a for n, a in DADDR.items()})
    for n in ("I_NSIL", "I_UI0", "I_PL"):
        d.pop(n)
    if unhook is not None:
        d["UNHOOK"] = unhook
    return d


def island_boot(kinds):
    """A2 (boot data): the span INIT words in DATA order: GROWK = K_F0L14 (Full is created first and
    takes fx.13, the Lite fx.14), MODE = K_F, TCB0 as FN6a's."""
    b = dict(zip(FI.DATA, FI.island_boot(kinds.k_f)), GROWK=kinds.k_f0l14)
    return [b[n] for n in DATA]


def island_src(kinds, f0l_disp=F0L_DISP, route=ROUTE, unhook=None, **ctl):
    """The island standalone: equates, the span boot data (dm section) and the code (pm PATCH_PM)."""
    check_kinds(kinds)
    data = f".section dm {SPAN[1] - D:#x}\n" + "".join(f"    .word {v:#x}    // {n}\n"
                                                        for n, v in zip(DATA, island_boot(kinds)))
    return _equ(island_equs(kinds, f0l_disp, unhook)) + data + f".section pm {L.PATCH_PM:#x}\n" + \
        island_code(route, **ctl)


_LABELS = ("ISLAND", "ISL_K", "ISL_OWN", "ISL_FOR", "ISL_FOR1", "ISL_GO", "ISL_GW", "ISL_GW1", "ISL_PL", "ISL_OFF",
           "ISL_SIL", "ISL_GR", "ISL_BZ", "ISL_END")
_UNHOOK_PLACEHOLDER = L.EP0_PM + 768          # (pins-free assemblies only: EP0_N of FN5 / FN6a; never emitted)


def _asm_island(kinds, f0l_disp, route, **ctl):
    secs, syms = sasm.assemble(island_src(kinds, f0l_disp, route, unhook=_UNHOOK_PLACEHOLDER, **ctl), "fn6b_isl.asm")
    pm = [s for s in secs if s.kind == "pm" and s.addr == L.PATCH_PM][0]
    return len(pm.words), {k: v for k, v in syms.items() if k.upper() in _LABELS or re.fullmatch(r"HV\d+", k)}, pm


@functools.lru_cache(maxsize=None)
def labels(route=ROUTE):
    """A1 (pins-free): {label: PM address} of the island, assembled twice with different equate values (kinds,
    F0L_DISP, UNHOOK) and asserted identical, so B0 may take them before the kinds are fixed."""
    n1, s1, _ = _asm_island(KINDS_PLACEHOLDER, F0L_DISP, route)
    k2 = Kinds(0x300040, 0x300071, 0x300200, 0x3000A0)
    n2, s2, _ = _asm_island(k2, 0xE4D50, route)
    assert (n1, s1) == (n2, s2), "the island's labels depend on equate values"
    assert s1["ISLAND"] == isl_pm(route) and set(l.upper() for l in s1 if not l.startswith("HV")) == \
        set(_LABELS) - ({"ISL_BZ"} if route == "A" else set())
    return dict(s1, N=n1)


LABELS = labels(ROUTE)                        # route B: ISLAND, ISL_OWN, ISL_FOR1, ISL_SIL, ... (A1)


def f0l_equs(kinds, route=ROUTE):
    """A1: the equates the F0L dispatcher (B0) assembles against: the island's re-entries, data words, kinds, DMA
    registers and constants. Pins-free."""
    lb = labels(route)
    k_f, k_l, k13, k14 = kinds
    check_kinds(kinds)
    return dict(ISL_OWN=lb["ISL_OWN"], ISL_FOR1=lb["ISL_FOR1"], ISL_SIL=lb["ISL_SIL"], ISLAND=lb["ISLAND"],
                K_F=k_f, K_L=k_l, K_F0L13=k13, K_F0L14=k14, SW=SW, N_QUIET=N_QUIET, POLL_MAX=POLL_MAX,
                BLOCK_CTR=L.BLOCK_CTR, ROLE=L.ROLE, DMAC0=L.DMAC0, CPEP0=L.CPEP0, DFLSH=L.DFLSH,
                DEN_CHEN=L.DEN | L.CHEN, ISL_BUSYM=BUSYM, SENT=SENT, KENTRY=KENTRY, P_LIM=P_LIM,
                **{f"I_{n}": a for n, a in DADDR.items()})


# ================================================================== pins, the HV sites (route B), assembly
def pins():
    """FN6a's pins (the FN6a kernel env, a stage of its own: fn_run.stage): EP_RX_CB / EP_REARM / EP0_N / UNHOOK_PM /
    KCODE2 / FN SAVE / stage.3. FN6b changes none of them (EP0, the unhook, KCODE2 and FN SAVE are FN6a's; route B
    changes six KCODE words only). G2 checks the built FN6b kernel's symbols against them (check_pins()).
    The pins stage must build FN6a's kernel: fn6a_island's stage env strips NAM_EP_* / NAM_FN6A* only, so NAM_FN6B* is
    kept out of the environment for the call (else, in an FN6b build's graph, the stage would build the FN6b kernel
    and refuse it: no HV labels). fn6a_island.pins() is cached, so after this call fn6a_island's own pins() users
    (check_chain, the overlay's fn6a_checks) work in that module graph too; calling fn6a_island.pins() FIRST there
    fails."""
    hold ={k: os.environ.pop(k) for k in list(os.environ) if k.startswith("NAM_FN6B")}
    try:
        return FI.pins()
    finally:
        os.environ.update(hold)


def check_pins(syms, route=ROUTE, p=None):
    """G2: a built FN6b kernel's symbols (sasm syms of the composed source) agree with the pins and the route."""
    p = p or pins()
    assert syms["EP_RX_CB"] == p.ep_rx_cb and syms["EP_REARM"] == p.ep_rearm and syms["UNHOOK"] == p.unhook_pm
    assert syms["CUSTOM_AMP_ENTRY"] == KENTRY and syms["ISLAND"] == isl_pm(route)
    lb = labels(route)
    assert all(syms[k] == v for k, v in lb.items() if k != "N" and k in syms), "the composed island's labels moved"
    assert HV_FREE[route] == (not any(re.fullmatch(r"HV\d+", k) for k in syms)), "HV labels vs the route"
    return True


_HV_CHILD = r"""
import json, re, sys
sys.path.insert(0, sys.argv[1])
import nam_full2_floor as K
src, lay = K.build()
src2, n = re.subn(r"\bCALL HV([0-7]);", lambda m: f"HVCALL{m.group(1)}: CALL HV{m.group(1)};", src)
secs, syms = K.sasm.assemble(src2, "hv.asm")
secs0, syms0 = K.sasm.assemble(src, "hv0.asm")
assert [(s.kind, s.addr, list(s.words)) for s in secs] == [(s.kind, s.addr, list(s.words)) for s in secs0]
def word(a):
    for s in secs:
        if s.kind == "pm" and s.addr <= a < s.addr + len(s.words):
            return s.words[a - s.addr]
sites = {k[6:]: v for k, v in syms.items() if k.startswith("HVCALL")}
nop = K.sasm.assemble(".section pm 0x8c000\n    NOP;\n", "nop")[0][0].words[0]
print("HV " + json.dumps(dict(n=n, sites=sites, words={k: word(v) for k, v in sites.items()}, nop=nop,
                              hv={k: syms[k] for k in syms if re.fullmatch(r"HV\d+", k)})))
"""


@functools.lru_cache(maxsize=None)
def _hv_sites(env_items):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_EP_", "NAM_FN6"))}
    env.update(dict(env_items), FN6A_PINS_CHILD="1")
    import fn_run
    out = fn_run.stage(["-c", _HV_CHILD, HERE], env=env, cwd=HERE)
    line = [x for x in out.splitlines() if x.startswith("HV ")]
    assert line, f"hv_sites: no HV line:\n{out[-2000:]}"
    return json.loads(line[-1][3:])


def hv_sites(env=None):
    """Route B (C1): the six `CALL HVk` of the FN6a kernel (KCODE, both DSPs), found by assembling the composed source
    with a label on each (the labels change no word): {k: (PM, the CALL word)}, the NOP word. Exactly one site per
    k = 0..5, all in KCODE; HV6 / HV7 never called."""
    env = FI.kernel_env() if env is None else dict(env)
    h = _hv_sites(tuple(sorted(env.items())))
    sites = {int(k): (v, h["words"][k]) for k, v in h["sites"].items()}
    assert h["n"] == HV_USED and sorted(sites) == list(range(HV_USED)), f"CALL HVk sites: {h['n']} {sorted(sites)}"
    assert all(L.KCODE_PM <= pm < L.KCODE_PM + L.KCODE_MAX for pm, _ in sites.values()), "a CALL HVk outside KCODE"
    assert all(h["hv"][f"HV{k}"] == L.PATCH_PM + k for k in range(HV_USED))
    return sites, h["nop"]


HV_NOP_LABEL = "FN6B_HVNOP{}"                 # C1: the label on each NOP that replaced CALL HVk (no word changes)
_HV_CALL = re.compile(r"^([ \t]*)CALL HV([0-9]);", re.M)


def hv_free(kernel_src):
    """Route B (C1, NAM_FN6B=1): the six `CALL HVk;` (k = 0..5) of the kernel source -> `FN6B_HVNOPk: NOP;` (one
    instruction each: KCODE keeps its size and every address; the label changes no word and lets C1 assert the NOP
    words by assembly, hv_nop_check()). Each CALL must start its statement (no condition in front). Idempotent: a
    source with none left is returned unchanged. Returns (source, sites replaced)."""
    found = re.findall(r"\bCALL HV([0-9]);", kernel_src)
    if not found:
        return kernel_src, 0
    assert sorted(found) == [str(k) for k in range(HV_USED)], f"CALL HVk sites in the source: {found}"
    src, n = _HV_CALL.subn(lambda m: f"{m.group(1)}{HV_NOP_LABEL.format(m.group(2))}: NOP;      "
                                     f"/* FN6b route B: was CALL HV{m.group(2)} */", kernel_src)
    assert n == len(found), "a CALL HVk that does not start its statement (a conditional call?)"
    return src, n


@functools.lru_cache(maxsize=None)
def nop_word():
    """The NOP instruction word (sasm)."""
    return sasm.assemble(".section pm 0x8c000\n    NOP;\n", "nop.asm")[0][0].words[0]


def hv_nop_check(syms, pm_word):
    """C1 (the kernel's half), in this module graph (no stage): the composed kernel's six FN6B_HVNOPk labels lie in
    KCODE and pm_word(pm) (the assembled kernel's instruction at pm) is the NOP word at each. Returns {k: PM}. G2 / B1
    compare these sites with hv_sites() (FN6a's CALL HVk sites) and chain F's source with check_hv_nops()."""
    up = {k.upper(): v for k, v in syms.items() if isinstance(v, int)}
    assert not any(re.fullmatch(r"HV\d+", k) for k in up), "route B: an HVk label is still defined"
    sites = {k: up[HV_NOP_LABEL.format(k).upper()] for k in range(HV_USED)}
    assert all(L.KCODE_PM <= pm < L.KCODE_PM + L.KCODE_MAX for pm in sites.values()), "an HV NOP outside KCODE"
    bad = {k: hex(pm_word(pm)) for k, pm in sites.items() if pm_word(pm) != nop_word()}
    assert not bad, f"the HV sites do not hold NOP: {bad}"
    return sites


def check_hv_nops(instr_of, kernel_sites=None, env=None):
    """The HV-site NOP check: instr_of(pm) -> the 48-bit instruction an image (chain F's source, image F, the boot KCODE
    block) holds at PM pm. Asserts NOP at each of FN6a's six CALL HVk sites (hv_sites(): a stage building FN6a's
    kernel); with kernel_sites (C1's lay.fn6b["hv_nop_sites"]) also that C1 NOPed exactly those sites. A source that
    still holds FN6a's CALL words (FN6a's chain F) fails. Returns {k: PM}."""
    sites, nop = hv_sites(env)
    assert nop == nop_word()
    pms = {k: pm for k, (pm, _call) in sites.items()}
    if kernel_sites is not None:
        assert {int(k): v for k, v in kernel_sites.items()} == pms, (kernel_sites, pms)
    bad = {k: hex(instr_of(pm)) for k, pm in pms.items() if instr_of(pm) != nop}
    assert not bad, f"HV sites not NOP (FN6a's CALL HVk back?): {bad}"
    return pms


def assemble(kinds, f0l_disp=F0L_DISP, route=ROUTE, p=None, **ctl):
    """-> (island instructions, unhook instructions, syms, sections), with the unhook from FN6a's pins (as FI.assemble).
    Asserts the placement: ISLAND, the room below the data, the unhook in EP0's spare."""
    p = p or pins()
    secs, syms = sasm.assemble(island_src(kinds, f0l_disp, route, **ctl) + FI.unhook_src(p), "fn6b_island.asm")
    pm = {s.addr: s for s in secs if s.kind == "pm"}
    n_isl, n_uh = len(pm[L.PATCH_PM].words), len(pm[p.unhook_pm].words)
    assert syms["ISLAND"] == isl_pm(route)
    if HV_FREE[route]:
        assert not any(re.fullmatch(r"HV\d+", k) for k in syms), "route B: an HV label in the island"
    else:
        assert all(syms[f"HV{k}"] == L.PATCH_PM + k for k in range(HV_USED))
    assert n_isl + (n_isl & 1) <= code_room(), f"island {n_isl} > room {code_room()}"
    assert L.nw0(L.PATCH_PM + n_isl + (n_isl & 1)) <= SPAN[1] - D, "the island overlaps its data"
    assert syms["UNHOOK"] == p.unhook_pm
    assert p.ep0_n + n_uh + (n_uh & 1) <= L.EP0_MAX
    if not ctl:
        assert {k: syms[k] for k in labels(route) if k != "N"} == {k: v for k, v in labels(route).items() if k != "N"}
    return n_isl, n_uh, syms, secs


# ================================================================== room (A1)
PLAN_EXPECT = {"A": (99, 100), "B": (105, 106)}   # HV-inclusive (FN6a's 100 counted HV0..HV5); B: 103 + BZ


def parts(route=ROUTE):
    """The island's parts, (name, first label, end label)."""
    return (("entry, classify, own kind (ISL_OWN)", "ISLAND", "isl_for"),
            ("head test: MODE = GROWK -> F0L_DISP", "isl_for", "ISL_FOR1"),
            ("foreign: " + ("busy, " if route == "B" else "") + "quiet (K2; fail -> grow), TX_FREE, unhook call",
             "ISL_FOR1", "isl_go"),
            ("swap: MODE SW; ISL_GW: SENT, TCB0, start, poll, off, sentinel, flush, MODE / SEEN", "isl_go", "ISL_SIL"),
            ("silence", "ISL_SIL", "isl_gr"),
            ("grow (after the RTS): ROLE 0 + MODE K_F, R1 = GROWK, JUMP ISL_GW", "isl_gr",
             "isl_bz" if route == "B" else "ISL_END")) +         ((("busy record (route B): BZ = DMAC0 AND ISL_BUSYM, JUMP ISL_SIL", "isl_bz", "ISL_END"),) if route == "B" else ())


def room_table(route=ROUTE):
    """A1: the room, measured by assembly (pins-free): this route's island, the other route, FN6a's debug / release
    islands, by part. Asserts PLAN_EXPECT for both routes (HV-inclusive: n + 6 when HV0..HV5 are freed)."""
    out = {}
    for r in ROUTES:
        n, syms, _ = _asm_island(KINDS_PLACEHOLDER, F0L_DISP, r)
        hv_eq = HV_USED if HV_FREE[r] else 0
        room = code_room()
        prt = [(name, syms[b.upper()] - syms[a.upper()]) for name, a, b in parts(r)]
        assert sum(c for _, c in prt) + (0 if HV_FREE[r] else HV_USED) == n
        out[r] = dict(n_isl=n, room=room, spare=room - n, plan_count=(n + hv_eq, room + hv_eq), parts=prt,
                      island_proper=n - (0 if HV_FREE[r] else HV_USED))
        assert (n + hv_eq, room + hv_eq) == PLAN_EXPECT[r], (r, n + hv_eq, room + hv_eq, PLAN_EXPECT[r])
    fn6a = {}
    for dbg in (True, False):
        secs, _ = sasm.assemble(FI.island_src(*KINDS_PLACEHOLDER[:2], debug=dbg).replace(".section pm", "\n.equ UNHOOK, "
                                f"{_UNHOOK_PLACEHOLDER:#x}\n.section pm", 1), "fn6a.asm")
        fn6a["debug" if dbg else "release"] = len([s for s in secs if s.kind == "pm"][0].words)
    assert fn6a == {"debug": 100, "release": 96}, fn6a
    out.update(route=route, fn6a=fn6a, data_words=D, code_room=code_room(),
               delta_vs_fn6a_debug=[("UI0 / isl_unk", -3), ("PL", -1), ("NSIL count (R0 = 1, isl_cn, 3 words)", -4),
                                    ("head test (GROWK)", +3), ("grow isl_gr", +8)] +
               ([("busy record BZ", +2)] if route == "B" else [("busy pre-check", -4)]) +
               ([("HV0..HV5 freed (route B)", -6)] if HV_FREE[route] else []))
    assert out[route]["n_isl"] == fn6a["debug"] + sum(c for _, c in out["delta_vs_fn6a_debug"])
    return out


room_table_fn6b = room_table


# ================================================================== chains (G2 / B2)
def check_grow_chain(name, rr, k, img, p=None):
    """A grow chain's asserts (B2): NT <= NT_MAX; its last run writes SENT = k (sentinel_run); the TCB
    copy lands in FN SAVE and no run writes it (scratch "save"); every run inside GROW_ALLOWED (dead runs, the tail
    below H4D, SENT); so never EP0 / the unhook, the E words, FN state, R2' (but SENT), the span, H4D, a record
    chunk, or FN SAVE; nor L6SAVE and the words above it to H4D (the tail run ends at tail_layout()'s END,
    0xB73A2, where Lite's entry saves L6)."""
    p = p or pins()                                  # (first: primes fn6a_island's pins cache with NAM_FN6B* held out)
    FI.check_chain(name, rr, k, img, scratch="save")
    for nm_, d, n, _ in rr:
        assert any(lo <= d and d + n <= hi for _, lo, hi in GROW_ALLOWED), f"grow {name}: run {nm_} {d:#x} x {n}"
    hit = lambda d, n, lo, hi: d < hi and lo < d + n                                     # noqa: E731
    forbid = [("EP0 + unhook", L.EP0_NW, L.EP0_NW_END), ("FN state / E words", L.FN_BASE, L.FN_BASE + 128),
              ("FN SAVE", p.save[0], p.save[1]), ("R2' but SENT", R2P[0], SENT), ("span", *SPAN),
              ("H4D", H4D, H4D + 8), ("L6SAVE (the tail above tail_layout()'s RUN)", tail_layout()["END"], H4D)]
    for nm_, d, n, _ in rr:
        for what, lo, hi in forbid:
            assert not hit(d, n, lo, hi), f"grow {name}: run {nm_} writes {what}"
    return True


def check_chains(runs, kinds, imgs, lite_free_r2=None, lite_free_h4=None, p=None):
    """G2 / B2: chains F / L as FN6a's (FI.check_chains) and the grow chains G13 / G14 (check_grow_chain). runs:
    {"F", "L", "G13", "G14": [(name, dst, n, src)]}; imgs: {kind: {normal word: value}} with the sentinel applied."""
    check_kinds(kinds)
    p = p or pins()                                  # (as check_grow_chain: before any fn6a_island call)
    FI.check_chains({k: runs[k] for k in "FL"}, kinds.k_f, kinds.k_l, imgs["F"], imgs["L"], lite_free_r2,
                    lite_free_h4)
    for g, k in (("G13", kinds.k_f0l13), ("G14", kinds.k_f0l14)):
        if g in runs:
            check_grow_chain(g, runs[g], k, imgs[g], p)
    return True


chain_words, sentinel, sentinel_run, apply_sentinel = FI.chain_words, FI.sentinel, FI.sentinel_run, FI.apply_sentinel


def check_no_pedal(kernel_src=None, env=None):
    """As FN6a (fn6a_island.check_no_pedal): NAM Pedal's tag classifies as Lite and its code is image L's only; the
    Full kernel's build refuses NAM_PEDAL=1 in its environment / a PED_TAG source."""
    return FI.check_no_pedal(kernel_src, env)


# ================================================================== boot data (A2)
def island_words(kinds, f0l_disp=F0L_DISP, route=ROUTE, p=None):
    """(first normal word, words): the island's code packed as INIT_L48 packs it (padded to a pair)."""
    sec = [s for s in assemble(kinds, f0l_disp, route, p)[3] if s.kind == "pm" and s.addr == L.PATCH_PM][0]
    return L.PATCH_NW, L.pack48(list(sec.words) + [0] * (len(sec.words) & 1))


def boot_spec(kinds, f0l_disp=F0L_DISP, route=ROUTE, p=None):
    """A2: what Entry 2 must carry for the FN6b island (C1 / C2 / G2), as (block, address, payload, note). f0l_disp
    must be F0L_DISP."""
    import stage_kernel as sk
    _real_disp(f0l_disp, "boot_spec")
    p = p or pins()
    check_no_pedal()
    n_isl, n_uh, syms, secs = assemble(kinds, f0l_disp, route, p)
    pm = {s.addr: list(s.words) for s in secs if s.kind == "pm"}
    out = [("INIT_L48", L.PATCH_PM, pm[L.PATCH_PM], f"replaces FN5's PATCH block (8 RTS): " +
            ("the island alone (route B: HV0..HV5 freed)" if HV_FREE[route] else "HV0..HV5 + the island") +
            f", {n_isl} instructions (+{n_isl & 1} pad); the head test jumps to F0L_DISP {f0l_disp:#x}"),
           ("INIT_L32", SPAN[1] - D, island_boot(kinds), f"the span data {', '.join(DATA)} (GROWK = K_F0L14, MODE = "
            f"K_F), AFTER stock's ZERO_LDATA over it (FN5: 0x96753 x 29478). SEEN / SV0..SV2 / BZ at {H4D:#x}..: no "
            f"block (stock's ZERO_LDATA 0xB2000 x 21432 zeroes them at power-on, as FN6a's NSIL)"),
           ("INIT_L32", SENT, [kinds.k_f], "the sentinel = K_F (as FN6a), AFTER the ZERO_LDATA block over SENT"),
           ("INIT_L48", p.unhook_pm, pm[p.unhook_pm], f"the unhook, {n_uh} instructions (FN6a's text, unchanged)"),
           ("RECORD", sk.HOOK_REC + 5, [isl_pm(route)], "stage_kernel's record word 5 = ISLAND" +
            (f" = PATCH_PM {L.PATCH_PM:#x} (route B: FN6a's was PATCH_PM + 6)" if HV_FREE[route] else ""))]
    if HV_FREE[route]:
        sites, nop = hv_sites()
        out.append(("KCODE", [pm_ for pm_, _ in sites.values()], [nop] * HV_USED,
                    "route B (C1): the six CALL HVk in KCODE -> NOP, both DSPs (in the KCODE block and image F)"))
    return out


boot_spec_fn6b = boot_spec


# ================================================================== contracts, json (A3, A4)
def _real_disp(f0l_disp, who):
    """What describes or builds the image (boot_spec, entries, json_fields, compose) takes F0L_DISP only; a
    stand-in address (the sims' LKB stub) is for assemble() / island_src() in sims."""
    assert f0l_disp == F0L_DISP, f"{who}: F0L_DISP {f0l_disp:#x} is not B0's {F0L_DISP:#x}"


CONTRACT_IDLE = (
    "Idle at entry (qualified): channel 0 (DMAC0 AND "
    "ISL_BUSYM) is idle at every NAM call's entry, EXCEPT after an abort or a time-out: Full's S_DMA_FAIL or S_TRIPS "
    "(FN_DMA_ABORT's bounded wait, 1,000 reads, can expire still busy after a trip; the expiry itself has no record, "
    "and the next check is the next PLAY admission, HOLD / INIT calls later); Lite's R_TIMEOUTS (dma_abort) or R_SKIPS "
    "(busy at its entry); or an island / adopt poll time-out (isl_off / d_off write DMAC0 = 0 with no drain wait), "
    "which is UNCOUNTED in FN6b. Lite's exit wait x_w (1,000 reads) has no counter of its own. The busy state can last "
    "across any run of calls that start no DMA (HOLD, INIT, standby, backoff, pass-through), not only the next call. "
    "Where the counts can be read: S_DMA_FAIL / S_TRIPS on DSP 1 only (role 0 leaves at fn_role before the admission, "
    "so DSP 0's prove nothing; 0 S_DMA_FAIL in all 8 FN6a unit reads); Lite's R_* in F0L only (the tail; every grow "
    "resets them; in mode L they sit in R2' and chain F erases them). Endpoint (EP0, role 0): no DMAC0 / DMAC1 access. "
    "The unhook: no DMA. Stock: no absolute reference to the EP DMA registers in Entry 2 (a static scan, with a "
    "positive control); computed pointers [not checked]. ROUTE B does not rely on this contract: the busy pre-check at "
    "ISL_FOR1's head (D3) keeps every swap, every grow and the dispatcher's leave / regrow (both re-enter at ISL_FOR1) "
    "off a busy channel: a busy call is silent, DMAC0 untouched, and BZ (0xB73B4, FN6a's NSIL word) = DMAC0 AND "
    "ISL_BUSYM at the last busy hit (sticky: zeroed only by stock's ZERO_LDATA at power-on; 0 = no island start ever "
    "found channel 0 busy). The F0L adopt copy tests busy itself (busy: silent, DMAC0 untouched, BZ NOT written) and "
    "writes FSENT := 0 before it starts, so a cut or timed-out copy is never served (the serve row checks FSENT = "
    "GROWK).")

CONTRACT_HOOK = (
    "The endpoint hook across a swap or a grow (DSP 0). The case 'a failed grow leaves MODE = SW with our endpoint "
    "hook still installed; the retry (chain F) rewrites endpoint code with identical words and zeroes its state words "
    "while its interrupt callback can run' does NOT arise in this island: the grow enters at ISL_GW (D1) and never "
    "writes MODE, so a cut or timed-out grow leaves MODE = K_F (Full resident, LP0 hooked, image F's live words "
    "untouched: check_grow_chain forbids EP0, the unhook, the FN state and SAVE, R2' but SENT, the span and H4D). From "
    "MODE = K_F the next Full call is own-kind (Full plays) and the next Lite call retries the GROW (only its runs), "
    "so no chain F or chain L runs with the hook installed: chain L runs only after CALL UNHOOK (ROLE 0 + MODE K_F at "
    "ISL_FOR1), and MODE = SW on DSP 0 is reachable only after the unhook (isl_go follows it), with LP0 stock. It is "
    "NOT harmless where it can arise (a grow entered at isl_go, the sims' control grow_entry='go'): MODE "
    "= SW with LP0 hooked, ROLE 0 + SW is not K_F, so the next swap skips the unhook. Chain F then rewrites EP0's code "
    "(identical words) and zeroes EP0's state words under a live EP_RX_CB, which can fire between TCBs and run on "
    "half-zeroed state [inferred, not simulated]; and chain L (Full deleted) overwrites EP_RX_CB's code with image "
    "L's words while LP0 still points at it [simulated: the island simulation's f0l_fail 5, on the control island].")

ENTRIES = {
    "ISLAND": "every NAM call (the registry entry): stock's registers (I0 instance DM, I1 in, I2 out, I3 the call-list "
              "entry), stock's return on the PC stack",
    "ISL_OWN": "JUMP. SV0..SV2 = stock's R0..R2, I0..I3 stock's, L0 = 0. SEEN = BLOCK_CTR, R0..R2 restored, JUMP "
               "KENTRY (the resident kernel runs with stock's registers). The F0L dispatcher's Full path",
    "ISL_FOR": "JUMP. R0 = MODE, R1 = the call's kind (K_F / K_L), SV0..SV2 saved, I2 = stock's output. The head test: "
               "MODE = GROWK -> JUMP F0L_DISP (registers unchanged), else ISL_FOR1",
    "ISL_FOR1": "JUMP (never CALL: one PC-stack level is left for CALL UNHOOK). R1 = the call's kind (K_F / K_L), "
                "SV0..SV2 saved, I2 = stock's output; R0 / R2 free. Route B: channel 0 busy -> BZ, silent. Then the "
                "quiet test (a Lite call waits N_QUIET blocks after SEEN, a Full call never); a quiet-fail goes to the "
                "grow (isl_gr: DSP 0 with MODE K_F grows GROWK, else silent). The F0L dispatcher enters here with R1 = "
                "K_L after writing MODE = K_F: its leave (no Full call for more than N_QUIET blocks: the quiet test "
                "passes, the drain / unhook / chain L follow) and its regrow (GROWK = the record's variant first; the "
                "quiet test fails, so isl_gr grows that variant in the same call)",
    "ISL_GO": "JUMP. R1 = the target kind (a chain table, CHAIN_SLOT words), SV0..SV2 saved, channel 0 idle (DMAC0 AND "
              "BUSYM = 0), DSP 0 with both LP0 pointers stock, DSP 1 with TX_FREE not busy. MODE = SW, then ISL_GW "
              "with R0 = SW",
    "ISL_GW": "JUMP. As ISL_GO but MODE is not written: R0 = the invalid sentinel value (SW for a swap, 0 for a grow; "
              "never a kind). Writes SENT = R0, runs the chain, waits (POLL_MAX), turns channel 0 off, checks SENT = "
              "R1, flushes, MODE = R1, SEEN = BLOCK_CTR; returns silence to stock in every case. A time-out / mismatch "
              "leaves MODE as it was at entry (SW for a swap, K_F for a grow). The GROW may enter with LP0 hooked (its "
              "chain writes no hook target: check_grow_chain) and with MODE = K_F (it never writes image F's live "
              "words: B2 / B3)",
    "ISL_SIL": "JUMP. SV0..SV2 saved, I2 = stock's output; 16 zeros through I2, R0..R2 restored, RTS (not counted)",
    "UNHOOK": FI.ENTRIES["UNHOOK"],
    "F0L_DISP": "(B0's, at F0L_DISP = LKA_PM 0x92640 in both F0L images, outside the island) entered by JUMP from "
                "the head test only while MODE = GROWK: R0 = MODE = GROWK, R1 = the call's kind (K_F / K_L), SV0..SV2 = "
                "stock's R0..R2, I0..I3 stock's, L0 = 0, MODE1 stock's, PC stack = stock's return (one level free). "
                "Leaves by JUMP ISL_OWN (Full: FSEEN written), JUMP ISL_FOR1 (the leave, and the regrow after GROWK = "
                "the new variant: MODE = K_F first, R1 = K_L), JUMP ISL_SIL (silence), or JUMP to Lite's own entry "
                "(serve: R0..R2 from SV0..SV2). DMA: only the adopt row starts a chain, after its own busy test (busy: "
                "silent, untouched), and turns channel 0 off (DMAC0 = 0) after its poll; every other row leaves "
                "channel 0 as it found it (the leave and the regrow meet the island's busy pre-check at ISL_FOR1; "
                "the serve row hands it to Lite's own admission). The only writer of GROWK (always with MODE = K_F)",
}


def entries(kinds, f0l_disp=F0L_DISP, route=ROUTE, p=None):
    """A3: {label: (PM address, contract)}; F0L_DISP is the equate the island jumps to (must be F0L_DISP)."""
    _real_disp(f0l_disp, "entries")
    syms = dict(assemble(kinds, f0l_disp, route, p)[2], F0L_DISP=f0l_disp)
    return {n: (syms[n], c) for n, c in ENTRIES.items() if n in syms}


def json_fields(kinds, f0l_disp=F0L_DISP, route=ROUTE, p=None, n_persist=865):
    """A4 (json_fields_fn6b): the FN6b fields of the build json this module owns. No NSIL / UI0 / PL; BZ (route B) in their place.
    f0l_disp must be F0L_DISP."""
    _real_disp(f0l_disp, "json_fields")
    p = p or pins()
    n_isl, n_uh, syms, _ = assemble(kinds, f0l_disp, route, p)
    tail = tail_layout(n_persist)
    return {"DEBUG": VARIANT, "ROUTE": route, "HV_FREE": HV_FREE[route],
            "ISLAND_PM": f"{isl_pm(route):#x}", "ISLAND_N": n_isl, "ISLAND_ROOM": code_room(),
            "UNHOOK_PM": f"{p.unhook_pm:#x}", "UNHOOK_N": n_uh, "EP0_N": p.ep0_n,
            "ep_rx_cb": f"{p.ep_rx_cb:#x}", "ep_rearm": f"{p.ep_rearm:#x}",
            "K_F": f"{kinds.k_f:#x}", "K_L": f"{kinds.k_l:#x}", "K_F0L13": f"{kinds.k_f0l13:#x}",
            "K_F0L14": f"{kinds.k_f0l14:#x}", "GROWK_BOOT": f"{kinds.k_f0l14:#x}", "F0L_DISP": f"{f0l_disp:#x}",
            "SW": SW, "SENT": f"{SENT:#x}", "SENT_GROW_INVALID": 0,
            "BZ": f"{DADDR['BZ']:#x}" if route == "B" else None,
            "BZ_MEANING": "DMAC0 AND ISL_BUSYM at the last island start that found channel 0 busy; 0 = never "
                          "(since power-on); bits: 0 DEN, 20 DMAS, 21 CHS, 22, 23, 24 EXTS" if route == "B" else None,
            "CONTRACT_IDLE": CONTRACT_IDLE, "CONTRACT_HOOK": CONTRACT_HOOK, "QMASK": QMASK, "N_QUIET": N_QUIET,
            "M_QUIET": M_QUIET, "POLL_MAX": POLL_MAX, "NT_MAX": NT_MAX, "CHAIN_SLOT": CHAIN_SLOT, "SCR": f"{SCR:#x}",
            "FULL_TAG": f"{FULL_TAG:#x}", "LIM_TAG": f"{LIM_TAG:#x}", "P_LIM": P_LIM,
            "DATA": {n: f"{a:#x}" for n, a in DADDR.items()},
            "TAIL": {k: (f"{v:#x}" if isinstance(v, int) else [f"{x:#x}" for x in v]) for k, v in tail.items()},
            "Q": {n: f"{getattr(FI, n):#x}" for n in ("Q_SNAP", "Q_CNT", "Q_SVI", "Q_SVL")},
            "ENTRIES": {n: {"pm": f"{a:#x}", "contract": c} for n, (a, c) in entries(kinds, f0l_disp, route, p).items()}}


json_fields_fn6b = json_fields


def f0l_json(items=None, rep_dropped=None):
    """The json's F0L fields from the variant (fn6b_f0l.build_variant's items / rep_dropped): ITEMS = {name: [hex
    address, words]} of the Lite's persistent items (the host readers' F0L layout); LITE_REP_DROPPED = the report
    counters the F0L Lite does not store, when any (the readers neither read nor judge them). A field whose value is
    not given is left out (a json without it reads as before)."""
    out = {}
    if rep_dropped:
        out["LITE_REP_DROPPED"] = list(rep_dropped)
    if items is not None:
        out["ITEMS"] = {k: [f"{a:#x}", n] for k, (a, n) in items.items()}
    return out


# ================================================================== C1's composition (reference, pins-free)
def compose(kernel_src, kinds, f0l_disp, route=ROUTE, hvfree=True):
    """C1 (compose_fn6b): the FN5 kernel source with the PATCH section's 8 vectors replaced by the FN6b island, the
    unhook right after EP0's text, the island's span data as a dm section. Route B: hvfree=True NOPs the six CALL HVk
    (hv_free(); a source C1 already NOPed passes unchanged); hvfree=False then requires the source to have none.
    Pins-free: a kernel module may call it at import. (SENT's INIT word stays C1's, as in FN6a.) f0l_disp must be
    F0L_DISP (the dispatcher's address in both F0L images; never the sims' LKB stub)."""
    _real_disp(f0l_disp, "compose")
    vec = f"\n.section pm {L.PATCH_PM:#x}\n// the hook vectors (hot-load): RTS each at boot; a patch replaces them\n" + \
        "".join(f"HV{k}: RTS;\n" for k in range(L.HV_N))
    assert kernel_src.count(vec) == 1, "the kernel's PATCH section is not the 8 vectors"
    assert kernel_src.count("EP0_END:\n") == 1
    check_kinds(kinds)
    check_no_pedal(kernel_src)
    src = kernel_src
    if HV_FREE[route]:
        if hvfree:
            src, _ = hv_free(src)
        assert not re.search(r"\bCALL HV\d;", src), "route B: the kernel still CALLs HVk (hv_free / C1)"
    uq = FI.unhook_equs(with_pins=False)
    for k in ("EP_RX_CB", "EP_REARM"):
        assert re.search(rf"^\s*{k}:", src, re.M | re.I), f"the kernel has no label {k}"
    eq = FI.merge_equs(src, dict(island_equs(kinds, f0l_disp), **uq))
    data = f".section dm {SPAN[1] - D:#x}\n" + "".join(f"    .word {v:#x}\n" for v in island_boot(kinds))
    src = src.replace(vec, f"\n.section pm {L.PATCH_PM:#x}\n// FN6b: the island (route {route})\n" +
                      island_code(route))
    src = src.replace("EP0_END:\n", "EP0_END:\n// FN6a: the unhook (EP0's spare)\n" + FI.UNHOOK_CODE)
    return eq + src + "\n// FN6b: the island's data\n" + data


compose_fn6b = compose


# ================================================================== F0L_DISP everywhere (G2 / C1)
def _jump_word(pm, target):
    """The head test's `IF EQ JUMP target;` assembled at pm (its encoded word: the target, not an equate)."""
    return sasm.assemble(f".section pm {pm:#x}\n    IF EQ JUMP {target:#x};\n", "s3.asm")[0][0].words[0]


def check_f0l_disp(f0l_disp_built=None, patch_words=None, f0l_build=None, route=ROUTE):
    """for G2 (and C1's kernel build). Pins-free; imports neither fn6b_f0l nor fn6b_images.
      f0l_disp_built  fn6b_f0l's F0L_DISP (an int, or {variant: int}); default: f0l_build["syms"]["F0L_DISP"]. Must
                      equal F0L_DISP (this module's, 0x92640 = LKA_PM).
      patch_words     the composed / built island's instructions from PATCH_PM (the PATCH block): the head test's
                      `IF EQ JUMP F0L_DISP` (the instruction before ISL_FOR1) must be that jump assembled with F0L_DISP at
                      its address. The ENCODED target is compared, not the equate; the sims' LKB stub address encodes
                      differently (checked), so a stub-built island fails.
      f0l_build       fn6b_f0l.build()'s dict (or its pickle): for each variant, the instruction decoded at F0L_DISP from
                      the grow image's normal words equals the instruction at the F0L_DISP label of that variant's own
                      assembly ("asm"), i.e. the dispatcher's first instruction, and that label is F0L_DISP.
    Returns a summary dict."""
    assert F0L_DISP == L.LKA_PM == (0x92638 if L.LT else 0x92640) and F0L_DISP % 2 == 0 and F0L_DISP != SIM_STUB_DISP
    out = dict(F0L_DISP=F0L_DISP)
    if f0l_disp_built is None and f0l_build is not None:
        f0l_disp_built = f0l_build["syms"]["F0L_DISP"]
    if f0l_disp_built is not None:
        vals = dict(f0l_disp_built) if isinstance(f0l_disp_built, dict) else {"built": f0l_disp_built}
        assert all(v == F0L_DISP for v in vals.values()), \
            f"fn6b_f0l's F0L_DISP {({k: hex(v) for k, v in vals.items()})} != fn6b_island.F0L_DISP {F0L_DISP:#x}"
        out["f0l_built"] = {k: hex(v) for k, v in vals.items()}
    if patch_words is not None:
        a = labels(route)["ISL_FOR1"] - 1
        pw = list(patch_words)
        want, stub = _jump_word(a, F0L_DISP), _jump_word(a, SIM_STUB_DISP)
        assert want != stub
        got = pw[a - L.PATCH_PM]
        assert got == want, f"the island's head test at {a:#x} is {got:#x}, not IF EQ JUMP {F0L_DISP:#x} ({want:#x})" + \
            (" (it jumps to the sims' LKB stub)" if got == stub else "")
        out["head_test"] = dict(pm=hex(a), word=hex(got))
    if f0l_build is not None:
        n0 = L.nw0(F0L_DISP)
        out["images"] = {}
        for x in sorted(f0l_build["images"]):
            img = f0l_build["images"][x]
            got = L.unpack48([img[n0 + k] for k in range(3)])[0]        # F0L_DISP even: the pair's first instruction
            secs, syms = sasm.assemble(f0l_build["asm"][x], f"f0l{x}_s3.asm")
            up = {k.upper(): v for k, v in syms.items() if isinstance(v, int)}
            assert up["F0L_DISP"] == F0L_DISP, f"variant {x}: its F0L_DISP label is {up['F0L_DISP']:#x}"
            sec = [s for s in secs if s.kind == "pm" and s.addr <= F0L_DISP < s.addr + len(s.words)]
            assert len(sec) == 1
            want = sec[0].words[F0L_DISP - sec[0].addr]
            assert got == want, f"variant {x}: the grow image holds {got:#x} at F0L_DISP, its dispatcher {want:#x}"
            out["images"][x] = hex(got)
    return out


# ================================================================== report
def report(kinds=KINDS_FN6B, f0l_disp=F0L_DISP):
    p = pins()
    rt = room_table()
    lines = [f"FN6b island, route {ROUTE}; kinds {[hex(k) for k in kinds]}"
             + (" (K_F0L13 a placeholder: B1 sets it)" if kinds == KINDS_PLACEHOLDER else "")
             + f"; F0L_DISP {f0l_disp:#x}" + ("" if f0l_disp == F0L_DISP else " (NOT B0's F0L_DISP)")]
    for r in ROUTES:
        x = rt[r]
        lines += [f"route {r}: {x['n_isl']} instructions at PATCH_PM {L.PATCH_PM:#x} (ISLAND {isl_pm(r):#x}), room "
                  f"{x['room']} -> {x['spare']} spare; plan count (HV-inclusive) {x['plan_count'][0]} / "
                  f"{x['plan_count'][1]}", "  parts: " + ", ".join(f"{n} {c}" for n, c in x["parts"])]
    lines += [f"FN6a islands (re-assembled): {rt['fn6a']}; delta to route {ROUTE}: " +
              ", ".join(f"{n} {c:+d}" for n, c in rt["delta_vs_fn6a_debug"]),
              "labels (A1): " + ", ".join(f"{k} {v:#x}" for k, v in LABELS.items() if k != "N"),
              "data: " + ", ".join(f"{n} {a:#x}" for n, a in DADDR.items()),
              f"tail (n_persist 865): " + ", ".join(
                  f"{k} {v:#x}" if isinstance(v, int) else f"{k} {v[0]:#x}..{v[1]:#x}" for k, v in
                  tail_layout().items() if k != "RUN"),
              f"POLL_MAX {POLL_MAX}; SENT {SENT:#x}; invalid sentinel: SW {SW} (swap), 0 (grow)"]
    for blk, a, pay, note in boot_spec(kinds, f0l_disp):
        aa = f"{a:#x}" if isinstance(a, int) else "[" + ", ".join(f"{x:#x}" for x in a) + "]"
        lines.append(f"boot: {blk} {aa} x {len(pay)}: {note}")
    lines.append("entries: " + ", ".join(f"{n} {a:#x}" for n, (a, _) in entries(kinds, f0l_disp, p=p).items()))
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
