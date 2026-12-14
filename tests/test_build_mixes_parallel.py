"""build_mixes_parallel: the mixes it builds are the ones the serial builder would (mix_check: letters in the order of
build_floor2.MIX_LETTERS, bad mixes refused), each once."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "helix-floor" / "floor"))
sys.path.insert(0, str(ROOT / "helix-floor" / "scripts"))
import build_floor2 as bf  # noqa: E402
import build_mixes_parallel as bmp  # noqa: E402


def test_letters_are_put_in_order():
    assert bmp.parse_mixes(bf, "MS") == ["SM"]
    assert bmp.parse_mixes(bf, "FM,none,S") == ["MF", "", "S"]


def test_duplicates_are_dropped_after_normalising():
    assert bmp.parse_mixes(bf, "SM,MS,SM,none,,none") == ["SM", ""]


def test_all_is_the_pages_mixes():
    assert bmp.parse_mixes(bf, "all") == bf.page_mixes()


def test_a_bad_mix_is_refused():
    with pytest.raises(SystemExit):
        bmp.parse_mixes(bf, "SM,XX")
    with pytest.raises(SystemExit):
        bmp.parse_mixes(bf, "FP")
