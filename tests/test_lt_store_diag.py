"""lt_store_diag.py offline: fake poke/peek over a fake SDRAM/cave/card run the diagnostic's reads
(SB words, flags, listener, records, mutex, slot header) and check its printed evidence. No device."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AUTO = ROOT / "helix-floor/floor/auto"
FLOOR = ROOT / "helix-floor/floor"
sys.path[:0] = [str(AUTO), str(AUTO / "hx"), str(FLOOR)]

import floor_emmc_lt as le  # noqa: E402
import lt_store_diag as dg  # noqa: E402
import nam_afb as na  # noqa: E402
import nam_store as ns  # noqa: E402

BASE = 0x28000000
SPAN = 0x2000000


class FakeCtl:
    link_kind = "usb"


class FakePoke:
    def __init__(self, card):
        self.ctl = FakeCtl()
        self.mem = bytearray(b"\xaa" * SPAN)
        self.cave = {}
        self.card = card
        self.ever_wrote_emmc = False

    def write(self, addr, data):
        off = addr - BASE
        assert 0 <= off and off + len(data) <= SPAN, hex(addr)
        self.mem[off:off + len(data)] = data

    def call(self, addr, arg=0):
        assert addr == le.STUB
        off = le.STUB - BASE
        code = bytes(self.mem[off:off + 44])
        if code[:8] == dg.copy1_stub(0)[:8]:
            src, dst = struct.unpack_from("<2I", code, 12)
            struct.pack_into("<I", self.mem, dst - BASE, self.cave.get(src, 0))
            return
        buf, sector, count, fn, result = struct.unpack_from("<5I", code, 24)
        assert fn == le.READ, hex(fn)
        for k in range(count):
            self.mem[buf - BASE + k * 512:buf - BASE + (k + 1) * 512] = self.card.get(sector + k, bytes(512))
        struct.pack_into("<i", self.mem, result - BASE, count * 512)


class FakePeek:
    def __init__(self, poke):
        self.poke = poke

    def window(self, base):
        return bytes(self.poke.mem[base - BASE:base - BASE + le.floor_peek.FRAME])

    def read(self, addr, n):
        return bytes(self.poke.mem[addr - BASE:addr - BASE + n])

    def close(self):
        pass


def test_diag_reads(monkeypatch):
    slot = 119
    head = struct.pack("<8I", 0x4C540000, 1, 2, 3, 4, 5, 6, 7) + bytes(512 - 32)
    poke = FakePoke({ns.BASE_SEC + slot * ns.SPF: head})
    monkeypatch.setattr(le.floor_peek, "Peek", lambda ctl=None: FakePeek(poke))
    sb = ns.SB_OFF
    put = lambda va, v: struct.pack_into("<I", poke.mem, va - BASE, v)
    put(ns.SB + sb["MAGIC"], ns.FN6C_MAGIC)
    put(ns.SB + sb["FN_LITE"], 0x10011405)
    put(ns.SB + sb["MOUNT"], 1)
    put(ns.SB + sb["TREADY"], 1)
    put(ns.SB + sb["LDSP"], 0x55)
    poke.mem[dg.APP_STARTED - BASE] = 1
    poke.mem[dg.BUSY - BASE] = 0
    poke.mem[dg.LATCH471 - BASE] = 1
    struct.pack_into("<2I", poke.mem, dg.IR_MUTEX_A_LT - BASE, 0, 0)
    for rc in dg.RC_DSP_LT:
        put(rc + 4, 0x400000)
        put(rc + 0x500C, 3)
        poke.mem[rc + 0x5010 - BASE] = 1
    host_va, cmd_va = 0x1001389C, 0x100113DC
    hsyms = na.load(host=True, lt=True)[1]
    lsn = host_va + hsyms["afb_data"] + dg.D_LSN_HOST
    poke.cave[lsn + 8] = (host_va + hsyms["afb_tick"]) | 1
    poke.cave[lsn + 0x10] = 3 | (ord("n") << 8) | (ord("a") << 16) | (ord("m") << 24)
    poke.cave[lsn + 0x14] = ord("_") | ord("a") << 8 | ord("f") << 16 | ord("b") << 24
    poke.cave[lsn + 0x18] = ord("\0")
    poke.cave[cmd_va + ns.load("cmd", lite=True, lt=True)[1]["nc_boot"]] = 0x424F4F54
    lines = []
    dg.Diag(poke=poke).run(cmd_va=cmd_va, host_va=host_va, slot=slot, log=lines.append)
    text = "\n".join(lines)
    assert "[guard]" in text and f"MAGIC={ns.FN6C_MAGIC:#x}" in text and "FN_LITE=0x10011405" in text
    assert "APP_STARTED=1" in text and "capacity=0x400000" in text and "valid=1" in text
    assert f"handler={(host_va + hsyms['afb_tick']) | 1:#x}" in text and "class=3" in text and "b'nam_afb'" in text
    assert "owner=0x0 count=0" in text and "first words ['0x4c540000'" in text
    assert not poke.ever_wrote_emmc
