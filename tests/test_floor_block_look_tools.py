"""floor_look.py and per-block looks (CONTRACT 7: store_input assign.blocks, block_look.py's table).

The Floor: test_floor_manifest's USB stand-in, with the world and stores of test_floor_link_look / test_floor_live_look.
A firmware with the block table puts "HXBL" in its RAM copy when Focus View first draws (`opened`: the card's table, or
an empty one); a firmware without it leaves that RAM alone and its identify query has no "blk" in feat."""
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_floor_live_look import world, sent, events, worker, SLOTS  # noqa: E402,F401  (world: the fixture)
import test_floor_manifest  # noqa: E402
from test_floor_manifest import LO, fl  # noqa: E402
from test_capture_set import N, MODELS  # noqa: E402
import block_look  # noqa: E402
import store_input  # noqa: E402

SYMS = [None] * N
SYMS[3], SYMS[4], SYMS[5] = "HD2_AmpAMono", "HD2_AmpAStereo", "HD2_AmpB"
EMPTY = b"HXBL" + struct.pack("<HH", 0, 1)


@pytest.fixture
def blocks_world(world, monkeypatch):
    import bg_store
    monkeypatch.setattr(bg_store, "categories", lambda: ({}, list(SYMS)))
    asked = []
    real = fl.floor_info.identify
    monkeypatch.setattr(fl.floor_info, "identify", lambda ctl: asked.append(1) or real(ctl))
    monkeypatch.setitem(test_floor_manifest.FLOOR_ENV, "NAM_BLOCK_LOOK", "1")        # built with per-block looks: "blk"
    world.asked = asked
    return world


def old_firmware(monkeypatch):
    monkeypatch.delitem(test_floor_manifest.FLOOR_ENV, "NAM_BLOCK_LOOK", raising=False)    # no "blk" in feat


def focus_reads_blocks(world):
    """Focus View's first paint on a firmware with the block table: the card's table into RAM, else an empty one."""
    card = world.floor.sectors(block_look.BL_SEC, block_look.BL_SECS)
    world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE] = card if block_look.parse(card) is not None \
        else EMPTY + bytes(fl.BLT_SIZE - 8)


def ram_blt(world):
    return block_look.parse(bytes(world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE]))


def card_blt(world):
    return block_look.parse(world.floor.sectors(block_look.BL_SEC, block_look.BL_SECS))


def look_file(world, name, blocks, stored=None, default="studio"):
    obj = json.loads(Path(world.input(SLOTS, default=default)).read_text(encoding="utf-8"))
    obj["backgrounds"]["assign"]["stored"] = {str(k): v for k, v in (stored or {}).items()}
    if blocks is not None:
        obj["backgrounds"]["assign"]["blocks"] = blocks
    path = world.tmp / f"{name}.json"
    path.write_text(json.dumps(obj), encoding="utf-8")
    return str(path)


def key(stored, who):
    return block_look.key(stored, who)


def val(scene=block_look.NO_SCENE, pic=block_look.NO_PICTURE):
    return block_look.value(scene, pic)


# ---- the store file and the table bytes ----------------------------------------------------------------------------------

def test_store_file_blocks_are_checked():
    ok = store_input._blocks({"3": {"HD2_AmpB": {"scene": "dusk"}, "slot:2": {"default": True}}, "4": {}}, "b")
    assert ok == {"3": {"HD2_AmpB": {"scene": "dusk"}, "slot:2": {"default": True}}}
    for bad in ({"1016": {}}, {"x": {}}, {"3": {"slot:0": {"scene": "a"}}}, {"3": {"slot:129": {"scene": "a"}}},
                {"3": {"a b": {"scene": "a"}}}, {"3": {"HD2_AmpB": {"scene": "a", "default": True}}},
                {"3": {"HD2_AmpB": {"picture": "file:x.png"}}}, {"3": {"HD2_AmpB": {"default": False}}}):
        with pytest.raises(store_input.StoreInputError):
            store_input._blocks(bad, "b")
    assert store_input.CONTRACT == 7


