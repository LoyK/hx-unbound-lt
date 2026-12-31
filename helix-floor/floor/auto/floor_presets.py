"""What the Floor's stored presets are now, without reading them over the link: length, count of saves and a sum of the bytes of
each. Reads only.

The preset store is one file a place, 1024 of them. A file's number is setlist x 128 + the number command 0x01 gives with the preset's
name: not the place, once a setlist was reordered. The file's own checksum covers its length and count of saves only, so two presets
can have the same; the Floor works out a 64-bit sum of the content here (m4/preset_sums.s; total() is the same here). A preset whose three numbers are as they
were is as it was, and only the others have to be read (command 0x04, one by one).

One peek window brings all of them. Needs a firmware with the poke command (HX Unbound), as floor_emmc.py.

  python auto/floor_presets.py OUT.json        {"presets": [null (an empty place) or [length, saves, sum], ... 1024]}
"""
import json
import os
import random
import struct
import sys
import time

import floor_emmc
import floor_peek

COUNT, GROUP = 1024, 16                 # places, and how many the Floor does in one call
AT = 0x29F02500                         # preset_sums.s, during a call
RESULTS = 0x29F02700                    # a word a call: this run's number, or below 0 an error; anything else: it did not run
OUT = floor_emmc.BUF                    # {length, saves, the sum's low and high word} of each
MUL = 0x915F77F5
WINDOW = 0x29F00000
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "m4", "preset_sums.bin"), "rb") as f:
    CODE = f.read()
assert len(CODE) % 4 == 0 and AT + len(CODE) <= RESULTS


def sums(p):
    """[None or (length, saves, sum)] by the file's number. SystemExit when the Floor did not do it."""
    groups = range(COUNT // GROUP)
    put = p.write_bulk if getattr(p, "bulk", False) else p.write
    run = random.randrange(1, 1 << 31)                  # (no earlier run's results are taken for this one's)
    code = CODE[:-4] + struct.pack("<I", run)
    put(AT, code)
    for group in groups:
        p.call(AT, group)
    peek = floor_peek.Peek(p.ctl)
    try:
        w = peek.window(WINDOW)
    finally:
        peek.close()
    if w[AT - WINDOW:][:len(code)] != code:
        raise SystemExit("the code did not arrive (a build without the poke?): nothing read")
    for group in groups:
        said = struct.unpack_from("<i", w, RESULTS - WINDOW + 4 * group)[0]
        if said != run:
            raise SystemExit(f"group {group} of the presets: " + (f"error {said}" if -1000 <= said < 0 else "the code did not run"))
    found = struct.iter_unpack("<IIQ", w[OUT - WINDOW:][:16 * COUNT])
    return [one if one[0] else None for one in found]


def total(data):
    """The sum of these bytes, as m4/preset_sums.s has it."""
    out, factor = 0, 1
    for (word,) in struct.iter_unpack("<I", data + bytes(-len(data) % 4)):
        factor = factor * MUL & 0xFFFFFFFF
        out += word * factor
    return out & 0xFFFFFFFFFFFFFFFF


def main():
    import floor_poke
    start, p = time.time(), floor_poke.Poke()
    try:
        got = sums(p)
    finally:
        p.close()
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump({"presets": got}, f)
    print(f"{sum(one is not None for one in got)} presets of {COUNT} places, {time.time() - start:.1f} s")


if __name__ == "__main__":
    main()
