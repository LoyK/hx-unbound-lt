"""version_knob v9, the snapshot keep: a version change keeps each snapshot's amp and each snapshot's value of every
snapshot-controlled knob of the block; everything else is as v7 / v8 (plain values kept, never reset; where the keep
cannot, v8's guard refuses, T 39). Two knobs, step 1: the change is the browser's block-type card (Floor.vturn picks the
card a version step would: vk_assign -> vk_keep, the same keep).

test_version_knob_v7's Floor (the stock knob panel, turn step and draw windows of 3.80.0 in unicorn, the UI's
controller table a stand-in at MODEL + 0x14c) with the UI's snapshot store added at MODEL + 0xd49a (8 records of
0x2d4 B, an entry of 7 B per table row; the playing snapshot at MODEL + 0xeb63), and the stock's own changes to the
table and the records as recording F saw them on a Floor (snapshot_store.drop / recreate, which
test_snapshot_store replays byte for byte against the Floor's dumps): the type change drops the block's rows and
overwrites their entries; the Controller knob's assignment 0x280a8d68 with 0x13 (press-and-turn) makes the row at
the first free place and puts the value of the moment into every record. A recall here sets each snapshot-controlled
parameter from the playing record (session 2 on the Floor: what a recall plays is what the record holds).

v9.1 (the review of v9): the keep ends in the draw that ends the late restore (the step's own on the Floor), follows its
block whatever is selected, writes nothing past another preset's load (PRESET_IDX) or a change of the block, uses the
snapshot playing at the save, and takes the filter's number as in place.
v9.2 (the second review): the records are the stock's COMPACT lists (snapshot_store: append at COUNT, remove shifts
down, from the disassembly); the keep finds each entry by its row byte, writes only its own re-made rows' entries,
waits for an entry not there yet (at most SFIX_WAIT draws, else T 37 6), then re-checks SFIX_CHECK draws.

What only a Floor can show: that 0x280a8d68 called from the step's own redraw (as v7 calls it for EXP rows) fills the
records at once as press-and-turn did (floor3 says so for the draw after: T 3C waiting 0) and nothing refills them
later (v9.1 no longer looks again); that the descriptor keeps the new type once shown (else T 0A 3 ends the keep);
that PRESET_IDX changes on every load of another preset; that the engine plays a written value on recall for every
parameter type (session 2 showed Model and Input); what a snapshot whose Model the new version has no capture for
plays on recall (the filter moves only the playing one's number; the records keep theirs); the sound at the step and
at recalls; the drop rule with more than two rows. snapshot_store.drop assumes the two-row rule of recording F
generalises: each of the block's rows takes the next row's type and value, the last its own; the keep does not depend
on it (it saves before the drop and writes every non-playing record after the re-create), only this stand-in does.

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
CNT = v7.MODEL + (ss.COUNT - ss.UI_MODEL)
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
    snapshot rows (their type from the parameter), appended to the lists in `order` (rows; default row order) as the
    stock appends them; now: the playing snapshot (0-based). lag: the slots whose re-create appends its entry only at
    the next draw (True: all), a stand-in of a late fill."""

    def __init__(self, rows=(), snaps=None, now=0, lag=(), order=None, **kw):
        super().__init__(rows=rows, **kw)
        self.lag, self.queue, self.retype = lag, [], None
        recs = bytearray(ss.SPAN)
        for k in range(ss.NSNAP):
            for j in range(ss.NENT):
                recs[ss.entry_addr(k, j) - ss.REC0] = ss.FREE
        snaps = snaps or {}
        n = 0
        for j in (sorted(snaps) if order is None else order):
            vals = snaps[j]
            slot = rows[j][3]
            t, lo, hi = bounds(slot)
            r = bytearray(self.u.mem_read(TAB + ss.ROW * j, ss.ROW))
            r[0x18:0x28] = bytes([t, 0, 0, 0]) + struct.pack("<I", lo) + bytes([t, 0, 0, 0]) + struct.pack("<I", hi)
            self.u.mem_write(TAB + ss.ROW * j, bytes(r))
            for k in range(ss.NSNAP):
                o = ss.entry_addr(k, n) - ss.REC0
                recs[o:o + ss.ENT] = bytes([j, t]) + struct.pack("<I", vals[k]) + b"\0"
            n += 1
        self.u.mem_write(REC, bytes(recs))
        self.u.mem_write(NOW, bytes([now]))
        self.u.mem_write(CNT, bytes([n]))

    def cnt(self):
        return self.byte(CNT)

    def set_cnt(self, n):
        self.u.mem_write(CNT, bytes([n]))

    def entry(self, k, row):
        return ss.entry(self.recs(), self.cnt(), k, row)

    def remove(self, row):
        """A row removed as the stock removes it (0x280da8d4) and freed in the table."""
        r = self.recs()
        self.set_cnt(ss.remove(r, self.cnt(), row))
        self.put(recs=r)
        self.u.mem_write(TAB + ss.ROW * row + 0x44, bytes([ss.FREE]))

    def edit(self, k, row, value):
        """A knob turn on snapshot k playing (0x280d9c34's update)."""
        self.u.mem_write(NOW, bytes([k]))
        r = self.recs()
        t = self.entry(k, row)[1]
        self.set_cnt(ss.update(r, self.cnt(), k, row, t, value))
        self.put(recs=r)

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
        return ss.entries(self.recs(), self.cnt())

    def snap_rows(self, block=5):
        return ss.snap_rows(self.tab(), block)

    def recall(self, k, block=5):
        """Snapshot k recalled: every snapshot-controlled parameter of the block set from record k."""
        self.u.mem_write(NOW, bytes([k]))
        e = self.entries()[k]
        for j, slot in self.snap_rows(block).items():
            if j not in e:                                  # no entry (yet): nothing played (assumed)
                continue
            row, t, v = e[j]
            word = v if t != 3 else f32(v)
            self.params[block][slot] = (t, word)

    def values(self, slot, block=5):
        out = []
        for k in range(ss.NSNAP):
            self.recall(k, block)
            out.append(self.params[block][slot][1])
        return out

    def draw(self, knob, pid, **kw):
        q, self.queue = self.queue, []                      # a re-create whose entry comes late (lag): appended now
        for j, rtype, value in q:
            r = self.recs()
            self.set_cnt(ss.append(r, self.cnt(), j, rtype, value))
            self.put(recs=r)
        return super().draw(knob, pid, **kw)

    def _stub(self, u, addr, size, _):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        if addr == 0x28148A8C and self.drop and not self.refuse and not self.later:
            t, rc = self.tab(), self.recs()                 # the stock type change: rows and entries as the Floor
            _, n = ss.drop(t, rc, r[1], self.cnt())
            self.put(t, rc)
            self.set_cnt(n)
        if addr == v7.ASSIGN and r[1] == ss.SNAP_CTL:       # press-and-turn's re-create, as the Floor's
            sp = u.reg_read(UC_ARM_REG_SP)
            w0, slot, byte, x = struct.unpack("<iIII", u.mem_read(sp, 16))
            self.assigned.append((r[0], r[1], r[2], r[3], slot, byte & 0xFF, x))
            t, rc = self.tab(), self.recs()
            ptype, value = self.params[r[3]][slot]
            ty, lo, hi = bounds(slot)
            late = self.lag is True or slot in self.lag
            j, n = ss.recreate(t, rc, self.cnt(), r[1], r[2], r[3], slot, byte & 0xFF, x, self.retype or ptype, value,
                               lo, hi, fill=not late)
            if late and j is not None:                      # the entry appended one draw later
                self.queue.append((j, self.retype or ptype, value))
            self.put(t, rc)
            self.set_cnt(n)
            u.reg_write(UC_ARM_REG_R0, 1)
            u.reg_write(tvk.UC_ARM_REG_PC, u.reg_read(tvk.UC_ARM_REG_LR))
            return
        super()._stub(u, addr, size, _)


