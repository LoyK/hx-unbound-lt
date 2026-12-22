"""Two knobs, step 2, the notice (the lead, 2026-12-21): a Version turn the snapshots refuse names them ("Snapshot 3 has
no Lite 16", "Snapshots 3-8 have no Lite 16"), in an amber box right of the knob panel's title, for 10 s or until the
next step or another block. In the emulator over the stock 3.80.0 image (HX_FLOOR_HXF), the snapshot records as
test_version_knob_v9's, the store as its store(); the frame buffers are the emulator's RAM.

HX_VK_NOTICE_PNG=<file> writes the emulator's picture: a Floor frame (floor6 n4, the unit's page 2 of an A2 Lite block,
2026-12-21) in FB0, then the refused turn's notice drawn into it by the module."""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import version_knob as vk  # noqa: E402
import test_version_knob as tvk  # noqa: E402
import test_version_knob_v9 as v9  # noqa: E402
from test_version_knob import kinds, FB0, SCREEN0  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR  # noqa: E402

TIMER = 0x28156C78
FB_SIZE, W = 0xBB800, 800
NY0, NBH, NX1 = 304, 28, 794
EDGE, FILL = 0x7B06, 0x18A0
FRAME = os.environ.get("HX_VK_NOTICE_FRAME",
                       r"E:\Dev\HelixNam\firmware-tests\two-knobs-20261221\floor6\n4-try-up-again.png")


def clock(f, t=5000):
    """The 10 us timer (a stand-in: the veneer 0x28156c78 returns f.now)."""
    f.now = t

    def tick(u, addr, size, _):
        u.reg_write(UC_ARM_REG_R0, f.now & 0xFFFFFFFF)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    f.u.hook_add(UC_HOOK_CODE, tick, begin=TIMER, end=TIMER)
    f.u.mem_write(SCREEN0, struct.pack("<I", 1))
    return f


def snapfloor(models, places, now=0):
    f = clock(v9.floor([v9.SNAP_MODEL], {0: list(models)}, now=now))
    v9.store(f, places)
    return f


def text(f):
    b = bytes(f.u.mem_read(f.base + f.syms["vk_nt"], 48))
    return b.split(b"\0")[0].decode()


def active(f):
    return f.byte(f.base + f.syms["vk_nst"])


def px(f, x, y, fb=FB0):
    return struct.unpack("<H", f.u.mem_read(fb + 2 * (y * W + x), 2))[0]


def box_left(f):
    return struct.unpack("<H", f.u.mem_read(f.base + f.syms["vk_nst"] + 2, 2))[0]


def frames(f):
    """A finished frame in each buffer (vk_nnow: vk_nframe for both, as the frame step does for each)."""
    f.call(f.base + f.syms["vk_nnow"])


LITE16 = {9: 0b111, 10: 0b111, 11: 0b101, 12: 0b011}     # 11 lacks Lite 16, 12 lacks Lite 14


