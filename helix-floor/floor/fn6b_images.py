#!/usr/bin/env python3
"""FN6b images (B1..B3; the conditions S1, S2 and S4 are
asserts): the grow chains G13 / G14, the adopt sources, one DDR2 table block per F0L variant and FN6b's Blob 0
append: the pure functions fn6c_images builds and checks Blob 0 with. Offline; writes no file; reads no image.

Its builders run in a CLEAN process (no FULLNAM module: importing nam_full_floor breaks nam_floor5's relink).
Importing this module is pins-free and cheap: KINDS, TABLES_BASE, ADOPT_SRC, GROW_SRC, F0L_DISP
and the layout are constants fixed from sizes alone (layout()) and asserted against the measured sizes at build time,
so the kernel build (nam_full2_floor) can import them from a FULLNAM process.

Blob 0 (FN6a's append 0x29B495..0x29E613 kept word for word, except two places; then FN6b's items). The sizes are for
an image L with 190-word slots (the Full-only fallback's); with 192-word slots (NAM_PEDAL + NAM_LAYERS in image L, the
release and debug profiles; ROWS, selected by fn6a_images.IMAGE_L_SLOT) image L's tables are 2,820 words (the dead
words before chain F shrink: K_F, K_L and K_F0L14 stay), images F / L are 4,859 words each, and FN6a's append ends
8 words higher, at 0x29E61B, as does every FN6b item:
  FN6a's part   [Lite tables 2,812][dead][chain F][dead][chain L][chain F0L reserve 42 = G14's table, K_F0L14]
                [image F 4,855 (chain F's source: the six `CALL HVk` words NOPed)][image L 4,855]
  FN6b's part   [F0L13 tables 2,812][F0L14 tables 2,812]                         one block per variant
                [G13 source 3,221][G14 source 3,221]   = the grow runs in chain order (3,220) + the SENT source word
                [adopt 13 1,441][adopt 14 1,441]       = [1,296 zeros][FTAB 144][FSENT = the variant's kind]
                [G13's chain table 42]                 at K_F0L13 = fn6b_island.kind_f0l13(after)

Each F0L variant is fn6b_f0l.build_variant(x, KINDS, ADOPT_SRC, tables_base=TABLES_BASE[x]); its grow image keeps
image F's live words (fn6b_f0l.word_of: the image F the caller bound, the six HV sites NOP). fn6b_f0l's variant_diff /
tables_check assume one tables base, so the variants are built as a 2 x 2 (variant 13 / 14 x base 13 / 14): the
same-base pairs go through fn6b_f0l.variant_diff / tables_check unmodified; the cross-base pairs must
differ only in the positions that hold a DDR2 table address (6 code immediates, 24 tail words, 23 table
self-pointers), each by exactly the base delta. Those positions are the S1 pointer list: every value lies in the
variant's own table block, never in image L's or the sibling's.

The asserts (each named in its message; the tests mutate each):
  S1   each variant has its own table block at its own base, never image L's (36 internal-address words differ from
       image L's tables by offset, plus 23 self-pointers); every table pointer of a variant points into its own block;
       every internal address in a block lies in its variant's chunk or the tail.
  S2   chain F's source (decoded from the built Blob 0) holds NOP at all six HV sites, every other word of image F
       as the image F built before the HV NOPs; the F0L images hold no `CALL HVk` and NOP where no F0L code sits; F0L images are built on the
       same image F (fn6b_f0l.word_of == the staged Entry 2's power-on words, HV NOPs applied).
  S4   every Blob 0 item (Full's table, image L's tables, both F0L table blocks, the four chain tables, images F / L,
       both grow sources, both adopt sources) pairwise disjoint, inside the cap, tiling the append with only named
       zero pads; every decoded TCB source range inside the one item it must read; the adopt TCB's source = its
       adopt item; KINDS / ADOPT_SRC / TABLES_BASE never the placeholders (fn6b_island.KINDS_PLACEHOLDER,
       fn6b_f0l.ADOPT_SRC_PLACEHOLDER 0x2C0000 / 0x2C0600 lies past the cap 0x2AF64C) nor the stale snapshot values (STALE_ADOPT).
  B1   chain coverage decoded from the built Blob 0 words (FN6a's method, extended to the grows): each chain's
       TCBs walked from its kind along CP (EM = IM = 1, last CP 0, zero pad), applied from two start states (the
       other image, garbage): exactly its run set, exactly its image, nothing else (but the TCB copy at SCR).
  B3   round trips F -> F0L14 -> F0L13 -> L -> F and F0L -> F (both variants), x1 and x20, decoded from the built
       Blob 0, from two start states (power-on F; F with garbage in the tail outside the slots and in FN SAVE): 0
       words differ over image F's chain-covered words; image F's live words untouched by every grow; the tail
       outside the slots "don't care" (reported).
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
os.environ.setdefault("NAM_MAX_BLOCKS", "16")
import fn6a_images as FI6  # noqa: E402  (FN6a's append, chains, entries, boot words)
import fn6b_island as BI   # noqa: E402  (kinds, grow geometry, chain helpers, check_grow_chain)
import fn6b_f0l as F       # noqa: E402  (B0: build_variant, grow_image, check_image, variant_diff, tables_check)

L, pa, l6ia = FI6.L, FI6.pa, FI6.l6ia

# ================================================================== constants (pins-free; asserted at build time)
FULL_END = 0x29B495                          # Full's table end = FN6a's append start = image L's tables base
# One row per slot size of the staged image L: (image L's tables end, FN6a's append end). With 192-word slots (image L
# built with NAM_PEDAL / NAM_LAYERS) image L's tables end with the pedal's 8 words, and images F and L hold 4 more slot
# words each: FN6a's append, and every FN6b item after it, sits 8 words higher. The row is fn6a_images.IMAGE_L_SLOT's
# (the build's profile: 192, 190 in the Full-only fallback; fn6a_island), never this process's kernel switches: those are
# F0L's own (build_floor2.FN_F0L_FLAGS), not image L's.
ROWS = {190: (0x29BF91, 0x29E613),
        192: (0x29BF99, 0x29E61B)}
IMAGE_L_SLOT = FI6.IMAGE_L_SLOT
LITE_END, FN6A_END = ROWS[IMAGE_L_SLOT]      # image L's tables end; FN6a's append end
FN6A_APPEND_WORDS = FN6A_END - FULL_END      # 12,670 (12,678 with 192-word slots)
SLOTS = FI6.slot_span(IMAGE_L_SLOT)          # image L's slots (chain F / L's H4 run): 0xB7098..0xB7214 (0xB7218)
LITE_TABLES_WORDS = LITE_END - FULL_END      # image L's DDR2 tables: 2,812 (2,820)
TABLES_WORDS = 2812                          # each F0L variant's DDR2 tables (no NAM_PEDAL in F0L: no pedal words)
assert ROWS[190][0] - FULL_END == TABLES_WORDS, "image L's tables with 190-word slots are F0L's size"
CHAIN_SLOT, NT_MAX, SCR, SENT = BI.CHAIN_SLOT, BI.NT_MAX, BI.SCR, BI.SENT
GROW_RUNS = tuple(r for r in BI.GROW_RUNS_PLAN if r[0] != "SENT")   # the grow image's runs (3,220 words)
GROW_IMG_WORDS = sum(n for _, _, n in GROW_RUNS)                     # 3,220
GROW_SRC_WORDS = GROW_IMG_WORDS + 1                                 # + the SENT run's source word (the kind)
ADOPT_WORDS = F.COPY_N                                              # 1,441
CAP_END = FI6.BLOB0_BASE + FI6.BLOB0_CAP                            # 0x2AF64C
K_F, K_L = 0x29BFA0, 0x29BFD1                # FN6a's kinds (unchanged: B2)
assert all(FULL_END < le <= K_F for le, _e in ROWS.values()), \
    "image L's tables reach past K_F: the kinds (the Full kernel's Entry 2 holds them) would move"
K_F0L14 = BI.K_F0L14_FN6A                    # FN6a's F0L reserve 0x29BFFB
F0L_DISP = BI.F0L_DISP                           # LK1_PRE's first instruction, both variants (asserted)
assert F0L_DISP == getattr(BI, "F0L_DISP", F0L_DISP), "F0L_DISP differs from fn6b_island's (one source of truth)"
STALE_ADOPT = {13: 0x2A0000, 14: 0x2A0600}   # the stale snapshot's adopt sources (never to be used)
VARIANTS = (13, 14)


def layout(fn6a_end=None):
    """FN6b's Blob 0 items after FN6a's append (default: this row's FN6A_END), from sizes alone: {name: (first,
    words)}, K_F0L13 and FN6b's end."""
    seg, a = {}, FN6A_END if fn6a_end is None else fn6a_end
    for name, n in (("tables_13", TABLES_WORDS), ("tables_14", TABLES_WORDS), ("grow_13", GROW_SRC_WORDS),
                    ("grow_14", GROW_SRC_WORDS), ("adopt_13", ADOPT_WORDS), ("adopt_14", ADOPT_WORDS)):
        seg[name] = (a, n)
        a += n
    k13 = BI.kind_f0l13(a)
    assert k13 >= a
    seg["pad_13"] = (a, k13 - a)
    seg["chain_G13"] = (k13, CHAIN_SLOT)
    return seg, k13, k13 + CHAIN_SLOT


