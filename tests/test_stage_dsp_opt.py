"""stage_dsp_opt.check, the read-back of the DSP rewrites, without firmware: the archive and the rewrite are small stand-ins
(entries of 16 bytes; a rewrite sets bytes at chosen offsets), so what is tested is check's own logic:
  - it parses each archive once (it parsed every entry's archive again for each entry),
  - it makes dsp_opt_port.apply's result itself only when the caller has none (`applied`), and the verdicts are the same,
  - the byte difference it walks is the same as a plain loop's.
test_fn_release's test_store_dsp_opt runs it on the real Full-only builds (one stray byte in Entry 0, in Entry 2 outside the parcels
and in a rewritten parcel must be caught there too)."""
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "helix-floor" / "floor"))
import stage_dsp_opt as SD  # noqa: E402

ENTRY = 32
N_ENTRIES = 4
PORT = {"groups": [{"name": "g1", "set": [[1, 0xAABB], [4, 0x1234]]}, {"name": "g2", "set": [[6, 0xCAFE]]}]}


class Fake:
    """Stand-ins for l6ia (parse: entries of ENTRY bytes) and dsp_opt_port (Ldr.where: parcel p at byte 2p; apply)."""
    def __init__(self):
        self.parses, self.applies = 0, 0
        self.l6ia = SimpleNamespace(parse=self.parse)
        self.dsp_opt_port = SimpleNamespace(Ldr=lambda a: SimpleNamespace(where={p: 2 * p for p in range(16)}), apply=self.apply)

    def parse(self, data):
        self.parses += 1
        return [{"payload_off": ENTRY * k, "payload_len": ENTRY} for k in range(len(data) // ENTRY)]

    def apply(self, a, port, only=None, without=None):
        self.applies += 1
        out = bytearray(a)
        for g in SD._chosen(port, only, without):
            for p, v in g["set"]:
                out[2 * p], out[2 * p + 1] = v & 0xFF, v >> 8 & 0xFF
        return bytes(out), 0, 0


@pytest.fixture
def fake(monkeypatch):
    f = Fake()
    monkeypatch.setattr(SD, "l6ia", f.l6ia)
    monkeypatch.setattr(SD, "dsp_opt_port", f.dsp_opt_port)
    return f


def archives(fake):
    """(pre, post): four entries, Entry 2 rewritten as the stand-in does."""
    rnd = random.Random(7)
    pre = bytes(rnd.randrange(256) for _ in range(ENTRY * N_ENTRIES))
    e2 = fake.apply(pre[ENTRY * 2:ENTRY * 3], PORT)[0]
    fake.applies = 0
    return pre, pre[:ENTRY * 2] + e2 + pre[ENTRY * 3:], e2


def test_check_parses_each_archive_once_and_applies_once(fake):
    pre, post, _ = archives(fake)
    changed = sum(1 for x, y in zip(pre[2 * ENTRY:3 * ENTRY], post[2 * ENTRY:3 * ENTRY]) if x != y)
    assert 0 < changed <= 6
    assert SD.check(pre, post, PORT) == {"parcels": 3, "bytes_changed": changed}
    assert (fake.parses, fake.applies) == (2, 1)


def test_check_with_the_caller_s_apply_result_makes_none_of_its_own(fake):
    pre, post, e2 = archives(fake)
    got = SD.check(pre, post, PORT, applied=e2)
    assert (fake.parses, fake.applies) == (2, 0)
    assert got == SD.check(pre, post, PORT)


def stray_cases(pre, post):
    """(name, pre, post): each one a build the check must refuse."""
    def flip(data, at):
        m = bytearray(data)
        m[at] ^= 1
        return bytes(m)
    return [("another entry changed", pre, flip(post, 5)),
            ("a byte outside the parcels", pre, flip(post, 2 * ENTRY + 20)),
            ("a parcel is not the group's value", pre, flip(post, 2 * ENTRY + 8)),
            ("the length changed", pre, post + b"\0" * ENTRY),
            ("an entry fewer", pre, post[:ENTRY * 3])]


def test_check_refuses_the_same_builds_with_and_without_the_callers_result(fake):
    pre, post, e2 = archives(fake)
    for name, p, q in stray_cases(pre, post):
        errs = []
        for applied in (None, e2):
            with pytest.raises(AssertionError) as e:
                SD.check(p, q, PORT, applied=applied)
            errs.append(str(e.value))
        assert errs[0] == errs[1], (name, errs)


def test_check_refuses_an_entry_2_that_is_not_what_apply_makes(fake):
    """Only the final comparison sees this: Entry 2 differs only at the groups' parcels, with their values, but is not the
    result apply made (the caller's `applied` differs from it at one byte, as an apply that wrote one more would)."""
    pre, post, e2 = archives(fake)
    other = e2[:-1] + bytes([e2[-1] ^ 1])
    with pytest.raises(AssertionError, match="not dsp_opt_port.apply's result"):
        SD.check(pre, post, PORT, applied=other)
    # (a group left out is not in the checked set: its parcel then counts as a stray byte)
    with pytest.raises(AssertionError, match="outside the rewritten parcels"):
        SD.check(pre, post, PORT, without={"g2"})


@pytest.mark.parametrize("size", [0, 1, 5, 16, 17, 40, 64])
def test_differ_is_a_plain_loops_difference(size):
    rnd = random.Random(size)
    a = bytes(rnd.randrange(256) for _ in range(size))
    for flips in (0, 1, 3, size):
        b = bytearray(a)
        for i in rnd.sample(range(size), min(flips, size)):
            b[i] ^= 0x55
        for block in (1, 4, 16, 1 << 16):
            assert SD._differ(a, bytes(b), block) == [i for i in range(size) if a[i] != b[i]]
