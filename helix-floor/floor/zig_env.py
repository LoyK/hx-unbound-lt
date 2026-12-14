"""The environment for a zig (pip install ziglang) call: a warm, shared GLOBAL cache and a per-call LOCAL one.

zig builds its own helpers (objcopy, the clang runtime pieces) into ZIG_GLOBAL_CACHE_DIR on first use: ~7.5 s per call with a
fresh directory, ~0.2 s with a warm one. So the modules that assemble with zig take their global cache from here (the four
Look A modules, io_meter, look_boot, look_header and look_panel, are excluded: they keep a per-call cache, because
m4/look_a.json pins their MD5s):

    <worktree>/.zig-cache-global     (git-ignored), or the directory in the environment variable HX_ZIG_CACHE (it wins).

The global cache is content-addressed and file-locked: zig is built for several processes sharing it. The LOCAL cache stays
per call (a directory under the call's temporary folder) so two builds never meet in one output folder.

Only the tools that start zig import this module (always inside the function that does it), so the browser build, which
never starts zig, does not carry it."""
import os

ENV_VAR = "HX_ZIG_CACHE"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # <worktree>/helix-floor/floor/ -> <worktree>


def global_cache_dir():
    """The shared global cache directory (created)."""
    d = os.environ.get(ENV_VAR) or os.path.join(ROOT, ".zig-cache-global")
    os.makedirs(d, exist_ok=True)
    return os.path.abspath(d)


def zig_env(local_dir):
    """os.environ plus ZIG_LOCAL_CACHE_DIR = local_dir (per call) and ZIG_GLOBAL_CACHE_DIR = the shared directory."""
    return dict(os.environ, ZIG_LOCAL_CACHE_DIR=local_dir, ZIG_GLOBAL_CACHE_DIR=global_cache_dir())
