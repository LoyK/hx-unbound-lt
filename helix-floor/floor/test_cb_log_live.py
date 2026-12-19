"""auto/cb_log_live.py against the emulator only: unicorn with the image's Entry 0 (the v6 version knob image by default,
HX_CB_IMAGE; the stock's code under it), a stand-in engine whose ten callback words point at stand-in callbacks, the
stock notifiers themselves (0x2813ba7c the value change, 0x2813bad4, ...) run unchanged, and floor_peek / floor_poke
replaced by the machine's memory (test_version_knob_live.Unit). Shows: the plan, the reads and refusals, `on` / `off`
/ `clear`, that a notified call reaches the original callback with the same r0-r3, sp and lr as without the trial,
and that the ring holds the message and the notifier's return address. Cannot show: which notifiers the Floor's
actions fire, what its real callbacks do, the engine word's value on the unit, interrupts or another task calling a
notifier during a log, or the firmware rewriting a callback word while the trial is on.

Needs HX_FLOOR_HXF (stock) and the image; skipped without them.
"""
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "auto"))
import test_version_knob as T  # noqa: E402
from test_version_knob_live import Unit  # noqa: E402
import cb_log_live as cb  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP,  # noqa: E402
                               UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R4)

V6 = r"E:\Dev\HelixNam\firmware-tests\version-knob-20261218\v6\Helix_Floor_v3.80.0_UNBOUND_SMNLFIV_NAMVIOLET_VERSIONKNOB.hxf"
IMAGE = os.environ.get("HX_CB_IMAGE") or (V6 if os.path.isfile(V6) else "")
NEED = unittest.skipUnless(T.HAVE and IMAGE, "HX_FLOOR_HXF and the image (HX_CB_IMAGE) not set")
ENGINE, CBS, STACK, RET = 0x29000000, 0x20000300, 0x20008000, 0x20000100
QUERY, REC = 0x20001000, 0x20001100
REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)


class Machine:
    def __init__(self, plan, zero=()):
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for b, s in ((0x10000000, 0x100000), (0x28000000, 0x2000000), (0x20000000, 0x10000)):
            u.mem_map(b, s)
        for d, b in T.segs()[1]:
            u.mem_write(d, b)
        for _, p, n, d, _ in plan.im.segs:
            u.mem_write(d, bytes(plan.im.b[p:p + n]))
        u.mem_write(cb.ENGINE_PTR, struct.pack("<I", ENGINE))
        u.mem_write(ENGINE, struct.pack("<I", 0xE0E0E0E0))
        for k in range(cb.NSLOT):
            u.mem_write(CBS + 16 * k, b"\x70\x47")                 # bx lr: callback k
            u.mem_write(ENGINE + cb.SLOT0 + 4 * k, struct.pack("<I", 0 if k in zero else (CBS + 16 * k) | 1))
        u.hook_add(UC_HOOK_CODE, self._cb, begin=CBS, end=CBS + 16 * cb.NSLOT)
        u.mem_write(QUERY, struct.pack("<iIi", -2, 3, 0))
        u.mem_write(REC, bytes([3]) + struct.pack("<I", 0x3EC28F5C))
        self.got = []

    def _cb(self, u, addr, size, _):
        r = [u.reg_read(x) for x in REGS]
        self.got.append(((addr - CBS) // 16, r, u.reg_read(UC_ARM_REG_SP), u.reg_read(UC_ARM_REG_LR),
                         bytes(u.mem_read(r[0], 0x28))))

    def call(self, at, *args):
        u = self.u
        for reg, v in zip(REGS, list(args) + [0] * (4 - len(args))):
            u.reg_write(reg, v)
        u.reg_write(UC_ARM_REG_R4, 0x4444)
        u.reg_write(UC_ARM_REG_SP, STACK)
        u.reg_write(UC_ARM_REG_LR, RET | 1)
        u.emu_start(at | 1, RET, count=200_000)
        assert u.reg_read(UC_ARM_REG_PC) == RET and u.reg_read(UC_ARM_REG_SP) == STACK
        assert u.reg_read(UC_ARM_REG_R4) == 0x4444


