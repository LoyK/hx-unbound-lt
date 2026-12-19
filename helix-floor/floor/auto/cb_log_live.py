"""RAM trial: log the engine's change notifiers (m4/cb_log.s) on a Floor running 3.80.0 or an image built from it (the
version knob v6 image included), to find the stock routines behind a controller assignment and a snapshot value.
Nothing is installed: A RESTART UNDOES ALL OF IT (the callback words are RAM the firmware sets at start; the module's
SDRAM copy is never run again). Dry run by default: without --go it opens no connection and prints its reads and writes.

  cb_log_live.py plan  IMAGE.hxf          (default) the plan for this image, no connection
  cb_log_live.py state IMAGE.hxf --go     the reads only: the engine, its ten callback words, the trial's range
  cb_log_live.py on    IMAGE.hxf --go     the reads, then the module (bulk, the words' originals in it) and the ten
                                          words, one at a time, each read back
  cb_log_live.py clear IMAGE.hxf --go     the ring's count to 0 (the next action's calls alone)
  cb_log_live.py trace IMAGE.hxf --go     read the ring and the per-word call counts and decode them
  cb_log_live.py off   IMAGE.hxf --go     the ten words back (the other way round), from the originals in the module

IMAGE.hxf is the image on the unit (its .live.json beside it, or HX_LIVE_JSON). The notifiers' code
(0x2813b488..0x2813bf30) must be the stock's (NOTIFY_SHA256): every image the builder makes leaves it alone.

What is logged: the notifiers load callback word k from engine + 0x42b0 + 4 k and call it with r0 = the message they
built on their stack (NOTIFIERS: entry, word, message code, their callers). The engine is the word at 0x284e5758 (what
0x2813c554 returns). Thunk k logs the call (cb_log.s: five records of message words and the notifier's frame) and goes
on to the original callback with the registers as they were: the call itself is unchanged. A word that is 0 (no
listener) is left as it is.

Where: the module at TBASE (0x28064000, 4 KB to 0x28065000, the version knob trial's range: FIRMWARE_MAP e2-copy,
nothing writes it at run time), its ring from TBASE + 0x200. The reads refuse a range holding anything but the image's
bytes or this module (a version knob trial's module there is refused: `on` would overwrite code that may be hooked).

Reads first (floor_peek): the engine word (SDRAM, word aligned); the ten words as the unit runs them (clean: each 0 or
an odd address outside the trial's range; on: each thunk k); the range. `on` refuses unless clean; `off` puts back
only words that hold this trial's thunk, from cb_orig in the module as read from the unit, each checked to be the word
`on` read (an odd address outside the range, or 0 is never written by `on`).
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FLOOR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, FLOOR)

SRC = os.path.join(FLOOR, "m4", "cb_log.s")
SYMBOLS = ("cb_thunks", "cb_common", "cb_orig", "cb_mask", "cb_calls", "cb_offs", "cb_end")
TBASE, TEND = 0x28064000, 0x28065000
RING, N, MAGIC = 0x200, 223, 0x474C4243
ENGINE_PTR = 0x284E5758
SLOT0, NSLOT = 0x42B0, 10
NOTIFY = (0x2813B488, 0x2813BF30)
NOTIFY_SHA256 = "45a101997e82140f839a7c7856151435c05335c4af03d60f171d2cdd88977019"
OFFS = (4, 8, 12, 16, 20, 24, 28, 32, 36, 0xB0, 0xB4, 0xB8, 0xBC, 0xC0, 0)
# (entry, callback word offset, message code (None: built otherwise), push count, sub sp, the functions calling it)
NOTIFIERS = (
    (0x2813B488, 0x42B0, 0x0704, 4, 0xA8, "0x281388c8 0x28138aa4 0x28138cd0 0x28138f94 0x28139144 0x281392f4"),
    (0x2813B4C0, 0x42B4, 0x0B05, 5, 0xAC, "0x28139f94"),
    (0x2813B500, 0x42B8, 0x1506, 6, 0xA8, "0x2813a034"),
    (0x2813B55C, 0x42B4, 0x1205, 5, 0xAC, "0x2813a134"),
    (0x2813B5A4, 0x42B4, 0x1205, 6, 0xA8, "0x2814849c"),
    (0x2813B638, 0x42B0, 0x0804, 4, 0xA8, "0x281388c8 0x28138aa4 0x28138cd0 0x28138f94 0x28139144 0x281392f4"),
    (0x2813B670, 0x42B8, 0x1606, 6, 0xA8, "0x2813a3bc"),
    (0x2813B6CC, 0x42B4, 0x2F05, 5, 0xAC, "0x281388c8 0x28138aa4"),
    (0x2813B980, 0x42B4, 0x0F05, 4, 0xA8, "0x28147e94 (the type change)"),
    (0x2813B9B8, 0x42B4, 0x1005, 3, 0xAC, "0x2813a63c"),
    (0x2813B9EC, 0x42B4, 0x1105, 5, 0xAC, "0x280c68bc 0x2813a894"),
    (0x2813BA30, 0x42B4, 0x1105, 6, 0xA8, "0x281483d0"),
    (0x2813BA7C, 0x42B8, 0x1406, 6, 0xA8, "0x2814b134 (knob turn) 0x2814a3dc (reset) 0x28137944 0x2813f74c 0x2814aca8"),
    (0x2813BAD4, 0x42BC, 0x1707, 5, 0xAC, "0x28139ac0"),
    (0x2813BB14, 0x42C0, 0x1808, 5, 0xAC, "0x28139c4c"),
    (0x2813BB54, 0x42C4, 0x1909, 5, 0xAC, "0x2813ae68 0x2813b360"),
    (0x2813BB9C, 0x42C8, 0x1A0A, 4, 0xA8, "0x2813afbc"),
    (0x2813BBD8, 0x42CC, 0x280C, 6, 0xA8, "0x2814bd60"),
    (0x2813BC4C, 0x42CC, 0x290C, 6, 0xA8, "0x2814bd60"),
    (0x2813BCC0, 0x42D0, None, 6, 0xA8, "0x2814bf60"),
    (0x2813BD20, 0x42D4, 0x2A0E, 6, 0xA8, "0x2814be90"),
    (0x2813BD94, 0x42D4, 0x2B0E, 6, 0xA8, "0x2814bf28"),
    (0x2813BE0C, 0x42C8, 0x1C0B, 4, 0xA8, "0x2813b250"),
    (0x2813BE48, 0x42C8, 0x1E0B, 4, 0xA8, "0x2813b2d8"),
    (0x2813BE84, 0x42C8, 0x200B, 4, 0xA8, "0x2813b0ac"),
    (0x2813BEBC, 0x42C8, 0x220B, 4, 0xA8, "0x2813b134"),
    (0x2813BEF8, 0x42C8, 0x230B, 5, 0xAC, "0x2813b1bc"),
)
TRACE_DOC = """cb_log trace: one call per group of five records (T40..T44), oldest first; per call: the callback word
(engine + 0x42b0 + 4 k), the message code (low half of message +4: 0x1406 a value, ...), message words +8..+36, the
notifier's return address (its caller) as its frame puts it, and the notifiers that send that code on that word."""


