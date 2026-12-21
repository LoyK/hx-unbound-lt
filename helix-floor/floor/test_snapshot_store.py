"""snapshot_store (the UI's per-snapshot store of firmware 3.80.0) and the session 2 trial's checks
(auto/snapshot_slot_live.py), offline: synthetic records laid out as the Floor's dumps of 2026-12-20 show them
(floor1 b-snap*, floorF rec-0..3). No hardware, no firmware file.

    python -m pytest test_snapshot_store.py
"""
import os
import struct
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "auto"))
import snapshot_store as ss  # noqa: E402
import snapshot_slot_live as sl  # noqa: E402

MODEL = (9, 10, 11, 9, 9, 9, 9, 9)
INPUT = (0.6, 0.22, 0.32, 0.5, 0.5, 0.5, 0.5, 0.5)


def records(rowbytes=(0, 1)):
    b = bytearray(ss.SPAN)
    for k in range(ss.NSNAP):
        for j in range(ss.NENT):
            b[ss.entry_addr(k, j) - ss.REC0] = ss.FREE
        o = ss.entry_addr(k, 0) - ss.REC0
        b[o:o + 7] = bytes([rowbytes[0], 2]) + struct.pack("<I", MODEL[k]) + b"\0"
        o = ss.entry_addr(k, 1) - ss.REC0
        b[o:o + 7] = bytes([rowbytes[1], 3]) + struct.pack("<f", INPUT[k]) + b"\0"
        n = ss.REC * k + ss.NAME_OFF
        b[n:n + 11] = b"SNAPSHOT %d\0" % (k + 1)
    return bytes(b)


def table(rows=((0, 0), (1, 1)), block=1, ctl=0x13):
    t = bytearray(ss.ROW * ss.NROW)
    for j in range(ss.NROW):
        t[ss.ROW * j + 0x44] = ss.FREE
    for j, slot in rows:
        r = ss.ROW * j
        t[r + 0x10] = ctl
        struct.pack_into("<I", t, r + 0x2C, block)
        struct.pack_into("<I", t, r + 0x34, slot)
        t[r + 0x44] = j
    return bytes(t)


def test_addresses_match_the_dumps():
    assert ss.value_addr(1, 1) == 0x2818DF15, "snapshot 2's Input (0.22 in b-snap1)"
    assert ss.value_addr(2, 1) == 0x2818E1E9, "snapshot 3's Input (0.32 -> 0.33 in rec-0 / rec-1, D0 / D1)"
    assert ss.entry_addr(2, 0) == 0x2818E1E0
    assert ss.REC0 + ss.NAME_OFF == 0x2818DEAE, "SNAP_NAMES"
    assert ss.REC0 == ss.UI_MODEL + 0xD49A and ss.TABLE == 0x2818089C
    assert ss.SNAP_NOW == ss.REC0 + ss.SPAN + 0x29


def test_decode():
    e = ss.entries(records())
    assert [e[k][0][2] for k in range(8)] == list(MODEL)
    assert [round(e[k][1][2], 3) for k in range(8)] == list(INPUT)
    assert ss.name(records(), 2) == "SNAPSHOT 3"
    assert ss.snap_rows(table(), 1) == {0: 0, 1: 1}
    assert ss.snap_rows(table(), 2) == {}
    assert ss.snap_rows(table(ctl=1), 1) == {}, "an EXP row is not a snapshot entry"


def test_trial_checks():
    good = (bytes([0, 2]), table(), records())
    assert sl.check(*good) == []
    assert sl.check(bytes([1, 0]), table(), records()), "snapshot 2 active: refused"
    assert sl.check(bytes([0, 2]), table(rows=((0, 1), (1, 0))), records()), "rows the other way: refused"
    assert sl.check(bytes([0, 2]), table(), records(rowbytes=(ss.DROPPED, ss.DROPPED))), "dropped entries: refused"


def test_trial_writes_only_non_active_snapshots():
    for k, j, t, v in sl.WRITES:
        assert k != 0, "never the active snapshot (1)"
        at = ss.value_addr(k, j)
        assert ss.REC0 + ss.REC * k < at < ss.REC0 + ss.REC * (k + 1)
        assert len(ss.encode_value(t, v)) == 4
    assert [hex(ss.value_addr(k, j)) for k, j, _, _ in sl.WRITES] == ["0x2818df15", "0x2818e1e2"]
    assert ss.encode_value(2, sl.MODEL_NEW) == struct.pack("<I", 12)


DUMPS = os.environ.get("HX_SNAP_DUMPS", "")       # recording F's folder (rec-N.bin, tab-N.bin; KEEP-DESIGN.md)
HAVE_DUMPS = os.path.isfile(os.path.join(DUMPS, "rec-3.bin"))
RB = 0x2818DBE8                                     # rec-N.bin starts 2 bytes before REC0


def dump(n):
    rec = open(os.path.join(DUMPS, f"rec-{n}.bin"), "rb").read()[ss.REC0 - RB:ss.REC0 - RB + ss.SPAN]
    tab = open(os.path.join(DUMPS, f"tab-{n}.bin"), "rb").read()
    return bytearray(tab), bytearray(rec)


def same_rows(a, b):
    """Rows equal but for the list links (+0..+7, the firmware's own pointers)."""
    return all(a[ss.ROW * j + 8:ss.ROW * (j + 1)] == b[ss.ROW * j + 8:ss.ROW * (j + 1)] for j in range(ss.NROW))


@pytest.mark.skipif(not HAVE_DUMPS, reason="needs recording F (HX_SNAP_DUMPS: rec-0..3.bin, tab-0..3.bin)")
def test_the_stand_ins_replay_recording_f():
    """The emulator's stand-ins (snapshot_store.drop / recreate / set_value) do to the Floor's own bytes what the Floor
    did: a turn on snapshot 3 (rec-0 -> rec-1), the Version step A2 Lite -> Lite 16 (rec-1 -> rec-2, tab-1 -> tab-2),
    press-and-turn on Input on snapshot 1 (rec-2 -> rec-3, tab-2 -> tab-3: the re-create, then the turn's 0.62)."""
    t0, r0 = dump(0)
    t1, r1 = dump(1)
    ss.set_value(r0, 2, 1, 0x3EA8F5C2)                  # 3.3 on the dial, as the Floor stores it
    assert r0 == r1 and t0 == t1
    assert ss.drop(t1, r1, 1) == [0, 1]
    t2, r2 = dump(2)
    assert r1 == r2, "the records after the step"
    assert same_rows(t1, t2), "the table after the step"
    j = ss.recreate(t2, r2, 0x13, 4, 1, 1, 0, 0, 3, 0x3F199999, 0, 0x3F800000)
    assert j == 0
    ss.set_value(r2, 0, j, 0x3F1EB852)
    t3, r3 = dump(3)
    assert r2 == r3, "the records after the re-create and the turn"
    assert same_rows(t2, t3), "the table after the re-create"


def test_plan_is_a_dry_run(capsys):
    sys.argv = ["snapshot_slot_live.py", "on", "x.hxf"]
    sl.main()
    out = capsys.readouterr().out
    assert "dry run: nothing connected" in out and "0x2818df15" in out
