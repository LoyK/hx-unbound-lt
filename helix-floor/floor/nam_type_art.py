#!/usr/bin/env python3
"""The NAM blocks' own pictures: original art drawn in code, one per NAM type (Focus View picture and signal-flow icon).

HX Edit's catalog has no picture of their own for the NAM models, so without these the blocks show the stock amp frame or,
for ids that carry HX Edit's I/O sprites, the I/O arrows. These are drawn here, front on, on a see-through background,
like the stock block pictures; each type is told apart at a glance at the 36 px chain icon:

    full.png    NAM A2 Full      a head on a 2 x 12 cab
    lite.png    NAM A2 Lite      a small combo (shown for an A2 Lite capture slot that has no picture of its own)
    lite16.png  NAM Light 16     a compact mini amp, "16" on its front
    lite14.png  NAM Lighter 14   a compact mini amp in another colour, "14" on its front
    pedal.png   NAM Pedal        a stompbox: knobs, LED, footswitch

usage: nam_type_art.py [OUT_DIR]      (default: nam_type_icons/ beside this file) draws the five 256 x 256 PNGs
(Pillow 10.1 or later).
Every shape is drawn at 4 x and scaled down, with fixed grain seeds and Pillow's own font, so it draws the same again.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "nam_type_icons")
SIZE = 256
SS = 4                                  # supersampling: drawn at 1024 x 1024
TYPES = ("full", "lite", "lite16", "lite14", "pedal")


def _lerp(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


class Canvas:
    def __init__(self):
        from PIL import Image, ImageDraw
        self.im = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    @staticmethod
    def s(v):
        return int(round(v * SS))

    def box(self, x0, y0, x1, y1, top, bottom, r=0, outline=(12, 12, 12), width=1.5):
        """A rounded box with a vertical gradient (top to bottom colour) and a dark outline; coordinates in 256 px units."""
        from PIL import Image, ImageDraw
        s = self.s
        w, h = s(x1) - s(x0), s(y1) - s(y0)
        grad = Image.new("RGBA", (w, h))
        gd = ImageDraw.Draw(grad)
        for y in range(h):
            gd.line([(0, y), (w, y)], fill=_lerp(top, bottom, y / max(1, h - 1)) + (255,))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=s(r), fill=255)
        self.im.paste(grad, (s(x0), s(y0)), mask)
        if outline:
            self.d.rounded_rectangle([s(x0), s(y0), s(x1) - 1, s(y1) - 1], radius=s(r), outline=outline + (255,), width=s(width))

    def grain(self, x0, y0, x1, y1, seed, amount=10):
        """Tolex grain: small deterministic speckles over the box."""
        rnd = random.Random(seed)
        s = self.s
        px = self.im.load()
        for _ in range(int((x1 - x0) * (y1 - y0) * 3)):
            x, y = rnd.randrange(s(x0) + SS * 2, s(x1) - SS * 2), rnd.randrange(s(y0) + SS * 2, s(y1) - SS * 2)
            r, g, b, a = px[x, y]
            if a:
                k = rnd.randint(-amount, amount)
                for dx in range(2):
                    for dy in range(2):
                        px[x + dx, y + dy] = (max(0, min(255, r + k)), max(0, min(255, g + k)), max(0, min(255, b + k)), a)

    def grille(self, x0, y0, x1, y1, base, line, r=2):
        """Grille cloth: a dark field with fine diagonal weave, inset shadow at the top."""
        self.box(x0, y0, x1, y1, base, _lerp(base, (0, 0, 0), 0.35), r=r, outline=(8, 8, 8), width=1.2)
        s = self.s
        from PIL import Image, ImageDraw
        w, h = s(x1 - x0) - s(2.4), s(y1 - y0) - s(2.4)
        weave = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        wd = ImageDraw.Draw(weave)
        step = s(3)
        for k in range(-h, w, step):
            wd.line([(k, h), (k + h, 0)], fill=line + (110,), width=SS)
            wd.line([(k, 0), (k + h, h)], fill=line + (60,), width=SS)
        self.im.alpha_composite(weave, (s(x0 + 1.2), s(y0 + 1.2)))
        self.d.line([s(x0 + 1.5), s(y0 + 2), s(x1 - 1.5), s(y0 + 2)], fill=(0, 0, 0, 120), width=s(2))

    def knob(self, cx, cy, r, cap=(30, 30, 30), mark=(235, 235, 235), skirt=None):
        s = self.s
        if skirt:
            self.d.ellipse([s(cx - r * 1.35), s(cy - r * 1.35), s(cx + r * 1.35), s(cy + r * 1.35)], fill=skirt + (255,),
                           outline=(10, 10, 10, 255), width=s(0.8))
        self.d.ellipse([s(cx - r), s(cy - r), s(cx + r), s(cy + r)], fill=cap + (255,), outline=(5, 5, 5, 255), width=s(0.8))
        hl = _lerp(cap, (255, 255, 255), 0.35)
        self.d.ellipse([s(cx - r * 0.55), s(cy - r * 0.75), s(cx + r * 0.15), s(cy - r * 0.15)], fill=hl + (255,))
        self.d.line([s(cx), s(cy), s(cx - r * 0.55), s(cy - r * 0.75)], fill=mark + (255,), width=s(max(1.0, r * 0.28)))

    def led(self, cx, cy, r, colour):
        s = self.s
        glow = _lerp(colour, (0, 0, 0), 0.5)
        self.d.ellipse([s(cx - r * 1.6), s(cy - r * 1.6), s(cx + r * 1.6), s(cy + r * 1.6)], fill=glow + (120,))
        self.d.ellipse([s(cx - r), s(cy - r), s(cx + r), s(cy + r)], fill=colour + (255,), outline=(20, 20, 20, 255), width=s(0.6))
        self.d.ellipse([s(cx - r * 0.5), s(cy - r * 0.6), s(cx), s(cy - r * 0.1)], fill=(255, 255, 255, 200))

    def text(self, cx, cy, words, px, fill, stroke=0, stroke_fill=(0, 0, 0)):
        from PIL import ImageFont
        font = ImageFont.load_default(size=self.s(px))
        self.d.text((self.s(cx), self.s(cy)), words, font=font, fill=fill + (255,), anchor="mm",
                    stroke_width=self.s(stroke), stroke_fill=stroke_fill + (255,))

    def handle(self, cx, y, w, h=6):
        s = self.s
        self.d.rounded_rectangle([s(cx - w / 2), s(y - h), s(cx + w / 2), s(y + 1)], radius=s(h / 2), fill=(22, 22, 22, 255),
                                 outline=(5, 5, 5, 255), width=s(0.8))
        self.d.rectangle([s(cx - w / 2 - 3), s(y - 2), s(cx - w / 2 + 2), s(y + 1)], fill=(150, 150, 150, 255))
        self.d.rectangle([s(cx + w / 2 - 2), s(y - 2), s(cx + w / 2 + 3), s(y + 1)], fill=(150, 150, 150, 255))

    def corners(self, x0, y0, x1, y1, c=7):
        """Metal corner protectors."""
        s = self.s
        for (x, y, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            pts = [(s(x), s(y)), (s(x + dx * c), s(y)), (s(x), s(y + dy * c))]
            self.d.polygon(pts, fill=(185, 185, 190, 255), outline=(60, 60, 60, 255))

    def done(self):
        from PIL import Image
        return self.im.resize((SIZE, SIZE), Image.LANCZOS)


def full():
    """A head on a 2 x 12 cab: black tolex, gold panel, gold piping."""
    c = Canvas()
    # the cab
    c.box(30, 104, 226, 232, (40, 40, 42), (22, 22, 24), r=7)
    c.grain(30, 104, 226, 232, 1)
    c.grille(40, 113, 216, 223, (52, 46, 40), (150, 132, 100), r=3)
    c.box(110, 118, 146, 126, (200, 170, 90), (150, 120, 50), r=2, width=0.8)        # the cab's logo plate
    c.corners(30, 104, 226, 232)
    # the head
    c.box(36, 36, 220, 104, (44, 44, 46), (24, 24, 26), r=6)
    c.grain(36, 36, 220, 104, 2)
    c.handle(128, 37, 64)
    c.grille(45, 44, 211, 72, (34, 30, 28), (120, 104, 80), r=2)
    c.text(128, 58, "NAM", 15, (225, 195, 110), stroke=0.6)
    c.box(45, 76, 211, 97, (222, 192, 110), (176, 142, 60), r=2, outline=(70, 55, 20), width=0.8)
    for k in range(7):
        c.knob(78 + k * 19, 86.5, 5.2, cap=(25, 25, 25), skirt=(190, 160, 80))
    c.box(52, 82, 63, 91, (200, 30, 30), (130, 10, 10), r=1.5, width=0.6)        # the power switch
    c.corners(36, 36, 220, 104, 6)
    return c.done()


def lite():
    """A small combo: cream tolex, brown grille, a chrome top panel."""
    c = Canvas()
    c.box(50, 64, 206, 226, (228, 214, 180), (190, 172, 132), r=9, outline=(70, 60, 40))
    c.grain(50, 64, 206, 226, 3, amount=8)
    c.handle(128, 65, 46)
    c.box(58, 72, 198, 98, (200, 200, 205), (130, 130, 138), r=3, outline=(50, 50, 55), width=1)
    for k in range(5):
        c.knob(80 + k * 20, 85, 5.6, cap=(240, 236, 225), mark=(40, 40, 40))
    c.led(186, 85, 3.2, (255, 70, 50))
    c.grille(60, 104, 196, 216, (90, 58, 38), (190, 150, 105), r=5)
    c.box(104, 110, 152, 120, (245, 240, 225), (205, 195, 170), r=2, outline=(70, 60, 40), width=0.8)
    c.text(128, 115.5, "NAM", 8.5, (60, 40, 25))
    return c.done()


def mini(label, tolex, tolex_dark, panel, ink, seed):
    """A compact mini amp: a near-square cube with a big number on its front panel."""
    c = Canvas()
    c.box(52, 50, 204, 222, tolex, tolex_dark, r=12, outline=(15, 15, 15), width=2)
    c.grain(52, 50, 204, 222, seed, amount=9)
    c.handle(128, 51, 40)
    c.box(62, 60, 194, 130, panel, _lerp(panel, (0, 0, 0), 0.2), r=5, outline=(20, 20, 20), width=1.2)
    c.text(128, 96, label, 72, ink, stroke=1.4, stroke_fill=_lerp(ink, (0, 0, 0), 0.6))
    for k in range(4):                                               # the control strip under the number
        c.knob(86 + k * 28, 142, 4.6, cap=(25, 25, 25), skirt=(200, 200, 200))
    c.grille(62, 154, 194, 212, (26, 26, 28), (110, 110, 115), r=4)
    return c.done()


def lite16():
    return mini("16", (200, 40, 36), (120, 18, 16), (238, 232, 218), (190, 30, 25), 4)


def lite14():
    return mini("14", (36, 110, 190), (16, 56, 110), (238, 232, 218), (25, 85, 165), 5)


def pedal():
    """A stompbox: green enclosure, three knobs, an LED, a footswitch."""
    c = Canvas()
    c.box(70, 28, 186, 232, (70, 170, 90), (30, 100, 48), r=10, outline=(10, 30, 15), width=2)
    c.grain(70, 28, 186, 232, 6, amount=6)
    for k, x in enumerate((94, 128, 162)):
        c.knob(x, 58, 12, cap=(30, 30, 30), skirt=(210, 210, 210))
    c.led(128, 96, 4.5, (255, 50, 40))
    c.box(82, 114, 174, 156, (245, 245, 238), (210, 210, 200), r=4, outline=(20, 40, 25), width=1)
    c.text(128, 135.5, "NAM", 24, (30, 100, 48), stroke=0.6)
    s = c.s
    c.d.ellipse([s(104), s(170), s(152), s(218)], fill=(170, 170, 175, 255), outline=(30, 30, 30, 255), width=s(1.5))  # the nut
    c.d.ellipse([s(112), s(178), s(144), s(210)], fill=(225, 225, 230, 255), outline=(60, 60, 60, 255), width=s(1.2))
    c.d.ellipse([s(118), s(182), s(132), s(194)], fill=(255, 255, 255, 220))
    return c.done()


DRAW = {"full": full, "lite": lite, "lite16": lite16, "lite14": lite14, "pedal": pedal}


def draw(kind):
    """The picture of one NAM type (a key of TYPES) as a 256 x 256 RGBA PIL image."""
    return DRAW[kind]()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    os.makedirs(out, exist_ok=True)
    for kind in TYPES:
        draw(kind).save(os.path.join(out, kind + ".png"), optimize=True)
    print(f"{len(TYPES)} NAM type pictures in {out}")


if __name__ == "__main__":
    main()
