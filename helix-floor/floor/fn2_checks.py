"""The image checks of build_floor2.py (--full): run on the staged image before it is packed, with
this image's kernel and layout:
- the ARM side as FULLNAM1's: the 8 bytes at fullnam_guard.PATCH_SITE are the window to the record-reset guard, the
  guard's bytes = fullnam_guard.build(guard, the NAM model's symbol in the image); Table 1's NAM row costs COST (4000);
- Blob 0: word 0x10 (the class table) unmoved, the graph as stage_model's, its tail nam_full2_floor.model_table(),
  which is FULLNAM1's table but the 24 deadline words (fn2_layout.DL) and the sum; the NAM member's SDRAM budget;
- Entry 2 = stage_model's + the kernel's blocks before FINAL_INIT, nothing else: code only in the six sections of
  fn2_layout (KCODE in R1, KCODE2 in R2', the HV_N hook vectors at PATCH_NW, LKA, EP0 inside DSP 1's near-ring words,
  LKB), each within its maximum; boot data only the state block (boot_state());
- static memory: every section, SEND_BUF, MIRROR, the endpoint's state / ring words lie in a static
  region (fn1_layout.REGIONS: cut out of stock's heaps by stage_slots2, the guard words kept) and in no heap; the
  link DMA's window SEND_BUF .. + FRAME_WORDS stays inside Block 0's mapped words and is fn2_layout.DMA_WINDOW: R3'
  (the only part this image writes), stock .bss, then heap d's first words READ ONLY (no
  place in R3' keeps a 0x404-word window clear of heap d; a link test window read the same words on the unit).
Returns the numbers of <out>.fn2.json (hxf_md5 added after the pack)."""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def static_memory(L):
    """The static-memory check on the layout. Returns the checked ranges."""
    import nam_floor2 as n2
    regs = [(a + (L.GUARD if k != "R1" else 0), b) for k, (a, b) in L.REGIONS.items()]
    assert n2.HEAP_A2[0] == L.HEAPS["a (H0)"][0] and n2.HEAP_B2[0] == L.HEAPS["b (H1)"][0], "heap bases moved"
    assert L.REGIONS["R3"][0] <= n2.HEAP_A2[1] + L.GUARD and L.REGIONS["R2"][0] <= n2.HEAP_B2[1] + L.GUARD
    assert n2.HEAP_A2[1] <= L.REGIONS["R3"][0] and n2.HEAP_B2[1] <= L.REGIONS["R2"][0], "a heap reaches a region"
    ours = {"EP0": (L.EP0_NW, L.EP0_NW_END), "LKB": (L.LKB_NW, L.LKB_NW_END), "LKA": (L.LKA_NW, L.LKA_NW_END),
            "patch": (L.PATCH_NW, L.PATCH_NW_END), "SEND_BUF": (L.SEND_BUF, L.SEND_BUF + L.SEND_WORDS),
            "MIRROR": (L.MIRROR, L.MIRROR + L.MIRROR_N), "E state": (L.E_BASE, L.E_BASE + L.E_WORDS),
            "E ring": (L.E_RING, L.E_DATA_END), "link state": (L.FN_BASE + 52, L.FN_BASE + 64)}
    for name, (a, b) in ours.items():
        assert any(lo <= a and b <= hi for lo, hi in regs), f"{name} {a:#x}..{b:#x}: not in a static region"
        for hn, (h0, h1) in L.HEAPS.items():
            assert b <= h0 or a >= h1, f"{name} {a:#x}..{b:#x} inside heap {hn}"
    lo, hi = L.SEND_BUF, L.SEND_BUF + L.FRAME_WORDS
    assert L.BLOCK0[0] <= lo and hi <= L.BLOCK0[1], f"the link DMA's window {lo:#x}..{hi:#x} leaves Block 0"
    w = L.DMA_WINDOW
    assert w[0][1] == lo and w[-1][2] == hi and all(w[k][2] == w[k + 1][1] for k in range(len(w) - 1))
    assert [x[3] for x in w] == [True, False, False] and w[0][2] == L.REGIONS["R3"][1] and w[2][1] == L.HEAP_D[0]
    return ours, w


