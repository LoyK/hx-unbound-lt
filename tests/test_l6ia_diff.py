"""l6ia.diff_detail: the text of a failed 'Entry k changed' assertion (fullnam_lock / fullnam_route / stage_full apply_l6ia),
so a flake says what differs (a flipped bit that a recomputation does not repeat, or a deterministic difference)."""
import l6ia


def test_equal_strings_differ_nowhere():
    s = l6ia.diff_detail(b"abcd" * 3, b"abcd" * 3)
    assert "0 differ" in s and "first at" not in s


def test_one_flipped_bit_is_located():
    a = bytearray(b"\x00" * 64)
    b = bytearray(a)
    b[37] ^= 0x10
    s = l6ia.diff_detail(bytes(a), bytes(b), True)
    assert "1 differ, the first at 0x25" in s and "00000000 vs 10000000" in s
    assert "recomputed from the same bytes: equal" in s


def test_a_repeated_difference_and_unequal_lengths():
    s = l6ia.diff_detail(b"abcd", b"abcdef", False)
    assert "4 vs 6 bytes, 0 differ" in s and "still different" in s


def test_a_failed_comparison_carries_the_detail():
    # the shape of the three apply_l6ia loops: the assertion text starts with "Entry k changed" and names the difference
    a, b = b"\x01\x02\x03\x04", b"\x01\x02\x07\x04"
    try:
        assert a == b, "Entry 15 changed: " + l6ia.diff_detail(a, b, a == b)
    except AssertionError as e:
        assert str(e).startswith("Entry 15 changed: 4 vs 4 bytes, 1 differ, the first at 0x2") and "still different" in str(e)
    else:
        raise AssertionError("no failure")
