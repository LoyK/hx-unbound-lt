"""The NAM blocks' own pictures (floor_emmc_art NAM_TYPE_ART, nam_type_icons/, store_input nam.type_pictures): the picture
store's header map by preset id, the A2 Lite's picture for capture slots with none of their own, and the editor file's
choice. (The icon store and the firmware's reading of it: helix-floor/floor/test_block_icons.py.) No Floor, no HX Edit:
the catalog is a small stand-in; the last test reads this PC's HX Edit when it is there."""
import os
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FLOOR = ROOT / "helix-floor/floor"
sys.path[:0] = [str(FLOOR / "auto"), str(FLOOR)]
PIL = pytest.importorskip("PIL")
pytest.importorskip("msgpack")                  # (floor_emmc_art -> floor_manifest)
from PIL import Image  # noqa: E402

import floor_emmc_art as fea  # noqa: E402
import nam_type_art  # noqa: E402
import store_input  # noqa: E402

N = 833
TYPES = {383: "full", 380: "lite", 516: "lite16", 517: "full", 572: "lite14", 768: "pedal"}
COLOURS = {"icons_io.png": (40, 200, 240), "icons_amp.png": (200, 120, 40)}


@pytest.fixture
def catalog(monkeypatch, tmp_path):
    """HX Edit's catalog, small: picture 0 an I/O sprite (which it gives 383, 516 and 517), picture 1 an amp (preset 3)."""
    import art_map
    monkeypatch.setattr(art_map, "build", lambda res=None: {"symbols": ["x"] * N, "pictures": list(COLOURS),
                                                            "ids": {383: 0, 516: 0, 517: 0, 3: 1}, "missing": [], "kinds": {}})
    monkeypatch.setattr(art_map, "open_picture", lambda rel, res=None: Image.new("RGB", (64, 64), COLOURS[rel]))
    monkeypatch.setattr(fea, "STORE_INPUT", None)
    cap = tmp_path / "capture.png"
    Image.new("RGB", (64, 64), (250, 250, 250)).save(cap)
    return tmp_path, str(cap)


def header_map(hdr):
    return struct.unpack_from(f"<{N}H", hdr, 24)


def test_the_committed_pictures_are_the_generators():
    """nam_type_icons/ is what nam_type_art.py draws (run it after changing the drawing), one 256 x 256 RGBA each. (Close,
    not byte for byte: another Pillow may round its font and scaling a little differently.)"""
    from PIL import ImageChops, ImageStat, __version__
    if tuple(int(x) for x in __version__.split(".")[:2]) < (10, 1):
        pytest.skip("nam_type_art.py needs Pillow 10.1 or later (its built-in font at a size)")
    assert set(TYPES.values()) == set(nam_type_art.TYPES) and fea.NAM_TYPE_ART == TYPES
    for kind in nam_type_art.TYPES:
        saved = Image.open(FLOOR / "nam_type_icons" / f"{kind}.png")
        assert saved.size == (256, 256) and saved.mode == "RGBA"
        diff = ImageStat.Stat(ImageChops.difference(saved, nam_type_art.draw(kind))).mean
        assert max(diff) < 2, f"{kind}.png differs from the drawing ({diff}): run nam_type_art.py"


def test_picture_store_map_by_type(catalog):
    _, cap = catalog
    hdr, pics, spp, _ = fea.build(8, nam=([cap], {1: 0}))
    mp = header_map(hdr)
    assert [mp[pid] for pid in sorted(TYPES)] == [2, 3, 4, 3, 5, 6], "after HX Edit's 2 pictures, by preset id"
    assert mp[517] == mp[383] and mp[3] == 1, "the engine A2 Full's picture (stored once); the other models as HX Edit's"
    assert len({pics[k] for k in range(2, 7)}) == 5 and pics[mp[383]] != pics[0], "five different pictures, no I/O arrows"
    assert struct.unpack_from("<H", hdr, 6)[0] == 8 == len(pics), "2 + 5 + the capture picture, which comes last"
    assert struct.unpack_from("<H", hdr, 1784)[0] == 381
    tab = struct.unpack_from("<128H", hdr, 1792)
    assert tab[0] == 7 and set(tab[1:]) == {0xFFFF}, "Focus View takes map[380] (the A2 Lite's) for a slot with none"


