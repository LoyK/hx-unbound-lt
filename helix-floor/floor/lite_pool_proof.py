#!/usr/bin/env python3
"""NAM_LITE_POOL's kernel switch, proved in the simulator (Phase 0 of "NAM Lite captures into the store": the
switch, every Lite variant, the proof). Offline; writes only the --out json.

The switch (nam_floor.py) moves the two addresses every Lite kernel reads its capture from (n_chk's `R1 = IR_FLAG` and
`R2 = IR_TOP`) from the stock User IR slots to the Lite pool at the top of each DSP's resource cache. This proves, per
Lite kernel:

  BYTES   the kernel built with the switch on differs from the one built with it off in exactly the two n_chk
          instruction words (the immediates), and off is the stock build;
  SAME    KernelCheck (or the variant's own bit-exact test) passes with the switch on, and every output word of every
          call equals the switch-off run's on the same captures and signals;
  WHERE   the captures are written by models of the two writers, not by the rig's set_ir (which follows nm.IR_TOP and
          would prove nothing): switch off, the stock DSP's 0xF0 store (flag DM 0x2AF982 + s, data top-down from
          0x2AFA02 + s * 0x800); switch on, the Lite feed's three 0x11 pushes (flag off, the 2,048 words ascending at
          CACHE_BASE + POOL_CAP + 128 + s * 0x800 in DSP order, flag on). A DECOY (another capture) sits in the
          other area at the same slot: if the kernel read the wrong area the bit-exact checks fail; and a read spy
          counts every core or DMA read in both areas: the wrong area must see none;
  EMPTY   (pair only) switch on, the capture only in the IR slot: the block stays silent, no load;
  TEAR    (pair only) switch on, a REPLACE of a playing number in the feed's order (flag off, half the data, the
          rest, flag on): the block plays the old capture, then silence (bit-exact the reference's silence), never
          loads a half-written slot, and after flag on loads the new capture and plays it bit for bit.

Cases (each runs in its own child with its flags; --mode picks the switch through NAM_LITE_POOL):
  pair     the Lite-only builds' A2 Lite (MIX_BASE_ENV: nam_floor5 PAIR / NOSENT): image for DSP 0 and DSP 1;
           pair and layers carry the kernel flags of the builder's "" and P mixes (build_floor2.mix_env), NAM_DIAG too
  imageL   the FN build's image L (fn6_relink: nam_floor5 SLOTS = 2 relinked), the A2 Lite on DSP 0 or 1 in Full
           builds, Amp list and Amp+Cab (same model 380, same kernel)
  insured  the insured one-slot Lite code F0L packs (fn6a_images variant "insured")
  (imageL, insured and f0l build with the FN Lite layout, build_floor2.FN_LITE_LAYOUT: PAIR + NOSENT, as the images
  stages of a --full build do; never the mixes' NAM_LB_B0 / NAM_DSP_COST)
  pedal    test_nam_pedal's run (NAM_PEDAL; the pedal's load reads with core reads)
  layers   test_nam_layers' run (NAM_LAYERS: Lite 16 / Lite 14, word 7)
  pedalL   test_nam_pedal's run on image L as NAM Full builds stage it (build_floor2.FN_LITE_LAYOUT +
           FN_IMAGE_L_FLAGS: NAM_PAIR, NAM_NOSENT, NAM_PEDAL, NAM_LAYERS): the insured two-slot relink at Full's
           table end, in the FN regions (fn6_relink's pins and rig). The pedal model and the refusals, bit for bit,
           through the insurance's entry and exit on the pedal's path
  layersL  test_nam_layers' run on that same image L: 16- and 14-layer captures (the layer skip), the limits'
           refusals and the pedal beside them
  f0l      F0L 13 and 14 PACKED as NAM Full builds stage them (build_floor2.FN_LITE_LAYOUT + FN_F0L_FLAGS: NAM_PAIR,
           NAM_NOSENT, NAM_LAYERS; fn6b_f0l.build_variant: the one-slot insured Lite cut into units and packed into
           DSP 0's dead runs; needs the FN6a kernel stage for its symbols): BYTES; then each variant's code loaded from
           its grow image (the run instructions decoded from fn6b_f0l.grow_image's normal words: the per-instruction
           merge Entry 5 carries) on F0L's placement (chunk + tail), 40 calls with two model / drive changes,
           against the one-slot insured reference (nam_floor5 SLOTS = 1 at its own placement, the variant's tables
           base) built and run in the same mode: every output word equal (REF), and SAME / WHERE as above across
           the modes. No KernelCheck: with one slot its second-instance step cannot pass (by design).

usage: lite_pool_proof.py --all [--cases a,b] [--jobs N]
       lite_pool_proof.py --case pair --mode pool --out x.json        (one child)
"""
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

