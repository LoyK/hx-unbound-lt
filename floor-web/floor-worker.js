// floor-worker.js - the HX Unbound Floor build (helix-floor/floor/build_floor2.py's stages) in the browser.
// Pyodide runs the repository's own Python on the user's stock Helix Floor 3.80.0 file, without the SHARC simulator check
// (minutes here), then compares the result's MD5 with the same mix built on a PC.
//
// In:  { stock: ArrayBuffer, options: { splash, pedal, meter, names, look, full, filter, live } }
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
// N real-gear names, L the new screens (Look A, helix-floor/floor/stage_look.py; needs M), F NAM Full (not with P),
// I the IR/NAM filter (helix-floor/floor/ir_filter.py), V live look, a preview (the bridge port 0x03F1 with its reply
// lock, bridge_port.py, and per-block looks, block_look.py; needs M).
// (P builds the extra NAM blocks together: the layer code is laid out for the pedal kernel.)
var REFERENCE = {        // mix -> MD5 of its PC build (build_floor2.py <stock> --mix <mix>): builder_references.py writes it
  "": "d20181b4bb33c4815fd5836fbf86889a",
  "S": "d4f7c22bde6c6cdf85d6f08b251e1d4e",
  "P": "5e61de5e960cd234c9082193351f00fb",
  "M": "cab0f66524b6c61709c8ede297a6f824",
  "SP": "1abdae11cb4bf7298f2587ba6f6dba4c",
  "SM": "87ac8cc0df2a196dbd4274245a6d13e9",
  "PM": "3b38a013f494d35597f4f481c489f2bf",
  "SPM": "f110c908c9fd90922aba7555d4bcc834",
  "N": "8bf411f9872f37d1be8959710f533b79",
  "SN": "005f4f45f537e16dba4f6451b6d04581",
  "PN": "7fb437ef66bb0291b491a9852f797d50",
  "MN": "fb955b618798a9bdc6247759e62b84a3",
  "SPN": "a7cb56609e7ba65410ffd1b1fd70dcbf",
  "SMN": "fb20a565b7621491ee7bafc0d8bd300b",
  "PMN": "2449d5f5c9b59836e8f625b2871cc93b",
  "SPMN": "23c5b402b6944a3793fd36bd3e58fb0d",
  "ML": "783ae73a2f5706ce6e5b2fa194de556a",
  "SML": "916c07b5d5fe60ab5311248a54fabc03",
  "PML": "e52013b42cc4d682f4cc44c067995918",
  "SPML": "2e4abdadbee56cce224f4de499a9a2ea",
  "MNL": "76d00b067916e0e7214c3e5492a526c9",
  "SMNL": "03738c2dded131669c85d3979530a879",
  "PMNL": "b7d1cbfeae07fba4403e212b4f9dd3db",
  "SPMNL": "e15242cd683431d62e2740dfdc4bf6c9",
  "F": "efec7f6dac475c4185ce4fb489ecaf1b",
  "SF": "acd98da50e11ad93c6f37c3130af4cbc",
  "MF": "8bccb9ea0ebf7b8501dfadad128d65a8",
  "SMF": "fc6b1d2a757f07a4cabbddecf3502149",
  "NF": "63e9ea915848b9f9dce305fc82098458",
  "SNF": "9eb45f237fc345f9233ff40abc68eaaf",
  "MNF": "84829d2ed306c83109e1c3da79a6ff1c",
  "SMNF": "b91b4fc2804dda568f1df0ccb7385684",
  "MLF": "f6970d6a3617b0bfe980c712d2a11b3b",
  "SMLF": "375c9d923d854f428a2347899ec1213d",
  "MNLF": "6b822b1ce3f3ae92ec58940e40f82c44",
  "SMNLF": "0dcd47713c2553671709f78aa81b7e39",
  "I": "4b1b8510e79265a141b04f0f3b9a52d8",
  "SI": "cd56aab554f2a97b796f67586af970b7",
  "PI": "f3f5562417fcba2fa0ec05023ea7eadd",
  "MI": "6840c0301fd68e3055bd5e3c22a197b2",
  "SPI": "bfa85f8328728a38ffbb0553994bd246",
  "SMI": "2aae18033ddc60d4d15020a9ead40560",
  "PMI": "a305fbe2f61ffb96b033a7b813d7f8b7",
  "SPMI": "8750ffd549283177c1a3660521f42edb",
  "NI": "df6257b292ec9705643708e8bfa510b7",
  "SNI": "32e055044c9210be819e240f3f0f2d74",
  "PNI": "509d5ca08b3716e02f1cdd08508fe77b",
  "MNI": "2ad83bd717b7eb1abe5d832dfdfe2bc4",
  "SPNI": "378684212f612a79dcd223f160ea0861",
  "SMNI": "eca4fc0f25d285c95c1da3932c99ae26",
  "PMNI": "054bdfde0bb2cb5ce28d7d68c587adb2",
  "SPMNI": "16540c18cc1bce2984c0be8b47533e64",
  "MLI": "ad77e4c275988aac410dc4b81a451a7e",
  "SMLI": "bc7fd61f52671981e8b6760c9ccdab23",
  "PMLI": "294801dce3257ddb23897113f97e7804",
  "SPMLI": "84d4d27ebb1afb11c9438b18556483b6",
  "MNLI": "e6dfc0d9b8fc41b73085bff1ae535767",
  "SMNLI": "e82ee5172747b7b85dc72d767071a5ab",
  "PMNLI": "1443db2eb6e686be4ac66d1f617f1b40",
  "SPMNLI": "7c2f82d5535faebab76c4f0491a0a154",
  "FI": "9adb721210ce86196aa86e58c8915186",
  "SFI": "aba62d6da0aa6bbeb034140258463053",
  "MFI": "1e8d310e7197f197257b4b06355d23e8",
  "SMFI": "943dae45bca7f981fa1309f96c2480fc",
  "NFI": "b60fe911fa86ab35f87d484ec02cf1ef",
  "SNFI": "d9d9c12b48f88b0e196330cdf1b5c212",
  "MNFI": "467258e5c3e3d3ef96e46de4d89764a2",
  "SMNFI": "7a1f22289a77d8336d0ad19dd1aaddb0",
  "MLFI": "d09bebe39c67243d7d0768ad75c35781",
  "SMLFI": "acd37349f1b537d3e256f1f9b4a4cc2f",
  "MNLFI": "2663570ff48e594ef7243d951ed3fb1b",
  "SMNLFI": "eb56f98bf76f76f08cd7f37571f1401c",
  "MV": "2bd914644461b97976b9df9aa10749f6",
  "SMV": "4e928f600207f9558efc581fe52a77a2",
  "PMV": "84639652bee0bfe60ad2c9f1eb4e831e",
  "SPMV": "988840a7dfb7afc1bbaedc9aead63654",
  "MNV": "fc5c46165e751429b46b3d0c6366cb53",
  "SMNV": "f61c1052c081e86e44d263c9cfaba79f",
  "PMNV": "65fa19346c72cf4a48cd3249fee714de",
  "SPMNV": "3665c5b90e6d778bfb941f6f032c1e57",
  "MLV": "bc268f2964ea81a32f35b4b40e9572e3",
  "SMLV": "fab9acd549f439bfa4599736f2e35d71",
  "PMLV": "19afe8636db1ab25e3ae6498d5b0caaa",
  "SPMLV": "4ebf139a3a313bb89a001e79230d624c",
  "MNLV": "c421cf6037152234b351d0dcd535c278",
  "SMNLV": "ae54499f02df964f46b358416769e749",
  "PMNLV": "56b472b26eb9adfe463ead0755645752",
  "SPMNLV": "8e9ef02405a44f97dbbab8586e0df3e4",
  "MFV": "ff5e17d220c9be1761f394a9dfe265a4",
  "SMFV": "f05c634309b4101f7af9852ab4059f1f",
  "MNFV": "fc5894aa1cc0a2aea1fdbddd5f923a59",
  "SMNFV": "aeba6c2461583dedfda5e868c4415d89",
  "MLFV": "ed69da57fce91192109d813c77d08d76",
  "SMLFV": "f707e84c805711023bb95ab17e3978a2",
  "MNLFV": "29f351cd3741172c849a4f870449e4c0",
  "SMNLFV": "98dc79e900e7b24b2e4cca31dd63f00c",
  "MIV": "dd660875343ae812c08a6d34ca64efae",
  "SMIV": "350971a3c5e3d286a87866ff70b9e9d9",
  "PMIV": "1b9d2ea86dd17f487b25a11f799c5823",
  "SPMIV": "94b51972f5483ac841171f35edfd3238",
  "MNIV": "6efb4d9852d5c4bb0bd391e7c91fa992",
  "SMNIV": "086bd3743e26c24893ef842009992fae",
  "PMNIV": "5844e8eb347b7e3b0f1176f792bb2040",
  "SPMNIV": "36c6da379d7bea16934e2dcb71b6628e",
  "MLIV": "0c56d5ba805f359fe2b5322f77cc17c7",
  "SMLIV": "a45d3508081355671d9ed70c2fd6a2f8",
  "PMLIV": "1da6aee149715c5485d14bd45ee2541e",
  "SPMLIV": "ffd3d9549a49d9719a9bd973cc346e07",
  "MNLIV": "05ee34a04d28024575a793883d8c1017",
  "SMNLIV": "673a2d665cc8d335ffe1d36b64215838",
  "PMNLIV": "96f33cf56da90342ff1fe629a1a5b917",
  "SPMNLIV": "1fb88c754e6698be58facd2abcabb430",
  "MFIV": "9e5e5ecbb8c46984a76d293998e9cdb2",
  "SMFIV": "693449b98d16a41974e4e6cc515ea76d",
  "MNFIV": "cd308bac2bb6b2b1c5944c096fcf7a1a",
  "SMNFIV": "a7cb5fa69004ef25c0cff9f481ce1aaa",
  "MLFIV": "88ebb5950467cec06f10c9f09f0abc00",
  "SMLFIV": "d209de46e993310781eb5125b9f7249a",
  "MNLFIV": "33a665d0a78ed1c20d38ece009f07e58",
  "SMNLFIV": "acd9ad564d78665e762908d915bf57d4",
};
var TESTED = {          // mix -> MD5 of the build that was run on a Helix Floor (both on 2026-12-13)
  "SPMNLI": "7c2f82d5535faebab76c4f0491a0a154",     // the store in every build, with Look A and the filter
  "MNLFI": "2663570ff48e594ef7243d951ed3fb1b",      // NAM Full with every NAM block, Look A and the filter
};
// The fingerprint of what the builds read (SOURCES, FULL_SOURCES, NAMES_CSV, SPLASH, BASE_ENV, TOGGLE_ENV; build_floor2.py)
// when REFERENCE was made.
// tests/test_floor_web_build.py fails when they change: rebuild the table with helix-floor/scripts/builder_references.py.
var INPUTS_SHA256 = "f5beeb00b80a768ed81ee93966ed80df506cc73c80215cee5e6e91021c18e683";

