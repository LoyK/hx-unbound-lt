"""NAM A2 Full on Helix LT: the LT AFB accepts the editor's Floor-structured raw payload.

The editor always converts a capture with the Floor value map (its W[2] is the Floor table's sum). The LT built-in
table's sum differs by nam_afb.W2_DELTA_LT; verify_merge must accept that W[2], store the LT sum in the merge buffer
and still refuse a bad W[2] or a bad rolling run. Both LT AFB variants run their committed bytes in Unicorn.
"""
import os
import random
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FLOOR = ROOT / "helix-floor" / "floor"


def _subprocess(mode, *args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(Path(__file__).resolve()), mode, *map(str, args)],
                          capture_output=True, text=True, env=env)


def _floor_raw(path):
    os.environ.pop("NAM_LT", None)
    os.environ.pop("NAM_FULL_A2", None)
    sys.path.insert(0, str(FLOOR))
    import nam_full_raw as R
    rng = random.Random(8)
    table = R._table([rng.uniform(-.5, .5) for _ in range(R.N_WEIGHTS)])
    vm = R.value_map()
    raw = struct.pack("<%dI" % R.RAW_WORDS, *([table[i] for i in vm.floats] + [table[i] for i in vm.ints]))
    Path(path).write_bytes(raw)


def _check(raw_path):
    os.environ["NAM_LT"] = "1"
    os.environ.pop("NAM_FULL_A2", None)
    sys.path.insert(0, str(FLOOR))
    import nam_afb as A
    import nam_full_raw as R
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
    from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R5, UC_ARM_REG_R11, UC_ARM_REG_SP, UC_ARM_REG_LR,
                                   UC_ARM_REG_PC)

    vals = list(struct.unpack("<%dI" % R.RAW_WORDS, Path(raw_path).read_bytes()))
    vm = R.value_map()
    tab = A.tables()
    lt_tpl = tab["builtin"]
    assert (sum(lt_tpl[3:]) & R.M32) == lt_tpl[2]

    def merged_of(v):
        out = list(lt_tpl)
        for j, i in enumerate(vm.floats):
            out[i] = v[j]
        for j, i in enumerate(vm.ints):
            out[i] = v[R.N_FLOATS + j]
        return out

    w2_at = R.N_FLOATS + vm.ints.index(2)
    w2_floor = vals[w2_at]
    merged = merged_of(vals)
    sum_lt = sum(merged[3:]) & R.M32
    assert ((w2_floor - sum_lt) & R.M32) == A.W2_DELTA_LT == 0x968

    lock = dict(scan0=0x1110, cens1=0x1120, getm=0x1130, setm=0x1140, map=0x1150, hold=0x1160, shadow=0x1170)

    def verify(module, syms, words):
        base = 0x10000000
        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        mu.mem_map(base, 0x200000)
        mu.mem_write(base, module)
        buf_va, ret_va, stack_va = base + 0x100000, base + 0x1FE000, base + 0x1FF000
        mu.mem_write(buf_va, struct.pack("<%dI" % R.TABLE_WORDS, *words))
        mu.mem_write(ret_va, b"\x70\x47")

        def stop(uc, addr, size, _):
            if (addr & ~1) == ret_va:
                uc.emu_stop()

        mu.hook_add(UC_HOOK_CODE, stop, begin=ret_va, end=ret_va + 1)
        mu.reg_write(UC_ARM_REG_R5, buf_va)
        mu.reg_write(UC_ARM_REG_R11, base + syms["afb_data"])
        mu.reg_write(UC_ARM_REG_SP, stack_va)
        mu.reg_write(UC_ARM_REG_LR, ret_va | 1)
        mu.emu_start((base + syms["verify_merge"]) | 1, 0, count=2_000_000)
        assert (mu.reg_read(UC_ARM_REG_PC) & ~1) == ret_va
        out = list(struct.unpack("<%dI" % R.TABLE_WORDS, bytes(mu.mem_read(buf_va, 4 * R.TABLE_WORDS))))
        return mu.reg_read(UC_ARM_REG_R0) & R.M32, out

    for lite in (False, True):
        module = A.build(lock, template=lt_tpl, lite=lite)
        syms = A.load(lite)[1]
        res, out = verify(module, syms, merged)
        assert res == 0, (lite, hex(res))
        want = list(merged)
        want[2] = sum_lt
        assert out == want and (sum(out[3:]) & R.M32) == out[2]

        native = list(merged)
        native[2] = sum_lt
        res, out = verify(module, syms, native)
        assert res == 0 and out == native, (lite, hex(res))

        bad = list(merged)
        bad[2] = (w2_floor + 1) & R.M32
        res, out = verify(module, syms, bad)
        assert res == 0x202 and out == bad, (lite, hex(res))

        raw2 = list(vals)
        raw2[vm.floats.index(tab["roll"][0][0])] = (raw2[vm.floats.index(tab["roll"][0][0])] + 1) & R.M32
        raw2[w2_at] = (w2_floor + 1) & R.M32
        res, _ = verify(module, syms, merged_of(raw2))
        assert res == 0x203, (lite, hex(res))


def test_lt_afb_accepts_editor_floor_raw(tmp_path):
    pytest.importorskip("unicorn")
    raw = tmp_path / "raw.bin"
    r = _subprocess("floor", raw)
    assert r.returncode == 0, r.stdout + r.stderr
    r = _subprocess("check", raw)
    assert r.returncode == 0, r.stdout + r.stderr


def test_lt_afb_bins_match_sources():
    r = subprocess.run([sys.executable, str(FLOOR / "nam_afb.py"), "--check"],
                       capture_output=True, text=True, env=dict(os.environ, NAM_LT="1", PYTHONUTF8="1"))
    assert r.returncode == 0, r.stdout + r.stderr


if __name__ == "__main__":
    if sys.argv[1] == "floor":
        _floor_raw(sys.argv[2])
    else:
        _check(sys.argv[2])
