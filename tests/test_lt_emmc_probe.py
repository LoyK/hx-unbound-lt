"""helix-floor/floor/auto/floor_emmc_lt.py offline: a fake poke/peek pair runs the tool's stubs as
the LT firmware's READ (and the card-count copy) would, over a fake card. No link, no device.
The tool must stay read-only: no eMMC write address or write function anywhere in it."""
import hashlib
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AUTO = ROOT / "helix-floor/floor/auto"
sys.path[:0] = [str(AUTO), str(AUTO / "hx")]

import floor_emmc_lt as le  # noqa: E402

CARD_COUNT = 0x760000
SPAN = 0x100000


class FakeCtl:
    link_kind = "usb"


class FakePoke:
    """RAM window + stub execution. mem is the SDRAM window [WIN, WIN+SPAN), boot-pattern filled."""

    def __init__(self, sectors, card_count=CARD_COUNT):
        self.ctl = FakeCtl()
        self.mem = bytearray(b"\xaa" * SPAN)
        self.sectors = sectors
        self.card_count = card_count
        self.writes = []

    def write(self, addr, data):
        self.writes.append(addr)
        off = addr - le.WIN
        assert 0 <= off and off + len(data) <= SPAN, hex(addr)
        self.mem[off:off + len(data)] = data

    def call(self, addr, arg=0):
        assert addr == le.STUB
        code = bytes(self.mem[le.STUB - le.WIN:])
        if code[:8] == le.card_stub()[:8]:
            src, dst = struct.unpack_from("<2I", code, 12)
            assert src == le.COUNT_WORD and dst == le.BUF, (hex(src), hex(dst))
            struct.pack_into("<I", self.mem, dst - le.WIN, self.card_count)
            return
        buf, sector, count, fn, result = struct.unpack_from("<5I", code, 24)
        assert fn == le.READ, hex(fn)
        assert buf == le.BUF or buf >= le.BUF
        if sector + count > self.card_count:
            struct.pack_into("<i", self.mem, result - le.WIN, -3)
            return
        for k in range(count):
            self.mem[buf - le.WIN + k * 512:buf - le.WIN + (k + 1) * 512] = self.sectors.get(sector + k, bytes(512))
        struct.pack_into("<i", self.mem, result - le.WIN, count * 512)


class FakePeek:
    def __init__(self, poke):
        self.poke = poke

    def window(self, base):
        assert base == le.WIN
        return bytes(self.poke.mem[:le.floor_peek.FRAME])

    def close(self):
        pass


def probe(monkeypatch, sectors, card_count=CARD_COUNT):
    poke = FakePoke(sectors, card_count)
    monkeypatch.setattr(le.floor_peek, "Peek", lambda ctl=None: FakePeek(poke))
    return le.LTProbe(poke=poke), poke


def test_sectorcount_and_read(monkeypatch):
    data = bytes(range(256)) * 2
    p, _ = probe(monkeypatch, {0x400000: data, **{0x400001 + k: b"\xff" * 512 for k in range(64)}})
    assert p.sectorcount() == CARD_COUNT
    assert p.read(0x400000, 2) == data + b"\xff" * 512
    rows = p.scan([0x400000, 0x400001, 0x45FFF0])
    assert [r[1] for r in rows] == ["DATA", "blank ff", "blank 00"]
    assert rows[0][2] == hashlib.md5(data + b"\xff" * 512 * 63).hexdigest()


def test_read_past_card_end(monkeypatch):
    p, _ = probe(monkeypatch, {}, card_count=0x1000)
    with pytest.raises(SystemExit, match="error -3"):
        p.read(0xFF0, 0x20)


def test_window_guard_refuses_dirty_pattern(monkeypatch):
    p, poke = probe(monkeypatch, {})
    poke.mem[le.PATTERN[0] - le.WIN] = 0x00      # the guard region is not the boot pattern any more
    with pytest.raises(SystemExit, match="refusing to poke"):
        p.sectorcount()
    assert poke.writes == []                     # nothing was poked


def test_read_only_no_write_path():
    src = (AUTO / "floor_emmc_lt.py").read_text(encoding="utf-8")
    assert "0x10005195" not in src and "WRITE_LO" not in src and "def write" not in src
    assert not hasattr(le, "write")
    assert le.READ == 0x1000504D and le.PID == 0x424A
    assert le.stub(0x400000, 3)[24:44] == struct.pack("<5I", le.BUF, 0x400000, 3, le.READ, le.RESULT)
    assert len(le.card_stub()) == 20
