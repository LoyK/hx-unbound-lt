#!/usr/bin/env python3
"""NAM A2 Full (C = 8) SIMD compute core for the ADSP-21469: layout, weight packer,
state seeding and the assembler source generator (stage 2 spike, compute only).

SIMD split: output-channel pairs. PEx computes output channel 2j, PEy 2j+1, for
j = 0..3, so 4 accumulators (F8-F11) in each element hold all 8 outputs of one
sample. Every multiply-add instruction reads one weight pair (W[2j][i], W[2j+1][i])
through DM (I0, the layer's weights in consumption order, re-read for every
sample) and, every 4th instruction, one input value broadcast to both elements
through PM (I9 with BDCST9) from the layer's input ring: a ring of columns of 8
channels ([time][ch]), circular (B9/L9), (K-1)d + 16 columns long. So a tap is
32 instructions, a K = 6 layer 192 a sample, and only 1 in 4 of them has a PM
data access (instruction cache) and a DM/PM pair (block conflicts).

A layer runs in two passes over the block's 16 samples:
  A) conv + mixin + LeakyReLU + head sum: a = lrelu(conv_b + mixin*x + sum_k W_k col),
     a -> A scratch, hs (in the head ring) += a;
  B) layer1x1: lin_next = lin + L1 . a, from the ring of this layer to the ring of
     the next (a broadcast through PM I9 from the A scratch).
Then the head: 16 taps over the head ring, channel pairs per element, 4 samples a pass.

Options (Opts) select the first version or the optimised one.

Layouts. `generate(o, path, lay)`, `pack(w, o, lay)` and `seed_state(lay, ...)` take a layout object with the
fields `Layout` has (addresses per layer: rb, rl, wc, w1, slen, cb; and hw, rech, table, hbp, scp, ascr, ascr_n,
hring, nam_in, nam_out, wh, hstart, hstart6; `equs()`). Without one they use `Layout(o)`, the stage 2 spike's
notional map, and their output is the stage 2 output unchanged. Optional attributes (all absent from `Layout`, so
the default stays as it was):
  staged       layers whose ring is a staging buffer of K windows x 16 columns x 8 words (STAGE2_RESULTS, "Risks"
               item 2): rl = K x 128, T_BACK = -128 (K - 1), T_MTAP = 121, T_MSAMP = 1 - 128 (K - 1). The block's
               new columns go to window 0 (T_W stays 0: the write offset wraps modulo T_WMOD = 128, a near ring's
               modulo T_WMOD = T_RL), the taps k = 0..K-2 (oldest first) read windows 1..K-1. A DMA (or a test's
               stand-in) fills windows 1..K-1 from the far ring before the layer and writes window 0 back after.
               With staged layers the write-offset update reads T_WMOD (field 13) instead of T_RL. (Not field 3:
               the update's SIMD store DM(2, I7) = R0 also writes PEy's S0 into field 3 every layer.)
  layer_hook   a label: CALLed at the start of every layer and of the head, R2 = the layer index (0..NL-1; NL for
               the head; in the layer loop R2 = DM(T_IDX, I7), the table's field 12). It runs in the core's mode
               (MODE1 PEYEN | BDCST9 | BDCST1 | CBUFEN set): it must keep F5, I0-I15, M0-M15, B and L registers.
  ascr_at      an address holding the A scratch's address (the scratch is in the instance's own memory, known at
               run time only): pass A / B load I13 / B9 from it instead of the constant ASCR.
  standalone   False: no `.section pm`, no `nam_full` label, no RTS at the end (the caller embeds the core in its own
               code section and continues after EXIT's MODE1 reset). Default True.
  w1[l] = None  no 1x1 block for layer l (the last layer, skipped with skip_last): pack writes none.
"""
import os
from dataclasses import dataclass

import numpy as np

import a2_ref

C = 8
KERNEL, DILATION = a2_ref.KERNEL, a2_ref.DILATION
NL = len(KERNEL)
HEAD_TAPS = a2_ref.HEAD_TAPS
BLK = 16

CODE = 0x8C000          # pm (48-bit instruction address)
WBASE = 0xA0000         # weights
RBASE = 0xC0000         # layer rings
SBASE = 0xE0000         # scratch, table, head ring, I/O buffers
TS = 16                 # layer table entry size

# table fields (T_WMOD and T_IDX only in layouts with staged layers / a layer hook). Field 3 is PEy's: the write-offset
# update runs in SIMD, so its store DM(2, I7) = R0 writes S0 to field 3 every layer
T_RB, T_RL, T_W, T_BACK, T_MTAP, T_MSAMP, T_KM1, T_WC, T_WRST, T_CB, T_W1 = 0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11
T_IDX, T_WMOD = 12, 13
WIN = 8 * BLK           # a staging window: 16 columns x 8 channels


