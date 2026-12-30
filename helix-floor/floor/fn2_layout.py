"""The Full layout (fn1_layout, re-exported) plus the round trip DSP 0 -> DSP 1 -> DSP 0 inside path 1. The one layout
module every piece takes addresses from (kernel nam_full2_floor, simulator tests, build checks, host tools).

MODEL KNOB (the "NAM A2 Full" block's Model, both paths):
  path 2 (DSP 1): 2 play (FULLNAM1), 3 standby / reads, 4 link play, 5 loop test; anything else standby.
  path 1 (DSP 0): 4 link play (2 blocks round trip), 7 link play with 3 blocks (LINK_PLAY3: DSP 1 stays on 4),
                  5 loop test, 6 standby / reads; anything else standby. The release kernel (NAM_AFB without the
                  debug overlay: fn6c_tone.apply_release_decode) plays every Model 1..128 as 4 (Model = slot: AFB
                  pushes the slot's capture); Model 0 there plays the built-in blank table (silent).

CODE (normal words [lo, hi); PM = 48-bit instruction addresses; both DSPs boot the same image):
  KCODE   PM 0xE4C68, R1, at most 1,400 instructions            the kernel (FULLNAM1's + 4 instructions)
  EP0     PM 0xE51E0 = nw 0xE7AD0..0xE7FA8, at most 826         DSP 0 only: the endpoint, ep_rx_cb, ep_rearm. On DSP 1
                                                                these words are the near rings L8, L17, L14, L0, L7,
                                                                L16: INIT rewrites every one before any PLAY, and
                                                                DSP 1 never jumps there (the role word must be 0)
  LKB     PM 0xE551C = nw 0xE7FAA..0xE7FFE, at most 56          DSP 1: LK1_POST part 2 (the link test, the LP1 start)
  KCODE2  PM 0xE4464, R2', at most 120                          POKE handler, the reader's target test, FN_DMA_ABORT,
                                                                LK1_PRE's loop-test tail
  PATCH   PM 0x925D6 = nw 0x9B8C1..0x9B93F, 84 = 8 vectors + 76 hot-load; PDATA 0x9B93F, 33 words
  LKA     PM 0x92640 = nw 0x9B960..0x9BA38, at most 144         DSP 1: LK1_PRE, LK1_POST's frame and counters
DATA:
  SEND_BUF 0x9BA38 (23 words, 21 used)   DSP 1: the type-3 frame; the link DMA reads FRAME_WORDS (0x404) from here
  MIRROR   0x9BA4F (16 words)            DSP 1: DSP 0's first 16 endpoint words as forward channel 47 carried them
  state words 52..63 (S_LK_*), work word WK + 55 (W_LK_PREV), glob words 20 / 21 (W_LINK, W_LK_B0)  DSP 1's link state
  E_BASE = FN_BASE + 64 (48 words), E_RING 0x9B780 (4 x 24), E_HSCR 0x9B7E0 (2), E_LOOPBUF 0x9B7E2 (18)
                                         DSP 0 only: words DSP 1 uses as the kernel's work words, w1.L20 / L21, io

STATIC MEMORY. Everything above lies in REGIONS (R1, R2', R3': cut out of stock's heaps a, b
by the image, a 16-word guard after each shrunk heap; no stock code or heap owns them on either DSP). The link
DMA's 0x404-word read window from SEND_BUF ends at 0x9BE3C: R3' to 0x9BA5F, stock .bss 0x9BA5F..0x9BB60, then the
first 0x2DC words of heap d (H3, the member tables), READ ONLY (a transmit DMA never writes; the receiver uses 21
words). A link test window (0x9B7C0..0x9BBC4) read the same .bss and heap d's first 0x64 words for about 1M frames [unit].
DMA_WINDOW names the three parts; the image checks (fn2_checks) assert them and that nothing this image
WRITES lies in a heap.

FORWARD FRAME (DSP 0 -> DSP 1, stock's 64-channel audio frame; channel c's sample k at payload + 16 c + k,
payload = *DM FWD_TX_PTR on DSP 0, *DM FWD_RX_PTR on DSP 1): CH_AUDIO 44 the endpoint's 16 input samples; CH_ECHO 45
word 0 DSP 0's block counter; CH_MARK 46 word 0 MARKER (only in a call that verified both hook pointers, else 0),
word 1 the mode (LINK_PLAY or LINK_LOOP); CH_MIRROR 47 the endpoint's words E_BASE + 0..15 (E_MAGIC first).
RETURN FRAME (DSP 1 -> DSP 0): t2_layout's type-3 frame {3, seq, echo, flags, csum, 16 samples}; flags bits 0-3 the
mode, bit 8 FL_VALID.

REQUEST TARGET: a PEEK request's word 6 and a POKE request's word 5 (floats, 0 or 1) name the
DSP: target XOR role must be 1 and the role word 0 or 1 (0 -> DSP 1, as every tool before; 1 -> DSP 0). (PEEK's word 5 is the reader's
cursor, so its target is word 6.)

DEADLINE TABLE: REM regenerated for this kernel (the worst PLAY block in link play, from
layer l's hook to the return, LK1_POST's send included, x 1.021 up). S_CYC_LAST is taken before LK1_POST, so LIMIT
means what it meant in FULLNAM1.
"""
from fn1_layout import *  # noqa: F401,F403
import fn1_layout as L1
import t2_layout as tl