_SEG, _K13, FN6B_END = layout()
KINDS = BI.Kinds(K_F, K_L, _K13, K_F0L14)
K_F0L13 = KINDS.k_f0l13                                            # 0x2A2077 / 0x2A207F (asserted below)
TABLES_BASE = {x: _SEG[f"tables_{x}"][0] for x in VARIANTS}
GROW_SRC = {x: _SEG[f"grow_{x}"][0] for x in VARIANTS}
ADOPT_SRC = {x: _SEG[f"adopt_{x}"][0] for x in VARIANTS}
KIND = {13: KINDS.k_f0l13, 14: KINDS.k_f0l14}
# the layout per row: (K_F0L13, the F0L table blocks, the adopt sources, FN6b's end)
LAYOUT_ROWS = {190: (0x2A2077, {13: 0x29E613, 14: 0x29F10F}, {13: 0x2A1535, 14: 0x2A1AD6}, 0x2A20A1),
               192: (0x2A207F, {13: 0x29E61B, 14: 0x29F117}, {13: 0x2A153D, 14: 0x2A1ADE}, 0x2A20A9)}


def layout_row(slot_size):
    """LAYOUT_ROWS' tuple for the row of `slot_size`, computed by layout() from that row's FN6a end."""
    seg, k13, end = layout(ROWS[slot_size][1])
    return (k13, {x: seg[f"tables_{x}"][0] for x in VARIANTS}, {x: seg[f"adopt_{x}"][0] for x in VARIANTS}, end)


