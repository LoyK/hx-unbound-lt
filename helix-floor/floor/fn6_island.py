"""FN6a gate 1: the island dispatcher in real assembly.

Offline. Assembled with the project's sasm (tools/sharc/sasm.py). Two pieces:

ISLAND  PM PATCH_PM (Block 0, nw 0x9B8C1..0x9B960): HV0..HV5 (RTS, the FN kernel CALLs them), then the island code from
        HV6 (unused vector) on; its data words at the top of the span. It is the registry entry of primitive 0x128
        (DM 0x200088 + 5) on both DSPs, so every NAM call enters here.
UNHOOK  PM EP0_PM + 766 (EP0's spare, Block 3): DSP 0 only, called by the island only while MODE = F on DSP 0 (so EP0
        is resident). The drain (channel 46 cleared, E_RX3 quiet) and the unhook (both LP0 pointers to stock).

Design points (each saves island room):
  * the swap is ONE chained DMA started from ONE resident TCB (TCB0, 6 data words): TCB0 copies the target image's
    chain (NT TCBs) from DDR2 into a scratch inside the LAST run's destination (R2'), and its chain pointer points
    at the first of them; the DMA then loads and runs them. The island writes only TCB0's EI (the image's chain
    table address), so no core copy loop, no I register, no run-table loop in the island.
  * the kind code IS the DDR2 address of that image's chain table (K_F, K_L), so no table lookup;
  * no core checksum (the DMA's status bit, bounded, is the check; the two-image simulator checks the bytes);
  * one silence counter word: + 1 per silent foreign call, + 0x10000 per unknown-tag call;
  * timeout: MODE stays SWITCHING (an observable value), no separate counter.

Register contract (stock's, as nam_multi.Rig checks it): every register back as it was except
I1-I3 (caller scratch; I3 is the kernel's input, so the island leaves I1-I3 alone on the path into a kernel), I2's
output written; L0 / L2 may become 0 (the kernels zero them too: L_ZERO_ENTRY); MODE1 unchanged; loop and PC stacks
empty at return; DMAC0 off.
"""
import os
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

FULL_TAG = 0x4E460000            # new: the Full path-1 block and the engine (member init, P_LIM)
LIM_TAG = 0x4E4C0000             # nam_pedal.LIM_TAG: NAM Lite (| n in the low byte)
P_LIM = 16                       # nam_pedal.P_LIM: the instance word the tag is in
KENTRY = L.KCODE_PM              # 0xE4C68: CUSTOM_AMP_ENTRY of both kernels (Lite's hot code starts there too)
N_QUIET = 16                     # blocks the resident kind must be quiet before a swap
POLL_MAX = 4000                  # DMAC0 status reads (5 instructions each) before a swap is given up: 20K cycles in the
                                 # simulator (1 a instruction; the chain ~ 10.4K), ~60K on the chip (Block 0 code x 3, LKA_FACTOR)
M_QUIET = 16                     # DSP 0: unhook-path calls with E_RX3 unchanged and ch 46 cleared (>= 8 blocks at 2 Lites)
SW = 1                           # MODE while a swap is under way or after a timeout (never a kind code)
EP0_N_FN4 = 766                  # the automatic-latency endpoint's EP0 (EP0_TEXT_FN4), in instructions
UNHOOK_PM = L.EP0_PM + EP0_N_FN4  # 0xE54DE: EP0's first spare instruction (even)
EP_RX_CB, EP_REARM = 0xE5430, 0xE54DC        # that endpoint's callback / re-arm (pins() reads them)
# DSP 0's drain state: endpoint words E_BASE + 43..45 (E_WORDS 48; the automatic-latency endpoint uses 0..42, zeroed at the magic init)
Q_SNAP, Q_CNT, Q_SVI, Q_SVL = L.E_BASE + 43, L.E_BASE + 44, L.E_BASE + 45, L.E_BASE + 46
assert Q_SVL < L.E_BASE + L.E_WORDS and max(L.EL_NAMES) < 43

SPAN = (L.PATCH_NW, L.PATCH_NW_END)           # 0x9B8C1..0x9B960, 159 words: the island's whole home
HV_USED = 6                                   # HV0..HV5 are CALLed by the FN kernel; HV6 / HV7 never (grep)
ISL_PM = L.PATCH_PM + HV_USED                 # 0x925DC