FN_VERSION = 2
COST = 4000
PLAY_SLOT = L1.PLAY_SLOT
LINK_PLAY, LINK_LOOP, EP_STANDBY, LINK_PLAY3 = 4, 5, 6, 7

# ---- the deadline table for this kernel (docstring; kept x 1.02..1.06 of the simulated trace)
REM = [110028, 105538, 101247, 97191, 93112, 89056, 85001, 79922, 75394, 71085, 67029, 62949, 58894, 54839, 50783,
       41004, 32236, 27719, 23409, 19354, 15274, 11219, 7163, 3706]
DL = [L1.LIMIT - r for r in REM]
# the link-play block on the timeline model (the link budget simulation): the heaviest
# (the first after INIT, LK1_POST and LKA's Block 0 surcharge included: what REM is built on) and a steady one up
# to the meter (S_CYC_LAST is taken before LK1_POST)
WORST_BLOCK, MODEL_STEADY = 109043, 106802
assert len(REM) == 24 and all(0 < d < L1.LIMIT for d in DL)

# ---- code sections
EP0_PM, EP0_MAX = 0xE51E0, 826
LKB_PM, LKB_MAX = 0xE551C, 56
LKA_PM, LKA_MAX = 0x92640 + L1._PM0_SHIFT, 144
EP0_NW, EP0_NW_END = L1.nw3(EP0_PM), 0xE7FA8
LKB_NW, LKB_NW_END = L1.nw3(LKB_PM), 0xE7FFE
LKA_NW = L1.nw0(LKA_PM)
LKA_NW_END = LKA_NW + LKA_MAX * 3 // 2
PATCH_MAX = 84
PDATA, PDATA_N = 0x9B93F + L1._NW0_SHIFT, 33
PATCH_NW_END = PDATA + PDATA_N              # 0x9B960 (Floor) / 0x9B954 (LT): the patch area's end in this image (LKA follows)
SEND_BUF = 0x9BA38 + L1._NW0_SHIFT
SEND_WORDS = 23
MIRROR = SEND_BUF + SEND_WORDS
# this call's gate (0 closed, else the mode) and S_BLOCKS at the gate: two free words of the kernel's globals (R2',
# glob words 20, 21: FULLNAM1 uses 0..16 and 24..31), outside the POKE ranges (a POKE can never make LK1_POST send)
GLOB = L1.pack("fn1").addr["glob"]
W_LINK, W_LK_B0 = GLOB + 20, GLOB + 21
assert GLOB == 0xE6674 + L1._B3_SHIFT and L1.REGIONS["R2"][0] + L1.GUARD <= W_LINK and W_LK_B0 < L1.R2_FREE[0]
MIRROR_N = 16
POKE_RANGES = ((L1.FN_BASE, L1.FN_BASE + 128), (L1.PATCH_NW, PATCH_NW_END))
assert EP0_NW == 0xE7AD0 == L1.KCODE_NW_END and EP0_NW + EP0_MAX * 3 // 2 <= EP0_NW_END
assert LKB_NW == 0xE7FAA and LKB_NW + LKB_MAX * 3 // 2 == LKB_NW_END == L1.R1_DATA[1]
assert LKA_NW == PATCH_NW_END == 0x9B960 + L1._NW0_SHIFT and LKA_NW_END == SEND_BUF and SEND_BUF + SEND_WORDS == MIRROR
assert MIRROR + MIRROR_N <= L1.REGIONS["R3"][1] and (L1.LT or MIRROR + MIRROR_N == L1.REGIONS["R3"][1])
assert L1.PATCH_NW + PATCH_MAX * 3 // 2 == PDATA

