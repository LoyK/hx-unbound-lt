"""LT settings (settings.py, NAM_LT=1) against the stock LT store, in unicorn.

  python test_settings_lt.py [--stock STOCK_LT_HXF]

Without --stock: assembles m4/settings.s with the LT prelude into a temporary m4/settings_lt.bin and runs it in unicorn
with the stock LT store's records at 0x284f0e34 (IDs 0..0x88) and the separate high-ID table at 0x284ef980 (0xFA..0x17D): the
setter stub writes the low table as the stock setter does (found in stock LT Entry 0: getval, limits_get and the setter
index low IDs from 0x284f0e34; 0x284ef980 is the other table). A module whose RECORDS is the wrong table passes when both
sides are stubbed with the same wrong address (the earlier strawman); this fails: SETTER writes 0x284f0e34, fs_gv must
read the new value there.

With --stock: the real stock LT Entry 0 (its patches applied), the stock boot loop's limits calls, true stock step
(0x28157610, trampolined to fs_step) -> SET_STEP (0x28129590) -> SETTER (0x28157274 -> 0x28155dd8), the stock slot lookup
(0x280c312c) for Unbound (category 6) and Look A's Preferences page 2 slots, and GET_VALUE -> fs_gv. Only the RTOS locks
and the UI event post are stubbed."""
import os
import struct
import sys
import tempfile