def _arm(old, new, s4, mlog, cost, F, L, G, sm):
    """fn2_checks' ARM block: -> (its log text, the Table 1 cost checked)."""
    win = new.rd(G.PATCH_SITE, 8)
    gva = struct.unpack('<I', win[4:])[0] & ~1
    assert win[:4] == struct.pack('<HH', 0xF8DF, 0xF000) and win == G.patch_bytes(gva), f"window {win.hex()}"
    sym = F.nam_symbol(s4)
    m = re.search(r"FULLNAM1 guard: (\d+) B at (0x[0-9a-f]+); NAM symbol (0x[0-9a-f]+);", mlog)
    assert m and int(m[2], 16) == gva and int(m[3], 16) == sym, (m and m[0], hex(gva), hex(sym))
    ga = G.build(gva, sym)
    gcode = ga.assemble()
    G.check(ga, gcode)
    assert int(m[1]) == len(gcode) and new.rd(gva, len(gcode)) == gcode, "the guard's bytes differ from build(base, symbol)"
    assert sm.CAVE <= gva and gva + len(gcode) <= sm.CAVE_END
    t1 = new.u32(sm.TAB1_BASE_PTRS[0])
    rows = [struct.unpack('<IHHI', new.rd(a, 12)) for a in range(t1, new.u32(sm.TAB1_END_PTR), 12)]
    row = [r for r in rows if r[0] == sym]
    assert L.COST == 4000
    cost = L.COST if cost is None else cost
    assert len(row) == 1 and row[0][3] == cost, row
    return (f"window {G.PATCH_SITE:#x} = {win.hex()}; guard {len(gcode)} B at {gva:#x}, NAM symbol {sym:#x}; Table 1 "
            f"NAM cost {row[0][3]}"), cost


