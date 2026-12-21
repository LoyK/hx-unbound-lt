"""Read the Helix LT's eMMC live (READ ONLY), through the poke, for the Phase 3 store question
(helix-floor/docs/LT_PORT.md): is the LT card at least 0x760000 sectors, and are the sectors past
Line 6's partitions (which end at 0x3b7607 on the LT too, the partition table is word-identical)
blank or in use? There is deliberately NO write path in this tool: no eMMC write address, no write
function. Writes (a manifest probe) come only after a reviewed read-only result.

Needs an LT image with the screen mirror (NAM_SCREEN_MIRROR=1, e.g. Helix_LT_v3.80.0_NAM2_INFO_MIRROR.hxf:
its 0x50 peek/poke channel), HX Edit closed (or the link through HX Edit Unbound's bridge, HX_LINK).
The poke writes RAM only (the stub and its buffer in SDRAM, below); the eMMC is only ever read, by
the firmware's own bounds-checked sector read (READ, the same address as the Floor's:
emmc_read_blocks at 0x1000504c, card struct at 0x10080000, sector count at +0x250).

The transfer window is SDRAM 0x29C00000..0x29C60000 (window base / stub / buffer / end). The
Floor's window (0x29F00000..0x29F60000, as in floor_emmc.py) does NOT work on the LT: measured
2026-12-21 on a real LT running the INFO_MIRROR image, its guard region holds one deterministic
boot header word (0xD5555555 at 0x29F53880), so the pattern check below always refuses there. A
bad-word map of the LT's SDRAM right after boot (every 128 KB peek frame scanned) found this
window's guard, stub and buffer areas pattern-clean, and no live LT literal points into it.
Run the probe soon after a power-on: the LT's boot pattern decays with runtime (a frame that
held 18 non-pattern words just after boot held ~20k single-bit flips after hours), so the guard
check passes only while the unit is fresh; if it refuses, reboot the LT and retry promptly.
The tool runtime-checks the window's top 64 KB, which it never writes: it must still hold the
boot memory-test pattern (0xAAAAAAAA / 0x55555555 words, as on the Floor). If it does not, the
tool refuses to touch the window at all.

  floor_emmc_lt.py sectorcount              the card's sector count (card struct +0x250, copied to
                                            the buffer by a stub: the peek windows only reach SDRAM,
                                            and the card struct is in local SRAM at 0x10080000)
  floor_emmc_lt.py scan [SECTOR ...]        for each, 64 sectors: blank 00 / blank ff / DATA (+md5).
                                            Default: 0x3b7606 (the last partition sector: DATA, a
                                            sanity control), 0x3b7607, 0x3c0000, 0x400000, 0x45fff0
  floor_emmc_lt.py read SECTOR COUNT FILE   COUNT sectors (512 B) from SECTOR into FILE
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import floor_peek  # noqa: E402
import floor_poke  # noqa: E402

PID = 0x424A                        # Helix LT USB PID (the Floor's is 0x4248)
READ = 0x1000504D                   # (buffer, sector, count) -> >= 0 or < 0: emmc_read_blocks, LT = Floor VA
CARD = 0x10080000                   # the eMMC card struct (sector count at +0x250), as on the Floor
COUNT_WORD = CARD + 0x250
WIN = 0x29C00000                    # peek window base (128 KB aligned); see docstring (Floor's 0x29F00000 refuses on LT)
STUB = 0x29C02000
BUF = 0x29C20000                    # the read buffer in the window
END = 0x29C60000                    # the window's end; the top 64 KB (below) is never written
PATTERN = (0x29C50000, END)         # boot-pattern guard region: BUF + MAX*512 ends where it starts
RESULT = STUB + 0x40
PENDING = 0x7FFFFFFF                # the result word before the call: still this afterwards = stub did not run
MAX = (PATTERN[0] - BUF) // 512     # 384 sectors a transfer
assert WIN <= STUB < BUF and BUF + MAX * 512 == PATTERN[0] and PATTERN[1] == END
assert WIN % (1 << 17) == 0 and END <= WIN + floor_peek.FRAME


def stub(sector, count):
    """push {r4, lr}; ldr r0-r3 (buffer, sector, count, READ); blx r3; ldr r1, =RESULT; str r0, [r1];
    pop {r4, pc} (floor_emmc.stub's encoding, with this tool's BUF/RESULT)."""
    code = struct.pack("<12H", 0xB510, 0x4805, 0x4905, 0x4A06, 0x4B06, 0x4798, 0x4906, 0x6008, 0xBD10, 0xBF00, 0xBF00, 0)
    return code + struct.pack("<5I", BUF, sector, count, READ, RESULT)


def card_stub():
    """ldr r0, =COUNT_WORD; ldr r0, [r0]; ldr r1, =BUF; str r0, [r1]; bx lr; nop; literals."""
    code = struct.pack("<6H", 0x4802, 0x6800, 0x4902, 0x6008, 0x4770, 0xBF00)
    return code + struct.pack("<2I", COUNT_WORD, BUF)


class LTProbe:
    """The poke + peek pair for the LT. poke: a floor_poke.Poke (or a test double with write/call/ctl);
    ctl: a shared hx_ctl.HxCtl(pid=PID) session (a Poke of its own is made when poke is not given)."""

    def __init__(self, poke=None, ctl=None):
        self.own = poke is None and ctl is None
        self.ctl = ctl if ctl is not None else getattr(poke, "ctl", None) if poke else None
        if self.ctl is None:
            import hx_ctl
            self.ctl = hx_ctl.HxCtl(pid=PID, timeout=10.0)
        self.poke = poke or floor_poke.Poke(ctl=self.ctl)
        self.checked = False

    def close(self):
        if self.own and self.ctl is not None:
            self.ctl.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def window(self):
        """The peek window at WIN (one USB session, reset to the screen in close, as floor_peek does)."""
        pk = floor_peek.Peek(self.ctl)
        try:
            return pk.window(WIN)
        finally:
            pk.close()

    def check_window(self):
        """Refuse unless the guard region still holds only the boot pattern: if stock LT (or another
        build) uses the window, its top 64 KB will not be the untouched pattern, and nothing is poked."""
        w = self.window()
        pat = w[PATTERN[0] - WIN:PATTERN[1] - WIN]
        words = struct.unpack("<%dI" % (len(pat) // 4), pat)
        if any(x not in (0xAAAAAAAA, 0x55555555) for x in words):
            raise SystemExit(f"the SDRAM window {PATTERN[0]:#x}..{PATTERN[1]:#x} does not hold the boot "
                             "pattern (not free on this unit/build): refusing to poke it, nothing done")
        self.checked = True

    def _call(self, code, pending=False):
        if not self.checked:
            self.check_window()
        self.poke.write(STUB, code)
        if pending:
            self.poke.write(RESULT, struct.pack("<I", PENDING))
        self.poke.call(STUB)
        return self.window()

    def sectorcount(self):
        """The card's sector count: the stub copies the card struct's count word (+0x250) into BUF.
        Read-only: the stub reads firmware memory and writes only our buffer."""
        w = self._call(card_stub())
        return struct.unpack_from("<I", w, BUF - WIN)[0]

    def read(self, sector, count):
        """COUNT sectors from SECTOR through the firmware's READ (bounds-checked against the card:
        a sector past the card's end is an error, never a wrap)."""
        assert count > 0
        out = []
        for k in range(0, count, MAX):
            n = min(MAX, count - k)
            w = self._call(stub(sector + k, n), pending=True)
            res = struct.unpack_from("<i", w, RESULT - WIN)[0]
            if res == PENDING:
                raise SystemExit(f"read {sector + k:#x} x {n}: the stub did not run (no result)")
            if res < 0:
                raise SystemExit(f"read {sector + k:#x} x {n}: error {res} (past the card's end?)")
            out.append(bytes(w[BUF - WIN:BUF - WIN + n * 512]))
        return b"".join(out)

    def scan(self, sectors, n=64):
        """[(sector, kind, md5 hex, first 16 bytes)] for n sectors at each sector: kind is
        "blank 00", "blank ff" or "DATA"."""
        rows = []
        for s in sectors:
            d = self.read(s, n)
            kind = "blank 00" if not any(d) else "blank ff" if d == b"\xff" * len(d) else "DATA"
            rows.append((s, kind, hashlib.md5(d).hexdigest(), d[:16]))
        return rows


DEFAULT_SCAN = (0x3B7606, 0x3B7607, 0x3C0000, 0x400000, 0x45FFF0)


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("sectorcount", "scan", "read"):
        sys.exit(__doc__)
    with LTProbe() as p:
        if a[0] == "sectorcount":
            n = p.sectorcount()
            print(f"card sector count: {n:#x} ({n} sectors, {n * 512} bytes)")
        elif a[0] == "scan":
            sectors = [int(s, 0) for s in a[1:]] or list(DEFAULT_SCAN)
            for s, kind, md5, head in p.scan(sectors):
                print(f"{s:#9x}: {kind:8s} md5 {md5}  first bytes {head.hex()}", flush=True)
        else:
            data = p.read(int(a[1], 0), int(a[2], 0))
            open(a[3], "wb").write(data)
            print(f"{len(data)} bytes")


if __name__ == "__main__":
    main()