# ---- the links (t2_layout's stock addresses, proven on the unit)
FWD_TX_PTR, FWD_RX_PTR = tl.FWD_TX_PTR, tl.FWD_RX_PTR
CH_AUDIO, CH_ECHO, CH_MARK, CH_MIRROR = 44, 45, 46, 47
PAYLOAD_WORDS = 0x400
MARKER = 0x7E57A11E
EPM_MAGIC = 0x45504D01
SYNC_RUN = 4
ECHO_WINDOW = 16
FL_VALID = 0x100
FL_MASK = 0x10F
FRAME_WORDS = tl.FRAME_WORDS
frame_csum = tl.frame_csum
REQ_TARGET_PEEK, REQ_TARGET_POKE = 6, 5     # the request word that names the DSP (docstring)
assert (tl.CH_AUDIO, tl.CH_ECHO, tl.CH_MARK, tl.MARKER) == (CH_AUDIO, CH_ECHO, CH_MARK, MARKER)
assert 16 * CH_MIRROR + 16 <= PAYLOAD_WORDS

# the read window of the link DMA: (what, lo, hi, written by this image)
BLOCK0 = tl.BLOCKS[0]
HEAP_D = (0x9BB60 + L1._B0_SHIFT, BLOCK0[1])               # H3 (member tables) and what follows it in Block 0: stock's
DMA_WINDOW = (("R3' (static: SEND_BUF, MIRROR)", SEND_BUF, L1.REGIONS["R3"][1], True),
              ("stock .bss", L1.REGIONS["R3"][1], HEAP_D[0], False),
              ("heap d (H3), read only", HEAP_D[0], SEND_BUF + FRAME_WORDS, False))
# stock's heaps next to the static regions (nam_floor2.HEAP_A2 / HEAP_B2 after stage_slots2; heap d; H4 in Block 1)
HEAPS = {"a (H0)": (0x96BA4 + L1._B0_SHIFT, L1.REGIONS["R3"][0]),
         "b (H1)": (0xE4466 + L1._B3_SHIFT, L1.REGIONS["R2"][0]),
         "d (H3)": HEAP_D,
         "H4": (0xB2000, L1.H4_TAIL[1])}

# ---- DSP 1 link state: state words 52..63, work words
(S_LK_MODE, S_LK_SENT, S_LK_VALID, S_LK_BUSY, S_LK_NOSTART, S_LK_NOMARK, S_LK_MISMATCH, S_LK_NOSYNC, S_LK_SEQ,
 S_LK_ECHO, S_LK_RUN, S_LK_SCYC_MAX) = range(52, 64)
LK_NAMES = ("S_LK_MODE", "S_LK_SENT", "S_LK_VALID", "S_LK_BUSY", "S_LK_NOSTART", "S_LK_NOMARK", "S_LK_MISMATCH",
            "S_LK_NOSYNC", "S_LK_SEQ", "S_LK_ECHO", "S_LK_RUN", "S_LK_SCYC_MAX")