BASE = dict(NAM_KERNEL="nam_floor5", NAM_MAX_BLOCKS="16")
PAIR = dict(BASE, NAM_DIAG="1", NAM_PAIR="1", NAM_NOSENT="1", NAM_LB_B0="2", NAM_DSP_COST="3250")   # the mixes' kernel flags
FN_LITE = dict(BASE, NAM_PAIR="1", NAM_NOSENT="1")      # BASE + build_floor2.FN_LITE_LAYOUT (checked in main)
CASES = {
    "pair": PAIR,
    "imageL": FN_LITE,
    "insured": FN_LITE,
    "pedal": dict(PAIR, NAM_PEDAL="1"),
    "layers": dict(PAIR, NAM_PEDAL="1", NAM_LAYERS="1"),
    # image L's kernel in the NAM Full builds (case_image_l asserts it is build_floor2's: the layout + the switches)
    "pedalL": dict(FN_LITE, NAM_PEDAL="1", NAM_LAYERS="1"),
    "layersL": dict(FN_LITE, NAM_PEDAL="1", NAM_LAYERS="1"),
    "f0l": dict(FN_LITE, NAM_LAYERS="1"),              # F0L's kernel there (check_fn_lite: FN_F0L_FLAGS)
}


def check_fn_lite():
    """FN_LITE is BASE + the images stages' layout (build_floor2.FN_LITE_LAYOUT), without the mixes' cost keys; the
    f0l case adds F0L's kernel switches (build_floor2.FN_F0L_FLAGS)."""
    import build_floor2 as bf2
    assert {k: v for k, v in FN_LITE.items() if k not in BASE} == bf2.FN_LITE_LAYOUT, (FN_LITE, bf2.FN_LITE_LAYOUT)
    assert not {"NAM_LB_B0", "NAM_DSP_COST", "NAM_COST"} & set(FN_LITE), FN_LITE
    assert CASES["f0l"] == dict(FN_LITE, **bf2.FN_F0L_FLAGS), (CASES["f0l"], bf2.FN_F0L_FLAGS)
STOCK_FLAG, STOCK_DATA = 0x2AF982, 0x2AFA02      # the stock 0xF0 store's addresses, sw:0017a459 (FINDINGS.md)
SPAN = 128 + 128 * 0x800


# ------------------------------------------------------------------ the two writers (independent of nm.IR_*)
def stock_write(sim, slot, words):
    """The stock DSP's 0xF0 store of User IR slot `slot` (1..128): data top-down, then the flag."""
    s = slot - 1
    for k, v in enumerate(words):
        sim.wr(STOCK_DATA + s * 0x800 + 0x7FF - k, v)
    for k in range(len(words), 2048):
        sim.wr(STOCK_DATA + s * 0x800 + 0x7FF - k, 0)
    sim.wr(STOCK_FLAG + slot - 1, 1)


def msg11(sim, offset, blob):
    """A 0x11 {key, offset, size} + blob as the DSP stores it: blob word j at CACHE_BASE + offset + j."""
    import nam_floor as nf
    for j, v in enumerate(blob):
        sim.wr(nf.CACHE_BASE + offset + j, v)


def feed_parts(slot, words):
    """The Lite feed's three pushes for store number `slot` (the store file in WAV order, sample 0 first): (offset,
    blob) for flag off, the data (reversed into DSP order: sample k at the slot's top - k), flag on."""
    import nam_floor as nf
    s = slot - 1
    w = list(words) + [0] * (2048 - len(words))
    return ((nf.POOL_CAP + s, [0]), (nf.POOL_CAP + 128 + s * 0x800, w[::-1]), (nf.POOL_CAP + s, [1]))


