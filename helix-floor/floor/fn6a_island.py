#!/usr/bin/env python3
"""FN6a island + unhook.

The unit-verified
poll (DMAC0 bits 20..24, FEXT, P3b 2026-12-07) is kept unchanged.

    python fn6a_island.py            the report: pins, placement, room table, sentinel, boot data spec

ISLAND  PM PATCH_PM (Block 0, nw 0x9B8C1..0x9B960): HV0..HV5 (RTS: the FN kernel CALLs them), the island code from HV6
        on, MODE and TCB0 (7 words) at the top of the span; SEEN, SV0..SV2, NSIL at the top of the H4 free tail
        (FN6b K1). It is the registry entry of primitive 0x128 (stage_kernel's record, word 5) on both DSPs, so every
        NAM call enters here.
UNHOOK  PM UNHOOK_PM = EP0_PM + EP0_N (EP0's spare, Block 3), DSP 0 only, called by the island only while MODE = F on
        DSP 0 (EP0 resident). The drain and the unhook, as the gate's.

A1, the pins (never literals). pins() builds the FULLNAM kernel in a stage of its own (fn_run.stage) under the FN6a
  kernel environment (build_floor2.FN6A_KERNEL_ENV once C1 adds it, else FN5_KERNEL_ENV) and reads its own symbols:
  EP_RX_CB, EP_REARM, EP0_END (EP0_N = EP0_END - EP0_PM: the endpoint's own length, which stays right when C1 appends
  the unhook to EP0's text), KCODE2's length, CUSTOM_AMP_ENTRY. (Its own module graph: fn2_ep binds the endpoint text
  from the environment at import, and the caller may already hold another endpoint's.)
A2, the unhook room: UH_N (57) + EP0_N (768) <= EP0_MAX (826), padded to a pair; EP_RX_CB / EP_REARM < UNHOOK_PM.
A3, the completion check (the sentinel). The poll's exit means the channel is idle, not that the copy is done. The
  sentinel word SENT is the last word of R2' (the chain's last run; R2' = REGIONS R2 past its guard). Image F holds
  K_F there and image L holds K_L, the kind codes themselves, so the check compares SENT with R1 (the target kind):
      R0 = DM(SENT); COMP(R0, R1); IF NE JUMP isl_sil;          (3 instructions, after the time-out test)
  On a mismatch MODE stays SW, the call is silent, and the next foreign call retries (SEEN is not updated in SW).
  PLUS one instruction beyond those 3: at the swap's start the island writes SW into SENT (R0 holds SW
  for the MODE write already: DM(SENT) = R0). Without it a stale sentinel passes: a swap to L completes (SENT =
  K_L), a swap back to F is cut before R2' (MODE SW, SENT still K_L), the user goes back to Lite, and that swap is cut
  before R2' too: SENT = K_L = the target, so MODE = L over half-copied regions. The island simulation's sentinel case runs this
  with and without the write (the control shows the hole). [verified: sim]
A4, the room (with FN6b's K1 / K2 and the debug / release split folded in): NSW dropped (-3, -1 data
  word); SEEN / SV0..SV2 / NSIL moved to the H4 tail (span data 7 words: room 100); Full priority (+1).
  Two islands from one text (debug=): the DEBUG island (FN6a's, the default) adds three diagnostics: an
  unknown tag counts +0x10000 in NSIL (a silent call +1) and records its I0 in UI0 (isl_unk, after the RTS: +3), and
  every swap records the poll's count left in PL (+1): 100 of 100, 0 spare. The RELEASE island (debug=False) folds
  the unknown tag into NSIL's single count and writes neither UI0 nor PL: 96 of 100, 4 spare. Same data layout in
  both (UI0 / PL stay 0 in release). FN6b counts on the release room: its rest (+12 less K2's +1: the
  K_F0L test +3, grow +8) gives 107 of 100, 7 short; the busy pre-check cut (-4): 3 short; a release kernel with
  HV0..HV5 free (+6): 1 short; both: 3 spare. In debug FN6b is 11 short. See room_table(debug=).
  NSIL in debug: low 16 bits the silent calls, high 16 the unknown tags; the low half carries into the high one
  after 65,536 silent calls (~22 s of one silenced call a block), so the host reads differences between reads
  taken closer than that.
S1, the poll bound: POLL_MAX 12000, 4.6x the worst simulated chain (see POLL_MAX); PL gives the unit's margin.
S6: the drain's quiet test counts good-checksum type-3 frames only (E_RX3). Type-3 frames that
  arrive with a bad checksum (counted in E_CSUM only) do not hold the unhook, so while such frames still arrive
  they can reach stock's callback after the unhook (36 in a simulated drain with every frame corrupted). It needs DSP 1 still
  sending for 16 unhook-path calls with every frame corrupted; the unit's soaks show csum 0 in 1.9M frames. Testing
  E_RX3 + E_CSUM costs +2 instructions in EP0, which has 1 spare.
N5, NAM Pedal: its tag LIM_TAG | 0xFE classifies as Lite (telling it apart costs room the island does not have), so
  the island runs a pedal block as the Lite kind, on whichever Lite image is in. Image L has the pedal's code
  (build_floor2.FN_IMAGE_L_FLAGS); F0L has none (FN_F0L_FLAGS; each images step says what it built,
  build_floor2.flags_arrived). PRE refuses the pedal model beside a Full when the block is added
  (fullnam_cost.lite_kind). A preset load does not pass PRE, so it can put a NAM Pedal block beside a Full on DSP 0:
  F0L then runs that block as a Lite. On a pedal capture it is silent; on an amp capture it runs as NAM A2 Lite
  (about 45K cycles of the 150K-cycle block, counted as the pedal's 7.5%), which can overrun DSP 0. The IR/NAM filter,
  in a mix built with it and left On, keeps a NAM Pedal's knob on pedal captures
  (stage_full.filter_covers_every_block). This is an accepted limit. The Full kernel's own build never contains the
  pedal: check_no_pedal() refuses NAM_PEDAL=1 in its environment / a kernel source with PED_TAG (compose(),
  boot_spec()).
A5, boot data: boot_spec().
FN6b kept open here:
  K1  room, as above; the busy pre-check kept; the foreign path's quiet-fail is one IF ... JUMP isl_sil.
  K2  Full priority: the quiet threshold is the call's kind AND QMASK (N_QUIET + 1 = 0x11): K_F gives 0 (a Full call
      never waits), K_L gives N_QUIET + 1, compared unsigned (COMPU, IF LT). The signed form (threshold
      K_F - K_L + N_QUIET < 0, COMP) has a hole: after 2^31 blocks (~8 days) with no NAM call, BLOCK_CTR - SEEN is
      negative as signed and a Lite would wait up to 8 more days. B4 lays K_F / K_L out with kind_codes().
      (COMPU then IF LT on the chip: sim only; the gate's unit-verified form was COMPU then IF LE. The unit
      runbook's first Lite after Full (step 3) exercises it: note it there.)
  K4  TCB0's IC = CHAIN_SLOT = 6 x NT_MAX (7): every chain table owns CHAIN_SLOT DDR2 words (chain_words());
      check_chain(scratch="save") accepts a copy in FN SAVE outside the chain's last run.
  K5  sentinel(kind) = (SENT, kind): per kind by its value, at one address (a per-kind address would cost the
      island more instructions); a chain that does not end at SENT (FN6b's grow chain) appends sentinel_run()
      (one TCB, NT <= NT_MAX), check_chain() asserts it.
  K6  ENTRIES / entries() / json_fields(): ISL_FOR, ISL_GO, ISL_SIL, ISL_CN, UNHOOK (+ ISL_UNK in debug) with their
      contracts.
  K8  the unhook reads no island word: callable whenever EP0 is resident, whoever set MODE = K_F.

Integration (later batches; nothing here edits a shared file):
  C1  compose() is the reference composition (pins-free): PATCH = HV0..HV5 + the island, the unhook right after
      EP0_END, the island data as a dm section. Asserts that will trip and must become per-variant:
      nam_full2_floor.build() (len(PATCH) == HV_N, SECTIONS' PATCH max, "DM sections: the FN state and the model
      table, nothing else", EP0 <= EP0_MAX holds at 825), build_floor2's Entry 2 check (PATCH cnt == HV_N; tag 1 / 4
      blocks only in the state and outside R2_FREE: the island data and the SENT word are both new tag-4 blocks),
      fn2_checks HV_N. KCODE2 may grow to 118 only (SENT).
  A5  Every FN6a block must follow stock's ZERO_LDATA blocks that cover it (FN5 Entry 2: block 12, 0x96753 x 29478,
      covers the island data; block 156, 0xE41DE x 12476, covers SENT). Inserting them where stage_kernel inserts the
      kernel's blocks does that (the kernel's first is block 187). C2: record word 5 = ISLAND. The H4 data words
      need no block (block 16, 0xB2000 x 21432, zeroes them; any value is harmless anyway).
  B3  If the unhook is in EP0's INIT_L48 (compose()), image F takes the unhook and SENT = K_F from the built Entry 2's
      boot words; place_unhook() is then not used (it asserts the words are uncovered). Image L: apply_sentinel()'s
      K_L at SENT; B1's "image L = the Lite sections" check must allow that one word.
  G2  check_chains(runs, K_F, K_L, image F, image L, lay.rg.free["R2"], lay.rg.free["H4"]) (the H4 data
      inside Lite's free H4); boot words: SENT = K_F, the data span words = island_boot(K_F); check_kinds(K_F, K_L).
  F1  the island simulation's main / drain / edge / poweron / resume / sentinel / fullprio cases run FN6a's island.
  H1  data words (DADDR / json_fields()): MODE 0x9B959, TCB0 0x9B95A..F, SEEN / SV0..2 / NSIL / UI0 / PL
      0xB73B0..6; NSW gone; NSIL as above (json_fields()["NSIL"]); PL = 0 after a time-out; SENT reads SW after a
      cut / time-out.

Register contract (stock's): as the gate's island (every register back as it was except I1-I3 and L0 / L2 may be 0;
MODE1 unchanged; loop and PC stacks empty at return; DMAC0 off).
"""
import functools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import upstream  # noqa: E402
if upstream.SHARC not in sys.path:
    sys.path.insert(0, upstream.SHARC)