os.environ.setdefault("NAM_LT", "1")
os.environ.setdefault("NAM_DSP_METER", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import settings as S  # noqa: E402
import dsp_meter  # noqa: E402,F401  (its SETTINGS are on the LT Unbound page)
import look_settings  # noqa: E402,F401

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE  # noqa: E402
from unicorn import arm_const as A  # noqa: E402

STOCK_LOW, STOCK_HIGH = 0x284F0E34, 0x284EF980      # stock LT low-ID (0..0x88) and high-ID (0xFA..0x17D) records
LT_TABLES = {"Ins/Outs": 0x280C4270, "Preferences": 0x280C42C4, "MIDI/Tempo": 0x280C4294,
             "Footswitches": 0x280C4264, "EXP Pedals": 0x280C4258, "Displays": 0x280C424C}
BASE = 0x10030000
CTX_VALUE = 0x2000A000
DONE = 0x20000F00
STACK = 0x20008000
VID_PATHS, VID_BLOCKS, VID_GRID, VID_KB = 0xCD, 0xCC, 0xCF, 0xD0


def check_lt_constants():
    assert S.LT and S.RECORDS == STOCK_LOW, hex(S.RECORDS)
    assert ".equ RECORDS, 0x284f0e34" in S.LT_PRELUDE
    assert S.TABLES == LT_TABLES, S.TABLES
    assert S.COUNTS == 0x280C42AC and S.RESERVED_SLOTS == (0x280C42D8, 0x280C42DA)
    src = open(os.path.join(HERE, "m4", "look_panel.c"), encoding="utf-8").read()
    lt = src.split("#ifdef LT_LOOK", 1)[1].split("#else", 1)[0]
    pack_at = next(line for line in lt.splitlines() if line.startswith("#define PACK_AT"))
    assert f"0x{S.RECORDS:08x}u + 0x28u * 58u + 0xcu" in pack_at, pack_at


def assembled_lt():
    """m4/settings.s with the LT prelude, assembled fresh into a temporary file (symbols checked against settings_lt.json)."""
    tmp = tempfile.mkdtemp()
    S.BIN_LT = os.path.join(tmp, "settings_lt.bin")
    S.assemble(lt=True)
    return tmp


def entries_and_pages():
    feats = [dsp_meter, look_settings]
    decl = S.collect(feats)
    return decl, S.unbound_pages(feats, decl)


def module_bytes(decl, ub, base, counts):
    code, syms = S.build(decl, 0, ub, base, counts, S.Placement([]))
    return code, syms


class FastMachine:
    """The LT module in unicorn: the setter stub writes the stock LT low-ID table (fixed address, as stock code does)."""

    CTX, SET_STEP, SETTER, MEMCPY = 0x2812CAE0, 0x28129590, 0x28157274, 0x2815CE04
    LIMITS_REST = 0x281553CE

    def __init__(self, tmp):
        code, syms = module_bytes(*entries_and_pages(), BASE, S.STOCK_COUNTS)
        assert len(code) and syms
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        for base, size in ((BASE, 0x2000), (0x20000000, 0x10000), (0x284E0000, 0x20000), (0x28100000, 0x70000)):
            u.mem_map(base, size)
        u.mem_write(BASE, code)
        u.reg_write(A.UC_ARM_REG_C1_C0_2, u.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))
        u.reg_write(A.UC_ARM_REG_FPEXC, 0x40000000)
        self.syms = syms
        self.sets, self.steps, self.hits = [], [], []
        for at, fn in ((self.SET_STEP, self._set_step), (self.SETTER, self._setter), (self.CTX, self._ctx),
                       (self.MEMCPY, self._memcpy)):
            u.hook_add(UC_HOOK_CODE, fn, begin=at, end=at + 1)
        u.hook_add(UC_HOOK_CODE, self._stop, begin=self.LIMITS_REST, end=self.LIMITS_REST + 1)

    def _ret(self, u, r0):
        u.reg_write(A.UC_ARM_REG_R0, r0 & 0xFFFFFFFF)
        u.reg_write(A.UC_ARM_REG_PC, u.reg_read(A.UC_ARM_REG_LR))

    def _stop(self, u, addr, size, _):
        self.hits.append((addr, [u.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2,
                                                          A.UC_ARM_REG_R3)]))
        u.emu_stop()

    def _ctx(self, u, addr, size, _):
        self._ret(u, CTX_VALUE)

    def _set_step(self, u, addr, size, _):
        record = u.reg_read(A.UC_ARM_REG_R1)
        now = u.reg_read(A.UC_ARM_REG_R2)
        delta = u.reg_read(A.UC_ARM_REG_R3)
        delta -= (1 << 32) if delta & 0x80000000 else 0
        out, cls, flag = struct.unpack("<3I", u.mem_read(u.reg_read(A.UC_ARM_REG_SP), 12))
        words = struct.unpack("<10I", u.mem_read(record, 0x28))
        value = self.u32(now + 4)
        self.steps.append((words[1:], value, delta, cls, flag))
        v = max(words[5], min(words[7], value + delta))
        u.mem_write(out, struct.pack("<II", 2, v))
        self._ret(u, 0)

    def _setter(self, u, addr, size, _):
        ctx, sid, at, source = (u.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2,
                                                         A.UC_ARM_REG_R3))
        kind, value = struct.unpack("<II", u.mem_read(at, 8))
        self.sets.append((ctx, sid, kind, value, source))
        u.mem_write(STOCK_LOW + 0x28 * sid + 8, bytes([kind]))
        u.mem_write(STOCK_LOW + 0x28 * sid + 0xC, struct.pack("<I", value))
        self._ret(u, 0)

    def _memcpy(self, u, addr, size, _):
        out, src, n = (u.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2))
        u.mem_write(out, bytes(u.mem_read(src, n)))
        self._ret(u, out)

    def call(self, sym, args=(), lr=DONE | 1):
        u = self.u
        for r, v in zip((A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3), args):
            u.reg_write(r, v & 0xFFFFFFFF)
        u.reg_write(A.UC_ARM_REG_SP, STACK)
        u.reg_write(A.UC_ARM_REG_LR, lr)
        self.sets, self.steps, self.hits = [], [], []
        u.emu_start((BASE + self.syms[sym]) | 1, lr & ~1, count=20000)
        return u.reg_read(A.UC_ARM_REG_R0)

    def u32(self, at):
        return struct.unpack("<I", self.u.mem_read(at, 4))[0]

    def w32(self, at, v):
        self.u.mem_write(at, struct.pack("<I", v & 0xFFFFFFFF))

    def rec(self, sid):
        return STOCK_LOW + 0x28 * sid

    def get(self, vid):
        out = 0x20002000
        self.u.mem_write(out, b"\xee" * 8)
        assert self.call("fs_gv", (vid, out)) == 0
        assert self.u.mem_read(out, 1)[0] == 2
        return self.u32(out + 4)

    def boot_records(self):
        for wid in S.WORD_IDS:
            at = self.rec(wid)
            self.u.mem_write(at, bytes(0x28))
            self.w32(at + 4, wid)
            # the stock boot loop calls limits with its return address inside 0x28157c80..0x2815809a
            assert self.call("fs_limits", (at,), lr=0x28157CFF) == 0


