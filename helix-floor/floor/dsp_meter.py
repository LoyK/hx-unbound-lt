"""DSP meter for the Helix Floor (env NAM_DSP_METER=1), ported from HXtra's dsp_meter (wisemandenny/hxtra, GPL-3.0).

The home view shows each block's DSP cost (whole per cent, grey) under its icon, and each path's blocks' sum against
what blocks may use on that path's DSP as "P1 used/75" and "P2 used/75" (white) in the title bar, or as bar meters.
Global Settings > Unbound gets a "DSP Meter" page: "DSP Meter / Blocks" (On/Off) and "DSP Meter / Paths"
(Off/Meters/Numbers), declared in SETTINGS for settings.py (labels, value strings, limits, the page, saving).
The costs are the firmware's own declared ones (the ones it checks a preset against), not measured load.

The code goes in the local-SRAM cave (stage_main). The home view's paint function pointer, a literal the boot passes
to the view registrar (0x28093592), is pointed at dm_paint, which wipes the labels that changed, runs the stock paint
and then draws the labels. The home view's handler asks for a paint when the settings' word is written (title_row.py's tr_notice), so a
change made from the PC shows at once.

m4/floor_dsp_meter.s is assembled with zig's clang (pip install ziglang): `python dsp_meter.py --assemble` writes
m4/floor_dsp_meter.bin after checking m4/floor_dsp_meter.json (symbol offsets). Both are committed so a build needs no
assembler. `--check` verifies a fresh assembly against both files without changing them; `--assemble --update-symbols`
explicitly accepts a reviewed source change that moves the symbol offsets (as screen_mirror.py).
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile

import settings
import title_row

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "m4", "floor_dsp_meter.s")
BIN = os.path.join(HERE, "m4", "floor_dsp_meter.bin")
SYMS = os.path.join(HERE, "m4", "floor_dsp_meter.json")
BIN_LT = os.path.join(HERE, "m4", "floor_dsp_meter_lt.bin")
SYMS_LT = os.path.join(HERE, "m4", "floor_dsp_meter_lt.json")
LT = os.environ.get("NAM_LT") == "1"
LT_PRELUDE = (".equ POST_A, 0x2817bb80\n.equ POST_B, 0x2817bb48\n"
              ".equ POST_ENTRY, 0x2808b4fd\n.equ POST_BODY, 0x2808b505\n"
              ".equ HOME_VIEW, 0x281935c0\n.equ KNOB_LAYER, 0x28194f7c\n.equ LT_KNOB_LAYER, 1\n"
              ".equ REQUEST, 0x2808a49d\n.equ PANEL_MODE, 0x2818b404\n"
              ".equ IMG_WIDGET_PAINT, 0x2808e651\n.equ IMG_LOOKUP, 0x2808ada9\n"
              ".equ IMG_DRAW, 0x2808cc0d\n.equ SEL_BLOCK, 0x2810afc9\n"
              ".equ MEMSET, 0x2815c895\n.equ PRESET_OBJ, 0x2811b525\n"
              ".equ BLOCK_DESC, 0x2814f665\n.equ STOCK_PAINT, 0x280d72e5\n"
              ".equ GET_VALUE, 0x28157189\n"
              ".equ DSP_MODEL, 0x284ee4e0\n.equ DSP_LOCK, 0x28144fd5\n"
              ".equ DSP_UNLOCK, 0x28144fed\n.equ WLOCK, 0x2808ef1d\n"
              ".equ WUNLOCK, 0x2808ef29\n.equ FB0, 0x285accd8\n")
ENABLED = os.environ.get("NAM_DSP_METER") == "1"
# Focus View (Home's block-selection key flips it) has its own flag: NAM_FOCUS_VIEW=1, implied by NAM_EMMC_ART=1 (its
# pictures). Without it the UI event post is left stock, so a plain NAM_DSP_METER=1 build never enters Focus View and
# never asks the image store for the big picture (image 1093 + id, which a stock Entry 9 does not have).
FOCUS = ENABLED and (os.environ.get("NAM_FOCUS_VIEW") == "1" or os.environ.get("NAM_EMMC_ART") == "1")
POST = 0x2808b4fc if LT else 0x2808b668       # the UI event post: Home flips Focus View (dm_event)
PAINT_LIT, PAINT = (0x28093c48, 0x280d72e5) if LT else (0x2809372c, 0x280d6be9)    # home view's paint literal
# Global Settings > Unbound > DSP Meter (settings.py): the values floor_dsp_meter.s reads with GET_VALUE, as before:
# Blocks 0 = On, 1 = Off (default Off); Paths 0 Off, 1 Meters (default), 2 Numbers
SETTINGS = (settings.Setting("dsp_meter.blocks", ("DSP Meter", "Blocks"), ("On", "Off"), default=1),
            settings.Setting("dsp_meter.paths", ("DSP Meter", "Paths"), ("Off", "Meters", "Numbers"), default=1))
SETTINGS_TITLE = "DSP Meter"
# A setting written from the PC posts a setting notice (kind 0x19, the word's ID), and the home view's handler answers three
# stock IDs only. Its branch for the others (title_row.NOTICE_SITE) goes to the title row module's tr_notice instead: the
# meter's word also asks for a paint of the view. NOTICE: the handler's lines around it, checked by their hash.
NOTICE = ((0x280d6a24, 0x280d6a52, "ab2fd38fe2e0f048489f251782c8e6c1") if LT else
          (0x280d6340, 0x280d636e, "0234bda89fc1fa2f5546a9ac92d14146"))

# Every firmware address floor_dsp_meter.s uses, with its stock first bytes (from HXtra's Stomp addresses by masked
# byte matching and the call graph; see docs/FINDINGS.md "DSP meter")
STOCK = (
    (0x28093ab0, "6548", "the registration's ldr r0 of the home view's paint (literal 0x28093c48)"),
    (0x280d72e4, "2de9f04f01f5c858", "the home view's paint (push.w {r4-r11, lr}; add.w r8, r1, #0x1900)"),
    (0x28144fd4, "20b9044b", "the DSP model's lock (cbnz r0; ldr r3, =0x284ee4e0)"),
    (0x28144fec, "20b9044b", "the DSP model's unlock"),
    (0x2808ef1c, "0148cef0", "the widget lock (ldr r0, =0x2817efbc; b.w)"),
    (0x2808ef28, "0148cef0", "the widget unlock"),
    (0x28146e50, "4ff0540c", "the block address map: records of 0x54 bytes (mov.w ip, #0x54)"),
    (0x28146e24, "00f5a040", "the node container at model + 0x505c (add.w r0, r0, #0x5000)"),
    (0x2812403a, "5b6a", "the block-node lookup: [table + 0x24 + 4 handle]"),
    (0x28157188, "b0f5bf7f", "GET_VALUE (cmp.w r0, #0x17e)"),
    (0x2808e650, "70b51446", "the image widget's paint (push {r4, r5, r6, lr}; mov r4, r2)"),
    (0x2808ada8, "00f046bb", "the image store's lookup (b.w to its body)"),
    (0x2808cc0c, "2de9f04182b002ac", "the image draw (push.w {r4-r8, lr}; sub sp, #8; add r4, sp, #8)"),
    (0x2810afc8, "01f03eb9", "the selected block's id (b.w to its body), as the block title's callers use it"),
    (0x2815c894, "830730b548d0541e", "memset (dst, byte, n)"),
    (0x2811b524, "32f098bc", "the current preset (b.w to its body)"),
    (0x2814f664, "f0b5064697b00846", "a block's descriptor (preset, block id, out): preset id at +1"),
    (POST, "f8b505461148124e", "the UI's event post (push {r3-r7, lr}; mov r5, r0; ldr r0, =mutex; ldr r6, =lists)"),
) if LT else (
    (0x28093590, "6648", "the registration's ldr r0 of the home view's paint (literal 0x2809372c)"),
    (0x280d6be8, "2de9f04f01f5c858", "the home view's paint (push.w {r4-r11, lr}; add.w r8, r1, #0x1900)"),
    (0x2813e63c, "20b9044b", "the DSP model's lock (cbnz r0; ldr r3, =0x284e5758)"),
    (0x2813e654, "20b9044b", "the DSP model's unlock"),
    (0x2808ee38, "0148c7f0", "the widget lock (ldr r0, =0x28178e6c; b.w)"),
    (0x2808ee44, "0148c7f0", "the widget unlock"),
    (0x281404b8, "4ff0540c", "the block address map: records of 0x54 bytes (mov.w ip, #0x54)"),
    (0x2814048c, "00f5a040", "the node container at model + 0x505c (add.w r0, r0, #0x5000)"),
    (0x2811d63c, "5b6a", "the block-node lookup: [table + 0x24 + 4 handle]"),
    (0x28150828, "b0f5bf7f", "GET_VALUE (cmp.w r0, #0x17e)"),
    (0x2808e56c, "70b51446", "the image widget's paint (push {r4, r5, r6, lr}; mov r4, r2)"),
    (0x2808af14, "00f046bb", "the image store's lookup (b.w to its body)"),
    (0x2808cbec, "2de9f04182b002ac", "the image draw (push.w {r4-r8, lr}; sub sp, #8; add r4, sp, #8)"),
    (0x281043e8, "01f03eb9", "the selected block's id (b.w to its body), as the block title's callers use it"),
    (0x28155f34, "830730b548d0541e", "memset (dst, byte, n)"),
    (0x28114a1c, "32f050bd", "the current preset (b.w to its body)"),
    (0x28148ccc, "f0b5064697b00846", "a block's descriptor (preset, block id, out): preset id at +1"),
    (POST, "f8b505461148124e", "the UI's event post (push {r3-r7, lr}; mov r5, r0; ldr r0, =mutex; ldr r6, =lists)"),
)


def _variant(lt=None):
    return (BIN_LT, SYMS_LT, LT_PRELUDE) if (LT if lt is None else lt) else (BIN, SYMS, "")


def assemble(*, check=False, update_symbols=False, lt=None):
    """Assemble in temporary files; validate the symbol layout before publishing."""
    pbin, psyms, pre = _variant(lt)
    with tempfile.TemporaryDirectory() as d:
        source = os.path.join(d, "m.s")
        obj = os.path.join(d, "m.o")
        binary = os.path.join(d, "m.bin")
        with open(SRC, "rb") as f:
            source_bytes = pre.encode("ascii") + f.read()
        with open(source, "wb") as f:
            f.write(source_bytes)
        zig = [sys.executable, "-m", "ziglang"]
        import zig_env
        env = zig_env.zig_env(os.path.join(d, "local-cache"))
        subprocess.run(zig + ["cc", "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m4", "-c", source, "-o", obj],
                       check=True, timeout=300, env=env)
        subprocess.run(zig + ["objcopy", "-O", "binary", "-j", ".text", obj, binary], check=True, timeout=300, env=env)
        with open(obj, "rb") as f:
            b = f.read()
        with open(binary, "rb") as f:
            code = f.read()
    shoff, = struct.unpack_from("<I", b, 0x20)
    ent, num, _ = struct.unpack_from("<HHH", b, 0x2e)
    secs = [struct.unpack_from("<10I", b, shoff + i * ent) for i in range(num)]
    syms = {}
    for s in secs:
        if s[1] == 2:                                   # SHT_SYMTAB
            st = secs[s[6]]
            for i in range(s[5] // 16):
                nm, val, *_ = struct.unpack_from("<IIIBBH", b, s[4] + 16 * i)
                name = b[st[4] + nm:].split(b"\0")[0].decode()
                if name.startswith("dm_"):
                    syms[name] = val & ~1
    syms = dict(sorted(syms.items()))
    if os.path.exists(psyms):
        with open(psyms) as f:
            expected = json.load(f)
        if syms != expected and (check or not update_symbols):
            raise ValueError("Assembled DSP meter symbols differ from the committed map; review before --update-symbols.")
    else:
        expected = None
        if check:
            raise ValueError(f"Missing committed symbol map: {psyms}")
    if check:
        with open(pbin, "rb") as f:
            if f.read() != code:
                raise ValueError("Assembled DSP meter bytes differ from the committed binary.")
    else:
        with open(pbin, "wb") as f:
            f.write(code)
        if syms != expected:
            with open(psyms, "w") as f:
                json.dump(syms, f, indent=1)
    return code, syms


def load(lt=None):
    pbin, psyms, _ = _variant(lt)
    return open(pbin, "rb").read(), json.load(open(psyms))


def check_stock(im):
    for va, want, what in STOCK:
        got = im.rd(va, len(want) // 2).hex()
        assert got == want, f"{va:#x} ({what}) is not stock: {got}"
    lo, hi, md5 = NOTICE
    assert hashlib.md5(im.rd(lo, hi - lo)).hexdigest() == md5, f"{lo:#x}..{hi:#x} (the setting notice) is not stock"
    assert {settings.registry(s.key).word for s in SETTINGS} == {settings.registry("dsp_meter.blocks").word}
    assert im.u32(PAINT_LIT) == PAINT, f"the home view's paint literal {PAINT_LIT:#x} is not stock: {im.u32(PAINT_LIT):#x}"
    lit, ptr = (0x28144fe8, 0x284ee4e0) if LT else (0x2813e650, 0x284e5758)
    assert im.u32(lit) == ptr, f"the DSP model lock's literal is not the model pointer {ptr:#x}"


def tramp(target):
    """ldr.w pc, [pc, #-0] ; .word target | 1"""
    return bytes.fromhex("5ff800f0") + struct.pack("<I", target | 1)


def patches(code_va, syms, focus=None):
    """{address: bytes} of every change outside the cave (the event post only with Focus View); the settings' labels,
    page and value text are settings.py's."""
    out = {PAINT_LIT: struct.pack("<I", (code_va + syms["dm_paint"]) | 1), **title_row.notice_patch()}
    if FOCUS if focus is None else focus:
        out[POST] = tramp(code_va + syms["dm_event"])
    return out


def apply(im, code_va, syms):
    """Point the home view's paint at dm_paint (its settings are settings.py's); the code itself is already in the cave
    at code_va."""
    check_stock(im)
    assert code_va % 4 == 0
    for va, b in patches(code_va, syms).items():
        im.wr(va, b)
    return (f"DSP meter: {len(load()[0])} B at {code_va:#x}; home view paint {PAINT_LIT:#x} -> "
            f"{(code_va + syms['dm_paint']) | 1:#x} (then the stock {PAINT:#x}); its settings on Global Settings > Unbound")


if __name__ == "__main__":
    if "--assemble" in sys.argv or "--check" in sys.argv:
        code, syms = assemble(check="--check" in sys.argv, update_symbols="--update-symbols" in sys.argv, lt=False)
        print("floor:", len(code), "bytes;", syms)
        if LT or "--lt" in sys.argv:
            code, syms = assemble(check="--check" in sys.argv, update_symbols="--update-symbols" in sys.argv, lt=True)
            print("lt:", len(code), "bytes;", syms)
