"""Segment 1's tail is shared by the build's own modules and Look A: stage_main's LOOK_A / RESERVE are Look A's own."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOOR = ROOT / "helix-floor" / "floor"
sys.path.insert(0, str(FLOOR))


def test_tail_places_match_look_a():
    import focus_emmc
    import look_panel
    import stage_look
    import stage_main
    man = json.loads((FLOOR / "m4" / "look_a.json").read_text(encoding="utf-8"))
    assert int(man["parts"]["header"]["at"], 16) == stage_main.LOOK_A          # Look A's first local-SRAM part
    assert look_panel.VA + look_panel.CODE_LIMIT == stage_main.RESERVE == stage_look.RESERVE
    panel = man["parts"]["panel"]
    assert int(panel["at"], 16) + len((FLOOR / "m4" / panel["file"]).read_bytes()) <= stage_main.RESERVE
    assert stage_main.RESERVE < focus_emmc.END == 0x10092000                    # the reserve: the last 4 KB of the bank
