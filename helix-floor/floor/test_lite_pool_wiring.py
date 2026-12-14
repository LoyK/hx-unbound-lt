#!/usr/bin/env python3
"""NAM_LITE_POOL's wiring into the --full builds (both profiles' Lite kernels read the Lite pool): no build needed.

- test_profile_owns_the_switch: both profiles (fn_profile.DEBUG, RELEASE) set NAM_LITE_POOL=1, neither with
  NAM_FN_FULL_ONLY (the Full-only fallback: the IR slots), and the profile owns the name (fn_profile.OWNED: every build removes it
  from the caller's environment first); full_build_env follows.
- test_images_stage_env: the images steps' clean stages (build_floor2.images_stage_env) keep NAM_LITE_POOL beside
  NAM_FULL_A2 / NAM_FN_OVERLAY and drop every other NAM_* (and the extra prefixes); without the variable in the
  build's environment the stage has none.
- test_pool_arrived_bites: build_floor2.pool_arrived refuses an images step whose pickle says another switch state
  than the profile's, or none (a stage that lost the variable builds the stock immediates silently otherwise).
- test_lite_words: nam_floor.lite_words: n_chk's two instructions for the stock IR slots and for the pool (the pool's
  as phase 0 assembled them, 0xf01012a2f7c / 0xf02012a37fb), the two states differing in the immediate only.
- test_lite_sites: fn6c_checks.lite_sites on synthetic images (instructions packed as Entry 5 holds them, even and odd
  PM addresses, Blocks 0 and 3): finds each site and its mode and the normal words it occupies; refuses a missing
  site, a second copy, a mix of the two modes.
- test_lite_pool_json: the image json's FN6C.LITE_POOL (where the Lite kernels read, the pool's geometry, n_chk's
  sites, each kernel's stream symbols W_OFF / G_SDR / S_STREAM) for the host readers.

    python test_lite_pool_wiring.py"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PY = sys.executable


def run_child(code):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_", "FN6"))}
    env["PYTHONUTF8"] = "1"
    r = subprocess.run([PY, "-c", code, HERE], env=env, cwd=HERE, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    line = [x for x in r.stdout.splitlines() if x.startswith("OUT ")]
    assert line, r.stdout[-2000:]
    return json.loads(line[-1][4:])


_PROFILE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import build_floor2 as B
import fn_profile as P
ov = {"NAM_FN_OVERLAY": "x"}
full_only = {P.FULL_ONLY_ENV: "1"}
print("OUT " + json.dumps(dict(dbg=P.switches(ov), rel=P.switches({}), owned=list(P.OWNED),
                               dbg_env=B.full_build_env(ov), rel_env=B.full_build_env({}), env=B.FN6C_ENV,
                               full_only=[P.switches(full_only), P.switches(dict(ov, **full_only)), B.full_build_env(full_only)])))
"""


def test_profile_owns_the_switch():
    d = run_child(_PROFILE)
    assert d["dbg"].get("NAM_LITE_POOL") == "1", d["dbg"]
    assert d["rel"].get("NAM_LITE_POOL") == "1", d["rel"]
    assert "NAM_LITE_POOL" in d["owned"], d["owned"]
    assert d["dbg_env"].get("NAM_LITE_POOL") == "1" and d["rel_env"].get("NAM_LITE_POOL") == "1", (d["dbg_env"], d["rel_env"])
    assert d["env"].get("NAM_LITE_POOL") == "1", "FN6C_ENV is the release's"
    assert all("NAM_LITE_POOL" not in e for e in d["full_only"]), d["full_only"]


_STAGE = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import build_floor2 as B
os.environ.update(NAM_LITE_POOL="1", NAM_FULL_A2="a2", NAM_FN_OVERLAY="ov", NAM_TONE="1", FN6B_X="1", OTHER="o")
on = B.images_stage_env(("NAM_", "FN6B_"))
for k in ("NAM_LITE_POOL",):
    del os.environ[k]
off = B.images_stage_env(("NAM_",))
print("OUT " + json.dumps(dict(on=on, off=off)))
"""


def test_images_stage_env():
    d = run_child(_STAGE)
    on, off = d["on"], d["off"]
    assert {k: on.get(k) for k in ("NAM_LITE_POOL", "NAM_FULL_A2", "NAM_FN_OVERLAY", "OTHER")} == \
        {"NAM_LITE_POOL": "1", "NAM_FULL_A2": "a2", "NAM_FN_OVERLAY": "ov", "OTHER": "o"}, on
    assert "NAM_TONE" not in on and "FN6B_X" not in on, on
    assert "NAM_LITE_POOL" not in off and off.get("FN6B_X") == "1" and "NAM_TONE" not in off, off


def test_pool_arrived_bites():
    import build_floor2 as B
    assert B.pool_arrived({"lite_pool": True}, True, "x") is True
    assert B.pool_arrived({"lite_pool": False}, False, "x") is False
    for res, want in (({"lite_pool": False}, True), ({"lite_pool": True}, False), ({}, False), ({}, True)):
        try:
            B.pool_arrived(res, want, "the step")
        except AssertionError as e:
            assert "the step" in str(e), e
            continue
        raise AssertionError(f"pool_arrived accepted {res} for {want}")


_WORDS = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import nam_floor as nf
print("OUT " + json.dumps(dict(stock=nf.lite_words(False), pool=nf.lite_words(True))))
"""