# island data: the top D words of the span (offsets)
DATA = ["MODE", "SEEN", "SV0", "SV1", "SV2", "NSIL", "NSW", "TCB0_CP", "TCB0_EM", "TCB0_EI", "TCB0_IC", "TCB0_IM",
        "TCB0_II"]
D = len(DATA)
DADDR = {n: SPAN[1] - D + k for k, n in enumerate(DATA)}
TCB0_LAST = DADDR["TCB0_II"]                  # CPEP0 points at a TCB's last word (IIEP), loaded downwards


def code_room():
    """Instructions the span holds for HV0..HV5 + the island, below the data (pairs of 3 normal words)."""
    return (SPAN[1] - SPAN[0] - D) // 3 * 2


def island_src(k_f=0x330000, k_l=0x331000, scr=0xE6640, nt=5):
    """The island's source and its boot data. k_f / k_l: DDR2 addresses of the two images' TCB chains (the kind
    codes); scr: the internal words the chain is copied to (inside the chain's LAST run's destination), TCB j at
    scr + 6 j (its IIEP at + 5); nt: TCBs per chain (the same for both images). MODE boots K_F (image F is the boot
    content); TCB0 = {CP scr + 5, EM 1, EI k_f (the island rewrites it), IC 6 nt, IM 1, II scr}."""
    cp_first = scr + 5
    assert len({k_f, k_l, SW, k_f - 1}) == 4 and k_l != k_f - 1, "kind codes must stay apart (ROLE + MODE test)"
    eq = dict(DMAC0=L.DMAC0, CPEP0=L.CPEP0, DFLSH=L.DFLSH, DEN_CHEN=L.DEN | L.CHEN,
              BUSYM=L.DEN | L.DMAS | L.CHS | L.EXTS, ROLE=L.ROLE, TX_FREE=tl.TX_FREE, BLOCK_CTR=L.BLOCK_CTR, KENTRY=KENTRY,
              FULL_TAG=FULL_TAG, LIM_HI=LIM_TAG >> 8, P_LIM=P_LIM, K_F=k_f, K_L=k_l, SW=SW, N_QUIET=N_QUIET,
              POLL_MAX=POLL_MAX, CP_FIRST=cp_first & 0x7FFFF, CP0=TCB0_LAST & 0x7FFFF,
              **{f"I_{n}": a for n, a in DADDR.items()})
    head = "".join(f".equ {k}, {v:#x}\n" for k, v in eq.items())
    vec = "".join(f"HV{k}: RTS;\n" for k in range(HV_USED))
    boot = dict(MODE=k_f, TCB0_CP=cp_first & 0x7FFFF, TCB0_EM=1, TCB0_EI=k_f, TCB0_IC=6 * nt, TCB0_IM=1, TCB0_II=scr)
    data = f".section dm {SPAN[1] - D:#x}\n" + "".join(f"    .word {boot.get(n, 0):#x}    // {n}\n" for n in DATA)
    return head + data + f".section pm {L.PATCH_PM:#x}\n" + vec + """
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
    IF NE JUMP isl_unk;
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
isl_unk:
    R0 = 0x10000;                       // an unknown tag: never a kernel, never a swap
    JUMP isl_cn;
// ---- a foreign call: the resident kind keeps the DSP until it has been quiet for N_QUIET blocks
isl_for:
    R0 = DM(BLOCK_CTR);
    R2 = DM(I_SEEN);
    R0 = R0 - R2;
    R2 = N_QUIET;
    COMPU(R0, R2);
    IF LE JUMP isl_sil;
    R0 = DM(DMAC0);                     // channel 0 busy (never after the kernels' returns): try again next call
    R2 = BUSYM;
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
isl_go:
    R0 = SW;
    DM(I_MODE) = R0;                    // neither kernel is whole from here until the flush
    DM(I_TCB0_EI) = R1;                 // the target image's chain table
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
    R0 = 0;
    DM(DMAC0) = R0;
    IF EQ JUMP isl_sil;                 // R2 reached 0: timed out. MODE stays SW, every call silent, the next
                                        // foreign call retries (the quiet test passes: SEEN is not updated in SW)
    R0 = MODE2;                         // stock's flush, verbatim (KCODE2): the cache off around it
    BIT SET MODE2 0x10;
    NOP;
    FLUSH CACHE;
    MODE2 = R0;
    DM(I_MODE) = R1;
    R0 = DM(BLOCK_CTR);
    DM(I_SEEN) = R0;
    R0 = DM(I_NSW);
    R0 = R0 + 1;
    DM(I_NSW) = R0;
// ---- silence: 16 zeros through I2, counted (+ 1 a silent call, + 0x10000 an unknown tag)
isl_sil:
    R0 = 1;
isl_cn:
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
ISL_END:
"""


