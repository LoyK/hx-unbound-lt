"""version_knob v9, the snapshot keep: a version change keeps each snapshot's amp and each snapshot's value of every
snapshot-controlled knob of the block; everything else is as v7 / v8 (plain values kept, never reset; where the keep
cannot, v8's guard refuses with "SNAP " on the value text).

test_version_knob_v7's Floor (the stock knob panel, turn step and draw windows of 3.80.0 in unicorn, the UI's
controller table a stand-in at MODEL + 0x14c) with the UI's snapshot store added at MODEL + 0xd49a (8 records of
0x2d4 B, an entry of 7 B per table row; the playing snapshot at MODEL + 0xeb63), and the stock's own changes to the
table and the records as recording F saw them on a Floor (snapshot_store.drop / recreate, which
test_snapshot_store replays byte for byte against the Floor's dumps): the type change drops the block's rows and
overwrites their entries; the Controller knob's assignment 0x280a8d68 with 0x13 (press-and-turn) makes the row at
the first free place and puts the value of the moment into every record. A recall here sets each snapshot-controlled
parameter from the playing record (session 2 on the Floor: what a recall plays is what the record holds).

What only a Floor can show: that 0x280a8d68 called from a draw (as v7 calls it for EXP rows) fills the records the way
press-and-turn did, and when (the module re-checks the values on the next draws, so a later refill is written over
again); that the engine plays a written value on recall for every parameter type (session 2 showed Model and Input);
that a Model number the new version cannot play (the IR/NAM filter moves only the playing snapshot's) is handled on
recall; the sound at the step and at recalls; the drop rule with more than two rows (seen with two).

    HX_FLOOR_HXF=... python -m pytest test_version_knob_v9.py
"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import version_knob as vk  # noqa: E402
import snapshot_store as ss  # noqa: E402
import test_version_knob as tvk  # noqa: E402
import test_version_knob_v7 as v7  # noqa: E402
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP  # noqa: E402

REC = v7.MODEL + (ss.REC0 - ss.UI_MODEL)
NOW = v7.MODEL + (ss.SNAP_NOW - ss.UI_MODEL)
TAB = v7.ROWS
F1 = 0x3F800000


def f32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bounds(slot):
    """(type, min, max) of a Lite block's parameter as its snapshot row carries them (Model: int 1..128, the
    floorF rows; the others float 0..1)."""
    return (2, 1, 128) if slot == 0 else (3, 0, F1)


MODELS = [9, 10, 11, 9, 9, 9, 9, 9]
INPUTS = [f32(x) for x in (0.6, 0.22, 0.32, 0.5, 0.5, 0.5, 0.5, 0.5)]
BASS = [f32(x) for x in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)]


@unittest.skipUnless(tvk.HAVE, "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class FloorS(v7.FloorE):
    """rows: v7 tuples (ctl, word, block, slot, ..) at rows 0, 1, ..; snaps {row: 8 values} the records of the
    snapshot rows (their type from the parameter); now: the playing snapshot (0-based); free: rows left free first."""

    def __init__(self, rows=(), snaps=None, now=0, lag=0, **kw):
        super().__init__(rows=rows, **kw)
        self.lag, self.queue, self.retype = lag, [], None
        recs = bytearray(ss.SPAN)
        for k in range(ss.NSNAP):
            for j in range(ss.NENT):
                recs[ss.entry_addr(k, j) - ss.REC0] = ss.FREE
        for j, vals in (snaps or {}).items():
            slot = rows[j][3]
            t, lo, hi = bounds(slot)
            r = bytearray(self.u.mem_read(TAB + ss.ROW * j, ss.ROW))
            r[0x18:0x28] = bytes([t, 0, 0, 0]) + struct.pack("<I", lo) + bytes([t, 0, 0, 0]) + struct.pack("<I", hi)
            self.u.mem_write(TAB + ss.ROW * j, bytes(r))
            for k in range(ss.NSNAP):
                o = ss.entry_addr(k, j) - ss.REC0
                recs[o:o + ss.ENT] = bytes([j, t]) + struct.pack("<I", vals[k]) + b"\0"
        self.u.mem_write(REC, bytes(recs))
        self.u.mem_write(NOW, bytes([now]))

    def tab(self):
        return bytearray(self.u.mem_read(TAB, ss.ROW * ss.NROW))

    def recs(self):
        return bytearray(self.u.mem_read(REC, ss.SPAN))

    def put(self, tab=None, recs=None):
        if tab is not None:
            self.u.mem_write(TAB, bytes(tab))
        if recs is not None:
            self.u.mem_write(REC, bytes(recs))

    def entries(self):
        return ss.entries(self.recs())

    def snap_rows(self, block=5):
        return ss.snap_rows(self.tab(), block)

    def recall(self, k, block=5):
        """Snapshot k recalled: every snapshot-controlled parameter of the block set from record k."""
        self.u.mem_write(NOW, bytes([k]))
        e = self.entries()[k]
        for j, slot in self.snap_rows(block).items():
            row, t, v = e[j]
            assert row == j, (k, j, row)
            word = v if t != 3 else f32(v)
            self.params[block][slot] = (t, word)

    def values(self, slot, block=5):
        out = []
        for k in range(ss.NSNAP):
            self.recall(k, block)
            out.append(self.params[block][slot][1])
        return out

    def draw(self, knob, pid, **kw):
        q, self.queue = self.queue, []                      # a re-create whose records come late (lag): now
        for j, vals in q:
            r = self.recs()
            for k in range(ss.NSNAP):
                o = ss.entry_addr(k, j) - ss.REC0
                r[o:o + ss.ENT] = vals[k]
            self.put(recs=r)
        return super().draw(knob, pid, **kw)

    def _stub(self, u, addr, size, _):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        if addr == 0x28148A8C and self.drop and not self.refuse and not self.later:
            t, rc = self.tab(), self.recs()                 # the stock type change: rows and entries as the Floor
            ss.drop(t, rc, r[1])
            self.put(t, rc)
        if addr == v7.ASSIGN and r[1] == ss.SNAP_CTL:       # press-and-turn's re-create, as the Floor's
            sp = u.reg_read(UC_ARM_REG_SP)
            w0, slot, byte, x = struct.unpack("<iIII", u.mem_read(sp, 16))
            self.assigned.append((r[0], r[1], r[2], r[3], slot, byte & 0xFF, x))
            t, rc = self.tab(), self.recs()
            ptype, value = self.params[r[3]][slot]
            ty, lo, hi = bounds(slot)
            before = bytes(rc)
            j = ss.recreate(t, rc, r[1], r[2], r[3], slot, byte & 0xFF, x, self.retype or ptype, value, lo, hi)
            if self.lag and j is not None:                  # the records filled one draw later
                self.queue.append((j, [bytes(rc[ss.entry_addr(k, j) - ss.REC0:][:ss.ENT]) for k in range(8)]))
                rc = bytearray(before)
            self.put(t, rc)
            u.reg_write(UC_ARM_REG_R0, 1)
            u.reg_write(tvk.UC_ARM_REG_PC, u.reg_read(tvk.UC_ARM_REG_LR))
            return
        super()._stub(u, addr, size, _)


SNAP_MODEL = (0x13, 4, 5, 0)
SNAP_INPUT = (0x13, 4, 5, 1)
SNAP_BASS = (0x13, 4, 5, 2)


def floor(rows, snaps, now=1, **kw):
    """Block 5 (A2 Lite) selected on snapshot `now` (its values playing), knob 1 in Version."""
    f = FloorS(rows=rows, snaps=snaps, now=now, **kw)
    f.panel()
    f.select(5, 0, 380)
    for j, vals in snaps.items():                           # the playing snapshot's values are the block's now
        slot = rows[j][3]
        f.params[5][slot] = (bounds(slot)[0], vals[now])
    while f.state() != "version":
        f.short_press()
    f.draw(0, 380)
    return f


def codes(f, *want):
    return [x for x in f.trace() if x[1] in want]


def settle(f, pid, n=3):
    for _ in range(n):
        f.draw(0, pid)


@unittest.skipUnless(tvk.HAVE, "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class TestKeep(unittest.TestCase):
    def keep(self, rows, snaps, now=1, **kw):
        f = floor(rows, snaps, now=now, **kw)
        self.assertEqual(f.draw(0, 380)[0], b"A2 Lite", "keepable: no SNAP mark")
        plain = list(f.params[5])
        f.turn(delta=1)
        self.assertEqual(f.blocks[5], 516)
        self.assertEqual(f.snap_rows(), {}, "the step dropped the rows (the Floor's drop)")
        settle(f, 516)
        return f, plain

    def test_model_and_input_kept_on_every_snapshot_stubbed_body(self):
        f, plain = self.keep([SNAP_MODEL, SNAP_INPUT], {0: MODELS, 1: INPUTS})
        self.assertEqual(sorted(f.snap_rows().values()), [0, 1], "both entries made again")
        self.assertEqual(f.values(0), MODELS, "each snapshot's amp")
        self.assertEqual(f.values(1), INPUTS, "each snapshot's Input")
        f.recall(1)
        self.assertEqual(f.params[5][2:], plain[2:], "the knobs without a snapshot entry: as before the step")
        self.assertEqual([x[3:] for x in codes(f, 0x3D)], [(1, 2, 5)], "done after one checking draw")
        self.assertEqual(codes(f, 0x39, 0x37), [])
        t3a = codes(f, 0x3A)
        self.assertEqual([x[3:] for x in t3a], [(0, 0, 1), (1, 1, 1)], "saved: slot, row, snapshot 2 playing")
        t3c = codes(f, 0x3C)
        self.assertEqual([(x[2], x[5] & 0xFF, x[5] >> 8 & 0xFF, x[5] >> 16) for x in t3c],
                         [(0, 0b11111101, 0, 1), (1, 0b11111101, 0, 1)], "every record but the playing one written")

    def test_playing_snapshot_left_as_the_late_restore_made_it_stubbed_body(self):
        """The playing snapshot's record holds the value playing (the re-create's), never a write."""
        f, _ = self.keep([SNAP_INPUT], {0: INPUTS}, now=2)
        e = f.entries()
        j = list(f.snap_rows())[0]
        self.assertEqual(f32(e[2][j][2]), INPUTS[2])
        self.assertEqual([x[5] & 0xFF for x in codes(f, 0x3C)], [0b11111011])

    def test_three_steps_and_back_stubbed_body(self):
        """From snapshot 2: A2 Lite -> Lite 16 -> Lite 14 -> A2 Lite, the values read after each (session 3's steps)."""
        f = floor([SNAP_MODEL, SNAP_INPUT], {0: MODELS, 1: INPUTS}, now=1)
        last = -1
        for delta, pid in ((1, 516), (1, 572), (-1, 516), (-1, 380)):
            f.recall(1)
            f.turn(delta=delta)
            self.assertEqual(f.blocks[5], pid)
            settle(f, pid)
            done = [x[0] for x in codes(f, 0x3D) if x[0] > last]
            self.assertEqual(len(done), 1, pid)
            last = done[0]
            self.assertEqual(f.values(0), MODELS, pid)
            self.assertEqual(f.values(1), INPUTS, pid)

    def test_rows_move_and_are_looked_up_stubbed_body(self):
        """Another block's row first, an EXP row of this block, then the snapshot rows: after the drop the re-create
        takes the first free rows (EXP's old place first), not the old ones; the values follow them."""
        rows = [(2, 4, 7, 0), (0x13, 4, 7, 3), v7.EXP_BASS, SNAP_INPUT, SNAP_BASS]
        f = floor(rows, {1: BASS, 3: INPUTS, 4: BASS})
        other = [f.recs()[ss.entry_addr(k, 1) - ss.REC0:][:ss.ENT] for k in range(8)]
        f.turn(delta=1)
        settle(f, 516)
        self.assertEqual(f.snap_rows(), {3: 1, 4: 2}, "Input and Bass at rows 3 and 4 again (EXP back at 2)")
        self.assertEqual(f.values(1), INPUTS)
        self.assertEqual(f.values(2), BASS)
        self.assertEqual([f.recs()[ss.entry_addr(k, 1) - ss.REC0:][:ss.ENT] for k in range(8)], other,
                         "the other block's snapshot records untouched")
        self.assertEqual([a[1] for a in f.assigned], [1, 0x13, 0x13], "EXP, then the two snapshot entries")

    def test_rows_land_elsewhere_stubbed_body(self):
        """A free row 0 before the snapshot rows: re-made at rows 0 and 1, the records written there."""
        rows = [(2, 4, 7, 0), SNAP_MODEL, SNAP_INPUT]
        f = floor(rows, {1: MODELS, 2: INPUTS})
        f.u.mem_write(TAB + 0x44, b"\x40")                  # the other block's row removed: row 0 free
        f.turn(delta=1)
        settle(f, 516)
        self.assertEqual(f.snap_rows(), {0: 0, 1: 1})
        self.assertEqual(f.values(0), MODELS)
        self.assertEqual(f.values(1), INPUTS)

    def test_late_records_are_waited_for_stubbed_body(self):
        """The re-create's records come a draw later: the first pass waits (T 3C waiting), the next writes, the next
        finds all in place."""
        f = floor([SNAP_INPUT], {0: INPUTS}, lag=1)
        f.turn(delta=1)
        settle(f, 516, 4)
        self.assertEqual(f.values(1), INPUTS)
        t3c = codes(f, 0x3C)
        self.assertEqual(t3c[0][5] >> 8 & 0xFF, 0b11111101, "first: every non-playing record waiting")
        self.assertEqual(t3c[1][5] & 0xFF, 0b11111101, "then written")
        self.assertEqual(len(codes(f, 0x3D)), 1)

    def test_overwritten_values_are_written_again_stubbed_body(self):
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)                                      # re-created, written
        r = f.recs()
        j = list(f.snap_rows())[0]
        ss.set_value(r, 5, j, f32(0.5))                     # a late refill puts the value of the moment back
        f.put(recs=r)
        settle(f, 516)
        self.assertEqual(f.values(1), INPUTS)
        self.assertEqual(len(codes(f, 0x3D)), 1)

    def test_records_never_right_gives_up_stubbed_body(self):
        """The re-made entry never of the saved type: no write, T 37 6 after 16 draws (nothing half written)."""
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.retype = 2
        f.turn(delta=1)
        settle(f, 516, 20)
        g = codes(f, 0x37)
        self.assertEqual([x[3] for x in g], [6])
        self.assertTrue(all(x[5] & 0xFF == 0 for x in codes(f, 0x3C)), "never written")

    def test_another_block_selected_stops_it_stubbed_body(self):
        f = floor([SNAP_INPUT], {0: INPUTS}, lag=1)
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)                                      # re-created, waiting
        f.select(6, 0, 380)
        f.draw(0, 380)
        self.assertEqual([x[3] for x in codes(f, 0x37)], [2])

    def test_second_step_while_pending_refused_stubbed_body(self):
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.turn(delta=1)
        f.turn(delta=1)                                     # before the draws re-made the entry
        self.assertEqual(f.blocks[5], 516)
        r = codes(f, 0x39)
        self.assertEqual([(x[2], x[3], x[5]) for x in r], [(6, 5, 572)])
        settle(f, 516)
        self.assertEqual(f.values(1), INPUTS)

    def test_browser_card_keeps_too_stubbed_body(self):
        f = FloorS(rows=[SNAP_MODEL], snaps={0: MODELS})
        calls = tvk.TestBrowserCard.run_assign(None, f, 1, 380)
        self.assertIn("old", tvk.kinds(calls), "not refused")
        self.assertEqual([x[3:] for x in codes(f, 0x3A)], [(0, 0, 0)], "the Model's snapshot values saved")