@unittest.skipUnless(tvk.HAVE, "needs HX_FLOOR_HXF (the stock 3.80.0 .hxf)")
class TestNotice(unittest.TestCase):
    def test_one_snapshot(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        self.assertNotIn("change", kinds(f.step(1)))
        self.assertEqual(text(f), "Snapshot 3 has no Lite 16", "the nearest that way")
        self.assertEqual([(x[3], x[4]) for x in v9.codes(f, 0x43)], [(0b100, 1)])
        self.assertEqual(active(f), 1)

    def test_ranges_and_lists(self):
        for models, want in (([9, 9, 11, 11, 11, 11, 11, 11], "Snapshots 3-8 have no Lite 16"),
                             ([11, 9, 11, 9, 11, 11, 11, 9], "Snapshots 1, 3, 5-7 have no Lite 16"),
                             ([11, 11, 9, 9, 9, 9, 9, 9], "Snapshots 1, 2 have no Lite 16"),
                             ([11] * 8, None)):
            places = {9: 0b111, 11: 0b101}
            f = snapfloor(models, places, now=models.index(9) if 9 in models else 0)
            f.step(1)
            if want is None:                                # the amp now lacks it too: Lite 14 instead
                self.assertEqual(f.blocks[5], 572)
                continue
            self.assertEqual(f.blocks[5], 572, "Lite 14 every amp has: stepped over Lite 16")
            self.assertEqual(v9.codes(f, 0x43), [], "a step: no notice")
            places = {9: 0b001, 11: 0b101}                   # now Lite 14 is refused by 9's snapshots instead
        for models, want in (([9, 9, 11, 11, 11, 11, 11, 11], "Snapshots 3-8 have no Lite 16"),
                             ([11, 9, 11, 9, 11, 11, 11, 9], "Snapshots 1, 3, 5-7 have no Lite 16"),
                             ([11, 11, 9, 9, 9, 9, 9, 9], "Snapshots 1, 2 have no Lite 16")):
            f = snapfloor(models, {9: 0b011, 11: 0b001}, now=models.index(9))
            self.assertNotIn("change", kinds(f.step(1)))
            self.assertEqual(text(f), want)

    def test_the_amp_now_lacking_it_is_no_notice(self):
        f = snapfloor([9] * 8, {9: 0b001})
        f.step(1)
        self.assertEqual((v9.codes(f, 0x43), active(f)), ([], 0))
        f = clock(tvk.Floor())
        f.panel()
        f.select(5, 0, 380)
        f.draw(0, 380)
        v9.store(f, {9: 0b101})
        f.card(1, change=False)                             # no snapshot rows: the amp's own lack, T 39 7 only
        self.assertEqual([x[2] for x in v9.codes(f, 0x39)], [7])
        self.assertEqual(active(f), 0)

    def test_a_card_refused(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 9], LITE16)
        f.card(1, change=False)                             # Lite 16
        self.assertEqual([x[2] for x in v9.codes(f, 0x39)], [7])
        self.assertEqual(text(f), "Snapshot 3 has no Lite 16")
        self.assertEqual(active(f), 1)

    def test_drawn_in_both_buffers_and_wiped_at_10_s(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.step(1)
        x0 = box_left(f)
        self.assertGreater(x0, 400)
        for fb in (FB0, FB0 + FB_SIZE):
            self.assertEqual({px(f, x0, y, fb) for y in range(NY0, NY0 + NBH)}, {EDGE})
            self.assertEqual({px(f, x, NY0, fb) for x in range(x0, NX1)}, {EDGE})
            self.assertEqual(px(f, x0 + 3, NY0 + 3, fb), FILL)
            inside = {px(f, x, y, fb) for x in range(x0 + 1, NX1 - 1) for y in range(NY0 + 1, NY0 + NBH - 1)}
            self.assertTrue({0x3962, 0x5A24, EDGE} <= inside, "the text's three coverages")
        f.now += 999_999
        frames(f)
        self.assertEqual(active(f), 1, "not yet")
        f.now += 1
        frames(f)
        self.assertEqual(active(f), 0, "10 s")
        self.assertEqual({px(f, x, y) for x in range(x0, NX1) for y in range(NY0, NY0 + NBH)}, {0}, "wiped")

    def test_a_box_not_ours_is_left(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.step(1)
        x0 = box_left(f)
        f.u.mem_write(FB0 + 2 * (NY0 * W + x0 + 5), b"\xff\x7f")   # the GUI drew over its edge
        f.now += 2_000_000
        frames(f)
        self.assertEqual(px(f, x0 + 3, NY0 + 3), FILL, "left as it is")

    def test_ends_at_a_step_and_at_another_block(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], {9: 0b111, 10: 0b111, 11: 0b101, 12: 0b111})
        f.step(1)                                           # Lite 16 refused, Lite 14 ok: a step, no notice
        self.assertEqual((f.blocks[5], active(f)), (572, 0))
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.step(1)
        self.assertEqual(active(f), 1)
        x0 = box_left(f)
        f.store(5, 0)                                       # the same block stored again
        self.assertEqual(active(f), 1)
        f.store(6, 0)
        self.assertEqual(active(f), 0, "another block")
        self.assertEqual(px(f, x0, NY0), 0, "wiped at once")
        f = snapfloor([9, 9, 11, 9, 9, 9, 9, 9], {9: 0b111, 11: 0b101})
        f.u.mem_write(f.base + f.syms["vk_nst"], b"\1")    # on, then a step that changes the type
        f.step(1)
        self.assertEqual((f.blocks[5], active(f)), (572, 0))

    def test_waits_off_the_home_screen(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.u.mem_write(SCREEN0, struct.pack("<I", 0))
        f.step(1)
        self.assertEqual(active(f), 1)
        self.assertEqual(px(f, box_left(f), NY0), 0, "not drawn")
        f.u.mem_write(SCREEN0, struct.pack("<I", 1))
        frames(f)
        self.assertEqual(px(f, box_left(f), NY0), EDGE, "back home: drawn")

    def test_the_frame_step_draws_it(self):
        """vk_frame (the present's step: each finished frame) draws it, then goes on to the old present."""
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.step(1)
        x0 = box_left(f)
        fb = FB0 + FB_SIZE
        f.u.mem_write(fb + 2 * (NY0 * W), bytes(2 * W * NBH))     # the GUI painted the rows again
        f.u.mem_write(f.base + f.syms["vk_opres"], struct.pack("<I", tvk.RET | 1))
        f.call(f.base + f.syms["vk_frame"], fb)
        self.assertEqual(px(f, x0, NY0, fb), EDGE)

    def test_a_new_one_wipes_the_old_first(self):
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.u.mem_write(f.base + f.syms["vk_nst"], struct.pack("<BBHI", 1, 0, 420, f.now))   # an older, wider box
        frames(f)
        self.assertEqual(px(f, 420, NY0), EDGE)
        f.step(1)
        self.assertGreater(box_left(f), 420)
        self.assertEqual((px(f, 420, NY0), px(f, box_left(f), NY0)), (0, EDGE), "the old box wiped, the new drawn")
        f.call(f.base + f.syms["vk_nclear"])
        self.assertEqual((active(f), px(f, box_left(f), NY0)), (0, 0), "vk_nclear: wiped at once")

    @unittest.skipUnless(os.path.exists("C:/Windows/Fonts/bahnschrift.ttf") or os.environ.get("NOTICE_FONT"),
                         "the notice's font (notice_font.py)")
    def test_the_font_block_is_the_fonts(self):
        import notice_font
        self.assertTrue(notice_font.write(check=True), "run notice_font.py")

    @unittest.skipUnless(os.environ.get("HX_VK_NOTICE_PNG"), "HX_VK_NOTICE_PNG: where to write the picture")
    def test_picture(self):
        from PIL import Image
        im = Image.open(FRAME).convert("RGB").resize((800, 480))
        raw = bytearray()
        for r, g, b in im.getdata():
            raw += struct.pack("<H", (r >> 3) << 10 | (g >> 3) << 5 | b >> 3)
        f = snapfloor([9, 10, 11, 9, 9, 9, 9, 12], LITE16)
        f.u.mem_write(FB0, bytes(raw))
        f.u.mem_write(FB0 + FB_SIZE, bytes(raw))
        f.step(1)
        out = Image.new("RGB", (800, 480))
        data = f.u.mem_read(FB0, 800 * 480 * 2)
        pix = []
        for i in range(0, len(data), 2):
            v = data[i] | data[i + 1] << 8
            pix.append((((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, (v & 31) * 255 // 31))
        out.putdata(pix)
        out.save(os.environ["HX_VK_NOTICE_PNG"])


if __name__ == "__main__":
    unittest.main()