assert all(layout_row(n) == LAYOUT_ROWS[n] for n in ROWS) and set(ROWS) == set(LAYOUT_ROWS) == set(FI6.SLOT_END), \
    "the layout moved"
assert (K_F0L13, TABLES_BASE, ADOPT_SRC, FN6B_END) == LAYOUT_ROWS[IMAGE_L_SLOT], "the layout moved"
FN6B_APPEND_WORDS = FN6B_END - FN6A_END                            # 14,990 (either row)
assert FN6B_APPEND_WORDS == 14990
HEADROOM = CAP_END - FN6B_END                                      # 54,699 (54,691 with 192-word slots)


def check_layout_inputs(kinds=KINDS, adopt_src=ADOPT_SRC, tables_base=TABLES_BASE):
    """S4 / S1 (inputs): no placeholder, no stale value, every address inside Blob 0's cap; no variant's tables base
    is image L's."""
    BI.check_kinds(kinds)
    assert kinds != BI.KINDS_PLACEHOLDER, "S4: the kinds are fn6b_island's placeholders"
    for x in VARIANTS:
        a = adopt_src[x]
        assert a not in (F.ADOPT_SRC_PLACEHOLDER[x], STALE_ADOPT[x]), \
            f"S4: adopt source {x} {a:#x} is a placeholder / the stale pickle's value"
        assert FI6.BLOB0_BASE <= a and a + ADOPT_WORDS <= CAP_END, f"S4: adopt source {x} {a:#x} outside Blob 0's cap"
        tb = tables_base[x]
        assert tb != FULL_END, f"S1: variant {x} linked at image L's tables base {tb:#x}"
        assert FI6.BLOB0_BASE <= tb and tb + TABLES_WORDS <= CAP_END, f"S1: tables {x} outside Blob 0's cap"
    assert tables_base[13] != tables_base[14], "S1: the variants share a table block"
    return True


# ================================================================== Blob 0's words
class Blob:
    """Blob 0 words by DDR2 address over [lo, lo + len(words))."""

    def __init__(self, lo, words):
        self.lo, self.w = lo, list(words)

    def __getitem__(self, a):
        assert self.lo <= a < self.lo + len(self.w), f"DDR2 {a:#x} outside the blob words"
        return self.w[a - self.lo]

    def __setitem__(self, a, v):
        assert self.lo <= a < self.lo + len(self.w), f"DDR2 {a:#x} outside the blob words"
        self.w[a - self.lo] = v

    def end(self):
        return self.lo + len(self.w)


# ================================================================== chains: decode and apply (from the built words)
def tcb_index(cp):
    d = cp - ((SCR + 5) & 0x7FFFF)
    assert d >= 0 and d % 6 == 0, f"a CP {cp:#x} not on a TCB of the copy at SCR"
    return d // 6


def decode_chain(blob, k):
    """One chain table at DDR2 k, walked from TCB 0 along CP: [(dst, n, src)] in chain order. Asserts
    EM = IM = 1, CP links in order, the last CP 0, the rest of the CHAIN_SLOT words zero."""
    tab = [blob[k + i] for i in range(CHAIN_SLOT)]
    out, j = [], 0
    while True:
        cp, em, ei, ic, im, ii = tab[6 * j: 6 * j + 6]
        assert em == 1 and im == 1 and ic > 0, f"chain {k:#x} TCB {j}: EM {em} IM {im} IC {ic}"
        out.append((ii, ic, ei))
        if cp == 0:
            break
        assert tcb_index(cp) == j + 1, f"chain {k:#x} TCB {j}: CP {cp:#x} is not TCB {j + 1}"
        j += 1
        assert j < NT_MAX, f"chain {k:#x}: more than NT_MAX TCBs"
    assert not any(tab[6 * (j + 1):]), f"chain {k:#x}: the pad is not zero"
    return out


def chain_set(runs):
    """The words a decoded chain writes; asserts no two runs overlap."""
    s = set()
    for dst, n, _ in runs:
        r = set(range(dst, dst + n))
        assert not (s & r), f"runs overlap at {min(s & r):#x}"
        s |= r
    return s


def apply_chain(mem, blob, k):
    """The island's swap / grow on a memory dict: TCB0 copies CHAIN_SLOT words from k to SCR, then the chain's TCBs
    are loaded FROM MEMORY (each one after the runs before it: a run that overwrote the copy would show) and their runs
    applied. Returns the set of words written (the copy included)."""
    w = set()
    for i in range(CHAIN_SLOT):
        mem[SCR + i] = blob[k + i]
        w.add(SCR + i)
    j = 0
    while True:
        cp, em, ei, ic, im, ii = (mem[SCR + 6 * j + t] for t in range(6))
        assert em == 1 and im == 1, f"TCB {j}: EM {em} IM {im}"
        for q in range(ic):
            mem[ii + q] = blob[ei + q]
            w.add(ii + q)
        if cp == 0:
            return w
        j = tcb_index(cp)
        assert j < NT_MAX


# ================================================================== image F (FN6b): S2
def hv_info():
    """{k: (PM, CALL word)}, the NOP word, {k: the normal words of the HV instruction}."""
    sites, nop = BI.hv_sites()
    return sites, nop, {k: F.instr_words(pm) for k, (pm, _c) in sites.items()}


def instr_at(img, pm, default=None):
    _a, ws = F.pair_words(pm)
    return L.unpack48([img[w] if w in img else default(w) for w in ws])[pm & 1]