@NEED
class TestCbLog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = cb.Plan(IMAGE)

    def on(self, **kw):
        m = Machine(self.plan, **kw)
        u = Unit(m)
        ok, ss, lines = cb.reads(self.plan, u.read)
        self.assertTrue(ok, lines)
        out = cb.on(self.plan, u.read, u, ss)
        self.assertNotIn("STOP", "\n".join(out))
        return m, u

    def test_layout_and_plan(self):
        self.assertLessEqual(len(self.plan.code), cb.RING)
        self.assertEqual(self.plan.range, self.plan.im.rd(cb.TBASE, cb.TEND - cb.TBASE))

    def test_a_value_change_logged_and_passed_on(self):
        base = Machine(self.plan)
        base.call(0x2813BA7C, ENGINE, 5, QUERY, REC)
        m, u = self.on()
        self.assertEqual(cb.state(self.plan, u.read)[0], "this")
        m.call(0x2813BA7C, ENGINE, 5, QUERY, REC)
        self.assertEqual(len(m.got), 1)
        self.assertEqual(m.got[0], base.got[0], "the callback sees the call as without the trial")
        k, r, sp, lr, msg = m.got[0]
        self.assertEqual(k, 2)                                       # engine + 0x42b8
        calls, out = cb.decode(self.plan, u.read)
        self.assertEqual(calls[2], 1)
        self.assertEqual(len(out), 1)
        i, k, code, words, lrs, senders = out[0]
        self.assertEqual((k, code), (2, 0x1406))
        self.assertEqual(words[:2], list(struct.unpack_from("<2I", msg, 8)))
        self.assertEqual(lrs, [RET | 1], "the notifier's return address: its caller")
        self.assertIn(0x2813BA7C, [n[0] for n in senders])
        self.assertTrue(any("code 0x1406" in x and "ret 0x20000101" in x for x in cb.trace(self.plan, u.read)))

    def test_other_words_and_a_word_of_0(self):
        m, u = self.on(zero=(9,))
        self.assertEqual(struct.unpack("<I", u.read(ENGINE + cb.SLOT0 + 36, 4))[0], 0, "no listener: left 0")
        m.call(0x2813BAD4, ENGINE, 5, 7)                              # 0x1707 on engine + 0x42bc
        m.call(0x2813BB14, ENGINE, 5, 7)                              # 0x1808 on engine + 0x42c0
        self.assertEqual([g[0] for g in m.got], [3, 4])
        out = cb.decode(self.plan, u.read)[1]
        self.assertEqual([(o[1], o[2], o[4]) for o in out], [(3, 0x1707, [RET | 1]), (4, 0x1808, [RET | 1])])

    def test_ring_wraps_and_clear(self):
        m, u = self.on()
        for _ in range(60):
            m.call(0x2813BA7C, ENGINE, 5, QUERY, REC)
        calls, out = cb.decode(self.plan, u.read)
        self.assertEqual(calls[2], 60)
        self.assertEqual(len(out), cb.N // 5)
        self.assertEqual([o[0] for o in out], list(range(300 - 5 * len(out), 300, 5)))
        cb.clear(self.plan, u.read, u)
        self.assertEqual(cb.decode(self.plan, u.read)[1], [])
        m.call(0x2813BA7C, ENGINE, 5, QUERY, REC)
        self.assertEqual(len(cb.decode(self.plan, u.read)[1]), 1)

    def test_off_puts_the_words_back_in_reverse(self):
        m, u = self.on(zero=(9,))
        before = [struct.pack("<I", (CBS + 16 * k) | 1) for k in range(9)]
        u.log.clear()
        cb.off(self.plan, u.read, u)
        self.assertEqual([a for kd, a, *_ in u.log if kd == "patch"], [ENGINE + cb.SLOT0 + 4 * k for k in range(8, -1, -1)])
        self.assertEqual([u.read(ENGINE + cb.SLOT0 + 4 * k, 4) for k in range(9)], before)
        self.assertEqual(cb.state(self.plan, u.read)[0], "clean")
        n = cb.decode(self.plan, u.read)[0][2]
        m.call(0x2813BA7C, ENGINE, 5, QUERY, REC)
        self.assertEqual(cb.decode(self.plan, u.read)[0][2], n, "off: no longer logged")
        self.assertEqual(m.got[-1][0], 2)
        ok, _, lines = cb.reads(self.plan, u.read)
        self.assertTrue(ok, lines)                                    # the module left: on again is fine

    def test_refusals(self):
        spoil = (lambda m: m.u.mem_write(cb.TBASE + 8, b"\x01"),                      # another module there
                 lambda m: m.u.mem_write(cb.ENGINE_PTR, b"\x02\0\0\0"),               # no engine
                 lambda m: m.u.mem_write(ENGINE + cb.SLOT0, struct.pack("<I", cb.TBASE + 0x21)),  # into the range
                 lambda m: m.u.mem_write(ENGINE + cb.SLOT0 + 4, struct.pack("<I", 0x20000300)))  # even
        for k, s in enumerate(spoil):
            m = Machine(self.plan)
            s(m)
            u = Unit(m)
            self.assertFalse(cb.reads(self.plan, u.read)[0], k)

    def test_half_on_then_off(self):
        m = Machine(self.plan)
        u = Unit(m)
        ok, ss, _ = cb.reads(self.plan, u.read)
        u.write_bulk = lambda a, b: None
        self.assertIn("no word moved", cb.on(self.plan, u.read, u, ss)[-1])
        self.assertEqual(cb.state(self.plan, u.read)[0], "clean")
        m, u = self.on()
        u.patch_atomic(ENGINE + cb.SLOT0, struct.pack("<I", (CBS | 1)))
        self.assertEqual(cb.state(self.plan, u.read)[0], "partial")
        self.assertFalse(cb.reads(self.plan, u.read)[0])
        cb.off(self.plan, u.read, u)
        self.assertEqual(cb.state(self.plan, u.read)[0], "clean")

    def test_dry_run_connects_nothing(self):
        import contextlib
        import io
        out = io.StringIO()
        sys.modules.pop("floor_poke", None)
        sys.argv = ["cb_log_live.py", IMAGE]
        with contextlib.redirect_stdout(out):
            cb.main()
        self.assertIn("dry run: nothing connected", out.getvalue())
        self.assertNotIn("floor_poke", sys.modules)


if __name__ == "__main__":
    unittest.main()
