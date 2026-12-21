"""The Floor's per-snapshot store as the UI keeps it (firmware 3.80.0), read from session 1 / recording F dumps
(firmware-tests\\snapshot-keep-20261220\\floor1, floorF; KEEP-DESIGN.md). Offline helpers only: no hardware.

Eight snapshot records of REC bytes from REC0 (UI model 0x28180750 + 0xd49a). Record k: at +ENT_OFF an array of
NENT entries of ENT bytes, entry j belonging to row j of the UI's controller table (UI model + 0x14c, 0x48 B a row):
{row j (or FREE 0x40, or DROPPED 0x18 once a type change removed the entry), the value's type (2 int, 3 float, ...),
u32 value little-endian (unaligned), 0}; at +NAME_OFF the snapshot's name. The active snapshot (0-based) is the byte
SNAP_NOW, the one before it SNAP_NOW + 1.

What the recordings show (whole-SDRAM diff D0 / D1 of recording F): a knob turn on snapshot 3 changed only snapshot 3's
entry here (and transient stack / message buffers): no other copy of the value in SDRAM. A type change (the Version
step) marks every entry of the block's rows DROPPED and compacts the values (row 1's values land in entry 0: Model's
per-snapshot numbers are overwritten); a press-and-turn re-creates the entry at the first free row with the value of
the moment in all eight records.
"""
import struct

UI_MODEL = 0x28180750
TABLE = UI_MODEL + 0x14C                # 0x2818089c, 64 rows of 0x48 B
ROW, NROW = 0x48, 64
REC0 = 0x2818DBEA                       # UI_MODEL + 0xd49a
REC, NSNAP = 0x2D4, 8
ENT_OFF, ENT, NENT = 0x4E, 7, 64
NAME_OFF = 0x2C4
SNAP_NOW = 0x2818F2B3                   # REC0 + 8 REC + 0x29
FREE, DROPPED = 0x40, 0x18
SNAP_CTL = 0x13
SPAN = NSNAP * REC                      # 0x16a0: all eight records


def entry_addr(k, j):
    """Snapshot k's (0-based) entry for controller-table row j."""
    assert 0 <= k < NSNAP and 0 <= j < NENT
    return REC0 + REC * k + ENT_OFF + ENT * j


def value_addr(k, j):
    return entry_addr(k, j) + 2


def decode_entry(e):
    """7 bytes -> (row byte, type, value: float for type 3, else the u32)."""
    t = e[1]
    v = struct.unpack_from("<f", e, 2)[0] if t == 3 else struct.unpack_from("<I", e, 2)[0]
    return e[0], t, v


def encode_value(t, v):
    return struct.pack("<f", v) if t == 3 else struct.pack("<I", v)


def name(recs, k, base=REC0):
    o = REC * k + NAME_OFF + (REC0 - base)
    return recs[o:o + 16].split(b"\0")[0].decode("ascii", "replace")


def entries(recs, base=REC0):
    """recs: the bytes read from `base` (covering REC0 .. REC0 + SPAN) -> {k: {j: (row, type, value)}} of the entries
    that are not FREE."""
    out = {}
    for k in range(NSNAP):
        d = {}
        for j in range(NENT):
            o = entry_addr(k, j) - base
            e = recs[o:o + ENT]
            if e[0] != FREE:
                d[j] = decode_entry(e)
        out[k] = d
    return out


def block_rows(table, block):
    """The used rows of the block's parameters (erow_of's test), in row order."""
    out = []
    for j in range(NROW):
        r = table[ROW * j:ROW * (j + 1)]
        if r[0x44] != FREE and not r[0x28] and not r[0x46] and struct.unpack_from("<I", r, 0x2C)[0] == block:
            out.append(j)
    return out


# ---- the stock's own changes, as recording F saw them (floorF rec-N / tab-N; test_snapshot_store replays them) ----
def drop(table, recs, block):
    """The stock type change on `block` (rec-1 -> rec-2, tab-1 -> tab-2): its rows freed (links, controller, both bounds
    cleared; +0x44 FREE, +0x45 0; the slot and the rest stay) and, in every record, the block's entries marked DROPPED
    with the values moved down one place (entry of the i-th row = the (i+1)-th row's type and value; the last its own):
    with Model in row 0 and Input in row 1 both entries end on Input's value, Model's numbers are gone. (Seen with two
    rows; more rows are this rule's guess.) table, recs: bytearrays (TABLE.., REC0..)."""
    rows = block_rows(table, block)
    for k in range(NSNAP):
        old = {j: bytes(recs[entry_addr(k, j) - REC0:entry_addr(k, j) - REC0 + ENT]) for j in rows}
        for i, j in enumerate(rows):
            src = old[rows[min(i + 1, len(rows) - 1)]]
            o = entry_addr(k, j) - REC0
            recs[o:o + ENT] = bytes([DROPPED]) + src[1:]
    for j in rows:
        o = ROW * j
        for a, n in ((0x00, 8), (0x10, 4), (0x18, 16)):
            table[o + a:o + a + n] = bytes(n)
        table[o + 0x44], table[o + 0x45] = FREE, 0
    return rows


def recreate(table, recs, ctl, word, block, slot, byte, x, rtype, value, lo, hi):
    """The Controller knob's assignment 0x280a8d68 (press-and-turn: tab-2 -> tab-3, rec-2 -> rec-3 before the turn's own
    write): the first free row j gets the entry ({rtype, lo} {rtype, hi} its bounds, +0x44 j, +0x45 1) and every
    record's entry j the value of the moment {j, rtype, value}. -> j (None: no free row). value / lo / hi: u32 words."""
    for j in range(NROW):
        o = ROW * j
        if table[o + 0x44] == FREE:
            break
    else:
        return None
    r = bytearray(table[o:o + ROW])
    r[0:8] = struct.pack("<II", TABLE + o, TABLE + o)        # the links: the list's own (not compared)
    r[0x10:0x14] = struct.pack("<I", ctl)
    struct.pack_into("<I", r, 0x14, word)
    r[0x18:0x28] = bytes([rtype, 0, 0, 0]) + struct.pack("<I", lo) + bytes([rtype, 0, 0, 0]) + struct.pack("<I", hi)
    r[0x28] = 0
    struct.pack_into("<IiI", r, 0x2C, block, -3 if x else -2, slot)
    r[0x38] = byte
    struct.pack_into("<I", r, 0x3C, x)
    r[0x44], r[0x45], r[0x46] = j, 1, 0
    table[o:o + ROW] = r
    for k in range(NSNAP):
        e = entry_addr(k, j) - REC0
        recs[e:e + ENT] = bytes([j, rtype]) + struct.pack("<I", value) + b"\0"
    return j


def set_value(recs, k, j, value):
    """A knob turn on snapshot k (playing): its record's entry j follows (rec-0 -> rec-1, and the turn after rec-3's
    re-create)."""
    o = entry_addr(k, j) - REC0 + 2
    recs[o:o + 4] = struct.pack("<I", value)


def snap_rows(table, block):
    """The controller table's bytes (NROW rows from TABLE) -> {row j: parameter slot} of the block's snapshot entries
    (used rows: +0x44 not FREE, +0x28 0 kind, +0x46 0, +0x2c the block, +0x10 SNAP_CTL)."""
    out = {}
    for j in range(NROW):
        r = table[ROW * j:ROW * (j + 1)]
        if r[0x44] == FREE or r[0x28] or r[0x46]:
            continue
        if struct.unpack_from("<I", r, 0x2C)[0] == block and r[0x10] == SNAP_CTL:
            out[j] = struct.unpack_from("<I", r, 0x34)[0]
    return out
