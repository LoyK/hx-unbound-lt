#!/usr/bin/env python3
"""The browser builder's reference builds (floor-web/floor-worker.js REFERENCE): rebuild every mix on a PC and write
their MD5s, and the fingerprint of the files the builds read (INPUTS_SHA256), into the worker.

  python builder_references.py STOCK.hxf [--out DIR] [--check]   build all 40 mixes from the stock Floor 3.80.0 file
                                                                  (into DIR, default build/references); --check only
                                                                  compares them with the table and writes nothing
  python builder_references.py --check                            only check that the fingerprint is current

A mix is built as the table says: build_floor2.py with the worker's environment (BASE_ENV, the toggles' TOGGLE_ENV,
the DSP rewrites, NAM_SPLASH for S; V is the "live" toggle), and stage_look.py for L on the same mix built without L. The fingerprint covers every file the
worker fetches (SOURCES, NAMES_CSV, SPLASH, read from the worker itself) and build_floor2.py, with git's line endings,
and the worker's BASE_ENV and TOGGLE_ENV; tests/test_floor_web_build.py fails when it no longer matches, as the table is then stale."""
import hashlib
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORKER = os.path.join(ROOT, "floor-web", "floor-worker.js")
FLOOR = os.path.join(ROOT, "helix-floor", "floor")
sys.path.insert(0, os.path.join(ROOT, "tools"))


def worker_text():
    return open(WORKER, encoding="utf-8").read()


def block(text, name):
    return text.split(f"var {name}")[1].split("};" if name != "SOURCES" else "];")[0]


def inputs(text=None):
    """Every file the browser build reads, relative to the repository root (as the worker fetches them)."""
    text = text or worker_text()
    files = re.findall(r'"([\w/.-]+)"', block(text, "SOURCES"))
    files += [re.search(rf'var {n} = "([^"]+)"', text).group(1) for n in ("NAMES_CSV", "SPLASH")]
    return files


def env_of(text=None):
    text = text or worker_text()
    base = dict(re.findall(r'(\w+): "([^"]*)"', block(text, "BASE_ENV")))
    toggles = {k: dict(re.findall(r'(\w+): "([^"]*)"', v))
               for k, v in re.findall(r'(\w+): \{([^}]*)\}', block(text, "TOGGLE_ENV"))}
    return base, toggles


def git_content(data):
    """The file as git stores it (a Windows checkout has CRLF in text files; GitHub Pages and CI have LF)."""
    return data if b"\0" in data[:8000] else data.replace(b"\r\n", b"\n")


PC_ROUTE = ["helix-floor/floor/build_floor2.py"]     # (the references' own route; the browser runs its stages itself)


def fingerprint(text=None):
    text = text or worker_text()
    h = hashlib.sha256()
    for rel in sorted(set(inputs(text) + PC_ROUTE)):
        h.update(rel.encode() + b"\0" + hashlib.sha256(git_content(open(os.path.join(ROOT, rel), "rb").read())).digest())
    base, toggles = env_of(text)
    h.update(repr((sorted(base.items()), sorted((k, sorted(v.items())) for k, v in toggles.items()))).encode())
    return h.hexdigest()


def recorded(text=None):
    text = text or worker_text()
    ref = dict(re.findall(r'"([SPMNLV]*)": "([0-9a-f]{32})"', block(text, "REFERENCE")))
    m = re.search(r'var INPUTS_SHA256 = "([0-9a-f]{64})"', text)
    return ref, m and m.group(1)


def mixes():
    out = [""]
    for c in "SPMN":                                   # the worker's order: S P M N, then L and V (both need M)
        out += [m + c for m in out]
    out += [m + "L" for m in out if "M" in m]
    return out + [m + "V" for m in out if "M" in m]    # (each L mix after its base: MLV after MV)