def fast():
    check_lt_constants()
    m = FastMachine(tmp)
    m.boot_records()
    assert m.rec(58) == STOCK_LOW + 0x28 * 58
    assert m.u32(m.rec(58) + 0xC) == S.PACK_WORD and m.u32(STOCK_HIGH + 0x28 * 58 + 0xC) == 0
    for vid, want in ((VID_PATHS, 1), (VID_BLOCKS, 1), (VID_GRID, 1), (VID_KB, 1)):
        assert m.get(vid) == want
    # limits of another ID go to the stock code with the covered instructions replayed
    rec = 0x20001000
    m.u.mem_write(rec, struct.pack("<II", 0, 73) + b"\xee" * 0x20)
    m.call("fs_limits", (rec,))
    assert len(m.hits) == 1 and m.hits[0][0] == FastMachine.LIMITS_REST and m.hits[0][1][3] == 73
    # step a vid: the setter call reaches the stock setter's ID 58 and the stock low table
    assert m.call("fs_step", (VID_PATHS, 4, 1)) == 1
    assert m.steps == [((VID_PATHS, 2, 1, 2, 0, 2, 2, 2, 1), 1, 4, 0, 1)], m.steps
    assert m.sets == [(CTX_VALUE, 58, 2, S.PACK_WORD | 3 << 1, 1)], m.sets
    assert m.u32(m.rec(58) + 0xC) == S.PACK_WORD | 3 << 1
    assert m.u32(STOCK_HIGH + 0x28 * 58 + 0xC) == 0, "the high-ID table is not the pack words'"
    assert m.get(VID_PATHS) == 2, "fs_gv must read the record the stock setter wrote"
    assert m.call("fs_step", (VID_PATHS, 4, 1)) == 0 and m.sets == [], "clamped at the top: no write"
    # another field of the same word, and Look A's switch on Preferences page 2
    assert m.call("fs_step", (VID_BLOCKS, -4, 1)) == 1 and m.get(VID_BLOCKS) == 0
    assert m.call("fs_step", (VID_GRID, -4, 1)) == 1 and m.get(VID_GRID) == 0
    assert m.u32(m.rec(58) + 0xC) == S.PACK_WORD | 1 << 0 | 3 << 1 | 1 << 4
    # reset to default puts only the vid's field back
    m.call("fs_reset", (CTX_VALUE, VID_PATHS, 1))
    assert m.sets == [(CTX_VALUE, 58, 2, S.PACK_WORD | 1 << 0 | 1 << 4, 1)]
    assert m.get(VID_PATHS) == 1
    # limits_get, class, label, text on a vid
    buf = 0x20003000
    m.u.mem_write(buf, b"\xee" * 0x28)
    assert m.call("fs_lg", (VID_PATHS, buf)) == 0
    assert struct.unpack("<10I", m.u.mem_read(buf, 0x28))[1:] == (VID_PATHS, 2, 1, 2, 0, 2, 2, 2, 1)
    assert m.call("fs_cls", (VID_PATHS, buf)) == 0 and m.u.mem_read(buf, 1)[0] == 0
    out, val = 0x20004000, 0x20004100
    m.u.mem_write(out, bytes(32))
    assert m.call("fs_lab", (VID_PATHS, out, 27)) == 0
    assert bytes(m.u.mem_read(out, 27)).split(b"\0")[0].decode() == "DSP Meter\nPaths"
    m.u.mem_write(val, struct.pack("<II", 2, 2))
    m.u.mem_write(out, bytes(32))
    assert m.call("fs_text", (VID_PATHS, val, out, 32)) == 0
    assert bytes(m.u.mem_read(out, 32)).split(b"\0")[0].decode() == "Numbers"
    print("lt settings fast: OK")


