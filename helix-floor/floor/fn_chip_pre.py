"""The unit-measured pre-modify wrap of the 21469 (FULLNAM1 read A, 2026-12-05), as a function for the SHARC simulator.

Not imported: fn6a_images._load_chip_pre() compiles `_chip_pre` from this file's source with `ssim` (the simulator
module) and `CHIP_MOVED` (the list it appends the moved accesses to) as its globals, so that no module patches
ssim.Sim.pre process-wide (the Full kernel's simulator rig does that on purpose; the bare Lite rig chooses per instance).
"""


def _chip_pre(self, i, step, scale=None):
    """A pre-modify address as the 21469 forms it (measured on the unit, FULLNAM1 read A, 2026-12-05): with L != 0
    it is put back into the circular buffer by one length, as a post-modify is, whatever MODE1 CBUFEN says (the
    layer hook, CBUFEN clear, read its deadline through I4 with the core's L4 = 256 and got a head-ring word, so
    every first PLAY block tripped at layer 0). ssim's strict mode left pre-modify addresses alone."""
    if scale is None:
        scale = 4 if self.byte_mode else 1
    lin = v = (self.u[0x10 + i] + ssim.s32(step) * scale) & 0xFFFFFFFF
    b, ln = self.u[0x40 + i], self.u[0x30 + i]
    if ln:
        if v >= b + ln:
            v -= ln
        elif v < b:
            v += ln
    if v != lin:
        CHIP_MOVED.append((self.pc, i, lin, v))
    return v & 0xFFFFFFFF