WK = L1.FN_BASE + L1.STATE_WORDS
W_T0 = WK + 49                              # the kernel's t0 (FN_ENTRY writes it in every call, on either role)
W_LK_PREV = WK + 55                         # the last echo seen (the sync test's step)

# ---- DSP 0 endpoint state (role 0 only): E_BASE + index; the first 16 are the mirror's content
E_BASE = WK
E_WORDS = 48
(E_MAGIC, E_CALLS, E_STATE, E_REASON, E_INSTALLS, E_LOST, E_RX3, E_CSUM, E_GAPS, E_GOOD, E_UNDER, E_NOTVALID, E_WAIT,
 E_SLACK_MIN, E_SLACK_MAX, E_SKIPPED0) = range(16)
(E_L, E_FOUND93, E_FOUND95, E_RX_T1, E_RX_T2, E_RX_X, E_LAST_SEQ, E_RING_IDX, E_ARM_CNT, E_UNDER_AT, E_IDLE_MIN,
 E_FLOOD, E_STREAK, E_RUN_UNDER, E_HOLD, E_RX3_PREV) = range(16, 32)
E_NAMES = {v: k for k, v in list(globals().items()) if k.startswith("E_") and isinstance(v, int) and v < 32
           and k not in ("E_BASE", "E_WORDS")}
assert len(E_NAMES) == 32
ES_OFF, ES_ARMING, ES_WAIT, ES_LINKED, ES_FOREIGN, ES_LATCHED = range(6)
ES_NAMES = ("OFF", "ARMING", "WAIT", "LINKED", "FOREIGN", "LATCHED")
ER_NONE, ER_UNDER, ER_FLOOD, ER_FOREIGN = range(4)
ER_NAMES = ("NONE", "UNDER", "FLOOD", "FOREIGN")
E_RING, RING_N, RING_W = 0x9B780 + L1._B0_SHIFT, 4, 24     # an entry: {seq, echo, arr_count, arr_clk, flags, csum, -, -, 16 samples}
E_HSCR = 0x9B7E0 + L1._B0_SHIFT                            # the hook's scratch (2)
E_LOOPBUF = 0x9B7E2 + L1._B0_SHIFT                         # the endpoint's copy of the chosen entry: flags, arr_clk, 16 samples
E_DATA_END = 0x9B800 + L1._B0_SHIFT
ARM_BLOCKS = 1500
LATCH_UNDER = 8
LATCH_WINDOW = 3000
FLOOD_HOLD = 1500
FLOOD_MAX = 2                               # more frames than this between two calls: a flood
E_L_BOOT = 2
assert E_RING + RING_N * RING_W == E_HSCR and E_LOOPBUF + 18 <= E_DATA_END and E_BASE + E_WORDS <= W_T0
assert not any(a <= w < b for a, b in POKE_RANGES for w in (W_LINK, W_LK_B0))

# ---- the automatic latency, DSP 0's endpoint only.
# E_L (word 16): LAT_AUTO (0, the boot value) = automatic for Models 4 / 5; a value poked into it (2, 3) =
# a fixed latency (the knobs endpoint's behaviour). Words E_BASE + 37..42 (the knobs' EK_* are 32..36; zeroed at the magic init,
# written only by the automatic-latency endpoint; with the other endpoints they stay 0):
EL_CUR, EL_WHY, EL_PN, EL_DECS, EL_STEPS, EL_PK = range(37, 43)
EL_NAMES = {EL_CUR: "EL_CUR", EL_WHY: "EL_WHY", EL_PN: "EL_PN", EL_DECS: "EL_DECS", EL_STEPS: "EL_STEPS",
            EL_PK: "EL_PK"}
