#!/usr/bin/env python3
"""The ARM guard that puts the borrowed fx records back into their
boot state before a Full NAM block is given a record on DSP 1.
Built like arm_guards.py (its Asm class, a capstone self-check); every stock fact comes from fn1_arm_facts.py
and the record list from fn1_layout.BORROW.

Hook site: the 8 bytes at 0x28118924 inside insertBlock 0x281188EC, `bl 0x28117B2C (the allocator); mov r4, r0;
cmp r0, #0`, become `ldr.w pc, [pc]; .word guard | 1`. (A `bl` cannot reach the seg0 cave in local SRAM from SDRAM
code, and no free veneer slot was found in BL range: the stock veneer table at 0x281566E0.. is all used. No branch in
Entry 0 lands inside the window; the build's ARM check asserts it.) The guard ends with the two replaced instructions and
jumps back to 0x2811892C (beq.w -> the -0x13 return when r0 = 0), so insertBlock sees what the stock code gave it.
stage_full.py (NAM_FULL=1) puts the guard in the seg0 cave after every other item (with NAM_FN6A=1 at the start of
the tables' hole instead, fullnam_route.fn6a_place) and writes the window.

GUARD_DOC (below) is the behaviour, for the runbook.
usage: fullnam_guard.py   (prints FN6a's guard listing at its --full address, fullnam_route.fn6a_place)"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arm_guards as ag  # noqa: E402
import fn1_arm_facts as F  # noqa: E402
import fn1_layout as L  # noqa: E402

PATCH_SITE = F.ALLOC_CALL_SITE                             # 0x28118924, word aligned
PATCH_STOCK = F.ALLOC_CALL_SITE_BYTES + bytes.fromhex("04460028")   # bl ALLOC; mov r4, r0; cmp r0, #0
RET = PATCH_SITE + 8                                       # 0x2811892C: beq.w 0x28118A98
FRAME_REGS = 10                                            # push.w {r0-r8, lr}: 40 bytes, then sub sp, #8: 48

GUARD_DOC = """\
FULLNAM1 ARM guard (fullnam_guard.py; stage_full.py NAM_FULL=1).
Where: insertBlock 0x281188EC calls the fx-record allocator 0x28117B2C at 0x28118924. That call and the two
instructions after it (`mov r4, r0; cmp r0, #0`) are replaced by a jump to the guard in the seg0 cave; the guard does
them itself and jumps back to 0x2811892C. Browser add, paste onto an empty position, move to the other DSP and preset
load all come through this call.
What it does, every time a block is about to get a record:
  1. The block is not the NAM model (descriptor word +4 is not the NAM model's symbol), or the DSP is not DSP 1
     (byte 0 of the DSP struct is not 1): the stock allocator runs with every register as the stock code passed it.
  2. Full NAM on DSP 1: if any borrowed record fx.4, fx.5, ... fx.12, fx.14, fx.15 is in use (word +0x24 bit 0), the
     guard returns 0 and the add fails as stock does with no free record (-0x13; nothing is loaded). The DSP budget
     (cost 7500) should make this unreachable.
  3. Otherwise, for the same records in the same order, it puts each back to its boot state on the DSP with the calls
     appDsp init uses: FxHarnessMono into the fx slot (option, load, record +0x2C = 0x913, bypassMode parameter id
     into +0x4C, the new modelSlot node into +0x34), then NullModelMono into the modelSlot (option, load). Every
     borrowed record is sent every time. If any of these calls fails (< 0), the guard returns 0 (the add fails, -0x13).
  4. Then the stock allocator runs (on an empty path 2 it gives fx.13) and the stock insert loads the block. The
     guard never marks a borrowed record in use, so hand-back needs nothing: stock allocates them as usual later.
Not covered: replacing an existing block in place with "NAM A2 Full" (stock replaceBlock 0x2811FF2C reloads in the
same record or calls the allocator from 0x28118B9A, not through this site). The guard does not run there; the DSP
kernel's interlock keeps the block silent (NOT_BOOT, or WRONG_RECORD when it landed in fx.14). Remedy: delete the
block, then add NAM A2 Full to the empty position; do not replace a block with it.
On DSP 0 (path 1) the guard never resets anything; a Full block there passes the guitar through (kernel role check).
"""

GUARD_DOC_FN6A = """FN6a (fullnam_guard.build(base, full, engine); stage_main.py NAM_FN6A=1): step 1 tests the descriptor's symbol against
NAM A2 Full's AND the engine's (both run the Full kernel, which takes its role from the DSP: on DSP 1 it is the engine
and needs the borrowed records reset, else NOT_BOOT silence). NAM A2 Lite (HD2_AmpNAMLite, 380) is never reset: two
Lites per DSP use the stock records as the old Lite images did. Steps 2..4 as GUARD_DOC.
"""


class GuardAsm(ag.Asm):
    """arm_guards.Asm plus: `i(text, *halfwords)` (an instruction with the text capstone must print for it), `litw`
    (ldr.w rt, [pc, #imm] for any register), `adr` (16-bit adr rd, label). Words carry a label of their own name."""

    def i(self, text, *hws):
        self.items.append(("raw", hws, text))

    def litw(self, rt, name):
        self.items.append(("litw", rt, name))

    def adr(self, rd, name):
        self.items.append(("adr", rd, name))

    def word(self, name, value):
        self.label(name)
        super().word(name, value)

    def size(self, it, pc):
        if it[0] == "raw":
            return 2 * len(it[1])
        if it[0] == "litw":
            return 4
        if it[0] == "adr":
            return 2
        return super().size(it, pc)

    def assemble(self):
        orig = self.items
        flat = []
        for it in orig:
            if it[0] == "raw":
                flat += [("h", hw) for hw in it[1]]
            elif it[0] == "litw":
                flat += [("h", 0), ("h", 0)]
            elif it[0] == "adr":
                flat.append(("h", 0))
            else:
                flat.append(it)
        self.items = flat
        try:
            out = bytearray(super().assemble())
        finally:
            self.items = orig
        pc = self.base
        for it in orig:
            if it[0] == "litw":
                off = self.labels[it[2]] - ((pc + 4) & ~3)
                assert 0 <= off < 4096, it
                out[pc - self.base: pc - self.base + 4] = struct.pack("<HH", 0xF8DF, it[1] << 12 | off)
            elif it[0] == "adr":
                off = self.labels[it[2]] - ((pc + 4) & ~3)
                assert 0 <= off < 1024 and off % 4 == 0, it
                out[pc - self.base: pc - self.base + 2] = struct.pack("<H", 0xA000 | it[1] << 8 | off // 4)
            pc += self.size(it, pc)
        return bytes(out)


REG = {12: "ip", 13: "sp", 14: "lr", 15: "pc"}


def rn(r):
    return REG.get(r, f"r{r}")


def hx(v):
    return f"#{v:#x}" if v > 9 else f"#{v}"


def listing(a):
    """[(address, the text capstone prints)] for every instruction of an assembled GuardAsm, in order."""
    out, pc = [], a.base
    for it in a.items:
        k = it[0]
        if k == "raw":
            out.append((pc, it[2]))
        elif k == "bcc":
            out.append((pc, f"b{'' if it[1] == 'al' else it[1]} {hx(a.labels[it[2]])}"))
        elif k in ("lit", "litw", "ldrpc", "adr"):
            name = it[-1]
            off = a.labels[name] - ((pc + 4) & ~3)
            if k == "adr":
                out.append((pc, f"adr r{it[1]}, {hx(off)}"))
            else:
                r = 15 if k == "ldrpc" else it[1]
                mn = "ldr" if k == "lit" else "ldr.w"
                out.append((pc, f"{mn} {rn(r)}, [pc, {hx(off)}]"))
        elif k in ("h", "bl"):
            raise AssertionError(f"{k} item without its text")
        pc += a.size(it, pc)
    return out


def check(a, code):
    """The capstone self-check: the code up to the literal pool disassembles to listing(a), no byte left over; the
    pool holds the record offsets (0-ended) and the literals. Without capstone (the web builder's Pyodide) all but the
    disassembly compare: the bytes do not depend on it."""
    try:
        import capstone
    except ImportError:                    # (no capstone: the web builder's Pyodide)
        capstone = None
    end = a.labels["pool"] - a.base
    if capstone is not None:
        md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB | capstone.CS_MODE_MCLASS)
        got = [(i.address, f"{i.mnemonic} {i.op_str}".strip()) for i in md.disasm(code[:end], a.base)]
        want = listing(a)
        assert got == want, next(((g, w) for g, w in zip(got, want) if g != w), (len(got), len(want)))
    used = sum(a.size(it, 0) for it in a.items if it[0] in ("raw", "bcc", "lit", "litw", "ldrpc", "adr"))
    assert used <= end and end - used <= 2, (used, end)          # (at most the align's 2 bytes before the pool)
    for _, name, value in (it for it in a.items if it[0] == "word"):
        assert struct.unpack_from("<I", code, a.labels[name] - a.base)[0] == value, name


def build(base, full_symbol, engine_symbol=None):
    """The guard at `base` (word aligned, Thumb). full_symbol: the NAM model's symbol in the image being built (Entry 4
    words[2] of stage_main.NAME; fn1_arm_facts.nam_symbol); it is not a constant of this file.
    engine_symbol (FN6a only, GUARD_DOC_FN6A): a second symbol that gets the same reset on DSP 1 (the engine); FN6a passes
    Full's and the engine's symbols (never Lite's). None: FULLNAM1..5's guard byte for byte."""
    assert base % 4 == 0 and 0 < full_symbol < 1 << 32
    assert engine_symbol is None or (0 < engine_symbol < 1 << 32 and engine_symbol != full_symbol)
    a = GuardAsm(base)
    a.label("guard")
    # r5 = the descriptor, r1 = the DSP struct; only ip and lr are scratch here (the stock bl clobbers both)
    a.i("ldr.w ip, [r5, #4]", 0xF8D5, 0xC000 | F.FULL_SYMBOL_OFF)
    a.litw(14, "lit_full")
    a.i("cmp ip, lr", 0x45F4)
    if engine_symbol is not None:                       # FN6a: the engine's symbol too
        a.b("eq", "dsp1")
        a.litw(14, "lit_eng")
        a.i("cmp ip, lr", 0x45F4)
    a.b("ne", "alloc")
    a.label("dsp1")
    a.i("ldrb.w ip, [r1]", 0xF891, 0xC000 | F.DSP_INDEX_OFF)
    a.i("cmp.w ip, #1", 0xF1BC, 0x0F01)
    a.b("eq", "full")
    # the stock allocator with the registers as the stock bl had them; then the two replaced instructions
    a.label("alloc")
    a.litw(12, "lit_alloc")
    a.i("blx ip", 0x47E0)
    a.label("tail")
    a.i("mov r4, r0", ag.mov(4, 0))
    a.i("cmp r0, #0", ag.cmpi(0, 0))
    a.ldrpc("lit_ret")
    # Full NAM on DSP 1. Frame: r0-r8, lr (40) + 8: [sp] = the 5th argument, [sp + 4] = the option word
    a.label("full")
    a.i("push.w {r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}", 0xE92D, 0x41FF)
    a.i("sub sp, #8", 0xB082)
    a.i("mov r4, r1", ag.mov(4, 1))                     # r4 = the DSP struct
    assert F.APPDSP_IF_OFF == 0xC and F.DSPIF_ADD == 4
    a.i("ldr r7, [r0, #0xc]", ag.ldr_imm(7, 0, F.APPDSP_IF_OFF))
    a.i("adds r7, #4", ag.addsi(7, F.DSPIF_ADD))        # r7 = dspIf
    # 1. any borrowed record in use: refuse
    a.adr(0, "recs")
    a.i("mov r8, r0", ag.mov(8, 0))
    a.label("chk")
    a.i("ldr r5, [r8], #4", 0xF858, 0x5B04)             # r5 = the next record's offset (0 ends the list)
    a.i("cmp r5, #0", ag.cmpi(5, 0))
    a.b("eq", "reset")
    a.i("adds r5, r5, r4", ag.adds3(5, 5, 4))
    off, bit = F.REC_INUSE
    assert bit == 0
    a.i(f"ldr r0, [r5, {hx(off)}]", ag.ldr_imm(0, 5, off))
    a.i("lsls r0, r0, #0x1f", ag.lsls(0, 0, 31))
    a.b("mi", "no")
    a.b("al", "chk")
    # 2. each borrowed record back to its boot state: RESET_CALLS, in order
    a.label("reset")
    a.adr(0, "recs")
    a.i("mov r8, r0", ag.mov(8, 0))
    a.label("rloop")
    a.i("ldr r5, [r8], #4", 0xF858, 0x5B04)
    a.i("cmp r5, #0", ag.cmpi(5, 0))
    a.b("eq", "done")
    a.i("adds r5, r5, r4", ag.adds3(5, 5, 4))           # r5 = rec
    lits = {}
    for c in F.RESET_CALLS:
        if c["fn"] is None:                             # the store: rec + 0x2C = the harness symbol
            (field, sym), = [c["args"]]
            assert field == "rec+0x2C"
            lits[f"k{sym:x}"] = sym
            a.lit(0, f"k{sym:x}")
            a.i(f"str r0, [r5, {hx(F.REC_HARNESS_OFF)}]", 0x6000 | (F.REC_HARNESS_OFF // 4) << 6 | 5 << 3 | 0)
            continue
        args = c["args"]
        if len(args) == 5:                              # the 5th argument (0) on the stack
            assert args[4] == 0
            a.i("movs r0, #0", ag.movs(0, 0))
            a.i("str r0, [sp]", 0x9000)
        assert args[0] == "dspif"
        a.i("mov r0, r7", ag.mov(0, 7))
        node_off = {"node": F.REC_SLOT_OFF, "subslot": F.REC_SUBSLOT_OFF}[args[1]]
        a.i(f"ldr r1, [r5, {hx(node_off)}]", ag.ldr_imm(1, 5, node_off))
        if args[2] == "opt":
            a.i("ldr r2, [sp, #4]", ag.ldr_sp(2, 4))
        elif args[2] < 256:
            a.i(f"movs r2, {hx(args[2])}", ag.movs(2, args[2]))
        else:
            lits[f"k{args[2]:x}"] = args[2]
            a.lit(2, f"k{args[2]:x}")
        if len(args) > 3:
            if args[3] == "&opt":
                a.i("add r3, sp, #4", ag.add_sp(3, 4))
            else:
                field = {"rec+0x4C": F.REC_BYPASS_PID_OFF, "rec+0x34": F.REC_SUBSLOT_OFF}[args[3]]
                a.i("mov r3, r5", ag.mov(3, 5))
                a.i(f"adds r3, {hx(field)}", ag.addsi(3, field))
        lits[f"f{c['fn']:x}"] = c["fn"] | 1
        a.litw(12, f"f{c['fn']:x}")
        a.i("blx ip", 0x47E0)
        a.i("cmp r0, #0", ag.cmpi(0, 0))
        a.b("mi", "no")                                 # < 0: failed
    a.b("al", "rloop")
    # 3. all reset: the entry registers back, then the stock allocator
    a.label("done")
    a.i("add sp, #8", 0xB002)
    a.i("pop.w {r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}", 0xE8BD, 0x41FF)
    a.b("al", "alloc")
    # refused or failed: the entry registers back, result 0
    a.label("no")
    a.i("add sp, #8", 0xB002)
    a.i("pop.w {r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}", 0xE8BD, 0x41FF)
    a.i("movs r0, #0", ag.movs(0, 0))
    a.b("al", "tail")
    a.align4()
    a.label("pool")
    a.label("recs")
    for n in L.BORROW:
        assert F.REC_OFF(n) != 0
        a.word(f"rec{n}", F.REC_OFF(n))
    a.word("rec_end", 0)
    for name, v in (("lit_full", full_symbol), ("lit_alloc", F.ALLOC | 1), ("lit_ret", RET | 1), *lits.items()):
        a.word(name, v)
    if engine_symbol is not None:
        a.word("lit_eng", engine_symbol)
    return a


def patch_bytes(guard_addr):
    """The 8 bytes for PATCH_SITE: ldr.w pc, [pc] (reads the word right after it: the site is word aligned); .word
    guard | 1."""
    assert PATCH_SITE % 4 == 0 and guard_addr % 2 == 0
    return struct.pack("<HHI", 0xF8DF, 0xF000, guard_addr | 1)


def main():
    import fullnam_route as FR
    syms, _pids, place, _own = FR.demo_place()
    base = place["guard"]                              # FN's seg0 block: the start of the tables' hole
    a = build(base, syms["full"], syms["engine"])
    code = a.assemble()
    check(a, code)
    print(f"FN6a guard at {base:#x}: {len(code)} bytes (code {a.labels['pool'] - base}), Full / engine symbols "
          f"{syms['full']:#x} / {syms['engine']:#x}")
    for addr, text in listing(a):
        print(f"{addr:#x}: {text}")
    print(f"patch at {PATCH_SITE:#x}: {patch_bytes(base).hex()}")


if __name__ == "__main__":
    main()