SNAP_MODEL = (0x13, 4, 5, 0)
SNAP_INPUT = (0x13, 4, 5, 1)
SNAP_BASS = (0x13, 4, 5, 2)


def floor(rows, snaps, now=1, **kw):
    """Block 5 (A2 Lite) selected on snapshot `now` (its values playing), its knob 1 drawn."""
    f = FloorS(rows=rows, snaps=snaps, now=now, **kw)
    f.panel()
    f.select(5, 0, 380)
    for j, vals in snaps.items():                           # the playing snapshot's values are the block's now
        if rows[j][2] != 5:
            continue
        slot = rows[j][3]
        f.params[5][slot] = (bounds(slot)[0], vals[now])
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
        self.assertEqual(f.draw(0, 380)[0], b"12", "the value text: the stock one")
        plain = list(f.params[5])
        f.vturn(1)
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
        self.assertEqual([x[3:] for x in codes(f, 0x3D)], [(1, 2, 5)], "done in the step's draw")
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
            f.vturn(delta)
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
        other = [f.entry(k, 1) for k in range(8)]
        f.vturn(1)
        settle(f, 516)
        self.assertEqual(f.snap_rows(), {3: 1, 4: 2}, "Input and Bass at rows 3 and 4 again (EXP back at 2)")
        self.assertEqual(f.values(1), INPUTS)
        self.assertEqual(f.values(2), BASS)
        self.assertEqual([f.entry(k, 1) for k in range(8)], other, "the other block's snapshot records untouched")
        self.assertEqual([a[1] for a in f.assigned], [1, 0x13, 0x13], "EXP, then the two snapshot entries")

    def test_rows_land_elsewhere_stubbed_body(self):
        """A free row 0 before the snapshot rows: re-made at rows 0 and 1, the records written there."""
        rows = [(2, 4, 7, 0), SNAP_MODEL, SNAP_INPUT]
        f = floor(rows, {1: MODELS, 2: INPUTS})
        f.u.mem_write(TAB + 0x44, b"\x40")                  # the other block's row (no snapshot entry) freed: row 0
        f.vturn(1)
        settle(f, 516)
        self.assertEqual(f.snap_rows(), {0: 0, 1: 1})
        self.assertEqual(f.values(0), MODELS)
        self.assertEqual(f.values(1), INPUTS)

    def test_a_late_fill_is_waited_for_and_written_stubbed_body(self):
        """v9.2 (review 2, LOW 2): the re-create's entry appended only at the next draw (the stand-in's lag; the Floor
        appends in the call, 0x280a8f98): the step's draw finds no entry and writes nothing (T 3C waiting 0xFF); the
        next draw, after the fill landed, writes every record but the playing one (T 3E) and ends (T 3D)."""
        f = floor([SNAP_INPUT], {0: INPUTS}, lag=True)
        f.vturn(1)
        f.draw(0, 516)
        self.assertEqual([x[5] & 0xFFFF for x in codes(f, 0x3C)], [0xFF00], "the step's draw: all eight waiting")
        self.assertEqual((codes(f, 0x3D), f.byte(tvk.BASE + f.syms["vk_ents"])), ([], 3), "waiting (state 3)")
        f.draw(0, 516)                                      # the fill lands before this draw's keep
        self.assertEqual([x[5] & 0xFFFF for x in codes(f, 0x3E)], [0b11111101], "written after the fill")
        self.assertEqual([x[3:] for x in codes(f, 0x3D)], [(2, 1, 5)], "done in the second draw")
        self.assertEqual(f.values(1), INPUTS)

    def test_a_fill_that_never_comes_gives_up_stubbed_body(self):
        """No entry within SFIX_WAIT draws: T 37 6, nothing written anywhere, the step not held after."""
        f = floor([SNAP_INPUT], {0: INPUTS}, lag=True)
        f.vturn(1)
        draw = f.draw

        def never(knob, pid, **kw):                         # (the stand-in: the fill never lands)
            f.queue.clear()
            return draw(knob, pid, **kw)
        f.draw = never
        before = f.recs()
        settle(f, 516, 6)
        self.assertEqual([x[3] for x in codes(f, 0x37)], [6])
        self.assertEqual(f.recs(), before)
        self.assertEqual(f.byte(tvk.BASE + f.syms["vk_ents"]), 0)

    def test_the_re_check_puts_back_a_fills_value_but_not_an_edit_stubbed_body(self):
        """v9.2: after T 3D, SFIX_CHECK draws: a record holding the playing one's value again (a fill's mark: every
        record the value of the moment) gets the saved value; one edited to another value is left."""
        f = floor([SNAP_INPUT, SNAP_BASS], {0: INPUTS, 1: BASS}, now=1)
        f.vturn(1)
        f.draw(0, 516)
        self.assertEqual(f.byte(tvk.BASE + f.syms["vk_ents"]), 4, "the re-check")
        rows = {s: j for j, s in f.snap_rows().items()}
        r, n = f.recs(), f.cnt()
        for k in range(8):                                  # Input: a stray fill; Bass on snapshot 6: an edit
            i = ss.find(r, n, k, rows[1])
            ss.set_value(r, k, i, INPUTS[1])
        ss.set_value(r, 5, ss.find(r, n, 5, rows[2]), f32(0.99))
        f.put(recs=r)
        settle(f, 516, 3)
        self.assertEqual(f.values(1), INPUTS, "the fill's value replaced")
        self.assertEqual(f.values(2), BASS[:5] + [f32(0.99)] + BASS[6:], "the edit left")
        self.assertEqual([x[5] & 0xFF for x in codes(f, 0x3F)], [0b11111101])
        self.assertEqual(f.byte(tvk.BASE + f.syms["vk_ents"]), 0, "over after SFIX_CHECK draws")

    def test_nothing_written_after_the_keep_ended_stubbed_body(self):
        """v9.1: once done (T 3D, in the step's draw) the keep writes nothing more: a later change of a record (a knob
        turn on another snapshot) stays."""
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.vturn(1)
        f.draw(0, 516)
        r = f.recs()
        j = list(f.snap_rows())[0]
        ss.set_value(r, 5, j, f32(0.9))
        f.put(recs=r)
        settle(f, 516)
        self.assertEqual(f.values(1), INPUTS[:5] + [f32(0.9)] + INPUTS[6:])
        self.assertEqual(len(codes(f, 0x3D)), 1)

    def test_records_of_another_type_get_the_saved_type_stubbed_body(self):
        """The re-made entry of another type (the Lite tables are checked equal, so not seen): every record but the
        playing one gets the saved type and value in the step's draw, never half written."""
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.retype = 2
        f.vturn(1)
        f.draw(0, 516)
        self.assertEqual(codes(f, 0x37), [])
        j = list(f.snap_rows())[0]
        e = f.entries()
        self.assertEqual([e[k][j][1] for k in range(8) if k != 1], [3] * 7, "the saved type")
        self.assertEqual([f32(e[k][j][2]) for k in range(8) if k != 1], [INPUTS[k] for k in range(8) if k != 1])

    def test_idle_unit_done_in_the_steps_own_draw_stubbed_body(self):
        """v9.1 (review 1): on an idle unit the only draws are the step's own (floor3: T 3C, then T 3D only at the
        next action). One draw after the step: the late restore ends, the entries are made again, the values written
        and checked; nothing pending (vk_ents, vk_pend 0)."""
        f = floor([SNAP_MODEL, SNAP_INPUT], {0: MODELS, 1: INPUTS})
        f.vturn(1)
        f.draw(0, 516)
        self.assertEqual([x[3:] for x in codes(f, 0x3D)], [(1, 2, 5)])
        self.assertEqual((f.byte(tvk.BASE + f.syms["vk_ents"]), f.byte(tvk.BASE + f.syms["vk_pend"])), (4, 0),
                         "only the re-check left (state 4), which holds no step")
        self.assertEqual(f.values(0), MODELS)
        self.assertEqual(f.values(1), INPUTS)
        f.recall(1)
        f.vturn(1)                                     # the next detent: not refused
        self.assertEqual(f.blocks[5], 572)
        self.assertEqual(codes(f, 0x39), [])

    def test_preset_change_while_pending_writes_nothing_stubbed_body(self):
        """Review 1a: the step, then (before any draw) another preset loaded whose block 5 is a Lite 16 with an Input
        snapshot row: none of the old preset's values go into it (T 0A 2, T 37 2), its records and knobs as loaded."""
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.vturn(1)
        new = [f32(x) for x in (0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18)]
        g = FloorS(rows=[SNAP_INPUT], snaps={0: new}, now=1)
        f.put(g.tab(), g.recs())
        f.u.mem_write(tvk.PRESET_IDX, struct.pack("<I", 0x0105))
        f.blocks[5] = 516
        f.params[5] = list(tvk.DEFAULTS)
        f.params[5][1] = (3, new[1])
        knobs, recs = list(f.params[5]), f.recs()
        settle(f, 516)
        self.assertEqual(f.recs(), recs, "the new preset's records untouched")
        self.assertEqual(f.params[5], knobs, "its knobs untouched")
        self.assertEqual(f.assigned, [], "no entry made")
        self.assertEqual([x[3] for x in codes(f, 0x0A)], [2])
        self.assertEqual([x[3] for x in codes(f, 0x37)], [2])

    def test_filter_with_snapshot_rows_stubbed_body(self):
        """Review 2: the IR/NAM filter On, snapshot Models 9 (no Lite 16 capture in the stand-in) / 10 / 11: the late
        restore takes the filter's number as in place, so it ends in the step's draw and the rows come back; every
        other snapshot keeps its own number (the rule: kept, the engine plays what it can on recall); stepping back
        is not refused and gives each snapshot its number again."""
        models = [9, 10, 11, 9, 10, 11, 9, 10]
        f = floor([SNAP_MODEL], {0: models}, now=0)
        f.filter = True
        f.step(1)                                           # the Version knob (its number memory)
        self.assertEqual(f.params[5][0], (2, 1), "the filter's first number plays")
        f.draw(0, 516)
        self.assertEqual(list(f.snap_rows().values()), [0], "the row made again")
        self.assertEqual(codes(f, 0x37), [])
        self.assertEqual(f.byte(tvk.BASE + f.syms["vk_pend"]), 0)
        e, j = f.entries(), list(f.snap_rows())[0]
        self.assertEqual([e[k][j][2] for k in range(8)], [1] + models[1:], "the playing one: what plays")
        f.recall(0)
        f.step(-1)
        self.assertEqual(f.blocks[5], 380, "not refused")
        f.draw(0, 380)
        self.assertEqual(f.values(0), models)

    def test_another_block_selected_before_the_re_create_stubbed_body(self):
        """Review 3: another block selected before the step's draw: the keep follows its own block (v9: T 37 2)."""
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.vturn(1)
        f.select(6, 0, 380)
        f.draw(0, 380)
        self.assertEqual(list(f.snap_rows(5).values()), [1])
        self.assertEqual(f.values(1, block=5), INPUTS)
        self.assertEqual(codes(f, 0x37), [])

    def test_recall_before_the_steps_draw_uses_the_saved_playing_snapshot_stubbed_body(self):
        """Review 1c (v9.1's vk_sact): the step on snapshot 2, snapshot 4 recalled before the step's draw (its rows are
        gone: nothing changes on the block, the re-create fills snapshot 2's value): record 2 is the one left, record 4
        written. Read live at the write (SNAP_NOW 3), record 4 would keep snapshot 2's value."""
        f = floor([SNAP_INPUT], {0: INPUTS}, now=1)
        f.vturn(1)
        f.recall(3)
        f.draw(0, 516)
        self.assertEqual(f.values(1), INPUTS)
        self.assertEqual([x[5] >> 16 for x in codes(f, 0x3C)], [1])

    def test_an_edit_between_draws_stays_stubbed_body(self):
        """Review 1c (v9.2, the waiting draws): Input done in the step's draw, Bass's entry late; Input edited on
        snapshot 6 before the next draw: the fill of Bass leaves the edit (a record done is never written again)."""
        f = floor([SNAP_INPUT, SNAP_BASS], {0: INPUTS, 1: BASS}, now=1, lag={2})
        f.vturn(1)
        f.draw(0, 516)
        self.assertEqual(f.byte(tvk.BASE + f.syms["vk_ents"]), 3, "Bass waited for")
        j = {s: r for r, s in f.snap_rows().items()}[1]
        f.edit(5, j, f32(0.77))
        f.draw(0, 516)
        self.assertEqual(f.values(1), INPUTS[:5] + [f32(0.77)] + INPUTS[6:], "the edit stays")
        self.assertEqual(f.values(2), BASS)

    def test_second_step_while_pending_refused_stubbed_body(self):
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.step(1)                                           # the Version knob's step (vk_step)
        calls = f.step(1)                                   # before any draw re-made the entry
        self.assertEqual(f.blocks[5], 516)
        self.assertIn("redraw", tvk.kinds(calls), "review 1b: the refusal draws the panel (the keep goes on there)")
        r = codes(f, 0x39)
        self.assertEqual([(x[2], x[3], x[5]) for x in r], [(6, 5, 572)])
        settle(f, 516)
        self.assertEqual(f.values(1), INPUTS)

    def test_browser_card_keeps_too_stubbed_body(self):
        f = FloorS(rows=[SNAP_MODEL], snaps={0: MODELS})
        calls = tvk.TestBrowserCard.run_assign(None, f, 1, 380)
        self.assertIn("old", tvk.kinds(calls), "not refused")
        self.assertEqual([x[3:] for x in codes(f, 0x3A)], [(0, 0, 0)], "the Model's snapshot values saved")


