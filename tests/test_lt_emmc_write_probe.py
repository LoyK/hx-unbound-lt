"""floor_emmc_lt_probe_write.py offline: a fake poke/peek + fake card run the tool's stubs as the
LT firmware's READ/WRITE would. Happy path (write, read-back compare, zero, verify), the refusal
paths (non-blank manifest, small card, dirty guard: no eMMC write at all), the mismatch path
(bytes left on the card, reported), and --dry-run (no writes). No device, no link."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AUTO = ROOT / "helix-floor/floor/auto"
sys.path[:0] = [str(AUTO), str(AUTO / "hx")]

import floor_emmc_lt as le  # noqa: E402
import floor_emmc_lt_probe_write as pw  # noqa: E402

CARD_COUNT = 0x720000
SPAN = 0x100000


class FakeCtl:
    link_kind = "usb"


class FakePoke:
    """RAM window + stub execution over a fake card (dict sector -> 512 bytes)."""

    def __init__(self, card, card_count=CARD_COUNT, corrupt_write=False):
        self.ctl = FakeCtl()
        self.mem = bytearray(b"\xaa" * SPAN)
        self.card = card
        self.card_count = card_count
        self.corrupt_write = corrupt_write
        self.writes = []          # every poke.write address (RAM writes)
        self.fn_calls = []        # (fn, sector, count) the stubs called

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
            assert src == le.COUNT_WORD and dst == le.BUF
            struct.pack_into("<I", self.mem, dst - le.WIN, self.card_count)
            return
        buf, sector, count, fn, result = struct.unpack_from("<5I", code, 24)
        self.fn_calls.append((fn, sector, count))
        if sector + count > self.card_count:
            struct.pack_into("<i", self.mem, result - le.WIN, -3)
            return
        if fn == le.READ:
            for k in range(count):
                self.mem[buf - le.WIN + k * 512:buf - le.WIN + (k + 1) * 512] = self.card.get(sector + k, bytes(512))
        elif fn == pw.WRITE:
            assert sector == pw.MANIFEST and count == pw.SECTORS, (hex(sector), count)
            for k in range(count):
                data = bytearray(self.mem[buf - le.WIN + k * 512:buf - le.WIN + (k + 1) * 512])
                if self.corrupt_write and k == 0:
                    data[7] ^= 0xFF
                self.card[sector + k] = bytes(data)
        else:
            raise AssertionError(f"unexpected fn {fn:#x}")
        struct.pack_into("<i", self.mem, result - le.WIN, count * 512)


class FakePeek:
    def __init__(self, poke):
        self.poke = poke

    def window(self, base):
        assert base == le.WIN
        return bytes(self.poke.mem[:le.floor_peek.FRAME])

    def close(self):
        pass


def make(monkeypatch, card=None, card_count=CARD_COUNT, corrupt_write=False):
    poke = FakePoke(card if card is not None else {}, card_count, corrupt_write)
    monkeypatch.setattr(le.floor_peek, "Peek", lambda ctl=None: FakePeek(poke))
    return pw.ManifestProbe(poke=poke), poke


def manifest_bytes(card):
    return b"".join(card.get(pw.MANIFEST + k, bytes(512)) for k in range(pw.SECTORS))


def test_happy_path(monkeypatch):
    p, poke = make(monkeypatch, {})
    out = pw.run(p, log=lambda *a: None)
    assert out["verified"] and out["count"] == CARD_COUNT
    assert manifest_bytes(poke.card) == bytes(4096)                       # zeroed at the end
    writes = [(s, c) for f, s, c in poke.fn_calls if f == pw.WRITE]
    assert writes == [(pw.MANIFEST, pw.SECTORS)] * 2                      # pattern, then zeros: clamped
    assert all(f in (le.READ, pw.WRITE) for f, _, _ in poke.fn_calls)


def test_pattern_is_the_documented_one():
    pat = pw.pattern()
    assert len(pat) == 4096
    assert struct.unpack_from("<I", pat, 0)[0] == pw.PATTERN_MAGIC
    assert struct.unpack_from("<I", pat, 512)[0] == pw.PATTERN_MAGIC | (1 << 8)
    assert struct.unpack_from("<I", pat, 4092)[0] == pw.PATTERN_MAGIC | (7 << 8) | 127


def test_dry_run_writes_nothing(monkeypatch):
    p, poke = make(monkeypatch, {})
    out = pw.run(p, dry_run=True, log=lambda *a: None)
    assert out["dry_run"]
    assert not [c for c in poke.fn_calls if c[0] == pw.WRITE]
    assert manifest_bytes(poke.card) == bytes(4096)


def test_refuses_nonblank_manifest(monkeypatch):
    card = {pw.MANIFEST: b"\x01" + bytes(511)}
    p, poke = make(monkeypatch, card)
    with pytest.raises(SystemExit, match="not all zero"):
        pw.run(p, log=lambda *a: None)
    assert not [c for c in poke.fn_calls if c[0] == pw.WRITE]             # no eMMC write
    assert manifest_bytes(poke.card)[:8] == b"\x01" + bytes(7)           # untouched


def test_refuses_small_card(monkeypatch):
    p, poke = make(monkeypatch, {}, card_count=pw.MANIFEST + 4)
    with pytest.raises(SystemExit, match="does not cover"):
        pw.run(p, log=lambda *a: None)
    assert not [c for c in poke.fn_calls if c[0] == pw.WRITE]


def test_refuses_dirty_guard_no_pokes(monkeypatch):
    p, poke = make(monkeypatch, {})
    poke.mem[le.PATTERN[0] - le.WIN] = 0x00
    with pytest.raises(SystemExit, match="refusing to poke"):
        pw.run(p, log=lambda *a: None)
    assert poke.writes == [] and poke.fn_calls == []


def test_mismatch_leaves_data(monkeypatch):
    p, poke = make(monkeypatch, {}, corrupt_write=True)
    with pytest.raises(SystemExit, match="MISMATCH|mismatch"):
        pw.run(p, log=lambda *a: None)
    assert manifest_bytes(poke.card) == bytes(512)[:0] or manifest_bytes(poke.card)[7] == 0xFF ^ pw.pattern()[7]
    assert [c for c in poke.fn_calls if c[0] == pw.WRITE] == [(pw.WRITE, pw.MANIFEST, pw.SECTORS)]  # tried once, not zeroed


def test_write_span_clamp():
    p = pw.ManifestProbe.__new__(pw.ManifestProbe)      # the clamp asserts before any poke use
    with pytest.raises(AssertionError):
        p.write_span(0x400000, bytes(4096))
    with pytest.raises(AssertionError):
        p.write_span(pw.MANIFEST, bytes(512))
