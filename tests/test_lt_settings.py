"""LT settings (settings.py NAM_LT=1, m4/settings.s) against the stock LT setting store, in unicorn.

The script helix-floor/floor/test_settings_lt.py holds the tests; this runs it in a child with NAM_LT=1.

- fast: no stock firmware. The LT module is assembled from source into a temporary binary and run against the stock LT
  store's low-ID record table at 0x284f0e34 (what stock getval, limits_get and the setter index IDs 0..0x88 from) and
  the separate high-ID table at 0x284ef980 (0xFA..0x17D). The setter stub writes the low table as stock does, so a
  module whose RECORDS points at 0x284ef980 shows values that never change (the previous bug); it also pins the stock
  category table addresses (S.TABLES) and m4/look_panel.c's LT PACK_AT to the same store.
- stock: the real stock LT Entry 0 (HX_LT_HXF): boot-loop limits calls, stock step -> SET_STEP -> stock setter, the
  stock slot lookup for Unbound and Look A's Preferences page 2 slots, and GET_VALUE -> fs_gv."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FLOOR = ROOT / "helix-floor" / "floor"
SCRIPT = FLOOR / "test_settings_lt.py"


def run(*args):
    env = dict(os.environ, NAM_LT="1", NAM_DSP_METER="1", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=FLOOR, env=env,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-4000:]
    return r.stdout


def test_lt_settings_fast():
    pytest.importorskip("unicorn")
    pytest.importorskip("ziglang")
    assert "lt settings fast: OK" in run()


@pytest.mark.firmware
def test_lt_settings_stock_path():
    stock = os.environ.get("HX_LT_HXF")
    if not stock:
        pytest.skip("set HX_LT_HXF to the stock Helix LT 3.80.0 .hxf")
    pytest.importorskip("unicorn")
    pytest.importorskip("ziglang")
    pytest.importorskip("capstone")
    assert "lt settings stock: OK" in run("--stock", stock)