import sasm  # noqa: E402
import fn2_layout as L  # noqa: E402
import t2_layout as tl  # noqa: E402

FULL_TAG = 0x4E460000            # the Full path-1 block and the engine (member init, P_LIM)
LIM_TAG = 0x4E4C0000             # nam_pedal.LIM_TAG: NAM Lite (| n in the low byte)
P_LIM = 16                       # nam_pedal.P_LIM: the instance word the tag is in
KENTRY = L.KCODE_PM              # CUSTOM_AMP_ENTRY of both kernels (pins() asserts it for Full; B1 for Lite)
N_QUIET = 16                     # blocks the resident kind must be quiet before a swap
POLL_MAX = 12000                 # DMAC0 status reads before a swap is given up. The worst simulated chain
                                 # (the simulation, with the unit's TCB-load model chs_load 400): F -> L 2,589 reads (13,039
                                 # cycles), L -> F 2,430; without the model 2,109 / 1,950; chs_load 1000: 3,309. So
                                 # 4.6x the worst at 400 (3.6x at 1000). A normal swap leaves on idle: it costs
                                 # nothing. A time-out costs 5 x 12000 = 60K sim cycles (~180K on the chip by the
                                 # gate's 3x-a-read estimate, more than one block's ~150K) and only a never-ending
                                 # chain pays it. the simulation asserts 4 x used <= POLL_MAX at every debug swap (PL).
M_QUIET = 16                     # DSP 0: unhook-path calls with E_RX3 unchanged and ch 46 cleared
SW = 1                           # MODE while a swap is under way or after a time-out / mismatch (never a kind code)
# DSP 0's drain state: endpoint words E_BASE + 43..46 (E_WORDS 48; FULLNAM uses 0..42)
Q_SNAP, Q_CNT, Q_SVI, Q_SVL = L.E_BASE + 43, L.E_BASE + 44, L.E_BASE + 45, L.E_BASE + 46
assert Q_SVL < L.E_BASE + L.E_WORDS and max(L.EL_NAMES) < 43

SPAN = (L.PATCH_NW, L.PATCH_NW_END)           # 0x9B8C1..0x9B960, 159 words: the island's whole home
HV_USED = 6                                   # HV0..HV5 are CALLed by the FN kernel; HV6 / HV7 never
ISL_PM = L.PATCH_PM + HV_USED                 # ISLAND = HV6

# island data (A4, FN6b K1). In the span's top D words: MODE and TCB0 (boot values matter: an INIT_L32 block). NSW (the
# swap count) is cut. SEEN, SV0..SV2, NSIL (no boot value needed: SV are per-call scratch; SEEN / NSIL are zeroed by
# stock's ZERO_LDATA 0xB2000 x 21432 in Entry 2, and any SEEN delays a Lite by at most N_QUIET blocks) live at the top of the H4 free tail (Block 1), common to both DSPs: above
# image L's slots and above FULLNAM's stage.3 (DSP 1's per-call scratch, pins() asserts it), 3 words below the end.
DATA = ["MODE", "TCB0_CP", "TCB0_EM", "TCB0_EI", "TCB0_IC", "TCB0_IM", "TCB0_II"]
D = len(DATA)
H4_DATA = ["SEEN", "SV0", "SV1", "SV2", "NSIL", "UI0", "PL"]   # UI0 / PL: written by the debug island only
H4D = L.H4_TAIL[1] - 8                        # 0xB73B0 (FN6b K1's example)
DADDR = dict({n: SPAN[1] - D + k for k, n in enumerate(DATA)}, **{n: H4D + k for k, n in enumerate(H4_DATA)})
H4D_RANGE = (H4D, H4D + len(H4_DATA))
assert L.H4_TAIL[0] < H4D and H4D_RANGE[1] <= L.H4_TAIL[1]
TCB0_LAST = DADDR["TCB0_II"]                  # CPEP0 points at a TCB's last word (IIEP), loaded downwards
NT_MAX = 7                                    # FN6b K4: TCB0 copies 6 x NT_MAX words, whatever the chain's NT
CHAIN_SLOT = 6 * NT_MAX                       # DDR2 words a chain table owns (TCB0 reads them all)
QMASK = N_QUIET + 1                           # K2: the quiet threshold = kind AND QMASK: K_F -> 0, K_L -> N_QUIET + 1
POLL_BITS = 0x1F << 20                        # DMAC0 bits 20..24 (DMAS, CHS, 22, 23, EXTS): the poll's FEXT 20:5
BUSYM = L.DEN | POLL_BITS                     # the busy pre-check: DEN, or any bit the poll waits on (bits 22 / 23 too)
assert L.DMAS | L.CHS | L.EXTS == L.DMAS + L.CHS + L.EXTS and (L.DMAS | L.CHS | L.EXTS) & ~POLL_BITS == 0
DEBUG = True                                  # FN6a's island is the debug island (UI0, PL, the packed NSIL);
                                              # debug=False gives the release island (FN6b counts on its room)