def payload(path):
    import struct
    import hxf
    ch = {c: b for c, p, s, b in hxf._chunks(open(path, "rb").read())}
    return struct.unpack(">I", ch[b"HEAD"][16:20])[0], ch[b"HEAD"][20:36].hex()


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def build(stock, mix, out_dir, log):
    """One mix, as the table says (build_floor2.py, the worker's environment); returns the .hxf's path."""
    out = os.path.join(out_dir, "Helix_Floor_v3.80.0_UNBOUND" + (f"_{mix}" if mix else "") + ".hxf")
    if "L" in mix:
        base = os.path.join(out_dir, f"Helix_Floor_v3.80.0_UNBOUND_{mix.replace('L', '')}.hxf")   # (built before: mixes())
        argv = [os.path.join(FLOOR, "stage_look.py"), base, out, "--donor", stock]
        env = {k: v for k, v in os.environ.items() if not k.startswith("NAM_")}
    else:
        base_env, toggles = env_of()
        env = {k: v for k, v in os.environ.items() if not k.startswith("NAM_")}
        env.update(base_env, NAM_DSP_OPT="1")
        for letter, name in (("P", "pedal"), ("M", "meter"), ("N", "names"), ("V", "live")):
            if letter in mix:
                env.update(toggles[name])
        if "N" in mix:
            env["NAM_NAMES"] = os.path.join(ROOT, re.search(r'var NAMES_CSV = "([^"]+)"', worker_text()).group(1))
        if "S" in mix:
            env["NAM_SPLASH"] = os.path.join(ROOT, re.search(r'var SPLASH = "([^"]+)"', worker_text()).group(1))
        argv = [os.path.join(FLOOR, "build_floor2.py"), stock, "-o", out]
    r = subprocess.run([sys.executable, *argv], cwd=ROOT, capture_output=True, text=True, env={**env, "PYTHONUTF8": "1"})
    log.write(f"===== {mix or '(none)'}\n{r.stdout}{r.stderr}\n")
    if r.returncode:
        sys.exit(f"mix {mix!r} failed:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    return out


def write(ref, fp):
    text = open(WORKER, encoding="utf-8", newline="").read()     # (keeps the checkout's line endings)
    head, rest = text.split("var REFERENCE", 1)
    table, tail = rest.split("};", 1)
    table = re.sub(r'"([SPMNLV]*)": "[0-9a-f]{32}"', lambda m: f'"{m.group(1)}": "{ref[m.group(1)]}"', table)
    nl = "\r\n" if "\r\n" in table else "\n"
    have = set(re.findall(r'"([SPMNLV]*)": "', table))
    table = table.rstrip(" ") + "".join(f'  "{m}": "{ref[m]}",{nl}' for m in ref if m not in have)   # (a new toggle's mixes)
    tail = re.sub(r'var INPUTS_SHA256 = "[0-9a-f]{64}"', f'var INPUTS_SHA256 = "{fp}"', tail, count=1)
    open(WORKER, "w", encoding="utf-8", newline="").write(head + "var REFERENCE" + table + "};" + tail)


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stock", nargs="?")
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "references"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    check, stock = a.check, a.stock and os.path.abspath(a.stock)
    ref, fp = recorded()
    now = fingerprint()
    if not stock:
        if not check:
            ap.error("give the stock Helix_Floor_v3.80.0_0x7d01f5efb.hxf (or --check alone)")
        if fp != now:
            sys.exit(f"the build inputs changed (fingerprint {now}, recorded {fp}): regenerate the references with "
                     "python helix-floor/scripts/builder_references.py <stock .hxf>")
        print("fingerprint current")
        return
    out_dir = os.path.abspath(a.out)
    os.makedirs(out_dir, exist_ok=True)
    new = {}
    with open(os.path.join(out_dir, "builds.log"), "w", encoding="utf-8") as log:
        for mix in mixes():
            t = time.time()
            path = build(stock, mix, out_dir, log)
            new[mix] = md5(path)
            size, pmd5 = payload(path)
            same = "same" if ref.get(mix) == new[mix] else f"was {ref.get(mix)}"
            print(f"{mix or '(none)':6} {new[mix]}  {os.path.getsize(path):>9} bytes  payload {size} md5 {pmd5}  "
                  f"{time.time() - t:5.1f} s  {same}", flush=True)
    if check:
        bad = [m for m in new if new[m] != ref.get(m)]
        if bad or fp != now:
            sys.exit(f"stale: mixes {bad}, fingerprint {'ok' if fp == now else 'changed'}")
        print("references current")
        return
    write(new, now)
    print(f"wrote {len(new)} references and INPUTS_SHA256 {now} into floor-web/floor-worker.js")


if __name__ == "__main__":
    main()