def unhook_src():
    """DSP 0's drain and unhook, in EP0's spare. Called by the island with R1 = the target kind (kept);
    R0, R2 free (the island saved them). Returns R0 = 0: both LP0 pointers are stock (the hook was never installed
    this power-on, or it has just been removed): the swap may go. R0 = 1: not yet (draining) or refused (a pointer
    neither stock nor ours). Keeps every other register (I4 saved in Q_SVI); MODE1 as it was."""
    eq = dict(LP0_REARM_PTR=tl.LP0_REARM_PTR, LP0_CB_PTR=tl.LP0_CB_PTR, STOCK_CB=tl.STOCK_CB,
              STOCK_REARM=tl.STOCK_REARM, EP_RX_CB=EP_RX_CB, EP_REARM=EP_REARM, FWD_TX_PTR=L.FWD_TX_PTR,
              CH46=16 * L.CH_MARK, E_RX3_W=L.E_BASE + L.E_RX3, Q_SNAP=Q_SNAP, Q_CNT=Q_CNT, Q_SVI=Q_SVI, Q_SVL=Q_SVL,
              M_QUIET=M_QUIET, IRPTEN=0x1000)
    head = "".join(f".equ {k}, {v:#x}\n" for k, v in eq.items())
    return head + f".section pm {UNHOOK_PM:#x}\n" + """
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


def assemble(**kw):
    """-> (island instructions incl. HV0..HV5, unhook instructions, syms, sections)."""
    secs, syms = sasm.assemble(island_src(**kw) + unhook_src(), "fn6_island.asm")
    pm = {s.addr: s for s in secs if s.kind == "pm"}
    return len(pm[L.PATCH_PM].words), len(pm[UNHOOK_PM].words), syms, secs


def report(**kw):
    n_isl, n_uh, syms, secs = assemble(**kw)
    room = code_room()
    end_pm = L.PATCH_PM + n_isl + (n_isl & 1)
    end_nw = L.nw0(end_pm)
    lines = [f"island section: {n_isl} instructions at PM {L.PATCH_PM:#x} (HV0..HV5 {HV_USED} + island {n_isl - HV_USED} "
             f"from HV6 = PM {ISL_PM:#x})",
             f"  normal words {SPAN[0]:#x}..{end_nw:#x} ({end_nw - SPAN[0]}), data {D} words at {SPAN[1] - D:#x}..{SPAN[1]:#x}",
             f"  room: {room} instructions below the data ({room - n_isl} spare); span {SPAN[0]:#x}..{SPAN[1]:#x}"
             f" = {SPAN[1] - SPAN[0]} words",
             f"  the old hot-load room (76) + HV6/HV7 (2) = 78; the island uses {n_isl - HV_USED}",
             f"unhook section: {n_uh} instructions at PM {UNHOOK_PM:#x} (EP0 spare: {L.EP0_MAX - EP0_N_FN4} instructions)",
             "data: " + ", ".join(f"{n} {a:#x}" for n, a in DADDR.items())]
    path = {}
    for a, b in (("ISLAND", "isl_unk"), ("isl_unk", "isl_for"), ("isl_for", "isl_go"), ("isl_go", "isl_sil"),
                 ("isl_sil", "ISL_END")):
        path[f"{a}..{b}"] = syms[b.upper()] - syms[a.upper()]
    lines.append("by part: " + ", ".join(f"{k} {v}" for k, v in path.items()))
    assert end_nw <= SPAN[1] - D, "the island overlaps its data"
    return "\n".join(lines), n_isl, n_uh, syms


if __name__ == "__main__":
    print(report()[0])
