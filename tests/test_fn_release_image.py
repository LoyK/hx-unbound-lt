"""fn_release_image (the FN unit tests' release image): which images it takes. A set HX_FN_IMAGE that is not a
release FN6c image fails (BadImage, naming the path and the reason), never a skip; only an unset HX_FN_IMAGE with no
stock .hxf is Missing (the tests' skip). Fake images in tmp_path: nothing is built, no firmware is read."""
import hashlib
import os
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "helix-floor" / "floor"))
import fn_release_image as RI  # noqa: E402


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    for k in ("HX_FN_IMAGE", "HX_FLOOR_HXF", "NAM_FULL_A2", "HX_FN_IMAGE_FULL_ONLY"):
        monkeypatch.delenv(k, raising=False)
    RI._C.clear()
    yield
    RI._C.clear()


def fake(tmp_path, release=True, variant="FN6c", md5=None, json_text=None, lite=1):
    """An .hxf of a few bytes with the .fn2.json a build writes beside it (the fields check_image and lite() read)."""
    hxf = tmp_path / "img.hxf"
    hxf.write_bytes(b"not firmware")
    j = {"VARIANT": variant, "hxf_md5": md5 or hashlib.md5(hxf.read_bytes()).hexdigest(),
         "FN6C": {"IMAGES": {"carve": {"release": release}}, "ARM": {"lite": lite} if lite is not None else {}}}
    (tmp_path / "img.hxf.fn2.json").write_text(json_text if json_text is not None else json.dumps(j))
    return str(hxf)


def bad(monkeypatch, value, reason):
    monkeypatch.setenv("HX_FN_IMAGE", value)
    with pytest.raises(RI.BadImage) as e:
        RI.path()
    assert value in str(e.value) and reason in str(e.value), str(e.value)
    assert not isinstance(e.value, RI.Missing)


def test_release_image_is_taken(tmp_path, monkeypatch):
    hxf = fake(tmp_path)
    monkeypatch.setenv("HX_FN_IMAGE", hxf)
    assert RI.path() == hxf


def test_missing_file_fails(tmp_path, monkeypatch):
    bad(monkeypatch, str(tmp_path / "typo.hxf"), "no such file")


def test_missing_json_fails(tmp_path, monkeypatch):
    hxf = fake(tmp_path)
    (tmp_path / "img.hxf.fn2.json").unlink()
    bad(monkeypatch, hxf, ".fn2.json beside it")


def test_broken_json_fails(tmp_path, monkeypatch):
    bad(monkeypatch, fake(tmp_path, json_text="{"), "not JSON")


def test_other_variant_fails(tmp_path, monkeypatch):
    bad(monkeypatch, fake(tmp_path, variant="FN6b"), "not an FN6c image")


def test_json_of_another_file_fails(tmp_path, monkeypatch):
    bad(monkeypatch, fake(tmp_path, md5="0" * 32), "another file's")


def test_overlay_on_build_fails(tmp_path, monkeypatch):
    bad(monkeypatch, fake(tmp_path, release=False), "not a release build")


def test_no_record_of_release_fails(tmp_path, monkeypatch):
    hxf = fake(tmp_path)
    p = tmp_path / "img.hxf.fn2.json"
    j = json.loads(p.read_text())
    del j["FN6C"]["IMAGES"]["carve"]
    p.write_text(json.dumps(j))
    bad(monkeypatch, hxf, "not a release build")


def test_unset_without_stock_is_missing():
    with pytest.raises(RI.Missing):
        RI.path()


def test_build_env_has_no_capture(monkeypatch):
    """The kept image is the release build whatever this environment holds: NAM_* (NAM_FULL_A2, a debug build's
    capture, included) and FN6* never reach it."""
    monkeypatch.setenv("NAM_FULL_A2", "C:/somewhere/A2.nam")
    monkeypatch.setenv("NAM_AFB", "1")
    monkeypatch.setenv("FN6C_X", "1")
    env = RI.build_env("stage")
    assert not any(k.startswith(("NAM_", "FN6")) for k in env if k != "NAM_STAGE_DIR")
    assert env["NAM_STAGE_DIR"] == "stage" and env["PYTHONUTF8"] == "1"


