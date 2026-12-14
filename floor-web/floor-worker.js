// floor-worker.js - the HX Unbound Floor build (helix-floor/floor/build_floor2.py's stages) in the browser.
// Pyodide runs the repository's own Python on the user's stock Helix Floor 3.80.0 file, without the SHARC simulator check
// (minutes here), then compares the result's MD5 with the same mix built on a PC.
//
// In:  { stock: ArrayBuffer, options: { splash, pedal, meter, names, look, live } }
// Out: { type: "progress", step, of, text } | { type: "log", text }
//      { type: "done", file, bytes: ArrayBuffer, md5, mix, reference, tested, live } | { type: "error", text }
//      live: the developer file (<file>.live.json, as build_floor2.py writes it) for helix-floor/floor/auto's live tools, or null
//      reference: "match" | "differs" | "none" (no PC build recorded for this mix); tested: the mix has run on a Floor
"use strict";

var PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
var STOCK_MD5 = "805caa03e8a30fd6ff7892f32ed5a9f4";   // Helix_Floor_v3.80.0_0x7d01f5efb.hxf
var NAMES_CSV = "helix-floor/names/real_names.csv";
var SPLASH = "helix-floor/floor/splash/unbound_boot.png";

// A mix is a letter per toggle that is on: S boot screen, P NAM Pedal + NAM Lite 16 / 14, M meter and Focus View,
// N real-gear names, L the new screens (Look A, helix-floor/floor/stage_look.py; needs M), V live look, a preview (the
// bridge port 0x03F1 with its reply lock, bridge_port.py, and per-block looks, block_look.py; needs M).
// (P builds the extra NAM blocks together: the layer code is laid out for the pedal kernel.)
var REFERENCE = {        // mix -> MD5 of the PC build of the same mix (build_floor2.py, same environment)
  "": "a739f2c31de12b8963c8131a3df8843b",
  "S": "841fca78ad5eee199cd4492f663150d5",
  "P": "8ab12ea33329e12cd8d5188c25dbe404",
  "M": "4d04ef4a87a16e55d805c5c22a9fb4b1",
  "SP": "a9dacd63afef8a2ba03c0685bd8ae4c6",
  "SM": "b5462922c077a306754f816228c4f796",
  "PM": "0dd606f32accc41919a1359df54a8a59",
  "SPM": "6738d4220d029092ecf5a293a722c945",
  "N": "7b75bdd789ee8a8bcab08026a7508f3b",
  "SN": "ef1e23d9cddd146b42c983e1950fc081",
  "PN": "75ab0688b978fe59dee3301a93262622",
  "MN": "86d225367638983c9bee84d444b10ae1",
  "SPN": "43e6b531ad3f08cafd19ae6492af8c3f",
  "SMN": "22215c33c43b77dc22d8a2b87d0c6926",
  "PMN": "e017502e4ec3c704d0099fc4fed8d755",
  "SPMN": "77d19864b973b149f1d7697f88bc5849",
  "ML": "57d5402b5933d32b0d7871db972b09c9",
  "SML": "f5ede4b2327ab71ce676d8639a88808b",
  "PML": "49d213f8b1ebd40910dec53da98bfabd",
  "SPML": "210d4db346900596f17a5f5a9071c41a",
  "MNL": "8fd849afb85884f419301f40fcf1df6b",
  "SMNL": "48d0f2d65227aabe12042893a6f16a94",
  "PMNL": "0ec352c9db127e9e6961b7a3a64ca77d",
  "SPMNL": "369da1767d4ecf34cf7b35abd7ea64f6",
  "MV": "96a3d44a9db73cdbebce3812ffd30dbf",
  "SMV": "afb67693bd3e6d741f400ab08e7dfeb7",
  "PMV": "a4efb837fbaf28cb0963700c3fa72ea3",
  "SPMV": "797215dbb8d260d9e1f47d23c971994d",
  "MNV": "0239245994e5809d250b09c02646466e",
  "SMNV": "c9236d8d33acb575bcb21a8ed7b409ed",
  "PMNV": "f2a8c3c8e19f4322e73f44353b99a7ad",
  "SPMNV": "de980e0aabae9d377b8ab1eccb550ada",
  "MLV": "825d5fff5dd4467b7efe79a02553817c",
  "SMLV": "1f5010dbe4c9cf3dd2985eca86232d8d",
  "PMLV": "510163078074f9536508da61029bbf99",
  "SPMLV": "e7057379ba460259b13e16528cbcd370",
  "MNLV": "3ea56576f1a3afbb8f0556eb3ce11fe7",
  "SMNLV": "c8342e291cea4ebaf73d31c1bf6a6b9d",
  "PMNLV": "b7fe7efc43427742719ea6367edd9446",
  "SPMNLV": "cf306c00151df7d41bc3455ce9073db1",
};
var TESTED = {          // mix -> MD5 of the build that was run on a Helix Floor
  // (none of these images yet: dropping DSP_OPT's nonlin_taps_a/_b (#66) changed every image; SPMN c4cdd52b was play-tested 2026-11-29)
};
// The fingerprint of what the builds read (SOURCES, NAMES_CSV, SPLASH, BASE_ENV, TOGGLE_ENV; build_floor2.py) when REFERENCE was made.
// tests/test_floor_web_build.py fails when they change: rebuild the table with helix-floor/scripts/builder_references.py.
var INPUTS_SHA256 = "8734d379257f427a1fe9161270db6291fde4e6780db9bdd32e8a3250248e73e2";

