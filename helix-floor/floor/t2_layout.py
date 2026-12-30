"""The DSP link port between the two SHARCs: the stock addresses and the frame the FN kernel uses (DSP 0 -> DSP 1 audio
frames, DSP 1 -> DSP 0 return frames).

Behaviour. The stock firmware exchanges one 0x404-word frame per 16-sample block over link port 0 / 1 (DMA into RX_BUF,
out of the buffer *DM TX_FREE); LP0_REARM_PTR / LP0_CB_PTR and LP1_FN_PTR / LP1_CB_PTR / LP1_ARG are the function-pointer
slots the stock code calls through (the receive callback, the re-arm, DSP 1's first-start routine, which installs the
re-start at its first send: DM LP1_FN_PTR = STOCK_LP1START afterwards). A kernel hooks the receive callback by writing
its own address into LP0_CB_PTR / LP0_REARM_PTR, and puts STOCK_CB / STOCK_REARM back to unhook.

The frame (type 3): word 0 the type, word 1 seq, word 2 the echo of the last frame received, word 3 the flags, word 4 the
checksum (frame_csum: the 32-bit wrapping sum of words 1..3 and 5..20, the samples as their bits), words 5..20 the 16
samples. The forward link carries audio on channel CH_AUDIO, the echo on CH_ECHO and a marker (MARKER) on CH_MARK; the
payload of the stock send sits at *DM FWD_TX_PTR, the received one at *DM FWD_RX_PTR, the frame header 4 words, channel
c's samples at + c * 16. The receive ring has RING_N entries of RING_W words. A link DMA stays inside one internal RAM
block (BLOCKS, normal words [lo, hi)).

STAGING CONTRACT of a kernel module (NAM_KERNEL=<module>; NAM_DIAG=1, so no KernelCheck):
- stage_model.py: `Layout()` with no arguments, with `.inst_dm_need`, `.inst_pm_need` (the graph member's and the
  registry record's instance sizes) and `.sdram_words()` (the member's SDRAM). Optional `PEDAL`, `LAYERS` (default
  False; then no `LAYER_MODELS`).
- stage_kernel.py: `build(tables_base=...) -> (asm, lay)`; `REGIONS3` (or `REGIONS`): {name: (lo, hi)}, every PM and
  DM section inside one (an "RX" key needs `lay.rg.spare()`: leave it out); `lay.ddr2_to` (= tables_base when there
  are no DDR2 tables; any `.section dm` in [tables_base, ddr2_to) must be one run, appended to Blob 0); `nm` with
  `NW3` (and a settable `MAX_STEADY`: build_floor2 always sets NAM_MAX_STEADY); `nf.nw(n)` or `nw(n)` (normal words of
  n instructions); the asm must define `CUSTOM_AMP_ENTRY` (the registry record's entry).
- stage_slots2.py and stage_main.py do not import the kernel. build_floor2.py chooses the module by NAM_KERNEL.
ENTRY / EXIT (CUSTOM_AMP_ENTRY, ISA code, called by the stock dispatcher once per 16-sample mono block): on entry I0 =
the instance's DM block (DM(7, I0) = the Model knob), I8 = its PM block, I1 = the 16 input samples, I2 = the 16 output
samples (floats). A kernel saves every register it uses, BIT CLR MODE1 PEYEN | BDCST9; BIT SET MODE1 CBUFEN; L registers
0 while running. Exit: restore everything, L0-L5 and L8-L11 = 0, MODE1 last, NOP, RTS (LR). It never touches IRPTEN for
long and never LIRPTL (P9I is link port 1).

Cycles: 150,000 per block (450 MHz, the repo's meter scale).
"""

import os

LT = os.environ.get("NAM_LT") == "1"

# internal RAM blocks, normal words [lo, hi): the boot data's extent; a link DMA stays inside one
BLOCKS = ((0x92000, 0x9E000), (0xB2000, 0xBE000), (0xC0000, 0xC8000), (0xE0000, 0xE8000))

CYCLES_PER_BLOCK = 150000

# ---- the type-3 frame (0x404 words on the link; words 0..20 are ours)
FR_TYPE, FR_SEQ, FR_ECHO, FR_FLAGS, FR_CSUM, FR_SAMPLES = 0, 1, 2, 3, 4, 5
FRAME_TYPE3 = 3
FRAME_WORDS = 0x404
RING_N, RING_W = 4, 24      # the receive ring: entry = {seq, echo, arr_count, arr_clk, flags, csum, pad, pad, 16 samples}

# ---- forward link (DSP 0 -> DSP 1 audio frame)
CH_AUDIO, CH_ECHO, CH_MARK = 44, 45, 46
MARKER = 0x7E57A11E
FWD_TX_PTR, FWD_RX_PTR = (0xC74C4, 0xC74C5) if LT else (0xC74D2, 0xC74D3)

# ---- stock addresses (DM normal words, sw: VISA code, IOP registers)
# LT twins verified against stock LT Entry 2 (Block 2 DM globals -0xE / -0x10; VISA code -0x11 / -0x19)
ROLE = 0xC7352 if LT else 0xC7360
LP0_REARM_PTR, LP1_FN_PTR, LP0_CB_PTR, LP1_CB_PTR, LP0_ARG, LP1_ARG = (
    (0xC7485, 0xC7486, 0xC7487, 0xC7488, 0xC7489, 0xC748A) if LT else
    (0xC7493, 0xC7494, 0xC7495, 0xC7496, 0xC7497, 0xC7498)
)
LINK_OBJ, TX_FREE, RX_BUF = (0xC5080, 0xC5084, 0xC548E) if LT else (0xC5090, 0xC5094, 0xC549E)
BLOCK_CTR, REVPID, IDLE_WORD, SKIPPED = (
    (0xC7E93, 0x30026, 0xC3B8D, 0xC74B8) if LT else
    (0xC7EA1, 0x30026, 0xC3B9B, 0xC74C6)
)
STOCK_CB, STOCK_REARM, STOCK_TXDONE = (
    (0x174BE5, 0x177A93, 0x174B15) if LT else
    (0x174BF6, 0x177AAC, 0x174B26)
)
STOCK_LP1START, STOCK_LP1FIRST = (
    (0x177A4F, 0x1779F0) if LT else
    (0x177A68, 0x177A09)
)     # DM LP1_FN_PTR: the first-start routine, then the re-start
LCTL0, IILB0, IMLB0, CLB0 = 0x4C00, 0x4C18, 0x4C19, 0x4C1A
LCTL1, IILB1, IMLB1, CLB1 = 0x4C20, 0x4C38, 0x4C39, 0x4C3A


def ch_offset(ch):
    """Word offset of forward channel ch's sample 0 in the payload at *DM FWD_TX_PTR (sample k at + k): 16 words a
    channel; the receive side reads *DM FWD_RX_PTR + ch * 16 the same way."""
    return ch * 16


def frame_csum(words):
    """The frame checksum: 32-bit wrapping sum of words 1..3 and 5..20 (the samples as their bits)."""
    return sum(words[1:4] + words[5:21]) & 0xFFFFFFFF
