"""The LT "Send to Floor" bulk failure's fix, offline: floor_poke picks the LT's live_bulk by the unit's pid (the
Floor's bin is byte-identical to before), the LT bin carries the LT editor table's 0x50 check slot and NO_PARAMS
(otherwise set_check would patch a word that is not the LT's slot and the bulk copy would never run), both bins
reassemble from m4/live_bulk.s, and enable_bulk uploads the chosen bin with fm_ptr packed in. No hardware."""
import hashlib
import os
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AUTO = ROOT / "helix-floor/floor/auto"
FLOOR = ROOT / "helix-floor/floor"
sys.path[:0] = [str(AUTO), str(AUTO / "hx"), str(FLOOR)]
pytest.importorskip("msgpack")

import floor_poke  # noqa: E402

M4 = FLOOR / "m4"
FLOOR_BIN = (M4 / "live_bulk.bin").read_bytes()
LT_BIN = (M4 / "live_bulk_lt.bin").read_bytes()
FLOOR_WORDS = (0x281C98C4, 0x280F77FD)        # Floor: table 0x281c927c + 20 x 0x50 + 8, its NO_PARAMS
LT_WORDS = (0x281D0C6C, 0x280F7DF5)           # LT: table 0x281d0624 (its REGISTER's literal) + 20 x 0x50 + 8, its NO_PARAMS


def test_the_bins_differ_only_in_the_slot_and_no_params():
    assert len(FLOOR_BIN) == len(LT_BIN) == 104
    assert FLOOR_BIN[:floor_poke.BULK_PTR] == LT_BIN[:floor_poke.BULK_PTR]
    assert struct.unpack_from("<2I", FLOOR_BIN, floor_poke.BULK_PTR + 4) == FLOOR_WORDS
    assert struct.unpack_from("<2I", LT_BIN, floor_poke.BULK_PTR + 4) == LT_WORDS
    assert (floor_poke.BULK_SET, floor_poke.BULK_UNSET, floor_poke.BULK_PTR) == (68, 82, 92)


def test_the_embedded_bins_are_the_committed_bins():
    assert floor_poke.BULK_BIN == FLOOR_BIN
    assert floor_poke.BULK_BIN_LT == LT_BIN
    assert hashlib.md5(floor_poke.BULK_BIN).hexdigest() == "86f8ac287974da4d69d36da6724f7f6b"   # as before this fix
    assert hashlib.md5(LT_BIN).hexdigest() == "b3d34904a3a78592379624ca7ff74bae"


@pytest.mark.parametrize("pid, want", [(0x4248, floor_poke.BULK_BIN), (0x424A, floor_poke.BULK_BIN_LT),
                                       (0x4246, floor_poke.BULK_BIN), (None, floor_poke.BULK_BIN)])
def test_bulk_bin_selection_by_pid(pid, want):
    assert floor_poke.bulk_bin(pid) is want


def poke_with(pid=None, ctl=None):
    p = object.__new__(floor_poke.Poke)
    p.pid, p.ctl, p.bulk = pid, ctl, False
    return p


class Dev:
    def __init__(self, pid):
        self.idProduct = pid


class Link:
    def __init__(self, pid=None, dev=None):
        self.pid, self.dev = pid, dev


class Ctl:
    def __init__(self, pid=None, link=None):
        self.pid, self.link = pid, link


@pytest.mark.parametrize("poke, want", [
    (poke_with(0x424A), 0x424A),                                   # explicit pid wins over everything
    (poke_with(0x4248, Ctl(pid=0x424A)), 0x4248),
    (poke_with(None, Ctl(pid=0x424A)), 0x424A),                   # the session's pid (HxCtl.pid after UsbLink)
    (poke_with(None, Ctl(link=Link(pid=0x424A))), 0x424A),        # the USB link's resolved pid
    (poke_with(None, Ctl(link=Link(dev=Dev(0x424A)))), 0x424A),   # the opened device
    (poke_with(None, Ctl()), None),
    (poke_with(None, None), None),
])
def test_poke_pid_resolution(poke, want, monkeypatch):
    monkeypatch.delenv("HX_PID", raising=False)
    assert poke._pid() == want


@pytest.mark.parametrize("raw, want", [("0x424A", 0x424A), ("424a", 0x424A), ("0x4248", 0x4248), ("banana", None)])
def test_poke_pid_hx_pid_override(raw, want, monkeypatch):
    monkeypatch.setenv("HX_PID", raw)
    assert poke_with()._pid() == want
    assert poke_with(0x4248)._pid() == 0x4248                      # explicit still wins over HX_PID
    assert poke_with(None, Ctl(pid=0x4248))._pid() == 0x4248       # and a known session pid over HX_PID


class Recorder:
    """enable_bulk's poke: records the byte upload and the set_check call, nothing else."""

    def __init__(self):
        self.written, self.calls = [], []

    def write(self, addr, data):
        self.written.append((addr, bytes(data)))

    def call(self, addr, arg=0):
        self.calls.append((addr, arg))


def test_enable_bulk_uploads_the_units_bin(monkeypatch):
    monkeypatch.setattr(floor_poke, "live", lambda: {"fm_ptr": 0x1001F024})
    for pid, want in ((0x424A, LT_BIN), (0x4248, FLOOR_BIN)):
        p = poke_with(pid)
        r = Recorder()
        p.write, p.call = r.write, r.call
        p.enable_bulk()
        code = bytearray(want)
        struct.pack_into("<I", code, floor_poke.BULK_PTR, 0x1001F024)   # the LT build's fm_ptr, host-packed
        assert r.written == [(floor_poke.BULK_AT, bytes(code))]
        assert r.calls == [(floor_poke.BULK_AT + floor_poke.BULK_SET, 0)]
        assert p.bulk is True


def test_both_bins_reassemble_from_the_source(tmp_path):
    """asm_live.py's flow (zig), both variants: the committed bins are what the source assembles to."""
    pytest.importorskip("ziglang")
    import asm_live
    _, floor = asm_live.assemble("m4/live_bulk.s", out=str(tmp_path / "f.bin"))
    _, lt = asm_live.assemble("m4/live_bulk.s", out=str(tmp_path / "lt.bin"), prelude=asm_live.LT_LIVE_BULK_PRELUDE)
    assert floor == FLOOR_BIN
    assert lt == LT_BIN
    import subprocess
    import sys
    src = tmp_path / "live_bulk.s"                       # the --lt CLI itself, on a copy (never writes the tree)
    src.write_bytes((M4 / "live_bulk.s").read_bytes())
    subprocess.run([sys.executable, str(FLOOR / "asm_live.py"), "--lt", str(src)], check=True,
                   env=dict(os.environ, PYTHONUTF8="1"))
    assert (tmp_path / "live_bulk_lt.bin").read_bytes() == LT_BIN
