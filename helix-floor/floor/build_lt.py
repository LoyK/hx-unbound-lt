#!/usr/bin/env python3
"""Build the Helix LT V10b image: the README's LT environment in one command.

usage: python helix-floor/floor/build_lt.py <stock Helix LT .hxf> [-o out.hxf] [--full] [more build_floor2 flags]

Sets the V10b feature environment (README.md, "Build") and runs build_floor2.py with --lt.
The stock file is your own Line 6 Helix_LT_v3.80.0_0x7d01f5efb.hxf.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = {
    "LOOK_COMPILE": "1",
    "NAM_TABLES_SDRAM": "1", "NAM_STORE_CMD": "1", "NAM_STORE_EMMC": "1",
    "NAM_STORE_LITE": "1", "NAM_LITE_POOL": "1", "NAM_STORE_TITLE": "1", "NAM_RELEASE": "1",
    "NAM_SCREEN_MIRROR": "1", "NAM_DSP_METER": "1", "NAM_FOCUS_VIEW": "1", "NAM_EMMC_ART": "1",
    "NAM_SPLASH": str(HERE / "splash" / "unbound_boot_lt.png"),
    "NAM_NAMES": str(HERE.parent / "names" / "real_names.csv"),
    "NAM_BLOCK_LOOK": "1", "NAM_BRIDGE_PORT": "1", "NAM_IR_FILTER": "1",
    "NAM_PEDAL": "1", "NAM_PAIR": "1", "NAM_NOSENT": "1", "NAM_LAYERS": "1",
    "NAM_DSP_COST": "3250", "NAM_LB_B0": "2",
    "NAM_AMP_LIST": "1", "NAM_VIOLET": "1", "NAM_VERSION_KNOB": "1", "NAM_LOOK": "1",
    "NAM_TUNER_TRAILS": "1", "METRONOME": "1", "BROWSE": "1",
}


def build_env():
    assert Path(ENV["NAM_SPLASH"]).is_file(), ENV["NAM_SPLASH"]
    assert Path(ENV["NAM_NAMES"]).is_file(), ENV["NAM_NAMES"]
    env = dict(os.environ, PYTHONUTF8="1", **ENV)
    for k in ("NAM_CLK_STOP", "NAM_ART", "NAM_FULL_NOTE"):  # --lt refuses / asserts on these from the shell
        env.pop(k, None)
    return env


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    args = [sys.executable, str(HERE / "build_floor2.py"), *sys.argv[1:]]
    if "--lt" not in sys.argv[1:]:
        args.append("--lt")
    return subprocess.run(args, env=build_env()).returncode


if __name__ == "__main__":
    raise SystemExit(main())