@unittest.skipUnless(tvk.HAVE, "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class TestRefused(unittest.TestCase):
    def refused(self, rows, snaps, reason, now=1, setup=None):
        f = floor(rows, snaps, now=now)
        if setup:
            setup(f)
        self.assertEqual(f.draw(0, 380)[0], b"SNAP A2 Lite", "the guard's text")
        before = list(f.params[5])
        recs = f.recs()
        f.turn(delta=1)
        self.assertEqual(f.blocks[5], 380, "no type change")
        self.assertEqual(f.params[5], before)
        self.assertEqual(f.recs(), recs, "the records untouched")
        r = codes(f, 0x39)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0][2], reason)
        settle(f, 380)
        self.assertEqual(f.assigned, [])
        return r[0]

    def test_model_outside_1_127_stubbed_body(self):
        for bad in (0, 128):
            self.refused([SNAP_MODEL], {0: MODELS[:4] + [bad] + MODELS[5:]}, 4)

    def test_record_not_as_its_row_stubbed_body(self):
        def bad(f):
            r = f.recs()
            r[ss.entry_addr(6, 1) - ss.REC0] = ss.DROPPED
            f.put(recs=r)
        self.refused([SNAP_MODEL, SNAP_INPUT], {0: MODELS, 1: INPUTS}, 3, setup=bad)

    def test_type_differs_between_records_stubbed_body(self):
        def bad(f):
            r = f.recs()
            r[ss.entry_addr(3, 0) - ss.REC0 + 1] = 3
            f.put(recs=r)
        self.refused([SNAP_MODEL], {0: MODELS}, 3, setup=bad)

    def test_keep_off_is_v8_stubbed_body(self):
        def off(f):
            f.u.mem_write(tvk.BASE + f.syms["vk_skeep"], b"\0")
        t = self.refused([SNAP_INPUT], {0: INPUTS}, 1, setup=off)
        self.assertEqual(t[3:6], (5, 1, 516), "block, slot, target as v8")

    def test_more_rows_than_room_stubbed_body(self):
        rows = [(1, 0, 5, s) for s in range(3, 8)] + [SNAP_MODEL, SNAP_INPUT, SNAP_BASS, (0x13, 4, 5, 6)]
        self.refused(rows, {5: MODELS, 6: INPUTS, 7: BASS, 8: BASS}, 2)

    def test_snapshot_byte_stubbed_body(self):
        def bad(f):
            f.u.mem_write(NOW, b"\x09")
        self.refused([SNAP_INPUT], {0: INPUTS}, 5, setup=bad)


