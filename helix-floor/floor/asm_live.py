"""Assemble a live-uploaded module (m4/live_bulk.s, m4/ram_art.s, m4/emmc_art.s) to its .bin beside it.

  python asm_live.py m4/emmc_art.s [...]
  python asm_live.py --lt m4/live_bulk.s    the LT variant (m4/live_bulk_lt.bin)

The LT variant (live_bulk only so far) is the same source with LT_LIVE_BULK_PRELUDE in front of it: the LT editor
command table is at 0x281d0624 (its REGISTER's literal, stock LT Entry 0), so command 0x50's check slot is
0x281d0624 + 20 x 0x50 + 8 = 0x281d0c6c, and its NO_PARAMS is 0x280f7df5; the Floor's are 0x281c98c4 / 0x280f77fd
(the .ifndef defaults in live_bulk.s, so the Floor bin stays byte-identical).
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LT_LIVE_BULK_PRELUDE = b".equ BULK_CHECK_SLOT, 0x281d0c6c\n.equ BULK_NO_PARAMS, 0x280f7df5\n"


def assemble(src, out=None, prelude=b""):
    src = os.path.join(HERE, src) if not os.path.isabs(src) else src
    with tempfile.TemporaryDirectory() as d:
        source, obj, binf = (os.path.join(d, n) for n in ("m.s", "m.o", "m.bin"))
        with open(src, "rb") as f, open(source, "wb") as g:
            g.write(prelude + f.read())
        zig = [sys.executable, "-m", "ziglang"]
        import zig_env
        env = zig_env.zig_env(os.path.join(d, "l"))
        subprocess.run(zig + ["cc", "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m4", "-c", source, "-o", obj],
                       check=True, timeout=300, env=env)
        subprocess.run(zig + ["objcopy", "-O", "binary", "-j", ".text", obj, binf], check=True, timeout=300, env=env)
        code = open(binf, "rb").read()
    out = out or os.path.splitext(src)[0] + ".bin"
    open(out, "wb").write(code)
    return out, code


if __name__ == "__main__":
    lt = "--lt" in sys.argv
    for s in [a for a in sys.argv[1:] if a != "--lt"]:
        base = os.path.splitext(os.path.join(HERE, s) if not os.path.isabs(s) else s)[0]
        out, code = assemble(s, out=base + "_lt.bin" if lt else None,
                             prelude=LT_LIVE_BULK_PRELUDE if lt else b"")
        print(f"{out}: {len(code)} bytes")
