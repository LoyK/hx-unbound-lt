"""Per-block looks (helix-floor/floor/block_look.py, m4/block_look.s) in a whole built main program.

Builds stage_main from the stock Floor 3.80.0 file (HX_FLOOR_HXF, not in the repo) for the builder's meter mix (M: the
module goes after segment 1) and the pedal + meter mix (PM: the seg0 cave), with NAM_BLOCK_LOOK=0 and with it on, and:
  - NAM_BLOCK_LOOK=0 is byte for byte the image from before per-block looks (pinned MD5, as test_floor_tables_sdram)
  - on: only segment 1's length, the module's bytes, the Focus module's two sites and the identify reply's "blk" in "feat"
    differ
  - Focus View run from the built image's own bytes (helix-floor/floor/test_block_look.py's harness): with no block
    table on the card it draws, reads and asks exactly what the NAM_BLOCK_LOOK=0 image does; with one it follows it
"""
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FLOOR = ROOT / "helix-floor" / "floor"
sys.path.insert(0, str(FLOOR))
import block_look  # noqa: E402
import focus_emmc  # noqa: E402
import stage_main as sm  # noqa: E402
import unbound_info  # noqa: E402

TOOLS = ROOT / "tools"
NAMES = ROOT / "helix-floor" / "names" / "real_names.csv"
WEB = {"NAM_PAIR": "1", "NAM_NOSENT": "1", "NAM_LB_B0": "2", "NAM_SCREEN_MIRROR": "1", "NAM_CLK_STOP": "1",
       "NAM_DSP_COST": "3250", "NAM_DSP_METER": "1", "NAM_FOCUS_VIEW": "1", "NAM_EMMC_ART": "1", "NAM_NAMES": str(NAMES)}
PEDAL = {"NAM_KERNEL": "nam_floor5", "NAM_DIAG": "1", "NAM_PEDAL": "1", "NAM_LAYERS": "1"}
MODEL_KEYS = ("NAM_KERNEL", "NAM_DIAG", "NAM_PAIR", "NAM_NOSENT", "NAM_LB_B0", "NAM_PEDAL", "NAM_LAYERS", "NAM_DSP_COST")
# mix -> (stage_main environment, Entry 0's MD5 with NAM_BLOCK_LOOK=0 = the image before per-block looks, or None)
MIXES = {
    "web_MN": (WEB, "12c67614f6f46c08acdf8140abf9ed9f"),           # test_floor_tables_sdram's pin (flag off)
    "web_PMN": ({**WEB, **PEDAL}, None),                            # the module in the seg0 cave
}


def run(*args, env=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("NAM_")}
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=ROOT,
                       env={**clean, "PYTHONUTF8": "1", **(env or {})})
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    return r.stdout


@pytest.fixture(scope="module")
def builds(tmp_path_factory):
    """mix -> (Entry 0 with NAM_BLOCK_LOOK=0, Entry 0 with it on, the on build's log)."""
    stock = os.environ.get("HX_FLOOR_HXF")
    if not stock:
        pytest.skip("HX_FLOOR_HXF is not set")
    import patch_amp as pa
    d = tmp_path_factory.mktemp("block_look")
    run(TOOLS / "hxf.py", "unpack", stock, d / "s0.l6ia")
    run(FLOOR / "stage_slots2.py", d / "s0.l6ia", d / "s1.l6ia")
    out = {}

    def build(mix):
        if mix not in out:
            env = MIXES[mix][0]
            s2 = d / f"{mix}_s2.l6ia"
            run(FLOOR / "stage_model.py", d / "s1.l6ia", s2,
                env={"NAM_KERNEL": "nam_floor5", "NAM_MAX_BLOCKS": "16", **{k: v for k, v in env.items() if k in MODEL_KEYS}})
            e0, log = [], ""
            for flag in ("0", "1"):
                dst = d / f"{mix}_{flag}.l6ia"
                log = run(FLOOR / "stage_main.py", s2, dst,
                          env={"NAM_MAX_BLOCKS": "16", **MIXES[mix][0], "NAM_BLOCK_LOOK": flag})
                e0.append(pa.get_entry_swapped(pa.load_l6ia_from_any(str(dst))[0], sm.E_MAIN))
            out[mix] = (e0[0], e0[1], log)
        return out[mix]
    return build


def block_at(log):
    line = next(x for x in log.splitlines() if x.startswith("block looks: "))
    return int(line.split(" at ")[1].split(" ")[0], 16)


def segs(e0):
    return [(d, e0[p:p + n]) for _, p, n, d, _ in sm.segments(e0)]


@pytest.mark.firmware
@pytest.mark.parametrize("mix", MIXES)
def test_off_is_the_image_before(builds, mix):
    if MIXES[mix][1] is None:
        pytest.skip("no image of this mix pinned from before per-block looks")
    off, _, _ = builds(mix)
    assert hashlib.md5(off).hexdigest() == MIXES[mix][1]