def test_the_table_from_a_look(blocks_world):
    sent(blocks_world)
    rec = fl.load_record(blocks_world.record)
    hdr = blocks_world.floor.sectors(fl.fea.STORE, fl.fea.HDR_SECTORS)
    inp = store_input.load(look_file(blocks_world, "b", {
        "3": {"HD2_AmpA": {"scene": "dusk", "picture": "model:HD2_AmpB"},           # mono and stereo: two entries
              "slot:21": {"default": True, "picture": "capture:tweed_bassman"}},
        "129": {"HD2_AmpB": {"picture": "model:HD2_Nothing"}, "HD2_Unknown": {"scene": "dusk"}}}))
    blt, missing = fl.block_bytes(inp, rec, hdr)
    tb = block_look.parse(blt)
    cap = rec["captures"]
    tweed = cap["pictures"][cap["set"]["sha"]["tweed_bassman"]]
    assert tb == {key(3, 3): val(1, 5 % MODELS), key(3, 4): val(1, 5 % MODELS),
                  key(3, block_look.NAM_WHO | 21): val(block_look.MODEL_SCENE, tweed)}
    assert missing == ["HD2_Unknown", "model:HD2_Nothing"], "said, never silently a wrong picture"
    assert fl.block_bytes(store_input.load(look_file(blocks_world, "n", None)), rec, hdr) == (None, [])


def test_more_than_the_floor_holds_is_refused(blocks_world):
    sent(blocks_world)
    rec = fl.load_record(blocks_world.record)
    hdr = blocks_world.floor.sectors(fl.fea.STORE, fl.fea.HDR_SECTORS)
    many = {str(p): {"HD2_AmpB": {"scene": "dusk"}} for p in range(block_look.MAX + 1)}
    with pytest.raises(fl.Stop) as e:
        fl.block_bytes(store_input.load(look_file(blocks_world, "m", many)), rec, hdr)
    assert e.value.extra["why"] == "block-table-full" and e.value.extra["count"] == block_look.MAX + 1


def test_ram_writes_never_scan_past_what_is_written():
    old = block_look.table({key(1, 5): val(1), key(2, 5): val(0), key(3, 5): val(1)})
    new = block_look.table({key(1, 5): val(0)})
    w = fl.blt_writes(old, new)
    assert w[0] == (fl.BLT + 4, struct.pack("<H", 1)), "fewer entries: the count first"
    w = fl.blt_writes(new, old)
    assert w[-1] == (fl.BLT + 4, struct.pack("<H", 3)), "more entries: the count last"
    assert all(a + len(b) <= fl.BLT + 8 + 8 * 3 for a, b in w), "nothing past the entries scanned"


# ---- live: a firmware with the table ------------------------------------------------------------------------------------

def _live(world):
    sent(world)
    focus_reads_blocks(world)
    w = worker(world, SLOTS, "studio")
    w.read()
    events(world)
    return w


def test_a_block_draft_shows_at_once_and_is_saved_with_the_preset(blocks_world):
    w = _live(blocks_world)
    assert w.st.blt_fw is True, "the RAM copy says so: no question asked"
    writes = len(blocks_world.floor.writes)
    draft = look_file(blocks_world, "draft", {"5": {"HD2_AmpB": {"scene": "dusk"}}})
    w.look(draft, "D", look_file(blocks_world, "saved", {}))
    live = events(blocks_world)[-1]
    assert ram_blt(blocks_world) == {key(5, 5): val(1)}, "on the screen now"
    assert live["draft"] is True and live["blocks"] == "live" and live["saving"] is False
    assert len(blocks_world.floor.writes) == writes and card_blt(blocks_world) is None, "nothing for the card"
    w.look(draft, "S", draft)                                   # Save preset: the same look saved
    live = events(blocks_world)[-1]
    assert live["draft"] is False and live["writes"] == 0 and live["saving"] is True
    w.save()
    saved = events(blocks_world)[-1]
    assert saved["event"] == "saved" and saved["emmc"] == ["block table"]
    assert card_blt(blocks_world) == {key(5, 5): val(1)}
    assert not blocks_world.asked, "a firmware whose RAM has the table is never asked"


