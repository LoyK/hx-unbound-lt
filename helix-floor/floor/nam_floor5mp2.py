#!/usr/bin/env python3
"""DIAGNOSTIC multi-probe v2 variant of nam_floor5d (test image only, HX_LT_DIAG_PROBE2=1):
at the pool flag check (n_chk), for Model 119 only (R0 == 118 after n_int's decrement), walk
the flag+sig checks and beep the outcome instead of playing (via m_fail's latch, nam_floor5d's
convention; every other slot keeps the production flag+sig path unchanged, mp2_keep):
  flag[118] at POOL_FLAG == 0              -> the existing code 5 path (n_none)
  flag != 0, TOP sig (0.5 / 3.0 / 1871/1024 at DM(0/-2/-4, I3)) ok at POOL_TOP+(118<<11) -> 24
  sig fails there but ok one word higher (POOL_TOP+1) -> 27 (manager places uploads +1 word)
  both sigs fail -> neighbour flag word at POOL_FLAG+125 (kernel index for Model 126):
      != 0 -> 21 (identity flags: index i holds number i+1, so +125 = number 126's flag, fed;
      data absent at kernel tops)
      == 0 -> 29 (+1-word placement pattern: index i holds number i, so +125 = blocked number
      125's flag, never fed; data also not at the +1 top probed above)
Units: DM words (the kernel's IR_FLAG addressing is in words). R0 (Model-1 == 118) is preserved
across all stages (only R1/R2/I3/F2/F3/R7 are clobbered; the sig check is the shared mp2_sig
subroutine, R7 = top adjust in, 1/0 out). The -0xA/-0xE-word delta cascade of v1 is dropped:
flag[118] at +0 is nonzero (v1 proved it), so a coherent base shift is already excluded at the
flag stage. KernelCheck does not apply (NAM_DIAG precedent: the probe reads DM words the
simulator does not populate with pool data)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nam_floor5 as n5  # noqa: E402
import nam_floor5d as n5d  # noqa: E402,F401  (beep patches on n5.kernel_src)
from nam_floor5d import *  # noqa: E402,F401,F403

_kernel_src = n5d.kernel_src

FLAG_BLOCK = """    R1 = IR_FLAG;
    R1 = R1 + R0;
    I3 = R1;
    R1 = DM(0, I3);
    R1 = PASS R1;
    IF EQ JUMP n_none;
    R1 = LSHIFT R0 BY 11;
    R2 = IR_TOP;
    R1 = R1 + R2;
    I3 = R1;
    F2 = DM(0, I3);
    F3 = 0.5;
    COMP(F2, F3);
    IF NE JUMP n_none;
    F2 = DM(-2, I3);
    F3 = 3.0;
    COMP(F2, F3);
    IF NE JUMP n_none;
    F2 = DM(-4, I3);
    F3 = 1.8271484375;                  // 1871 / 1024
    COMP(F2, F3);
    IF NE JUMP n_none;"""


def _beep(code):
    return [f"    R0 = {code};",
            "    DM(DIAG) = R0;",
            "    JUMP m_fail;"]


def _sigcall(adjust, fail_label):
    """Shared sig check at IR_TOP + adjust + (R0<<11): R7 in = adjust (words), out 1 ok / 0 fail."""
    return [f"    R7 = {adjust};",
            "    CALL mp2_sig;",
            "    R7 = PASS R7;",
            f"    IF EQ JUMP {fail_label};"]


def _flagidx(idx, zero_label):
    """Flag word at IR_FLAG + idx (absolute kernel index, for the neighbour reads)."""
    return ["    R1 = IR_FLAG;",
            f"    R2 = {idx};",
            "    R1 = R1 + R2;",
            "    I3 = R1;",
            "    R1 = DM(0, I3);",
            "    R1 = PASS R1;",
            f"    IF EQ JUMP {zero_label};"]


SIG_SUB = """mp2_sig:
    R1 = LSHIFT R0 BY 11;
    R2 = IR_TOP;
    R1 = R1 + R2;
    R1 = R1 + R7;
    I3 = R1;
    F2 = DM(0, I3);
    F3 = 0.5;
    COMP(F2, F3);
    IF NE JUMP mp2_sigbad;
    F2 = DM(-2, I3);
    F3 = 3.0;
    COMP(F2, F3);
    IF NE JUMP mp2_sigbad;
    F2 = DM(-4, I3);
    F3 = 1.8271484375;
    COMP(F2, F3);
    IF NE JUMP mp2_sigbad;
    R7 = 1;
    RTS;
mp2_sigbad:
    R7 = 0;
    RTS;"""

PROBE2_BLOCK = "\n".join(
    ["    R1 = 118;",
     "    COMP(R0, R1);",
     "    IF NE JUMP mp2_keep;",
     "    R1 = IR_FLAG;",
     "    R1 = R1 + R0;",
     "    I3 = R1;",
     "    R1 = DM(0, I3);",
     "    R1 = PASS R1;",
     "    IF EQ JUMP n_none;"] +
    _sigcall(0, "mp2_s1") +
    _beep(24) +
    ["mp2_s1:"] +
    _sigcall(1, "mp2_nb") +
    _beep(27) +
    ["mp2_nb:"] +
    _flagidx(125, "mp2_n125z") +
    _beep(21) +
    ["mp2_n125z:"] +
    _beep(29) +
    [SIG_SUB,   # (the subroutine sits here: every path above jumps away)
     "mp2_keep:"] +
    FLAG_BLOCK.split("\n"))


def kernel_src():
    src = _kernel_src()
    assert src.count(FLAG_BLOCK) == 1, "the n_chk flag+sig block moved: probe2 patch needs rework"
    return src.replace(FLAG_BLOCK, PROBE2_BLOCK)


n5.kernel_src = kernel_src
build, check, Layout, REGIONS3, RIG_BOUNDS, nf = n5.build, n5.check, n5.Layout, n5.REGIONS3, n5.RIG_BOUNDS, n5.nf