@pytest.mark.firmware
def without_blk(va, y, at):
    """A segment of the image with block looks, with the identify reply's "blk" taken out of its "feat" array (one
    fixstr of 4 bytes, the array's count one less, the info module's ui_len 4 less) and 4 zero bytes put back at the
    table's end, so what follows the info module (the settings module at its fixed place, the block-look module)
    keeps its address -> (bytes, the module's address in them)."""
    i = y.find(b"\xa3blk")
    if i < 0:
        return y, at
    f = y.rfind(b"\xa4feat", 0, i)
    assert f >= 0 and 0x91 <= y[f + 5] <= 0x9f and i - (f + 6) < 64, "blk is not in the identify reply's feat"
    _, syms = unbound_info.load()
    head = y.rfind(b"\xa3fmt", 0, f) - 1                       # the table's map head: the module starts ui_table before it
    ln = head - syms["ui_table"] + syms["ui_len"]
    assert head >= 0 and 0 < struct.unpack_from("<I", y, ln)[0] <= unbound_info.MAX_TABLE, "ui_len is not where it should be"
    y = bytearray(y)
    end = head + struct.unpack_from("<I", y, ln)[0]           # the table's end: the info module's end
    assert not va + i < at < va + end, "the block-look module is inside the identify table"
    struct.pack_into("<I", y, ln, struct.unpack_from("<I", y, ln)[0] - 4)
    y = bytes(y[:f + 5]) + bytes([y[f + 5] - 1]) + bytes(y[f + 6:i]) + bytes(y[i + 4:end]) + bytes(4) + bytes(y[end:])
    return y, at


@pytest.mark.parametrize("mix", MIXES)
def test_on_differs_only_where_it_should(builds, mix):
    off, on, log = builds(mix)
    at = block_at(log)
    assert ("seg0 cave" in log) == (at < focus_emmc.VA) and (at < focus_emmc.VA) == ("NAM_PEDAL" in MIXES[mix][0])
    a, b = segs(off), segs(on)
    assert [x[0] for x in a] == [x[0] for x in b]
    module = block_look.build(at)
    sites = {focus_emmc.VA + o: v for o, v in block_look.patches(at).items()}
    assert sum(y.count(b"\xa3blk") for _, y in b) == 1 and not any(b"\xa3blk" in x for _, x in a)
    for (va, x), (_, y) in zip(a, b):
        y, mod_at = without_blk(va, y, at)                    # the identify reply's "feat" gains "blk": taken out again
        n = min(len(x), len(y))
        for i in (i for i in range(n) if x[i] != y[i]):
            v = va + i
            assert mod_at <= v < mod_at + len(module) or any(s <= v < s + 4 for s in sites), hex(v)
        if len(y) > len(x):                                   # segment 1 grew: by the module, at its end
            assert va + len(x) <= mod_at and y[mod_at - va:] == module and not any(y[len(x):mod_at - va])
    im = sm.Image(on)
    assert im.rd(at, len(module)) == module
    for s, v in sites.items():
        assert im.rd(s, 4) == v


@pytest.mark.firmware
@pytest.mark.parametrize("mix", MIXES)
def test_focus_view_from_the_built_image(builds, mix):
    pytest.importorskip("unicorn")
    import test_block_look as tb
    off, on, _ = builds(mix)
    key, value = block_look.key, block_look.value
    stored = tb.stored_table({4: 2})
    for blocks in (None, bytes(3072), b"\xff" * 3072):        # no table on the card: as the image before
        old, sto = tb.machine(image=segs(off), stored=stored)
        new, stn = tb.machine(image=segs(on), blocks=blocks, stored=stored)
        for pid, slot, preset in ((5, 0, 0), (tb.NAM_PID, 3, 0), (7, 0, 4), (tb.NAM_PID, 3, 4), (5, 0, 1)):
            assert old(pid, slot, preset) == new(pid, slot, preset), (pid, slot, preset)
            assert sto["reads"] == stn["reads"] and sto["asked"] == stn["asked"]
        assert len(stn["blreads"]) == 1
    t = block_look.table({key(4, 5): value(3), key(4, 0x8000 | 3): value(0xFE, 2), key(0, 7): value(0xFF, 3)})
    run_, st = tb.machine(image=segs(on), blocks=t, stored=stored)
    assert tb.bg_of(run_(5, 0, 4)) == 3                       # the block's scene over the preset's (2)
    for pid in tb.NAM_IDS:
        fb = run_(pid, 3, 4)
        assert tb.bg_of(fb) == 0 and tb.pic_of(fb) == 2, pid  # each NAM block, Model 3: the model's own scene, picture 2
    fb = run_(7, 0, 0)
    assert tb.pic_of(fb) == 3                                 # picture only
    assert struct.unpack_from("<4s", bytes(st["mu"].mem_read(block_look.BLT, 4)))[0] == b"HXBL"