def test_form_is_the_release_profiles(tmp_path, monkeypatch):
    """lite(): the image's form (FN6C.ARM lite) is the release profile's (fn_profile.RELEASE: the lite store), so a test
    of the release cannot run on a Full-only image unnoticed; a Full-only image only with HX_FN_IMAGE_FULL_ONLY=1, which then refuses a
    lite one."""
    monkeypatch.setenv("HX_FN_IMAGE", fake(tmp_path, lite=1))
    assert RI.lite() is True
    for lite in (0, None):                       # a Full-only image (lite 0, or a json from before the field)
        RI._C.clear()
        monkeypatch.setenv("HX_FN_IMAGE", fake(tmp_path, lite=lite))
        with pytest.raises(RI.BadImage) as e:
            RI.lite()
        assert "Full-only" in str(e.value) and "HX_FN_IMAGE_FULL_ONLY" in str(e.value), str(e.value)
        monkeypatch.setenv("HX_FN_IMAGE_FULL_ONLY", "1")
        assert RI.lite() is False
        monkeypatch.delenv("HX_FN_IMAGE_FULL_ONLY")
    RI._C.clear()
    monkeypatch.setenv("HX_FN_IMAGE", fake(tmp_path, lite=1))
    monkeypatch.setenv("HX_FN_IMAGE_FULL_ONLY", "1")
    with pytest.raises(RI.BadImage) as e:
        RI.lite()
    assert "HX_FN_IMAGE_FULL_ONLY" in str(e.value), str(e.value)


# ---- the build lock: its owner's pid, a dead owner's lock removed at once, a message when a wait starts ----

def dead_pid():
    """The pid of a process that has finished."""
    import subprocess
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """CACHE in tmp_path; time.sleep must never be reached (a test that waits replaces it)."""
    import time
    monkeypatch.setattr(RI, "CACHE", str(tmp_path / "cache"))

    def no_sleep(_):
        raise AssertionError("waited: the lock was not taken")
    monkeypatch.setattr(time, "sleep", no_sleep)
    return tmp_path / "cache"


def test_lock_holds_the_owner_pid(cache):
    out = str(cache / "k" / "img.hxf")
    assert RI._one_builder("k", out) is True
    assert (cache / "k.lock" / "pid").read_text().strip() == str(os.getpid())
    RI._release("k")
    assert not (cache / "k.lock").exists()
    RI._release("k")                                  # (a lock already gone: no error)


def test_pid_alive():
    assert RI._pid_alive(os.getpid()) is True
    assert RI._pid_alive(dead_pid()) is False


def test_dead_owners_lock_is_removed_at_once(cache):
    (cache / "k.lock").mkdir(parents=True)
    (cache / "k.lock" / "pid").write_text(str(dead_pid()))
    assert RI._one_builder("k", str(cache / "k" / "img.hxf")) is True        # no_sleep: no waiting
    assert (cache / "k.lock" / "pid").read_text().strip() == str(os.getpid())


def test_live_owners_lock_is_waited_for_with_one_message(cache, monkeypatch, capsys):
    import time
    (cache / "k.lock").mkdir(parents=True)
    (cache / "k.lock" / "pid").write_text(str(os.getpid()))                  # alive
    out = cache / "k" / "img.hxf"
    sleeps = []

    def sleep(_):
        sleeps.append(1)
        if len(sleeps) == 3:                          # the owner finishes: the image is kept
            out.parent.mkdir()
            out.write_text("x")
            (out.parent / "img.hxf.fn2.json").write_text("{}")
    monkeypatch.setattr(time, "sleep", sleep)
    assert RI._one_builder("k", str(out)) is False
    assert len(sleeps) == 3
    err = capsys.readouterr().err
    assert err.count("waiting") == 1 and "k.lock" in err and str(os.getpid()) in err, err


def test_old_lock_of_a_live_unrelated_pid_is_removed(cache):
    """A killed owner's pid may belong to another long-lived process by now: the age limit holds for every lock."""
    lock = cache / "k.lock"
    lock.mkdir(parents=True)
    (lock / "pid").write_text(str(os.getpid()))                              # alive, but not the owner
    old = lock.stat().st_mtime - 39000
    os.utime(lock, (old, old))
    assert RI._one_builder("k", str(cache / "k" / "img.hxf")) is True        # no_sleep: no waiting


def test_a_failed_pid_write_releases_the_lock(cache, monkeypatch):
    import builtins
    real = builtins.open

    def failing(f, *a, **kw):
        if str(f).endswith("pid") and "w" in (a[0] if a else kw.get("mode", "r")):
            raise OSError("disk full")
        return real(f, *a, **kw)
    monkeypatch.setattr(builtins, "open", failing)
    with pytest.raises(OSError):
        RI._one_builder("k", str(cache / "k" / "img.hxf"))
    monkeypatch.undo()
    assert not (cache / "k.lock").exists()