// Every build: the faster two-NAM kernel layout, the DSP rewrites, the editor's screen mirror, the stopped-clock fix,
// the model tables in SDRAM and the captures store in the cave hole they leave (helix-floor/floor/stage_store.py; NAM
// Full: build_floor2.py --mix's own store). Without NAM Full the store is the lite store's release (build_floor2.py
// store_mix_env: the Lite kinds, the store's title, the Lite kernels on the pool, the release profile), so the NAM A2
// Lite, NAM Pedal and NAM Lite 16 / 14 blocks play their captures from the store.
// (NAM Full: its own kernel and models replace the layout's, and --full sets its own profile: FULL_DROPS; build_floor2.py
// --mix adds the DSP rewrites.)
var BASE_ENV = {
  NAM_KERNEL: "nam_floor5", NAM_MAX_BLOCKS: "16", NAM_DIAG: "1",      // NAM_DIAG: no simulator check
  NAM_PAIR: "1", NAM_NOSENT: "1", NAM_LB_B0: "2", NAM_DSP_COST: "3250",
  NAM_SCREEN_MIRROR: "1", NAM_CLK_STOP: "1",
  NAM_TABLES_SDRAM: "1", NAM_STORE_CMD: "1", NAM_STORE_EMMC: "1",
  NAM_STORE_LITE: "1", NAM_STORE_TITLE: "1", NAM_LITE_POOL: "1", NAM_RELEASE: "1",
};
var TOGGLE_ENV = {
  pedal: { NAM_PEDAL: "1", NAM_LAYERS: "1" },        // NAM Pedal, NAM Lite 16 and NAM Lite 14
  meter: { NAM_DSP_METER: "1", NAM_FOCUS_VIEW: "1", NAM_EMMC_ART: "1" },
  names: { NAM_NAMES: "/work/names.csv" },
  full: {},                                          // NAM Full (build_floor2.py --mix: its --full image)
  filter: { NAM_IR_FILTER: "1" },                    // IR/NAM filter: knob 1 of IR and NAM blocks keeps to slots of their kind
  live: { NAM_BRIDGE_PORT: "1", NAM_BLOCK_LOOK: "1" },  // live look: HX Edit Unbound's tools beside HX Edit, per-block looks
};
var FULL_DROPS = ["NAM_PAIR", "NAM_NOSENT", "NAM_LB_B0", "NAM_DSP_COST",            // (build_floor2.py MIX_FULL_DROPS)
                  "NAM_STORE_LITE", "NAM_STORE_TITLE", "NAM_LITE_POOL", "NAM_RELEASE"];  // (its store_mix_env: not with F)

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
  "helix-floor/floor/settings.py",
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
  "helix-floor/floor/fn_run.py",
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
  "helix-floor/floor/m4/ir_filter_lite.bin",         // (NAM_STORE_LITE's variant: every build)
  "helix-floor/floor/m4/ir_filter_lite.json",
  "helix-floor/floor/m4/ir_filter.s",                // (ir_filter.check_store_constants: the store equates the filter reads)
  "helix-floor/floor/m4/settings.bin",
  "helix-floor/floor/m4/settings.json",
  "helix-floor/floor/m4/unbound_info.bin",
  "helix-floor/floor/m4/unbound_info.json",
  "helix-floor/floor/stage_store.py",          // the captures store without NAM Full (stage_main loads it)
  "helix-floor/floor/nam_store.py",
  "helix-floor/floor/fn_hole.py",
  "helix-floor/floor/nam_afb.py",                    // the feed host (nam_afb.build_host)
  "helix-floor/floor/nam_title.py",                  // the store's title
  "helix-floor/floor/m4/nam_store_cmd.bin",
  "helix-floor/floor/m4/nam_store_cmd.json",
  "helix-floor/floor/m4/nam_store_emmc.bin",
  "helix-floor/floor/m4/nam_store_emmc.json",
  "helix-floor/floor/m4/nam_store_cmd_lite.bin",     // (NAM_STORE_LITE's variants: every build)
  "helix-floor/floor/m4/nam_store_cmd_lite.json",
  "helix-floor/floor/m4/nam_store_emmc_lite.bin",
  "helix-floor/floor/m4/nam_store_emmc_lite.json",
  "helix-floor/floor/m4/nam_title_lite.bin",
  "helix-floor/floor/m4/nam_title_lite.json",
  "helix-floor/floor/m4/nam_afb_host.bin",
  "helix-floor/floor/m4/nam_afb_host.json",
  "helix-floor/floor/m4/nam_afb_host_debug.bin",     // (its debug twin: a PC --mix build only; nam_afb lists both)
  "helix-floor/floor/m4/nam_afb_host_debug.json",
  "helix-floor/floor/m4/nam_afb.s",                  // (nam_afb.sb_check reads its SB_* equates at build time)
  "helix-floor/floor/m4/unbound_info_fn6c.bin",
  "helix-floor/floor/m4/unbound_info_fn6c.json",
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
// NAM Full's build (build_floor2.py --mix ...F): fetched by the first NAM Full build only, not at page load
var FULL_SOURCES = [
  "helix-floor/floor/stage_full.py",                 // (stage_main loads it with NAM_FULL=1)
  "helix-floor/floor/a2_ref.py",
  "helix-floor/floor/build_floor2.py",
  "helix-floor/floor/fn1_arm_facts.py",
  "helix-floor/floor/fn1_layout.py",
  "helix-floor/floor/fn2_checks.py",
  "helix-floor/floor/fn2_ep.py",
  "helix-floor/floor/fn2_layout.py",
  "helix-floor/floor/fn6_island.py",
  "helix-floor/floor/fn6_relink.py",
  "helix-floor/floor/fn6a_images.py",
  "helix-floor/floor/fn6a_island.py",
  "helix-floor/floor/fn6b_f0l.py",
  "helix-floor/floor/fn6b_images.py",
  "helix-floor/floor/fn6b_island.py",
  "helix-floor/floor/fn6c_checks.py",
  "helix-floor/floor/fn6c_images.py",
  "helix-floor/floor/fn6c_tone.py",
  "helix-floor/floor/fn_arm_checks.py",
  "helix-floor/floor/fn_irq.py",
  "helix-floor/floor/fn_link_hook.py",
  "helix-floor/floor/fn_overlay.py",
  "helix-floor/floor/fn_profile.py",
  "helix-floor/floor/fullnam_cost.py",
  "helix-floor/floor/fullnam_guard.py",
  "helix-floor/floor/fullnam_lock.py",
  "helix-floor/floor/fullnam_route.py",
  "helix-floor/floor/nam_full2_floor.py",
  "helix-floor/floor/nam_full_floor.py",
  "helix-floor/floor/nam_full_raw.py",
  "helix-floor/floor/nam_full_simd.py",
  "helix-floor/floor/stallmap.py",
  "helix-floor/floor/t2_layout.py",
  "helix-floor/floor/fn_chip_pre.py",                 // (fn6a_images reads its text)
  "helix-floor/floor/auto/floor_emmc.py",            // (fn6c_checks reads its store constants from its text)
  "helix-floor/floor/m4/nam_afb.bin",
  "helix-floor/floor/m4/nam_afb.json",
  "helix-floor/floor/m4/nam_afb_lite.bin",
  "helix-floor/floor/m4/nam_afb_lite.json",
  "helix-floor/floor/m4/nam_title.bin",
  "helix-floor/floor/m4/nam_title.json",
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

var py = null, fullLoaded = false;                   // fullLoaded: FULL_SOURCES fetched (by the first NAM Full build)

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
    (o.full ? "F" : "") + (o.filter ? "I" : "") + (o.live ? "V" : "");
}