OTHER = [f32(x) for x in (0.31, 0.32, 0.33, 0.34, 0.35, 0.36, 0.37, 0.38)]


def other(row):
    """Another block's (7) snapshot row: a float parameter, slot 1 + row % 6."""
    return (0x13, 4, 7, 1 + row % 6)


@unittest.skipUnless(tvk.HAVE, "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class TestOtherBlocks(unittest.TestCase):
    """v9.2 (review 2, HIGH): the records are compact lists; another block's snapshot entries sit before, between and
    after the NAM block's, and an index is not a row. These fail on v9.1 (993f957: entry j taken as row j's)."""

    def others(self, f, rows):
        return {j: [f.entry(k, j) for k in range(8)] for j in rows}

    def kept(self, f, orows, nam):
        """The step; the other block's entries byte for byte, COUNT as before, the NAM values on every snapshot."""
        before, n = self.others(f, orows), f.cnt()
        f.vturn(1)
        self.assertEqual(f.blocks[5], 516, "not refused")
        settle(f, 516)
        self.assertEqual(self.others(f, orows), before, "the other block's entries, all eight records")
        self.assertEqual(f.cnt(), n, "the count: the NAM rows removed and appended again")
        for slot, vals in nam.items():
            self.assertEqual(f.values(slot), vals, slot)
        self.assertEqual(codes(f, 0x37, 0x39), [])

    def test_other_rows_before_between_and_after_stubbed_body(self):
        rows = [other(0), SNAP_MODEL, other(2), SNAP_INPUT, other(4)]
        f = floor(rows, {0: OTHER, 1: MODELS, 2: OTHER, 3: INPUTS, 4: OTHER})
        self.kept(f, [0, 2, 4], {0: MODELS, 1: INPUTS})

    def test_list_order_not_row_order_stubbed_body(self):
        """The NAM entries first in the lists, the other block's after them (made before the NAM rows were)."""
        rows = [other(0), other(1), SNAP_MODEL, SNAP_INPUT]
        f = floor(rows, {0: OTHER, 1: OTHER, 2: MODELS, 3: INPUTS}, order=[2, 3, 0, 1])
        self.kept(f, [0, 1], {0: MODELS, 1: INPUTS})

    def test_a_row_removed_earlier_so_index_and_row_differ_stubbed_body(self):
        """Another block's row 0 removed before the step (its entry gone, the list shifted): Model's entry at index 0
        for row 1, Input's at 1 for row 2. v9.1 refused here (T 39 3)."""
        rows = [other(0), SNAP_MODEL, SNAP_INPUT, other(3)]
        f = floor(rows, {0: OTHER, 1: MODELS, 2: INPUTS, 3: OTHER})
        f.remove(0)
        self.assertEqual(f.draw(0, 380)[0], b"12", "the value text: the stock one")
        self.kept(f, [3], {0: MODELS, 1: INPUTS})

    def test_the_list_full_stubbed_body(self):
        """All 64 table rows snapshot rows, 62 the other block's: the lists at 64 entries; nothing past them touched."""
        rows = [SNAP_MODEL, SNAP_INPUT] + [other(j) for j in range(2, 64)]
        snaps = {0: MODELS, 1: INPUTS}
        snaps.update({j: OTHER for j in range(2, 64)})
        f = floor(rows, snaps, order=list(range(2, 64)) + [0, 1])
        self.assertEqual(f.cnt(), 64)
        tail = [bytes(f.recs()[ss.entry_addr(k, 63) - ss.REC0 + ss.ENT:ss.REC * k + ss.NAME_OFF]) for k in range(8)]
        self.kept(f, list(range(2, 64)), {0: MODELS, 1: INPUTS})
        self.assertEqual([bytes(f.recs()[ss.entry_addr(k, 63) - ss.REC0 + ss.ENT:ss.REC * k + ss.NAME_OFF])
                          for k in range(8)], tail, "past the list")

    def test_a_count_past_the_table_refuses_stubbed_body(self):
        """A COUNT byte past 64 (not the stock's): no entry is found, the step refused (T 39 3), nothing written."""
        f = floor([SNAP_INPUT], {0: INPUTS})
        f.set_cnt(65)
        recs = f.recs()
        self.assertEqual(f.draw(0, 380)[0], b"12", "the value text: the stock one")
        f.vturn(1)
        self.assertEqual(f.blocks[5], 380)
        self.assertEqual([x[2] for x in codes(f, 0x39)], [3])
        self.assertEqual(f.recs(), recs)


@unittest.skipUnless(tvk.HAVE, "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class TestRefused(unittest.TestCase):
    def refused(self, rows, snaps, reason, now=1, setup=None):
        f = floor(rows, snaps, now=now)
        if setup:
            setup(f)
        self.assertEqual(f.draw(0, 380)[0], b"12", "the value text: the stock one")
        before = list(f.params[5])
        recs = f.recs()
        f.vturn(1)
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
        f.set_cnt(2)                                        # (rec-1: Model and Input, the lists' two entries)
        f.panel()
        f.select(1, 0, 380)
        f.params[1][0] = (2, 9)
        f.params[1][1] = (3, 0x3F199999)
        f.draw(0, 380)
        f.vturn(1)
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
        self.assertLessEqual(syms["vk_svals"] + 8 * 8 * 4, syms["vk_frame"], "the values, then the padlock's part")
        self.assertLessEqual(len(code), vk.HOME_END - vk.HOME)


if __name__ == "__main__":
    unittest.main()
