"""READ-ONLY diagnostic for the LT store silence (Phase 3c device test follow-up): reads the AFB
feed's state out of the running unit and prints it against expectations, so one fresh-boot run
(fingerprint the broken link) without writing the eMMC or changing any firmware state. Poke use is
RAM-only (the window buffer + one-word copy stubs, as floor_emmc_lt.py); eMMC access is READ only
(the slot-119 header probe). NOT YET RUN ON DEVICE.

Run order: power-cycle the LT (fresh boot: the SDRAM guard pattern decays with runtime), load
preset 1A, HX Edit CLOSED, then:
    python auto/lt_store_diag.py [--cmd-va 0x100113dc] [--host-va 0x1001389c]
(--cmd-va/--host-va default to the INFO_MIRROR_STORE build's placement; the plain STORE build's
differ: read them from its build log lines "store (no NAM Full): cmd ..., host ...".)

What each reading means is printed inline. In short:
  SB_MAGIC/FN_LITE zero        -> nc_init never ran (boot hook)      [hypothesis B]
  APP_STARTED zero             -> afb_tick always returns early     [hypothesis A2]
  listener handler != afb_tick -> registration failed (UI_ADD)      [hypothesis A1]
  TREADY 0, DIRTY != 0         -> names never refilled (idle dead)  [hypothesis B2]
  capacity != 0x400000/POOL_CAP or valid byte 0 -> fd_cap/fd_rec off [hypotheses C/D]
  IR_MUTEX_A owner stuck       -> try-locks always busy             [hypothesis I]
  slot 119 header words        -> record format (ce_read_lite view) [hypothesis R]
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import floor_emmc_lt as le  # noqa: E402
import nam_store as ns  # noqa: E402

APP_STARTED = 0x2818640C
BUSY = 0x281916C9            # LT LOADING byte (Floor 0x2818A325); not 0x2818B470, a separate busy guard
LATCH471 = 0x2818B471        # the neighbour byte mistaken for BUSY in the first LT host bin (never cleared)
IR_MUTEX_A_LT = 0x28196C5C
RC_DSP_LT = (0x28162ABC, 0x2816CF64)
D_LSN_HOST = 0x20


def copy1_stub(src):
    """ldr r0,=src; ldr r0,[r0]; ldr r1,=BUF; str r0,[r1]; bx lr; nop (floor_emmc_lt.card_stub's encoding)."""
    code = struct.pack("<6H", 0x4802, 0x6800, 0x4902, 0x6008, 0x4770, 0xBF00)
    return code + struct.pack("<2I", src, le.BUF)


class Diag:
    def __init__(self, poke=None, ctl=None):
        self.p = le.LTProbe(poke=poke, ctl=ctl)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.p.close()

    def peek(self, addr, n):
        pk = le.floor_peek.Peek(self.p.ctl)
        try:
            return pk.read(addr, n)
        finally:
            pk.close()

    def u32(self, addr):
        return struct.unpack("<I", self.peek(addr, 4))[0]

    def cave_word(self, addr):
        """One word from local SRAM (the cave) via a copy stub into the window buffer."""
        w = self.p._call(copy1_stub(addr))
        return struct.unpack_from("<I", w, le.BUF - le.WIN)[0]

    def run(self, cmd_va=0x100113DC, host_va=0x1001389C, slot=119, log=print):
        p = self.p
        p.check_window()
        log("[guard] window clean (fresh boot)")
        sb = dict(ns.SB_OFF)
        magic = self.u32(ns.SB + sb["MAGIC"])
        fn_lite = self.u32(ns.SB + sb["FN_LITE"])
        log(f"[SB] MAGIC={magic:#x} (want {ns.FN6C_MAGIC:#x}) FN_LITE={fn_lite:#x} "
            f"MOUNT={self.u32(ns.SB + sb['MOUNT'])} TREADY={self.u32(ns.SB + sb['TREADY'])} "
            f"DIRTY={[hex(self.u32(ns.SB + sb['DIRTY'] + 4 * k)) for k in range(4)]} "
            f"LDSP={self.u32(ns.SB + sb['LDSP']):#x} WGATE={self.u32(ns.SB + sb.get('WGATE', 0x34)):#x}")
        log(f"[flags] APP_STARTED={self.peek(APP_STARTED, 1)[0]} BUSY={self.peek(BUSY, 1)[0]} "
            f"LATCH471={self.peek(LATCH471, 1)[0]}")
        import nam_afb as na
        hsyms = na.load(host=True, lt=True)[1]
        data_va = host_va + hsyms["afb_data"]
        lsn = data_va + D_LSN_HOST
        handler = self.cave_word(lsn + 8)
        cls = self.cave_word(lsn + 0x10) & 0xFF
        name = b"".join(struct.pack("<I", self.cave_word(lsn + 0x11 + 4 * k)) for k in range(3)).split(b"\0")[0]
        log(f"[listener] handler={handler:#x} (want {(host_va + hsyms['afb_tick']) | 1:#x}) "
            f"class={cls} (want 3) name={name!r} (want b'nam_afb')")
        cmd_syms = ns.load("cmd", lite=True, lt=True)[1]
        log(f"[nc_boot] word={self.cave_word(cmd_va + cmd_syms['nc_boot']):#x}")
        for d, rc in enumerate(RC_DSP_LT):
            cap = self.u32(rc + 4)
            room = self.u32(rc + 8)
            cnt = self.u32(rc + 0x500C)
            valid = self.peek(rc + 0x5010, 1)[0]
            log(f"[DSP{d}] record {rc:#x}: capacity={cap:#x} room={room:#x} count={cnt} valid={valid}")
        own, cnt = struct.unpack("<2I", self.peek(IR_MUTEX_A_LT, 8))
        log(f"[IR_MUTEX_A {IR_MUTEX_A_LT:#x}] owner={own:#x} count={cnt}")
        sec = ns.BASE_SEC + slot * ns.SPF
        head = p.read(sec, 2)
        log(f"[slot {slot} @{sec:#x}] first words {[hex(x) for x in struct.unpack_from('<8I', head, 0)]} "
            f"md5(2 sectors)={hashlib.md5(head).hexdigest()}")
        self.feed_state(log)
        self.slot_headers(sec, slot, log)
        log("[done] all reads above are diagnostic evidence; nothing was written to the eMMC")

    def feed_state(self, log):
        """Round-3 discriminators: the feed's own counters/set bits and the core gate words."""
        sb = dict(ns.SB_OFF)
        u = lambda off: self.u32(ns.SB + off)
        log(f"[feed] LSTEP={u(sb['LSTEP']):#x} LREQ={u(sb['LREQ']):#x} LRES={u(sb['LRES']):#x} "
            f"LCNT={u(sb['LCNT'])} LFAIL={u(sb['LFAIL'])}")
        for name in ("LDIRTY", "LMIR0", "LMIR1", "LSTALE0", "LSTALE1"):
            words = [self.u32(ns.SB + sb[name] + 4 * k) for k in range(4)]
            log(f"[feed] {name}={[hex(w) for w in words]}")
        core = self.u32(0x284EE4E0)
        state = self.peek(core + 0x10, 1)[0] if core else -1
        log(f"[core] CORE_PTR word={core:#x} state(+0x10)={state} (core_enter wants 2; BUSY samples="
            f"{[self.peek(BUSY, 1)[0] for _ in range(3)]})")

    def slot_headers(self, sec, slot, log):
        """Both rJFS copies' CE headers (DATA0 / DATA0+COPY_BYTES) parsed against nam_store's format."""
        for label, off in (("copy0", ns.DATA0), ("copy1", ns.DATA0 + ns.COPY_BYTES)):
            s0 = sec + off // 512
            data = self.p.read(s0, 2)[off % 512:off % 512 + 160]
            magic, fmtkind, idx, layout, vmap, plen = struct.unpack_from("<6I", data, 0)
            name = data[0x30:0x30 + 32].split(b"\0")[0]
            sig = struct.unpack_from("<4I", data, ns.HDR_LEN)
            log(f"[slot {slot} {label}] magic={magic:#x} fmtkind={fmtkind:#x} (fmt={fmtkind & 0xFFFF} "
                f"kind={(fmtkind >> 16) & 0xFF} layer={fmtkind >> 24}) idx={idx} layout={layout:#x} "
                f"vmap={vmap:#x} plen={plen} name={name!r} payload0-3={[hex(x) for x in sig]}")


def main():
    a = sys.argv[1:]
    kw = {}
    i = 0
    while i < len(a):
        if a[i] == "--cmd-va":
            kw["cmd_va"] = int(a[i + 1], 0); i += 2
        elif a[i] == "--host-va":
            kw["host_va"] = int(a[i + 1], 0); i += 2
        elif a[i] == "--slot":
            kw["slot"] = int(a[i + 1], 0); i += 2
        else:
            sys.exit(__doc__)
    with Diag() as d:
        d.run(**kw)


if __name__ == "__main__":
    main()