def feed_write(sim, slot, words):
    for off, blob in feed_parts(slot, words):
        msg11(sim, off, blob)


# ------------------------------------------------------------------ switch, spies, recording
def set_mode(mode):
    import nam_floor as nf
    nm = nf.nm
    nf.LITE_POOL = mode == "pool"
    nm.IR_FLAG, nm.IR_TOP = (nf.FLOOR_POOL_FLAG, nf.FLOOR_POOL_TOP) if mode == "pool" else (nf.FLOOR_IR_FLAG,
                                                                                            nf.FLOOR_IR_TOP)


class Spy:
    """Reads (core and DMA: both go through ssim.Sim.rd) in the stock IR area and in the pool; every rig call's
    output; the writers behind nm.set_ir."""

    def __init__(self, mode):
        import nam_floor as nf
        import ssim
        nm = nf.nm
        self.mode, self.reads = mode, {"ir": 0, "pool": 0}
        self.outs, self.h = [], hashlib.sha256()
        ir0, pool0 = STOCK_FLAG, nf.FLOOR_POOL_FLAG
        rd0 = ssim.Sim.rd
        reads = self.reads

        def rd(sim, a):
            if ir0 <= a < ir0 + SPAN:
                reads["ir"] += 1
            elif pool0 <= a < pool0 + SPAN:
                reads["pool"] += 1
            return rd0(sim, a)
        ssim.Sim.rd = rd
        call0 = nm.Rig.call
        spy = self

        def call(rig, inst, block, label):
            out = call0(rig, inst, block, label)
            spy.outs.append(hashlib.sha256(repr(out).encode()).hexdigest()[:12])
            spy.h.update(repr(out).encode())
            return out
        nm.Rig.call = call
        decoy = nm.variant(nf.nam_lite.placeholder(), 99)
        self.decoy = nf.nam_lite.ir_samples(decoy, None)

        def set_ir(sim, slot, words):
            if mode == "pool":
                feed_write(sim, slot, words)
                stock_write(sim, slot, spy.decoy)
            else:
                stock_write(sim, slot, words)
                feed_write(sim, slot, spy.decoy)
        nm.set_ir = set_ir

    def result(self):
        return dict(mode=self.mode, reads=dict(self.reads), calls=len(self.outs), sha=self.h.hexdigest(),
                    outs=self.outs)


# ------------------------------------------------------------------ BYTES
def words_of(asm, name="k.asm"):
    import sasm
    secs, _ = sasm.assemble(asm, name)
    return {(s.kind, s.addr + i): w for s in secs for i, w in enumerate(s.words)}


def expected_words():
    """The n_chk words, switch off and on: (off, on) per site."""
    import nam_floor as nf
    import sasm

    def one(line):
        secs, _ = sasm.assemble(f".section pm 0x1000\n    {line};\n", "x.asm")
        return secs[0].words[0]
    return {one(f"R1 = {nf.FLOOR_IR_FLAG:#x}"): one(f"R1 = {nf.FLOOR_POOL_FLAG:#x}"),
            one(f"R2 = {nf.FLOOR_IR_TOP:#x}"): one(f"R2 = {nf.FLOOR_POOL_TOP:#x}")}


def byte_diff(build):
    """build() -> asm text, called switch off and on. Returns the differing words, checked against expected_words."""
    set_mode("ir")
    a = words_of(build())
    set_mode("pool")
    b = words_of(build())
    set_mode("ir")
    assert a.keys() == b.keys(), "the switch moved or resized a section"
    diff = sorted((k, a[k], b[k]) for k in a if a[k] != b[k])
    exp = expected_words()
    bad = [d for d in diff if exp.get(d[1]) != d[2]]
    assert not bad, f"words that are not the two immediates: {[(hex(k[1]), hex(x), hex(y)) for k, x, y in bad]}"
    return dict(words=len(a), diff=[(k[0], hex(k[1]), hex(x), hex(y)) for k, x, y in diff])


