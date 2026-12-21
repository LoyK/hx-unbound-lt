#!/usr/bin/env python3
"""DIAGNOSTIC multi-probe variant of nam_floor5d (test image only, HX_LT_DIAG_MULTIPROBE=1):
at the pool flag check (n_chk in nam_multi_kernel.asm), for Model 119 only (R0 == 118 after
n_int's decrement), read the flag word at three candidate pool bases in order and beep the
candidate's code instead of playing:
  21 = flag nonzero at the current POOL_FLAG (0x12A2F7C: kernel base right, data-side fault)
  22 = flag nonzero at POOL_FLAG - 0xA words (the heap-A DM delta)
  23 = flag nonzero at POOL_FLAG - 0xE words (the heap-B delta)
  none nonzero -> the existing code 5 path (beeps 5)
Units: DM words (the kernel's IR_FLAG addressing is in words). The probe jumps via m_fail so
the beep code latches as DCAUSE (first failure since boot beeps, nam_floor5d's convention;
codes 21-23 are free — v3's 11 was removed in v4). Every other slot and every other code path
behave exactly as nam_floor5d. KernelCheck does not apply (NAM_DIAG precedent)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nam_floor5 as n5  # noqa: E402
import nam_floor5d as n5d  # noqa: E402,F401  (its import installs the beep patches on n5.kernel_src)
from nam_floor5d import *  # noqa: E402,F401,F403

_kernel_src = n5d.kernel_src

FLAG_BLOCK = """    R1 = IR_FLAG;
    R1 = R1 + R0;
    I3 = R1;
    R1 = DM(0, I3);
    R1 = PASS R1;
    IF EQ JUMP n_none;"""

PROBE_BLOCK = """    R1 = 118;
    COMP(R0, R1);
    IF NE JUMP mp_keep;
    R1 = IR_FLAG;                       // (multiprobe) slot 119 only: try each candidate base
    R1 = R1 + R0;
    I3 = R1;
    R1 = DM(0, I3);
    R1 = PASS R1;
    IF EQ JUMP mp_c1;
    R0 = 21;
    DM(DIAG) = R0;
    JUMP m_fail;
mp_c1:
    R1 = IR_FLAG;
    R2 = 10;
    R1 = R1 - R2;
    R1 = R1 + R0;                       // R0 is still Model-1 (118) here: no probe above writes it
    I3 = R1;
    R1 = DM(0, I3);
    R1 = PASS R1;
    IF EQ JUMP mp_c2;
    R0 = 22;
    DM(DIAG) = R0;
    JUMP m_fail;
mp_c2:
    R1 = IR_FLAG;
    R2 = 14;
    R1 = R1 - R2;
    R1 = R1 + R0;
    I3 = R1;
    R1 = DM(0, I3);
    R1 = PASS R1;
    IF EQ JUMP n_none;
    R0 = 23;
    DM(DIAG) = R0;
    JUMP m_fail;
mp_keep:
    R1 = IR_FLAG;
    R1 = R1 + R0;
    I3 = R1;
    R1 = DM(0, I3);
    R1 = PASS R1;
    IF EQ JUMP n_none;"""


def kernel_src():
    src = _kernel_src()
    assert src.count(FLAG_BLOCK) == 1, "the n_chk flag block moved: multiprobe patch needs rework"
    return src.replace(FLAG_BLOCK, PROBE_BLOCK)


n5.kernel_src = kernel_src
build, check, Layout, REGIONS3, RIG_BOUNDS, nf = n5.build, n5.check, n5.Layout, n5.REGIONS3, n5.RIG_BOUNDS, n5.nf
