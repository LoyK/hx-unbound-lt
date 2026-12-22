"""The Version knob's notice font (version_knob.s vk_nfont): the few characters "Snapshot(s) 3-8, ... has/have no
A2 Lite / Lite 16 / Lite 14" needs, 2 bits of coverage a pixel, from Bahnschrift SemiBold SemiCondensed (as the boot
splash's font, C:/Windows/Fonts/bahnschrift.ttf; NOTICE_FONT overrides). Writes the block between the two markers in
m4/version_knob.s; --check says whether that block is what the font gives.

Glyph table (vk_nglyph): per character {char, width, advance, 0, offset u16 into vk_nbits, 0 u16}; the bits: NH rows of
ceil(width / 4) bytes, 4 pixels a byte, the leftmost in the low bits, 0..3 the coverage."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "m4", "version_knob.s")
FONT = os.environ.get("NOTICE_FONT", "C:/Windows/Fonts/bahnschrift.ttf")
STYLE = b"SemiBold SemiCondensed"
SIZE, NH, BASE = 22, 21, 16          # px; the cell's rows; the baseline's row
CHARS = " ,-12345678ALSaehilnopstv"
BEGIN = "@ ---- the notice font (notice_font.py writes this block) ----"
END = "@ ---- the notice font's end ----"


def glyphs():
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(FONT, SIZE)
    try:
        f.set_variation_by_name(STYLE)
    except Exception:
        pass
    out = []
    asc = f.getmetrics()[0]
    for c in CHARS:
        adv = round(f.getlength(c))
        if c == " ":
            out.append((c, 0, max(adv, 5), []))
            continue
        im = Image.new("L", (adv + 8, NH + 8), 0)
        ImageDraw.Draw(im).text((2, BASE - asc + 2), c, font=f, fill=255)
        box = im.getbbox()
        x0, x1 = box[0], box[2]
        rows = []
        for y in range(NH):
            rows.append([min(3, (im.getpixel((x, y + 2)) + 42) // 85) for x in range(x0, x1)])
        out.append((c, x1 - x0, adv - (x0 - 2) if c != "," else adv, rows))
    return out


def block():
    lines = [BEGIN, "    .align 2", "vk_nglyph:"]
    bits, table = [], []
    for c, w, adv, rows in glyphs():
        table.append("    .byte %d, %d, %d, 0\n    .hword %d, 0" % (ord(c), w, adv, len(bits)))
        for r in rows:
            for i in range(0, w, 4):
                b = 0
                for k, v in enumerate(r[i:i + 4]):
                    b |= v << (2 * k)
                bits.append(b)
    lines += table
    lines += ["    .byte 0, 0, 0, 0\n    .hword 0, 0", "vk_nbits:"]
    for i in range(0, len(bits), 24):
        lines.append("    .byte " + ", ".join(str(b) for b in bits[i:i + 24]))
    lines += ["    .align 2", END]
    return "\n".join(lines) + "\n"


def write(check=False):
    s = open(SRC, newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    s = s.replace("\r\n", "\n")
    assert ".equ NH, %d " % NH in s, "version_knob.s: .equ NH is not notice_font.NH"
    a, b = s.index(BEGIN), s.index(END) + len(END) + 1
    new = s[:a] + block() + s[b:]
    if check:
        return new == s
    open(SRC, "w", newline="").write(new.replace("\n", nl))
    return True


if __name__ == "__main__":
    if "--check" in sys.argv:
        ok = write(check=True)
        print("notice font:", "up to date" if ok else "differs")
        sys.exit(0 if ok else 1)
    if "--show" in sys.argv:
        for c, w, adv, rows in glyphs():
            print(repr(c), w, adv)
            for r in rows:
                print("".join(" .+#"[v] for v in r))
        sys.exit(0)
    write()
    print("written")
