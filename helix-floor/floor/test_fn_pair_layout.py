#!/usr/bin/env python3
"""The Lite layout sites under PAIR + NOSENT (NAM_PAIR=1 NAM_NOSENT=1), and their no-op without it.

- PAIR off: image L (plain and insured) and F0L 13 / 14 (build_variant) give the same words as a base commit's sources
  built the same way (image L: its image dict and its DDR2 tables; F0L: code, internal data, DDR2 tables, tail words,
  L6SAVE, FSENT, symbols). The base is the commit the environment variable FN_PAIR_BASE names; without it that test is
  skipped (no commit id is kept here).
- PAIR on: image L plain and insured relink (fn6_relink.PIN: WCH1 in R3, WCH0 / SLOTTAB in R3B); F0L 13 / 14 pack,
  with REP at fn6b_f0l.REP_ADDR (0xB734C), the persistent items padded to fn6b_f0l.N_PERSIST (865) words and FSENT at
  the chunk + 1,440.
- The switch: build_floor2.FN_LITE_LAYOUT (PAIR + NOSENT) is in the images steps' clean stages and
  fn6a_images.clean_env in the release profile, nothing in the Full-only fallback (NAM_FN_FULL_ONLY=1), with no other NAM_*
  variable but STAGE_KEEP's (test_stage_env_layout); build_floor2.layout_arrived refuses a stage pickle whose Lite
  kernels were built in another layout than the profile's (test_layout_echo_refuses_mismatch).
- LITE_END (image L's tables end, fn6a_images.lite_tables_end: the kinds K_F / K_L and Blob 0's plan) and the
  addresses of image L's DDR2 tables are the same in both layouts (their values are not: the layout's TCB words), so a
  stage that relinks in the other profile's layout (clean_env reads the profile from its own environment) computes the
  same LITE_END (test_lite_end_both_layouts).

F0L is built with fn6b_f0l.REP_TRIM off (the base has no trim; test_fn_f0l_trim covers it).
Every build runs in a child process (nam_floor5 reads NAM_PAIR / NAM_NOSENT at import), with no NAM_* variable but
NAM_MAX_BLOCKS 16 and, for PAIR, NAM_PAIR / NAM_NOSENT. PAIR off is the Full-only fallback's layout, so that child also
takes the fallback's Blob 0 row (FN_IMAGE_L_SLOT=190, fn6a_island.IMAGE_L_SLOT: image L's 190-word slots, where F0L's
tables and grow images sit as in the base); PAIR on takes the release's row. The base sources are `git archive` of
FN_PAIR_BASE in a temp folder.
usage: python test_fn_pair_layout.py [-k name]"""
import json
import os
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("FN_PAIR_BASE")                   # the base commit of test_pair_off_identical; unset: skipped
REP_ADDR, N_PERSIST, FSENT_OFF = 0xB734C, 865, 1440

CHILD = r'''
import json, os, sys
here, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, here)
os.chdir(here)
import fn6a_images as FI, fn6b_f0l as F, fn6b_images as GI, nam_floor5 as n5
if hasattr(F, "REP_TRIM"):
    F.REP_TRIM = False      # (the report-counter trim is test_fn_f0l_trim's; here the layout against the base)
res = dict(pair=n5.PAIR, nosent=n5.NOSENT, src=[os.path.dirname(os.path.abspath(m.__file__)) for m in (FI, F, n5)])
for var in ("plain", "insured"):
    r = FI.image_l(GI.FULL_END, var)
    lay = r["lay"]
    res["L_" + var] = dict(img=r["img"], tables=r["tables"], l6save=r["info"]["l6save"], spare=lay.report()["spare"],
                           alloc={k: a for k, a in lay.alloc.items() if a < 0x100000}, rep=r["syms"].get("REP"))
for x in (13, 14):
    v = F.build_variant(x)
    internal, ddr2 = F.data_words(v)
    lay = v["lay"]
    res["F0L%d" % x] = dict(code=F.code_words(v), internal=internal, ddr2=ddr2, tail_words=v["tail_words"],
                            l6save=v["l6save"], fsent=v["fsent"], chunk_lo=v["chunk"][0], syms=v["syms"],
                            rep=v["syms"]["REP"], n_persist=v["tail"]["PERSIST"][1] - v["tail"]["PERSIST"][0],
                            alloc={k: a for k, a in lay.alloc.items() if a < 0x100000},
                            free={k: list(b) for k, b in lay.rg.free.items()},
                            n_hot=v["n_hot"], n_cold=v["n_cold"], n_disp=v["n_disp"], pm_used=v["pm_used"],
                            rep_addr=getattr(F, "REP_ADDR", None), n_persist_const=getattr(F, "N_PERSIST", None))
with open(out, "w") as f:
    json.dump(res, f)
'''