def check_hv_image_f(img, sites, nop, ref=None):
    """S2 on an image F (chain F's source as decoded): NOP at all six sites; with ref (the image F built before the HV NOPs), every other
    instruction / word as ref's: the words that differ are exactly the HV instructions' changed words."""
    for k, (pm, call) in sorted(sites.items()):
        ins = instr_at(img, pm)
        assert ins == nop, f"S2: chain F's source holds {ins:#x} at HV{k} {pm:#x}, not NOP"
    if ref is None:
        return None
    diff = {a for a in img if img[a] != ref.get(a)}
    allowed = set()
    for k, (pm, call) in sites.items():
        _a, ws = F.pair_words(pm)
        p0, p1 = L.unpack48([img[w] for w in ws]), L.unpack48([ref[w] for w in ws])
        assert p0[1 - (pm & 1)] == p1[1 - (pm & 1)], f"S2: HV{k}'s partner instruction changed"
        assert p1[pm & 1] == call, f"S2: FN6a's image F does not hold CALL HV{k} at {pm:#x}"
        allowed |= {w for w in ws if img[w] != ref[w]}
    assert diff == allowed, f"B2: image F differs from FN6a's outside the HV words: {sorted(map(hex, diff - allowed))[:4]}"
    return sorted(diff)


# ================================================================== the variants (2 x 2) and S1
def build_variants(ks=None):
    """variant x at base b for x, b in 13 / 14: {(x, b): (v, grow image, adopt source)}."""
    ks = ks or F.kernel_syms()
    out = {}
    for x in VARIANTS:
        for b in VARIANTS:
            v = F.build_variant(x, KINDS, ADOPT_SRC, tables_base=TABLES_BASE[b], ks=ks)
            img, src = F.grow_image(v, ks)
            out[(x, b)] = (v, img, src)
    return out


def tables_of(v):
    t = F.data_words(v)[1]
    tb = v["tables_base"]
    assert sorted(t) == list(range(tb, tb + TABLES_WORDS)), \
        f"variant {v['x']}: its tables are not {TABLES_WORDS} words at {tb:#x}"
    assert v["lay"].ddr2_to == tb + TABLES_WORDS
    return t


def base_diff(va, vb, ia, ib, sa, sb):
    """One variant at two tables bases: every differing position holds a table address, differing by exactly the base
    delta, the first value inside the first base's block. Returns {"code": [pm], "tail": [nw], "table": [offset],
    "adopt": [offset]}."""
    tba, tbb = va["tables_base"], vb["tables_base"]
    d = tbb - tba
    inb = lambda val, tb: tb <= val < tb + TABLES_WORDS                         # noqa: E731
    ca, cb = F.code_words(va), F.code_words(vb)
    assert set(ca) == set(cb)
    code = sorted(p for p in ca if ca[p] != cb[p])
    for p in code:
        assert cb[p] - ca[p] == d and inb(ca[p] & 0xFFFFFFFF, tba) and (ca[p] & 0xFFFFFFFF) + d <= 0xFFFFFFFF, \
            f"S1: code {p:#x} differs between bases by {cb[p] - ca[p]:#x}, not a table-address immediate"
    cnw = {w for p in code for w in F.pair_words(p)[1]}
    assert set(ia) == set(ib)
    tail = sorted(a for a in ia if ia[a] != ib[a] and a not in cnw)
    for a in tail:
        assert ib[a] - ia[a] == d and inb(ia[a], tba), f"S1: grow word {a:#x} differs between bases, not a table address"
        assert F.TAIL0 <= a < BI.H4D, f"S1: a table address outside the tail at {a:#x}"
    ta, tb_ = tables_of(va), tables_of(vb)
    table = sorted(o for o in range(TABLES_WORDS) if ta[tba + o] != tb_[tbb + o])
    for o in table:
        assert tb_[tbb + o] - ta[tba + o] == d and inb(ta[tba + o], tba), f"S1: table word {o}: not a self-pointer"
    adopt = [o for o in range(ADOPT_WORDS) if sa[o] != sb[o]]
    assert not adopt, f"S1: the adopt source depends on the tables base at {adopt[:4]}"
    return dict(code=code, tail=tail, table=table, adopt=adopt)


INTERNAL = (0x80000, 0x100000)               # internal memory addresses (as values)
N_INTERNAL_VS_L = 36                         # S1: internal addresses differing from image L's


def check_table_block(x, words, li_tables):
    """S1 on one variant's table block (words by offset, as built or as read back from Blob 0): every internal-address
    word lies in variant x's chunk or the tail; every Blob 0 address word lies in x's own block (a self-pointer), never
    image L's tables or the sibling's; against image L's tables by offset exactly the self-pointers and 36 internal
    addresses differ. Returns {"self": [offsets], "internal": [offsets], "differ_vs_L": n}."""
    assert len(words) == TABLES_WORDS
    chunk = F.records()[x][1:]
    own = (TABLES_BASE[x], TABLES_BASE[x] + TABLES_WORDS)
    selfp, internal, dl = [], [], 0
    for o, w in enumerate(words):
        wl = li_tables[FULL_END + o]
        if INTERNAL[0] <= w < INTERNAL[1]:
            assert chunk[0] <= w < chunk[1] or F.TAIL0 <= w < BI.H4D,                 f"S1: F0L{x}'s table word {o} = {w:#x}: neither its chunk nor the tail (image L's homes?)"
        if FI6.BLOB0_BASE <= w < CAP_END:
            assert own[0] <= w < own[1], f"S1: F0L{x}'s table word {o} = {w:#x} points outside its own block"
            assert wl - FULL_END == w - own[0], f"S1: F0L{x}'s table word {o}: a pointer image L does not have"
            selfp.append(o)
        if w != wl:
            dl += 1
            if not FI6.BLOB0_BASE <= w < CAP_END:
                assert INTERNAL[0] <= w < INTERNAL[1] and INTERNAL[0] <= wl < INTERNAL[1],                     f"S1: table word {o} differs from image L's and is not an address"
                internal.append(o)
    assert len(internal) == N_INTERNAL_VS_L,         f"S1: {len(internal)} internal addresses differ from image L's tables (expected {N_INTERNAL_VS_L})"
    assert selfp and dl == len(selfp) + len(internal)
    return dict(self=selfp, internal=internal, differ_vs_L=dl)