# ------------------------------------------------------------------ the cases
def case_pair(mode):
    import nam_floor5 as n5
    nm = n5.nm
    res = dict(bytes=byte_diff(lambda: n5.build(inst_bounds=n5.RIG_BOUNDS)[0]))
    set_mode(mode)
    spy = Spy(mode)
    nm.MAX_STEADY = 60000
    asm, lay = n5.build(inst_bounds=n5.RIG_BOUNDS)
    nm.Rig, rig0 = n5.Rig, nm.Rig
    nm.REP = lay.rep
    try:
        k = nm.KernelCheck(asm, lay, n5.nam_lite.placeholder())
        k.run()
        res["kernelcheck"] = "PASS"
        res["main"] = spy.result()
        if mode == "pool":
            res["tear"] = tear(nm.KernelCheck(asm, lay, n5.nam_lite.placeholder()), n5)
            res["empty"] = empty_pool(asm, lay, n5)
    finally:
        nm.Rig = rig0
    return res


def tear(k, n5):
    """A REPLACE of A's number in the feed's order, a knob write after flag off (the block's check runs at once,
    as the periodic check would within SIGCHK_N calls)."""
    nm = n5.nm
    k.two_models_load()
    k.two_models_play()
    r, X, sim = k.rig, k.A, k.rig.sim
    loads = lambda: r.rep()[nm.REPW["R_LOADS"]]
    for b in range(4):
        k.play(X, "A before the replace")
    new = nm.variant(k.w, 21)
    off, data, on = feed_parts(X.model, n5.nam_lite.ir_samples(new, None))
    l0 = loads()
    msg11(sim, *off)
    X.knobs()
    X.pipe.cut()                                               # n_none on a playing block: n_cut, the tail fades
    sig = k.sig("T0", 12)
    for b in range(4):
        k.expect(X, sig[b], f"A, flag off {b}", None)          # the tail alone, then silence: the reference's
    half = len(data[1]) // 2
    msg11(sim, data[0], data[1][:half])                        # the slot's lower half (the header is at the top)
    for b in range(4, 8):
        X.knobs()
        k.expect(X, sig[b], f"A, half written {b}", None)
    msg11(sim, data[0] + half, data[1][half:])
    for b in range(8, 12):
        X.knobs()
        k.expect(X, sig[b], f"A, written, flag still off {b}", None)
    assert loads() == l0, "a load while the flag was off"
    msg11(sim, *on)
    k.start(X, new, k.sig("T1", 24), "A, flag on")             # the next call loads (P_SIGN = 0 since n_none)
    for b in range(16):
        k.play(X, "A on the new capture")
    assert loads() == l0 + 1
    return "PASS: old -> silence (bit-exact) -> new (bit-exact), one load, none while the flag was off"


def empty_pool(asm, lay, n5):
    """Switch on, the capture only in IR slot 1 (stock store), nothing in the pool: A stays silent, no load."""
    nm = n5.nm
    rig = nm.Rig(asm, lay, seed=5)
    stock_write(rig.sim, 1, n5.nam_lite.ir_samples(n5.nam_lite.placeholder(), None))
    A = rig.inst("A", 0)
    A.knobs(model=1)
    import random
    rnd = random.Random(3)
    import ssim
    outs = [A.call([ssim.f2b(rnd.uniform(-0.5, 0.5)) for _ in range(16)], f"A empty {b}") for b in range(80)]
    assert rig.rep()[nm.REPW["R_LOADS"]] == 0, "a load from an empty pool"
    assert all(v in (0, 0x80000000) for o in outs for v in o), "sound from an empty pool"
    return "PASS: 80 calls, no load, all output words +-0"


def case_relinked(mode, variant):
    import fn6a_images as FI
    import fn6b_images as B6
    RL, n5 = FI.RL, FI.n5
    tb = B6.FULL_END

    def build():
        l6 = None
        if variant != "plain":
            _a, play = RL.relinked(tb, inst_bounds=n5.RIG_BOUNDS)
            l6 = FI.l6save_word(play)
        with FI.variant_source(variant, l6):
            return RL.relinked(tb, inst_bounds=n5.RIG_BOUNDS)[0]
    res = dict(bytes=byte_diff(build))
    set_mode(mode)
    spy = Spy(mode)
    ok, msg, _k = FI.kernel_check(tb, variant)
    assert ok, msg
    res["kernelcheck"] = "PASS"
    res["main"] = spy.result()
    return res