def test_taking_block_looks_off_lowers_the_count_first(blocks_world):
    w = _live(blocks_world)
    two = look_file(blocks_world, "two", {"5": {"HD2_AmpB": {"scene": "dusk"}}, "6": {"HD2_AmpB": {"scene": "dusk"}}})
    w.look(two, "A", two)
    one = look_file(blocks_world, "one", {"6": {"HD2_AmpB": {"scene": "studio"}}})
    order = []
    real = fl.live_write
    fl_write = lambda p, st, plan: order.extend(plan["ram"]) or real(p, st, plan)  # noqa: E731
    blocks_world.mp.setattr(fl, "live_write", fl_write)
    w.look(one, "B", one)
    blt_runs = [(a, b) for a, b in order if fl.BLT <= a < fl.BLT + fl.BLT_SIZE]
    assert blt_runs[0] == (fl.BLT + 4, struct.pack("<H", 1))
    assert ram_blt(blocks_world) == {key(6, 5): val(0)}


def test_a_look_without_blocks_leaves_the_table(blocks_world):
    w = _live(blocks_world)
    one = look_file(blocks_world, "one", {"5": {"HD2_AmpB": {"scene": "dusk"}}})
    w.look(one, "A", one)
    w.save()
    events(blocks_world)
    w.look(look_file(blocks_world, "none", None, default="dusk"), "B")
    live = events(blocks_world)[-1]
    assert live["blocks"] is None and ram_blt(blocks_world) == {key(5, 5): val(1)}
    w.save()
    assert "block table" not in events(blocks_world)[-1]["emmc"] and card_blt(blocks_world) == {key(5, 5): val(1)}


def test_full_table_writes_nothing(blocks_world):
    w = _live(blocks_world)
    ram = bytes(blocks_world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE])
    writes = len(blocks_world.floor.writes)
    many = look_file(blocks_world, "many", {str(p): {"HD2_AmpB": {"scene": "dusk"}} for p in range(block_look.MAX + 1)})
    with pytest.raises(fl.Stop) as e:
        w.look(many, "M", many)
    assert e.value.extra["why"] == "block-table-full"
    assert bytes(blocks_world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE]) == ram
    assert len(blocks_world.floor.writes) == writes and w.st.waiting is None


# ---- live: the table not in RAM yet (Focus View not drawn a block since the Floor started) --------------------------------

def _before_the_table(world):
    """Sent, the header's RAM copy read (Focus View drew no block with a model yet), no block table in RAM: the edge where
    the header's state says "live" and the table's is not there."""
    sent(world)
    w = worker(world, SLOTS, "studio")
    clock = [1000.0]
    w.clock = lambda: clock[0]
    w.read()
    events(world)
    assert w.st.ram == "live" and w.st.ram_blt is None and w.st.blt_fw is None
    return w, clock


def test_a_block_draft_waits_for_the_table_then_goes_there_while_idle(blocks_world):
    w, clock = _before_the_table(blocks_world)
    draft = look_file(blocks_world, "draft", {"5": {"HD2_AmpB": {"scene": "dusk"}}})
    windows = blocks_world.floor.windows
    w.look(draft, "D", look_file(blocks_world, "saved", {}))
    live = events(blocks_world)[-1]
    assert live["blocks"] == "next-open" and live["draft"] is True and "when Focus View opens" in live["message"]
    assert blocks_world.floor.windows == windows + 1, "one RAM read for the table, on the change"
    assert ram_blt(blocks_world) is None and card_blt(blocks_world) is None, "a draft: nowhere yet, not on the card"
    assert len(blocks_world.asked) == 1 and w.st.blt_fw is True, "the identify query says the firmware has it"
    w.watch_blocks()
    assert blocks_world.floor.windows == windows + 1, f"at most one read every {fl.BLT_RECHECK} s"
    clock[0] += fl.BLT_RECHECK
    assert w.watch_blocks() is False and blocks_world.floor.windows == windows + 2, "read again: still not there"
    focus_reads_blocks(blocks_world)                            # Focus View draws a block: the card's table (none: empty)
    assert ram_blt(blocks_world) == {}, "the card's look, without the draft"
    clock[0] += fl.BLT_RECHECK
    assert w.watch_blocks() is True
    live = events(blocks_world)[-1]
    assert live["event"] == "live" and live["look"] == "D" and live["blocks"] == "live" and live["draft"] is True
    assert ram_blt(blocks_world) == {key(5, 5): val(1)}, "the draft on the screen now"
    assert card_blt(blocks_world) is None, "and still not on the card"
    clock[0] += fl.BLT_RECHECK
    windows = blocks_world.floor.windows
    assert w.watch_blocks() is False and blocks_world.floor.windows == windows, "the table read: no more reads"