def _env(pair):
    env = {k: v for k, v in os.environ.items() if not k.startswith("NAM_")}
    env["NAM_MAX_BLOCKS"] = "16"
    if pair:
        env.update(NAM_PAIR="1", NAM_NOSENT="1")
    else:
        env["FN_IMAGE_L_SLOT"] = "190"
    return env


def build(floor_dir, pair):
    """The child's builds in floor_dir: {name: facts}; raises with the child's output on a failure."""
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "res.json")
        p = subprocess.run([sys.executable, "-c", CHILD, floor_dir, out], env=_env(pair), cwd=floor_dir,
                           capture_output=True, text=True)
        if p.returncode:
            raise AssertionError(f"build (PAIR {'on' if pair else 'off'}) in {floor_dir} failed:\n"
                                 f"{(p.stdout + p.stderr)[-3000:]}")
        with open(out) as f:
            res = json.load(f)
    want = os.path.normcase(os.path.abspath(floor_dir))
    assert all(os.path.normcase(d) == want for d in res["src"]), f"the child imported {res['src']}, not {floor_dir}"
    return res


def base_tree(td):
    """BASE's sources extracted into td; returns its floor folder."""
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()
    tar = os.path.join(td, "base.tar")
    with open(tar, "wb") as f:
        p = subprocess.run(["git", "archive", BASE], cwd=root, stdout=f, stderr=subprocess.PIPE)
    assert p.returncode == 0, f"git archive {BASE} failed (set FN_PAIR_BASE to the base commit): {p.stderr[-300:]}"
    src = os.path.join(td, "src")
    with tarfile.open(tar) as t:
        t.extractall(src, filter="data")
    return os.path.join(src, os.path.relpath(HERE, root))


def _diff(a, b):
    """A short description of where two JSON values differ ('' if equal)."""
    if a == b:
        return ""
    if isinstance(a, dict) and isinstance(b, dict):
        keys = sorted(set(a) | set(b))
        bad = [k for k in keys if a.get(k) != b.get(k)]
        return f"{len(bad)} of {len(keys)} keys differ, first {bad[:4]}"
    return f"{str(a)[:80]} != {str(b)[:80]}"


def summary(res):
    for k in ("L_plain", "L_insured"):
        r = res[k]
        print(f"  {k}: spare {r['spare']} l6save {r['l6save'] and hex(r['l6save'])} "
              f"FLAGREP {hex(r['alloc']['FLAGREP'])} WCH0 {hex(r['alloc']['WCH0'])} "
              f"WCH1 {hex(r['alloc']['WCH1']) if 'WCH1' in r['alloc'] else '-'} SLOTTAB {hex(r['alloc']['SLOTTAB'])}")
    for k in ("F0L13", "F0L14"):
        r = res[k]
        chunk_used = r["free"]["CH"][0] - r["chunk_lo"]
        print(f"  {k}: REP {hex(r['rep'])} n_persist {r['n_persist']} FSENT chunk+{r['fsent'] - r['chunk_lo']} "
              f"(items {chunk_used}) l6save {hex(r['l6save'])} hot {r['n_hot']} cold {r['n_cold']} "
              f"disp {r['n_disp']} pm_used {r['pm_used']}")


class Skip(Exception):
    """A resource the test needs is not here (main prints SKIP and the reason; it is not a failure)."""


def test_pair_off_identical():
    if not BASE:
        raise Skip("FN_PAIR_BASE is not set (the commit whose PAIR-off kernels to compare with)")
    new = build(HERE, pair=False)
    assert not new["pair"] and not new["nosent"]
    with tempfile.TemporaryDirectory() as td:
        old = build(base_tree(td), pair=False)
    summary(new)
    bad = []
    for k in ("L_plain", "L_insured"):
        for f in ("img", "tables", "l6save"):
            d = _diff(old[k][f], new[k][f])
            if d:
                bad.append(f"{k}.{f}: {d}")
    for k in ("F0L13", "F0L14"):
        for f in ("code", "internal", "ddr2", "tail_words", "l6save", "fsent", "syms"):
            d = _diff(old[k][f], new[k][f])
            if d:
                bad.append(f"{k}.{f}: {d}")
        assert new[k]["rep"] == REP_ADDR and new[k]["n_persist"] == N_PERSIST, (k, hex(new[k]["rep"]))
    assert not bad, "PAIR off is not byte-identical to the base:\n  " + "\n  ".join(bad)
    print(f"  PAIR off: image L plain / insured and F0L 13 / 14 identical to {BASE}")


