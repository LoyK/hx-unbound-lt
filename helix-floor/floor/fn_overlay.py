#!/usr/bin/env python3
"""The FN kernel's debug overlay: a local folder, outside the repository, named by the environment variable
NAM_FN_OVERLAY.

Unset (the release build): the FN kernel's debug runs (nam_full_floor.READER_N / POKE_N, nam_full2_floor's pk_tgt) are
same-length fills, `JUMP pk_no;` then NOPs, so every other label keeps its address. Set: it must name an existing
folder, and the kernel takes those runs' texts from the modules there (nam_floor5k.py, fn_debug_kernel.py). A module
the debug build needs and the folder lacks stops the build with its file name: a debug build never falls back to the
release kernel.

The build's clean stages (fn_run.stage) keep NAM_FN_OVERLAY, as they keep NAM_FULL_A2 (their environment filters), so
every kernel a build assembles is of the same kind; fn_run drops the overlay's modules with the repo's after a stage.

    path()      the overlay folder, or None (unset); SystemExit if it names no folder
    debug()     path() is not None
    load(name)  the module `name` from that folder only (its file <name>.py), SystemExit naming a missing file; the
                folder never stays on sys.path
"""
import importlib.util
import os
import sys

ENV = "NAM_FN_OVERLAY"


def path():
    p = os.environ.get(ENV)
    if not p:
        return None
    if not os.path.isdir(p):
        raise SystemExit(f"{ENV}={p}: not a folder (the FN debug overlay; unset it for the release build)")
    return os.path.abspath(p)


def debug():
    return path() is not None


def load(name):
    p = path()
    if p is None:
        raise SystemExit(f"fn_overlay.load({name!r}): {ENV} is not set (the release build has no debug texts)")
    f = os.path.join(p, name + ".py")
    if not os.path.isfile(f):
        raise SystemExit(f"{ENV}={p}: {name}.py is missing (the FN debug build needs it from the overlay)")
    m = sys.modules.get(name)
    if m is not None:
        have = os.path.normcase(os.path.abspath(getattr(m, "__file__", "") or ""))
        if have != os.path.normcase(f):
            raise SystemExit(f"{name} is already imported from {have}, not from the overlay {p}")
        return m
    spec = importlib.util.spec_from_file_location(name, f)
    m = importlib.util.module_from_spec(spec)
    saved = list(sys.path)
    sys.modules[name] = m
    try:
        spec.loader.exec_module(m)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    finally:
        sys.path[:] = saved
    return m