def case_test(mode, modname):
    import nam_floor5 as n5
    mod = __import__(modname)
    res = dict(bytes=byte_diff(lambda: n5.build(inst_bounds=n5.RIG_BOUNDS)[0]))
    set_mode(mode)
    spy = Spy(mode)
    mod.main()
    res["kernelcheck"] = "PASS"
    res["main"] = spy.result()
    return res


def case_f0l(mode):
    import fn6b_f0l as F
    import fn6b_images as B6
    ks = F.kernel_syms()
    out = {}
    for x in (13, 14):
        out[x] = byte_diff(lambda: F.build_variant(x, B6.KINDS, B6.ADOPT_SRC, tables_base=B6.TABLES_BASE[x],
                                                   ks=ks)["asm"])
    return dict(bytes=out)


def case_image_l(mode, modname):
    """modname's main() (test_nam_pedal / test_nam_layers) on image L as the NAM Full builds stage it: this process's
    kernel is build_floor2's image L (FN_LITE_LAYOUT + FN_IMAGE_L_FLAGS, no mix variable); nam_floor5.build gives the
    insured two-slot relink at Full's table end (fn6a_images' insurance, fn6_relink's pins), the rig is fn6_relink's
    (DMA into the FN regions) and the regions are the FN ones from main()'s build on (its rig and calls)."""
    import contextlib
    import build_floor2 as bf2
    import fn6a_images as FI
    import fn6b_images as B6
    RL, n5 = FI.RL, FI.n5
    names = ("NAM_PAIR", "NAM_NOSENT", "NAM_PEDAL", "NAM_LAYERS", "NAM_LB_B0", "NAM_DSP_COST")
    want = dict(bf2.FN_LITE_LAYOUT, **bf2.FN_IMAGE_L_FLAGS)
    assert {k: os.environ[k] for k in names if k in os.environ} == want, f"not image L's kernel variables {want}"
    assert not FI.fullnam_loaded(), "a FULLNAM module is loaded: image L would not relink"
    tb = B6.FULL_END
    build0, rig0 = n5.build, n5.Rig
    info = {}

    def image_l(inst_bounds=None):
        _a, play = RL.relinked(tb, inst_bounds=inst_bounds)
        l6 = FI.l6save_word(play)
        with FI.variant_source("insured", l6):
            asm, lay = RL.relinked(tb, inst_bounds=inst_bounds)
        info.update(slot_size=lay.slot_size, slots=[hex(s) for s in lay.slot], l6save=hex(l6),
                    added=lay.n_code + lay.n_cold - play.n_code - play.n_cold, pin={k: v for k, v in RL.PIN.items()})
        return asm, lay

    res = dict(bytes=byte_diff(lambda: image_l(n5.RIG_BOUNDS)[0]))
    set_mode(mode)
    spy = Spy(mode)
    with contextlib.ExitStack() as stack:
        def build(inst_bounds=None):                   # main()'s one build; then the FN regions, for its rig
            assert n5.build is build, "main() built twice"
            n5.build = build0                          # (relinked calls nam_floor5.build itself)
            out = image_l(inst_bounds)
            stack.enter_context(FI.fn6_regions())
            return out
        n5.build, n5.Rig = build, RL.Rig6
        try:
            __import__(modname).main()
        finally:
            n5.build, n5.Rig = build0, rig0
    assert info["slot_size"] == bf2.kernel_flags_want(bf2.FN_IMAGE_L_FLAGS)["SLOT"] and \
        info["added"] == FI.INS_INSTRUCTIONS, info
    res.update(kernelcheck="PASS", main=spy.result(), image_l=info)
    return res