// Every build: the faster two-NAM kernel layout, the DSP rewrites, the editor's screen mirror, the stopped-clock fix.
var BASE_ENV = {
  NAM_KERNEL: "nam_floor5", NAM_MAX_BLOCKS: "16", NAM_DIAG: "1",      // NAM_DIAG: no simulator check
  NAM_PAIR: "1", NAM_NOSENT: "1", NAM_LB_B0: "2", NAM_DSP_COST: "3250",
  NAM_SCREEN_MIRROR: "1", NAM_CLK_STOP: "1",
};
var TOGGLE_ENV = {
  pedal: { NAM_PEDAL: "1", NAM_LAYERS: "1" },        // NAM Pedal, NAM Lite 16 and NAM Lite 14
  meter: { NAM_DSP_METER: "1", NAM_FOCUS_VIEW: "1", NAM_EMMC_ART: "1" },
  names: { NAM_NAMES: "/work/names.csv" },
  live: { NAM_BRIDGE_PORT: "1", NAM_BLOCK_LOOK: "1" },  // live look: HX Edit Unbound's tools beside HX Edit, per-block looks
};

// What the build reads, relative to the repository root (the page sits in floor-web/).
var SOURCES = [
  "helix-floor/floor/upstream.py",
  "helix-floor/floor/arm_guards.py",
  "helix-floor/floor/ir_title.py",
  "helix-floor/floor/screen_mirror.py",
  "helix-floor/floor/dsp_meter.py",
  "helix-floor/floor/focus_emmc.py",
  "helix-floor/floor/block_look.py",
  "helix-floor/floor/bridge_port.py",
  "helix-floor/floor/clk_stop.py",
  "helix-floor/floor/ir_filter.py",
  "helix-floor/floor/partition_guard.py",
  "helix-floor/floor/spec555.py",
  "helix-floor/floor/unbound_info.py",
  "helix-floor/floor/floor_hxf.py",
  "helix-floor/floor/nam_floor.py",
  "helix-floor/floor/nam_floor2.py",
  "helix-floor/floor/nam_floor3.py",
  "helix-floor/floor/nam_floor5.py",
  "helix-floor/floor/nam_pedal.py",
  "helix-floor/floor/nam_cost.py",
  "helix-floor/floor/stage_slots.py",
  "helix-floor/floor/stage_slots2.py",
  "helix-floor/floor/stage_model.py",
  "helix-floor/floor/stage_kernel.py",
  "helix-floor/floor/stage_main.py",
  "helix-floor/floor/stage_dsp_opt.py",
  "helix-floor/floor/dsp_opt_port.py",
  "helix-floor/floor/dsp_opt_floor.json",
  "helix-floor/floor/stage_splash.py",
  "helix-floor/floor/build_floor.py",
  "helix-floor/floor/build_staged.py",
  "helix-floor/floor/build_test2b.py",
  "helix-floor/floor/build_test2c.py",
  "helix-floor/floor/m4/floor_dsp_meter.bin",
  "helix-floor/floor/m4/floor_dsp_meter.json",
  "helix-floor/floor/m4/floor_mirror.bin",
  "helix-floor/floor/m4/floor_mirror.json",
  "helix-floor/floor/m4/focus_emmc.bin",
  "helix-floor/floor/m4/block_look.bin",
  "helix-floor/floor/m4/block_look.json",
  "helix-floor/floor/m4/bridge_port.bin",
  "helix-floor/floor/m4/bridge_port.json",
  "helix-floor/floor/m4/ir_filter.bin",
  "helix-floor/floor/m4/ir_filter.json",
  "helix-floor/floor/m4/unbound_info.bin",
  "helix-floor/floor/m4/unbound_info.json",
  "helix-floor/floor/stage_look.py",            // Look A: its parts compiled ahead of time (m4/look_a.json lists them)
  "helix-floor/floor/look_layout.py",
  "helix-floor/floor/m4/look_a.json",
  "helix-floor/floor/m4/look_header.bin",
  "helix-floor/floor/m4/look_font.bin",
  "helix-floor/floor/m4/look_panel.bin",
  "helix-floor/floor/m4/look_panel_far.bin",
  "helix-floor/floor/m4/io_meter.bin",
  "helix-floor/floor/m4/look_reset.bin",
  "helix-floor/floor/m4/m0_idle.bin",
  "helix-floor/floor/m4/look_boot_1001fb34.bin",
  "helix-floor/floor/m4/look_boot_1001fedc.bin",
  "tools/hxf.py",
  "tools/l6ia.py",
  "tools/l6ia_verify.py",
  "tools/patch_amp.py",
  "tools/kit_patch_amp.py",
  "tools/sharc/entry4_blob.py",
  "tools/sharc/nam_lite.py",
  "tools/sharc/nam_multi.py",
  "tools/sharc/nam_multi_kernel.asm",
  "tools/sharc/nam_pack.py",
  "tools/sharc/sasm.py",
  "tools/sharc/ssim.py",
];

