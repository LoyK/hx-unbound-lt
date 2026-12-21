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
