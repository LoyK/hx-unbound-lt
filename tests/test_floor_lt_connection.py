"""The Floor tools on a Helix LT: pid=None finds the one connected HX (Floor 0x4248, LT 0x424A, Stomp) instead of
hardcoding the Floor, HX_PID pins it, an explicit pid is untouched; and look_a_running() knows the LT Look A boot
module (m4/look_a.json boot_lt, its own lb_status), the Floor boots still matching as before. No Floor: fake device
lists and a fake peek."""
import hashlib
import json
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AUTO = ROOT / "helix-floor/floor/auto"
FLOOR = ROOT / "helix-floor/floor"
sys.path[:0] = [str(AUTO), str(AUTO / "hx"), str(FLOOR)]
pytest.importorskip("msgpack")                  # (floor_emmc_art -> floor_manifest; hx_ctl)

import hx_ctl  # noqa: E402
import hx_dfu_reboot as hxu  # noqa: E402
import floor_emmc_art as fea  # noqa: E402
import floor_input  # noqa: E402
import floor_mirror  # noqa: E402
import floor_peek  # noqa: E402
import floor_poke  # noqa: E402

M4 = FLOOR / "m4"
MAN = json.loads((M4 / "look_a.json").read_text(encoding="utf-8"))
VA = int(MAN["boot_va"], 16)


# ---- pid resolution (hx_dfu_reboot.resolve_pid) -------------------------------------------------------------------

@pytest.mark.parametrize("found, want", [
    ([0x4248], 0x4248),                          # the Floor, as before
    ([0x424A], 0x424A),                          # the LT: the device the tools could not see
    ([0x4246], 0x4246),                          # Stomp: pid=None there meant it, and still does
    ([0x4253], 0x4253),                          # Stomp XL
    ([0x9999, 0x424A], 0x424A),                  # other Line 6 devices are not editor devices
])
def test_resolve_pid_the_one_connected(found, want):
    assert hxu.resolve_pid(found=found, env={}) == want


def test_resolve_pid_several_is_an_error():
    with pytest.raises(SystemExit, match=r"several Line 6 devices \(4248, 424a\); pick one with --pid or HX_PID"):
        hxu.resolve_pid(found=[0x4248, 0x424A], env={})


def test_resolve_pid_none_found_is_an_error():
    with pytest.raises(SystemExit, match="no Line 6 HX device found"):
        hxu.resolve_pid(found=[], env={})
    with pytest.raises(SystemExit, match="no Line 6 HX device found"):
        hxu.resolve_pid(found=[0x9999], env={})


@pytest.mark.parametrize("raw, want", [("0x424A", 0x424A), ("0x4248", 0x4248), ("424a", 0x424A)])
def test_resolve_pid_hx_pid_overrides_the_search(raw, want):
    assert hxu.resolve_pid(found=[0x4248], env={"HX_PID": raw}) == want


@pytest.mark.parametrize("raw", ["banana", "0x12345", "-1"])
def test_resolve_pid_hx_pid_must_be_a_pid(raw):
    with pytest.raises(SystemExit, match="HX_PID"):
        hxu.resolve_pid(found=[0x424A], env={"HX_PID": raw})


def test_resolve_pid_explicit_pid_is_untouched():
    """HxCtl(pid=0x4248) keeps meaning the Floor: neither HX_PID nor a found LT changes it."""
    assert hxu.resolve_pid(0x4248, found=[0x424A], env={"HX_PID": "0x424A"}) == 0x4248
    assert hxu.resolve_pid(0x4246, found=[], env={}) == 0x4246


class FakeCtl:
    """hx_ctl.HxCtl's stand-in: records how it was opened."""
    opened = []

    def __init__(self, **kw):
        FakeCtl.opened.append(kw)
        self.link_kind = "usb"

        class Ed:
            @staticmethod
            def idle(seconds):
                pass
        self.ed = Ed()

    def close(self):
        pass


def test_tool_defaults_open_no_pid(monkeypatch):
    """Poke/Peek/Mirror/Input default to pid=None (the one connected HX); an explicit pid still goes through."""
    monkeypatch.setattr(hx_ctl, "HxCtl", FakeCtl)
    FakeCtl.opened = []
    floor_poke.Poke().close()
    floor_peek.Peek()                            # (not closed: closing one screens through ctl.ed.request, the fake has none)
    floor_mirror.Mirror()
    floor_input.Input()
    floor_poke.Poke(pid=0x4248).close()
    assert [kw.get("pid") for kw in FakeCtl.opened] == [None, None, None, None, 0x4248]


# ---- Look A on the LT (floor_emmc_art.look_a_running) --------------------------------------------------------------

class FakePeek:
    def __init__(self, head, status):
        self.head, self.status, self.reads = head, status, []

    def read(self, addr, n):
        self.reads.append(addr)
        if addr == VA:
            return self.head[:n]
        return struct.pack("<I", self.status)[:n]

    def screen(self):
        pass

    def close(self):
        pass


def head_of(entry):
    return (M4 / entry["file"]).read_bytes()[:16]


@pytest.mark.parametrize("entry, status_addr", [
    (MAN["boot"]["0x1001fb34"], 0x29F60F58),      # the Floor boot, at its lb_status, as before
    (MAN["boot_lt"]["0x1001fedc"], 0x29F60FD0),   # the LT boot, at the LT lb_status
])
def test_look_a_running_matches_its_boot(entry, status_addr):
    assert int(entry["symbols"]["lb_status"], 16) == status_addr
    on = FakePeek(head_of(entry), 2)
    assert fea.look_a_running(on) is True
    assert on.reads == [VA, status_addr]         # the status read went to this variant's lb_status
    off = FakePeek(head_of(entry), 1)             # started, not switched on
    assert fea.look_a_running(off) is False
    assert off.reads == [VA, status_addr]


def test_look_a_running_unknown_boot_is_stock():
    pk = FakePeek(bytes(16), 2)
    assert fea.look_a_running(pk) is False
    assert pk.reads == [VA]                       # no variant matched: no status read


def test_the_lt_boot_listed_is_the_lt_boot():
    """boot_lt is the LT build's boot module (look_boot.py -DLT_LOOK for dm_cfg 0x1001fedc): MD5 as listed, and the
    head the LT was measured running (00f0c3bc...), not a Floor boot's."""
    e = MAN["boot_lt"]["0x1001fedc"]
    data = (M4 / e["file"]).read_bytes()
    assert hashlib.md5(data).hexdigest() == e["md5"]
    assert data[:16].hex() == "00f0c3bc84b044f67c760120c2f61906"
    assert all(head_of(b) != data[:16] for b in MAN["boot"].values())