def assemble():
    """-> (code, syms): cb_log.s assembled (zig, as version_knob.assemble), nothing written in the repository."""
    import zig_env
    with tempfile.TemporaryDirectory() as d:
        obj, binary = os.path.join(d, "m.o"), os.path.join(d, "m.bin")
        zig = [sys.executable, "-m", "ziglang"]
        env = zig_env.zig_env(os.path.join(d, "local-cache"))
        subprocess.run(zig + ["cc", "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m4", "-c", SRC, "-o", obj],
                       check=True, timeout=300, env=env)
        subprocess.run(zig + ["objcopy", "-O", "binary", "-j", ".text", obj, binary], check=True, timeout=300, env=env)
        b, code = open(obj, "rb").read(), open(binary, "rb").read()
    shoff, = struct.unpack_from("<I", b, 0x20)
    ent, num, _ = struct.unpack_from("<HHH", b, 0x2E)
    secs = [struct.unpack_from("<10I", b, shoff + i * ent) for i in range(num)]
    syms = {}
    for s in secs:
        if s[1] == 2:
            st = secs[s[6]]
            for i in range(s[5] // 16):
                nm, val = struct.unpack_from("<II", b, s[4] + 16 * i)
                name = b[st[4] + nm:].split(b"\0")[0].decode()
                if name in SYMBOLS:
                    syms[name] = val & ~1
    check_layout(code, syms)
    return code, syms


def check_layout(code, syms):
    assert set(syms) == set(SYMBOLS), sorted(set(SYMBOLS) ^ set(syms))
    assert syms["cb_thunks"] == 0 and syms["cb_common"] >= 8 * NSLOT
    assert syms["cb_orig"] % 4 == 0 and syms["cb_mask"] == syms["cb_orig"] + 4 * NSLOT
    assert syms["cb_calls"] == syms["cb_mask"] + 4 and syms["cb_offs"] == syms["cb_calls"] + 4 * NSLOT
    assert tuple(code[syms["cb_offs"]:syms["cb_offs"] + len(OFFS)]) == OFFS
    assert len(code) == syms["cb_end"] <= RING
    assert RING + 16 + 16 * N <= TEND - TBASE
    for k in range(NSLOT):                      # each thunk: push {r0-r4, lr}; movs r4, #k; b cb_common; nop
        t = code[8 * k:8 * k + 8]
        assert t[:2] == b"\x1f\xb5" and t[2:4] == bytes([k, 0x24]) and t[6:] == b"\x00\xbf", (k, t.hex())


def thunk(syms, k):
    return (TBASE + syms["cb_thunks"] + 8 * k) | 1


class Plan:
    """What the trial reads and writes for an image, worked out offline (the module has no words of the image's)."""
    def __init__(self, hxf):
        import stage_main as sm
        data, _ = sm.pa.load_l6ia_from_any(hxf)
        self.hxf_md5 = hashlib.md5(open(hxf, "rb").read()).hexdigest()
        self.im = im = sm.Image(sm.pa.get_entry_swapped(data, 0))
        got = hashlib.sha256(im.rd(NOTIFY[0], NOTIFY[1] - NOTIFY[0])).hexdigest()
        assert got == NOTIFY_SHA256, "the notifiers' code is not the stock's in this image"
        self.code, self.syms = assemble()
        self.fixed = self.syms["cb_orig"]                    # the code; from cb_orig on: the words `on` writes, state
        self.range = im.rd(TBASE, TEND - TBASE)

    def module(self, origs, mask=(1 << NSLOT) - 1):
        c = bytearray(self.code)
        struct.pack_into(f"<{NSLOT}I", c, self.syms["cb_orig"], *origs)
        struct.pack_into("<I", c, self.syms["cb_mask"], mask)
        return bytes(c)

    def print(self):
        print(f"image md5 {self.hxf_md5}; the notifiers' code is the stock's; module {len(self.code)} B at {TBASE:#x}, "
              f"ring {TBASE + RING:#x} ({N} records)")
        print("READS (floor_peek):")
        print(f"  {ENGINE_PTR:#010x}  the engine (SDRAM, word aligned)")
        print(f"  engine + {SLOT0:#x} .. + {SLOT0 + 4 * NSLOT - 4:#x}  the ten callback words: 0 or an odd address "
              f"outside {TBASE:#x}..{TEND:#x} (clean), thunk k (on)")
        print(f"  {TBASE:#010x} {TEND - TBASE} B  the image's bytes, or this module left")
        print("WRITES (floor_poke), each read back:")
        print(f"  {TBASE:#010x} module {len(self.code)} B (bulk; cb_orig = the words as read) and the ring's header 0")
        for k in range(NSLOT):
            print(f"  engine + {SLOT0 + 4 * k:#x}: {thunk(self.syms, k):#010x} (thunk {k}; a word that is 0 stays 0)")
        print("OFF: each word that holds thunk k gets cb_orig[k] back, k 9 .. 0")


def engine(rd):
    e = struct.unpack("<I", rd(ENGINE_PTR, 4))[0]
    return e if e % 4 == 0 and 0x28000000 <= e and e + SLOT0 + 4 * NSLOT <= 0x29F04000 else None   # SDRAM, under the top


def slots(plan, rd, e):
    """-> [(k, address, word, kind)]: kind "image" (0 or an odd address outside the range), "trial" (thunk k), "other"."""
    out = []
    for k in range(NSLOT):
        a = e + SLOT0 + 4 * k
        w = struct.unpack("<I", rd(a, 4))[0]
        kind = "trial" if w == thunk(plan.syms, k) else \
            "image" if w == 0 or (w & 1 and not TBASE <= w - 1 < TEND) else "other"
        out.append((k, a, w, kind))
    return out


def state(plan, rd):
    e = engine(rd)
    if e is None:
        return "other", None, [f"BAD engine word at {ENGINE_PTR:#x}: not an SDRAM address"]
    ss = slots(plan, rd, e)
    kinds = [s[3] for s in ss]
    st = "other" if "other" in kinds else "clean" if set(kinds) == {"image"} else \
        "this" if all(k == "trial" or w == 0 for _, _, w, k in ss) else "partial"
    lines = [f"engine {e:#x}; words " + " ".join(f"{w:#x}" for _, _, w, _ in ss), f"state: {st}"]
    return st, ss, lines


def reads(plan, rd):
    st, ss, lines = state(plan, rd)
    ok = st == "clean"
    if st in ("this", "partial"):
        lines.append("the trial is on (or half): `off` first (or a restart)")
    got = rd(TBASE, TEND - TBASE)
    left = got[:plan.fixed] == plan.code[:plan.fixed]
    good = got == plan.range or left
    ok &= good
    lines.append(f"{'ok ' if good else 'BAD'} trial range {TBASE:#x}..{TEND:#x}" + (" (this module, left)" if left else
                                                                                   "" if good else
                                                                                   " (another module: a restart)"))
    return ok, ss, lines


def on(plan, rd, poke, ss):
    """ss: the words as `reads` found them (clean). The module with them as cb_orig, then the words."""
    mod = plan.module([w for _, _, w, _ in ss])
    poke.write_bulk(TBASE, mod)
    poke.write_bulk(TBASE + RING, bytes(16))
    if rd(TBASE, len(mod)) != mod or rd(TBASE + RING, 16) != bytes(16):
        return [f"STOP: the module at {TBASE:#x} does not read back; no word moved"]
    out = [f"module at {TBASE:#x} ({len(mod)} B), read back"]
    for k, a, w, _ in ss:
        if w == 0:
            out.append(f"word {k} at {a:#x} is 0 (no listener): left")
            continue
        b = struct.pack("<I", thunk(plan.syms, k))
        if rd(a, 4) != struct.pack("<I", w):
            return out + [f"STOP: word {k} at {a:#x} changed since the reads; the words above point at the trial: `off`"]
        poke.patch_atomic(a, b)
        if rd(a, 4) != b:
            return out + [f"STOP: word {k} at {a:#x} reads {rd(a, 4).hex()}; the words above point at the trial: `off`"]
        out.append(f"word {k} at {a:#x}: {w:#x} -> {thunk(plan.syms, k):#x}, read back")
    return out


def off(plan, rd, poke):
    st, ss, lines = state(plan, rd)
    if ss is None:
        return lines
    if st == "clean":
        return lines + ["the unit's own words already: nothing written"]
    mod = rd(TBASE, len(plan.code))
    if mod[:plan.fixed] != plan.code[:plan.fixed]:
        return lines + [f"STOP: no cb_log module at {TBASE:#x} to take the originals from: restart the unit"]
    origs = struct.unpack_from(f"<{NSLOT}I", mod, plan.syms["cb_orig"])
    out = lines
    for k, a, w, kind in reversed(ss):
        if kind != "trial":
            continue
        o = origs[k]
        if not (o & 1 and not TBASE <= o - 1 < TEND):
            out.append(f"STOP: cb_orig[{k}] = {o:#x} is not a callback: restart the unit")
            return out
        poke.patch_atomic(a, struct.pack("<I", o))
        if struct.unpack("<I", rd(a, 4))[0] != o:
            return out + [f"STOP: word {k} at {a:#x} reads {rd(a, 4).hex()}: restart the unit"]
        out.append(f"back: word {k} at {a:#x} = {o:#x}")
    return out


def clear(plan, rd, poke):
    if rd(TBASE, plan.fixed) != plan.code[:plan.fixed]:
        return ["no cb_log module at the trial's range: nothing written"]
    poke.patch_atomic(TBASE + RING + 4, bytes(4))
    return [f"ring count 0 (read back: {struct.unpack('<I', rd(TBASE + RING + 4, 4))[0]})"]


def frame_lr(code_entry):
    for e, slot, code, pushn, sub, callers in NOTIFIERS:
        if e == code_entry:
            return sub + 4 * pushn - 4


def decode(plan, rd):
    """-> (calls per word, [(index, k, code, message words +8..+36, return addresses, notifiers)])."""
    calls = struct.unpack(f"<{NSLOT}I", rd(TBASE + plan.syms["cb_calls"], 4 * NSLOT))
    ring = rd(TBASE + RING, 16 + 16 * N)
    magic, count = struct.unpack_from("<II", ring, 0)
    if magic != MAGIC:
        return calls, []
    recs = {}
    for i in range(max(0, count - N), count):
        w = struct.unpack_from("<4I", ring, 16 + 16 * (i % N))
        if w[0] >> 16 == i & 0xFFFF:
            recs[i] = w
    out = []
    for i in sorted(recs):
        w = recs[i]
        if w[0] & 0xFF != 0x40 or any(i + j not in recs or recs[i + j][0] & 0xFF != 0x40 + j or
                                      (recs[i + j][0] >> 8) & 0xFF != (w[0] >> 8) & 0xFF for j in range(5)):
            continue
        k = (w[0] >> 8) & 0xFF
        words = [x for j in range(5) for x in recs[i + j][1:]]
        vals = dict(zip(OFFS, words))
        code = vals[4] & 0xFFFF
        senders = [n for n in NOTIFIERS if n[1] == SLOT0 + 4 * k and (n[2] == code or n[2] is None)]
        lrs = sorted({vals[n[4] + 4 * n[3] - 4] for n in senders}) if senders else []
        out.append((i, k, code, [vals[o] for o in OFFS[1:9]], lrs, senders))
    return calls, out


def trace(plan, rd):
    calls, out = decode(plan, rd)
    lines = [TRACE_DOC, "calls per word: " + " ".join(f"{SLOT0 + 4 * k:#x}:{c}" for k, c in enumerate(calls))]
    for i, k, code, words, lrs, senders in out:
        lines.append(f"{i:5d} word {SLOT0 + 4 * k:#x} code {code:#06x}  " + " ".join(f"{x:08x}" for x in words) +
                     "  ret " + " ".join(f"{x:#x}" for x in lrs) +
                     "  from " + "; ".join(f"{n[0]:#x} <- {n[5]}" for n in senders))
    return lines


def main():
    a = sys.argv[1:]
    go = "--go" in a
    a = [x for x in a if x != "--go"]
    if len(a) == 1:
        a = ["plan"] + a
    if len(a) != 2 or a[0] not in ("plan", "state", "on", "off", "clear", "trace"):
        sys.exit(__doc__)
    cmd, hxf = a
    plan = Plan(hxf)
    plan.print()
    if cmd == "plan" or not go:
        print(f"\ndry run: nothing connected, nothing written (`{cmd}` needs --go)")
        return
    os.environ.setdefault("HX_LIVE_JSON", hxf + ".live.json")
    import floor_poke
    import floor_peek
    live = json.load(open(os.environ.get("HX_LIVE_JSON") or hxf + ".live.json"))
    assert live.get("hxf_md5") == plan.hxf_md5, "the live.json is not this image's"
    with floor_poke.Poke() as poke:
        pk = floor_peek.Peek(poke.ctl)
        try:
            if cmd == "trace":
                print("\n".join(trace(plan, pk.read)))
            elif cmd == "clear":
                print("\n".join(clear(plan, pk.read, poke)))
            elif cmd == "off":
                print("\n".join(off(plan, pk.read, poke)))
            else:
                ok, ss, lines = reads(plan, pk.read)
                print("\n".join(lines))
                if cmd == "on":
                    if not ok:
                        sys.exit("the unit is not clean: nothing written")
                    poke.enable_bulk()
                    print("\n".join(on(plan, pk.read, poke, ss)))
        finally:
            pk.close()

if __name__ == "__main__":
    main()
