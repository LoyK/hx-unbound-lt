"""The Full store's store code, unmodified, against Lite store files a later firmware writes (the Lite store's format):
kind 2 (Lite, layer byte 0 / 16 / 14 in the header's flags byte) and kind 3 (Pedal), an 8,192-byte payload in WAV order,
layout and value map 0. Unicorn, the release image's real store modules (the harness of test_store_cmd / test_store_emmc).

What Full store must do with them (the "foreign" rule the format relies on: no fmt bump):
  - classify FOREIGN with the header read (never OK, never DAMAGED / needs-fix: occ_cmp lets a REPLACE take those);
  - LIST shows them with their kind (key 5) and state FOREIGN (key 16);
  - AFB's store_read_capture refuses them: a Full block on that number is silent;
  - the name cache holds EMPTY for them: the Full knob (4.13) never steps to them, the title shows no name;
  - BEGIN without a number skips them (they are not empty);
  - a Full REPLACE onto them is -67 (another capture's id); a Full whose cid equals a stored Lite's is -67 anywhere
    (ce_find_cid compares the id of every non-empty file): the editor's per-kind cid rule keeps the two apart;
  - DELETE by number with the Lite's cid removes it (the only way Full store changes such a file; the user's own act).
Needs HX_FLOOR_HXF as test_store_cmd.  usage: python test_store_foreign_lite.py"""
import os
import random
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nam_store as NS  # noqa: E402
import test_store_emmc as T  # noqa: E402
from test_store_cmd import booted, begin_p, cache, NAMED, TEMPTY, RELEASE_ENV  # noqa: E402
FULL_ENV = dict(RELEASE_ENV, NAM_STORE_LITE="0")     # the Full-only bins whatever HX_STORE_LITE says (as test_store_lite.OFF_ENV)
from test_store_emmc import store_card, put_slot, slot_img, rec, cid_of  # noqa: E402

KIND_LITE, KIND_PEDAL = 2, 3
LITE_PLEN = 8192


def lite_payload(seed, pedal=False):
    """A Lite / Pedal store payload: the 2,048 IR-slot words in WAV order (sample 0 first)."""
    rnd = random.Random(seed)
    n = 627 if pedal else 1871
    head = [0.5, -0.5, 3.0, 1.0, n / 1024.0, 0.0, 0.0, 0.0]
    body = [rnd.uniform(-1, 1) for _ in range(n)]
    return struct.pack("<2048f", *(head + body + [0.0] * (2048 - 8 - n)))


def lite_header(f, data, cid, name, kind=KIND_LITE, layers=0):
    h = bytearray(128)
    struct.pack_into("<IHBBHH", h, 0, NS.NAMC, NS.STORE_FMT, kind, layers, f + NS.LO - 1, 0)
    struct.pack_into("<IIII", h, 0x0C, 0, 0, len(data), zlib.crc32(data))
    h[0x20:0x30] = cid
    h[0x30:0x30 + len(name)] = name
    struct.pack_into("<I", h, 0x7C, zlib.crc32(bytes(h[:0x7C])))
    return bytes(h)


def lite_cid(seed):
    return bytes(random.Random(seed * 13 + 5).randrange(256) for _ in range(16))


LITES = {2: (KIND_LITE, 0), 3: (KIND_PEDAL, 0), 5: (KIND_LITE, 16), 7: (KIND_LITE, 14)}


def lite_card(fulls=(1, 4)):
    card = store_card(list(fulls))
    for f, (kind, layers) in LITES.items():
        d = lite_payload(f, pedal=kind == KIND_PEDAL)
        body = lite_header(f, d, lite_cid(f), f"lite {f}".encode(), kind, layers) + d
        assert len(body) == 128 + LITE_PLEN
        put_slot(card, f, slot_img(rec("V", len(body), 1), rec("Z"), body))
    return card


def test_store_treats_lite_files_as_foreign():
    fl = booted(lite_card(), env=FULL_ENV)
    for f in LITES:
        assert fl.core("CLASSIFY", f, 1) == NS.ST_FOREIGN, f
        assert fl.core("CLASSIFY", f, 0) == NS.ST_OK, f                  # without the header: a clean non-empty file
    info = fl.op({1: 0})[1]
    assert info[5] == 1, info                                            # the mount: Lite files do not stop it
    r = fl.op({1: 1})
    assert r[0] == "ok", r
    ents = {e[11]: e for e in r[1][2]}
    assert sorted(ents) == [1, 2, 3, 4, 5, 7], sorted(ents)
    for f, (kind, _layers) in LITES.items():
        assert ents[f][5] == kind and ents[f][16] == NS.ST_FOREIGN and ents[f][6] == LITE_PLEN, ents[f]
        assert ents[f][9] == lite_cid(f), ents[f]
    for f in (1, 4):
        assert ents[f][5] == NS.KIND_FULL and ents[f][16] == NS.ST_OK
    for f in LITES:
        assert fl.read_capture(f)[0] < 0, f                              # AFB never reads them
    assert fl.read_capture(1)[0] == NS.PLEN
    for f in LITES:
        assert cache(fl, f)[0] == TEMPTY, (f, cache(fl, f))              # the Full knob and the title skip them
    assert cache(fl, 1)[0] == NAMED and cache(fl, 4)[0] == NAMED
    # BEGIN without a number: the lowest empty one (6), not a Lite's
    r = fl.op(begin_p(40))
    assert r[0] == "ok" and r[1][11] == 6, r
    fl = booted(lite_card(), env=FULL_ENV)
    fl.op({1: 0})
    for f in LITES:
        assert fl.op(begin_p(40, k11=f, k13=1)) == ("err", -67), f      # a Full REPLACE onto a Lite: another capture
        assert fl.op(begin_p(40, k11=f)) == ("err", -67), f             # (no REPLACE: occupied, as before)
    r = fl.op(begin_p(40, k9=lite_cid(2)))                               # a Full with a stored Lite's cid: -67
    assert r == ("err", -67), r
    # DELETE by number with the Lite's cid (armed): removed; the others stay
    assert fl.arm() == ("ok", {14: 1})
    r = fl.op({1: 6, 11: 2, 9: lite_cid(2)})
    assert r == ("ok", {11: 2}), r
    assert fl.core("CLASSIFY", 2, 1) == NS.ST_EMPTY and fl.core("CLASSIFY", 3, 1) == NS.ST_FOREIGN
    assert fl.arm() == ("ok", {14: 1})
    assert fl.op({1: 6, 11: 3, 9: cid_of(3)})[0] == "err"               # another id: refused, the Pedal stays
    assert fl.core("CLASSIFY", 3, 1) == NS.ST_FOREIGN


TESTS = [v for k, v in list(globals().items()) if k.startswith("test_")]

if __name__ == "__main__":
    sys.exit(1 if T.run(TESTS, sys.argv) else 0)