def check_s1_blob(blob, vs, li_tables):
    """S1 on the BUILT Blob 0: each variant's block holds exactly its variant's tables, and passes
    check_table_block as read back."""
    out = {}
    for x in VARIANTS:
        t = tables_of(vs[(x, x)][0])
        got = [blob[TABLES_BASE[x] + o] for o in range(TABLES_WORDS)]
        out[x] = check_table_block(x, got, li_tables)
        assert got == [t[TABLES_BASE[x] + o] for o in range(TABLES_WORDS)], f"S1: Blob 0's block {x} != F0L{x}'s tables"
    return {x: len(v["internal"]) for x, v in out.items()}


def check_s1(vs, li_tables):
    """S1 on the production variants (x at its own base): the pointer positions (from base_diff) all point into the
    variant's own block; no word of its code (low 32 bits), grow image, adopt source or tables points into image L's
    tables or the sibling's block; by offset against image L's tables exactly the self-pointers + 36 internal
    addresses differ, each internal address in the variant's chunk or the tail."""
    pos = {}
    for x in VARIANTS:
        o = [b for b in VARIANTS if b != x][0]
        pos[x] = base_diff(vs[(x, x)][0], vs[(x, o)][0], vs[(x, x)][1], vs[(x, o)][1], vs[(x, x)][2], vs[(x, o)][2])
    assert {k: len(v) for k, v in pos[13].items()} == {k: len(v) for k, v in pos[14].items()}
    assert pos[13]["code"] == pos[14]["code"] and pos[13]["table"] == pos[14]["table"]
    assert pos[13]["code"] and pos[13]["tail"] and pos[13]["table"], "S1: no table pointer found (base_diff vacuous)"
    rng = {x: (TABLES_BASE[x], TABLES_BASE[x] + TABLES_WORDS) for x in VARIANTS}
    rng_l = (FULL_END, LITE_END)
    out = {}
    for x in VARIANTS:
        v, img, src = vs[(x, x)]
        assert v["tables_base"] == TABLES_BASE[x] != FULL_END, f"S1: variant {x} is not linked at its own block"
        t = tables_of(v)
        code = F.code_words(v)
        ptrs = [code[p] & 0xFFFFFFFF for p in pos[x]["code"]] + [img[a] for a in pos[x]["tail"]] + \
               [t[TABLES_BASE[x] + o] for o in pos[x]["table"]]
        assert all(rng[x][0] <= p < rng[x][1] for p in ptrs), f"S1: a table pointer of F0L{x} outside its own block"
        others = [rng_l, rng[[b for b in VARIANTS if b != x][0]]]
        allw = [w & 0xFFFFFFFF for w in code.values()] + list(img.values()) + list(src) + list(t.values())
        hit = [w for w in allw if any(lo <= w < hi for lo, hi in others)]
        assert not hit, f"S1: F0L{x} holds {len(hit)} words pointing into image L's / the other variant's tables " \
                        f"(first {hit[0]:#x})"
        tb = check_table_block(x, [t[TABLES_BASE[x] + o] for o in range(TABLES_WORDS)], li_tables)
        assert set(pos[x]["table"]) == set(tb["self"]), "S1: the self-pointers are not the base-dependent words"
        out[x] = dict(pointers=len(ptrs), self_pointers=len(tb["self"]), internal_vs_L=len(tb["internal"]),
                      differ_vs_L=tb["differ_vs_L"], block=(hex(rng[x][0]), hex(rng[x][1])))
    out["positions"] = {k: len(v) for k, v in pos[13].items()}
    return out


def check_same_base(vs, base):
    """B0's own asserts unmodified, on the pair (13, 14) built at one base: fn6b_f0l.variant_diff and tables_check
    (the 13 / 14 table words differ only by the chunk delta)."""
    v13, i13, s13 = vs[(13, base)]
    v14, i14, s14 = vs[(14, base)]
    vd = F.variant_diff(v13, v14, i13, i14, s13, s14)
    tc = F.tables_check(v13, v14, F.data_words(v13)[1])
    return dict(variant_diff=vd, tables=tc)


def sasm_first(v):
    """The dispatcher's first instruction (`R2 = K_F`) assembled on its own at F0L_DISP."""
    src = f".equ K_F, {KINDS.k_f:#x}\n.section pm {F0L_DISP:#x}\n    R2 = K_F;\n"
    secs, _ = F.sasm.assemble(src, "f0l_disp_first.asm")
    return [s_ for s_ in secs if s_.kind == "pm"][0].words[0]