var DRIVER = [
  "import contextlib, hashlib, io, os, runpy, sys",
  "os.chdir('/repo')",
  "sys.modules['capstone'] = None          # (listing only; not in Pyodide)",
  "def setenv(pairs):",
  "    for k in [k for k in os.environ if k.startswith('NAM_')]:",
  "        del os.environ[k]",
  "    os.environ.update(pairs)",
  "    # the stages' modules read NAM_* when first imported: forget them, so each build sees its own toggles",
  "    for n, m in list(sys.modules.items()):",
  "        if str(getattr(m, '__file__', '') or '').startswith('/repo/'):",
  "            del sys.modules[n]",
  "def run(argv):",
  "    out = io.StringIO()",
  "    sys.argv = list(argv)",
  "    try:",
  "        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):",
  "            runpy.run_path(argv[0], run_name='__main__')",
  "    except SystemExit as e:",
  "        if e.code not in (None, 0):",
  "            raise RuntimeError(out.getvalue() + str(e.code))",
  "    return out.getvalue()",
  "def md5(path):",
  "    return hashlib.md5(open(path, 'rb').read()).hexdigest()",
].join("\n");

var py = null;

function post(m, t) { self.postMessage(m, t || []); }

async function put(rel) {
  var r = await fetch("../" + rel);
  if (!r.ok) throw new Error("Could not load " + rel + " (" + r.status + ")");
  var data = new Uint8Array(await r.arrayBuffer());
  py.FS.mkdirTree("/repo/" + rel.split("/").slice(0, -1).join("/"));
  py.FS.writeFile("/repo/" + rel, data);
}

async function boot() {
  importScripts(PYODIDE + "pyodide.js");
  var p = await loadPyodide({ indexURL: PYODIDE });
  await p.loadPackage(["numpy", "pillow"]);
  py = p;
  try {
    for (var i = 0; i < SOURCES.length; i++) await put(SOURCES[i]);
    await put(SPLASH);
  } catch (e) { py = null; throw e; }
  py.runPython(DRIVER);
}

function mixOf(o) {
  return (o.splash ? "S" : "") + (o.pedal ? "P" : "") + (o.meter ? "M" : "") + (o.names ? "N" : "") + (o.look ? "L" : "") +
         (o.live ? "V" : "");
}

