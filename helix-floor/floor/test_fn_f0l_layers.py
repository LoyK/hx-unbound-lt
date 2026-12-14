#!/usr/bin/env python3
"""F0L with NAM_LAYERS: the one-slot Lite beside a Full on DSP 0 runs a light capture (16 or 14 layers) in its slot.
No image build, no device.

F0L's kernel is NAM_LAYERS + NAM_PAIR + NAM_NOSENT (no NAM_PEDAL), insured, less the three report counters
(fn6b_f0l.REP_TRIM). Block 3's dead runs hold 1,135 instructions and that kernel's hot code is 1,135: it fits only
with the counters out (11) and with LAYER_TRIM's B3 save / restore out (2), which a source without NAM_PEDAL keeps at
SAVE + 34 (SAVE + 36 with it).

- test_layer_trim_anchors: nam_floor5.layer_trim for both sources: B3's save and restore are found exactly once at
  SAVE + 34 without NAM_PEDAL and at SAVE + 36 with it (never at the other's), the NAM_PEDAL tuple is the literal it
  always was, and a NAM_LAYERS source names B3 nowhere. The insurance's three anchors (fn6a_images.INS_PATCHES) are
  found exactly once in the NAM_LAYERS source without NAM_PEDAL, and the insured source saves L6 before it zeroes
  it and restores it before the one exit.
- test_f0l_layers_pack: F0L 13 / 14 build and pack: hot 1,135 / cold 256 / dispatcher 76, Block 3 exactly full
  (H1 539, H2 540, LKB 56), Block 0 one spare; REP 0xB734C, 865 persistent words (the items take 741: SLOT0 is 192
  words), the grow's tail run 874, FSENT the chunk's last word, L6SAVE a tail data word (no Block 3 word); the
  insurance adds 4 instructions; the tables are 2,812 words; both variants the same. With the counters kept
  (REP_TRIM off) Block 3 is refused by 11.
- test_f0l_layers_s1: S1 (fn6b_images.check_s1, check_table_block, check_same_base: unchanged) on the 2 x 2 variants
  against the tables of an image L built with NAM_PEDAL + NAM_LAYERS (+ NAM_PAIR + NAM_NOSENT): by offset exactly the
  self-pointers and 36 internal addresses differ, the pedal's table (8 words) is past F0L's 2,812. The grow images
  are built over a zero image F (the words S1 reads are F0L's own) and pass fn6b_f0l.check_image.
- test_f0l_layers_bit_exact: each packed variant, loaded from its grow image on F0L's placement, against the one-slot
  insured reference at its own placement: every output word equal, on a full capture, a 16-layer and a 14-layer one,
  with the block's limit none, 16 and 14, and with the two refusals (a full capture on a 16-layer block, a 16-layer
  capture on a 14-layer block: the no-capture path, under 2,000 instructions a call; its output words equal the
  reference's and are not asserted zero). The light captures cost fewer instructions a call than the full one. And the
  same calls on the same reference built WITHOUT NAM_LAYERS (all 23 layers computed): every output word equal.
- test_layers_image_l_kernel_check: KernelCheck (bit-exact, the rig bounds) on the insured two-slot image L built from
  the same NAM_LAYERS source without NAM_PEDAL (F0L has one slot: KernelCheck's second-instance step cannot run on it).
- test_other_builds_identical: the kernels this does not touch are word for word a base commit's (the commit the
  environment variable FN_LAYERS_BASE names; without it the test is skipped: no commit id is kept here): the default
  and the NAM_PAIR F0L 13 / 14 (the counters out and kept) and image L, and the NAM_PEDAL + NAM_LAYERS image L and
  kernel source.

Every build runs in a child process (nam_floor5 reads its switches at import) with no NAM_* variable but
NAM_MAX_BLOCKS 16 and the flags named.
usage: python test_fn_f0l_layers.py [-k name]"""
import json
import os
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("FN_LAYERS_BASE")                 # the base commit of test_other_builds_identical; unset: skipped
PAIR = dict(NAM_PAIR="1", NAM_NOSENT="1")
LAYERS = dict(PAIR, NAM_LAYERS="1")                     # F0L's kernel
PEDAL = dict(PAIR, NAM_PEDAL="1")
PEDAL_LAYERS = dict(PAIR, NAM_PEDAL="1", NAM_LAYERS="1")  # image L's kernel
TAIL, N_PERSIST, TAIL_RUN, REP, FLAGREP, L6SAVE = 0xB7038, 865, 874, 0xB734C, 0xB733C, 0xB73A2
ROOM = {"H1": 539, "H2": 540, "LKB": 56, "LK1_PRE": 96, "IO_WRNG": 127, "LKA_SEND": 69, "W_LIST": 41}
BLOCK3 = ("H1", "H2", "LKB")
SIZES = dict(n_hot=1135, n_cold=256, n_disp=76)
TABLES_WORDS, N_INTERNAL_VS_L, PTAB_WORDS = 2812, 36, 8
# LAYER_TRIM for a NAM_PEDAL source, as it was before the source without NAM_PEDAL had its own B3 word
TRIM_PEDAL = [["    DM(SAVE + 36) = B3;\n", ""], ["    B3 = DM(SAVE + 36);\n", ""],
              ["    L0 = 0; L1 = 0; L2 = 0; L3 = 0; L4 = 0; L5 = 0;\n    L8 = 0; L9 = 0; L10 = 0; L11 = 0;\n",
               "    L0 = 0; L1 = 0; L2 = 0; L4 = 0; L5 = 0;\n    L8 = 0; L9 = 0;\n"]]