class _F0LRig:
    """nam_floor5's rig on F0L's placement (made on first use: it needs nam_floor5): DMA allowed into the chunk region
    and the tail (every region with persistent items: under NAM_PAIR two, H4 and H4R), the call-list entry moved out
    of chunk 13 (nam_floor.Rig puts it at 0xB6000)."""
    cls = None

    @classmethod
    def get(cls):
        if cls.cls is None:
            import fn6b_f0l as F
            n5 = F.n5
            nm = n5.nm

            class RigF0L(n5.Rig):
                ENTRY = 0xB2F00

                def __init__(self, asm, lay, seed=1, **dma):
                    super().__init__(asm, lay, seed, **dma)
                    # the chunk and the tail (under PAIR the tail is H4 + H4R: FLAGREP's pinned home, fn6b_f0l._Regions)
                    self.allowed = [lay.claims()[0]] + [n5.REGIONS3[k] for k in ("CH", "H4", "H4R") if k in n5.REGIONS3]

                def inst(self, name, k):
                    return nm.Inst(self, name, 0xB3001 + 0x600 * k, 0x91001 + 0x200 * k, self.ENTRY + 0x40 * k,
                                   0x400000 + 0x10000 * k, self.lay.sdram_words())
            cls.cls = RigF0L
        return cls.cls


def f0l_models(sim):
    """The two captures the F0L runs play (Model 1, Model 9), through nm.set_ir (the Spy's writers)."""
    import nam_floor5 as n5
    nm = n5.nm
    nm.set_ir(sim, 1, n5.nam_lite.ir_samples(n5.nam_lite.placeholder(), None))
    nm.set_ir(sim, 9, n5.nam_lite.ir_samples(nm.variant(n5.nam_lite.placeholder(), 2), None))


def f0l_drive(inst, n=40, seed=7):
    """n calls of random input; Model 9 at n / 3, drive 0.62 and Model 1 at 2n / 3. -> every call's output."""
    import random
    import ssim
    rnd = random.Random(seed)
    out = []
    for c in range(n):
        if c == n // 3:
            inst.knobs(model=9)
        if c == 2 * n // 3:
            inst.knobs(drive=0.62, model=1)
        out.append(inst.call([ssim.f2b(rnd.uniform(-0.5, 0.5)) for _ in range(16)], f"call {c}"))
    return out


def f0l_ref(tables_base):
    """The one-slot insured reference (fn6a_images' insurance) at its own placement (rig bounds), its outputs. The
    save word is the INSURED layout's first spare R3 word: under NAM_LAYERS the insurance's 4 instructions move an
    item onto the plain layout's (in the other layouts the two are the same word, the same build)."""
    import fn6a_images as FI
    n5 = FI.n5
    nm = n5.nm
    s0 = n5.SLOTS
    n5.SLOTS = 1
    try:
        _a, play = n5.build(tables_base=tables_base, inst_bounds=n5.RIG_BOUNDS)
        with FI.variant_source("insured", FI.l6save_word(play)):
            _a, lay0 = n5.build(tables_base=tables_base, inst_bounds=n5.RIG_BOUNDS)
        l6save = FI.l6save_word(lay0)
        with FI.variant_source("insured", l6save):
            asm, lay = n5.build(tables_base=tables_base, inst_bounds=n5.RIG_BOUNDS)
    finally:
        n5.SLOTS = s0
    assert lay.alloc == lay0.alloc and lay.rg.free["R3"][0] == l6save and l6save not in lay.alloc.values(), \
        f"the insurance's save word {l6save:#x} is not a spare word of the insured layout"
    assert lay.n_code + lay.n_cold - play.n_code - play.n_cold == FI.INS_INSTRUCTIONS
    nm.REP = lay.rep
    r = n5.Rig(asm, lay, seed=3)
    f0l_models(r.sim)
    inst = r.inst("R", 0)
    inst.knobs(model=1)
    return f0l_drive(inst)