@dataclass
class Opts:
    fused_epi: bool = True      # last tap's final adds into F1-F3, 8-instruction epilogue (else 17)
    dual_b: bool = True         # pass B with two accumulator banks, no per-sample overhead
    fold_bias: bool = True      # layer1x1 biases folded into the following layers' conv biases
    skip_last: bool = True      # no layer1x1 for the last layer (its output is unused)
    cache_layout: bool = True   # PM-data instructions spread over the 16 conflict-cache sets
    name: str = "best"

    @property
    def G(self):                # inputs of the 1x1 (a 9th = 1.0 carries the bias when not folded)
        return 8 if self.fold_bias else 9


V1 = Opts(False, False, False, False, False, "v1")
MID = Opts(True, True, True, True, False, "mid")
BEST = Opts(True, True, True, True, True, "best")
VARIANTS = {"v1": V1, "mid": MID, "best": BEST}


def ring_cols(l):
    return (KERNEL[l] - 1) * DILATION[l] + BLK


class Layout:
    def __init__(self, o: Opts):
        self.o = o
        G = o.G
        a = WBASE
        self.cb, self.wc, self.w1, self.slen = [], [], [], []
        for l, K in enumerate(KERNEL):
            self.wc.append(a); self.slen.append(8 + 64 * K); a += 8 + 64 * K
            self.w1.append(a); a += 8 * G
        self.hw = a; a += 2 * 4 * HEAD_TAPS
        self.rech = a; a += 8
        self.wend = a
        r = RBASE
        self.rb, self.rl = [], []
        for l in range(NL):
            self.rb.append(r); self.rl.append(8 * ring_cols(l)); r += 8 * ring_cols(l)
        self.rb.append(r); self.rl.append(8 * BLK); r += 8 * BLK      # dummy ring "23" (v1 writes it)
        for l in range(NL):             # conv biases: read through PM beside DM weight reads,
            self.cb.append(r); r += 8   # so not in the weights' block (here: the rings')
        self.rend = r
        s = SBASE
        self.nam_in, self.nam_out, self.wh, self.hstart, self.hstart6 = s, s + 1, s + 2, s + 4, s + 6
        self.table = s + 16
        self.hbp, self.scp = self.table + (NL + 1) * TS, self.table + (NL + 1) * TS + 2
        self.ascr = self.table + (NL + 1) * TS + 4
        self.ascr_n = BLK * G + 32
        self.hring = self.ascr + self.ascr_n
        self.inbuf = self.hring + 2 * BLK * C
        self.outbuf = self.inbuf + 2 * BLK
        self.send = self.outbuf + 2 * BLK

    def equs(self):
        e = dict(NAM_IN=self.nam_in, NAM_OUT=self.nam_out, WH=self.wh, HSTART=self.hstart,
                 HSTART6=self.hstart6, TABLE=self.table, ASCR=self.ascr, HRING=self.hring,
                 HW=self.hw, HBP=self.hbp, SCP=self.scp, RECH=self.rech, RB0=self.rb[0], RL0=self.rl[0],
                 TS=TS, M1X1RST=2 - 2 * 4 * self.o.G)
        return e


# ---------------------------------------------------------------- packing
def f32(x):
    return float(np.float32(x))


def bias_offsets(m64, o: Opts):
    """B_l = sum of the layer1x1 biases before layer l (folded: the rings hold lin - B_l)."""
    out, acc = [], np.zeros(C)
    for l in range(NL):
        out.append(acc.copy() if o.fold_bias else np.zeros(C))
        acc = acc + m64.l1x1_b[l]
    return out


def staged_of(lay):
    return frozenset(getattr(lay, "staged", ()))