# the swap's fixed geometry (B4 builds the chains on it; check_chains() asserts it)
R2P = (L.REGIONS["R2"][0] + L.GUARD, L.REGIONS["R2"][1])   # R2': the chain's last run, guard excluded
SCR = R2P[0]                                  # the chain's copy (NT TCBs) lands here, inside the last run
NT = 5                                        # TCBs per chain (both images)
SENT = R2P[1] - 1                             # A3: the last word the chain writes (the last run's last word)
KCODE2_MAX_FN6A = (SENT - L.KCODE2_NW) // 3 * 2   # KCODE2 must end below SENT: 118 of fn2_layout's 120
assert not (SCR <= SENT < SCR + 6 * NT_MAX), "the sentinel lies in the chain scratch"
assert not (SPAN[0] <= SENT < SPAN[1]) and not any(a <= SENT < b for a, b in L.POKE_RANGES)
assert L.KCODE2_NW <= SENT < L.R2_FREE[1] and KCODE2_MAX_FN6A <= L.KCODE2_MAX
# The slot size of the image L the FN build stages: 192 words in the release and debug profiles (image L is built with
# NAM_PEDAL + NAM_LAYERS: build_floor2.FN_IMAGE_L_FLAGS), 190 in the Full-only fallback (no switch: the default kernel).
# Blob 0's layout follows it (fn6a_images.slot_span, fn6b_images.ROWS, fn6b_island.K_F0L13_ROWS).
# - The main check is fn6a_images.fn6a_images_build: the image L it built has slots of this size (and
#   fn6c_images.build: image L insured's tables end and slots are this row's).
# - Never read from nam_floor5: the F0L build, the Full kernel and their clean stages do not see image L's switches.
#   Those stages do not see the profile either (they drop NAM_FN_FULL_ONLY), so build_floor2 --full hands the size down by
#   value in IMAGE_L_SLOT_ENV, a name no stage drops (build_floor2.image_l_slot: from the switch constant, in the
#   profile; it asserts these two literals against it). A process without the variable takes its own profile's.
IMAGE_L_SLOT_ENV = "FN_IMAGE_L_SLOT"
IMAGE_L_SLOTS = {"release": 192, "full_only": 190}
IMAGE_L_SLOT = int(os.environ[IMAGE_L_SLOT_ENV]) if os.environ.get(IMAGE_L_SLOT_ENV) else \
    IMAGE_L_SLOTS["full_only" if os.environ.get("NAM_FN_FULL_ONLY") == "1" else "release"]
assert IMAGE_L_SLOT in IMAGE_L_SLOTS.values(), f"{IMAGE_L_SLOT_ENV}={IMAGE_L_SLOT}: 190 or 192"


# ------------------------------------------------------------------ A1: the pins, from the kernel's own symbols
_PINS_CHILD = r"""
import json, re, sys
sys.path.insert(0, sys.argv[1])
import nam_full2_floor as K
import fn2_ep
src, lay = K.build()
syms = K.sasm.assemble(src, "fn6a_pins.asm")[1]
keep = ("EP_RX_CB", "EP_REARM", "EP0_ENTRY", "EP0_END", "CUSTOM_AMP_ENTRY", "UNHOOK", "ISLAND")
eq = {m[0].upper(): int(m[1], 0) for m in re.findall(r"^\s*\.equ (\w+),\s*(\w+)", src, re.M)}
names = set(n.upper() for n in re.findall(r"\b([A-Za-z_]\w*)\b", fn2_ep.EP0_TEXT))
L = K.L
e_hi = sorted(n for n in names if n in eq and 32 <= eq[n] < L.E_WORDS)          # E-word offsets the endpoint names
e_abs = sorted(n for n, v in eq.items() if L.E_BASE + 43 <= v < L.E_BASE + L.E_WORDS)
e_lit = re.findall(r"E_BASE\s*\+\s*(\d+)", fn2_ep.EP0_TEXT)
print("PINS " + json.dumps(dict(n_ep0=lay.n_ep0, n_code2=lay.n_code2, n_code=lay.n_code,
                                e_max=max([eq[n] for n in e_hi] + [int(x) for x in e_lit] + [0]), e_abs=e_abs,
                                autolat=fn2_ep.AUTOLAT, fixb=fn2_ep.FIXB, fn6a=bool(getattr(K, "FN6A", False)),
                                stage3=[K.MAP.addr["stage.3"], K.MAP.addr["stage.3"] + K.MAP.size["stage.3"]],
                                save=[K.SAVE, K.SAVE + K.SAVE_WORDS],
                                hv=sorted(k for k in syms if re.fullmatch(r"HV\d+", k)),
                                syms={k: syms[k] for k in keep if k in syms})))
"""


def kernel_env():
    """The FN6a kernel's environment: build_floor2.FN6A_KERNEL_ENV once C1 adds it, else FN5_KERNEL_ENV (FN6a's Full
    mode is FULLNAM5's kernel; C1 adds NAM_FN6A=1 for the PATCH section only)."""
    import build_floor2 as bf2
    return dict(getattr(bf2, "FN6A_KERNEL_ENV", bf2.FN5_KERNEL_ENV))


@functools.lru_cache(maxsize=None)
def _pins(env_items):
    assert os.environ.get("FN6A_PINS_CHILD") != "1", \
        "pins() inside the pins child: the kernel build must not need the pins (use the pins-free compose())"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_EP_", "NAM_FN6A"))}
    env.update(dict(env_items), FN6A_PINS_CHILD="1")
    import fn_run
    out = fn_run.stage(["-c", _PINS_CHILD, HERE], env=env, cwd=HERE)
    line = [x for x in out.splitlines() if x.startswith("PINS ")]
    assert line, f"pins: no PINS line:\n{out[-2000:]}"
    return json.loads(line[-1][5:])


class Pins:
    """The FN6a kernel's addresses the island and the unhook depend on (A1)."""

    def __init__(self, env=None):
        env = kernel_env() if env is None else dict(env)
        p = _pins(tuple(sorted(env.items())))
        s = p["syms"]
        self.env = env
        self.ep_rx_cb, self.ep_rearm = s["EP_RX_CB"], s["EP_REARM"]
        self.ep0_n = s["EP0_END"] - L.EP0_PM          # the endpoint's own text (EP0_END is its last label)
        self.n_code2 = p["n_code2"]
        self.unhook_pm = L.EP0_PM + self.ep0_n
        assert s["EP0_ENTRY"] == L.EP0_PM and s["CUSTOM_AMP_ENTRY"] == KENTRY
        assert p["autolat"] and p["fixb"], "not FULLNAM5's endpoint (fix B): FN6a's Full mode is FULLNAM5's"
        if "UNHOOK" in s:                             # C1's kernel: the unhook follows EP0's text
            assert s["UNHOOK"] == self.unhook_pm, (hex(s["UNHOOK"]), hex(self.unhook_pm))
        else:
            assert p["n_ep0"] == self.ep0_n, "EP0's section is more than the endpoint's text"
        assert L.EP0_PM < self.ep_rx_cb < self.ep_rearm < self.unhook_pm, "the unhook would overlap the hook"
        assert self.ep0_n % 2 == 0, "UNHOOK_PM must start an instruction pair (EP0_N odd)"
        # the drain state Q_SNAP..Q_SVL (E + 43..46) is free in this kernel's endpoint: every E-word offset its text
        # names (EK_*, EL_*: 32..42) and every literal E_BASE + n is below 43; no equ names E + 43..47
        self.e_max = p["e_max"]
        # K1: the H4 data words lie above FULLNAM's stage.3 (DSP 1's per-call scratch in the H4 free tail); K4: FN SAVE
        self.stage3, self.save = tuple(p["stage3"]), tuple(p["save"])
        assert self.stage3[1] <= H4D and L.H4_TAIL[0] <= self.stage3[0], [hex(x) for x in self.stage3]
        assert self.save[0] == SCR and SCR + CHAIN_SLOT <= self.save[1], "the chain copy does not fit FN SAVE"
        # (under NAM_FN6A the kernel source carries this module's own Q_* equs, merged by compose(): those only)
        assert p["e_max"] < Q_SNAP - L.E_BASE and set(p["e_abs"]) <= ({"Q_SNAP", "Q_CNT", "Q_SVI", "Q_SVL"} if
                                                                     p["fn6a"] else set()), (p["e_max"], p["e_abs"])
        assert self.n_code2 <= KCODE2_MAX_FN6A, f"KCODE2 {self.n_code2} reaches the sentinel {SENT:#x}"
        assert L.nw3(L.KCODE2_PM + self.n_code2 + (self.n_code2 & 1)) <= SENT
        assert [f"HV{k}" for k in range(HV_USED)] == [h for h in p["hv"] if int(h[2:]) < HV_USED]


