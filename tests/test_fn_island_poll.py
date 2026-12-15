"""The FN island's DMA poll bound (fn6b_island.POLL_MAX) and the F0L adopt copy's (fn6b_f0l.ADOPT_POLL).

POLL_MAX is 1,660 DMAC0 reads; the adopt copy keeps its own bound, 3,000, as a literal, so a change of the island's
bound leaves the F0L grow images (Entry 5) as they are. In the island the bound is one immediate: island word 61
(PM 0x92613, ISL_GW's `R2 = POLL_MAX;`), the only word that differs from the island assembled with 3,000.
The island is assembled in a child process (pins-free: no kernel build), so no FN module enters this session."""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOOR = ROOT / "helix-floor/floor"
PATCH_PM = 0x925D6

CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import fn6b_island as B
def words(p):
    B.POLL_MAX = p
    n, syms, pm = B._asm_island(B.KINDS_FN6B, B.F0L_DISP, "B")
    return [int(w) for w in pm.words]
p = B.POLL_MAX
print("R " + json.dumps(dict(poll=p, own=words(p), ref=words(3000))))
"""


def module_int(path, name):
    """`name = <int literal>` at module level in path (None if the value is not a literal)."""
    for n in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            return n.value.value if isinstance(n.value, ast.Constant) else None
    raise AssertionError(f"{path.name}: no {name}")


def island():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_", "FN6"))}
    r = subprocess.run([sys.executable, "-c", CHILD, str(FLOOR)], capture_output=True, text=True, env=env, cwd=FLOOR)
    line = [x for x in r.stdout.splitlines() if x.startswith("R ")]
    assert r.returncode == 0 and line, r.stderr[-3000:]
    return json.loads(line[0][2:])


def test_bounds():
    assert module_int(FLOOR / "fn6b_island.py", "POLL_MAX") == 1660
    assert module_int(FLOOR / "fn6b_f0l.py", "ADOPT_POLL") == 3000, "ADOPT_POLL must be its own literal, 3000"


def test_island_one_word():
    r = island()
    own, ref = r["own"], r["ref"]
    assert r["poll"] == 1660 and len(own) == len(ref) == 99
    diff = [k for k in range(99) if own[k] != ref[k]]
    assert diff == [61], diff
    a, b = ref[61], own[61]
    assert (a >> 32, a & 0xFFFFFFFF) == (b >> 32, 3000) and b & 0xFFFFFFFF == 1660, (hex(a), hex(b))
    assert PATCH_PM + 61 == 0x92613