// The build's environment (build_floor2.py --mix sets the same: MIX_BASE_ENV, MIX_TOGGLE_ENV, MIX_FULL_DROPS)
function envOf(o) {
  var env = Object.assign({}, BASE_ENV);
  if (o.full) FULL_DROPS.forEach(function (k) { delete env[k]; });
  Object.keys(TOGGLE_ENV).forEach(function (k) { if (o[k]) Object.assign(env, TOGGLE_ENV[k]); });
  return env;
}

async function build(stock, options) {
  if (options.full && options.pedal) throw new Error("NAM Full already includes NAM Pedal and Lite blocks: switch NAM Pedal and Lite blocks off.");
  if (options.look && !options.meter) throw new Error("The new screens need the DSP meter and Focus View: switch it on too.");
  if (options.live && !options.meter) throw new Error("Live look needs the DSP meter and Focus View: switch it on too.");
  var mix = mixOf(options), n = 0;
  var total = options.full ? 2 : 8 + (options.splash ? 1 : 0) + (options.look ? 1 : 0);
  function step(text) { post({ type: "progress", step: ++n, of: total, text: text }); }
  step("Loading Python and the build tools (first time: about a minute)");
  if (!py) await boot();
  if (options.full && !fullLoaded) {
    for (var i = 0; i < FULL_SOURCES.length; i++) await put(FULL_SOURCES[i]);
    fullLoaded = true;
  }
  var run = py.globals.get("run"), md5 = py.globals.get("md5");
  var env = envOf(options);
  if (options.full) env.NAM_STAGE_DIR = "/work/fn";  // (build_floor2.py's stage files)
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
  var live = null;                                   // the live tools' addresses for this image (stage_main writes it)
  if (options.full) {
    // NAM Full: build_floor2.py's own sequence, the command its REFERENCE MD5 comes from on a PC (its clean stages, the
    // NAM Full steps, the boot screen, the new screens, the packing), in one step
    step("Building the firmware with NAM Full (several minutes; the browser may look stuck)");
    py.FS.mkdirTree("/work/fn");
    try {
      post({ type: "log", text: run(py.toPy([F + "build_floor2.py", "/work/stock.hxf", "--mix", mix, "-o", "/work/fn/out.hxf"])) });
      live = JSON.parse(py.FS.readFile("/work/fn/out.hxf.live.json", { encoding: "utf8" }));
      py.FS.rename("/work/fn/out.hxf", "/work/out.hxf");
    } finally {
      py.runPython("import shutil; shutil.rmtree('/work/fn', ignore_errors=True)");   // (memory: its stage files)
    }
  } else {
    step("Unpacking your stock file");
    run(py.toPy(["tools/hxf.py", "unpack", "/work/stock.hxf", cur]));
    stage("Making room in the DSP memory", function (a, b) { return [F + "stage_slots2.py", a, b]; });
    stage("Adding the NAM model", function (a, b) { return [F + "stage_model.py", a, b]; });
    stage("Assembling the NAM kernel", function (a, b) { return [F + "stage_kernel.py", a, b]; });
    stage("Patching the main program", function (a, b) { return [F + "stage_main.py", a, b]; });
    try {
      var liveText = py.FS.readFile(cur + ".live.json", { encoding: "utf8" });
      live = JSON.parse(liveText); py.FS.unlink(cur + ".live.json");
      py.FS.writeFile("/work/live.json", liveText);  // (stage_look reads the meter's addresses from it)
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
  }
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