@functools.lru_cache(maxsize=None)
def pins():
    return Pins()


# ------------------------------------------------------------------ the island
def _equ(d):
    return "".join(f".equ {k}, {v:#x}\n" for k, v in d.items())


def island_equs(k_f, k_l, scr=SCR):
    cp_first = scr + 5
    return dict(DMAC0=L.DMAC0, CPEP0=L.CPEP0, DFLSH=L.DFLSH, DEN_CHEN=L.DEN | L.CHEN,
                ISL_BUSYM=BUSYM, ROLE=L.ROLE, TX_FREE=tl.TX_FREE, BLOCK_CTR=L.BLOCK_CTR,
                KENTRY=KENTRY, FULL_TAG=FULL_TAG, LIM_HI=LIM_TAG >> 8, P_LIM=P_LIM, K_F=k_f, K_L=k_l, SW=SW,
                QMASK=QMASK, POLL_MAX=POLL_MAX, CP_FIRST=cp_first & 0x7FFFF, CP0=TCB0_LAST & 0x7FFFF, SENT=SENT,
                **{f"I_{n}": a for n, a in DADDR.items()})


def island_boot(k_f, scr=SCR):
    """The island's span data words at boot (A5): MODE = K_F (image F is the power-on content), TCB0 = {CP scr + 5,
    EM 1, EI k_f (the island rewrites it), IC 6 x NT_MAX (K4: the copy is the same size for every chain), IM 1,
    II scr}."""
    b = dict(MODE=k_f, TCB0_CP=(scr + 5) & 0x7FFFF, TCB0_EM=1, TCB0_EI=k_f, TCB0_IC=CHAIN_SLOT, TCB0_IM=1,
             TCB0_II=scr)
    return [b.get(n, 0) for n in DATA]


def island_code(invalidate=True, full_priority=True, debug=True):
    """HV0..HV5 and the island, from PATCH_PM (no .section line). debug: True (FN6a's island) adds the three
    diagnostics: an unknown tag counts +0x10000 in NSIL (a silent call +1) and records its I0 in UI0; every swap's
    poll records the count left in PL. False (a release island) drops them: an unknown tag then counts +1 in NSIL,
    with the silent calls. The other two flags are False only for the simulation's control runs: invalidate=False drops the
    SW write into SENT at the swap's start (the stale-sentinel hole); full_priority=False puts back the gate's quiet
    test for every kind (a Full call waits for a live Lite forever)."""
    unk = "isl_unk" if debug else "isl_sil"
    unk_c = "an unknown tag: never a kernel, never a swap" + ("; counted apart (debug)" if debug else
                                                               "; counted with the silent calls")
    unk_code = ("// ---- an unknown tag (debug): NSIL + 0x10000, its instance recorded (the host reads DM(P_LIM, UI0))\n"
                "isl_unk:\n"
                "    DM(I_UI0) = I0;\n"
                "    R0 = 0x10000;\n"
                "    JUMP isl_cn;\n") if debug else ""
    pl = "    DM(I_PL) = R2;                      // (debug) the poll's count left: 0 = timed out (a store: AZ kept)\n" \
        if debug else ""
    quiet = """    R2 = QMASK;
    R2 = R1 AND R2;                     // K2: the threshold from the kind: K_F AND QMASK = 0 (Full never waits),
    COMPU(R0, R2);                      //   K_L AND QMASK = N_QUIET + 1 (Lite waits N_QUIET blocks). Unsigned: no
    IF LT JUMP isl_sil;                 //   2^31-block hole (kind_codes() lays K_F / K_L out for the mask)
""" if full_priority else f"""    R2 = {N_QUIET:#x};
    COMPU(R0, R2);
    IF LE JUMP isl_sil;
"""
    inv = "    DM(SENT) = R0;                      // the sentinel invalid until this chain's last word lands (A3)\n" \
        if invalidate else ""
    return "".join(f"HV{k}: RTS;\n" for k in range(HV_USED)) + """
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
    IF NE JUMP """ + unk + """;                 // """ + unk_c + """
isl_k:                                  // R1 = the call's kind (the DDR2 address of its image's chain)
    R0 = DM(I_MODE);
    COMP(R0, R1);
    IF NE JUMP isl_for;
    R0 = DM(BLOCK_CTR);                 // the resident kind: seen now, into its kernel with stock's registers
    DM(I_SEEN) = R0;
    R0 = DM(I_SV0);
    R1 = DM(I_SV1);
    R2 = DM(I_SV2);
    JUMP KENTRY;
// ---- a foreign call. A Lite call waits until the resident kind has been quiet for N_QUIET blocks; a Full call
//      never waits (K2: Full priority; else a Full + Lite preset after a Lite preset keeps Full silent for ever)
isl_for:                                // (K6) R0 = MODE, R1 = the call's kind; SV0..SV2 saved
    R0 = DM(BLOCK_CTR);
    R2 = DM(I_SEEN);
    R0 = R0 - R2;
""" + quiet + """    R0 = DM(DMAC0);                     // channel 0 busy (never after the kernels' returns): try again next call
    R2 = ISL_BUSYM;
    R0 = R0 AND R2;
    IF NE JUMP isl_sil;
    R0 = DM(ROLE);
    R2 = DM(TX_FREE);                   // DSP 1 (ROLE 1) with its link TX not idle (1): SEND_BUF may be in flight
    R2 = R0 - R2;
    IF GT JUMP isl_sil;
    R2 = DM(I_MODE);                    // DSP 0 leaving F (ROLE 0 + MODE K_F): the drain and unhook first
    R0 = R0 + R2;
    R2 = K_F;
    COMP(R0, R2);
    IF NE JUMP isl_go;
    CALL UNHOOK;                        // EP0's spare: resident whenever MODE = F on DSP 0. R0 = 0: go
    R0 = PASS R0;
    IF NE JUMP isl_sil;
// ---- the swap: one chain from TCB0 (it brings the image's chain into the last run's words), bounded wait, flush
isl_go:                                 // (K6) R1 = the target kind; channel 0 idle; DSP 0 unhooked
    R0 = SW;
    DM(I_MODE) = R0;                    // neither kernel is whole from here until the flush
""" + inv + """    DM(I_TCB0_EI) = R1;                 // the target image's chain table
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
    R0 = FEXT R0 BY 20:5;               // DMAS (20), CHS (21), 22, 23, EXTS (24): any up = the chain still loading
                                        // or running (FEXT sets SZ only: AZ is R2's). Not DMAS alone: on the unit
                                        // (P3b, 2026-12-07) DMAC0 read 0x1200005 (CHS | EXTS, DMAS clear) while the
                                        // first TCB loaded, so a DMAS-only poll ended at once and cut the chain
    IF NOT SZ JUMP isl_pl;
isl_off:
""" + pl + """    R0 = 0;
    DM(DMAC0) = R0;
    IF EQ JUMP isl_sil;                 // R2 reached 0: timed out. MODE stays SW, every call silent, the next
                                        // foreign call retries (the quiet test passes: SEEN is not updated in SW)
    R0 = DM(SENT);                      // A3: idle is not done. The chain's last word = the target's kind code?
    COMP(R0, R1);
    IF NE JUMP isl_sil;                 // no: MODE stays SW, silent; the next foreign call retries
    R0 = MODE2;                         // stock's flush, verbatim (KCODE2): the cache off around it
    BIT SET MODE2 0x10;
    NOP;
    FLUSH CACHE;
    MODE2 = R0;
    DM(I_MODE) = R1;
    R0 = DM(BLOCK_CTR);
    DM(I_SEEN) = R0;
// ---- silence: 16 zeros through I2, counted (+ 1 a silent call; release: an unknown tag's too)
isl_sil:                                // (K6) SV0..SV2 saved, I2 stock's output; R0..R2 free
    R0 = 1;
isl_cn:                                 // (K6) as isl_sil with R0 = the count to add to NSIL
    R2 = DM(I_NSIL);
    R2 = R2 + R0;
    DM(I_NSIL) = R2;
    L2 = 0;
    R0 = 0;
    LCNTR = 16, DO isl_zl UNTIL LCE;
isl_zl: DM(I2, 1) = R0;
    R0 = DM(I_SV0);
    R1 = DM(I_SV1);
    R2 = DM(I_SV2);
    RTS;
""" + unk_code + """ISL_END:
"""