def test_lite_words():
    d = run_child(_WORDS)
    s, p = d["stock"], d["pool"]
    assert p == [0xf01012a2f7c, 0xf02012a37fb], [hex(x) for x in p]
    assert [x >> 32 for x in s] == [x >> 32 for x in p] and [x & 0xFFFFFFFF for x in s] == [0x2AF982, 0x2B0201], \
        [hex(x) for x in s]


def _image(sites, filler=0x0F0000000000):
    """{normal word: word} of a code image: Block 3 PM 0xE4D60..0xE4D70 and Block 0 PM 0x8F000..0x8F008, every
    instruction `filler` but `sites` {pm: instruction}."""
    import fn1_layout as L
    img = {}
    for pm0, n in ((0xE4D60, 16), (0x8F000, 8)):
        ins = [sites.get(pm0 + k, filler + k) for k in range(n)]
        nw0 = L.nw3(pm0) if pm0 >= L.NW3 else L.nw0(pm0)
        img.update({nw0 + k: w for k, w in enumerate(L.pack48(ins))})
    return img


def test_lite_sites():
    import fn6c_checks as G
    stock, pool = (0xf01002af982, 0xf02002b0201), (0xf01012a2f7c, 0xf02012a37fb)
    words = {False: stock, True: pool}
    for mode, (r1, r2) in ((False, stock), (True, pool)):
        for a, b in ((0xE4D62, 0xE4D69), (0x8F003, 0xE4D60), (0xE4D6F, 0x8F000)):
            got = G.lite_sites(_image({a: r1, b: r2}), words)
            assert got["pool"] is mode and got["R1"] == a and got["R2"] == b, (hex(a), hex(b), got)
            import fn1_layout as L
            for name, pm in (("R1", a), ("R2", b)):
                nw = L.nw3(pm & ~1) if pm >= L.NW3 else L.nw0(pm & ~1)
                want = [nw, nw + 1] if pm % 2 == 0 else [nw + 1, nw + 2]
                assert got["words"][name] == want, (name, hex(pm), got["words"])
    bad = (({0xE4D62: stock[0]}, "R2"), ({0xE4D62: stock[0], 0xE4D69: stock[1], 0x8F001: stock[1]}, "R2"),
           ({0xE4D62: stock[0], 0xE4D69: pool[1]}, "mode"), ({}, "R1"))
    for sites, why in bad:
        try:
            G.lite_sites(_image(sites), words)
        except AssertionError as e:
            assert why in str(e), (why, str(e))
            continue
        raise AssertionError(f"lite_sites accepted {sites}")


_JSON = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import build_floor2 as B
res_c = {"lite_kernels": {"L": {"W_OFF": 0x4D70, "G_SDR": 0xE66D4, "S_STREAM": 0x48}}}
out = {}
for pool in (False, True):
    g2 = {"summary": {"images": {"lite_pool": {"pool": pool, "images": {"L": {"R1": "0xe4d64", "R2": "0xe4d6b"}}}}}}
    out[str(pool)] = B.lite_pool_json(res_c, g2)
print("OUT " + json.dumps(out))
"""


def test_lite_pool_json():
    """FN6C.LITE_POOL (build_floor2.lite_pool_json): the area the Lite kernels read (the pool's flag / slot 1's top in
    both profiles, the IR slots' with NAM_FN_FULL_ONLY), the pool's geometry, n_chk's sites and the stream symbols, as hex."""
    d = run_child(_JSON)
    p, s = d["True"], d["False"]
    assert (p["pool"], p["flag"], p["top"]) == (True, "0x12a2f7c", "0x12a37fb"), p
    assert (s["pool"], s["flag"], s["top"]) == (False, "0x2af982", "0x2b0201"), s
    assert p["pool_area"] == ["0x12a2f7c", "0x12e2ffc"] and p["pool_cap"] == "0x3bca80" and p["slot_words"] == 0x800
    assert p["kernels"] == {"L": {"W_OFF": "0x4d70", "G_SDR": "0xe66d4", "S_STREAM": "0x48"}}, p["kernels"]
    assert p["sites"] == {"L": {"R1": "0xe4d64", "R2": "0xe4d6b"}}


def main():
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print(f"PASS {name}")


if __name__ == "__main__":
    main()
