"""helix-floor/docs/settings_list.json, the list of the Floor's Global Settings (docs/GLOBAL_SETTINGS.md shows it).

Without firmware: every setting is there once with how it is known, our IDs are the ones settings.py claims, and the
document's tables say what the list says. With the stock Floor 3.80.0 file (HX_FLOOR_HXF, marker `firmware`): labels,
types, ranges, defaults, value words and menu places are what the stock code gives.
"""
import copy
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "helix-floor" / "scripts"))
import settings_list as sl  # noqa: E402


@pytest.fixture(scope="module")
def m():
    return sl.load()


def test_list(m):
    assert sl.problems(m) == []


def test_document_shows_the_list(m):
    assert sl.doc_problems(m) == []


def test_a_changed_list_is_noticed(m):
    other = copy.deepcopy(m)
    row = next(r for r in other["settings"] if r["id"] == 61)
    row["ours"]["key"] = "something.else"
    del other["settings"][0]
    bad = sl.problems(other)
    assert any("ID 61" in b for b in bad) and any("not in the list: [0]" in b for b in bad)
    assert sl.doc_problems(other)


def test_our_settings_have_their_own_range(m):
    """ID 61's stock range is 0..1023; the IR/NAM filter has two values, so the list gives it its own range."""
    other = copy.deepcopy(m)
    row = next(r for r in other["settings"] if r["id"] == 61)
    assert (sl.as_built(row)["min"], sl.as_built(row)["max"]) == (0, 1)
    del row["ours"]["max"]
    bad = sl.problems(other)
    assert "ID 61: 2 words for our 0..1023" in bad and "ID 61 max: the list says 1023, the feature declares 1" in bad


@pytest.mark.firmware
def test_stock_file(m):
    hxf = os.environ.get("HX_FLOOR_HXF")
    if not hxf:
        pytest.skip("HX_FLOOR_HXF is not set")
    assert sl.stock_problems(m, hxf) == []
