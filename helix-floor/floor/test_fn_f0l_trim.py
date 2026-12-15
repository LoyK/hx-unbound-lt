#!/usr/bin/env python3
"""F0L's report-counter trim: the F0L Lite (fn6b_f0l.build_variant) stores no R_NOSLOT / R_OWNERS / R_DMAC (the
three tuples nam_pedal.REP_TRIM_PATCHES, which NAM_PEDAL's PEDAL_PATCHES includes), to give Block 3 room; image L
keeps them.

- The F0L source has none of the three stores and keeps R_CALLS / R_ICEP / R_NOSDR's; image L's (plain and insured,
  no NAM_PEDAL) has all six.
- F0L's hot code is 11 instructions and its cold code 1 instruction smaller than the same build without the trim
  (fn6b_f0l.REP_TRIM = False), PAIR on (NAM_PAIR=1 NAM_NOSENT=1) and off; the data layout is the same.
- The variant names what it dropped (rep_dropped) and its persistent items (items); fn6b_island.f0l_json gives the
  json fields host readers take them from (F0L.LITE_REP_DROPPED, F0L.ITEMS).
- REP_TRIM's default is the layout's: on with PAIR (the FN Lite layout), off without it (the Full-only fallback's F0L).
- pack's exact-fill search (_dfs with `full`): complete, refused early when no subset fits, bounded.
- H2 stays exactly full (its last instructions are KCODE's tail, NAM_AFB's fn_cap: F0L code there), trimmed or not.
- REP_TRIM_PATCHES is the three counter tuples, in PEDAL_PATCHES in order; PEDAL_PATCHES is unchanged (value for
  value a base commit's: the commit the environment variable FN_PAIR_BASE names; without it that test is skipped, no
  commit id is kept here).

Every build runs in a child process (nam_floor5 reads NAM_PAIR / NAM_NOSENT at import), with no NAM_* variable but
NAM_MAX_BLOCKS 16 and, for PAIR, NAM_PAIR / NAM_NOSENT.
usage: python test_fn_f0l_trim.py [-k name]"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("FN_PAIR_BASE")                   # the base commit of test_pedal_patches_unchanged; unset: skipped
DROPPED = ["R_NOSLOT", "R_OWNERS", "R_DMAC"]
KEPT = ["R_CALLS", "R_ICEP", "R_NOSDR"]
STORE = {n: re.compile(r"\bDM\(REP \+ " + n + r"\)\s*=") for n in DROPPED + KEPT if n != "R_OWNERS"}
STORE["R_OWNERS"] = re.compile(r"\bREP \+ R_OWNERS\b")        # (the owner word's address: I5 = REP + R_OWNERS + slot)
FREED = dict(hot=11, cold=1)                                  # R_NOSLOT 3 + R_OWNERS 8 hot; R_DMAC 1 cold
SIZES = {False: dict(hot=1134, cold=257), True: dict(hot=1128, cold=257)}   # untrimmed, PAIR off / on
TAIL, N_PERSIST, FLAGREP = 0xB7038, 865, 0xB733C
# today's F0L persistent items (PAIR off): the addresses the host readers pin
ITEMS_PAIR_OFF = {"JOBS": [0xB7038, 312], "SLOT0": [0xB7170, 190], "RCH0": [0xB722E, 96], "RCH1": [0xB728E, 96],
                  "WCH0": [0xB72EE, 78], "FLAGREP": [0xB733C, 32], "FCH0": [0xB735C, 18], "FCH1": [0xB736E, 18],
                  "LCH": [0xB7380, 12], "WADDR": [0xB738C, 12], "SLOTTAB": [0xB7398, 1]}

CHILD = r'''
import json, os, sys
here, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, here)
os.chdir(here)
import fn6a_images as FI, fn6b_f0l as F, fn6b_images as GI, fn6b_island as BI, nam_floor5 as n5, nam_pedal as npd
res = dict(pair=n5.PAIR, nosent=n5.NOSENT, pedal=npd.PEDAL, src=[os.path.dirname(os.path.abspath(m.__file__)) for m in (FI, F, n5)],
           trim_patches=[list(p) for p in npd.REP_TRIM_PATCHES], pedal_patches=[list(p) for p in npd.PEDAL_PATCHES],
           rep_trim=F.REP_TRIM)
F.REP_TRIM = True           # (the trimmed builds below in both layouts; the default is the layout's: rep_trim)
for var in ("plain", "insured"):
    res["L_" + var] = dict(asm=FI.image_l(GI.FULL_END, var)["asm"])
def facts(v):
    lay = v["lay"]
    return dict(asm=v["asm"], n_hot=v["n_hot"], n_cold=v["n_cold"], n_disp=v["n_disp"], pm_used=v["pm_used"],
                rep=v["syms"]["REP"], rep_dropped=v["rep_dropped"], items=v["items"], tail_words=v["tail_words"],
                alloc={k: a for k, a in lay.alloc.items() if a < 0x100000},
                json=BI.f0l_json(v["items"], v["rep_dropped"]), room={r[0]: r[3] for r in v["runs"]})
for x in (13, 14):
    res["F0L%d" % x] = facts(F.build_variant(x))
F.REP_TRIM = False
res["F0L13_untrimmed"] = facts(F.build_variant(13))
with open(out, "w") as f:
    json.dump(res, f)
'''


def _env(pair):
    env = {k: v for k, v in os.environ.items() if not k.startswith("NAM_")}
    env["NAM_MAX_BLOCKS"] = "16"
    if pair:
        env.update(NAM_PAIR="1", NAM_NOSENT="1")
    return env


_CACHE = {}


def build(pair):
    """The child's builds (PAIR on / off), once per run: {name: facts}; raises with the child's output on a failure."""
    if pair in _CACHE:
        return _CACHE[pair]
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "res.json")
        p = subprocess.run([sys.executable, "-c", CHILD, HERE, out], env=_env(pair), cwd=HERE, capture_output=True,
                           text=True)
        if p.returncode:
            raise AssertionError(f"build (PAIR {'on' if pair else 'off'}) failed:\n{(p.stdout + p.stderr)[-3000:]}")
        with open(out) as f:
            res = json.load(f)
    want = os.path.normcase(HERE)
    assert all(os.path.normcase(d) == want for d in res["src"]), f"the child imported {res['src']}, not {HERE}"
    assert res["pair"] == res["nosent"] == pair and not res["pedal"], (res["pair"], res["nosent"], res["pedal"])
    _CACHE[pair] = res
    return res


def stores(asm):
    return {n: len(r.findall(asm)) for n, r in STORE.items()}


def test_f0l_trim():
    """The F0L source has none of the three stores and keeps R_CALLS / R_ICEP / R_NOSDR's; image L's has all."""
    for pair in (False, True):
        res = build(pair)
        assert res["rep_trim"] is pair, f"fn6b_f0l.REP_TRIM's default {res['rep_trim']}, not the layout's (PAIR {pair})"
        for k in ("F0L13", "F0L14"):
            s = stores(res[k]["asm"])
            assert all(s[n] == 0 for n in DROPPED), f"PAIR {pair} {k}: still stores {s}"
            assert all(s[n] >= 1 for n in KEPT), f"PAIR {pair} {k}: lost a kept store {s}"
            assert res[k]["rep_dropped"] == DROPPED, res[k]["rep_dropped"]
        s = stores(res["F0L13_untrimmed"]["asm"])
        assert all(s[n] >= 1 for n in DROPPED + KEPT), f"PAIR {pair} untrimmed F0L: {s}"
        assert res["F0L13_untrimmed"]["rep_dropped"] == [], res["F0L13_untrimmed"]["rep_dropped"]
        for k in ("L_plain", "L_insured"):
            s = stores(res[k]["asm"])
            assert all(s[n] >= 1 for n in DROPPED + KEPT), f"PAIR {pair} image {k}: {s}"
        print(f"  PAIR {'on ' if pair else 'off'}: F0L13 / 14 stores {stores(res['F0L13']['asm'])}; image L insured "
              f"{stores(res['L_insured']['asm'])}")


def test_f0l_trim_sizes():
    """F0L's hot code - 11 and cold - 1 against the untrimmed build (PAIR on and off); the data layout is the same;
    H2 exactly full."""
    for pair in (False, True):
        res = build(pair)
        u, t = res["F0L13_untrimmed"], res["F0L13"]
        assert (u["n_hot"], u["n_cold"]) == (SIZES[pair]["hot"], SIZES[pair]["cold"]), (pair, u["n_hot"], u["n_cold"])
        assert (u["n_hot"] - t["n_hot"], u["n_cold"] - t["n_cold"]) == (FREED["hot"], FREED["cold"]), \
            (pair, u["n_hot"], t["n_hot"], u["n_cold"], t["n_cold"])
        assert t["n_disp"] == u["n_disp"] and t["alloc"] == u["alloc"] and t["rep"] == u["rep"] == FLAGREP + 16
        assert t["tail_words"] == u["tail_words"], "the trim moved a tail word"
        for f in ("n_hot", "n_cold", "n_disp", "pm_used", "rep", "items"):   # (alloc: the chunk differs)
            assert res["F0L13"][f] == res["F0L14"][f], f
        for k in ("F0L13", "F0L13_untrimmed"):           # (the freed room lands in H1 / LKB, never at H2's end)
            assert res[k]["pm_used"]["H2"] == res[k]["room"]["H2"], (pair, k, res[k]["pm_used"], res[k]["room"])
        print(f"  PAIR {'on ' if pair else 'off'}: hot {u['n_hot']} -> {t['n_hot']}, cold {u['n_cold']} -> "
              f"{t['n_cold']} (disp {t['n_disp']}); pm_used {t['pm_used']}")


def test_f0l_items_json():
    """build_variant's items: the persistent items (FLAGREP at REP - 16, inside the 865 words); PAIR off = the readers'
    pins. fn6b_island.f0l_json: F0L.LITE_REP_DROPPED and F0L.ITEMS ({name: [hex address, words]})."""
    for pair in (False, True):
        res = build(pair)
        it = res["F0L13"]["items"]
        assert it == res["F0L14"]["items"] == res["F0L13_untrimmed"]["items"]
        assert it["FLAGREP"] == [FLAGREP, 32], it["FLAGREP"]
        assert all(TAIL <= a and a + n <= TAIL + N_PERSIST for a, n in it.values()), it
        spans = sorted(it.values())
        assert all(a + n <= b for (a, n), (b, _m) in zip(spans, spans[1:])), "items overlap"
        if not pair:
            assert it == ITEMS_PAIR_OFF, it
        else:
            assert "WCH1" in it and "WADDR" not in it
        j = res["F0L13"]["json"]
        assert j == {"LITE_REP_DROPPED": DROPPED, "ITEMS": {k: [hex(a), n] for k, (a, n) in it.items()}}, j
        ju = res["F0L13_untrimmed"]["json"]
        assert ju == {"ITEMS": j["ITEMS"]}, f"an untrimmed F0L's json names dropped counters: {ju}"
        print(f"  PAIR {'on ' if pair else 'off'}: items " + " ".join(f"{k} {a:#x}+{n}" for k, (a, n) in
                                                                    sorted(it.items(), key=lambda kv: kv[1][0])))


class Skip(Exception):
    """A resource the test needs is not here (main prints SKIP and the reason; it is not a failure)."""


def test_trim_patches_in_pedal_patches():
    """REP_TRIM_PATCHES is the three counter tuples, and PEDAL_PATCHES holds them in order."""
    res = build(False)
    trim, ped = res["trim_patches"], res["pedal_patches"]
    assert len(trim) == 3 and all(b == "" for _a, b in trim), trim
    assert [n for p in trim for n in DROPPED if f"REP + {n}" in p[0]] == DROPPED, trim
    k = ped.index(trim[0])
    assert ped[k:k + 3] == trim, "PEDAL_PATCHES does not hold REP_TRIM_PATCHES in order"
    print(f"  REP_TRIM_PATCHES = PEDAL_PATCHES[{k}:{k + 3}] ({len(ped)} tuples)")


def test_pedal_patches_unchanged():
    """PEDAL_PATCHES equals the base commit's (FN_PAIR_BASE), value for value."""
    if not BASE:
        raise Skip("FN_PAIR_BASE is not set (the commit whose PEDAL_PATCHES to compare with)")
    ped = build(False)["pedal_patches"]
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()
    rel = os.path.relpath(os.path.join(HERE, "nam_pedal.py"), root).replace(os.sep, "/")
    p = subprocess.run(["git", "show", f"{BASE}:{rel}"], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, f"git show {BASE}:{rel} failed (set FN_PAIR_BASE to the base commit): {p.stderr[-300:]}"
    ns = {"__name__": "nam_pedal_base"}
    exec(compile(p.stdout, "nam_pedal_base", "exec"), ns)
    old = [list(p) for p in ns["PEDAL_PATCHES"]]
    assert old == ped, f"PEDAL_PATCHES differs from {BASE}'s"
    print(f"  PEDAL_PATCHES = {BASE}'s ({len(ped)} tuples)")


DFS_CHILD = r'''
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import fn6b_f0l as F
t = time.time()
big = F._dfs([7] * 60 + [6] * 60 + [4], [500, 499, 300], None, [1], steps=20000)
dt = time.time() - t
print("DFS " + json.dumps(dict(
    a=F._dfs([3, 2], [5, 5], None, [1]), b=F._dfs([3, 2], [5, 5]), c=F._dfs([3, 3], [5, 5], None, [1]),
    d=F._dfs([4, 3, 2], [5, 5], None, [0, 1]), e=F._dfs([5, 3, 2], [5, 5], None, [0, 1]),
    f=F._dfs([3, 2], [5, 5], None, [1], steps=1), g=F._dfs([3, 2], [5, 5], None, [1], steps=10),
    h=F._dfs([2, 3, 4], [5, 4], {2: 1}, [0]), big=big, big_s=dt, steps=F.FULL_STEPS)))
'''


def test_dfs_full():
    """_dfs's exact-fill search (pack's FILL): complete across bins with the same room, refused at once when no
    subset fills the bin, bounded by its step budget; the search without `full` is today's."""
    p = subprocess.run([sys.executable, "-c", DFS_CHILD, HERE], env=_env(False), cwd=HERE, capture_output=True,
                       text=True)
    line = [x for x in p.stdout.splitlines() if x.startswith("DFS ")]
    assert p.returncode == 0 and line, (p.stdout + p.stderr)[-2000:]
    r = json.loads(line[-1][4:])
    assert r["a"] == [1, 1], r["a"]                  # bin 1 filled exactly (bin 0 has the same room: not skipped)
    assert r["b"] == [0, 0], r["b"]                  # no `full`: the first packing, as before
    assert r["c"] is None and r["d"] is None, r      # no subset of 3, 3 makes 5; 4 + 3 + 2 cannot fill 5 + 5
    e = r["e"]
    assert e is not None and all(sum(n for n, b in zip([5, 3, 2], e) if b == k) == 5 for k in (0, 1)), e
    assert r["f"] is None and r["g"] == [1, 1], r    # the budget: 1 step is not enough, 10 are
    assert r["h"] == [0, 0, 1], r["h"]               # with a pin: 2 + 3 fill bin 0, 4 pinned in bin 1
    assert r["big"] is None and r["big_s"] < 30, r   # (a fill exists, 25 x 7 + 54 x 6, but this DFS does not reach it
    #                                                  within 20,000 steps: the budget ends the search, None)
    print(f"  7 small cases as wanted; a 121-item search stopped by its 20,000-step budget in {r['big_s']:.1f} s "
          f"(FULL_STEPS {r['steps']:,})")


TESTS = [test_f0l_trim, test_f0l_trim_sizes, test_f0l_items_json, test_trim_patches_in_pedal_patches,
         test_pedal_patches_unchanged, test_dfs_full]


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
        except (AssertionError, KeyError, ValueError, subprocess.CalledProcessError) as e:
            fails += 1
            print(f"  FAIL: {type(e).__name__}: {str(e)[:3000]}")
    print(f"{fails} failed" + (f", {skips} skipped" if skips else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