def test_pair_on_packs():
    res = build(HERE, pair=True)
    assert res["pair"] and res["nosent"]
    summary(res)
    for k in ("L_plain", "L_insured"):
        a = res[k]["alloc"]
        assert "WCH1" in a, f"{k}: no WCH1 under PAIR"
        assert R3[0] <= a["WCH1"] < R3[1], f"{k}: WCH1 at {a['WCH1']:#x}, not in R3"
        assert all(R3B[0] <= a[n] < R3B[1] for n in ("WCH0", "SLOTTAB")), f"{k}: WCH0 / SLOTTAB not in R3B"
    for k in ("F0L13", "F0L14"):
        r = res[k]
        assert r["rep_addr"] == REP_ADDR and r["n_persist_const"] == N_PERSIST, \
            f"fn6b_f0l.REP_ADDR / N_PERSIST: {r['rep_addr']} / {r['n_persist_const']}"
        assert r["rep"] == REP_ADDR, f"{k}: REP {r['rep']:#x}, not {REP_ADDR:#x}"
        assert r["n_persist"] == N_PERSIST, f"{k}: {r['n_persist']} persistent words, not {N_PERSIST}"
        assert r["fsent"] == r["chunk_lo"] + FSENT_OFF, f"{k}: FSENT {r['fsent']:#x}"
        assert "WCH1" in r["alloc"] and "WADDR" not in r["alloc"]
        assert all(TAIL <= a < TAIL + N_PERSIST for n, a in r["alloc"].items() if n not in CHUNK), k
    for f in ("rep", "n_persist", "l6save", "n_hot", "n_cold", "n_disp", "pm_used"):
        assert res["F0L13"][f] == res["F0L14"][f], f


LITE_END_CHILD = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1])
import fn6a_images as FI, fn6b_images as GI, nam_floor5 as n5
assert not FI.fullnam_loaded()
res = dict(pair=n5.PAIR, nosent=n5.NOSENT, lite_end=FI.lite_tables_end(GI.FULL_END), const=GI.LITE_END)
for var in ("plain", "insured"):
    r = FI.image_l(GI.FULL_END, var)
    res[var] = dict(tables={str(a): v for a, v in r["tables"].items()}, ddr2_to=r["lay"].ddr2_to)
print("RES " + json.dumps(res))
'''


def test_lite_end_both_layouts():
    """image L's tables end (lite_tables_end, in a clean graph: the relink's ddr2_to) and its DDR2 tables' addresses,
    plain and insured, are equal with PAIR + NOSENT on and off, and the end equals fn6b_images.LITE_END. (The tables'
    values differ: PAIR's TCB words; the kinds and Blob 0's plan depend on the end only.)"""
    got = {}
    for pair in (False, True):
        env = dict(_env(pair), FN_IMAGE_L_SLOT="190")     # both layouts without the pedal: the 190-word row
        p = subprocess.run([sys.executable, "-c", LITE_END_CHILD, HERE], env=env, cwd=HERE,
                           capture_output=True, text=True)
        assert p.returncode == 0 and "RES " in p.stdout, (p.stdout + p.stderr)[-3000:]
        got[pair] = r = json.loads(p.stdout.split("RES ", 1)[1])
        assert (r["pair"], r["nosent"]) == (pair, pair), r
    off, on = got[False], got[True]
    assert off["lite_end"] == on["lite_end"] == off["const"] == on["const"], \
        ("LITE_END differs between the layouts", hex(off["lite_end"]), hex(on["lite_end"]), hex(off["const"]))
    for var in ("plain", "insured"):
        assert off[var]["ddr2_to"] == on[var]["ddr2_to"] == off["lite_end"], (var, off[var]["ddr2_to"], on[var]["ddr2_to"])
        assert set(off[var]["tables"]) == set(on[var]["tables"]), f"image L {var}: the DDR2 tables' addresses differ"
    nd = {v: sum(off[v]["tables"][a] != on[v]["tables"][a] for a in off[v]["tables"]) for v in ("plain", "insured")}
    print(f"  LITE_END {off['lite_end']:#x} with PAIR on and off (= fn6b_images.LITE_END); image L's DDR2 tables at "
          f"the same {len(off['plain']['tables'])} addresses, plain and insured (values differing: {nd})")


STAGE_ENV_CHILD = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1])
if sys.argv[2] == "full_only":
    os.environ["NAM_FN_FULL_ONLY"] = "1"    # (the profile, as a build's process holds it from its start)
import build_floor2 as B, fn_run, fn6a_images as FI6, fn6c_images as C
os.environ.update(NAM_PAIR="0", NAM_NOSENT="0", NAM_LB_B0="2", NAM_DSP_COST="3250", NAM_KERNEL="nam_floor5",
                  NAM_LITE_POOL="1", NAM_FULL_A2="a2", NAM_FN_OVERLAY="ov", FN6B_X="1", FN6C_Y="1", OTHER="o")
got = dict(fn6a=B.images_stage_env(("NAM_",)), fn6c=B.images_stage_env(("NAM_", "FN6B_", "FN6C_")),
           clean=FI6.clean_env(), diff=C.diff_env(), lite_end=FI6.lite_end_env())
class Stop(Exception):
    pass
def stage(args, env=None, cwd=None):
    got["step_" + os.path.basename(args[0]).split(".")[0]] = dict(env)
    raise Stop()
fn_run.stage = stage
for step in (lambda: B._fn6a_images_step("s3", "b"), lambda: B._fn6c_images_step("s3", "b", ())):
    try:
        step()
    except Stop:
        pass
print("OUT " + json.dumps(dict(got=got, layout=B.FN_LITE_LAYOUT, profile=B.fn_lite_layout(), keep=B.STAGE_KEEP,
                               flags=dict(image_l=B.FN_IMAGE_L_FLAGS, f0l=B.FN_F0L_FLAGS), names=B.KERNEL_FLAGS,
                               parent=dict(os.environ))))
'''


