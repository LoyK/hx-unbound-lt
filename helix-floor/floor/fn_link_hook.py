"""DSP 0's LP0 receive hook (the link-port receive callback of FN's endpoint), as the PM code from its callback label
on. fn2_ep.hook_text() renames the state words to the endpoint's.

Where it sits: *DM 0xC7495 (the receive callback) = t2_rx_cb, *DM 0xC7493 (the re-arm call) = t2_rearm. sw:00174bf6 is
the stock callback, sw:00177aac the stock re-arm (writes the callback to DM 0xC7495).
Behaviour: a frame of type 3 is checked (checksum over words 1..FR_CSUM-1 and the 16 samples), its entry (seq, echo,
arrival count and clock, flags, csum, 16 samples) is written to the ring, LP0 is re-armed as sw:00177aac does (without
its DM 0xC7495 / 0xC7497 writes) and the stock frame is left (RFRAME; return to sw:001779ea). Types 1 and 2 (and any
other) are counted and passed to the stock callback with every register, the stack and the frame as on entry.
"""
import t2_layout as tl


def hook_code():
    """The hook's code from t2_rx_cb: on (no section line)."""
    csum = "    R0 = DM(RX_BUF + 1);\n" + "".join(
        f"    R1 = DM(RX_BUF + {k});\n    R0 = R0 + R1;\n" for k in list(range(2, tl.FR_CSUM)) +
        list(range(tl.FR_SAMPLES, tl.FR_SAMPLES + 16)))
    copy = "".join(f"    R1 = DM(RX_BUF + FR_SAMPLES + {j});\n    DM({8 + j}, I4) = R1;\n" for j in range(16))
    return f"""t2_rx_cb:
    DM(HSCR + 0) = R2;                  // R2, R12 until the type is known (put back for the stock callback)
    DM(HSCR + 1) = R12;
    R2 = DM(RX_BUF);                    // the frame type (word 0)
    R12 = FRAME_TYPE3;
    COMP(R2, R12);
    IF EQ JUMP t2_rx3;
    R12 = 1;
    COMP(R2, R12);
    IF EQ JUMP t2_rx_t1;
    R12 = 2;
    COMP(R2, R12);
    IF EQ JUMP t2_rx_t2;
    R2 = DM(T2_BASE + S_RX_X);
    R2 = R2 + 1;
    DM(T2_BASE + S_RX_X) = R2;
    JUMP t2_rx_stock;
t2_rx_t1:
    R2 = DM(T2_BASE + S_RX_T1);
    R2 = R2 + 1;
    DM(T2_BASE + S_RX_T1) = R2;
    JUMP t2_rx_stock;
t2_rx_t2:
    R2 = DM(T2_BASE + S_RX_T2);
    R2 = R2 + 1;
    DM(T2_BASE + S_RX_T2) = R2;
t2_rx_stock:
    R2 = DM(HSCR + 0);
    R12 = DM(HSCR + 1);
    JUMP STOCK_CB;                      // sw:00174bf6, every register and the stack as on entry (ASTAT aside)

t2_rx3:                                 // ---- type 3: ours
    MODIFY(I7, -7);                     // the frame: DM(-2 .. -8, I6)
    DM(-2, I6) = R0;
    DM(-3, I6) = R1;
    R0 = DM(HSCR + 0);
    DM(-4, I6) = R0;                    // R2 as on entry
    DM(-5, I6) = R4;
    DM(-6, I6) = R8;
    R0 = DM(HSCR + 1);
    DM(-7, I6) = R0;                    // R12 as on entry
    R0 = I4;
    DM(-8, I6) = R0;                    // I4 (through R0: no DAG1 register stored through DAG1, as sw:00174bf6)
    R8 = EMUCLK;                        // R8 = the arrival time
{csum}    R1 = DM(RX_BUF + FR_CSUM);
    COMP(R0, R1);
    IF NE JUMP t2_rx_bad;
    R4 = DM(RX_BUF + FR_SEQ);           // R4 = seq
    R0 = DM(T2_BASE + S_RX3);
    R0 = PASS R0;
    IF EQ JUMP t2_rx_ng;                // the first good frame: no gap
    R1 = DM(T2_BASE + S_LAST_SEQ);
    R1 = R1 + 1;
    COMP(R4, R1);
    IF EQ JUMP t2_rx_ng;
    R1 = DM(T2_BASE + S_GAPS);
    R1 = R1 + 1;
    DM(T2_BASE + S_GAPS) = R1;
t2_rx_ng:
    R2 = DM(T2_BASE + S_RING_IDX);
    R1 = RING_MASK;
    R2 = R2 AND R1;                     // R2 = the entry's index, inside the ring whatever the word holds
    R1 = LSHIFT R2 BY 4;
    R12 = LSHIFT R2 BY 3;
    R1 = R1 + R12;                      // x RING_W (24)
    R12 = T2_BASE + S_RING;
    R1 = R1 + R12;
    I4 = R1;
    DM(0, I4) = R4;                     // seq
    R1 = DM(RX_BUF + FR_ECHO);
    DM(1, I4) = R1;                     // echo
    R1 = DM(BLOCK_CTR);
    DM(2, I4) = R1;                     // arr_count
    DM(3, I4) = R8;                     // arr_clk
    R1 = DM(RX_BUF + FR_FLAGS);
    DM(4, I4) = R1;                     // flags
    R1 = DM(RX_BUF + FR_CSUM);
    DM(5, I4) = R1;                     // csum
{copy}    R2 = R2 + 1;
    R1 = RING_MASK;
    R2 = R2 AND R1;
    DM(T2_BASE + S_RING_IDX) = R2;      // the next entry, after this one is whole
    R0 = R0 + 1;
    DM(T2_BASE + S_RX3) = R0;
    DM(T2_BASE + S_LAST_SEQ) = R4;
    JUMP t2_rx_arm;
t2_rx_bad:
    R0 = DM(T2_BASE + S_CSUM);
    R0 = R0 + 1;
    DM(T2_BASE + S_CSUM) = R0;
t2_rx_arm:                              // LP0 re-armed as sw:00177aac, without its DM 0xC7495 / 0xC7497 writes
    R0 = 1;
    DM(LCTL0) = R0;
    R0 = RX_BUF;
    DM(IILB0) = R0;
    R0 = 1;
    DM(IMLB0) = R0;
    R0 = FRAME_WORDS;
    DM(CLB0) = R0;
    R0 = 0x403;
    DM(LCTL0) = R0;
    R0 = DM(-8, I6);
    I4 = R0;
    R0 = DM(-2, I6);
    R1 = DM(-3, I6);
    R2 = DM(-4, I6);
    R4 = DM(-5, I6);
    R8 = DM(-6, I6);
    R12 = DM(-7, I6);
    I12 = DM(M7, I6);                   // the return to sw:001779ea
    RFRAME;
    JUMP (M14, I12);

t2_rearm:                               // *DM 0xC7493: our callback for the stock one, into sw:00177aac
    R12 = T2_RX_CB;
    JUMP STOCK_REARM;
"""