def pack(w, o: Opts, lay=None):
    """{address: float or int} for weights, table and constant scratch (in `lay`, default Layout(o))."""
    lay = Layout(o) if lay is None else lay
    staged = staged_of(lay)
    hook = getattr(lay, "layer_hook", None)
    m = a2_ref.A2(w, C, np.float64)
    Bl = bias_offsets(m, o)
    words = {}

    def put(a, vals):
        for i, v in enumerate(vals):
            words[a + i] = ("f", f32(v))

    for l, K in enumerate(KERNEL):
        cb = m.conv_b[l] + (sum(m.conv[l]) @ Bl[l] if o.fold_bias else 0)
        put(lay.cb[l], cb)
        s = list(m.mixin[l])
        for k in range(K):
            W = m.conv[l][k]
            for i in range(C):
                for j in range(4):
                    s += [W[2 * j][i], W[2 * j + 1][i]]
        assert len(s) == lay.slen[l]
        put(lay.wc[l], s)
        if lay.w1[l] is None:
            continue
        L1 = m.l1x1[l]
        s = []
        for i in range(C):
            for j in range(4):
                s += [L1[2 * j][i], L1[2 * j + 1][i]]
        if not o.fold_bias:
            b = m.l1x1_b[l]
            for j in range(4):
                s += [b[2 * j], b[2 * j + 1]]
        put(lay.w1[l], s)
    s = []
    for k in range(HEAD_TAPS):
        for cp in range(4):
            s += [m.head[k][2 * cp], m.head[k][2 * cp + 1]]
    put(lay.hw, s)
    put(lay.hbp, [m.head_b, 0.0])
    put(lay.scp, [m.scale, m.scale])
    put(lay.rech, m.rech)
    # layer table (state W = 0)
    for l in range(NL + 1):
        t = lay.table + l * TS
        vals = {T_RB: lay.rb[l], T_RL: lay.rl[l], T_W: 0}
        if l < NL:
            K, d = KERNEL[l], DILATION[l]
            vals.update({T_BACK: -8 * (K - 1) * d, T_MTAP: 8 * d - 7, T_MSAMP: 1 - 8 * (K - 1) * d,
                         T_KM1: K - 1, T_WC: lay.wc[l], T_WRST: 2 - lay.slen[l], T_CB: lay.cb[l],
                         T_W1: lay.w1[l] or 0})
            if l in staged:             # a staging buffer: K windows, tap k in window k + 1, the new columns in 0
                assert lay.rl[l] == K * WIN, (l, lay.rl[l])
                vals.update({T_BACK: -WIN * (K - 1), T_MTAP: WIN - 7, T_MSAMP: 1 - WIN * (K - 1)})
        if staged:
            vals[T_WMOD] = WIN if l in staged else lay.rl[l]
        if hook:
            vals[T_IDX] = l
        for f in range(TS):
            words[t + f] = ("i", vals.get(f, 0) & 0xFFFFFFFF)
    if not o.fold_bias:                     # the 1x1's 9th input: a constant 1.0 after each sample's a
        for t in range(BLK + 2):
            words[lay.ascr + t * o.G + 8] = ("f", 1.0)
    words[lay.wh] = ("i", 0)
    return lay, words, Bl


def seed_state(lay, hist, hhist, Bl):
    """Ring words for a2_ref's state: layer l's history (times -lookback..-1) at column
    t mod cols, minus the folded bias offset; the head's 15 columns at t mod 32. Staged layers (lay.staged) are
    left out: their history lives in the far ring, which the caller seeds."""
    words = {}
    staged = staged_of(lay)
    for l in range(NL):
        if l in staged:
            continue
        lb = (KERNEL[l] - 1) * DILATION[l]
        cols = ring_cols(l)
        h = np.asarray(hist[l], np.float64)
        assert h.shape == (lb, C)
        for j in range(lb):
            pos = (j - lb) % cols
            for ch in range(C):
                words[lay.rb[l] + pos * 8 + ch] = f32(h[j][ch] - Bl[l][ch])
    for j in range(HEAD_TAPS - 1):
        pos = (j - (HEAD_TAPS - 1)) % (2 * BLK)
        for ch in range(C):
            words[lay.hring + pos * 8 + ch] = f32(hhist[j][ch])
    return words


