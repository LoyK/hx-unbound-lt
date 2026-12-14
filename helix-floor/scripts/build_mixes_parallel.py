#!/usr/bin/env python3
"""Build the web builder's page mixes with N builds at once; the MD5s are those of the serial `build_floor2.py <stock> --mix all`.

    python build_mixes_parallel.py STOCK.hxf -o OUTDIR [-n 8] [--mix all | A,B,SMLF,...] [--floor DIR] [--keep-stages]

Every mix is its own `build_floor2.py <stock> --mix <mix> -o OUTDIR/<page name>.hxf` process (the serial `--mix all` runs
the same command line for each mix in-process, through fn_run.stage; a process of its own is the more isolated of the two),
with its own stage folder OUTDIR/stages/<mix> (deleted after a good build unless --keep-stages), its own
`<hxf>.build.log` beside the image, and the shell's NAM_* / LOOK_* / FN6* variables removed (the same environment the serial
run gives). The zig cache is the shared one of floor/zig_env.py (HX_ZIG_CACHE, else <worktree>/.zig-cache-global) where the
tree has it. Prints a line per finished mix (MD5, seconds, peak commit of the build's whole process tree on Windows), then
the REFERENCE table of floor-web/floor-worker.js in the page's order, and the wall time. Exit status 1 if a build failed.

    --floor DIR   the helix-floor/floor folder to build from (default: this script's tree)
    -n N          builds at once (default DEFAULT_N)
    --mix         `all` (the page's mixes, build_floor2.page_mixes()), or a comma list; `none` is the plain mix. A listed
                  mix goes through build_floor2.mix_check as in the serial builder (letters in MIX_LETTERS order, so MS is
                  SM; a bad mix is refused) and a mix listed twice is built once

Memory: a build's whole process tree peaks at about 1.2 GB (no F) to 1.6 GB (with F) of commit, so N is limited by cores, not
RAM (16 cores / 32 threads: N = 12 is the fastest measured, 24 is slower). A run is N builds at once: size N to the
cores the machine can spare. Ctrl-C may leave started builds running (on Windows the
builds get it too, and the script waits for its threads first): check for leftover build_floor2 processes."""
import argparse
import concurrent.futures as cf
import hashlib
import os
import subprocess
import sys
import threading
import time

DEFAULT_N = 12          # fastest of 8 / 12 / 16 / 24 on the 24 page mixes with F (wall 384 / 341 / 358 / 553 s)
HERE = os.path.dirname(os.path.abspath(__file__))


class Job:
    """A Windows job object: the processes assigned to it (and their children) have a peak commit it reports. Without
    Windows (or when the API refuses) peak_mb() is None."""

    def __init__(self):
        self.h = None
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes
            self.k = ctypes.WinDLL("kernel32", use_last_error=True)
            self.k.CreateJobObjectW.restype = wintypes.HANDLE
            self.k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            self.k.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                                         ctypes.c_void_p]
            self.h = self.k.CreateJobObjectW(None, None)
            self.ct = ctypes
        except Exception:                                      # noqa: BLE001  (a job is only a measurement)
            self.h = None

    def add(self, proc):
        if self.h:
            self.k.AssignProcessToJobObject(self.h, int(proc._handle))

    def peak_mb(self):
        """Peak commit of the job's processes, MB (JOBOBJECT_EXTENDED_LIMIT_INFORMATION.PeakJobMemoryUsed)."""
        if not self.h:
            return None
        ct = self.ct
        if ct.sizeof(ct.c_void_p) != 8:
            return None
        buf = ct.create_string_buffer(144)                          # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (x64)
        if not self.k.QueryInformationJobObject(self.h, 9, buf, len(buf), None):
            return None
        return ct.c_size_t.from_buffer(buf, 136).value / 2 ** 20    # PeakJobMemoryUsed

    def close(self):
        if self.h:
            self.k.CloseHandle(self.h)


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def parse_mixes(bf, text):
    """The mixes of a --mix value: `all` is the page's; a comma list goes through bf.mix_check (as the serial builder does:
    the letters in order, a bad mix refused) and is de-duplicated after that, in the listed order."""
    if text == "all":
        return bf.page_mixes()
    mixes = []
    for m in text.split(","):
        m = bf.mix_check("" if m == "none" else m)
        if m not in mixes:
            mixes.append(m)
    return mixes


def build_one(floor, bf, stock, outdir, mix, keep_stages):
    """One mix in its own process -> (mix, md5 or None, seconds, peak MB or None, the log's tail on a failure)."""
    out = os.path.join(outdir, bf.mix_file(mix))
    stage = os.path.join(outdir, "stages", mix or "none")
    env = {k: v for k, v in os.environ.items() if not k.startswith(bf.MIX_SHELL)}
    env.update(PYTHONUTF8="1", NAM_STAGE_DIR=stage)
    job, t = Job(), time.time()
    with open(out + ".build.log", "w", encoding="utf-8") as log:
        p = subprocess.Popen([sys.executable, os.path.join(floor, "build_floor2.py"), stock, "--mix", mix or "none", "-o", out],
                             env=env, cwd=floor, stdout=log, stderr=subprocess.STDOUT)
        job.add(p)
        rc = p.wait()
    peak, secs = job.peak_mb(), time.time() - t
    job.close()
    if rc != 0 or not os.path.isfile(out):
        tail = open(out + ".build.log", encoding="utf-8", errors="replace").read()[-1500:]
        return mix, None, secs, peak, f"rc {rc}: {tail}"
    if not keep_stages:
        import shutil
        shutil.rmtree(stage, ignore_errors=True)
    return mix, md5(out), secs, peak, ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stock")
    ap.add_argument("-o", dest="outdir", required=True)
    ap.add_argument("-n", type=int, default=DEFAULT_N)
    ap.add_argument("--mix", default="all")
    ap.add_argument("--floor", default=os.path.normpath(os.path.join(HERE, "..", "floor")))
    ap.add_argument("--keep-stages", action="store_true")
    a = ap.parse_args(argv)
    floor, outdir, stock = os.path.abspath(a.floor), os.path.abspath(a.outdir), os.path.abspath(a.stock)
    sys.path.insert(0, floor)
    import build_floor2 as bf                                    # (its page_mixes / mix_file / MIX_SHELL)
    mixes = parse_mixes(bf, a.mix)
    os.makedirs(outdir, exist_ok=True)
    t0, rows, bad = time.time(), {}, []
    lock = threading.Lock()
    print(f"build_mixes_parallel: {len(mixes)} mixes, {a.n} at once, from {floor}", flush=True)
    with cf.ThreadPoolExecutor(max_workers=a.n) as pool:
        futs = [pool.submit(build_one, floor, bf, stock, outdir, m, a.keep_stages) for m in mixes]
        for f in cf.as_completed(futs):
            mix, digest, secs, peak, why = f.result()
            with lock:
                if digest:
                    rows[mix] = digest
                    print(f'  "{mix}": "{digest}",   ({secs:.0f} s' + (f", peak {peak / 1024:.1f} GB" if peak else "") + ")",
                          flush=True)
                else:
                    bad.append(mix)
                    print(f'  "{mix}": FAILED ({secs:.0f} s) {why}', flush=True)
    print("\nvar REFERENCE = {")
    print("\n".join(f'  "{m}": "{rows[m]}",' for m in mixes if m in rows) + "\n};")
    print(f"build_mixes_parallel: {len(rows)} built, {len(bad)} failed, wall {time.time() - t0:.0f} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