def check_f0l_images(vs, sites, nop, ks):
    """B0's check_image on the production images; F0L_DISP fixed; the adopt TCB's source = the adopt item; FSENT =
    the kind; S2 in the grow images (no CALL HVk; NOP where no F0L code sits)."""
    out = {}
    for x in VARIANTS:
        v, img, src = vs[(x, x)]
        out[x] = F.check_image(v, img, ks)
        assert v["syms"]["F0L_DISP"] == F0L_DISP, f"F0L{x}: F0L_DISP {v['syms']['F0L_DISP']:#x}"
        first = sasm_first(v)
        assert instr_at(img, F0L_DISP, F.word_of) == first == F.code_words(v)[F0L_DISP],             f"S3: the grown word at F0L_DISP {F0L_DISP:#x} is not F0L{x}'s dispatcher's first instruction"
        tcb = v["tail"]["ADOPT_TCB"][0]
        assert img[tcb + 2] == ADOPT_SRC[x], f"S4: F0L{x}'s adopt TCB reads {img[tcb + 2]:#x}, not its adopt item"
        assert img[tcb + 3] == ADOPT_WORDS and img[tcb + 5] == v["chunk"][0] and v["chunk"][0] + ADOPT_WORDS - 1 == \
            v["fsent"]
        assert src[-1] == KIND[x] and len(src) == ADOPT_WORDS
        assert v["eq"]["K_F0L13"] == KINDS.k_f0l13 and v["eq"]["K_F0L14"] == KINDS.k_f0l14
        code = F.code_words(v)
        hv = {}
        for k, (pm, call) in sites.items():
            ws = F.instr_words(pm)
            if not all(w in img for w in ws):
                hv[k] = "not grown (live)"
                continue
            ins = instr_at(img, pm, F.word_of)
            assert ins != call, f"S2: F0L{x} holds CALL HV{k} at {pm:#x}"
            assert pm in code or ins == nop, f"S2: F0L{x} HV{k} {pm:#x}: no F0L code there and not NOP"
            hv[k] = "F0L code" if pm in code else "NOP"
        out[x]["hv_sites"] = hv
    return out


# ================================================================== the append (B1) and Blob 0
def grow_runs(x):
    """G_x's chain: the grow runs in order with their Blob 0 sources, then sentinel_run (the kind's source word)."""
    a, rr = GROW_SRC[x], []
    for name, dst, n in GROW_RUNS:
        rr.append((name, dst, n, a))
        a += n
    rr.append(BI.sentinel_run(a))
    assert a + 1 == GROW_SRC[x] + GROW_SRC_WORDS
    return rr


def fn6a_items():
    """FN6a's append items (blob0_plan_a from FN6a's sizes, asserted against its built words by the decode)."""
    plan = FI6.blob0_plan_a(FULL_END, LITE_END, SLOTS)
    assert (plan["K_F"], plan["K_L"], plan["K_F0L"], plan["end"]) == (K_F, K_L, K_F0L14, FN6A_END), "FN6a's plan moved"
    seg = plan["segments"]
    items = [("full_table", FULL_END - FI6.FULL_TABLE_WORDS, FI6.FULL_TABLE_WORDS),
             ("tables_L", *seg["lite_tables"]), ("pad_F", *seg["dead_F"]), ("chain_F", *seg["chain_F"]),
             ("pad_L", *seg["dead_L"]), ("chain_L", *seg["chain_L"]), ("chain_G14", *seg["chain_F0L"]),
             ("image_F", *seg["image_F"]), ("image_L", *seg["image_L"])]
    return plan, items


def items_all():
    _plan, items = fn6a_items()
    order = ("tables_13", "tables_14", "grow_13", "grow_14", "adopt_13", "adopt_14", "pad_13", "chain_G13")
    return items + [(n, *_SEG[n]) for n in order]


ZERO_PADS = ("pad_F", "pad_L", "pad_13")


def check_s4(items, blob, tcb_reads):
    """S4: the items pairwise disjoint, inside [BLOB0_BASE, CAP_END), tiling from Full's table to the end with only
    the named zero pads (all zero); every decoded TCB source range inside the one item it must read.
    tcb_reads: [(chain, src, n, item name)]."""
    byname = {n: (a, k) for n, a, k in items}
    srt = sorted(items, key=lambda t: t[1])
    for i, (n0, a0, k0) in enumerate(srt):                       # pairwise disjoint (all pairs, first)
        for n1, a1, k1 in srt[i + 1:]:
            assert a0 + k0 <= a1 or a1 + k1 <= a0 or not (k0 and k1),                 f"S4: Blob 0 items {n0} {a0:#x}+{k0} and {n1} {a1:#x}+{k1} overlap"
    for (n0, a0, k0), (n1, a1, k1) in zip(srt, srt[1:]):
        assert a0 + k0 == a1, f"S4: a gap between {n0} and {n1} (not a named pad)"
    assert srt[0][1] >= FI6.BLOB0_BASE and srt[-1][1] + srt[-1][2] <= CAP_END, "S4: an item outside Blob 0's cap"
    assert srt[-1][1] + srt[-1][2] == blob.end(), "S4: the blob words do not end with the last item"
    for n in ZERO_PADS:
        a, k = byname[n]
        assert not any(blob[a + i] for i in range(k)), f"S4: the pad {n} is not zero"
    for ch, src, n, want in tcb_reads:
        a, k = byname[want]
        assert a <= src and src + n <= a + k, f"S4: chain {ch} reads {src:#x}+{n} outside its item {want}"
    return dict(items=len(items), end=hex(srt[-1][1] + srt[-1][2]), headroom=CAP_END - (srt[-1][1] + srt[-1][2]))