def solve_b(M):
    """Positions of pass B's 16 ring loads/stores and 16 input loads in a 2M-instruction
    iteration so that every instruction has at most one PM access, the accumulator
    lifetimes and pointer orders hold, and the 32 PM-data instructions fall on each of
    the 16 conflict-cache sets exactly twice (positions mod 16)."""
    T = 2 * M
    fixed = {"ldA0": 0, "ldB0": M}
    dom = {"stA0": range(M - 2, M), "stA1": range(M - 1, T), "stA2": range(M, T), "stA3": range(M + 1, T),
           "stB0": range(T - 2, T), "stB1": range(T - 1, T + 8), "stB2": range(T, T + 8),
           "stB3": range(T + 1, T + 8), "ldB1": range(0, M + 2), "ldB2": range(0, M + 3),
           "ldB3": range(0, M + 4), "ldA1": range(M, T + 2), "ldA2": range(M, T + 3),
           "ldA3": range(M, T + 4)}
    for g in range(T // 4):
        dom[f"d{g}"] = range(4 * g, 4 * g + 4)
    order = ["stA0", "stA1", "stA2", "stA3", "stB0", "stB1", "stB2", "stB3",
             "ldB1", "ldB2", "ldB3", "ldA1", "ldA2", "ldA3"] + [f"d{g}" for g in range(T // 4)]

    def ok(a):
        g = lambda k: a.get(k)
        chains = [["stA0", "stA1", "stA2", "stA3", "stB0", "stB1", "stB2", "stB3"],
                  ["ldB1", "ldB2", "ldB3", "ldA1", "ldA2", "ldA3"]]
        for ch in chains:
            v = [g(k) for k in ch if g(k) is not None]
            if v != sorted(v) or len(set(v)) != len(v):
                return False
        for j in (1, 2, 3):
            st, ld = g(f"stA{j}"), g(f"ldA{j}")
            if st is not None and ld is not None and ld <= st:
                return False
            st, ld = g(f"stB{j}"), g(f"ldB{j}")
            if st is not None and ld is not None and not (st - T < ld < st):
                return False
        if g("ldB1") is not None and g("ldA3") is not None and g("ldA3") >= g("ldB1") + T:
            return False
        return True

    if M != 32:
        raise RuntimeError("the cache layout of pass B is worked out for 8 inputs (M = 32)")
    # worked out by hand, residue quad by quad (positions mod 16 in 4 quads of 4 sets): each
    # quad holds the 4 input loads of the groups g = r mod 4 and exactly 4 ring loads/stores
    a = dict(fixed, stA0=30, stA1=36, stA2=37, stA3=40, stB0=62, stB1=63, stB2=66, stB3=67,
             ldB1=5, ldB2=6, ldB3=9, ldA1=41, ldA2=42, ldA3=45)
    dpos = [1, 4, 8, 12, 18, 23, 27, 28, 33, 38, 43, 47, 51, 55, 58, 61]
    for g, v in enumerate(dpos):
        a[f"d{g}"] = v
    assert all(a[k] in dom[k] for k in order) and ok(a)
    slots = [v % T for v in a.values()]
    assert len(set(slots)) == len(slots) == 32
    assert all(sum(1 for v in slots if v % 16 == r) == 2 for r in range(16))
    data = {a[f"d{g}"]: g + 1 for g in range(T // 4)}
    pos = {k: v for k, v in a.items() if not k.startswith("d")}
    return pos, data


# ---------------------------------------------------------------- code generation
class Gen:
    def __init__(self, o: Opts):
        self.o = o
        self.lines = []
        self.marks = []          # (label, category) at region starts, in code order
        self.n = 0
        self.ascr = "ASCR"       # the A scratch's address (build: "DM(ASCR_AT)" with lay.ascr_at)
        self.wmod = 1            # the table field the write-offset update wraps at (build: T_WMOD with staged layers)
        self.hook = None         # the layer hook's label (build: lay.layer_hook)

    def L(self, s):
        self.lines.append("    " + s)

    def lab(self, name):
        self.lines.append(f"{name}:")

    def mark(self, name, cat):
        self.lab(name)
        self.marks.append((name, cat))

    def ins(self, *parts, label=None):
        p = [x for x in parts if x]
        txt = ", ".join(p) + ";"
        if label:
            self.lines.append(f"{label}: {txt}")
        else:
            self.L(txt)

    # ---------------- pass A
    # with cache_layout, group i's input is in F0 (even i) or F3 (odd i), so the load of
    # group i+1's input can sit at any of group i's 4 instructions: these positions give
    # the 15 PM-data instructions of a sample's taps 15 different conflict-cache sets
    P_TAP = [0, 0, 0, 0, 1, 1, 1, 1]
    P_LAST = [2, 2, 2, 2, 3, 3, 3, None]

    def dreg(self, g):
        return "F3" if (self.o.cache_layout and g % 2) else "F0"

    def tap_ins(self, q, last, label=None):
        o = self.o
        i, j = divmod(q, 4)
        ap = 8 + (j - 1) % 4
        D = self.dreg(i)
        comp = f"F12 = {D} * F4, F{ap} = F{ap} + F12"
        if last and o.fused_epi and q in (29, 30, 31):
            comp = f"F12 = {D} * F4, F{q - 28} = F{q - 21} + F12"     # z0..z2 -> F1..F3
        dm = "F4 = DM(I0, M3)" if (last and q == 30) else "F4 = DM(I0, M2)"
        pos = (self.P_LAST if last else self.P_TAP)[i] if o.cache_layout else 3
        pm = None
        if j == pos:
            N_ = self.dreg(i + 1)
            if not last:
                pm = f"{N_} = PM(I9, M11)" if i == 6 else f"{N_} = PM(I9, M8)"
            elif i < 6:
                pm = f"{N_} = PM(I9, M8)"
            elif i == 6:
                pm = f"{N_} = PM(I9, M12)"
        self.ins(comp, dm, pm, label=label)

    def epilogue(self):
        o = self.o
        astore = lambda last: "PM(I13, M9)" if (not o.fold_bias and last) else "PM(I13, M10)"
        if o.fused_epi:
            self.ins("F6 = F1 * F5, F0 = F11 + F12", "F13 = DM(I3, M2)")
            self.ins("F8 = MAX(F1, F6)", "F14 = DM(I3, M2)")
            self.ins("F6 = F2 * F5, F13 = F8 + F13", "F15 = DM(I3, M2)", f"{astore(False)} = F8")
            self.ins("F9 = MAX(F2, F6)", "F12 = DM(I3, M2)", "F8 = PM(I14, M10)")
            self.ins("F6 = F3 * F5, F14 = F9 + F14", "DM(I4, M2) = F13", f"{astore(False)} = F9")
            self.ins("F10 = MAX(F3, F6)", "F1 = DM(I1, M1)", "F9 = PM(I14, M10)")
            self.ins("F6 = F0 * F5, F15 = F10 + F15", "DM(I4, M2) = F14", f"{astore(False)} = F10")
            self.ins("F11 = MAX(F0, F6)", "DM(I4, M6) = F15", "F10 = PM(I14, M10)")
        else:
            self.ins("F11 = F11 + F12", "F13 = DM(I3, M2)")
            for j in range(4):
                a = f"F{8 + j}"
                self.ins(f"F6 = {a} * F5", "F13 = DM(I3, M2)" if j else None)
                self.ins(f"{a} = MAX({a}, F6)", "F1 = DM(I1, M1)" if j == 0 else None)
                self.ins(f"F13 = {a} + F13", None, f"{astore(j == 3)} = {a}")
                self.ins("DM(I4, M2) = F13", f"{a} = PM(I14, {'M13' if j == 3 else 'M10'})")

    def mixin(self, inloop):
        o = self.o
        fused = o.fused_epi and inloop
        astore = "PM(I13, M9)" if not o.fold_bias else "PM(I13, M10)"
        if fused:
            self.ins("F12 = F1 * F4, F13 = F11 + F12", "F4 = DM(I0, M2)", f"{astore} = F11")
            self.ins("F12 = F1 * F4, F8 = F8 + F12", "F4 = DM(I0, M2)", "F11 = PM(I14, M13)")
            self.ins("F12 = F1 * F4, F9 = F9 + F12", "F4 = DM(I0, M2)", "PM(I15, M14) = F13")
        else:
            self.ins("F12 = F1 * F4", "F4 = DM(I0, M2)", None if inloop else "F10 = PM(I14, M10)")
            self.ins("F12 = F1 * F4, F8 = F8 + F12", "F4 = DM(I0, M2)", None if inloop else "F11 = PM(I14, M13)")
            self.ins("F12 = F1 * F4, F9 = F9 + F12", "F4 = DM(I0, M2)")
        return "F12 = F1 * F4, F10 = F10 + F12", "F4 = DM(I0, M2)", "F0 = PM(I9, M8)"

    def phase_a(self, sfx):
        o = self.o
        self.mark(f"A_SET{sfx}", "setup")
        self.ins("B9 = DM(0, I7)")
        self.ins("L9 = DM(1, I7)")
        self.ins("M12 = DM(2, I7)")
        self.ins("MODIFY(I9, M12)")
        self.ins("M12 = DM(4, I7)")
        self.ins("MODIFY(I9, M12)")
        self.ins("M11 = DM(5, I7)")
        self.ins("M12 = DM(6, I7)")
        self.ins("M15 = DM(7, I7)")
        self.ins("I0 = DM(8, I7)")
        self.ins("M3 = DM(9, I7)")
        self.ins("I14 = DM(10, I7)")
        self.ins("I1 = DM(NAM_IN)")
        self.ins("I3 = DM(HSTART)")
        self.ins("I4 = DM(HSTART)")
        if o.fused_epi:
            self.ins("I15 = DM(HSTART6)")
        self.ins(f"I13 = {self.ascr}")
        self.ins("F1 = DM(I1, M1)", "F8 = PM(I14, M10)")          # x(0), bias0
        self.ins("F4 = DM(I0, M2)", "F9 = PM(I14, M10)")          # W0, bias1
        self.mark(f"A_PRO{sfx}", "conv")
        last = self.mixin(False)
        self.ins(*last)
        self.ins("LCNTR = 16, DO A_S{0} UNTIL LCE".format(sfx))
        self.ins("LCNTR = M15, DO A_T{0} UNTIL LCE".format(sfx))
        for q in range(32):
            self.tap_ins(q, False, label=f"A_T{sfx}" if q == 31 else None)
        for q in range(32):
            self.tap_ins(q, True)
        self.mark(f"A_EPI{sfx}", "post")
        self.epilogue()
        self.mark(f"A_MIX{sfx}", "conv")
        last = self.mixin(True)
        self.ins(*last, label=f"A_S{sfx}")

    # ---------------- pass B
    def phase_b_setup(self, sfx):
        o = self.o
        self.mark(f"B_SET{sfx}", "setup")
        self.ins(f"B9 = {self.ascr}")
        self.ins("L9 = 0")
        self.ins("I0 = DM(11, I7)")
        self.ins("M3 = M1X1RST")
        self.ins("M11 = 4")
        self.ins("B10 = DM(0, I7)")
        self.ins("L10 = DM(1, I7)")
        self.ins("M15 = DM(2, I7)")
        self.ins("MODIFY(I10, M15)")
        self.ins("B12 = DM(TS + 0, I7)")
        self.ins("L12 = DM(TS + 1, I7)")
        self.ins("M15 = DM(TS + 2, I7)")
        self.ins("MODIFY(I12, M15)")
        if o.dual_b:
            self.ins("B11 = DM(0, I7)")
            self.ins("L11 = DM(1, I7)")
            self.ins("I11 = I10")
            self.ins("MODIFY(I11, M10)")

    def phase_b_simple(self, sfx):
        M = 4 * self.o.G
        self.mark(f"B_MAC{sfx}", "1x1")
        self.ins(f"LCNTR = 16, DO B_S{sfx} UNTIL LCE")
        self.ins("F8 = PM(I10, M10)", "F4 = DM(I0, M2)")
        self.ins("F9 = PM(I10, M10)")
        self.ins("F10 = PM(I10, M10)")
        self.ins("F11 = PM(I10, M10)")
        self.ins("F0 = PM(I9, M8)")
        for m in range(M):
            comp = "F12 = F0 * F4" if m == 0 else f"F12 = F0 * F4, F{8 + (m - 1) % 4} = F{8 + (m - 1) % 4} + F12"
            dm = None if m == M - 1 else ("F4 = DM(I0, M3)" if m == M - 2 else "F4 = DM(I0, M2)")
            pm = "F0 = PM(I9, M8)" if (m % 4 == 3 and m < M - 1) else None
            self.ins(comp, dm, pm)
        self.ins("F11 = F11 + F12", None, "PM(I12, M10) = F8")
        self.ins("PM(I12, M10) = F9")
        self.ins("PM(I12, M10) = F10")
        self.ins("PM(I12, M10) = F11", label=f"B_S{sfx}")

    def b_sched(self, M):
        """Pass B's PM operations for one iteration (two samples, 2M instructions):
        {n: [(text, prev)]}, prev = an operation of the previous iteration placed here
        (n = its time - 2M); and the data-load positions {n: group whose input it loads}."""
        LD = {"A0": "F8 = PM(I10, M14)", "B0": "F12 = PM(I10, M14)",
              "B1": "F13 = PM(I11, M10)", "B2": "F14 = PM(I11, M10)", "B3": "F15 = PM(I11, M11)",
              "A1": "F9 = PM(I11, M10)", "A2": "F10 = PM(I11, M10)", "A3": "F11 = PM(I11, M11)"}
        ST = {f"A{j}": f"PM(I12, M10) = F{8 + j}" for j in range(4)}
        ST.update({f"B{j}": f"PM(I12, M10) = F{12 + j}" for j in range(4)})
        if not self.o.cache_layout:
            pos = {"ldA0": 0, "ldB0": M, "stA0": M - 2, "stA1": M + 1, "stA2": M + 2, "stA3": M + 4,
                   "stB0": 2 * M - 2, "stB1": 2 * M + 1, "stB2": 2 * M + 2, "stB3": 2 * M + 4,
                   "ldB1": 5, "ldB2": 6, "ldB3": 8, "ldA1": M + 5, "ldA2": M + 6, "ldA3": M + 8}
            data = {4 * g + 3: g + 1 for g in range(2 * M // 4)}
        else:
            pos, data = solve_b(M)
        sched = {}
        for k, t in pos.items():
            txt = (LD if k.startswith("ld") else ST)[k[2:]]
            sched.setdefault(t % (2 * M), []).append((txt, t >= 2 * M))
        for n in data:
            assert n not in sched
        return sched, data

    def b_ops(self, n, M, sched, data, keep_prev=True, keep_prev_loads=True):
        h, m = divmod(n, M)
        D = self.dreg(n // 4)
        if h == 0:
            comp = f"F12 = {D} * F4, F15 = F8 + F15" if m == 0 else                 f"F12 = {D} * F4, F{8 + (m - 1) % 4} = F{8 + (m - 1) % 4} + F12"
        else:
            comp = f"F8 = {D} * F4, F11 = F11 + F12" if m == 0 else                 f"F8 = {D} * F4, F{12 + (m - 1) % 4} = F8 + F{12 + (m - 1) % 4}"
        dm = "F4 = DM(I0, M3)" if m == M - 2 else "F4 = DM(I0, M2)"
        pm = None
        if n in data:
            pm = f"{self.dreg(data[n])} = PM(I9, M8)"
        for txt, prev in sched.get(n, []):
            if prev and not keep_prev and not (keep_prev_loads and txt[0] == "F"):
                continue
            assert pm is None
            pm = txt
        return comp, dm, pm

    def phase_b_dual(self, sfx):
        M = 4 * self.o.G
        sched, data = self.b_sched(M)
        self.mark(f"B_MAC{sfx}", "1x1")
        self.ins("F0 = PM(I9, M8)", "F4 = DM(I0, M2)")
        # iteration 0's A1..A3: those the schedule loads in the previous iteration's own frame
        for n in range(2 * M):
            for txt, prev in sched.get(n, []):
                if not prev and txt[0] == "F" and txt.split()[0] in ("F9", "F10", "F11"):
                    self.ins(txt)
        for n in range(8):                       # iteration 0's head, without the stores of sample -1
            self.ins(*self.b_ops(n, M, sched, data, keep_prev=False))
        self.ins(f"LCNTR = 8, DO B_S{sfx} UNTIL LCE")
        seq = list(range(8, 2 * M)) + list(range(8))
        for k, n in enumerate(seq):
            self.ins(*self.b_ops(n, M, sched, data), label=f"B_S{sfx}" if k == len(seq) - 1 else None)

    def w_update(self, sfx):
        self.mark(f"W_UPD{sfx}", "other")
        self.ins("R0 = DM(2, I7)")
        self.ins("R1 = 128")
        self.ins("R0 = R0 + R1")
        self.ins(f"R1 = DM({self.wmod}, I7)")
        self.ins("COMP(R0, R1)")
        self.ins("IF GE R0 = R0 - R1")
        self.ins("DM(2, I7) = R0")

    # ---------------- head
    def head(self):
        self.mark("H_SET", "head")
        self.ins("B5 = HRING")
        self.ins("L5 = 256")
        self.ins("I5 = DM(HSTART)")
        self.ins("MODIFY(I5, -120)")
        self.ins("I6 = SCP")
        self.ins("F7 = DM(I6, M0)")
        self.ins("I6 = HBP")
        self.ins("I2 = DM(NAM_OUT)")
        self.ins("R12 = R12 - R12")
        self.ins("LCNTR = 4, DO H_G UNTIL LCE")
        self.ins("I8 = HW")
        self.ins("F8 = DM(I6, M0)", "F4 = PM(I8, M10)")
        self.ins("F9 = DM(I6, M0)")
        self.ins("F10 = DM(I6, M0)")
        self.ins("F11 = DM(I6, M0)")
        self.ins("F0 = DM(I5, M4)")
        self.ins("LCNTR = 64, DO H_K UNTIL LCE")
        self.ins("F12 = F0 * F4, F11 = F11 + F12", "F0 = DM(I5, M4)")
        self.ins("F12 = F0 * F4, F8 = F8 + F12", "F0 = DM(I5, M4)")
        self.ins("F12 = F0 * F4, F9 = F9 + F12", "F0 = DM(I5, M5)")
        self.ins("F12 = F0 * F4, F10 = F10 + F12", "F0 = DM(I5, M4)", "F4 = PM(I8, M10)", label="H_K")
        self.ins("F11 = F11 + F12")
        self.ins("R12 = R12 - R12, R9 <-> S8")
        self.ins("R11 <-> S10")
        self.ins("F8 = F8 + F9")
        self.ins("F10 = F10 + F11")
        self.ins("F8 = F8 * F7")
        self.ins("F10 = F10 * F7", "DM(I2, M2) = F8")
        self.ins("DM(I2, M2) = F10")
        self.ins("MODIFY(I5, -104)", label="H_G")

    def call_hook(self, idx=None):
        """CALL the layer hook (if any): R2 = idx, or the table's T_IDX of the current row (I7)."""
        if self.hook:
            self.ins(f"R2 = {idx}" if idx is not None else f"R2 = DM({T_IDX}, I7)")
            self.ins(f"CALL {self.hook}")

    def build(self, lay=None):
        o = self.o
        lay = Layout(o) if lay is None else lay
        alone = getattr(lay, "standalone", True)
        if getattr(lay, "ascr_at", None) is not None:
            self.ascr = "DM(ASCR_AT)"
        if staged_of(lay):
            self.wmod = T_WMOD
        self.hook = getattr(lay, "layer_hook", None)
        out = ["// nam_full_simd.asm - NAM A2 Full (8 channels) SIMD compute core, stage 2 spike.",
               f"// Generated by nam_full_simd.py, options: {o}.",
               "// Compute only: no DMA, no stock entry/exit; NAM_IN/NAM_OUT -> 16 input/output floats.",
               ""] if alone else [f"// ---- the compute core (nam_full_simd.py, options: {o}), embedded", ""]
        for k, v in lay.equs().items():
            out.append(f".equ {k}, {v:#x}" if v >= 0 else f".equ {k}, {v}")
        out.append("")
        if alone:
            out.append(f".section pm {CODE:#x}")
            self.lab("nam_full")
        self.mark("ENTRY", "other")
        self.ins("BIT SET MODE1 0x1E00000")                    # PEYEN | BDCST9 | BDCST1 | CBUFEN
        self.ins("NOP")
        for r in ("L0", "L1", "L2", "L6", "L7", "L8", "L9", "L13", "L14"):
            self.ins(f"{r} = 0")
        for r, v in (("M0", 0), ("M1", 1), ("M2", 2), ("M4", 8), ("M5", -22), ("M6", 4), ("M7", TS),
                     ("M8", 1), ("M9", 3), ("M10", 2), ("M13", -6), ("M14", 8)):
            self.ins(f"{r} = {v}")
        for b in ("B3", "B4", "B15"):
            self.ins(f"{b} = HRING")
        for l_ in ("L3", "L4", "L15"):
            self.ins(f"{l_} = 256")
        self.ins("R0 = DM(WH)")
        self.ins("R1 = HRING")
        self.ins("R0 = R0 + R1")
        self.ins("DM(HSTART) = R0")
        self.ins("R1 = 6")
        self.ins("R0 = R0 + R1")
        self.ins("DM(HSTART6) = R0")
        # rechannel: layer 0's ring <- rech * x; the block's head-sum columns <- 0
        self.mark("RECH_S", "rech")
        self.ins("I6 = RECH")
        self.ins("F4 = DM(I6, M2)")
        self.ins("F5 = DM(I6, M2)")
        self.ins("F6 = DM(I6, M2)")
        self.ins("F7 = DM(I6, M2)")
        self.ins("B12 = RB0")
        self.ins("L12 = RL0")
        self.ins("M15 = DM(TABLE + 2)")
        self.ins("MODIFY(I12, M15)")
        self.ins("I3 = DM(HSTART)")
        self.ins("I1 = DM(NAM_IN)")
        self.ins("R15 = 0")
        self.ins("F0 = DM(I1, M1)")
        self.ins("LCNTR = 16, DO R_L UNTIL LCE")
        self.ins("F8 = F0 * F4", "DM(I3, M2) = F15")
        self.ins("F9 = F0 * F5", "DM(I3, M2) = F15", "PM(I12, M10) = F8")
        self.ins("F10 = F0 * F6", "DM(I3, M2) = F15", "PM(I12, M10) = F9")
        self.ins("F11 = F0 * F7", "DM(I3, M2) = F15", "PM(I12, M10) = F10")
        self.ins("F0 = DM(I1, M1)", None, "PM(I12, M10) = F11", label="R_L")
        self.mark("LAYERS", "other")
        self.ins("F5 = 0.01")
        self.ins("I7 = TABLE")
        nloop = NL - 1 if o.skip_last else NL
        self.ins(f"LCNTR = {nloop}, DO LAYER UNTIL LCE")
        self.call_hook()
        self.phase_a("")
        self.phase_b_setup("")
        (self.phase_b_dual if o.dual_b else self.phase_b_simple)("")
        self.w_update("")
        self.ins("MODIFY(I7, M7)", label="LAYER")
        if o.skip_last:
            self.call_hook(NL - 1)
            self.phase_a("_Z")
            self.w_update("_Z")
        self.call_hook(NL)
        self.head()
        self.mark("EXIT", "other")
        self.ins("R0 = DM(WH)")
        self.ins("R1 = 128")
        self.ins("R0 = R0 XOR R1")
        self.ins("DM(WH) = R0")
        self.ins("BIT CLR MODE1 0x1E00000")
        self.ins("NOP")
        if alone:
            self.ins("RTS")
            self.mark("CODE_END", "other")
            self.ins("NOP")
        return "\n".join(out + self.lines) + "\n", lay


def generate(o: Opts, path=None, lay=None):
    """(source, layout, marks) of the core for options o in layout lay (default Layout(o): stage 2's)."""
    g = Gen(o)
    src, lay = g.build(lay)
    if path:
        with open(path, "w", newline="\n") as f:
            f.write(src)
    return src, lay, g.marks


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for o in (V1, BEST):
        p = os.path.join(here, f"nam_full_simd_{o.name}.asm")
        generate(o, p)
        print("wrote", p)