_HEAD = r'''
import json, os, sys
here, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, here)
os.chdir(here)
import fn6a_images as FI, fn6b_f0l as F, fn6b_images as GI, fn6b_island as BI, nam_floor5 as n5, nam_pedal as npd
res = dict(flags=dict(PAIR=n5.PAIR, NOSENT=n5.NOSENT, PEDAL=n5.PEDAL, LAYERS=n5.LAYERS),
           src=[os.path.dirname(os.path.abspath(m.__file__)) for m in (FI, F, n5)])
def done():
    with open(out, "w") as f:
        json.dump(res, f)
'''


def child(code, flags, floor=HERE, args=(), timeout=1800):
    """Run `code` in a child in `floor` with `flags`; returns its json. Raises with the child's output on a failure."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_", "FN6"))}
    env.update(NAM_MAX_BLOCKS="16", PYTHONUTF8="1", **flags)
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "res.json")
        p = subprocess.run([sys.executable, "-c", _HEAD + code, floor, out, *args], env=env, cwd=floor,
                           capture_output=True, text=True, timeout=timeout)
        if p.returncode:
            raise AssertionError(f"child ({' '.join(sorted(flags)) or 'default'}) in {floor} failed:\n"
                                 f"{(p.stdout + p.stderr)[-3000:]}")
        with open(out) as f:
            res = json.load(f)
    want = os.path.normcase(os.path.abspath(floor))
    assert all(os.path.normcase(d) == want for d in res["src"]), f"the child imported {res['src']}, not {floor}"
    got = {k for k, v in res["flags"].items() if v}
    assert got == {k[4:] for k in flags}, f"the child's kernel is {sorted(got)}, not {sorted(flags)}"
    return res


# ------------------------------------------------------------------ the anchors
_SRC = r'''
import re
src = n5.kernel_src()
res.update(trim={str(p): [list(x) for x in n5.layer_trim(p)] for p in (True, False)},
           trim_here=[list(x) for x in n5.LAYER_TRIM],
           b3_lines=re.findall(r"[^\n]*\bB3\b[^\n]*", src),
           found={str(p): [src.count(a) for a, _b in n5.layer_trim(p)] for p in (True, False)},
           ins=[src.count(a) for a, _b in FI.INS_PATCHES], ins_is=FI.INS_PATCHES == FI.ins_patches(n5.PEDAL, n5.LAYERS),
           ins_default=FI.INS_PATCHES == (FI.INS_ENTRY, FI.INS_MIX, FI.INS_EXIT), exits=src.count("RTS (LR)"))
isrc = FI.insured_src(src, 0xB73A2)
res.update(l6=[isrc.count("DM(L6SAVE) = L6;"), isrc.count("L6 = 0;"), isrc.count("L6 = DM(L6SAVE);"),
               isrc.count("L5 = 0;") - src.count("L5 = 0;")],
           order=isrc.index("DM(L6SAVE) = L6;") < isrc.index("L6 = 0;") < isrc.index("L6 = DM(L6SAVE);")
           < isrc.index("RTS (LR)"),
           exit=isrc[isrc.index("L6 = DM(L6SAVE);") - 120:isrc.index("L6 = DM(L6SAVE);") + 100])
done()
'''


def test_layer_trim_anchors():
    got = {name: child(_SRC, flags) for name, flags in (("PAIR", PAIR), ("PEDAL", PEDAL), ("LAYERS", LAYERS),
                                                        ("PEDAL_LAYERS", PEDAL_LAYERS))}
    for name, r in got.items():
        assert r["trim"]["True"] == TRIM_PEDAL, f"{name}: layer_trim(NAM_PEDAL) changed: {r['trim']['True']}"
        assert r["trim"]["False"] == [[a.replace("SAVE + 36", "SAVE + 34"), b] for a, b in TRIM_PEDAL], r["trim"]
        pedal = "PEDAL" in name
        assert r["trim_here"] == r["trim"][str(pedal)], f"{name}: LAYER_TRIM is not this source's"
        assert r["exits"] == 1 and r["l6"] == [1, 1, 1, 1] and r["order"], f"{name}: the insurance {r['l6']}"
        assert r["ins"] == [1, 1, 1] and r["ins_is"], f"{name}: the insurance's anchors found {r['ins']} times"
    # without NAM_LAYERS: the source's own anchors once each, the other source's B3 word nowhere
    for name, mine, other in (("PAIR", "False", "True"), ("PEDAL", "True", "False")):
        r = got[name]
        assert r["found"][mine] == [1, 1, 1], f"{name}: LAYER_TRIM's anchors found {r['found'][mine]} times"
        assert r["found"][other][:2] == [0, 0], f"{name}: the other source's B3 word is here {r['found'][other]}"
        assert len(r["b3_lines"]) == 2, f"{name}: B3 is named in {r['b3_lines']}"
    assert got["PAIR"]["ins_default"] and not got["PEDAL"]["ins_default"]
    # with it: B3 is named nowhere, every anchor is gone, the exit zeroes only L8 / L9 before L6's restore
    for name in ("LAYERS", "PEDAL_LAYERS"):
        r = got[name]
        assert r["b3_lines"] == [], f"{name}: B3 is still named: {r['b3_lines']}"
        assert r["found"]["True"] == r["found"]["False"] == [0, 0, 0], r["found"]
        assert "    L8 = 0; L9 = 0;\n    L6 = DM(L6SAVE);" in r["exit"], r["exit"]
    assert "B0 = DM(SAVE + 30);" in got["LAYERS"]["exit"] and "B0 = DM(SAVE + 33);" in got["PEDAL_LAYERS"]["exit"]
    print("  B3's save / restore: SAVE + 34 without NAM_PEDAL, SAVE + 36 with it, once each; no B3 under NAM_LAYERS; "
          "the insurance's anchors once each in all four sources")


# ------------------------------------------------------------------ the pack
_F0L = r'''
import re
ks = F.kernel_syms()
def facts(v):
    lay = v["lay"]
    t = F.data_words(v)[1]
    return dict(n_hot=v["n_hot"], n_cold=v["n_cold"], n_disp=v["n_disp"], pm_used=v["pm_used"],
                room={r[0]: r[3] for r in v["runs"]}, block={r[0]: r[1] for r in v["runs"]}, rep=v["syms"]["REP"],
                n_persist=v["n_persist"], tail_run=list(v["tail"]["RUN"]), tail_end=v["tail"]["END"],
                used=max(lay.rg.free[r][0] for r in F.PERSIST_REGIONS) - F.TAIL0, items=v["items"],
                l6save=v["l6save"], fsent=v["fsent"], chunk=list(v["chunk"]), ch_free=list(lay.rg.free["CH"]),
                slot_size=lay.slot_size, tables=len(t), tables_at=[min(t), v["tables_base"]],
                ddr2=lay.ddr2_to - v["tables_base"], b3=len(re.findall(r"\bB3\b", v["asm"])),
                l6=[v["asm"].count(s) for s in ("DM(L6SAVE) = L6", "L6 = DM(L6SAVE)")],
                s_lend="S_LEND" in v["syms"], rep_dropped=v["rep_dropped"], lay_code=[lay.n_code, lay.n_cold],
                pm_spans=[[s.addr, len(s.words)] for s in v["secs"] if s.kind == "pm"])
for x in (13, 14):
    v = F.build_variant(x, ks=ks)
    res["F0L%d" % x] = facts(v)
    with F._Regions(v["chunk"][0]), F.trimmed_source():        # the same Lite without the insurance
        _a, play = n5.build(tables_base=v["tables_base"])
    res["F0L%d" % x]["plain_code"] = [play.n_code, play.n_cold]
F.REP_TRIM = False
try:
    F.build_variant(13, ks=ks)
    res["untrimmed"] = "packs"
except AssertionError as e:
    res["untrimmed"] = str(e)[:200]
done()
'''
_F0L_CACHE = []


def f0l():
    if not _F0L_CACHE:
        _F0L_CACHE.append(child(_F0L, LAYERS))
    return _F0L_CACHE[0]


def test_f0l_layers_pack():
    res = f0l()
    for k in ("F0L13", "F0L14"):
        r = res[k]
        assert {f: r[f] for f in SIZES} == SIZES, f"{k}: {[r[f] for f in SIZES]}"
        assert r["room"] == ROOM, f"{k}: the runs {r['room']}"
        b3 = [n for n, b in r["block"].items() if b == 3]
        assert sorted(b3) == sorted(BLOCK3)
        assert all(r["pm_used"][n] == ROOM[n] for n in BLOCK3), f"{k}: Block 3 is not exactly full: {r['pm_used']}"
        assert sum(ROOM[n] for n in BLOCK3) - r["n_hot"] == 0
        room0 = sum(n for name, n in ROOM.items() if name not in BLOCK3)
        assert room0 - r["n_cold"] - r["n_disp"] == 1 == room0 - sum(r["pm_used"][n] for n in ROOM if n not in BLOCK3)
        assert r["rep"] == REP and r["n_persist"] == N_PERSIST and r["tail_run"] == [TAIL, TAIL_RUN], \
            f"{k}: REP {r['rep']:#x}, {r['n_persist']} persistent words, tail run {r['tail_run']}"
        it = r["items"]
        assert r["slot_size"] == 192 and it["SLOT0"][1] == 192 and r["s_lend"], f"{k}: slot {r['slot_size']}"
        assert it["FLAGREP"] == [FLAGREP, 32] and "WCH1" in it and "WADDR" not in it, it
        assert sum(n for _a, n in it.values()) == r["used"] - (FLAGREP - max(a + n for a, n in it.values()
                                                                             if a < FLAGREP)) == 741, \
            f"{k}: the persistent items take {sum(n for _a, n in it.values())} words"
        spans = sorted((a, a + n) for a, n in it.values())
        assert spans[0][0] == TAIL and spans[-1][1] <= TAIL + N_PERSIST, spans
        assert all(spans[i][1] <= spans[i + 1][0] for i in range(len(spans) - 1)), f"{k}: items overlap {spans}"
        # the insurance: 4 instructions, its save word a tail data word past the grow's tail run (no Block 3 word)
        assert r["l6save"] == L6SAVE == r["tail_end"] and r["l6"] == [1, 1], (hex(r["l6save"]), r["l6"])
        assert sum(r["lay_code"]) - sum(r["plain_code"]) == 4, f"{k}: {r['lay_code']} against {r['plain_code']}"
        assert r["lay_code"][0] == r["n_hot"], f"{k}: the layout counts {r['lay_code'][0]} hot instructions"
        assert r["fsent"] == r["chunk"][0] + 1440 and r["ch_free"][0] <= r["fsent"] < r["ch_free"][1], k
        assert r["tables"] == r["ddr2"] == TABLES_WORDS and r["tables_at"][0] == r["tables_at"][1], \
            f"{k}: {r['tables']} table words"
        assert r["b3"] == 0, f"{k}: the source names B3"
        assert r["rep_dropped"] == ["R_NOSLOT", "R_OWNERS", "R_DMAC"], r["rep_dropped"]
        # every code section inside its run: no instruction outside the dead runs
        assert all(n <= ROOM[name] for name, n in r["pm_used"].items())
    a, b = res["F0L13"], res["F0L14"]
    same = ("n_hot", "n_cold", "n_disp", "pm_used", "rep", "n_persist", "items", "l6save", "tables", "slot_size")
    assert all(a[f] == b[f] for f in same), [f for f in same if a[f] != b[f]]
    assert "Block 3" in res["untrimmed"] and "by 11" in res["untrimmed"], f"REP_TRIM off: {res['untrimmed']}"
    r = a
    print(f"  F0L13 / 14: hot {r['n_hot']} cold {r['n_cold']} disp {r['n_disp']}; pm_used {r['pm_used']}; Block 3 "
          f"spare 0, Block 0 spare 1; REP {r['rep']:#x}, persistent {r['n_persist']} (items 741), tail run "
          f"{r['tail_run'][1]}, L6SAVE {r['l6save']:#x}; tables {r['tables']}")
    print(f"  items {{{', '.join(f'{k}: {a_:#x} x {n}' for k, (a_, n) in r['items'].items())}}}")
    print(f"  REP_TRIM off: {res['untrimmed'][:90]}")


# ------------------------------------------------------------------ S1
_IMAGE_L = r'''
li = FI.image_l(GI.FULL_END, "insured")
res.update(tables={str(a): w for a, w in li["tables"].items()}, tables_end=li["tables_end"],
           slot_size=li["lay"].slot_size, added=li["info"]["added_instructions"],
           ptab=li["lay"].alloc.get("PTAB"))
done()
'''
_S1 = r'''
with open(sys.argv[3]) as f:
    li_tables = {int(a): w for a, w in json.load(f).items()}
F.word_of = lambda a: 0          # a zero image F: S1 reads F0L's own words (code, tail, tables), never image F's
ks = F.kernel_syms()
vs = GI.build_variants(ks)
s1 = GI.check_s1(vs, li_tables)
res.update(s1={str(k): v for k, v in s1.items()},
           block={str(x): {k: (len(v) if isinstance(v, list) else v) for k, v in
                           GI.check_table_block(x, [GI.tables_of(vs[(x, x)][0])[GI.TABLES_BASE[x] + o]
                                                    for o in range(GI.TABLES_WORDS)], li_tables).items()}
                  for x in GI.VARIANTS},
           same={str(b): GI.check_same_base(vs, b)["tables"] for b in GI.VARIANTS},
           image={str(x): {k: v for k, v in F.check_image(vs[(x, x)][0], vs[(x, x)][1], ks).items()
                           if k in ("words", "changed")} for x in GI.VARIANTS},
           n_internal=GI.N_INTERNAL_VS_L, tables_words=GI.TABLES_WORDS, full_end=GI.FULL_END,
           li_words=len(li_tables), li_past=[li_tables[a] for a in sorted(li_tables) if a >= GI.FULL_END + GI.TABLES_WORDS],
           row=GI.IMAGE_L_SLOT)
done()
'''


def test_f0l_layers_s1():
    li = child(_IMAGE_L, PEDAL_LAYERS)
    assert li["slot_size"] == 192 and li["added"] == 4 and li["ptab"] is not None, (li["slot_size"], li["added"])
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "li.json")
        with open(p, "w") as f:
            json.dump(li["tables"], f)
        r = child(_S1, LAYERS, args=(p,))
    assert r["n_internal"] == N_INTERNAL_VS_L and r["tables_words"] == TABLES_WORDS, "S1's constants changed"
    # image L's tables: F0L's 2,812 words, then the pedal's table and nothing else
    assert r["li_words"] == TABLES_WORDS + PTAB_WORDS == li["tables_end"] - r["full_end"], r["li_words"]
    assert li["ptab"] == r["full_end"] + TABLES_WORDS and len(r["li_past"]) == PTAB_WORDS, hex(li["ptab"])
    for x in ("13", "14"):
        s, b = r["s1"][x], r["block"][x]
        assert s["internal_vs_L"] == b["internal"] == N_INTERNAL_VS_L, f"F0L{x}: {s['internal_vs_L']} internal"
        assert s["differ_vs_L"] == s["self_pointers"] + N_INTERNAL_VS_L == b["differ_vs_L"], s
        assert r["same"][x]["words"] == TABLES_WORDS and r["same"][x]["differ_from_L"] == 0, r["same"][x]
    print(f"  S1 against the NAM_PEDAL + NAM_LAYERS image L's tables ({r['li_words']} words; row {r['row']}): "
          f"{r['s1']['13']}; positions {r['s1']['positions']}")
    print(f"  13 against 14 at one base: {r['same']['13']}; grow image {r['image']['13']}")


# ------------------------------------------------------------------ bit exact
_RUN = r'''
import hashlib, random
import lite_pool_proof as P, test_nam_layers as TL, ssim
nm, nam_lite, nam_pack = n5.nm, n5.nam_lite, n5.nam_pack
mode, drives = sys.argv[3], json.loads(sys.argv[4])
W = nam_lite.placeholder()
CAPS = {1: W, 13: TL.light(nm.variant(W, 5), 16, nam_lite, nam_pack), 14: TL.light(nm.variant(W, 6), 14, nam_lite, nam_pack)}
def models(sim):
    for slot, w in CAPS.items():
        ir = nam_lite.ir_samples(w, None)
        assert ir[7] == (0 if slot == 1 else nam_pack.f2b(nam_lite.layer_count(w) / 32.0))
        nm.set_ir(sim, slot, ir)
STEPS, LOG = [], []
def drive(inst, seed=7):
    """STEPS: (calls, the block's layer limit, model). -> every call's output; LOG: (step, instructions) per call."""
    sim, rnd, outs = inst.rig.sim, random.Random(seed), []
    for k, (n, lim, model) in enumerate(STEPS):
        sim.wr(inst.i0 + npd.P_LIM, npd.LIM_TAG | lim)     # as the model's graph sets it at creation
        inst.knobs(model=model)
        for c in range(n):
            n0 = len(inst.rig.cycles)
            outs.append(inst.call([ssim.f2b(rnd.uniform(-0.5, 0.5)) for _ in range(16)], f"s{k} call {c}"))
            LOG.append((k, sum(cy for _lb, cy in inst.rig.cycles[n0:])))
    return outs
P.f0l_models, P.f0l_drive = models, drive
F.word_of = lambda a: 0
ref = P.f0l_ref     # (the one-slot insured Lite at its own placement; its save word from the insured layout)
sha = lambda outs: [hashlib.sha256(repr(o).encode()).hexdigest()[:16] for o in outs]
runs = {}
for name, d in drives.items():
    STEPS[:] = d["steps"]
    for x in d["variants"]:
        del LOG[:]
        want = ref(GI.TABLES_BASE[x])
        e = dict(ref=sha(want), sound=[any(o) for o in want], ref_log=list(LOG))
        if mode == "f0l":
            del LOG[:]
            got, n_dec = P.f0l_packed(x, F.kernel_syms())
            e.update(equal=got == want, first=next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), None),
                     calls=[len(got), len(want)], decoded=n_dec, log=list(LOG))
        runs["%s %d" % (name, x)] = e
res["runs"] = runs
done()
'''
# (calls, the block's layer limit: 0 none, the model: 1 the full capture, 13 a 16-layer one, 14 a 14-layer one)
PLAY = [(8, 0, 1), (10, 0, 13), (8, 16, 13), (10, 16, 14), (8, 14, 14), (8, 0, 1)]        # every step plays
LIMIT = [(8, 16, 13), (8, 16, 1), (8, 16, 13), (8, 14, 13), (8, 14, 14)]                  # steps 1 and 3 are refused
DRIVES = dict(play=dict(steps=PLAY, variants=[13, 14]), limit=dict(steps=LIMIT, variants=[13]))


def _mean(log, step, last=4):
    c = [n for k, n in log if k == step][-last:]
    return sum(c) / len(c)


def _runs(log, step):
    """The step's calls run the model (True), or every one takes the no-capture path (False): a refused capture."""
    c = [n for k, n in log if k == step]
    assert all(n < 2000 for n in c) or all(n > 20000 for n in c[1:]), f"step {step}: instructions a call {c}"
    return c[-1] > 20000


def test_f0l_layers_bit_exact():
    arg = json.dumps(DRIVES)
    r = child(_RUN, LAYERS, args=("f0l", arg))["runs"]
    for name, e in r.items():
        assert e["equal"] and e["calls"][0] == e["calls"][1], \
            f"{name}: the packed F0L differs from the one-slot reference at call {e['first']}"
        assert e["decoded"] == sum(SIZES.values()), f"{name}: {e['decoded']} instructions from the grow image"
    for x in (13, 14):
        e = r[f"play {x}"]
        runs = [_runs(e["log"], k) for k in range(len(PLAY))]
        assert all(runs) and all(e["sound"][-3:]), f"play {x}: a step did not run the model {runs}"
        full, l16, l14 = _mean(e["log"], 0), _mean(e["log"], 2), _mean(e["log"], 4)
        assert l16 < 0.95 * full and l14 < l16, f"play {x}: instructions a call {full:.0f} / {l16:.0f} / {l14:.0f}"
        assert abs(_mean(e["log"], 1) - l16) < 0.05 * l16, "a 16-layer capture costs the same with no limit"
    snd = [_runs(r["limit 13"]["log"], k) for k in range(len(LIMIT))]
    assert snd == [True, False, True, False, True], f"limit: the model runs in steps {snd} (1 and 3 are refused)"
    # the same calls on the reference built without NAM_LAYERS (all 23 layers): word for word
    ref = child(_RUN, PAIR, args=("ref", json.dumps(dict(play=DRIVES["play"]))))["runs"]
    for x in (13, 14):
        a, b = r[f"play {x}"]["ref"], ref[f"play {x}"]["ref"]
        bad = [i for i, (p, q) in enumerate(zip(a, b)) if p != q]
        assert len(a) == len(b) and not bad, f"play {x}: differs from the kernel without NAM_LAYERS at calls {bad[:6]}"
        cheaper = _mean(ref[f"play {x}"]["ref_log"], 2) - _mean(r[f"play {x}"]["log"], 2)
        assert cheaper > 0, "16 layers cost no less than the kernel without NAM_LAYERS"
    e = r["play 13"]
    print(f"  F0L13 / 14 packed == the one-slot insured reference: {sum(len(v['ref']) for v in r.values())} calls, "
          f"{e['decoded']} instructions from each grow image")
    print(f"  instructions a call (F0L13, steady): full {_mean(e['log'], 0):.0f}, 16 layers {_mean(e['log'], 2):.0f}, "
          f"14 layers {_mean(e['log'], 4):.0f}; without NAM_LAYERS 16 layers "
          f"{_mean(ref['play 13']['ref_log'], 2):.0f}")
    print(f"  == the reference built without NAM_LAYERS on the same {len(e['ref'])} calls (both variants' bases); "
          f"the model runs in the limit steps {snd}")


# ------------------------------------------------------------------ KernelCheck (the two-slot image L of that source)
_KC = r'''
import time
t = time.time()
li = FI.image_l(GI.FULL_END, "insured")
ok, r, _k = FI.kernel_check(GI.FULL_END, "insured")
res.update(ok=ok, secs=round(time.time() - t), slot_size=li["lay"].slot_size, added=li["info"]["added_instructions"],
           code=[li["lay"].n_code, li["lay"].n_cold], l6save=li["info"]["l6save"],
           b3=li["asm"].count("B3"), res=r if isinstance(r, str) else {k: str(v) for k, v in r.items()})
done()
'''


def test_layers_image_l_kernel_check():
    d = child(_KC, LAYERS)
    print(f"  KernelCheck insured image L (NAM_LAYERS + NAM_PAIR + NAM_NOSENT, no NAM_PEDAL): {d['ok']} in "
          f"{d['secs']} s; hot / cold {d['code']}; {d['res']}")
    assert d["ok"] and d["slot_size"] == 192 and d["added"] == 4 and d["b3"] == 0, d


# ------------------------------------------------------------------ the other builds
_IDENT = r'''
import hashlib
h = lambda o: hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()
res["kernel_src"] = h(n5.kernel_src())
for var in ("plain", "insured"):
    r = FI.image_l(GI.FULL_END, var)
    res["L_" + var] = dict(img=h(r["img"]), tables=h(r["tables"]), asm=h(r["asm"]), l6save=r["info"]["l6save"])
if not n5.PEDAL:
    for trim in (True, False):
        F.REP_TRIM = trim
        for x in (13, 14):
            v = F.build_variant(x)
            internal, ddr2 = F.data_words(v)
            res["F0L%d %s" % (x, "trimmed" if trim else "untrimmed")] = dict(
                code=h(F.code_words(v)), internal=h(internal), ddr2=h(ddr2), tail_words=h(v["tail_words"]),
                syms=h(v["syms"]), asm=h(v["asm"]), l6save=v["l6save"], fsent=v["fsent"], hot=v["n_hot"])
done()
'''


def base_tree(td):
    """BASE's sources extracted into td; returns its floor folder."""
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()
    tar = os.path.join(td, "base.tar")
    with open(tar, "wb") as f:
        p = subprocess.run(["git", "archive", BASE], cwd=root, stdout=f, stderr=subprocess.PIPE)
    assert p.returncode == 0, f"git archive {BASE} failed (set FN_LAYERS_BASE to the base commit): {p.stderr[-300:]}"
    src = os.path.join(td, "src")
    with tarfile.open(tar) as t:
        t.extractall(src, filter="data")
    return os.path.join(src, os.path.relpath(HERE, root))


class Skip(Exception):
    """A resource the test needs is not here (main prints SKIP and the reason; it is not a failure)."""


def test_other_builds_identical():
    if not BASE:
        raise Skip("FN_LAYERS_BASE is not set (the commit whose kernels to compare with)")
    with tempfile.TemporaryDirectory() as td:
        base = base_tree(td)
        bad, seen = [], []
        for name, flags in (("default", {}), ("PAIR", PAIR), ("PEDAL + LAYERS", PEDAL_LAYERS)):
            new, old = child(_IDENT, flags), child(_IDENT, flags, floor=base)
            keys = sorted(k for k in new if k not in ("flags", "src"))
            assert keys == sorted(k for k in old if k not in ("flags", "src")) and len(keys) == (3 if "PEDAL" in name
                                                                                              else 7), keys
            bad += [f"{name}: {k}" for k in keys if new[k] != old[k]]
            seen.append(f"{name} ({len(keys)})")
    assert not bad, f"not identical to {BASE}:\n  " + "\n  ".join(bad)
    print(f"  identical to {BASE}: " + ", ".join(seen) + " (kernel source, image L plain / insured, F0L 13 / 14 with "
          "the counters out and kept)")


TESTS = [test_layer_trim_anchors, test_f0l_layers_pack, test_f0l_layers_s1, test_f0l_layers_bit_exact,
         test_layers_image_l_kernel_check, test_other_builds_identical]


def main(argv):
    sel = argv[argv.index("-k") + 1] if "-k" in argv else ""
    fails = skips = 0
    for t in TESTS:
        if sel not in t.__name__:
            continue
        print(t.__name__)
        try:
            t()
            print("  PASS")
        except Skip as e:
            skips += 1
            print(f"  SKIP: {e}")
        except (AssertionError, KeyError, ValueError, subprocess.SubprocessError) as e:
            fails += 1
            print(f"  FAIL: {type(e).__name__}: {str(e)[:3000]}")
    print(f"{fails} failed" + (f", {skips} skipped" if skips else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