#   EL_CUR the latency in use (2, 3; 0 = probing), EL_WHY the reason of the last choice (LR_*), EL_PN while probing
#   the count of C - 2 frames in time, once decided the block of a pending crossfade (TIGHT, STEP_SLACK; else 0 or a
#   past block), EL_DECS decisions and EL_STEPS step-ups since power-on, EL_PK the packed fields. A link that stops
#   while on 2 (the engine gone, path 2 off first) counts one STEP_MISS step-up before its WAIT.
LAT_AUTO = 0
LAT_PROBE = 16          # C - 2 frames in time, in a row, that decide 2 blocks
LAT_SAFE = 10000        # "in time" while probing: slack at least this (cycles of a 150,000-cycle block)
LAT_STEP = 3000         # on 2 blocks, a slack under this steps up to 3
(LR_NONE, LR_INTIME, LR_LATE, LR_TIGHT, LR_FORCED, LR_STEP_MISS, LR_STEP_SLACK) = range(7)
LR_NAMES = ("NONE", "IN_TIME", "LATE", "TIGHT", "FORCED", "STEP_MISS", "STEP_SLACK")
# The mirror (forward channel 47, DSP 1's routine read) carries the fields in word E_LOST: bits 0-7 E_LOST (at most
# 255 on the wire; the full count stays in DSP 0's word), bits 8-31 = EL_PK: 8-11 EL_CUR, 12-15 EL_WHY, 16-23
# EL_STEPS mod 256, 24-31 EL_DECS mod 256. The base and knobs endpoints send 0 there (E_LOST is 0 on the unit).
MIRROR_LOST_MAX = 255
assert max(EL_NAMES) < E_WORDS and min(EL_NAMES) >= 37 and E_LOST < MIRROR_N


def lat_fields(pk):
    """EL_PK's bits (or the mirror's E_LOST word) -> (latency, reason, step-ups mod 256, decisions mod 256)."""
    return (pk >> 8) & 0xF, (pk >> 12) & 0xF, (pk >> 16) & 0xFF, (pk >> 24) & 0xFF


def decode_link(words):
    """STATE_WORDS state words (as read from FN_BASE on DSP 1) -> {S_LK_ name: value}."""
    return {n: words[globals()[n]] for n in LK_NAMES}


def decode_ep(words):
    """Endpoint words from E_BASE (16: the mirror; or all 48) -> {E_ name: value} + state_name, reason_name,
    magic_ok, and the automatic latency: lat (EL_CUR), lat_why / lat_why_name, lat_steps, lat_decs (all 0 from the base and
    knobs endpoints). From the 16 mirror words they come out of word E_LOST's bits 8-31 (the counts mod 256;
    E_LOST = its bits 0-7, E_LOST_WORD = the word); from all 48, out of the EL_* words (full counts; EL_* names
    added). Names past the words given are left out."""
    out = {n: words[k] for k, n in E_NAMES.items() if k < len(words)}
    out["magic_ok"] = out["E_MAGIC"] == EPM_MAGIC
    s, r = out["E_STATE"], out["E_REASON"]
    out["state_name"] = ES_NAMES[s] if 0 <= s < len(ES_NAMES) else f"? {s}"
    out["reason_name"] = ER_NAMES[r] if 0 <= r < len(ER_NAMES) else f"? {r}"
    if len(words) > max(EL_NAMES):
        out.update({n: words[k] for k, n in EL_NAMES.items()})
        lat, why, steps, decs = (words[EL_CUR], words[EL_WHY], words[EL_STEPS], words[EL_DECS])
    elif len(words) > E_LOST:
        out["E_LOST_WORD"] = w = words[E_LOST]
        out["E_LOST"] = w & MIRROR_LOST_MAX
        lat, why, steps, decs = lat_fields(w)
    else:
        return out
    out.update(lat=lat, lat_why=why, lat_steps=steps, lat_decs=decs,
               lat_why_name=LR_NAMES[why] if 0 <= why < len(LR_NAMES) else f"? {why}")
    return out


def decode_ring(words):
    """RING_N x RING_W words from E_RING -> [entry dicts] (t2_layout's entry)."""
    out = []
    for j in range(RING_N):
        e = words[RING_W * j: RING_W * (j + 1)]
        out.append(dict(seq=e[0], echo=e[1], arr_count=e[2], arr_clk=e[3], flags=e[4], csum=e[5], samples=e[8:24]))
    return out