def fn2_checks(s2, s3, s4, klog, mlog, ldr_blocks, cost=None, kernel="nam_full2_floor", arm=True, blob0_extra=0):
    """cost / kernel: --fn3 only (the debug overlay's fn3_checks): Table 1's NAM cost in that image and its kernel module; the
    defaults are FULLNAM2's (L.COST = 4000, nam_full2_floor).
    arm=False (FN6a): the ARM block (FULLNAM1's guard keyed on HD2_AmpNAMLite's symbol, the main row's cost) is
    skipped; FN6a's ARM checks are fn_arm_checks.fn6a_arm_checks (call it beside this).
    FN6a (the kernel module imported with NAM_FN6A=1, K.FN6A): blob0_extra = the words fn6a_images appended after the
    model table (their content: the overlay's fn6a_checks); the registry record's entry = ISLAND (K.registry_entry); PATCH = the
    island's section (not HV_N vectors); boot data = the state block, the island's span data (fn6a_island.island_boot)
    and SENT = K_F, each the kernel's dm section."""
    import importlib
    from upstream import TOOLS
    sys.path.insert(0, TOOLS)
    import l6ia
    import patch_amp as pa
    import fn1_arm_facts as F
    import fn2_layout as L
    import fullnam_guard as G
    import nam_full_floor as K1
    K = importlib.import_module(kernel)
    import stage_kernel as sk
    import stage_main as sm
    from stage_model import BLOB0_STOCK, BLOB0_CAP, HOOK_ID
    d2, d3, d4 = (pa.load_l6ia_from_any(p)[0] for p in (s2, s3, s4))
    # ARM: the window and the guard (FULLNAM1's, unchanged)
    old, new = sm.Image(pa.get_entry_swapped(d3, 0)), sm.Image(pa.get_entry_swapped(d4, 0))
    if arm:
        arm_line, cost = _arm(old, new, s4, mlog, cost, F, L, G, sm)
    else:
        arm_line, cost = "ARM block skipped (FN6a: fn_arm_checks.fn6a_arm_checks)", None
    assert old.rd(G.PATCH_SITE, 8) == G.PATCH_STOCK, f"stock bytes at {G.PATCH_SITE:#x}: {old.rd(G.PATCH_SITE, 8).hex()}"
    # Entry 5: Blob 0 and the model table
    w2, ln2, o2 = sk.blob0_tail(pa.get_entry_swapped(d2, 5))
    w4, ln4, o4 = sk.blob0_tail(pa.get_entry_swapped(d4, 5))
    tab, tab1 = K.model_table(), K1.model_table()
    assert w4[o4 + 0x10] == BLOB0_STOCK == L.CLASS_TABLE - L.BLOB0_DM, f"Blob 0 word 0x10 moved: {w4[o4 + 0x10]:#x}"
    fn6a = getattr(K, "FN6A", False)
    assert fn6a or not blob0_extra
    assert ln4 == ln2 + len(tab) + blob0_extra and w4[o4:o4 + ln2] == w2[o2:o2 + ln2], "Blob 0's graph changed in stage_kernel"
    assert list(w4[o4 + ln2:o4 + ln2 + len(tab)]) == tab, "Blob 0's tail is not the model table"
    assert ln4 <= BLOB0_CAP
    diff = [k for k in range(len(tab)) if tab[k] != tab1[k]]
    dl = [d & 0xFFFFFFFF for d in L.DL]
    k0 = next(k for k in range(len(tab) - 24) if tab[k:k + 24] == dl and tab1[k:k + 24] == [d & 0xFFFFFFFF for d in K1.L.DL])
    assert len(tab) == len(tab1) and set(diff) <= {2} | set(range(k0, k0 + 24)), "the model table differs from FULLNAM1's past the deadlines"
    assert tab[2] == sum(tab[K.MODEL_HDR:]) & 0xFFFFFFFF
    sd = [r for r in range(0x10, ln2 - 16) if w4[o4 + r + 6] == HOOK_ID and w4[o4 + r + 7] == 1 and w4[o4 + r + 9] == 1
          and (w4[o4 + r + 13], w4[o4 + r + 14]) == (L.INST_DM_WORDS, L.INST_PM_WORDS)]
    assert sd and all(w4[o4 + r + 15] == L.SDRAM_WORDS for r in sd), [hex(w4[o4 + r + 15]) for r in sd]
    # Entry 2: the kernel's blocks
    def raw2(d):
        e = l6ia.parse(d)[2]
        return d[e['payload_off']: e['payload_off'] + e['payload_len']]
    (wa, ba), (wb, bb) = ldr_blocks(raw2(d2)), ldr_blocks(raw2(d4))
    assert wa[:384] == wb[:384]
    fin = len(ba) - 1
    ins = bb[fin:len(bb) - 1]
    assert bb[:fin] == ba[:fin] and bb[-1] == ba[-1] and len(bb) == len(ba) + len(ins), "Entry 2: more than an insertion"
    src, lay = K.build(tables_base=sk.BLOB0_BASE + ln2)
    secs, syms = K.sasm.assemble(src, "nam_full2_floor.asm")
    entry = K.registry_entry(syms) if hasattr(K, "registry_entry") else L.KCODE_PM
    assert entry == (syms["ISLAND"] if fn6a else L.KCODE_PM)
    assert ins[-1][:3] == (4, 8, sk.HOOK_REC) and list(ins[-1][3]) == \
        [HOOK_ID, *sk.H822, entry, L.INST_DM_WORDS, L.INST_PM_WORDS], ins[-1]
    boot_dm = {}                                     # FN6a: the island's span data and SENT (the kernel's dm sections)
    if fn6a:
        for s_ in secs:
            if s_.kind == "dm" and s_.addr < 0x100000 and s_.addr != L.FN_BASE:
                boot_dm.update({s_.addr + k: v for k, v in enumerate(s_.words)})
    want = {s.addr: list(s.words) for s in secs if s.kind == "pm"}
    assert sorted(want) == sorted(a for _, a, _ in K.SECTIONS)
    limits = {a: (name, mx) for name, a, mx in K.SECTIONS}
    got, state, extra_dm = {}, {}, {}
    for tag, cnt, addr, pay in ins[:-1]:
        if tag == 5:
            assert addr in want and addr not in got, f"code block at PM {addr:#x}: not a section of the kernel"
            name, mx = limits[addr]
            n = len(want[addr])
            assert n <= mx and cnt in (n, n + (n & 1)), f"{name}: {cnt} instructions loaded, {n} assembled, max {mx}"
            lo = L.nw3(addr) if addr >= 0xE0000 else L.nw0(addr)
            hi = lo + K.nf.nw(cnt)
            assert any(a <= lo and hi <= b for a, b in L.REGIONS.values()), f"{name} at {lo:#x}..{hi:#x}"
            packed = list(L.pack48(want[addr] + [0] * (cnt - n)))
            assert list(pay) == packed, f"{name}: the loaded words are not the assembled section"
            got[addr] = (name, cnt, lo, hi)
        else:
            assert tag in (1, 4), f"block tag {tag} at {addr:#x}"
            if fn6a and all(addr + k in boot_dm for k in range(cnt)):
                extra_dm.update({addr + k: (pay[k] if tag == 4 else 0) for k in range(cnt)})
                continue
            assert L.FN_BASE <= addr and addr + cnt <= L.FN_BASE + L.STATE_WORDS, f"boot data at {addr:#x}: not the state"
            state.update({addr + k: (pay[k] if tag == 4 else 0) for k in range(cnt)})
    assert sorted(got) == sorted(want), "a kernel section is missing from Entry 2"
    by = {v[0]: v for v in got.values()}
    assert by["EP0"][2] == L.EP0_NW and by["EP0"][3] <= L.EP0_NW_END, "EP0 leaves the near rings' words"
    assert by["LKB"][3] <= L.LKB_NW_END and by["LKA"][3] <= L.LKA_NW_END == L.SEND_BUF
    assert by["KCODE"][3] <= L.KCODE_NW_END and by["KCODE2"][3] <= L.R2_FREE[1]
    if fn6a:                                         # the island's section (HV0..HV5 + the island), padded to a pair
        n_isl = lay.fn6a["n_isl"]
        assert by["PATCH"][1] == n_isl + (n_isl & 1) and by["PATCH"][3] <= L.PATCH_NW_END, by["PATCH"]
        assert extra_dm == boot_dm, "FN6a's boot data (island span data, SENT) is not the kernel's dm sections"
    else:
        assert by["PATCH"][1] == L.HV_N
    spans = sorted((v[2], v[3]) for v in got.values())
    assert all(spans[k][1] <= spans[k + 1][0] for k in range(len(spans) - 1)), "sections overlap"
    assert [state.get(L.FN_BASE + k) for k in range(L.STATE_WORDS)] == K.boot_state(), "state block: not boot_state()"
    n_all = int(re.search(r"kernel: (\d+) instructions", klog)[1])
    assert n_all == sum(len(v) for v in want.values()), (n_all, {a: len(v) for a, v in want.items()})
    ours, window = static_memory(L)
    for name in ("EP_RX_CB", "EP_REARM", "EP0_ENTRY", "LK1_PRE", "LK1_POST", "LK1_POST2"):
        assert name in syms, name
    sizes = {v[0]: len(want[a]) for a, v in got.items()}
    print(f"FULLNAM2 checks: {arm_line}; Blob 0 word 0x10 {w4[o4 + 0x10]:#x}; Blob 0 {ln2:#x} + model table "
          f"{len(tab)} = {ln4:#x} words (cap {BLOB0_CAP:#x}), sum {tab[2]:#010x}, {len(diff)} words off FULLNAM1's (the "
          f"deadlines, the sum); SDRAM {L.SDRAM_WORDS:#x}; sections " +
          ", ".join(f"{n} {sizes[n]} of {mx}" for n, _, mx in K.SECTIONS) +
          f"; state block {L.FN_BASE:#x} boot_state(); static memory: {len(ours)} ranges in R1 / R2' / R3', none in a "
          f"heap; link DMA window " + "; ".join(f"{n} {a:#x}..{b:#x}" for n, a, b, _ in window))
    return {"FN_BASE": f"{L.FN_BASE:#x}", "STATE_WORDS": L.STATE_WORDS, "LIMIT": L.LIMIT, "BORROW": list(L.BORROW),
            "model_sum": f"{tab[2]:#010x}", "kernel_instructions": sizes["KCODE"], "FN_VERSION": L.FN_VERSION,
            "COST": cost, "sections": {n: {"pm": f"{a:#x}", "instructions": sizes[n], "max": mx}
                                         for n, a, mx in K.SECTIONS},
            "SEND_BUF": f"{L.SEND_BUF:#x}", "MIRROR": f"{L.MIRROR:#x}", "E_BASE": f"{L.E_BASE:#x}",
            "E_RING": f"{L.E_RING:#x}", "PATCH_NW": f"{L.PATCH_NW:#x}", "PDATA": f"{L.PDATA:#x}",
            "ep_rx_cb": f"{syms['EP_RX_CB']:#x}", "ep_rearm": f"{syms['EP_REARM']:#x}",
            "REM": list(L.REM), "PATCH_MAX": L.PATCH_MAX, "WORST_BLOCK": L.WORST_BLOCK,
            "MODEL_STEADY": L.MODEL_STEADY, **{n: sizes[n] for n in ("KCODE", "KCODE2", "LKA", "EP0", "LKB")}}
