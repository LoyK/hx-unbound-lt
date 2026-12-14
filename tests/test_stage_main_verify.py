"""stage_main.verify's self-checks stay under the flag of the module they check. A check moved under another module's
flag still passes every build and silently stops running for the others (the Focus View reader's DSP-meter patches
were once checked only for builds with per-block looks). Building a real image to corrupt costs the whole staged
pipeline, so this reads the code instead."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "helix-floor" / "floor" / "stage_main.py"


def flag_of(node, parents):
    """The name tested by the nearest `if NAME:` around node in verify()."""
    for p in reversed(parents):
        if isinstance(p, ast.If) and isinstance(p.test, ast.Name):
            return p.test.id
    return None


def test_each_module_check_sits_under_its_own_flag():
    verify = next(n for n in ast.walk(ast.parse(SRC.read_text(encoding="utf-8")))
                  if isinstance(n, ast.FunctionDef) and n.name == "verify")
    seen = {}

    def walk(node, parents):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Assert) and isinstance(child.msg, ast.Constant):
                seen[child.msg.value] = flag_of(child, parents)
            walk(child, parents + [child])
    walk(verify, [])
    assert seen["Focus View eMMC reader"] == "fe"
    assert seen["Focus View eMMC reader's patches in the DSP meter"] == "fe"
    assert seen["block-look module"] == "blk"