from test_snapshot_store import DUMPS  # noqa: E402  (HX_SNAP_DUMPS)
RB = 0x2818DBE8


@unittest.skipUnless(tvk.HAVE and os.path.isfile(os.path.join(DUMPS, "rec-1.bin")),
                     "needs HX_FLOOR_HXF and recording F (HX_SNAP_DUMPS)")
class TestRecordingF(unittest.TestCase):
    def test_the_floors_own_bytes_stubbed_body(self):
        """Recording F's table and records (tab-1 / rec-1: Model 9 / 10 / 11, Input 6.0 / 2.2 / 3.3 on snapshots
        1 / 2 / 3, block 1, snapshot 1 playing) in the stand-in; the step A2 Lite -> Lite 16 through v9: every record's
        entries 0 and 1 end byte for byte as rec-1 had them (where the stock step left rec-2)."""
        tab = open(os.path.join(DUMPS, "tab-1.bin"), "rb").read()
        rec = open(os.path.join(DUMPS, "rec-1.bin"), "rb").read()[ss.REC0 - RB:ss.REC0 - RB + ss.SPAN]
        f = FloorS()
        f.put(tab, rec)
        f.u.mem_write(NOW, b"\0")
        f.panel()
        f.select(1, 0, 380)
        f.params[1][0] = (2, 9)
        f.params[1][1] = (3, 0x3F199999)
        while f.state() != "version":
            f.short_press()
        self.assertEqual(f.draw(0, 380)[0], b"A2 Lite")
        f.turn(delta=1)
        self.assertEqual(f.blocks[1], 516)
        settle(f, 516)
        got = f.recs()
        for k in range(ss.NSNAP):
            for j in (0, 1):
                o = ss.entry_addr(k, j) - ss.REC0
                self.assertEqual(got[o:o + ss.ENT], rec[o:o + ss.ENT], (k, j))
        self.assertEqual(got, rec, "and nothing else in the records")
        self.assertEqual(ss.snap_rows(f.tab(), 1), {0: 0, 1: 1})


class TestLayout(unittest.TestCase):
    def test_layout(self):
        code, syms = vk.load()
        self.assertEqual(code[syms["vk_skeep"]], 1, "the keep on by default")
        self.assertEqual(syms["vk_svals"] + 8 * 8 * 4, syms["vk_buf"])
        self.assertLessEqual(len(code), vk.HOME_END - vk.HOME)


if __name__ == "__main__":
    unittest.main()