def build_append(ref_words, img_f, vs):
    """FN6b's append words from Full's table end: FN6a's (the G14 slot and image F's HV words patched), then the
    FN6b items. Returns (Blob, {chain: runs as [(name, dst, n, src)]})."""
    plan, _items = fn6a_items()
    blob = Blob(FULL_END, list(ref_words) + [0] * FN6B_APPEND_WORDS)
    # image F's segment: chain F's source, with FN6b's image F (the HV words)
    for name, dst, n, src in plan["runs"]["F"]:
        for q in range(n):
            blob[src + q] = img_f[dst + q]
    runs = {"F": plan["runs"]["F"], "L": plan["runs"]["L"]}
    for x in VARIANTS:
        v, img, src = vs[(x, x)]
        t = tables_of(v)
        for a, w in t.items():
            blob[a] = w
        rr = grow_runs(x)
        for name, dst, n, s in rr[:-1]:
            for q in range(n):
                blob[s + q] = img[dst + q]
        blob[rr[-1][3]] = KIND[x]
        for q, w in enumerate(src):
            blob[ADOPT_SRC[x] + q] = w
        for j, w in enumerate(BI.chain_words(rr)):
            blob[KIND[x] + j] = w
        runs[f"G{x}"] = rr
    return blob, runs


# ================================================================== B1: chain coverage (FN6a's method, extended)
def expected_sets():
    plan, _ = fn6a_items()
    fset = set()
    for r in plan["runs"]["F"]:
        fset |= set(range(r[1], r[1] + r[2]))
    gset = {d + k for _n, d, n in BI.GROW_RUNS_PLAN for k in range(n)}
    return {"F": fset, "L": fset, "G13": gset, "G14": gset}


def chain_coverage(blob, imgs, kinds=KINDS, seed=11):
    """Each chain decoded from the built words: its run set tiles exactly the expected set (no overlap, no gap), and
    applied to two start states (the other image; garbage on every word) it leaves exactly its image on that set and
    writes nothing else but the TCB copy at SCR. imgs: {"F", "L", "G13", "G14": {word: value} incl. SENT}."""
    exp = expected_sets()
    k = {"F": kinds.k_f, "L": kinds.k_l, "G13": kinds.k_f0l13, "G14": kinds.k_f0l14}
    other = {"F": "L", "L": "F", "G13": "F", "G14": "F"}
    copy = set(range(SCR, SCR + CHAIN_SLOT))
    out = {}
    for c in ("F", "L", "G13", "G14"):
        runs = decode_chain(blob, k[c])
        s = chain_set(runs)
        assert s == exp[c], f"B1: chain {c} covers {len(s)} words, expected {len(exp[c])}: missing " \
                            f"{len(exp[c] - s)}, extra {len(s - exp[c])}"
        assert set(imgs[c]) == exp[c], f"B1: image {c} is not exactly its chain's set"
        rnd = random.Random(seed)
        for start in ("other", "garbage"):
            if start == "other":
                mem = dict(imgs[other[c]])
            else:
                mem = {a: rnd.getrandbits(32) for a in exp[c] | copy | set(imgs["F"])}
            before = dict(mem)
            w = apply_chain(mem, blob, k[c])
            assert w == exp[c] | copy, f"B1: chain {c} from {start}: writes != its set (+ the TCB copy)"
            bad = [a for a in exp[c] if mem[a] != imgs[c][a]]
            assert not bad, f"B1: chain {c} from {start} leaves {len(bad)} words != image {c}"
            chg = [a for a in before if a not in w and mem[a] != before[a]]
            assert not chg and set(mem) == set(before) | w
        out[c] = dict(tcbs=len(runs), words=len(s), runs=[(hex(d), n, hex(src)) for d, n, src in runs])
    return out


def check_grow_chains(blob, imgs, runs_plan):
    """The grow-chain list: fn6b_island.check_chains (F / L as FN6a's, G13 / G14 by check_grow_chain: GROW_ALLOWED; never
    EP0 / the unhook, the E words, FN state, FN SAVE, R2' but SENT, the span, H4D, L6SAVE) on the DECODED runs; plus
    no record chunk; the decoded runs = this module's plan AND = fn6b_island.GROW_RUNS_PLAN (every run, its
    destination and length: a short or dropped run fails here alone); the tail run = tail_layout()'s RUN, ending at
    L6SAVE (tail use measured from it, <= 888)."""
    dec = {}
    for c, k in (("F", K_F), ("L", K_L), ("G13", KINDS.k_f0l13), ("G14", KINDS.k_f0l14)):
        dec[c] = [(runs_plan[c][j][0], d, n, s) for j, (d, n, s) in enumerate(decode_chain(blob, k))]
        assert [r[1:] for r in dec[c]] == [r[1:] for r in runs_plan[c]], f"B1: chain {c}'s built TCBs != the expected runs"
    BI.check_chains(dec, KINDS, imgs, p=None)
    # the grow chains' runs against the fixed geometry, not only against runs_plan (a short or dropped
    # run in runs_plan would be in both): destinations and lengths = fn6b_island.GROW_RUNS_PLAN, in order
    want = [(d, n) for _nm, d, n in BI.GROW_RUNS_PLAN]
    t_end = BI.tail_layout()["END"]                  # L6SAVE: the tail run stops below it (written by Lite, not grown)
    use = {}
    for c in ("G13", "G14"):
        got = [(d, n) for _nm, d, n, _s in dec[c]]
        assert got == want, f"B2: grow {c}'s runs {[(hex(d), n) for d, n in got]} != GROW_RUNS_PLAN"
        for name, d, n, _s in dec[c]:
            for x, (_i0, lo, hi) in F.records().items():
                assert not (d < hi and lo < d + n), f"B2: grow {c} run {name} writes record {x}'s chunk"
        tail = [r for r in dec[c] if r[1] == BI.TAIL[0]]
        assert len(tail) == 1 and tail[0][2] == t_end - BI.TAIL[0], f"B2: grow {c}'s tail run {tail}"
        use[c] = tail[0][2]
        assert use[c] <= BI.TAIL[1] - BI.TAIL[0] == 888, f"B2: tail use {use[c]} > 888"
    assert use["G13"] == use["G14"]
    return dict(tail_use=use["G13"], tail_room=888)