def f0l_packed(x, ks, seed=5):
    """F0L variant x (rig bounds) loaded from its grow image as Entry 5 carries it -> (outputs, instructions decoded).
    The chunk: the adopt source (zeros, FTAB, FSENT) as a whole adopt leaves it, random words past the copy."""
    import random
    import fn6b_f0l as F
    import fn6b_images as B6
    n5, nm, L = F.n5, F.nm, F.L
    v = F.build_variant(x, B6.KINDS, B6.ADOPT_SRC, tables_base=B6.TABLES_BASE[x], inst_bounds=n5.RIG_BOUNDS, ks=ks)
    img, src = F.grow_image(v, ks)
    lo, hi = v["chunk"]
    nm.REP = v["lay"].rep
    with F._Regions(lo):
        r = _F0LRig.get()(v["asm"], v["lay"], seed=seed)
    sim, code, n_dec = r.sim, F.code_words(v), 0
    for _name, _blk, a, k in v["runs"]:
        for p in range(a, a + k):
            _w, ws = F.pair_words(p)
            ins = L.unpack48([img.get(w, 0) for w in ws])[p & 1]
            if p in code:
                assert ins == code[p] == sim.pm[p], f"F0L{x}: the grow image's instruction at {p:#x} != the assembled"
                n_dec += 1
            sim.pm[p] = ins
    for a in range(F.TAIL0, v["tail"]["END"]):
        sim.dm[a] = img[a]
    rnd = random.Random(1000 + x)
    for k in range(hi - lo):
        sim.dm[lo + k] = src[k] if k < F.COPY_N else rnd.getrandbits(32)
    assert sim.dm[v["fsent"]] == (v["kinds"].k_f0l13 if x == 13 else v["kinds"].k_f0l14)
    f0l_models(sim)
    inst = r.inst("F", 0)
    inst.knobs(model=1)
    return f0l_drive(inst), n_dec


def case_f0l(mode):
    """BYTES of both variants; then per variant the reference and the packed F0L, each under the Spy (reads counted
    per run). main: the packed F0Ls' outputs and reads (SAME / WHERE across the modes); ref_equal: F0L == reference."""
    import fn6b_f0l as F
    import fn6b_images as B6
    ks = F.kernel_syms()
    res = dict(bytes={x: byte_diff(lambda: F.build_variant(x, B6.KINDS, B6.ADOPT_SRC, tables_base=B6.TABLES_BASE[x],
                                                          ks=ks)["asm"]) for x in (13, 14)})
    set_mode(mode)
    spy = Spy(mode)
    # (no image F here: the sim loads only the grow image's code and tail words, never image F's live words)
    F.word_of = lambda a: 0
    outs, reads, ref_equal, ref_reads, n_dec = [], {"ir": 0, "pool": 0}, {}, {}, {}
    for x in (13, 14):
        r0 = dict(spy.reads)
        ref = f0l_ref(B6.TABLES_BASE[x])
        r1 = dict(spy.reads)
        got, n_dec[x] = f0l_packed(x, ks)
        r2 = dict(spy.reads)
        assert any(v for y in ref for v in y), "the reference played silence"
        ref_equal[x] = [c for c in range(len(ref)) if got[c] != ref[c]] == [] and len(got) == len(ref)
        ref_reads[x] = {k: r1[k] - r0[k] for k in r0}
        for k in reads:
            reads[k] += r2[k] - r1[k]
        outs += [hashlib.sha256(repr(o).encode()).hexdigest()[:12] for o in got]
    h = hashlib.sha256("".join(outs).encode()).hexdigest()
    res.update(main=dict(mode=mode, reads=reads, calls=len(outs), sha=h, outs=outs), ref_equal=ref_equal,
               ref_reads=ref_reads, decoded=n_dec,
               kernelcheck="not run (one slot); REF: every output word == the one-slot insured reference's")
    return res


def child(case, mode):
    import nam_floor as nf
    assert nf.LITE_POOL == (mode == "pool"), "NAM_LITE_POOL did not reach nam_floor"
    t = time.time()
    if case == "pair":
        res = case_pair(mode)
    elif case == "imageL":
        res = case_relinked(mode, "plain")
    elif case == "insured":
        res = case_relinked(mode, "insured")
    elif case == "pedal":
        res = case_test(mode, "test_nam_pedal")
    elif case == "layers":
        res = case_test(mode, "test_nam_layers")
    elif case == "pedalL":
        res = case_image_l(mode, "test_nam_pedal")
    elif case == "layersL":
        res = case_image_l(mode, "test_nam_layers")
    elif case == "f0l":
        res = case_f0l(mode)
    else:
        raise SystemExit(f"unknown case {case}")
    res["seconds"] = round(time.time() - t)
    return res