def test_a_block_draft_waits_for_the_table_then_the_next_change_puts_it_there(blocks_world):
    w, clock = _before_the_table(blocks_world)
    saved = look_file(blocks_world, "saved", {})
    w.look(look_file(blocks_world, "d1", {"5": {"HD2_AmpB": {"scene": "dusk"}}}), "D1", saved)
    assert events(blocks_world)[-1]["blocks"] == "next-open"
    focus_reads_blocks(blocks_world)
    clock[0] += fl.BLT_RECHECK
    w.look(look_file(blocks_world, "d2", {"5": {"HD2_AmpB": {"scene": "dusk"}}, "6": {"HD2_AmpB": {"scene": "studio"}}}),
           "D2", saved)
    live = events(blocks_world)[-1]
    assert live["look"] == "D2" and live["blocks"] == "live"
    assert ram_blt(blocks_world) == {key(5, 5): val(1), key(6, 5): val(0)}


def test_the_save_catches_the_table_up_when_the_header_was_already_read(blocks_world):
    w, clock = _before_the_table(blocks_world)
    look = look_file(blocks_world, "b", {"5": {"HD2_AmpB": {"scene": "dusk"}}}, stored={5: "dusk"})
    draft = look_file(blocks_world, "d", {"5": {"HD2_AmpB": {"scene": "dusk"}}, "6": {"HD2_AmpB": {"scene": "dusk"}}},
                      stored={5: "dusk"})
    w.look(draft, "D", look)                                    # shown: two block looks; saved: one, and a preset scene
    assert events(blocks_world)[-1]["blocks"] == "next-open"
    focus_reads_blocks(blocks_world)                            # drawn before the save, within BLT_RECHECK: no tick read
    w.save()
    saved = events(blocks_world)[-1]
    assert saved["event"] == "saved" and "blocks" in saved["late"], "the header was live: the table caught up anyway"
    assert ram_blt(blocks_world) == {key(5, 5): val(1), key(6, 5): val(1)}, "the look shown, the draft's blocks too"
    assert card_blt(blocks_world) == {key(5, 5): val(1)}, "the card: the saved look only"


def test_block_looks_that_are_the_cards_need_no_read(blocks_world):
    w, clock = _before_the_table(blocks_world)
    look = look_file(blocks_world, "b", {"5": {"HD2_AmpB": {"scene": "dusk"}}})
    w.look(look, "A", look)
    w.save()                                                    # the card holds them now
    events(blocks_world)
    clock[0] += fl.BLT_RECHECK
    windows = blocks_world.floor.windows
    w.look(look, "B", look)
    assert events(blocks_world)[-1]["blocks"] == "next-open"
    clock[0] += fl.BLT_RECHECK
    assert w.watch_blocks() is False and blocks_world.floor.windows == windows, "Focus View reads them from the card"


# ---- a firmware without the table (the one on the Floor before it) -------------------------------------------------------

