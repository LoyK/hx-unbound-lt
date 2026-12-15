#!/usr/bin/env python3
"""The release FN6c image the FN unit tests run on (test_afb, test_store_emmc, test_store_cmd, test_fn6c_main): this
tree's build_floor2.py --full from the stock .hxf, without the debug overlay. The tests take its Entry 0 bytes and the
addresses its companion json records (LOCK, FN6C) from it, never from an earlier image.

    HX_FN_IMAGE    a release image built with build_floor2.py --full (an .hxf with its <hxf>.fn2.json beside it): used
                   as it is, nothing is built. Set, it must be one (check_image): a missing file or json, a json of
                   another file, another variant or an overlay-on (debug) build fails every test that needs the image
                   (BadImage), never a skip
    HX_FLOOR_HXF   the stock .hxf: the image is built from it once and kept (below); without it (and without
                   HX_FN_IMAGE) the tests that need the image skip (Missing)
    HX_FN_IMAGE_FULL_ONLY=1  HX_FN_IMAGE is the Full-only fallback (NAM_FN_FULL_ONLY=1): lite() takes it (and refuses a lite one)

The kept image: helix-floor/build/fn_test_image/<key>/ (gitignored): the .hxf, its .fn2.json and .live.json. The key
is a hash of the stock .hxf's MD5 and every source file of the build (helix-floor/floor and tools/, the tests and the
caches aside), so a changed source builds it again (a few minutes, on first use only); other keys' folders are removed
then. The build runs with this process's environment minus NAM_* and FN6*, so a test's own settings never reach it:
the image's Full table is the release's blank one whatever this process's NAM_FULL_A2 (a debug build's capture).

    check_image  the checks on an image: its json beside it, VARIANT FN6c, hxf_md5 == the file's, a release build
                 (FN6C.IMAGES.carve.release: the debug build carves no runs)
    path()       the image (.hxf)
    data()       its L6IA bytes
    info()       its companion json (<hxf>.fn2.json)
    entry0()     its Entry 0 (swapped)
    segments()   Entry 0's segments [(address, bytes)]
    lock()       the json's LOCK (the lock module's base, the route addresses it is built with, the ids)
    arm()        the json's FN6C.ARM (the FN6c ARM tail: the info module, the placement)
    lite()       the image's form (ARM lite: the lite store), checked against the release profile's (fn_profile.RELEASE):
                 a test of the release never runs on a Full-only image unnoticed (BadImage) unless HX_FN_IMAGE_FULL_ONLY=1"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.normpath(os.path.join(HERE, "..", "build", "fn_test_image"))
NAME = "Helix_Floor_v3.80.0_NAM_FN6C.hxf"
SOURCES = (os.path.join(TOP, "helix-floor", "floor"), os.path.join(TOP, "tools"))
SKIP_DIRS = ("__pycache__", "auto", ".pytest_cache")
_C = {}


class Missing(Exception):
    """No image and no stock .hxf to build it from (the tests turn this into their SKIP)."""


class BadImage(AssertionError):
    """HX_FN_IMAGE (or a kept image) is not a release FN6c image: a failure, never a skip."""


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def source_key(stock):
    """The cache key: the stock .hxf's MD5 and every build source file's path and bytes."""
    h = hashlib.sha256(f"{md5(stock)}\n".encode())
    for top in SOURCES:
        for d, dirs, files in os.walk(top):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
            for f in sorted(files):
                if f.startswith("test_") or f.endswith((".pyc", ".md")) or f == os.path.basename(__file__):
                    continue
                p = os.path.join(d, f)
                h.update(os.path.relpath(p, TOP).replace(os.sep, "/").encode() + b"\0")
                h.update(open(p, "rb").read())
    return h.hexdigest()[:16]


def build_env(stage):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAM_", "FN6"))}
    env.update(PYTHONUTF8="1", NAM_STAGE_DIR=stage)
    return env


def check_image(hxf, what):
    """hxf is a release FN6c image: its .fn2.json beside it, VARIANT FN6c, the json's hxf_md5 == the file's MD5 and
    FN6C.IMAGES.carve.release true (an overlay-on build records false). BadImage naming `what` and hxf otherwise."""
    if not os.path.isfile(hxf):
        raise BadImage(f"{what}={hxf}: no such file")
    if not os.path.isfile(hxf + ".fn2.json"):
        raise BadImage(f"{what}={hxf}: no {os.path.basename(hxf)}.fn2.json beside it (not a build_floor2.py output)")
    try:
        j = json.load(open(hxf + ".fn2.json"))
    except ValueError as e:
        raise BadImage(f"{what}={hxf}: its .fn2.json is not JSON ({e})")
    if j.get("VARIANT") != "FN6c":
        raise BadImage(f"{what}={hxf}: VARIANT {j.get('VARIANT')!r}, not an FN6c image")
    if j.get("hxf_md5") != md5(hxf):
        raise BadImage(f"{what}={hxf}: its .fn2.json is another file's (hxf_md5 {j.get('hxf_md5')}, the file's "
                       f"{md5(hxf)})")
    release = j.get("FN6C", {}).get("IMAGES", {}).get("carve", {}).get("release")
    if release is not True:
        raise BadImage(f"{what}={hxf}: not a release build (FN6C.IMAGES.carve.release {release!r}: an overlay-on "
                       "build)")
    return j


def _kept(out):
    return os.path.isfile(out) and os.path.isfile(out + ".fn2.json")


def _pid_alive(pid):
    """Whether a process with this pid is running (Windows: OpenProcess and its exit code; elsewhere: signal 0)."""
    if os.name == "nt":
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p
        k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x1000, 0, pid)                  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5            # access denied: it exists
        try:
            code = ctypes.c_uint32()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259     # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:                                        # (PermissionError: it exists)
        return True
    return True


def _lock_pid(lock):
    """The pid its owner wrote into the lock folder, or None (not written yet, or unreadable)."""
    try:
        return int(open(os.path.join(lock, "pid")).read().strip())
    except (OSError, ValueError):
        return None


def _release(key):
    """Remove the build lock of image `key` (already gone is fine: a waiter may have taken a dead owner's)."""
    shutil.rmtree(os.path.join(CACHE, f"{key}.lock"), ignore_errors=True)


def _one_builder(key, out, stale=3900):
    """True once this process holds the build lock of image `key` (a folder beside the image's, with the owner's pid in
    it: one builder at a time, e.g. the workers of a pytest-xdist run; the others wait and then find the kept image:
    False). The lock of an owner that is no longer running (a killed build) is removed at once; any lock older than
    `stale` seconds (the build's timeout and a margin) is removed too, whatever its pid (a killed owner's pid may belong
    to another process by now). A wait says so on stderr."""
    import time
    lock = os.path.join(CACHE, f"{key}.lock")
    os.makedirs(CACHE, exist_ok=True)
    told = False
    while True:
        try:
            os.mkdir(lock)
            try:
                with open(os.path.join(lock, "pid"), "w") as f:
                    f.write(str(os.getpid()))
            except BaseException:
                _release(key)
                raise
            return True
        except FileExistsError:
            pass
        if _kept(out):
            return False
        pid = _lock_pid(lock)
        try:
            if (pid is not None and not _pid_alive(pid) and _lock_pid(lock) == pid) or \
                    time.time() - os.path.getmtime(lock) > stale:
                shutil.rmtree(lock)
                continue
        except OSError:
            pass
        if not told:
            told = True
            print(f"fn_release_image: waiting for the build lock {lock} (owner pid {pid}) to finish or its owner to "
                  "stop", file=sys.stderr, flush=True)
        time.sleep(2)


def _build(stock, key, out):
    tmp = os.path.join(CACHE, f"{key}.tmp{os.getpid()}")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    print(f"    fn_release_image: building the release image {key} (build_floor2.py --full, a few minutes)")
    r = subprocess.run([sys.executable, os.path.join(HERE, "build_floor2.py"), stock, "--full", "-o",
                        os.path.join(tmp, NAME)], env=build_env(os.path.join(tmp, "stage")), cwd=HERE,
                       capture_output=True, text=True, timeout=3600)
    if r.returncode != 0 or not os.path.isfile(os.path.join(tmp, NAME + ".fn2.json")):
        raise AssertionError(f"the release build failed (rc {r.returncode}):\n{r.stdout[-2000:]}\n"
                             f"{r.stderr[-3000:]}")
    shutil.rmtree(os.path.join(tmp, "stage"), ignore_errors=True)
    for f in os.listdir(CACHE):                   # other keys' images (another process's build in progress kept)
        if f != key and ".tmp" not in f and ".lock" not in f:
            shutil.rmtree(os.path.join(CACHE, f), ignore_errors=True)
    if os.path.isdir(os.path.join(CACHE, key)):  # (another process kept it meanwhile)
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        os.replace(tmp, os.path.join(CACHE, key))


def path():
    """The release image's .hxf: HX_FN_IMAGE, else the kept one for this tree (built when absent); check_image'd."""
    if "path" in _C:
        return _C["path"]
    given = os.environ.get("HX_FN_IMAGE")
    if given:
        check_image(given, "HX_FN_IMAGE")
        _C["path"] = given
        return given
    stock = os.environ.get("HX_FLOOR_HXF")
    if not (stock and os.path.isfile(stock)):
        raise Missing("HX_FLOOR_HXF (the stock .hxf the release image is built from) is not set")
    key = source_key(stock)
    out = os.path.join(CACHE, key, NAME)
    if not _kept(out):
        if _one_builder(key, out):
            try:
                if not _kept(out):                    # (another process kept it between the two looks)
                    _build(stock, key, out)
            finally:
                _release(key)
    check_image(out, "the kept image")
    _C["path"] = out
    return out


def data():
    if "data" not in _C:
        sys.path.insert(0, os.path.join(TOP, "tools"))
        import patch_amp as pa
        _C["data"] = pa.load_l6ia_from_any(path())[0]
    return _C["data"]


def info():
    if "info" not in _C:
        _C["info"] = json.load(open(path() + ".fn2.json"))
        assert _C["info"].get("VARIANT") == "FN6c", f"{path()}: not an FN6c image ({_C['info'].get('VARIANT')})"
    return _C["info"]


def entry0():
    if "e0" not in _C:
        sys.path.insert(0, os.path.join(TOP, "tools"))
        import patch_amp as pa
        _C["e0"] = pa.get_entry_swapped(data(), 0)
    return _C["e0"]


def segments():
    """Entry 0's segments [(address, bytes)] (the header's count at byte 16, each segment's (length, address, next))."""
    if "segs" not in _C:
        b = entry0()
        out, off = [], 0x34
        for _ in range(struct.unpack_from("<I", b, 16)[0]):
            slen, dst, nxt = struct.unpack_from("<3I", b, off)
            out.append((dst, bytes(b[off + 12:off + 12 + slen])))
            off = nxt
        _C["segs"] = out
    return _C["segs"]


def lock():
    """The json's LOCK: base, end, wrap, pre, route, shadow, st_add, st_del, st_ins, st_rin, full_pid, engine_pid, own,
    the module's labels (g1n, scan0, hold, ...)."""
    return info()["LOCK"]


def arm():
    """The json's FN6C.ARM: info_module, info_size, tail, end, place, sizes, store, afb, boot_site."""
    return info()["FN6C"]["ARM"]


def lite():
    """The image's form: True for the lite store (ARM lite), False for the Full-only form. It must be the release profile's
    (fn_profile.RELEASE's NAM_STORE_LITE), else BadImage; with HX_FN_IMAGE_FULL_ONLY=1 it must be the Full-only form instead."""
    import fn_profile
    have = bool(arm().get("lite"))
    full_only = os.environ.get("HX_FN_IMAGE_FULL_ONLY") == "1"
    want = False if full_only else fn_profile.RELEASE.get("NAM_STORE_LITE") == "1"
    if have != want:
        form = "lite" if have else "Full-only"
        raise BadImage(f"{path()}: the image is the {form} form, the release profile's is "
                       f"{'Full-only' if not want else 'lite'}" + (" (HX_FN_IMAGE_FULL_ONLY=1 asks for the Full-only fallback)" if full_only else
                       " (set HX_FN_IMAGE_FULL_ONLY=1 to test the Full-only fallback image)"))
    return have