# ------------------------------------------------------------------ the parent
def run_all(cases, outdir, jobs):
    py = sys.executable
    todo = [(c, m) for c in cases for m in ("ir", "pool")]
    procs, done = {}, {}
    while todo or procs:
        while todo and len(procs) < jobs:
            c, m = todo.pop(0)
            env = {k: v for k, v in os.environ.items() if not k.startswith("NAM_")}
            env.update(CASES[c], NAM_LITE_POOL="1" if m == "pool" else "0", PYTHONUTF8="1")
            out = os.path.join(outdir, f"lite_pool_{c}_{m}.json")
            log = open(os.path.join(outdir, f"lite_pool_{c}_{m}.log"), "w")
            procs[(c, m)] = (subprocess.Popen([py, os.path.abspath(__file__), "--case", c, "--mode", m, "--out", out],
                                              env=env, cwd=HERE, stdout=log, stderr=subprocess.STDOUT), out, log)
        time.sleep(2)
        for key, (p, out, log) in list(procs.items()):
            if p.poll() is not None:
                log.close()
                done[key] = json.load(open(out)) if p.returncode == 0 and os.path.exists(out) else \
                    dict(error=f"rc {p.returncode}, see {log.name}")
                del procs[key]
                print(f"{key}: {'ok' if 'error' not in done[key] else done[key]['error']}", flush=True)
    verdict = {}
    for c in cases:
        a, b = done[(c, "ir")], done[(c, "pool")]
        if "error" in a or "error" in b:
            verdict[c] = a.get("error") or b.get("error")
            continue
        ma, mb = a["main"], b["main"]
        first = next((i for i, (x, y) in enumerate(zip(ma["outs"], mb["outs"])) if x != y), None)
        by = b["bytes"] if c == "f0l" else {"": b["bytes"]}
        verdict[c] = dict(
            bytes="; ".join(f"{x} {len(v['diff'])} of {v['words']} words differ: {v['diff']}" for x, v in by.items()),
            same=ma["sha"] == mb["sha"] and ma["calls"] == mb["calls"],
            calls=mb["calls"], first_diff=first, kernelcheck=(a["kernelcheck"], b["kernelcheck"]),
            reads_off=ma["reads"], reads_on=mb["reads"],
            where=ma["reads"]["pool"] == 0 and mb["reads"]["ir"] == 0 and ma["reads"]["ir"] > 0 and mb["reads"]["pool"] > 0,
            **{k: b[k] for k in ("tear", "empty") if k in b}, seconds=(a["seconds"], b["seconds"]))
        if c == "f0l":                           # the packed F0Ls against the one-slot reference, in both modes
            verdict[c].update(ref_equal=[a["ref_equal"], b["ref_equal"]], decoded=b["decoded"],
                              ref=all(all(d["ref_equal"].values()) for d in (a, b)))
    return verdict


def main(argv):
    if "--case" in argv:
        case, mode, out = (argv[argv.index(k) + 1] for k in ("--case", "--mode", "--out"))
        res = child(case, mode)
        json.dump(res, open(out, "w"))
        print(json.dumps({k: v for k, v in res.items() if k != "main"})[:3000])
        return 0
    check_fn_lite()
    cases = argv[argv.index("--cases") + 1].split(",") if "--cases" in argv else list(CASES)
    jobs = int(argv[argv.index("--jobs") + 1]) if "--jobs" in argv else 4
    outdir = argv[argv.index("--outdir") + 1] if "--outdir" in argv else os.path.join(HERE, "..", "..", "build_out")
    os.makedirs(outdir, exist_ok=True)
    v = run_all(cases, outdir, jobs)
    print(json.dumps(v, indent=1))
    ok = all(isinstance(x, dict) and x.get("same") and x.get("where") and x.get("ref", True) for x in v.values())
    print("LITE POOL PROOF:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