# ================================================================== B3: round trips
def domain():
    """The words the round-trip model tracks: every chain's set, the copy at SCR, the whole H4 tail to H4D's end."""
    exp = expected_sets()
    return set().union(*exp.values()) | set(range(SCR, SCR + CHAIN_SLOT)) | set(range(BI.TAIL[0], 0xB73B8))


def round_trips(blob, img_f, vs, trips=(1, 20), seed=3):
    """B3 from two start states: "power-on" (image F, the tail outside the slots 0: stock's zero fill) and "used"
    (image F, garbage in the tail outside the slots, in FN SAVE / the copy at SCR and in H4D). Sequences F -> G14 ->
    G13 -> L -> F and F -> Gx -> F, x1 / x20, chains applied from the built words. After every grow: the words outside
    the grow's set (and the copy) unchanged, image F's live words inside it unchanged, the grow's set = its image.
    After every chain L: L's set = image L. At the end: 0 words differ from the start over image F's chain-covered
    words; the tail outside the slots is "don't care" (counted)."""
    dom = domain()
    fset = expected_sets()["F"]
    gset = expected_sets()["G13"]
    copy = set(range(SCR, SCR + CHAIN_SLOT))
    tail_out = set(range(BI.TAIL[0], BI.TAIL[1])) - set(range(*SLOTS))     # (H4D 0xB73B0.. is judged)
    dead = {x: F.run_words(vs[(x, x)][0]["runs"]) for x in VARIANTS}
    tl = {x: set(range(F.TAIL0, vs[(x, x)][0]["tail"]["END"])) for x in VARIANTS}
    gimg = {x: {**vs[(x, x)][1], SENT: KIND[x]} for x in VARIANTS}
    imgl = {d + q: blob[s + q] for name, d, n, s in fn6a_items()[0]["runs"]["L"] for q in range(n)}
    rnd = random.Random(seed)
    starts = {}
    m = {a: img_f.get(a, 0) for a in dom}
    h4d = set(range(BI.H4D, 0xB73B8))                                     # (power-on 0: stock's zero fill)
    assert all(a in img_f for a in dom - tail_out - h4d), "the domain has a word image F does not define"
    starts["power-on"] = m
    u = dict(m)
    for a in tail_out | copy | h4d:
        u[a] = rnd.getrandbits(32)
    starts["used"] = u
    seqs = {"F>G14>G13>L>F": ["G14", "G13", "L", "F"], "F>G14>F": ["G14", "F"], "F>G13>F": ["G13", "F"],
            "F>G13>G14>F": ["G13", "G14", "F"]}
    k = {"F": K_F, "L": K_L, "G13": KINDS.k_f0l13, "G14": KINDS.k_f0l14}
    out = {}
    for sn, s0 in starts.items():
        for qn, seq in seqs.items():
            for n in trips:
                mem = dict(s0)
                for _ in range(n):
                    for c in seq:
                        before = dict(mem)
                        w = apply_chain(mem, blob, k[c])
                        assert set(mem) == dom, f"B3 {sn} {qn}: chain {c} wrote outside the model's domain"
                        if c[0] == "G":
                            x = int(c[1:])
                            assert w == gset | copy, f"B3: grow {c} writes != its set (+ the TCB copy)"
                            moved = [a for a in dom if a not in w and mem[a] != before[a]]
                            assert not moved, f"B3 {sn} {qn}: grow {c} changed {len(moved)} words outside its set"
                            live = [a for a in gset if a not in dead[x] and a not in tl[x] and a != SENT
                                    and mem[a] != before[a]]
                            assert not live, f"B3 {sn} {qn}: grow {c} changed {len(live)} of image F's live words"
                            assert all(mem[a] == gimg[x][a] for a in gset), f"B3: after {c} the grown words != G{x}"
                        elif c == "L":
                            assert all(mem[a] == imgl[a] for a in fset), f"B3 {sn} {qn}: after L != image L"
                        else:
                            assert all(mem[a] == img_f[a] for a in fset), f"B3 {sn} {qn}: after F != image F"
                bad = [a for a in fset if mem[a] != img_f[a]]
                assert not bad, f"B3 {sn} {qn} x{n}: {len(bad)} words differ from image F over chain F's set"
                rest = [a for a in dom - fset - tail_out if mem[a] != s0[a]]
                assert not rest, f"B3 {sn} {qn} x{n}: {len(rest)} words outside chain F's set / the tail changed"
                dc = sum(1 for a in tail_out if mem[a] != s0[a])
                out[(sn, qn, n)] = dict(compared=len(fset), differ=0, tail_dont_care_changed=dc)
    return out
