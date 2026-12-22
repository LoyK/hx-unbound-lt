"""LT knob-panel page keys (Look A + stock LT) in unicorn: the page byte, the key codes and moved()'s remapping.

  python test_lt_page_keys.py [--stock STOCK_LT_HXF]

Stock LT Entry 0 with the LT Look A panel loaded at its VAs (m4/look_panel_lt.bin +
look_panel_far_lt.bin, built if missing). The stock knob-panel key handler (LT
0x280afeec: page-left press code 6 sets view+0x93, its release calls the decrement
at 0x280afbc0; page-right code 7 sets +0x94, release increments at 0x280afcd4;
view = the getter 0x28092d78's 0x2818b3a4, page byte = view+0x62 = 0x2818b406,
pages = view+0x63) is run with its getter/lock callees stubbed. Then Look A's event
post (moved(), entered by the near stub at VA+156) runs in front of it, picker
closed and open, and with the joystick's up/down (virtual page keys).

Proves the LT constants and the chain they form: physical PAGE left/right (6/7)
pass moved() unchanged and turn stock pages both ways, and the joystick's virtual
page keys work in the picker. (The device report that motivated this -- PAGE left
dead in all screens on ART_LOOKA_V5 -- is not reproduced by any of these paths;
see the branch report for the discriminating device peeks.)

Without a stock LT image (arg, HX_LT_HXF, or the usual Helix_LT_FW path) the test
prints a skip and passes.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import *  # noqa: E402,F403

VIEW = 0x2818B3A4            # knob panel view (stock getter 0x28092d78 returns it): +0x60 mode, +0x62 page, +0x63 pages
EVENT = 0x28190000
SCRATCH = 0x28190100
STACK = 0x20018000
SENT = 0x2817FFF0
MODELS_NODE = 0x28190434     # pointer cell: the node it points at holds the shown bit
NODEPTR = 0x28190500
KEYS_VIEW = 0x2818F008       # +0x43 the picker column
MARKER = 0x281BFCD4          # +0xc its width (800 / pages)
AFEEC = 0x280AFEEC           # stock LT knob panel key handler (event, view)


def find_stock(argv):
    if "--stock" in argv:
        return argv[argv.index("--stock") + 1]
    return (os.environ.get("HX_LT_HXF") or r"C:\Users\David\Helix_LT_FW\Helix_LT_v3.80.0_0x7d01f5efb.hxf"
            if os.path.exists(r"C:\Users\David\Helix_LT_FW\Helix_LT_v3.80.0_0x7d01f5efb.hxf") else os.environ.get("HX_LT_HXF"))


def main(argv):
    stock = find_stock(argv)
    if not stock or not os.path.exists(stock):
        print("test_lt_page_keys: SKIP (no stock LT .hxf; pass --stock or set HX_LT_HXF)")
        return
    import patch_amp
    import l6ia
    l6ia_bytes, _ = patch_amp.load_l6ia_from_any(stock)
    e0 = patch_amp.get_entry_swapped(l6ia_bytes, 0)
    _magic, _size, _crc, _ver, nsegs = struct.unpack_from("<5I", e0, 0)
    segs, off = [], 0x34
    for _ in range(nsegs):
        slen, dst, next_off = struct.unpack_from("<3I", e0, off)
        segs.append((off + 12, slen, dst))
        off = next_off
    near_p, far_p = (os.path.join(HERE, "m4", n) for n in ("look_panel_lt.bin", "look_panel_far_lt.bin"))
    if not (os.path.exists(near_p) and os.path.exists(far_p)):
        import look_panel
        look_panel.build(lt=True)
    near = open(near_p, "rb").read()
    far = open(far_p, "rb").read()

    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    mu.mem_map(0x10000000, 0x100000)
    mu.mem_map(0x20000000, 0x20000)
    mu.mem_map(0x28000000, 0x160000)
    mu.mem_map(0x28180000, 0x80000)
    mu.mem_map(0x28200000, 0x800000)
    mu.mem_map(0x28170000, 0x10000)
    mu.mem_map(0x29F00000, 0x100000)
    for poff, slen, dst in segs:
        mu.mem_write(dst, e0[poff:poff + slen])
    mu.mem_write(0x1008E540, near)
    mu.mem_write(0x29F90000, far)

    def r8(a):
        return mu.mem_read(a, 1)[0]

    def w8(a, v):
        mu.mem_write(a, bytes([v & 0xFF]))

    def set_view(page, pages):
        for i in range(0xB0):
            w8(VIEW + i, 0)
        w8(VIEW + 0x62, page)
        w8(VIEW + 0x63, pages)

    def preset(pages_w):
        mu.mem_write(MARKER + 0xC, struct.pack("<I", pages_w))

    def page():
        return r8(VIEW + 0x62)

    stubs = {}

    def stub(addr, fn):
        stubs[addr] = fn

    def ret0(mu_, r0=0):
        mu_.reg_write(UC_ARM_REG_R0, r0)

    def sel_block(mu_):
        mu_.mem_write(mu_.reg_read(UC_ARM_REG_R0), struct.pack("<I", 0))
        mu_.reg_write(UC_ARM_REG_R0, 0)

    def hook(mu_, address, size, data):
        if address in stubs:
            stubs[address](mu_)
            mu_.reg_write(UC_ARM_REG_PC, mu_.reg_read(UC_ARM_REG_LR))
        elif not (0x28000000 <= address < 0x28160000 or address == SENT
                  or 0x1008E540 <= address < 0x10092000 or 0x29F90000 <= address < 0x29FB0000):
            mu_.emu_stop()
            raise AssertionError(f"PC left mapped/stubbed code: {address:#x}")

    mu.hook_add(UC_HOOK_CODE, hook)
    stub(0x2810AFC8, sel_block)
    stub(0x2811B524, lambda m: ret0(m, 1))
    stub(0x2814F664, lambda m: ret0(m, 0))
    stub(0x281403BC, lambda m: (m.mem_write(m.reg_read(UC_ARM_REG_R2), b"\x01"), ret0(m, 1)))
    stub(0x28157188, lambda m: (m.mem_write(m.reg_read(UC_ARM_REG_R1), bytes(32)), ret0(m, 0)))
    for a in (0x2814EEC0, 0x2814EEE0):
        stub(a, lambda m: ret0(m, 1))
    stub(0x28092D48, lambda m: ret0(m, SCRATCH))
    stub(0x28092D78, lambda m: ret0(m, VIEW))
    stub(0x28092DC8, lambda m: ret0(m, VIEW))
    stub(0x28092DE8, lambda m: (w8(SCRATCH, r8(VIEW + 0x60)), ret0(m, SCRATCH)))
    for a in (0x28092E38, 0x28092F64, 0x28092E10, 0x28092BB8, 0x280ADB5C, 0x2808EF1C, 0x2808EF28,
              0x2810AFCC, 0x2815C894, 0x281108C8, 0x280CE100, 0x280AB294, 0x280AD030, 0x2808A49C,
              0x28093520, 0x28092D58, 0x280D72A0):
        stub(a, lambda m: ret0(m, 0))

    def call(fn, r0, r1, count=2000000):
        mu.reg_write(UC_ARM_REG_SP, STACK)
        mu.reg_write(UC_ARM_REG_R0, r0)
        mu.reg_write(UC_ARM_REG_R1, r1)
        mu.reg_write(UC_ARM_REG_LR, SENT)
        try:
            mu.emu_start(fn | 1, SENT, count=count)
        except Exception:
            pass        # moved() ends through the loader-filled slot at VA+160 (zero here): mutations are done by then

    def event(code, value, cls=1):
        mu.mem_write(EVENT, struct.pack("<II", cls | (code << 8), value))

    def ev():
        b = mu.mem_read(EVENT, 8)
        return b[1], struct.unpack_from("<I", b, 4)[0]

    moved = 0x1008E5DC       # near stub at VA+156 (0x1008e540 + 156): b.w to moved()

    def chain(code, value, through_moved=True):
        event(code, value)
        if through_moved:
            call(moved, EVENT, 0, count=200000)
        code2, val2 = ev()
        call(AFEEC, EVENT, VIEW)
        return code2, val2

    # stock alone: press sets the flag, release turns the page, both ways
    set_view(1, 2)
    assert chain(6, 1, through_moved=False) == (6, 1) and r8(VIEW + 0x93) == 1 and page() == 1, "stock press6"
    assert chain(6, 2, through_moved=False) == (6, 2) and page() == 0, "stock release6 did not decrement"
    assert chain(7, 1, through_moved=False) == (7, 1) and r8(VIEW + 0x94) == 1, "stock press7"
    assert chain(7, 2, through_moved=False) == (7, 2) and page() == 1, "stock release7 did not increment"
    print("stock LT afeec: code6 press(+0x93)/release decrements, code7 press(+0x94)/release increments: OK")

    # Look A's moved() in front, picker closed: physical page keys pass unchanged
    preset(400)
    mu.mem_write(MODELS_NODE, struct.pack("<I", NODEPTR))
    mu.mem_write(NODEPTR, struct.pack("<I", 0))
    set_view(1, 2)
    for code, val, want in ((6, 1, (6, 1)), (6, 2, (6, 2)), (7, 1, (7, 1)), (7, 2, (7, 2))):
        assert chain(code, val) == want, (code, val)
    assert page() == 1, f"picker closed chain ended on page {page()}, want 1"
    print("moved() + afeec, picker closed: physical 6/7 pass, pages turn both ways: OK")

    # picker open (SPLITS column): physical page keys still pass; joystick up/down virtualize
    mu.mem_write(NODEPTR, struct.pack("<I", 1))
    w8(KEYS_VIEW + 0x43, 3)
    set_view(1, 2)
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        assert chain(code, val) == (code, val), (code, val)
    assert page() == 1, f"picker open chain ended on page {page()}, want 1"
    assert chain(8, 1) == (6, 1) and chain(8, 2) == (6, 2) and page() == 0, "joystick up did not virtualize PAGE_LEFT"
    assert chain(9, 1) == (7, 1) and chain(9, 2) == (7, 2) and page() == 1, "joystick down did not virtualize PAGE_RIGHT"
    print("moved() + afeec, picker open: physical 6/7 pass; joystick up/down virtualize to 6/7 and turn pages: OK")

    # joystick left/right (10/11) are suppressed in the picker, by design (moved zeroes the value)
    assert chain(10, 1) == (10, 0) and chain(11, 1) == (11, 0), "joystick left/right not suppressed in picker"
    print("moved(): joystick left/right suppressed in the picker (value 0): OK")

    print("OK")


if __name__ == "__main__":
    main(sys.argv[1:])
