"""auto/floor_presets.py: what the stored presets are, m4/preset_sums.s run on an emulated processor over a made-up card."""
import random
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helix-floor" / "floor" / "auto"))
import floor_emmc  # noqa: E402
import floor_presets as fp  # noqa: E402
from test_floor_emmc_chain import RAM, Cpu  # noqa: E402

FIRST, STEP, COPY = 0x1EDC6, 0x200, 0x100
SOME = {0: 1, 1: 0, 2: 2, 3: 3, 15: 4, 16: 487, 17: 488, 18: 489, 40: 500, 41: 501, 383: 6639, 700: 8192, 1023: 20001}      # {file: length}


class Floor:
    """p and the window of one Floor whose own processor is emulated. files: {number: [(length, saves, bytes) of either copy]}"""
    bulk, ctl = True, None

    def __init__(self, monkeypatch, files, refuse=None):
        self.cpu, self.files, self.refuse, self.read = Cpu(read=self._read), files, refuse, 0
        monkeypatch.setattr(fp.floor_peek, "Peek", lambda ctl: self)

    def _read(self, buf, sector, count):
        assert fp.OUT + 16 * fp.COUNT <= buf and buf + 512 * count <= floor_emmc.LOOK_A
        number, at = divmod(sector - FIRST, STEP)
        assert 0 <= number < fp.COUNT and at in (0, COPY) and count <= COPY
        if number == self.refuse:
            return -5
        copies = self.files.get(number, [(0, 0, b""), (0, 0, b"")])
        front = b"".join(struct.pack("<3I", n, saves, zlib.crc32(struct.pack("<2I", n, saves))) for n, saves, _ in copies)
        whole = front + copies[0][2] if at == 0 else bytes(12) + copies[1][2]
        self.cpu.put(buf, whole.ljust(512 * count, b"\xEE")[:512 * count])
        self.read += count
        return 512 * count

    def write_bulk(self, addr, data):
        self.cpu.put(addr, data)

    def call(self, addr, arg=0):
        self.cpu.call(addr, arg)

    def window(self, base):
        assert base == RAM
        return bytes(self.cpu.u.mem_read(RAM, 0x100000))[:768000]

    def close(self):
        pass


def files():
    rnd, out = random.Random(3), {}
    for number, length in SOME.items():
        new, old = rnd.randbytes(length), rnd.randbytes(max(0, length - 1))
        copies = [(length, 9, new), (len(old), 8, old)]
        out[number] = copies if number % 2 else copies[::-1]
    return out


def test_each_preset_by_its_newer_copy(monkeypatch):
    held = files()
    got = fp.sums(Floor(monkeypatch, held))
    for number in range(fp.COUNT):
        length, saves, content = max(held.get(number, [(0, 0, b"")]), key=lambda copy: copy[1])
        assert got[number] == ((length, saves, fp.total(content)) if length else None), number


def test_the_same_length_and_saves_but_other_content(monkeypatch):
    a, b = ([(4, 10, content), (0, 9, b"")] for content in (b"abcd", b"abce"))
    got = fp.sums(Floor(monkeypatch, {5: a, 6: b}))
    assert got[5][:2] == got[6][:2] and got[5][2] != got[6][2]


def test_an_error_is_said(monkeypatch):
    with pytest.raises(SystemExit, match="group 2 of the presets: error -5"):
        fp.sums(Floor(monkeypatch, files(), refuse=40))
    with pytest.raises(SystemExit, match="group 0 of the presets: error -100"):
        fp.sums(Floor(monkeypatch, {7: [(0x7FFFFFFF, 2, b""), (0, 1, b"")]}))


def test_code_that_did_not_run_or_arrive(monkeypatch):
    floor = Floor(monkeypatch, {})
    floor.call = lambda addr, arg: None
    with pytest.raises(SystemExit, match="did not run"):
        fp.sums(floor)
    floor = Floor(monkeypatch, {})
    floor.write_bulk = floor.call = lambda *_: None
    with pytest.raises(SystemExit, match="did not arrive"):
        fp.sums(floor)


def test_the_results_of_an_earlier_run_are_not_taken(monkeypatch):
    floor = Floor(monkeypatch, files())
    fp.sums(floor)
    floor.call = lambda addr, arg: None
    with pytest.raises(SystemExit, match="did not run"):
        fp.sums(floor)


def test_the_places_named_in_both_files():
    source = (Path(fp.__file__).parent / ".." / "m4" / "preset_sums.s").read_text(encoding="utf-8")
    for name, value in (("RESULTS", fp.RESULTS), ("MUL", fp.MUL), ("OUT", fp.OUT), ("GROUP", fp.GROUP), ("READ", floor_emmc.READ), ("FIRST", FIRST)):
        assert int(source.split(f".equ {name}, ")[1].split()[0], 0) | (name == "READ") == value, name
