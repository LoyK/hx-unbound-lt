"""version_knob v7, the controller entries kept across a version step: test_version_knob's Floor (the stock knob panel,
turn step and draw windows of 3.80.0 in unicorn, the leaf calls stand-ins) with the UI's controller table added as a
stand-in at MODEL + 0x14c (64 rows of 0x48 B, the layout the Floor's dumps show), the Controller knob's assignment
0x280a8d68 a stand-in that makes a row as the firmware's does (min 0, max 1, the word as passed), and the row's send
0x280a8c10 a stand-in that records the row. The type change's stand-in drops the block's rows, as the Floor does.
What it cannot show: the firmware's own assignment and send (their messages, the engine taking them), the order the
engine handles them in, and whether a draw is a safe place for them: those are the Floor trial's.

    HX_FLOOR_HXF=... python -m pytest test_version_knob_v7.py
"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import version_knob as vk  # noqa: E402
import test_version_knob as tvk  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP  # noqa: E402

MODEL = 0x20009000
ROWS = MODEL + 0x14C
UI_MODEL, ASSIGN, SEND = 0x280928AC, 0x280A8D68, 0x280A8C10
F012, F084, F0, F1 = 0x3DF5C28F, 0x3F570A3D, 0, 0x3F800000


def row_bytes(k, ctl, word, block, slot, lo=F0, hi=F1, byte=0, x=0, kind=0, b40=0):
    r = bytearray(0x48)
    r[0x10] = ctl
    struct.pack_into("<I", r, 0x14, word)
    r[0x18] = 3
    struct.pack_into("<I", r, 0x1C, lo)
    r[0x20] = 3
    struct.pack_into("<I", r, 0x24, hi)
    r[0x28] = kind
    struct.pack_into("<IiI", r, 0x2C, block, -3 if x else -2, slot)
    r[0x38] = byte
    struct.pack_into("<I", r, 0x3C, x)
    r[0x40] = b40
    r[0x44], r[0x45], r[0x46] = k, 1, 0
    return bytes(r)


@unittest.skipUnless(tvk.STOCK_HXF and os.path.isfile(tvk.STOCK_HXF), "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class FloorE(tvk.Floor):
    def __init__(self, rows=(), drop=True, **kw):
        super().__init__(**kw)
        u = self.u
        for k in range(64):
            u.mem_write(ROWS + 0x48 * k, bytes(0x44) + b"\x40\0\0\0")
        for k, r in enumerate(rows):
            u.mem_write(ROWS + 0x48 * k, row_bytes(k, *r))
        self.drop, self.sent, self.assigned, self.refuse_ctl = drop, [], [], ()
        for a in (UI_MODEL, SEND):
            u.hook_add(UC_HOOK_CODE, self._stub, begin=a, end=a)

    def rows(self):
        out = []
        for k in range(64):
            r = bytes(self.u.mem_read(ROWS + 0x48 * k, 0x48))
            if r[0x44] != 0x40:
                out.append(r)
        return out

    def _stub(self, u, addr, size, _):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        if addr == UI_MODEL:
            u.reg_write(UC_ARM_REG_R0, MODEL)
            u.reg_write(tvk.UC_ARM_REG_PC, u.reg_read(tvk.UC_ARM_REG_LR))
            return
        if addr == SEND:
            self.sent.append((r[0], r[1], bytes(u.mem_read(r[1], 0x48))))
            u.reg_write(tvk.UC_ARM_REG_PC, u.reg_read(tvk.UC_ARM_REG_LR))
            return
        if addr == ASSIGN:                                  # the Controller knob's assignment, as the firmware fills a row
            sp = u.reg_read(UC_ARM_REG_SP)
            w0, slot, byte, x = struct.unpack("<iIII", u.mem_read(sp, 16))
            self.assigned.append((r[0], r[1], r[2], r[3], slot, byte & 0xFF, x))
            if r[1] in self.refuse_ctl:                     # the firmware's refusal (a busy switch): its toast, no row
                u.reg_write(UC_ARM_REG_R0, 0)
                u.reg_write(tvk.UC_ARM_REG_PC, u.reg_read(tvk.UC_ARM_REG_LR))
                return
            for k in range(64):
                if u.mem_read(ROWS + 0x48 * k + 0x44, 1)[0] == 0x40:
                    u.mem_write(ROWS + 0x48 * k, row_bytes(k, r[1], r[2], r[3], slot, byte=byte & 0xFF, x=x))
                    break
            u.reg_write(UC_ARM_REG_R0, 1)
            u.reg_write(tvk.UC_ARM_REG_PC, u.reg_read(tvk.UC_ARM_REG_LR))
            return
        if addr == 0x28148A8C and self.drop and not self.refuse and not self.later:   # the type change drops the rows
            for k in range(64):
                a = ROWS + 0x48 * k
                rb = bytes(u.mem_read(a, 0x48))
                if rb[0x44] != 0x40 and rb[0x28] == 0 and struct.unpack_from("<I", rb, 0x2C)[0] == r[1]:
                    u.mem_write(a + 0x44, b"\x40")
        super()._stub(u, addr, size, _)


EXP_BASS = (1, 0, 5, 2, F012, F084)                         # ctl, word, block, slot, min, max
SNAP_INPUT = (0x13, 4, 5, 1)
OTHER_BLOCK = (2, 4, 7, 0)


def version(rows, **kw):
    f = FloorE(rows=rows, **kw)
    f.panel()
    f.select(5, 0, 380)
    while f.state() != "version":
        f.short_press()
    f.draw(0, 380)
    return f


def codes(f):
    return [(c, i) for _, c, i, *_ in f.trace() if c >= 0x30]


@unittest.skipUnless(tvk.STOCK_HXF and os.path.isfile(tvk.STOCK_HXF), "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class TestEntries(unittest.TestCase):
    def test_exp_entry_back_with_its_bounds_stubbed_body(self):
        f = version([EXP_BASS, SNAP_INPUT, OTHER_BLOCK, (0x20, 0, 5, 3)])
        f.turn(delta=1)
        self.assertEqual(f.blocks[5], 516)
        self.assertEqual([r[0x10] for r in f.rows()], [2], "the step dropped the block's rows (the stand-in)")
        self.assertEqual(f.assigned, [], "nothing re-created in the step itself")
        f.draw(0, 516)                                      # the late restore ends, all in place: armed
        self.assertEqual(f.assigned, [], "not in the draw that armed it")
        f.draw(0, 516)                                      # the next draw re-creates
        self.assertEqual(f.assigned, [(MODEL, 1, 0, 5, 2, 0, 0)], "EXP 1 only: snapshot and controller 0x20 left out")
        self.assertEqual(len(f.sent), 1)
        model, at, row = f.sent[0]
        self.assertEqual(model, MODEL)
        self.assertEqual(struct.unpack_from("<II", row, 0x1C)[0], F012)
        self.assertEqual(struct.unpack_from("<I", row, 0x24)[0], F084)
        self.assertEqual((row[0x10], struct.unpack_from("<I", row, 0x14)[0], row[0x18], row[0x20]), (1, 0, 3, 3))
        self.assertEqual(sorted(r[0x10] for r in f.rows()), [1, 2], "the other block's row untouched")
        c = codes(f)
        self.assertEqual(c[0], (0x31, 0), "snapshot left out")
        self.assertEqual(c[1], (0x31, 1), "controller 0x20 left out")
        self.assertEqual(c[2], (0x30, 0))
        self.assertEqual(c[-3:], [(0x32, 0), (0x34, 0), (0x35, 0)])
        t = [x for x in f.trace() if x[1] == 0x30][0]
        self.assertEqual(t[3:], (1, 5, 2), "saved 1, block 5, 2 left out")
        f.draw(0, 516)
        self.assertEqual(len(f.assigned), 1, "once")

    def test_the_word_comes_back_stubbed_body(self):
        f = version([(1, 4, 5, 0, F0, F1), (2, 4, 5, 2, F012, F1)])   # factory EXP 1 / EXP 2 entries carry 4
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual([(a[1], a[2], a[4]) for a in f.assigned], [(1, 4, 0), (2, 4, 2)])
        self.assertEqual([struct.unpack_from("<I", s[2], 0x14)[0] for s in f.sent], [4, 4])
        self.assertEqual(struct.unpack_from("<I", f.sent[1][2], 0x1C)[0], F012)

    def test_rows_not_dropped_waits_then_gives_up_stubbed_body(self):
        f = version([EXP_BASS], drop=False)
        f.turn(delta=1)
        for _ in range(20):
            f.draw(0, 516)
        self.assertEqual(f.assigned, [])
        self.assertEqual(f.sent, [])
        g = [x for x in f.trace() if x[1] == 0x37]
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0][3], 4, "the block's rows still there")
        self.assertEqual(len([x for x in f.trace() if x[1] == 0x36]), 16)

    def test_another_block_selected_drops_them_stubbed_body(self):
        f = version([EXP_BASS])
        f.turn(delta=1)
        f.draw(0, 516)
        f.select(6, 0, 380)                                 # the selection word now another block's
        f.draw(0, 380)
        self.assertEqual(f.assigned, [])
        g = [x for x in f.trace() if x[1] == 0x37]
        self.assertEqual(g[0][3], 2)

    def test_off_saves_nothing_stubbed_body(self):
        f = version([EXP_BASS])
        f.u.mem_write(tvk.BASE + f.syms["vk_emask"], bytes(4))
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual(f.assigned, [])
        self.assertEqual(codes(f), [])

    def test_more_rows_than_room_gives_up_stubbed_body(self):
        f = version([(1, 0, 5, s) for s in range(6)])
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual(f.assigned, [])
        g = [x for x in f.trace() if x[1] == 0x37]
        self.assertEqual((g[0][3], g[0][4]), (1, 5), "five fit, the sixth gives up")

    def test_five_rows_fit_stubbed_body(self):
        f = version([(1, 0, 5, s) for s in range(5)])
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual([a[4] for a in f.assigned], [0, 1, 2, 3, 4])

    def test_footswitch_entry_with_its_byte_stubbed_body(self):
        rows = [(10, 0, 5, 2, F012, F084, 0, 0, 0, 1), (1, 0, 5, 3)]   # FS5 (controller 10) on Bass, switch byte 1
        f = version(rows)
        f.u.mem_write(tvk.BASE + f.syms["vk_emask"], struct.pack("<I", 0x3FFC6))
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual([(a[1], a[2], a[4]) for a in f.assigned], [(10, 0, 2), (1, 0, 3)])
        fs = f.sent[0][2]
        self.assertEqual((fs[0x10], fs[0x40]), (10, 1), "the +0x40 byte back before the send")
        self.assertEqual(struct.unpack_from("<I", fs, 0x1C)[0], F012)
        self.assertEqual(struct.unpack_from("<I", fs, 0x24)[0], F084)
        self.assertEqual(f.sent[1][2][0x40], 0)

    def test_refused_assignment_goes_on_stubbed_body(self):
        f = version([(10, 0, 5, 2), (1, 0, 5, 3)])
        f.u.mem_write(tvk.BASE + f.syms["vk_emask"], struct.pack("<I", 0x3FFC6))
        f.refuse_ctl = (10,)
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        t32 = [x for x in f.trace() if x[1] == 0x32]
        self.assertEqual([(x[4], x[5]) for x in t32], [(0, 0), (1, f.sent[0][1])], "refused: result 0, no row; then EXP")
        t35 = [x for x in f.trace() if x[1] == 0x35]
        self.assertEqual(t35[0][3:5], (2, 1))

    def test_refused_change_drops_them_stubbed_body(self):
        f = version([EXP_BASS])
        f.refuse = True
        f.turn(delta=1)
        f.draw(0, 380)
        f.draw(0, 380)
        self.assertEqual(f.assigned, [])
        g = [x for x in f.trace() if x[1] == 0x37]
        self.assertEqual(g[0][3], 5)

    def test_footswitch_only_when_its_bit_is_set_stubbed_body(self):
        f = version([(8, 0, 5, 3)])                         # a footswitch: outside the build's mask
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual(f.assigned, [])
        f = version([(8, 0, 5, 3)])
        f.u.mem_write(tvk.BASE + f.syms["vk_emask"], struct.pack("<I", (1 << 1) | (1 << 2) | (1 << 8)))
        f.turn(delta=1)
        f.draw(0, 516)
        f.draw(0, 516)
        self.assertEqual([a[1] for a in f.assigned], [8])

    def test_module_size(self):
        code, syms = vk.load()
        self.assertLessEqual(len(code), 4096 - 32, "the RAM trial's range is 4 KB; keep some room")
        self.assertEqual(code[syms["vk_emask"]:syms["vk_emask"] + 4], struct.pack("<I", 6), "EXP 1 and EXP 2")


if __name__ == "__main__":
    unittest.main()
