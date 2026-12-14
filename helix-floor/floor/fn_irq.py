"""Interrupts off around a few stores, for the FN kernels' sasm text (as stock's sw:0012ca2a / sw:0012ca42: keep
IRPTEN's state, clear it, later set it again only if it was set)."""

IRPTEN = 0x1000                          # MODE1: global interrupt enable (stock masks with it: sw:0012ca2a / 0012ca42)

# Uses R7, R8 (R8 = IRPTEN as it was until irq_back); the NOP covers MODE1's effect latency before the first protected
# store.
IRQ_OFF = ("    R8 = MODE1;\n    R7 = IRPTEN;\n    R8 = R8 AND R7;                     // R8 = IRPTEN as it was\n"
           "    BIT CLR MODE1 IRPTEN;\n    NOP;\n")


def irq_back(label):
    """Sets IRPTEN again if it was set when IRQ_OFF ran; `label` is the local label the clear case jumps to."""
    return f"    R8 = PASS R8;\n    IF EQ JUMP {label};                // it was clear: leave it clear\n" \
           f"    BIT SET MODE1 IRPTEN;\n{label}:\n"