def stock(path):
    import capstone
    import patch_amp as pa
    import stage_main
    check_lt_constants()
    raw, _ = pa.load_l6ia_from_any(path)
    im = stage_main.Image(pa.get_entry_swapped(raw, 0))
    # the stock LT store facts this module must match (stock Entry 0)
    for at, want in ((0x28157604, STOCK_LOW), (0x28155D0C, STOCK_LOW), (0x28156434, STOCK_LOW),
                     (0x28157F80, STOCK_LOW), (0x28155CFC, STOCK_HIGH), (0x28157F84, STOCK_HIGH)):
        assert im.u32(at) == want, f"stock literal {at:#x} is {im.u32(at):#x}, not {want:#x}"
    # every category's table pointer in stock SLOT_ID's switch (0x280c312c) is S.TABLES'
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    tbb = im.rd(0x280C3136, 6)
    for cat, name in enumerate(S.CATEGORIES):
        target = 0x280C3136 + 2 * tbb[cat]
        ldr = next(i for i in md.disasm(im.rd(target, 16), target)
                   if i.mnemonic == "ldr" and i.op_str.startswith("r2, [pc"))
        imm = int(ldr.op_str.split("#")[1].split("]")[0], 0)
        table = struct.unpack("<I", im.rd(((ldr.address + 4) & ~3) + imm, 4))[0]
        assert table == S.TABLES[name], f"{name}: stock table {table:#x}, settings.TABLES {S.TABLES[name]:#x}"
    # stock table contents are the ones the settings table reads back
    assert S.table(im, "Ins/Outs")[:6] == [0x1F, 0x00, 0x01, 0x02, 0x03, 0x9F]
    assert S.table(im, "Preferences")[6:] == [0x7F, 0x80, 0x88, 0x17E, 0x17E, 0x17E]

    decl, ub = entries_and_pages()
    counts = [len(S.table(im, c)) // S.PER_PAGE for c in S.CATEGORIES]
    assert tuple(counts) == S.STOCK_COUNTS
    code, syms = module_bytes(decl, ub, BASE, counts)
    S.apply(im, BASE, syms, decl, S.Placement([]))

    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    mapped = set()

    def map_range(addr, size):
        lo, hi = addr & ~0xFFF, (addr + size + 0xFFF) & ~0xFFF
        for p in range(lo, hi, 0x1000):
            if p not in mapped:
                u.mem_map(p, 0x1000)
                mapped.add(p)

    for _, p, n, d, _ in im.segs:
        map_range(d, n)
        u.mem_write(d, bytes(im.b[p:p + n]))
    map_range(BASE, len(code))
    u.mem_write(BASE, code)
    map_range(0x28200000, 0x400000)         # SDRAM data: store state, boot state, record tables
    map_range(0x20000000, 0x10000)
    u.reg_write(A.UC_ARM_REG_C1_C0_2, u.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))
    u.reg_write(A.UC_ARM_REG_FPEXC, 0x40000000)
    calls = []
    stubs = {0x2815D100: 0, 0x2815D2B8: 0, 0x2815D1E8: 0, 0x2815D2A0: 0, 0x2815D288: 0,
             0x28093564: 0, 0x28093514: 0, 0x28141CF8: None}

    def stub(uc, addr, size, _):
        regs = [uc.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)]
        calls.append((addr, *regs))
        ret = stubs[addr]
        uc.reg_write(A.UC_ARM_REG_R0, (regs[0] if ret is None else ret) & 0xFFFFFFFF)
        uc.reg_write(A.UC_ARM_REG_PC, uc.reg_read(A.UC_ARM_REG_LR))

    for at in stubs:
        u.hook_add(UC_HOOK_CODE, stub, begin=at, end=at + 1)

    def call(at, *args, until=DONE):
        sp = STACK - 4 * max(0, len(args) - 4)
        for i, v in enumerate(args[4:]):
            u.mem_write(sp + 4 * i, struct.pack("<I", v & 0xFFFFFFFF))
        for r, v in zip((A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3), args):
            u.reg_write(r, v & 0xFFFFFFFF)
        u.reg_write(A.UC_ARM_REG_SP, sp)
        u.reg_write(A.UC_ARM_REG_LR, until | 1)
        u.emu_start(at | 1, until, count=2000000)
        assert u.reg_read(A.UC_ARM_REG_PC) == until, f"stopped at {u.reg_read(A.UC_ARM_REG_PC):#x}"
        r0 = u.reg_read(A.UC_ARM_REG_R0)
        return r0 - (1 << 32) if r0 & 0x80000000 else r0

    def r32(at):
        return struct.unpack("<I", u.mem_read(at, 4))[0]

    def w32(at, v):
        u.mem_write(at, struct.pack("<I", v & 0xFFFFFFFF))

    def get(vid):
        out = 0x20002000
        u.mem_write(out, bytes(8))
        assert call(0x28157188, vid, out) == 0
        assert u.mem_read(out, 1)[0] == 2
        return r32(out + 4)

    # the stock boot loop initializes each ID's record in its low-ID table through the LIMITS trampoline
    for wid in S.WORD_IDS:
        at = STOCK_LOW + 0x28 * wid
        u.mem_write(at, bytes(0x28))
        w32(at + 4, wid)
        assert call(S.LIMITS, at, until=0x28157CFE) == 0       # LR 0x28157cff: inside the stock boot init
    assert u.mem_read(STOCK_LOW + 0x28 * 58 + 8, 1)[0] == 2 and r32(STOCK_LOW + 0x28 * 58 + 0xC) == S.PACK_WORD
    assert r32(STOCK_HIGH + 0x28 * 58 + 0xC) == 0
    assert [get(v) for v in (VID_PATHS, VID_BLOCKS, VID_GRID, VID_KB)] == [1, 1, 1, 1]

    # real stock step -> fs_step -> real SET_STEP -> real stock setter (writes ID 58 in the low-ID table, posts 58)
    calls.clear()
    assert call(0x28157610, VID_PATHS, 4, 1) == 1
    assert r32(STOCK_LOW + 0x28 * 58 + 0xC) == S.PACK_WORD | 3 << 1
    assert r32(STOCK_HIGH + 0x28 * 58 + 0xC) == 0
    assert get(VID_PATHS) == 2, "the value must read back through fs_gv after the real stock setter"
    assert [c for c in calls if c[0] == 0x28141CF8 and c[2] == 58], calls
    assert call(0x28157610, VID_PATHS, 4, 1) == 0, "clamped at the top: no write"
    assert call(0x28157610, VID_BLOCKS, -4, 1) == 1 and get(VID_BLOCKS) == 0

    # Look A's Preferences page 2 slots (0xcf, 0xd0), the stock slot lookup and the real knob step on vid 0xcf
    u.mem_write(0x280C42D8, struct.pack("<2H", VID_GRID, VID_KB))
    panel = 0x20003000
    u.mem_write(panel + 0xA, bytes([1, 1]))                 # Preferences, page 2
    assert call(0x280C312C, panel, 4) == VID_GRID
    assert call(0x280C312C, panel, 5) == VID_KB
    assert call(0x28157610, VID_GRID, -4, 1) == 1 and get(VID_GRID) == 0
    assert r32(STOCK_LOW + 0x28 * 58 + 0xC) == S.PACK_WORD | 1 << 0 | 3 << 1 | 1 << 4
    # knob press reset through the hooked reset target (0x28157290 -> fs_reset -> stock setter)
    assert call(0x28157290, 0, VID_GRID, 1) == 0
    assert get(VID_GRID) == 1 and r32(STOCK_LOW + 0x28 * 58 + 0xC) == S.PACK_WORD | 1 << 0 | 3 << 1
    print("lt settings stock: OK")


if __name__ == "__main__":
    tmp = assembled_lt()
    if len(sys.argv) == 3 and sys.argv[1] == "--stock":
        stock(sys.argv[2])
    elif len(sys.argv) == 1:
        fast()
    else:
        sys.exit(__doc__)