def test_picture_store_as_a_send_writes_it(catalog, monkeypatch):
    """floor_look.py send: scenes, cutout; one stored picture per gear picture, the types' among them."""
    import bg_store
    tmp, cap = catalog
    monkeypatch.setattr(bg_store, "categories", lambda: ({}, [None] * N))
    Image.new("RGB", (800, 480), (10, 20, 30)).save(tmp / "studio.png")
    assign = {"scenes": ["studio"], "default": "studio", "category": {}, "preset": {}, "stored": {}}
    hdr, pics, spp, bgs = fea.build(16, str(tmp), assign, None, cutout=True, nam=([cap], {1: 0}))
    mp = header_map(hdr)
    assert len({mp[pid] for pid in TYPES}) == 5 and 0xFFFF not in {mp[pid] for pid in TYPES}
    assert mp[383] == mp[517] != mp[516]
    assert len(pics) == len({mp[p] for p in range(N)} - {0xFFFF}) + 1 and len(bgs) == 1


def test_the_editors_file_chooses(catalog):
    tmp, cap = catalog
    mine = tmp / "mine.png"
    Image.new("RGB", (64, 64), (10, 250, 10)).save(mine)
    obj = {"format": 1, "nam": {"type_pictures": {"383": str(mine), "768": None, "516": str(mine)}}}
    fea.STORE_INPUT = store_input.normalize(obj)
    assert fea.STORE_INPUT["type_pictures"] == {383: str(mine), 768: None, 516: str(mine)}
    hdr, pics, _, _ = fea.build(8, nam=([], {}))
    mp = header_map(hdr)
    assert mp[768] == 0xFFFF, "null: no picture, the stock frame shows"
    assert mp[383] == mp[516] != 0 and pics[mp[383]][:128] == pics[mp[383]][:2] * 64, "the file's own png, stored once"
    assert mp[572] not in (0xFFFF, mp[383]) and mp[380] not in (0xFFFF, mp[383]), "ids it leaves out: the tools' own"
    ihdr, _, _ = fea.icons_build(4, nam=([cap], {1: 0}))
    imp = struct.unpack_from(f"<{N}H", ihdr, 144)
    assert imp[768] == 0xFFFF and imp[383] == imp[516]
    tab = struct.unpack_from("<128H", ihdr, 1920)
    assert tab[0] == struct.unpack_from("<H", ihdr, 12)[0] - 1 and set(tab[1:]) == {imp[380]}, "own icon, else the A2 Lite's"


def test_an_id_past_the_catalog_is_skipped_with_a_message(catalog, capsys):
    tmp, _ = catalog
    fea.STORE_INPUT = store_input.normalize({"format": 1, "nam": {"type_pictures": {"900": None, "3": None}}})
    hdr, _, _, _ = fea.build(8, nam=([], {}))
    assert "preset id 900 skipped" in capsys.readouterr().out
    assert header_map(hdr)[3] == 0xFFFF, "any model's id below the catalog's count is taken"


def test_a2_lite_with_no_picture_of_its_own(catalog):
    """The file takes the A2 Lite's picture off: its empty capture slots show the stock frame, as before the types."""
    _, cap = catalog
    fea.STORE_INPUT = store_input.normalize({"format": 1, "nam": {"type_pictures": {"380": None}}})
    ihdr, _, _ = fea.icons_build(4, nam=([cap], {3: 0}))
    tab = struct.unpack_from("<128H", ihdr, 1920)
    assert tab[2] != 0xFFFF and tab.count(0xFFFF) == 127


@pytest.mark.parametrize("bad, words", [
    ([1], "an object"), ({"x": None}, "not a preset id"), ({"0": None}, "1..999"), ({"383": 5}, "a path"),
    ({"383": "no/such/file.png"}, "does not exist")])
def test_store_input_refuses(bad, words):
    with pytest.raises(store_input.StoreInputError, match=words):
        store_input.normalize({"format": 1, "nam": {"type_pictures": bad}})


def test_store_input_without_the_field():
    assert store_input.normalize({"format": 1})["type_pictures"] is None
    assert store_input.CONTRACT == 8                    # (8: nam.type_pictures)


def test_this_pcs_hx_edit():
    """On a PC with HX Edit: the I/O sprites HX Edit gives Full (383) and Light 16 (516) are not what they show."""
    import art_map
    if not os.path.isfile(os.path.join(art_map.RES, "Helix.sym")):
        pytest.skip("no HX Edit on this PC")
    m = art_map.build()
    t = fea.art_with_types(m)
    for pid, kind in TYPES.items():
        assert t["pictures"][t["ids"][pid]] == os.path.abspath(FLOOR / "nam_type_icons" / f"{kind}.png")
    assert t["pictures"][:len(m["pictures"])] == m["pictures"], "HX Edit's pictures keep their indexes"