def test_old_firmware_gets_no_block_writes(blocks_world, monkeypatch):
    old_firmware(monkeypatch)
    sent(blocks_world)                                          # (Focus View opened: no HXBL, its RAM left alone)
    w = worker(blocks_world, SLOTS, "studio")
    w.read()
    events(blocks_world)
    assert w.st.blt_fw is None and not blocks_world.asked, "the read asks nothing"
    before = bytes(blocks_world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE])
    look = look_file(blocks_world, "b", {"5": {"HD2_AmpB": {"scene": "dusk"}}}, stored={5: "dusk"})
    w.look(look, "A", look)
    live = events(blocks_world)[-1]
    assert live["blocks"] == "no-firmware" and "can't show a look for one block" in live["message"]
    assert len(blocks_world.asked) == 1 and w.st.blt_fw is False
    w.save()
    saved = events(blocks_world)[-1]
    assert saved["emmc"] == ["scene table"], "the preset's own scene as before; no block table"
    assert bytes(blocks_world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE]) == before
    assert not any(s >= block_look.BL_SEC and s < block_look.BL_SEC + block_look.BL_SECS
                   for s, _ in blocks_world.floor.writes), "the block table's sectors never written"
    w.look(look, "B", look)
    assert len(blocks_world.asked) == 1, "asked once a worker"


def test_a_look_without_blocks_asks_nothing(blocks_world):
    sent(blocks_world)
    w = worker(blocks_world, SLOTS, "studio")
    w.read()
    w.look(look_file(blocks_world, "n", None, stored={5: "dusk"}), "A")
    w.save()
    assert not blocks_world.asked and w.st.blt_fw is None


# ---- look (USB), scenes, send ----------------------------------------------------------------------------------------------

def test_look_writes_card_and_ram(blocks_world):
    sent(blocks_world)
    focus_reads_blocks(blocks_world)
    code, ev = blocks_world.run("look", "--input", look_file(blocks_world, "b", {"5": {"HD2_AmpB": {"scene": "dusk"}}}),
                                "--record", blocks_world.record)
    assert code == 0 and ev[-1]["blocks"] == "live" and "block table" in ev[-1]["emmc"]
    assert card_blt(blocks_world) == ram_blt(blocks_world) == {key(5, 5): val(1)}


def test_look_on_old_firmware(blocks_world, monkeypatch):
    old_firmware(monkeypatch)
    sent(blocks_world)
    code, ev = blocks_world.run("look", "--input", look_file(blocks_world, "b", {"5": {"HD2_AmpB": {"scene": "dusk"}}}),
                                "--record", blocks_world.record)
    assert code == 0 and ev[-1]["blocks"] == "no-firmware" and "block table" not in ev[-1]["emmc"]
    assert card_blt(blocks_world) is None and not any(blocks_world.floor.mem[fl.BLT - LO:fl.BLT - LO + fl.BLT_SIZE])


def test_scenes_says_the_block_looks(blocks_world):
    w = _live(blocks_world)
    saved = look_file(blocks_world, "s", {"5": {"HD2_AmpB": {"scene": "dusk"}}})
    w.look(saved, "A", saved)
    w.save()
    w.look(look_file(blocks_world, "d", {"5": {"HD2_AmpB": {"default": True, "picture": "model:HD2_AmpA"}}}), "B", saved)
    w.release()
    code, ev = blocks_world.run("scenes", "--record", blocks_world.record)
    b = ev[-1]["blocks"]
    assert b["card"] == {"5": {"HD2_AmpB": {"scene": "dusk"}}}
    assert b["ram"] == {"5": {"HD2_AmpB": {"scene": "default", "picture": 3 % MODELS}}} and b["differ"] == ["5"]


def test_scenes_on_old_firmware_reads_only(blocks_world, monkeypatch):
    old_firmware(monkeypatch)
    sent(blocks_world)
    writes = len(blocks_world.floor.writes)
    code, ev = blocks_world.run("scenes")
    assert code == 0 and ev[-1]["blocks"] == {"card": None, "ram": None, "differ": []}
    assert len(blocks_world.floor.writes) == writes


def test_send_writes_the_block_table_when_the_file_has_one(blocks_world):
    blocks_world.usb()
    path = look_file(blocks_world, "send", {"5": {"HD2_AmpB": {"scene": "dusk", "picture": "capture:plexi_100"}}})
    code, ev = blocks_world.run("send", "--input", path, "--record", blocks_world.record, "--no-look-a")
    assert code == 0, ev
    rec = fl.load_record(blocks_world.record)
    plexi = rec["captures"]["pictures"][rec["captures"]["set"]["sha"]["plexi_100"]]
    assert card_blt(blocks_world) == {key(5, 5): val(1, plexi)}
