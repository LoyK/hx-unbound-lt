#!/usr/bin/env python3
"""NAM Full's build profile: the debug twin or the release, chosen by one switch, NAM_FN_OVERLAY (fn_overlay.ENV).

Both profiles hold NAM Lite / Pedal captures in the store (LITE): NAM_STORE_LITE=1 (the lite store, AFB's Lite feed, the
lite filter and title) and NAM_LITE_POOL=1 (nam_floor): the Lite kernels the build makes (image L, F0L 13 / 14) read
their capture from the Lite pool the feed fills, not the User IR slots; the images steps' clean stages keep it
(build_floor2.images_stage_env: STAGE_KEEP). stage_full refuses NAM_STORE_LITE without NAM_LITE_POOL and NAM_AFB.
Set: the debug twin. The store's debug ops are in (NAM_STORE_DEBUG=1: nam_store's FEAT_DEBUG in nc_feat, "store_debug"
in the 0x4f `feat` list), NAM_FN_TEST_MODELS=1 is set for the test Model values.
No build step reads NAM_FN_TEST_MODELS yet; the clean stages (fn_run.stage) drop every NAM_* variable but NAM_FULL_A2,
NAM_FN_OVERLAY and the images steps' NAM_LITE_POOL, so a stage that needs the test Model values takes them from
NAM_FN_OVERLAY (debug()), not from this variable.
Unset: the release (NAM_RELEASE=1). No store debug op (nc_feat FEAT_EMMC | FEAT_AFB); every debug op answers -3,
SELECT (op 9) and the Lite pool push (0x4C) too; ARM_WRITES (0x48, with its "WRIT" magic) answers in both, so the release
can arm, write and lock.
NAM_FN_FULL_ONLY=1 (FULL_ONLY_ENV; a flag: any other value is unset): the same profile without LITE (the Full-only
store, Lites in the User IR slots): the Full-only's bytes, the fallback image. It is a selector like NAM_FN_OVERLAY (not
OWNED: the build reads it, it sets nothing itself).

Both profiles have the screen mirror and the lock's FN5 UNLOCK word (0 in the image); neither is part of the profile.
build_floor2.py --full sets exactly these variables, after it has removed every name in OWNED from the caller's
environment.

    debug(env=None)      NAM_FN_OVERLAY set in env (os.environ by default)
    full_only(env=None)  NAM_FN_FULL_ONLY=1 in env: the profile without LITE
    name(env=None)       the profile's name in the build json: "release" / "debug", "-full-only" added for the fallback
    switches(env=None)   the NAM_* variables this profile sets: {name: "1"}
    OWNED                every variable a profile sets (the caller's values never reach a build)
"""
import os

import fn_overlay

LITE = {"NAM_LITE_POOL": "1", "NAM_STORE_LITE": "1"}
DEBUG = dict({"NAM_STORE_DEBUG": "1", "NAM_FN_TEST_MODELS": "1"}, **LITE)
RELEASE = dict({"NAM_RELEASE": "1"}, **LITE)
OWNED = tuple(DEBUG) + tuple(k for k in RELEASE if k not in DEBUG)
FULL_ONLY_ENV = "NAM_FN_FULL_ONLY"


def debug(env=None):
    return bool((os.environ if env is None else env).get(fn_overlay.ENV))


def full_only(env=None):
    return (os.environ if env is None else env).get(FULL_ONLY_ENV) == "1"


def name(env=None):
    return ("debug" if debug(env) else "release") + ("-full-only" if full_only(env) else "")


def switches(env=None):
    prof = dict(DEBUG if debug(env) else RELEASE)
    return {k: v for k, v in prof.items() if k not in LITE} if full_only(env) else prof