async function build(stock, options) {
  if (options.look && !options.meter) throw new Error("The new screens need the DSP meter and Focus View: switch it on too.");
  if (options.live && !options.meter) throw new Error("Live look needs the DSP meter and Focus View: switch it on too.");
  var mix = mixOf(options), total = 8 + (options.splash ? 1 : 0) + (options.look ? 1 : 0), n = 0;
  function step(text) { post({ type: "progress", step: ++n, of: total, text: text }); }
  step("Loading Python and the build tools (first time: about a minute)");
  if (!py) await boot();
  var run = py.globals.get("run"), md5 = py.globals.get("md5");
  var env = Object.assign({}, BASE_ENV);
  Object.keys(TOGGLE_ENV).forEach(function (k) { if (options[k]) Object.assign(env, TOGGLE_ENV[k]); });
  py.globals.get("setenv")(py.toPy(new Map(Object.entries(env))));
  py.FS.mkdirTree("/work");
  py.FS.writeFile("/work/stock.hxf", new Uint8Array(stock));
  if (options.names) {
    await put(NAMES_CSV);
    py.FS.writeFile("/work/names.csv", py.FS.readFile("/repo/" + NAMES_CSV));
  }
  var got = md5("/work/stock.hxf");
  if (got !== STOCK_MD5) {
    throw new Error("This is not Line 6's Helix Floor 3.80.0 file (" + got + "). You need " +
      "Helix_Floor_v3.80.0_0x7d01f5efb.hxf, unchanged.");
  }
  var F = "helix-floor/floor/", cur = "/work/s0.l6ia", k = 0;
  function stage(text, argv) {                       // argv(in, out)
    step(text);
    var next = "/work/s" + (++k) + ".l6ia";
    post({ type: "log", text: run(py.toPy(argv(cur, next))) });
    try { py.FS.unlink(cur); } catch (e) { /* (memory) */ }
    cur = next;
  }
  step("Unpacking your stock file");
  run(py.toPy(["tools/hxf.py", "unpack", "/work/stock.hxf", cur]));
  stage("Making room in the DSP memory", function (a, b) { return [F + "stage_slots2.py", a, b]; });
  stage("Adding the NAM model", function (a, b) { return [F + "stage_model.py", a, b]; });
  stage("Assembling the NAM kernel", function (a, b) { return [F + "stage_kernel.py", a, b]; });
  stage("Patching the main program", function (a, b) { return [F + "stage_main.py", a, b]; });
  var live = null;                                   // the live tools' addresses for this image (stage_main writes it)
  try {
    var liveText = py.FS.readFile(cur + ".live.json", { encoding: "utf8" });
    live = JSON.parse(liveText); py.FS.unlink(cur + ".live.json");
    py.FS.writeFile("/work/live.json", liveText);    // (stage_look reads the meter's addresses from it)
  } catch (e) { }
  var v = run(py.toPy(["tools/l6ia_verify.py", cur]));
  if (v.indexOf("ALL OK") < 0) throw new Error("The firmware check failed:\n" + v);
  stage("Adding the faster DSP code", function (a, b) { return [F + "stage_dsp_opt.py", a, b, F + "dsp_opt_floor.json"]; });
  if (options.splash) stage("Adding the boot screen", function (a, b) { return [F + "stage_splash.py", a, b, SPLASH]; });
  if (options.look) {
    if (!live) throw new Error("The build left no addresses for the new screens (no .live.json).");
    stage("Adding the new screens", function (a, b) { return [F + "stage_look.py", "--l6ia", a, b, "--live", "/work/live.json"]; });
  }
  step("Packing the firmware file (checks every partition's size)");
  post({ type: "log", text: run(py.toPy([F + "floor_hxf.py", "pack", cur, "/work/out.hxf", "--donor", "/work/stock.hxf"])) });
  var out = md5("/work/out.hxf");
  if (live) live.hxf_md5 = out;                      // as build_floor2.py writes <out.hxf>.live.json
  var bytes = py.FS.readFile("/work/out.hxf");
  ["/work/out.hxf", cur, "/work/stock.hxf", "/work/live.json"].forEach(function (p) { try { py.FS.unlink(p); } catch (e) { } });
  var buf = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  var ref = REFERENCE[mix];
  post({ type: "done", file: "Helix_Floor_v3.80.0_UNBOUND" + (mix ? "_" + mix : "") + ".hxf", bytes: buf, md5: out, mix: mix,
         live: live ? JSON.stringify(live, null, 1) : null,
         reference: !ref ? "none" : ref === out ? "match" : "differs", tested: TESTED[mix] === out }, [buf]);
}

self.onmessage = function (ev) {
  build(ev.data.stock, ev.data.options).catch(function (err) { post({ type: "error", text: String(err && err.message || err) }); });
};