def check_kinds(k_f, k_l):
    """The kind codes (B4's chain table addresses): distinct, not 0 / SW, apart for the ROLE + MODE test, a whole
    CHAIN_SLOT apart (TCB0 copies CHAIN_SLOT words), and K2's mask: K_F AND QMASK = 0, K_L AND QMASK = QMASK."""
    assert len({k_f, k_l, SW, 0, k_f - 1}) == 5 and k_l != k_f - 1, "kind codes: distinct, not 0 / SW (ROLE + MODE)"
    assert abs(k_l - k_f) >= CHAIN_SLOT, "the chain tables overlap (TCB0 copies CHAIN_SLOT words)"
    assert k_f & QMASK == 0 and k_l & QMASK == QMASK, \
        f"K2: K_F {k_f:#x} / K_L {k_l:#x} not laid out for QMASK {QMASK:#x} (use kind_codes())"
    return True


def kind_codes(after):
    """B4: K_F / K_L for chain tables placed from DDR2 word `after` on: K_F the first word >= after with K_F AND QMASK
    = 0 (aligned to the mask's next power of two), K_L the first word >= K_F + CHAIN_SLOT with K_L AND QMASK = QMASK.
    The words between belong to no chain (TCB0's copy of chain F reads them as dead TCB words)."""
    al = 1 << QMASK.bit_length()
    k_f = -(-after // al) * al
    k_l = k_f + CHAIN_SLOT
    while k_l & QMASK != QMASK:
        k_l += 1
    check_kinds(k_f, k_l)
    return k_f, k_l


def chain_words(runs, scr=SCR):
    """B4: one chain table's CHAIN_SLOT DDR2 words for TCB0's copy: TCB j = [CP, EM 1, EI src, IC n, IM 1, II dst] at
    scr + 6 j (CP: the next TCB's last word, 0 for the last), zero-padded. runs: [(name, dst, n, src)] in order."""
    assert 1 <= len(runs) <= NT_MAX
    w = []
    for j, (_, dst, n, src) in enumerate(runs):
        cp = (scr + 6 * (j + 1) + 5) & 0x7FFFF if j + 1 < len(runs) else 0
        w += [cp, 1, src, n, 1, dst]
    return w + [0] * (CHAIN_SLOT - len(w))


def island_src(k_f, k_l, scr=SCR, nt=NT, invalidate=True, full_priority=True, debug=DEBUG):
    """The island standalone: its equs, its span boot data (a dm section) and its code (pm PATCH_PM). k_f / k_l: the
    DDR2 addresses of the two chain tables (the kind codes, B4: kind_codes()); scr: the chain's copy (fixed); nt:
    the chains' TCB count (<= NT_MAX; TCB0 copies CHAIN_SLOT words whatever it is)."""
    if full_priority:
        check_kinds(k_f, k_l)
    else:
        assert len({k_f, k_l, SW, 0, k_f - 1}) == 5 and k_l != k_f - 1
    assert scr == SCR and 1 <= nt <= NT_MAX, "the chain geometry: copy at SCR, at most NT_MAX TCBs"
    data = f".section dm {SPAN[1] - D:#x}\n" + "".join(
        f"    .word {v:#x}    // {n}\n" for n, v in zip(DATA, island_boot(k_f, scr)))
    return _equ(island_equs(k_f, k_l, scr)) + data + f".section pm {L.PATCH_PM:#x}\n" + \
        island_code(invalidate, full_priority, debug)


# ------------------------------------------------------------------ the unhook (the gate's text, FN5's pins)
def unhook_equs(p=None, with_pins=True):
    """The unhook's equs. with_pins=False: without EP_RX_CB / EP_REARM (inside the kernel's assembly they are EP0's
    own labels), and without calling pins()."""
    d = dict(LP0_REARM_PTR=tl.LP0_REARM_PTR, LP0_CB_PTR=tl.LP0_CB_PTR, STOCK_CB=tl.STOCK_CB,
             STOCK_REARM=tl.STOCK_REARM, FWD_TX_PTR=L.FWD_TX_PTR,
             CH46=16 * L.CH_MARK, E_RX3_W=L.E_BASE + L.E_RX3, Q_SNAP=Q_SNAP, Q_CNT=Q_CNT, Q_SVI=Q_SVI, Q_SVL=Q_SVL,
             M_QUIET=M_QUIET, IRPTEN=0x1000)
    if with_pins:
        p = p or pins()
        d.update(EP_RX_CB=p.ep_rx_cb, EP_REARM=p.ep_rearm)
    return d


UNHOOK_CODE = """
UNHOOK:
    R0 = DM(LP0_REARM_PTR);
    R2 = STOCK_REARM;
    COMP(R0, R2);
    IF NE JUMP uh_ours;
    R0 = DM(LP0_CB_PTR);
    R2 = STOCK_CB;
    COMP(R0, R2);
    IF NE JUMP uh_ref;                  // re-arm stock, callback not: neither state -> refuse
    R0 = 0;
    RTS;
uh_ours:
    R2 = EP_REARM;
    COMP(R0, R2);
    IF NE JUMP uh_ref;
    R0 = DM(LP0_CB_PTR);
    R2 = EP_RX_CB;
    COMP(R0, R2);
    IF NE JUMP uh_ref;
    R0 = DM(FWD_TX_PTR);                // drain: channel 46 word 0 of this block's TX payload = 0 (no MARKER)
    R0 = PASS R0;
    IF EQ JUMP uh_q;
    R2 = CH46;
    R0 = R0 + R2;
    DM(Q_SVI) = I4;
    DM(Q_SVL) = L4;
    L4 = 0;                             // (stock's L4 is not known here: no wrap)
    I4 = R0;
    R0 = 0;
    DM(0, I4) = R0;
    I4 = DM(Q_SVI);
    L4 = DM(Q_SVL);
uh_q:
    R0 = DM(E_RX3_W);                   // ep_rx_cb's type-3 count: unchanged since the last unhook-path call?
    R2 = DM(Q_SNAP);
    COMP(R0, R2);
    DM(Q_SNAP) = R0;
    IF NE JUMP uh_rst;
    R0 = DM(Q_CNT);
    R0 = R0 + 1;
    DM(Q_CNT) = R0;
    R2 = M_QUIET;
    COMP(R0, R2);
    IF LT JUMP uh_wait;
    R2 = MODE1;                         // the unhook, interrupts off (stock's re-arm rewrites 0xC7495, so both)
    BIT CLR MODE1 IRPTEN;
    NOP;
    R0 = STOCK_CB;
    DM(LP0_CB_PTR) = R0;
    R0 = STOCK_REARM;
    DM(LP0_REARM_PTR) = R0;
    MODE1 = R2;
uh_rst:
    R0 = 0;
    DM(Q_CNT) = R0;
uh_wait:
    R0 = DM(LP0_CB_PTR);                // 0 only if the callback is stock now (just unhooked)
    R2 = STOCK_CB;
    R0 = R0 - R2;
    RTS;
uh_ref:
    R0 = 1;
    RTS;
UNHOOK_END:
"""


def unhook_src(p=None):
    p = p or pins()
    return _equ(unhook_equs(p)) + f".section pm {p.unhook_pm:#x}\n" + UNHOOK_CODE


# ------------------------------------------------------------------ assembly, room (A2, A4)
def assemble(k_f, k_l, scr=SCR, nt=NT, p=None, invalidate=True, full_priority=True, debug=DEBUG):
    """-> (island instructions incl. HV0..HV5, unhook instructions, syms, sections). Asserts the placement."""
    p = p or pins()
    secs, syms = sasm.assemble(island_src(k_f, k_l, scr, nt, invalidate, full_priority, debug) + unhook_src(p), "fn6a_island.asm")
    pm = {s.addr: s for s in secs if s.kind == "pm"}
    n_isl, n_uh = len(pm[L.PATCH_PM].words), len(pm[p.unhook_pm].words)
    assert syms["ISLAND"] == ISL_PM and all(syms[f"HV{k}"] == L.PATCH_PM + k for k in range(HV_USED))
    assert n_isl + (n_isl & 1) <= code_room(), f"island {n_isl} > room {code_room()}"
    assert L.nw0(L.PATCH_PM + n_isl + (n_isl & 1)) <= SPAN[1] - D, "the island overlaps its data"
    assert syms["UNHOOK"] == p.unhook_pm
    # A2: EP0's spare holds the unhook (padded to a pair), inside EP0's normal words
    assert p.ep0_n + n_uh + (n_uh & 1) <= L.EP0_MAX, f"unhook {n_uh} > EP0 spare {L.EP0_MAX - p.ep0_n}"
    assert L.nw3(p.unhook_pm) + (n_uh + (n_uh & 1)) * 3 // 2 <= L.EP0_NW_END
    return n_isl, n_uh, syms, secs


def code_room():
    """Instructions the span holds for HV0..HV5 + the island, below the data (pairs of 3 normal words)."""
    return (SPAN[1] - SPAN[0] - D) // 3 * 2


def parts(debug=DEBUG):
    """The island's parts, (name, first label, end label)."""
    return (("entry, classify, own kind", "ISLAND", "isl_for"),
            ("foreign: quiet (K2), ch 0 busy, TX_FREE, unhook call", "isl_for", "isl_go"),
            ("swap: MODE SW + SENT SW, TCB0, start, poll" + (", PL" if debug else "") +
             ", off, sentinel, flush, MODE / SEEN", "isl_go", "isl_sil"),
            ("silence", "isl_sil", "isl_unk" if debug else "ISL_END")) + \
        ((("unknown tag (debug; after the RTS, nothing falls into it): UI0, NSIL + 0x10000", "isl_unk", "ISL_END"),)
         if debug else ())


PARTS = parts()


def room_table(k_f, k_l, p=None, debug=DEBUG):
    """A4 + FN6b K1 / K2 + the debug / release split: the island's parts and the claimants (counts measured from assemblies of this module's
    variants). debug: the debug island (FN6a's) or the release island (FN6b's base)."""
    n_isl, n_uh, syms, _ = assemble(k_f, k_l, p=p, debug=debug)
    n_noinv = assemble(k_f, k_l, p=p, invalidate=False, debug=debug)[0]
    n_noprio = assemble(k_f, k_l, p=p, full_priority=False, debug=debug)[0]
    n_rel = assemble(k_f, k_l, p=p, debug=False)[0]
    prt = [(name, syms[b.upper()] - syms[a.upper()]) for name, a, b in parts(debug)]
    assert sum(n for _, n in prt) + HV_USED == n_isl
    room = code_room()
    claim = [("completion check: R0 = DM(SENT); COMP; IF NE JUMP", 3, "required (A3)"),
             ("sentinel invalidate: DM(SENT) = R0 at the swap's start", n_isl - n_noinv, "required (A3, stale case)"),
             ("Full priority: threshold = kind AND QMASK", n_isl - n_noprio, "required (FN6b K2)"),
             ("DMAC0 busy pre-check", 4, "kept (K1: idle-at-return not shown)"),
             ("NSW swap count", -3, "cut (A4; -1 span data word)"),
             ("SEEN, SV0..SV2, NSIL to the H4 tail", 0, f"K1: span data 12 -> {D} words, room 98 -> {room}")]
    if debug:
        claim += [("unknown tag apart (isl_unk: UI0 = I0, NSIL + 0x10000)", 3, "debug only"),
                  ("poll count left (DM(I_PL) = R2 at isl_off)", 1, "debug only"),
                  ("debug total", n_isl - n_rel, "removed by debug=False")]
    else:
        claim += [("unknown-tag count", -2, "folded into NSIL (release, K1)")]
    need = 11                                       # FN6b's rest: +12 less K2's +1 (in FN6a)
    return dict(debug=debug, n_isl=n_isl, n_uh=n_uh, room=room, spare=room - n_isl, parts=prt, claimants=claim,
                data_words=D, uh_room=L.EP0_MAX - (p or pins()).ep0_n, fn6b_need=need, fn6b_short=n_isl + need - room,
                room_release_kernel=room + HV_USED)  # (C1 release kernel: HV0..HV5 free)


# ------------------------------------------------------------------ A3: the sentinel in the images and chains
def apply_sentinel(img_f, img_l, k_f, k_l):
    """B1 / B3: the images with the sentinel word (image F: K_F, image L: K_L). Both inputs must hold 0 there (no
    kernel content). Returns new dicts."""
    assert img_f.get(SENT) == 0 and img_l.get(SENT) == 0, "the sentinel word holds kernel content"
    f, l2 = dict(img_f), dict(img_l)
    f[SENT], l2[SENT] = k_f, k_l
    return f, l2


def place_unhook(img_f, uncovered, k_f, k_l, p=None):
    """B3: image F with the unhook's words at UNHOOK_PM (EP0's spare). `uncovered`: the R1 words no Entry 2 boot block
    writes (the unhook may only go there). Returns (new dict, (first nw, end nw))."""
    p = p or pins()
    w0, words = unhook_words(k_f, k_l, p)
    unc = set(uncovered)
    f = dict(img_f)
    for k, v in enumerate(words):
        assert w0 + k in unc, f"the unhook at {w0 + k:#x} would overwrite a boot word"
        f[w0 + k] = v
    return f, (w0, w0 + len(words))


def sentinel(kind_code):
    """K5: a chain's completion sentinel, (address, value). The address is SENT for every chain: the island's check
    reads one word (3 instructions; a per-kind address would cost more island room). The value is the chain's own
    kind code, so the check is COMP(SENT, R1 = the target). F and L end in R2', whose last word is SENT. A chain
    that does not end there (FN6b's grow chain) appends sentinel_run() as its last TCB (NT <= NT_MAX allows it)."""
    return SENT, kind_code


def sentinel_run(src):
    """K5: the 1-word run (name, dst, n, src) that writes the sentinel: `src` = the DDR2 word holding the kind code."""
    return ("SENT", SENT, 1, src)


def check_chain(name, rr, k, img, scratch="last"):
    """G2 / B4: one chain's asserts (A3, K4, K5). rr: [(name, dst, n, src)] in chain order; k: its kind code; img:
    {normal word: value} the chain writes (at least SENT); scratch: "last" (the TCB copy lands inside the last run,
    which overwrites it: chains F and L) or "save" (the copy lands in FN SAVE's per-call words and no run writes it:
    FN6b's grow chain, K4)."""
    assert 1 <= len(rr) <= NT_MAX, f"chain {name}: {len(rr)} TCBs (NT_MAX {NT_MAX})"
    lname, dst, n, _ = rr[-1]
    assert dst + n - 1 == SENT, f"chain {name}: its last word is {dst + n - 1:#x}, not SENT {SENT:#x} (sentinel_run())"
    assert img[SENT] == k, f"chain {name}: writes {img[SENT]:#x} at SENT, not its kind {k:#x}"
    cp = (SCR, SCR + CHAIN_SLOT)
    hit = lambda d, m, lo, hi: d < hi and lo < d + m                                    # noqa: E731
    if scratch == "last":
        assert dst <= cp[0] and cp[1] <= dst + n, f"chain {name}: its copy is not inside its last run {lname}"
        assert not any(hit(d, m, *cp) for _, d, m, _ in rr[:-1]), f"chain {name}: an earlier run writes the copy"
    else:
        assert scratch == "save" and pins().save[0] <= cp[0] and cp[1] <= pins().save[1]
        assert not any(hit(d, m, *cp) for _, d, m, _ in rr), f"chain {name}: a run writes the copy in FN SAVE"
    assert not any(hit(d, m, SENT, SENT + 1) for _, d, m, _ in rr[:-1]), f"chain {name}: an earlier run writes SENT"
    for lo, hi in (SPAN, H4D_RANGE):
        assert not any(hit(d, m, lo, hi) for _, d, m, _ in rr), f"chain {name}: a run writes the island's words"
    return True


def check_chains(runs, k_f, k_l, img_f, img_l, lite_free_r2=None, lite_free_h4=None):
    """G2 / B4: the build asserts of A3 for chains F and L. runs: {"F": [(name, dst, n, src)], "L": [...]} in chain
    order (relink's blob0_layout format); img_f / img_l: the images with the sentinel applied; lite_free_r2 /
    lite_free_h4: image L's layout R2 / H4 windows left free ([lo, hi): nam_floor's Regions.free["R2"] / ["H4"]), so
    no Lite item (image or runtime-only) lies on SENT or on the island's H4 data words."""
    check_kinds(k_f, k_l)                       # sentinel(F) != sentinel(L), neither 0 / SW, K2's layout
    check_chain("F", runs["F"], k_f, img_f)
    check_chain("L", runs["L"], k_l, img_l)
    for kind in "FL":
        assert runs[kind][-1][1:3] == (R2P[0], R2P[1] - R2P[0]), f"chain {kind}: the last run is not R2' {R2P}"
    if lite_free_r2 is not None:
        assert lite_free_r2[0] <= SENT < lite_free_r2[1], f"a Lite item may lie on SENT: free R2 {lite_free_r2}"
    if lite_free_h4 is not None:
        assert lite_free_h4[0] <= H4D_RANGE[0] and H4D_RANGE[1] <= lite_free_h4[1], \
            f"a Lite item may lie on the island's H4 data {H4D_RANGE}: free H4 {lite_free_h4}"
    return True


def check_no_pedal(kernel_src=None, env=None):
    """The Full kernel's build never contains NAM Pedal. Its tag (PED_TAG = LIM_TAG | 0xFE) has LIM_TAG's high 24
    bits, so the island runs a pedal block as the Lite kind; telling it apart would cost the island instructions it
    does not have (100 of 100 in debug). The pedal's code is in image L only (the Lite image of a DSP with no Full:
    build_floor2.FN_IMAGE_L_FLAGS, built in the images steps' own stages); F0L has none. So the Full kernel's build
    (compose(), boot_spec()) refuses NAM_PEDAL=1 in its environment, and a kernel source that defines PED_TAG.
    This is about what the build contains, not about which blocks are called: PRE refuses the pedal model beside a
    Full when the block is added (fullnam_cost.lite_kind), but a preset load does not pass PRE, and F0L runs a pedal
    block it is given as a Lite (note N5 in this file's docstring: silent on a pedal capture, a NAM A2 Lite on an amp
    capture)."""
    env = os.environ if env is None else env
    assert env.get("NAM_PEDAL") != "1", \
        "the Full kernel's build: NAM_PEDAL=1 is refused (the pedal is image L's: build_floor2.FN_IMAGE_L_FLAGS)"
    if kernel_src is not None:
        assert not re.search(r"^\s*\.equ\s+PED_TAG\b", kernel_src, re.M | re.I), \
            "the Full kernel's source has the pedal"
    return True


# ------------------------------------------------------------------ A5: the boot data, as Entry 2 blocks
def island_words(k_f, k_l, p=None, debug=DEBUG):
    """(first normal word, words): the island's code packed as INIT_L48 packs it (padded to a pair)."""
    sec = [s for s in assemble(k_f, k_l, p=p, debug=debug)[3] if s.kind == "pm" and s.addr == L.PATCH_PM][0]
    return L.PATCH_NW, L.pack48(list(sec.words) + [0] * (len(sec.words) & 1))


def unhook_words(k_f, k_l, p=None):
    p = p or pins()
    sec = [s for s in assemble(k_f, k_l, p=p)[3] if s.kind == "pm" and s.addr == p.unhook_pm][0]
    return L.nw3(p.unhook_pm), L.pack48(list(sec.words) + [0] * (len(sec.words) & 1))


def boot_spec(k_f, k_l, p=None, debug=DEBUG):
    """A5: what Entry 2 must carry for the island (C1 / C2 / B3 / G2), as (block, address, payload, note)."""
    import stage_kernel as sk
    p = p or pins()
    check_no_pedal()
    n_isl, n_uh, syms, secs = assemble(k_f, k_l, p=p, debug=debug)
    pm = {s.addr: list(s.words) for s in secs if s.kind == "pm"}
    return [
        ("INIT_L48", L.PATCH_PM, pm[L.PATCH_PM], f"replaces FN5's PATCH block (8 RTS): HV0..HV5 + the island, "
         f"{n_isl} instructions (+{n_isl & 1} pad)"),
        ("INIT_L32", SPAN[1] - D, island_boot(k_f), f"the island's span data {', '.join(DATA)}, AFTER stock's "
         f"ZERO_LDATA over it (FN5: 0x96753 x 29478). SEEN / SV0..SV2 / NSIL at {H4D:#x}..: no block (K1)"),
        ("INIT_L32", SENT, [k_f], "the sentinel = K_F, AFTER the ZERO_LDATA block that covers SENT (FN5: "
         "0xE41DE x 12476), so the power-on word is K_F and image F = the power-on words"),
        ("INIT_L48", p.unhook_pm, pm[p.unhook_pm], f"the unhook, {n_uh} instructions: EP0's text + the unhook as "
         f"one block ({p.ep0_n} + {n_uh}), or this second block"),
        ("RECORD", sk.HOOK_REC + 5, [ISL_PM], "stage_kernel's record word 5 (the entry) = ISLAND, not KCODE_PM"),
    ]


# ------------------------------------------------------------------ K6 / K8: the entry contracts, the json fields
ENTRIES = {
    "ISLAND": "every NAM call (the registry entry): stock's registers (I0 instance DM, I1 in, I2 out, I3 the call-list "
              "entry), stock's return on the PC stack",
    "ISL_FOR": "JUMP (never CALL: the PC stack holds stock's return, one level is left for CALL UNHOOK). Needs: "
               "R1 = the call's kind (K_F / K_L), stock's R0..R2 in SV0..SV2, I2 = stock's output. R0 and R2 are "
               "overwritten (no value needed); I0, I1, I3 and L0 are not used from here on. Keeps R1. A Lite call "
               "waits N_QUIET blocks after SEEN, a Full call never (K2)",
    "ISL_GO": "JUMP. R1 = the target kind (the DDR2 address of its chain table, CHAIN_SLOT words), SV0..SV2 saved, "
              "channel 0 idle (DMAC0 AND BUSYM = 0), DSP 0 with both LP0 pointers stock, DSP 1 with TX_FREE "
              "not busy, I2 = stock's output. Writes MODE = SW and SENT = SW, runs the chain (debug: PL = the poll's "
              "count left), checks SENT = R1, flushes, MODE = R1, SEEN = BLOCK_CTR; returns silence to stock in every "
              "case",
    "ISL_SIL": "JUMP. SV0..SV2 saved, I2 = stock's output; NSIL + 1, 16 zeros through I2, R0..R2 restored, RTS",
    "ISL_CN": "as ISL_SIL with R0 = the count to add to NSIL",
    "ISL_UNK": "(debug island only) JUMP. I0 = the instance whose tag is unknown, SV0..SV2 saved, I2 = stock's output; "
               "UI0 = I0, NSIL + 0x10000, then as ISL_SIL",
    "UNHOOK": "CALL, DSP 0 only, whenever image F's R1 (EP0) is resident, whoever set MODE = K_F (K8: it reads no "
              "island word; its state is the E words Q_SNAP..Q_SVL, which image F zeroes). R1 kept. R0 = 0: both LP0 "
              "pointers stock (go). R0 != 0: not yet; test NE only (1 = refused, a mixed pointer state; while "
              "draining it is LP0_CB_PTR - STOCK_CB). Uses R0, R2; I4 / L4 saved in Q_SVI / Q_SVL; MODE1 restored. "
              "The drain's quiet test counts good-checksum type-3 frames only (E_RX3; accepted)",
}


def entries(k_f, k_l, p=None, debug=DEBUG):
    """K6: {label: (PM address, contract)} of the island's re-entry points and the unhook."""
    syms = assemble(k_f, k_l, p=p, debug=debug)[2]
    return {n: (syms[n], c) for n, c in ENTRIES.items() if n in syms}


def json_fields(k_f, k_l, p=None, debug=DEBUG):
    """G1 / H1: the FN6a fields of the build json this module owns."""
    p = p or pins()
    n_isl, n_uh, syms, _ = assemble(k_f, k_l, p=p, debug=debug)
    return {"DEBUG": debug,
            "NSIL": ("low 16 bits: silent calls, high 16: unknown tags (UI0: the last one's I0)" if debug else
                     "silent calls and unknown tags, one count"),
            "PL": "the last swap's poll count left (0: timed out; POLL_MAX - PL: reads used)" if debug else None,"ISLAND_PM": f"{ISL_PM:#x}", "ISLAND_N": n_isl, "UNHOOK_PM": f"{p.unhook_pm:#x}", "UNHOOK_N": n_uh,
            "EP0_N": p.ep0_n, "ep_rx_cb": f"{p.ep_rx_cb:#x}", "ep_rearm": f"{p.ep_rearm:#x}",
            "K_F": f"{k_f:#x}", "K_L": f"{k_l:#x}", "SW": SW, "SENT": f"{SENT:#x}", "QMASK": QMASK,
            "N_QUIET": N_QUIET, "M_QUIET": M_QUIET, "POLL_MAX": POLL_MAX, "NT_MAX": NT_MAX, "CHAIN_SLOT": CHAIN_SLOT,
            "SCR": f"{SCR:#x}", "FULL_TAG": f"{FULL_TAG:#x}", "LIM_TAG": f"{LIM_TAG:#x}", "P_LIM": P_LIM,
            "DATA": {n: f"{a:#x}" for n, a in DADDR.items()},
            "Q": {"Q_SNAP": f"{Q_SNAP:#x}", "Q_CNT": f"{Q_CNT:#x}", "Q_SVI": f"{Q_SVI:#x}", "Q_SVL": f"{Q_SVL:#x}"},
            "ENTRIES": {n: {"pm": f"{a:#x}", "contract": c} for n, (a, c) in entries(k_f, k_l, p).items()}}


def merge_equs(kernel_src, mine):
    """C1: the .equ lines of `mine` ({name: value}) that the kernel source lacks; a name both define must agree."""
    have = {m[0].upper(): int(m[1], 0) for m in re.findall(r"^\.equ (\w+),\s*(\w+)", kernel_src, re.M)}
    out = ""
    for k, v in mine.items():
        if k.upper() in have:
            assert have[k.upper()] == v, f"{k}: the kernel has {have[k.upper()]:#x}, the island {v:#x}"
        else:
            out += f".equ {k}, {v:#x}\n"
    return out


def compose(kernel_src, k_f, k_l, debug=DEBUG):
    """C1's composition, as a reference (C1 owns the real one): the FN5 kernel source with the PATCH section's
    vectors replaced by the island and its data, and the unhook right after EP0's text (EP0_END:), so UNHOOK =
    EP0_PM + EP0_N by construction. Pins-free (no pins() call): a kernel module may call it at import."""
    vec = f"\n.section pm {L.PATCH_PM:#x}\n// the hook vectors (hot-load): RTS each at boot; a patch replaces them\n" + \
        "".join(f"HV{k}: RTS;\n" for k in range(L.HV_N))
    assert kernel_src.count(vec) == 1, "the kernel's PATCH section is not the 8 vectors"
    assert kernel_src.count("EP0_END:\n") == 1
    uq = unhook_equs(with_pins=False)
    for k in ("EP_RX_CB", "EP_REARM"):                # in one assembly they are EP0's own labels, not .equs
        assert re.search(rf"^\s*{k}:", kernel_src, re.M | re.I), f"the kernel has no label {k}"
    eq = merge_equs(kernel_src, dict(island_equs(k_f, k_l), **uq))
    data = f".section dm {SPAN[1] - D:#x}\n" + "".join(f"    .word {v:#x}\n" for v in island_boot(k_f))
    check_no_pedal(kernel_src)
    src = kernel_src.replace(vec, f"\n.section pm {L.PATCH_PM:#x}\n// FN6a: the island\n" + island_code(debug=debug))
    src = src.replace("EP0_END:\n", "EP0_END:\n// FN6a: the unhook (EP0's spare)\n" + UNHOOK_CODE)
    return eq + src + "\n// FN6a: the island's data\n" + data


def report(k_f=None, k_l=None):
    if k_f is None:
        k_f, k_l = kind_codes(0x29BF91)        # (after the gate's Lite tables, for the report only; B4's are real)
    p = pins()
    _, _, syms, _ = assemble(k_f, k_l, p=p)
    lines = [f"pins (A1, kernel env {p.env}): EP_RX_CB "
             f"{p.ep_rx_cb:#x}, EP_REARM {p.ep_rearm:#x}, EP0_N {p.ep0_n} -> UNHOOK_PM {p.unhook_pm:#x}; KCODE2 "
             f"{p.n_code2} (max {KCODE2_MAX_FN6A} with the sentinel); the endpoint's highest E word {p.e_max} < Q_SNAP's "
             f"{Q_SNAP - L.E_BASE}"]
    for debug in (True, False):
        rt = room_table(k_f, k_l, p, debug=debug)
        lines += [f"{'DEBUG' if debug else 'RELEASE'} island: {rt['n_isl']} instructions at PM {L.PATCH_PM:#x} "
                  f"(HV0..HV5 + {rt['n_isl'] - HV_USED}; ISLAND {ISL_PM:#x}); room {rt['room']} ({rt['spare']} spare; "
                  f"{rt['room_release_kernel']} with a release kernel); FN6b's +{rt['fn6b_need']}: "
                  f"{rt['fn6b_short']} short",
                  "  by part: " + ", ".join(f"{n} {c}" for n, c in rt["parts"]),
                  "  claimants: " + "; ".join(f"{n}: {c:+d} ({w})" for n, c, w in rt["claimants"])]
    rt = room_table(k_f, k_l, p)
    lines += [f"span data {D} words at {SPAN[1] - D:#x}, H4 data {len(H4_DATA)} at {H4D:#x}",
              f"unhook (A2): {rt['n_uh']} instructions at PM {p.unhook_pm:#x} (nw {L.nw3(p.unhook_pm):#x}); EP0 spare "
              f"{rt['uh_room']} -> {rt['uh_room'] - rt['n_uh']} spare",
              f"sentinel (A3): SENT {SENT:#x} (R2' {R2P[0]:#x}..{R2P[1]:#x} last word; chain scratch {SCR:#x}.."
              f"{SCR + CHAIN_SLOT:#x}, TCB0 IC {CHAIN_SLOT} = 6 x NT_MAX {NT_MAX}); check at PM {syms['ISL_OFF'] + 4:#x}",
              f"poll: POLL_MAX {POLL_MAX}; busy pre-check mask {BUSYM:#x}",
              f"kinds (K2): QMASK {QMASK:#x}; kind_codes(0x29BF91) = {', '.join(hex(x) for x in kind_codes(0x29BF91))}",
              "entries (K6): " + ", ".join(f"{n} {a:#x}" for n, (a, _) in entries(k_f, k_l, p).items()),
              "data: " + ", ".join(f"{n} {a:#x}" for n, a in DADDR.items())]
    for blk, a, pay, note in boot_spec(k_f, k_l, p):
        lines.append(f"boot (A5): {blk} {a:#x} x {len(pay)}: {note}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
