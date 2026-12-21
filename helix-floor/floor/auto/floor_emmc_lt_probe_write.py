"""Phase 3a: the LT eMMC WRITE probe (deliberately separate from the read-only floor_emmc_lt.py,
which stays read-only). Writes ONE known 4 KB pattern to the manifest sectors (0x45fff0..0x45fff7,
measured blank twice from fresh boots 2026-12-21), reads it back through the firmware's READ,
compares, then writes zeros and verifies all-zero. This proves the LT write path end-to-end before
anything depends on it (an `mf` in the 0x4f reply, then the 0x13 store). NOT YET RUN ON DEVICE.

Needs an LT image with the screen mirror (Helix_LT_v3.80.0_NAM2_INFO_MIRROR.hxf), HX Edit closed.

Safety asserts, all BEFORE any eMMC write (the poke writes used to read are RAM-only):
  1. the SDRAM window guard is clean (floor_emmc_lt.LTProbe.check_window: run fresh after boot;
     a dirty/refused guard means power-cycle the LT and retry promptly, never poke anyway);
  2. the card's sector count, re-read here, is >= 0x45fff8 (the manifest range inside the card);
  3. the manifest sectors currently read back all-zero (any non-zero byte: refuse, nothing written);
  4. the write range is clamped to exactly [0x45fff0, +8) sectors by construction.
Flow: upload the pattern to the window buffer, call the firmware WRITE (0x10005194, bounds-checked
in firmware), read back and byte-compare. On mismatch: print FAIL, leave the bytes on the card for
inspection (do NOT auto-zero), exit nonzero. On match: write zeros, read back, verify all-zero.

The pattern (deterministic): word i of sector s (s 0..7, i 0..127) is 0x4C540000 | (s << 8) | i
("LT" magic in the top half-word), little-endian. Its MD5 is printed before writing.

  floor_emmc_lt_probe_write.py [--dry-run]     dry-run: asserts 1-3 + the plan, writes nothing

Device run order (fresh boot = power-cycle, then promptly):
  1. recovery stock LT file at hand and rehearsed; preset 1A (or any non-NAM preset); HX Edit closed.
  2. python auto/floor_emmc_lt.py sectorcount     (expect 0x720000; re-read inside this tool too)
  3. python auto/floor_emmc_lt_probe_write.py --dry-run
  4. python auto/floor_emmc_lt_probe_write.py    (real run; abort criteria: any FAIL/refusal print)
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import floor_emmc_lt as le  # noqa: E402

WRITE = 0x10005195                    # (buffer, sector, count) -> >= 0 or < 0: emmc_write_blocks, LT = Floor VA (Phase 3)
MANIFEST = 0x45FFF0                   # the manifest's 8 sectors (floor_manifest.SECTOR)
SECTORS = 8
PATTERN_MAGIC = 0x4C540000            # "LT" << 16: word i of sector s is MAGIC | s << 8 | i


def pattern():
    """The 4 KB probe pattern: sector-indexed words (see the docstring)."""
    return b"".join(struct.pack("<I", PATTERN_MAGIC | (s << 8) | w) for s in range(SECTORS) for w in range(512 // 4))


def write_stub(sector, count):
    """floor_emmc.stub's encoding with WRITE for READ: push {r4, lr}; ldr r0-r3 (buffer, sector,
    count, WRITE); blx r3; ldr r1, =RESULT; str r0, [r1]; pop {r4, pc}."""
    code = struct.pack("<12H", 0xB510, 0x4805, 0x4905, 0x4A06, 0x4B06, 0x4798, 0x4906, 0x6008, 0xBD10, 0xBF00, 0xBF00, 0)
    return code + struct.pack("<5I", le.BUF, sector, count, WRITE, le.RESULT)


class ManifestProbe(le.LTProbe):
    """LTProbe plus the one clamped firmware-WRITE call this tool is allowed to make."""

    def write_span(self, sector, data):
        """Write len(data) (whole sectors, <= the window buffer) at sector through WRITE.
        The caller asserts the range; this asserts the tool's own clamp as a backstop."""
        assert len(data) % 512 == 0 and 0 < len(data) <= le.MAX * 512
        assert sector == MANIFEST and len(data) == SECTORS * 512, \
            f"refusing to write {sector:#x} x {len(data) // 512}: only the manifest span {MANIFEST:#x} x {SECTORS} is clamped in"
        self.poke.write(le.BUF, data)                 # RAM only: the window buffer
        w = self._call(write_stub(sector, len(data) // 512), pending=True)
        res = struct.unpack_from("<i", w, le.RESULT - le.WIN)[0]
        if res == le.PENDING:
            raise SystemExit(f"write {sector:#x}: the stub did not run (no result)")
        if res < 0:
            raise SystemExit(f"write {sector:#x}: error {res}")


def run(p, dry_run=False, log=print):
    """The probe against an LTProbe (or test double). Returns a summary dict; SystemExit on any
    refusal or mismatch (mismatch leaves the written bytes on the card, unzeroed, for inspection)."""
    p.check_window()
    log("[guard] SDRAM window boot pattern clean (fresh boot)")
    n = p.sectorcount()
    if n < MANIFEST + SECTORS:
        raise SystemExit(f"refusing: card sector count {n:#x} does not cover the manifest range "
                         f"{MANIFEST:#x} + {SECTORS}: nothing written")
    log(f"[card] sector count {n:#x} covers {MANIFEST:#x} + {SECTORS}")
    cur = p.read(MANIFEST, SECTORS)
    if any(cur):
        raise SystemExit(f"refusing: manifest sectors {MANIFEST:#x}.. are not all zero "
                         f"(first bytes {cur[:16].hex()}): nothing written, device data protected")
    log(f"[blank] manifest sectors {MANIFEST:#x} + {SECTORS} read back all-zero")
    pat = pattern()
    log(f"[plan] pattern md5 {hashlib.md5(pat).hexdigest()} ({len(pat)} bytes) -> WRITE {MANIFEST:#x} x {SECTORS}, "
        "read back + compare, then zeros + verify")
    if dry_run:
        log("[dry-run] asserts passed; no eMMC write made")
        return dict(count=n, dry_run=True, md5=hashlib.md5(pat).hexdigest())
    p.write_span(MANIFEST, pat)
    log("[write] pattern written through the firmware WRITE")
    back = p.read(MANIFEST, SECTORS)
    if back != pat:
        at = next(i for i in range(len(pat)) if back[i] != pat[i])
        raise SystemExit(f"FAIL: read-back mismatch at byte {at} (got {back[at]:#x}, want {pat[at]:#x}): "
                         "the written bytes are LEFT on the card for inspection, not zeroed")
    log("[readback] byte-identical to the pattern")
    p.write_span(MANIFEST, bytes(len(pat)))
    log("[zero] zeros written")
    back = p.read(MANIFEST, SECTORS)
    if any(back):
        raise SystemExit("FAIL: sectors not all-zero after the zeroing write (left as-is for inspection)")
    log(f"[done] manifest sectors {MANIFEST:#x} + {SECTORS} verified all-zero; write path proven")
    return dict(count=n, dry_run=False, md5=hashlib.md5(pat).hexdigest(), verified=True)


def main():
    a = sys.argv[1:]
    if a not in ([], ["--dry-run"]):
        sys.exit(__doc__)
    with ManifestProbe() as p:
        run(p, dry_run="--dry-run" in a)


if __name__ == "__main__":
    main()