def stage_envs(profile):
    """STAGE_ENV_CHILD under `profile` ("release": NAM_FN_FULL_ONLY unset; "full_only": NAM_FN_FULL_ONLY=1) -> its OUT dict."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_", "FN6"))}
    env["NAM_MAX_BLOCKS"] = "16"
    p = subprocess.run([sys.executable, "-c", STAGE_ENV_CHILD, HERE, profile], env=env, cwd=HERE, capture_output=True,
                       text=True, timeout=600)
    line = [x for x in p.stdout.splitlines() if x.startswith("OUT ")]
    assert p.returncode == 0 and line, f"the stage-env child ({profile}) failed:\n{(p.stdout + p.stderr)[-3000:]}"
    return json.loads(line[-1][4:])


def test_stage_env_layout():
    """The images steps' clean stages (image L; F0L 13 / 14 and image L insured) and fn6a_images.clean_env (the
    --lite-end stage) carry the profile's Lite layout and, of the NAM_* variables, only STAGE_KEEP's beside it,
    whatever the parent holds (NAM_PAIR=0, NAM_LB_B0, NAM_DSP_COST set here): FN_LITE_LAYOUT in the release profile,
    nothing in the Full-only fallback (NAM_FN_FULL_ONLY=1: the stage envs as the Full store built them). The steps' stages also carry
    their family's kernel switches (build_floor2.fn_kernel_flags; test_fn_variant_flags), and the --lite-end stage
    image L's (fn6a_images.lite_end_env). fn6c_images.diff_env (the Full kernel's diff) carries none of it in
    either."""
    for profile in ("release", "full_only"):
        d = stage_envs(profile)
        got, lay, parent = d["got"], d["layout"], d["parent"]
        assert lay == {"NAM_PAIR": "1", "NAM_NOSENT": "1"}, lay
        want = lay if profile == "release" else {}
        assert d["profile"] == want, (profile, d["profile"])
        keep = {k for k in d["keep"] if k in parent}
        nam = lambda e: {k for k in e if k.startswith("NAM_")}               # noqa: E731
        fl, ff = (set(d["flags"][k]) if profile == "release" else set() for k in ("image_l", "f0l"))
        for name, extra in (("fn6a", set()), ("fn6c", set()), ("step_fn6a_images", {"NAM_MAX_BLOCKS"} | fl),
                            ("step_fn6c_images", {"NAM_MAX_BLOCKS"} | ff)):
            e = got[name]
            assert nam(e) == set(want) | keep | extra, f"{profile} {name}: NAM_* {sorted(nam(e))}"
            assert {k: e[k] for k in want} == want, f"{profile} {name}: {[(k, e[k]) for k in want]}"
            assert profile == "release" or not {"NAM_PAIR", "NAM_NOSENT"} & set(e), f"{profile} {name}"
            assert not {"NAM_LB_B0", "NAM_DSP_COST", "NAM_COST", "NAM_FN_FULL_ONLY"} & set(e), f"{profile} {name}"
            assert all(e[k] == parent[k] for k in keep), f"{profile} {name}"
            assert e.get("OTHER") == "o", f"{profile} {name}"
            assert extra == set() or e["NAM_MAX_BLOCKS"] == "16", f"{profile} {name}"
        for name in ("fn6c", "step_fn6c_images"):
            assert not [k for k in got[name] if k.startswith(("FN6B_", "FN6C_"))], f"{profile} {name}"
        c = got["clean"]
        assert nam(c) == set(want) | {"NAM_FULL_A2", "NAM_FN_OVERLAY", "NAM_MAX_BLOCKS"}, \
            f"{profile} clean_env: {sorted(nam(c))}"
        assert {k: c[k] for k in want} == want and c["NAM_MAX_BLOCKS"] == "16", f"{profile} clean_env"
        le = got["lite_end"]                                 # clean_env and image L's switches, nothing else
        assert le == dict(c, **(d["flags"]["image_l"] if profile == "release" else {})), f"{profile} lite_end_env"
        leak = (set(lay) | set(d["names"])) & set(got["diff"])
        assert not leak, f"{profile} diff_env carries {sorted(leak)}"
        assert not set(d["names"]) & set(c), f"{profile} clean_env carries a kernel switch"
        print(f"  {profile}: stage envs {sorted(want)} + {sorted(keep)}; clean_env too; diff_env without the layout")


def test_layout_echo_refuses_mismatch():
    """build_floor2.layout_arrived: the stage pickle's lite_layout must name every Lite kernel the step built, each in
    the profile's layout (the process's PAIR / NOSENT and what the build shows): PAIR + NOSENT in the release profile,
    the default layout in the Full-only fallback; anything else raises."""
    sys.path.insert(0, HERE)
    import build_floor2 as B
    rel, full_only = {}, {"NAM_FN_FULL_ONLY": "1"}
    on, off = B.lite_layout_want(rel), B.lite_layout_want(full_only)
    assert on == dict(PAIR=True, NOSENT=True, T_P=True, WCH1=True, WADDR=False, DONEM=True), on
    assert off == dict(PAIR=False, NOSENT=False, T_P=False, WCH1=False, WADDR=True, DONEM=False), off
    names = ("L_insured", "F0L13", "F0L14")
    n_bad = 0
    for env, good, other in ((rel, on, off), (full_only, off, on)):
        res = {"lite_layout": {n: dict(good) for n in names}}
        assert B.layout_arrived(res, names, "the step", env) == res["lite_layout"]
        flip = lambda k: dict(good, **{k: not good[k]})                       # noqa: E731
        bad = [{"lite_layout": {**res["lite_layout"], "F0L14": flip("PAIR")}},
               {"lite_layout": {**res["lite_layout"], "L_insured": flip("NOSENT")}},
               {"lite_layout": {**res["lite_layout"], "F0L13": dict(good, WCH1=not good["WCH1"],
                                                                   WADDR=not good["WADDR"])}},
               {"lite_layout": {**res["lite_layout"], "F0L13": flip("DONEM")}},
               {"lite_layout": {n: dict(other) for n in names}},              # the other profile's layout
               {"lite_layout": {n: dict(good) for n in names[:2]}},
               {"lite_layout": {"L_insured": {}, "F0L13": dict(good), "F0L14": dict(good)}},
               {}]
        for r in bad:
            try:
                B.layout_arrived(r, names, "the step", env)
            except AssertionError as e:
                assert "the step" in str(e), e
                n_bad += 1
                continue
            raise AssertionError(f"layout_arrived ({'full_only' if env else 'release'}) accepted {r}")
    print(f"  layout_arrived: {n_bad} mismatches refused (release and Full-only profiles)")


TAIL = 0xB7038
R3, R3B = (0x9B6C1, 0x9B8C1), (0x9B960, 0x9BA5F)       # image L's Block 0 regions (fn6_relink.RUNS)
CHUNK = ("SB", "LB", "OUTBUF", "X", "HS", "IN", "SAVE", "FTAB")
TESTS = [test_pair_off_identical, test_pair_on_packs, test_stage_env_layout, test_layout_echo_refuses_mismatch,
         test_lite_end_both_layouts]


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
        except AssertionError as e:
            fails += 1
            print(f"  FAIL: {e}")
    print(f"{fails} failed" + (f", {skips} skipped" if skips else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
