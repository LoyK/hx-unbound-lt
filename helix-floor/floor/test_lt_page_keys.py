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
pass moved() unchanged and turn stock pages both ways (mirrored into the second
panel struct at B+0x5d, which pages itself on codes 0x27/0x28 via 0x280bb5b4),
and the joystick's virtual page keys work in the picker. (The device report
that motivated this -- PAGE left dead in all screens on ART_LOOKA_V5 -- is not
reproduced by any of these paths; see the branch report for the peeks.)

Round 3 adds the other states a user can be in, each with its real stock handler:
the home view (stock 0x280d588c behind Look A's lp_hkeys, Focus View's dm_event
in front of the post -- both ignore 6/7, the home handler by its press/release
tables), the picker with the real stock cb7bc behind lp_keys (also ignores 6/7;
the page turn there is afeec's, delivered by the post to the panel node), the
name editor (stock cfdfc: press 6/7 are cursor -1/+1, lp_ekeys forwards them),
and Global Settings (top handler c4480 pages on joystick 8-11 only; the category
handler c2bf4 pages its arg view's +0x42 on 6/7 press-flag + release, like afeec).
The name editor ignores 6/7 in stock too (its press table returns for them;
8/9 step the character).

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
BVIEW = 0x2818B584           # second panel struct (getter 0x28092d48): +0x5d page, +0x5e pages, +0x60 mode (halfword)
BB5B4 = 0x280BB5B4           # its key handler: press codes 0x27/0x28 decrement/increment its own +0x5d
EVENT = 0x28190000
SCRATCH = 0x28190100
STACK = 0x20018000
SENT = 0x2817FFF0
MODELS_NODE = 0x28190434     # pointer cell: the node it points at holds the shown bit
NODEPTR = 0x28190500
KEYS_VIEW = 0x2818F008       # +0x43 the picker column
MARKER = 0x281BFCD4          # +0xc its width (800 / pages)
AFEEC = 0x280AFEEC           # stock LT knob panel key handler (event, view)
HOMEKEYS = 0x280D588C        # stock LT home view key handler (event, view): press 6/7 -> return, release 6/7 -> return
HOME_STUB = 0x28190600       # scratch home view for HOMEKEYS (its +0x5c/+0x5d are the merge flags its code 4 sets)
PICKKEYS = 0x280CB7BC        # stock LT model list key handler (event, view): press/release 6/7 -> return
EDITKEYS = 0x280CFDFC        # stock LT name editor key handler (event, view): press only; 6/7 -> return, 8 -> char -1, 9 -> char +1
GSKEYS = 0x280C4480          # stock LT Global Settings top key handler: press 8-11 (joystick) only
GSCATKEYS = 0x280C2BF4       # stock LT Global Settings category key handler: 6/7 press flags (+0x4d/+0x4e), release pages +0x42
GS_STUB = 0x28190700         # scratch top settings view
GSCAT_STUB = 0x28190800      # scratch settings category view (the real one is 0x2818e80c; +0x42 its page, +0x40 its mode)
METER_VA = 0x100A0000        # where the LT DSP meter module (dm_event, Focus View) is loaded for the Focus chain
PACK_LT = 0x284F0E34 + 0x28 * 58 + 0xC   # pack word 58 (look_panel.c LT_LOOK): Grid/Kb switches, stored inverted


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
    for base, size in ((0x284F0000, 0x10000), (0x285A0000, 0x180000)):   # pack word 58; LT framebuffers (Focus fill)
        try:
            mu.mem_map(base, size)
        except Exception:
            pass
    mu.mem_write(PACK_LT, struct.pack("<I", 0xA << 27))     # magic, Grid and Kb stored 0: both switches on (their default)
    import json as _json
    meter_p, meter_j = (os.path.join(HERE, "m4", n) for n in ("floor_dsp_meter_lt.bin", "floor_dsp_meter_lt.json"))
    if not os.path.exists(meter_p):
        import dsp_meter
        dsp_meter.assemble(lt=True)
    meter_syms = _json.load(open(meter_j))
    mu.mem_write(METER_VA, open(meter_p, "rb").read())
    dm_event, dm_cfg = METER_VA + meter_syms["dm_event"], METER_VA + meter_syms["dm_cfg"]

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
                  or 0x1008E540 <= address < 0x10092000 or METER_VA <= address < METER_VA + 0x2000
                  or 0x29F90000 <= address < 0x29FB0000):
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
    stub(0x28092D48, lambda m: ret0(m, BVIEW))
    stub(0x28092D78, lambda m: ret0(m, VIEW))
    stub(0x28092DC8, lambda m: ret0(m, VIEW))
    stub(0x28092DE8, lambda m: (w8(SCRATCH, r8(VIEW + 0x60)), ret0(m, SCRATCH)))
    stub(0x28092E38, lambda m: ret0(m, 1))    # DEC/INC copy the page into B+0x5d only when this compares unequal
    for a in (0x28092F64, 0x28092E10, 0x28092BB8, 0x280ADB5C, 0x2808EF1C, 0x2808EF28,
              0x2810AFCC, 0x2815C894, 0x281108C8, 0x280CE100, 0x280AB294, 0x280AD030, 0x2808A49C,
              0x28093520, 0x28092D58, 0x280D72A0, 0x280BAA98, 0x280B9B0C):
        stub(a, lambda m: ret0(m, 0))

    def call(fn, r0, r1=0, r2=0, r3=0, count=2000000):
        mu.reg_write(UC_ARM_REG_SP, STACK)
        mu.reg_write(UC_ARM_REG_R0, r0)
        mu.reg_write(UC_ARM_REG_R1, r1)
        mu.reg_write(UC_ARM_REG_R2, r2)
        mu.reg_write(UC_ARM_REG_R3, r3)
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

    # stock alone: press sets the flag, release turns the page, both ways; DEC/INC mirror the page into B+0x5d
    set_view(1, 2)
    w8(BVIEW + 0x5D, 9)
    assert chain(6, 1, through_moved=False) == (6, 1) and r8(VIEW + 0x93) == 1 and page() == 1, "stock press6"
    assert chain(6, 2, through_moved=False) == (6, 2) and page() == 0, "stock release6 did not decrement"
    assert r8(BVIEW + 0x5D) == 0, f"DEC did not mirror page 0 into B+0x5d (got {r8(BVIEW + 0x5D)})"
    assert chain(7, 1, through_moved=False) == (7, 1) and r8(VIEW + 0x94) == 1, "stock press7"
    assert chain(7, 2, through_moved=False) == (7, 2) and page() == 1, "stock release7 did not increment"
    assert r8(BVIEW + 0x5D) == 1, f"INC did not mirror page 1 into B+0x5d (got {r8(BVIEW + 0x5D)})"
    print("stock LT afeec: code6 press(+0x93)/release decrements, code7 press(+0x94)/release increments: OK")
    print("stock LT DEC/INC: page mirrored into the second panel struct at B+0x5d: OK")

    # the second panel pages itself, on its own codes (0x27/0x28 press), not on 6/7
    for i in range(0x70):
        w8(BVIEW + i, 0)
    w8(BVIEW + 0x5D, 1)
    w8(BVIEW + 0x5E, 3)
    event(0x27, 1)
    call(BB5B4, EVENT, BVIEW)
    assert r8(BVIEW + 0x5D) == 0, f"B press 0x27 did not decrement its page (got {r8(BVIEW + 0x5D)})"
    event(0x28, 1)
    call(BB5B4, EVENT, BVIEW)
    assert r8(BVIEW + 0x5D) == 1, f"B press 0x28 did not increment its page (got {r8(BVIEW + 0x5D)})"
    event(6, 1)
    call(BB5B4, EVENT, BVIEW)
    assert r8(BVIEW + 0x5D) == 1, "B press 6 must not page B (its page keys are 0x27/0x28)"
    print("stock LT second panel (bb5b4): press 0x27/0x28 pages its +0x5d; code 6 does not: OK")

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

    def recorder(addr):
        seen = []

        def fn(m):
            p = m.reg_read(UC_ARM_REG_R0)
            seen.append((mu.mem_read(p + 1, 1)[0], struct.unpack_from("<I", mu.mem_read(p + 4, 4))[0], m.reg_read(UC_ARM_REG_R1)))
            ret0(m, 0)
        stub(addr, fn)
        return seen

    def near_at(off):                     # a Look A near entry-table branch (b.w to the far part)
        return 0x1008E540 + off

    # --- home view, Focus View off or on: lp_hkeys -> stock d588c, both ignore 6/7 (stock tables) ---
    assert chain(2, 1) == (2, 1)          # slid := 0 (moved clears it on a class-1 event), whatever the picker left
    seen = recorder(HOMEKEYS)
    set_view(1, 2)
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        seen.clear()
        event(code, val)
        call(near_at(164), EVENT, HOME_STUB)      # lp_hkeys (HKEYS_AT): not merging, not 19: forwards to the stock
        assert seen == [(code, val, HOME_STUB)], (code, val, seen)
    stubs.pop(HOMEKEYS)
    print("lp_hkeys (home): physical 6/7 forwarded unchanged to the stock home handler: OK")
    for i in range(0x70):
        w8(HOME_STUB + i, 0)
    w8(BVIEW + 0x5D, 9)
    set_view(1, 2)
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        event(code, val)
        call(HOMEKEYS, EVENT, HOME_STUB)
        assert page() == 1 and r8(BVIEW + 0x5D) == 9 and r8(HOME_STUB + 0x5D) == 0, (code, val)
    event(4, 1)                           # sanity: the press table is really reached (code 4 sets the merge flag)
    call(HOMEKEYS, EVENT, HOME_STUB)
    assert r8(HOME_STUB + 0x5D) == 1, "stock home press 4 did not set +0x5d"
    print("stock home handler (d588c): press/release 6/7 ignored (tables), press 4 sets +0x5d: OK")

    # --- Focus View's dm_event (in the post chain after lp_post's moved): only Home (2) flips it ---
    stub(0x2808B504, lambda m: (ret0(m, 0), m.emu_stop()))  # the stock post body it tail-jumps to (LT POST_BODY)
    posted = []

    def post_entry(m):                              # POST_ENTRY: the synthetic repaint sequence of a Home release;
        p = m.reg_read(UC_ARM_REG_R0)               # stop after it (the stubbed return never reaches its loop end)
        posted.append((mu.mem_read(p + 1, 1)[0], struct.unpack_from("<I", mu.mem_read(p + 4, 4))[0]))
        ret0(m, 0)
        if len(posted) >= 4:
            m.emu_stop()
    stub(0x2808B4FC, post_entry)
    w8(dm_cfg + 2, 0)
    w8(dm_cfg + 3, 0)
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        event(code, val)
        call(dm_event, EVENT, 0)
        assert ev() == (code, val) and r8(dm_cfg + 2) == 0, (code, val)
    print("dm_event (Focus): physical 6/7 pass to the stock post unchanged, Focus byte untouched: OK")
    mu.mem_write(0x281935C0, struct.pack("<I", 1))  # the LT home view word dm_event tests
    mu.mem_write(0x28194F7C, struct.pack("<I", NODEPTR))  # KNOB_LAYER -> node with bit 0 set
    mu.mem_write(NODEPTR, struct.pack("<I", 1))
    event(2, 1)
    call(dm_event, EVENT, 0)
    assert r8(dm_cfg + 2) == 1, "dm_event Home press did not turn Focus View on"
    event(2, 1)
    call(dm_event, EVENT, 0)
    assert r8(dm_cfg + 2) == 0, "dm_event Home press did not turn Focus View off"
    event(2, 1)
    call(dm_event, EVENT, 0)                        # on again, repaint due (dm_cfg+3 bit 0)
    posted.clear()
    event(2, 2)
    call(dm_event, EVENT, 0)
    assert posted == [(19, 1), (19, 2), (2, 1), (2, 2)], posted
    print("dm_event (Focus): Home press toggles Focus View; its release posts the 19,19,2,2 repaint sequence: OK")
    mu.mem_write(0x281935C0, struct.pack("<I", 0))
    stubs.pop(0x2808B504)
    stubs.pop(0x2808B4FC)

    # --- picker open, real stock cb7bc behind lp_keys: 6/7 forwarded, then ignored there ---
    chain(2, 1)                                     # slid := 0 again
    stub(0x2808A49C, lambda m: ret0(m, 0))          # FN_REDRAW (LT odd 0x2808a49d): lp_keys asks for a paint on release
    mu.mem_write(NODEPTR, struct.pack("<I", 1))
    w8(KEYS_VIEW + 0x43, 3)                         # SPLITS column: the panel strips are up
    seen = recorder(PICKKEYS)
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        seen.clear()
        event(code, val)
        call(near_at(128), EVENT, KEYS_VIEW)        # lp_keys (KEYS_AT)
        assert seen == [(code, val, KEYS_VIEW)], (code, val, seen)
    stubs.pop(PICKKEYS)
    print("lp_keys (picker): physical 6/7 forwarded unchanged to the stock model-list handler: OK")
    before = bytes(mu.mem_read(KEYS_VIEW + 0x40, 0x30))
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        event(code, val)
        call(PICKKEYS, EVENT, KEYS_VIEW)
        assert bytes(mu.mem_read(KEYS_VIEW + 0x40, 0x30)) == before, (code, val)
    print("stock model-list handler (cb7bc): press/release 6/7 ignored (its page turn is afeec's, via the post): OK")
    mu.mem_write(NODEPTR, struct.pack("<I", 0))
    stubs.pop(0x2808A49C)

    # --- name editor (Rename/Save): lp_ekeys forwards 6/7 to the stock, which moves the cursor ---
    seen = recorder(EDITKEYS)
    for code, val in ((6, 1), (6, 2), (7, 1), (7, 2)):
        seen.clear()
        event(code, val)
        call(near_at(176), EVENT, 0x28191724)       # lp_ekeys (EKEYS_AT) at the LT editor view
        assert seen == [(code, val, 0x28191724)], (code, val, seen)
    stubs.pop(EDITKEYS)
    print("lp_ekeys (name editor): physical 6/7 forwarded unchanged to the stock editor handler: OK")
    chars = []

    def edit_char(m):
        chars.append(m.reg_read(UC_ARM_REG_R0))
        ret0(m, 0)
    stub(0x280CFB94, edit_char)                     # EDIT_CHAR (LT odd ...b95): (step, view)
    for code, val in ((6, 1), (7, 1), (6, 2), (7, 2)):
        event(code, val)
        call(EDITKEYS, EVENT, 0x28191724)
    assert chars == [], chars                       # 6/7 ignored (press table returns; releases ignored outright)
    event(8, 1)
    call(EDITKEYS, EVENT, 0x28191724)
    event(9, 1)
    call(EDITKEYS, EVENT, 0x28191724)
    assert chars == [0xFFFFFFFF, 1], chars          # sanity: joystick up/down step the character
    stubs.pop(0x280CFB94)
    print("stock name-editor handler (cfdfc): 6/7 ignored, press 8/9 = char -1/+1: OK")

    # --- Global Settings: top handler pages on joystick 8-11 only; category handler pages +0x42 on 6/7 ---
    for i in range(0x80):
        w8(GS_STUB + i, 0)
    dirs = []

    def gs_dir(m):
        dirs.append(m.reg_read(UC_ARM_REG_R1))
        ret0(m, 0)
    stub(0x280C430C, gs_dir)                        # the top handler's page/step routine (view, dir)
    for code, val, want in ((6, 1, []), (7, 1, []), (6, 2, []), (7, 2, []), (8, 1, [0]), (9, 1, [1]), (10, 1, [2]), (11, 1, [3])):
        dirs.clear()
        event(code, val)
        call(GSKEYS, EVENT, GS_STUB)
        assert dirs == want, (code, val, dirs)
    stubs.pop(0x280C430C)
    print("stock GS top handler (c4480): 6/7 ignored, joystick 8-11 -> dirs 0-3: OK")
    for i in range(0x80):
        w8(GSCAT_STUB + i, 0)
    w8(GSCAT_STUB + 0x42, 1)
    stub(0x280C28F0, lambda m: ret0(m, 0))          # the category paint the release tail-calls
    event(6, 1)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x4D) == 1 and r8(GSCAT_STUB + 0x42) == 1, "GS-cat press 6 did not set its flag"
    event(6, 2)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x4D) == 0 and r8(GSCAT_STUB + 0x42) == 0, "GS-cat release 6 did not page -1"
    event(6, 1)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    event(6, 2)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x42) == 0, "GS-cat page went below 0"
    event(7, 1)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x4E) == 1 and r8(GSCAT_STUB + 0x42) == 0, "GS-cat press 7 did not set its flag"
    event(7, 2)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x4E) == 0 and r8(GSCAT_STUB + 0x42) == 1, "GS-cat release 7 did not page +1"
    event(7, 1)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    event(7, 2)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x42) == 2, "GS-cat page did not reach 2"
    event(7, 1)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    event(7, 2)
    call(GSCATKEYS, EVENT, GSCAT_STUB)
    assert r8(GSCAT_STUB + 0x42) == 2, "GS-cat page went past 2 (its 3 pages are 0..2)"
    stubs.pop(0x280C28F0)
    print("stock GS category handler (c2bf4): press 6/7 set +0x4d/+0x4e, release pages +0x42 -1/+1 clamped 0..2: OK")

    # --- DEC/INC interlocks with the real helpers (92e10 byte391==mode, 92e38 cell compare, 92f64; poller v7) ---
    # The earlier sections stubbed 92e10/92e38/92f64. Unstub them and set the device cells: byte[0x2818b391]=0
    # (== mode 0, so 92e10 returns 1), words [0x2818b388]==[0x2818b5e8] (92e38(2)==1: mirror runs),
    # byte[0x281916d1]=0 (92f64 early-returns). Sequential presses must turn pages both ways until the
    # stock pages-byte gate (page < pages-1, pages=2 here) stops INC at page 1; an overlapped LEFT-hold +
    # RIGHT tap sets +0x97 (INC path) which the next DEC consumes without decrementing -- then it heals.
    for a in (0x28092E10, 0x28092E38, 0x28092F64):
        stubs.pop(a, None)
    w8(0x2818B391, 0)
    mu.mem_write(0x2818B388, struct.pack("<I", 0x1111))
    mu.mem_write(0x2818B5E8, struct.pack("<I", 0x1111))
    w8(0x281916D1, 0)
    set_view(0, 2)
    for code, val, want in ((7, 1, 0), (7, 2, 1), (7, 1, 1), (7, 2, 1), (6, 1, 1), (6, 2, 0), (6, 1, 0), (6, 2, 0)):
        event(code, val)
        call(AFEEC, EVENT, VIEW)
        assert page() == want, f"real-helper sequence code{val}={code}: page {page()} != {want}"
    assert r8(BVIEW + 0x5D) == 0, "real DEC mirror into B+0x5d missing"
    # INC gate: pages byte is 2, so INC stops at page 1 even though DEC below still works
    event(7, 1); call(AFEEC, EVENT, VIEW); event(7, 2); call(AFEEC, EVENT, VIEW)
    assert page() == 1, "INC from 0 did not reach 1"
    event(7, 1); call(AFEEC, EVENT, VIEW); event(7, 2); call(AFEEC, EVENT, VIEW)
    assert page() == 1, "INC past the pages-byte gate (page<pages-1 with pages=2) must stop at 1"
    event(6, 1); call(AFEEC, EVENT, VIEW); event(6, 2); call(AFEEC, EVENT, VIEW)
    assert page() == 0, "DEC from 1 did not run after the INC gate stopped at 1"
    # overlap: LEFT held while RIGHT taps -> INC sets +0x97 and is itself blocked; LEFT release consumes
    # +0x97 without decrementing; the following taps work again (no deadlock in stock DEC/INC)
    set_view(1, 2)
    event(6, 1); call(AFEEC, EVENT, VIEW)
    event(7, 1); call(AFEEC, EVENT, VIEW)
    event(7, 2); call(AFEEC, EVENT, VIEW)
    assert page() == 1 and r8(VIEW + 0x97) == 1, "overlapped RIGHT release did not set the +0x97 interlock"
    event(6, 2); call(AFEEC, EVENT, VIEW)
    assert page() == 1 and r8(VIEW + 0x97) == 0, "LEFT release did not consume +0x97 (and must not decrement)"
    event(6, 1); call(AFEEC, EVENT, VIEW); event(6, 2); call(AFEEC, EVENT, VIEW)
    assert page() == 0, "DEC did not heal after the overlapped pair"
    print("stock DEC/INC real helpers (92e10/92e38/92f64): sequential both-ways, pages-gate at 1 (pages=2), overlap interlock self-heals: OK")

    # --- strips state (picker open, Look A strips up): physical 6/7 through moved -> lp_keys -> afeec,
    # then the real strips_once paint and the rows-bar thumb row it derives. Both dispatch orders modeled
    # (afeec before/after lp_keys) give the same visible rows: RIGHT advances, LEFT returns. ---
    import look_panel as _lp
    _code, _far = _lp.compiled(["-DLT_LOOK=1"], symbols=("lp_keys", "moved", "strips_once", "row_sub", "row_extra"), debug=True)
    _S = dict(_lp.LAST_SYMBOLS)
    mu.mem_write(0x1008E540, _code)
    mu.mem_write(0x29F90000, _far)
    stub(0x2808A49C, lambda m: ret0(m, 0))          # FN_REDRAW requested by lp_keys on 6/7 release (async paint request)
    NAMES_LT, VALUES_LT, SLIDERS_LT = 0x281BFF00, 0x281C0394, 0x281C05A4
    FB0_LT = 0x285ACCD8
    PAGE_NAMES = [["Drive", "Bass", "Mid", "Treble", "Presence", "Level"],
                  ["Pan", "Balance", "Route", "In-Z", "Pad", "Polarity"]]
    STRBASE = 0x28190200

    def set_page_widgets(pg):
        for i in range(6):
            mu.mem_write(STRBASE + 0x40 * i, PAGE_NAMES[min(pg, 1)][i].encode() + b"\0")
            mu.mem_write(STRBASE + 0x100 + 0x40 * i, b"0.5\0")
            w32(NAMES_LT + 0x30 * i, STRBASE + 0x40 * i)
            w32(VALUES_LT + 0x30 * i, STRBASE + 0x100 + 0x40 * i)
            w8(NAMES_LT + 0x30 * i + 0x2A, 1)
            w8(SLIDERS_LT + 0x5C * i + 0x3D, 1)
            w32(SLIDERS_LT + 0x5C * i + 0x30, 0x40008000)

    def thumb_rows():
        wdt = r32(MARKER + 0xC)
        pages = (800 + wdt // 2) // wdt if 89 <= wdt <= 400 else 1
        rows = pages + r8(_S["row_extra"])
        tall = 366 // rows if rows else 0
        edge = (22 << 10) | (14 << 5) | 28
        return [r for r in range(rows) if struct.unpack_from("<H", mu.mem_read(FB0_LT + ((85 + tall * r + 3) * 800 + 791) * 2, 2))[0] == edge]

    def w32(a, v):
        mu.mem_write(a, struct.pack("<I", v))

    def r32(a):
        return struct.unpack_from("<I", mu.mem_read(a, 4))[0]

    def strip_setup():
        w32(_S["row_sub"], 0)
        w32(_S["row_extra"], 0)
        w8(0x2818B391, 0)
        mu.mem_write(0x2818B388, struct.pack("<I", 0x1111))
        mu.mem_write(0x2818B5E8, struct.pack("<I", 0x1111))
        w8(0x281916D1, 0)
        set_view(0, 2)
        mu.mem_write(MODELS_NODE, struct.pack("<I", NODEPTR))
        mu.mem_write(NODEPTR, struct.pack("<I", 1))
        w8(KEYS_VIEW + 0x43, 3)
        w32(MARKER + 0xC, 200)
        mu.mem_write(0x29F80000, b"LAF5")
        mu.mem_write(FB0_LT, bytes(0x10000))
        set_page_widgets(0)

    def strip_cycle(code, order):
        for val in (1, 2):
            event(code, val)
            call(_S["moved"], EVENT)
            if order == "V1":
                call(_S["lp_keys"], EVENT, KEYS_VIEW)
                call(AFEEC, EVENT, VIEW)
            else:
                call(AFEEC, EVENT, VIEW)
                call(_S["lp_keys"], EVENT, KEYS_VIEW)
            set_page_widgets(r8(VIEW + 0x62))
            raw_call(_S["strips_once"], FB0_LT, 0, 3, 0)

    def raw_call(fn, r0=0, r1=0, r2=0, r3=0):
        mu.reg_write(UC_ARM_REG_SP, STACK)
        mu.reg_write(UC_ARM_REG_R0, r0); mu.reg_write(UC_ARM_REG_R1, r1)
        mu.reg_write(UC_ARM_REG_R2, r2); mu.reg_write(UC_ARM_REG_R3, r3)
        mu.reg_write(UC_ARM_REG_LR, SENT)
        try:
            mu.emu_start(fn | 1, SENT, count=3000000)
        except Exception as e:
            print(f"  raw_call {fn:#x} exc {e} PC={mu.reg_read(UC_ARM_REG_PC):#x} LR={mu.reg_read(UC_ARM_REG_LR):#x}")

    for order in ("V1", "V2"):
        strip_setup()
        raw_call(_S["strips_once"], FB0_LT, 0, 3, 1)
        assert thumb_rows() == [0], (order, "init", thumb_rows())
        strip_cycle(7, order)
        assert page() == 1 and thumb_rows() == [2], (order, "RIGHT", page(), thumb_rows())
        strip_cycle(7, order)
        assert page() == 1 and thumb_rows() == [2], (order, "RIGHT gate (pages=2)", page(), thumb_rows())
        strip_cycle(6, order)
        assert page() == 0 and thumb_rows() == [0], (order, "LEFT", page(), thumb_rows())
        strip_cycle(9, order)
        assert r8(_S["row_sub"]) == 1 and thumb_rows() == [1], (order, "JOY DOWN row", thumb_rows())
        strip_cycle(9, order)
        assert page() == 1 and thumb_rows() == [2], (order, "JOY DOWN page", page(), thumb_rows())
        strip_cycle(8, order)
        assert page() == 0 and r8(_S["row_sub"]) == 1 and thumb_rows() == [1], (order, "JOY UP to row", page(), thumb_rows())
    print("strips state (real moved/lp_keys/afeec/strips_once, both dispatch orders): physical 6 returns the thumb row, 7 advances it, joystick virtualizes both ways: OK")

    print("OK")


if __name__ == "__main__":
    main(sys.argv[1:])
