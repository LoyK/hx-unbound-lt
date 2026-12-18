// floor-worker.js - the HX Unbound Floor build (helix-floor/floor/build_floor2.py's stages) in the browser.
// Pyodide runs the repository's own Python on the user's stock Helix Floor 3.80.0 file, without the SHARC simulator check
// (minutes here), then compares the result's MD5 with the same mix built on a PC.
//
// In:  { stock: ArrayBuffer, options: { splash, pedal, meter, names, look, store, full, filter, live } }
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
// N real-gear names, L the new screens (Look A, helix-floor/floor/stage_look.py; needs M), C the NAM capture store (a
// preview: helix-floor/floor/stage_store.py; without it the NAM blocks play captures from User IR slots), F NAM Full (not
// with P; it includes the store, so a NAM Full mix has no C), I the IR/NAM filter (helix-floor/floor/ir_filter.py), V live look, a preview (the bridge port 0x03F1 with its reply
// lock, bridge_port.py, and per-block looks, block_look.py; needs M).
// (P builds the extra NAM blocks together: the layer code is laid out for the pedal kernel.)
var REFERENCE = {        // mix -> MD5 of its PC build (build_floor2.py <stock> --mix <mix>): builder_references.py writes it
  "": "e009d2794d54dc8442ae006d069f0b5f",
  "S": "34fffb9cd593922c69a717e38f36afbd",
  "P": "cd67e159318def427e99734095e8e9c5",
  "M": "a62b0e52fcf00ec8e170e657ae180f29",
  "SP": "54234136769fc600e8e75e20207c037e",
  "SM": "7ad295fe065462af2182fa5fda129dc2",
  "PM": "6cc8fd434f08687edd28bae3d8d908a5",
  "SPM": "f0c4f821967c2b3653fdf0e345134ea9",
  "N": "0da11e92c329dbae4910bfb3ba561ff0",
  "SN": "f71dc66585056ff49eda5d9bbaf4ee47",
  "PN": "745bd28e6d79cc016ec12749eb88bb30",
  "MN": "25a339c51b549500c0e42210a2fbe51d",
  "SPN": "44478f5e3a3a8bff4e5a3d597711e27c",
  "SMN": "98597cb109c517256d678344f4bea449",
  "PMN": "8b8154adeb5acb62b0e2498edced5aca",
  "SPMN": "62df13e08184741d1a56110b13557663",
  "ML": "babdba5250aecc5d46319895a0bbad5b",
  "SML": "9ddc8ceef1643044e5b8c027a7d5cd6f",
  "PML": "fbda7b456483d0c022f15ed3f05e6e79",
  "SPML": "747f06bc8b1f27eba1cc4e4bf4ef4020",
  "MNL": "ba21eb0cc052378466db946c03147158",
  "SMNL": "88905092bb7d464f10a49f08573130f7",
  "PMNL": "2c4810de0f8ffe021f4e44bda227d996",
  "SPMNL": "aa77979f30ac9279fb95b848fb6f3809",
  "C": "c9a69a985b3dc4fd8291ed899443c0ca",
  "SC": "9a1f6c78dfcf18683bdf13807da1cddc",
  "PC": "1bb92394ee0221df11facf658a0d5686",
  "MC": "efc6944f8bc9e2d4a1ec1aabdba5a044",
  "SPC": "7420d5a4fc8777a982fa743e0926b776",
  "SMC": "b5b6b7a827fa38da9dab6ee6bcd98c30",
  "PMC": "d9c74fcde8b9e356b25d44568564e913",
  "SPMC": "730e492e3115d9353abd030115f3b38a",
  "NC": "b6f0886d6423abbd6a005f3d20ad6ab2",
  "SNC": "4c607d982269c3bbfcf12c86fc1c5359",
  "PNC": "c2c295ac28744546c23a8f79f2c49e7a",
  "MNC": "43c435793de5a005482ee6d2cbb16b28",
  "SPNC": "94f8646a346ca863b94dffd2b08ebec4",
  "SMNC": "54f6dbbc1e4999fe9432f9ce19f80ef6",
  "PMNC": "55b083efbf4ed5a7bef6ff8f30a02064",
  "SPMNC": "fbe28fad6af0717d3fc19af26daf6ce2",
  "MLC": "eeaa4f4656e147ece7b754dd43d1f14f",
  "SMLC": "93e0aaca12707bbf56fec4ecc89391eb",
  "PMLC": "e8b28acfe6c09da66c3c89046ee87887",
  "SPMLC": "e36d6efefd174be0a3e4929d51fb4b09",
  "MNLC": "efd25625c0eadd167ce2dcac91cc4b8b",
  "SMNLC": "a8a7e478ad33b491211669fa0dbdc13f",
  "PMNLC": "b73f4f96792eb863a820c4bcfc3152d5",
  "SPMNLC": "48d1366cbc7db98ed78bfca634822929",
  "F": "fed974db94e981212c014ae87f81b986",
  "SF": "7fa4c7d4ccdbe892ed53a6dd55b53fc3",
  "MF": "9ef93b9324d403a8931b4f8b8f9c5df0",
  "SMF": "ce67a8eb0ffdbb2d67e3480f0767135f",
  "NF": "824c47840599fb5d80bd8ac9f087b468",
  "SNF": "82e610d267ed1dad6d6d8b1e659b72a4",
  "MNF": "b315efb3146ec25ba92d1995e265f9d8",
  "SMNF": "c9e4a711a7eb110554adf71d6be8297a",
  "MLF": "32bb1b2e89a3888037891d4ed74b926e",
  "SMLF": "c3375cdd94b60c40a06a6e0e867e7fdd",
  "MNLF": "cb32a1c42d45fafc2989f9215cbccab0",
  "SMNLF": "15b2318981efdb7fc055ee613bc2d6ef",
  "I": "f742c212873a247063acdf98e5220769",
  "SI": "25758fd067073c316a0cdd8ef837bf1a",
  "PI": "71662d701c96e82e7014f741f8244d97",
  "MI": "cefdb4e97552193181a5e8b22bfc15b6",
  "SPI": "1bfe22a8961beec4bb0a1b1ee85165fc",
  "SMI": "b6e8ea209572dd2a57c4b75e6c043921",
  "PMI": "dcd5f9055d1953fb6c1036f4c9e3fbe1",
  "SPMI": "ceac7b0442bf25a6c320f5317f6205c0",
  "NI": "66c7ea074d3e80f8eb6118c5db2858cb",
  "SNI": "a41ade258ff3ece996737574e6a5c78b",
  "PNI": "10764479c8feff39020c28ed73ef935c",
  "MNI": "5d4c1d15d50e36f12cfe2bf1a52b77fe",
  "SPNI": "91baee0e63b1ae24f45fd7973d496caa",
  "SMNI": "e1a22a30d255d879e6976675a81ab181",
  "PMNI": "45604d38fcf85e9d742ddf6aeddca24d",
  "SPMNI": "ea95d2aacd712567efd18b7c1e31d62e",
  "MLI": "71fb435a28135383c0c75312a9a7149a",
  "SMLI": "63175b92e4333dda7a0823490042ef23",
  "PMLI": "bdc1c005fed725b090b46f7b07b2dfd7",
  "SPMLI": "6ca7f0c8f4df69d11c1c45de0b356dde",
  "MNLI": "dfc3f6eae3f019dd4ce02d0d292cf45f",
  "SMNLI": "14025e843634ede9d18ac4023507f424",
  "CI": "d489ab6f1d5f1a284e1a0bbad0fc647b",
  "SCI": "f5bb9a4027f16cded794c64f2f3a8bfe",
  "PCI": "c90bba8f8981a899f7d0f456c20963d0",
  "MCI": "bac1bb2cb86da0b7fee3c429fdc02a10",
  "SPCI": "cab6f0ed30e3e6bf2b30f7fca77eec0a",
  "SMCI": "1cbfee837de63bdac55a5e5c2c2e2015",
  "PMCI": "9c6c29a5b07948738dee164d7a86f3fb",
  "SPMCI": "cccf6a7fedd7be2e986c27c10f1e4422",
  "NCI": "dbe69a3b561aade85fe8a8c25891def8",
  "SNCI": "69742c99d2d8b5eca988d4e0acee2d50",
  "PNCI": "904d255132c71556dd6aab31fec7b9ac",
  "MNCI": "129933e263786f20206e658655cd6df5",
  "SPNCI": "6aa91e5e28f05b4a556c06ddd69575e5",
  "SMNCI": "ffbc3426fb42ba0d374656603afd499f",
  "PMNCI": "0cfee05e551356626367c42763fcef83",
  "SPMNCI": "caccf29e67eedaf8e081f1b9dd3259d6",
  "MLCI": "a47a7cbaace4e13585abf367cba16c11",
  "SMLCI": "04fba3f8691245be824a0007269bb153",
  "PMLCI": "ef2ba89d15e74196122cdccae3c96101",
  "SPMLCI": "97296b8e63d6abfb10e0c3194ebacefd",
  "MNLCI": "94554f7fe74fbe583240e5488585c90a",
  "SMNLCI": "9c4acf90a5382307483d658d107276ae",
  "PMNLCI": "4d30ad0bf2e1a5534db25025a58ea9fb",
  "SPMNLCI": "1ad39c4167edae796691331b49af17d4",
  "FI": "44fafcb5be653adeded8460f6645f3ad",
  "SFI": "eb9d4af03efa6207e6bec3d9dce07c09",
  "MFI": "7f2dda7af251cbeb14b2f0f5cb53ad66",
  "SMFI": "8ba6f1d5aeedb5403aa25b1b8bf5d383",
  "NFI": "2d2bd249aa08032b260e1beebdddaa82",
  "SNFI": "3390d2ede5c33210e2b4b42b02a01a42",
  "MNFI": "c46c002bf05ddedf28786286b351964d",
  "SMNFI": "cfd214457ded42bee1eeba154d49f02b",
  "MLFI": "c2ecad573e2f70e431f027a1adeaab93",
  "SMLFI": "bc695e5569b28f60137ba225a2cbf1d2",
  "MNLFI": "decd6b4a5da3d0e5d8d657480bb81925",
  "SMNLFI": "e2cbed55a0c058ca7f9fb34eb5107c14",
  "MV": "89b01c3045671391d89846388a930c18",
  "SMV": "c726a1d63ef4513ba5c911f3f84c464d",
  "PMV": "3624361ac2f6e860d99621d33f3e8999",
  "SPMV": "15651ff9c80f78a60104951a92d3a718",
  "MNV": "eff0c1c4365e97b20cc567803ee1f876",
  "SMNV": "e82f59db7fddf5512e29577f725ec71c",
  "PMNV": "494d516675f5c88311504672174d9d0a",
  "SPMNV": "e3565814f5f83cfbd18b7cd08065dadc",
  "MLV": "4d48904dc939f4438b951d178b634cd5",
  "SMLV": "34988193b52d0550241763a96e8f66cb",
  "PMLV": "4db6aeab8ebd580b5e1be46c81a35e22",
  "SPMLV": "52c260de47613f516408b9e6acd9ef44",
  "MNLV": "81b1be2d1a67dc0c3c451d1aa53ba058",
  "SMNLV": "10939145598cdc34e2b1134f5a0ffbf1",
  "PMNLV": "0ad8ba33ef2f581a85bef6bc60ce1634",
  "SPMNLV": "1a6965632bfe8b0860e2fcc8740bdfc8",
  "MCV": "374f0ade909a90a029cd6cad30dca6f7",
  "SMCV": "f648de90b09922edc0b94bba33e46842",
  "PMCV": "691c1ceef0f647f59df0e928b1b3cc1b",
  "SPMCV": "470697c4b9c356630c9fc4601aac2b09",
  "MNCV": "065f45ec88cad5ec21c08049b4eb9af1",
  "SMNCV": "7fedda74a35cea58d46499f3863609fc",
  "PMNCV": "c96677d0935ef7234b8300221127c132",
  "SPMNCV": "b44781a602c27837b170eaceb531a9ba",
  "MLCV": "7e354ad6d8d64280899fe5c1931899f7",
  "SMLCV": "93613adce13976ed30d82f969574bf3a",
  "PMLCV": "7ea9ded49614c5ac1a68c208ff0edc07",
  "SPMLCV": "96c577573986aaa383b1cf34b841ede2",
  "MNLCV": "546438ffe5f81c91c3556e5bfc9a47c1",
  "SMNLCV": "d65fd1d4ad2d90a1555c3543c1feae1a",
  "PMNLCV": "f8f59dcbf43995608cfbe7726f71ad6c",
  "SPMNLCV": "4a2971599f267172a05745f5f9009b0d",
  "MFV": "6e943dde9b5727ed9b73480dcc7c4885",
  "SMFV": "375bde9265aae33a1d3c76c07f4c06a3",
  "MNFV": "9a89f39b33128954863a05317de50136",
  "SMNFV": "42fea70f71a4d2326a38be15d7556342",
  "MLFV": "44d63afdf85525eb324f1c8f78ab2b18",
  "SMLFV": "30ce49ace082944367483b95e50eb932",
  "MNLFV": "6a724d367cb23a7f4bc439b34ebf3d89",
  "SMNLFV": "8851c006c44907b23cab73a4a258b5d1",
  "MIV": "3b1104ddd4f72b6e46f2fe5bd78e51d2",
  "SMIV": "c11695d175587548c55ea2cb98e1ac41",
  "PMIV": "0827f1ff5955a68920e9092ce1d4d905",
  "SPMIV": "440f55ff95ae6645665f7e853add837c",
  "MNIV": "49784e6458238d1c0f8132ee4dc9b53f",
  "SMNIV": "7f1f621dedab6ec0c0c41095c3ba8ec7",
  "PMNIV": "a016cad662f2dfd1b911694acd693efb",
  "SPMNIV": "f7c1c8d331582f4b45ffca006efaa629",
  "MLIV": "3c8c495c9b5f0dfe7ae1e0ac53da76eb",
  "SMLIV": "765aa09b4e140ff98966cf3892aba0ee",
  "MNLIV": "4ca6807a0de0a037eee54c949c7d9a51",
  "SMNLIV": "bff9bac96f543a6f509070027c970483",
  "MCIV": "3b5b52d65acca6fe4914b3382eced9f3",
  "SMCIV": "a64a5e93d8c32620485438fd39d1fecf",
  "PMCIV": "dbb73b2ed28e6cd3365a04f62078ddae",
  "SPMCIV": "9c851675cce354788c0f74ddd856f76b",
  "MNCIV": "9bb3c03ce1c3ff5e1beb7ef774d3f952",
  "SMNCIV": "461433e31cfd06b9ac0b5e7af03e5fd7",
  "PMNCIV": "384ef0335f98eabddab1732b487aaf68",
  "SPMNCIV": "052ddb0e319694cf7859d103a9c5c147",
  "MLCIV": "6e46954ee3cbc57f55d980ab7086061f",
  "SMLCIV": "8f01bfeb3dc75f91aed87bcabb99dec1",
  "PMLCIV": "5df2a0fd5912e1f5ff827cc00484a06c",
  "SPMLCIV": "2c8707ce5a487d5b93f318a46fae1774",
  "MNLCIV": "fba027f0f710ac5b31fa6b5c149b8168",
  "SMNLCIV": "5de12d039327ada704a1d8842097102b",
  "PMNLCIV": "d472737f937950d8b420c0ca14fe3808",
  "SPMNLCIV": "2830f9ef1bee2d5acd13eb2c1d7f1a79",
  "MFIV": "3181f8e5db9c865c67d0634e4baa8c24",
  "SMFIV": "c971ae13ec91b2affee0475d12a6a313",
  "MNFIV": "57f2aaf9f7dc659e6b09298cf8b7eea5",
  "SMNFIV": "e969e5a9dde803618a494707adcd2034",
  "MLFIV": "bad130f7b5b48af4427ef8a699f5d511",
  "SMLFIV": "328872aaba6beadf9df858221048e79b",
  "MNLFIV": "7b7fac8b93714b4108cb311707d4b0d4",
  "SMNLFIV": "988b1a79e0eb091c1391d7e610f33e51",
};
var TESTED = {          // mix -> MD5 of the build that was run on a Helix Floor
};
// The fingerprint of what the builds read (SOURCES, FULL_SOURCES, NAMES_CSV, SPLASH, BASE_ENV, TOGGLE_ENV; build_floor2.py)
// when REFERENCE was made.
// tests/test_floor_web_build.py fails when they change: rebuild the table with helix-floor/scripts/builder_references.py.
var INPUTS_SHA256 = "fd993ebd088801e54990ac66da0905664f553705b7cc4f14889766a0ef63c028";

// Every build: the faster two-NAM kernel layout, the DSP rewrites, the editor's screen mirror, the stopped-clock fix and
// the model tables in SDRAM. The store (C) puts the captures store in the cave hole the tables leave
// (helix-floor/floor/stage_store.py) as the lite store's release (build_floor2.py store_mix_env: the Lite kinds, the
// store's title, the Lite kernels on the pool, the release profile), so the NAM A2 Lite, NAM Pedal and NAM Lite 16 / 14
// blocks play their captures from the store; without it they play them from User IR slots.
// (NAM Full: its own kernel and models replace the layout's, it has the store (build_floor2.py --mix's own) and --full
// sets its own profile: FULL_DROPS; build_floor2.py --mix adds the DSP rewrites.)
var BASE_ENV = {
  NAM_KERNEL: "nam_floor5", NAM_MAX_BLOCKS: "16", NAM_DIAG: "1",      // NAM_DIAG: no simulator check
  NAM_PAIR: "1", NAM_NOSENT: "1", NAM_LB_B0: "2", NAM_DSP_COST: "3250",
  NAM_SCREEN_MIRROR: "1", NAM_CLK_STOP: "1",
  NAM_TABLES_SDRAM: "1",
};
var TOGGLE_ENV = {
  pedal: { NAM_PEDAL: "1", NAM_LAYERS: "1" },        // NAM Pedal, NAM Lite 16 and NAM Lite 14
  meter: { NAM_DSP_METER: "1", NAM_FOCUS_VIEW: "1", NAM_EMMC_ART: "1" },
  names: { NAM_NAMES: "/work/names.csv" },
  store: { NAM_STORE_CMD: "1", NAM_STORE_EMMC: "1",  // the NAM capture store (a preview; NAM Full has it too)
           NAM_STORE_LITE: "1", NAM_STORE_TITLE: "1", NAM_LITE_POOL: "1", NAM_RELEASE: "1" },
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
  "helix-floor/floor/look_settings.py",
  "helix-floor/floor/version_knob_settings.py",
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
  "helix-floor/floor/m4/ir_filter_lite.bin",         // (NAM_STORE_LITE's variant: every store build)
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
  "helix-floor/floor/m4/nam_store_cmd_lite.bin",     // (NAM_STORE_LITE's variants: every store build)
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
  "helix-floor/floor/m4/unbound_info_set.bin",
  "helix-floor/floor/m4/unbound_info_set.json",
  "helix-floor/floor/m4/unbound_info_fn6c_set.bin",
  "helix-floor/floor/m4/unbound_info_fn6c_set.json",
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
  "helix-floor/floor/fn_meter.py",                    // (fn6_relink / fn6b_f0l import it only for --meter with NAM Full, a PC test image)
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
    (o.store ? "C" : "") + (o.full ? "F" : "") + (o.filter ? "I" : "") + (o.live ? "V" : "");
}

// The build's environment (build_floor2.py --mix sets the same: MIX_BASE_ENV, MIX_STORE, MIX_TOGGLE_ENV, MIX_FULL_DROPS)
function envOf(o) {
  var env = Object.assign({}, BASE_ENV);
  Object.keys(TOGGLE_ENV).forEach(function (k) { if (o[k]) Object.assign(env, TOGGLE_ENV[k]); });
  if (o.full) {                                      // NAM Full has the store, with --full's own profile
    Object.assign(env, TOGGLE_ENV.store);
    FULL_DROPS.forEach(function (k) { delete env[k]; });
  }
  return env;
}

async function build(stock, options) {
  if (options.full && options.pedal) throw new Error("NAM Full already includes NAM Pedal and Lite blocks: switch NAM Pedal and Lite blocks off.");
  if (options.look && !options.meter) throw new Error("The new screens need the DSP meter and Focus View: switch it on too.");
  if (options.live && !options.meter) throw new Error("Live look needs the DSP meter and Focus View: switch it on too.");
  if (options.look && options.pedal && options.filter && (options.names || options.live) && !options.store && !options.full)
    throw new Error("The new screens, NAM Pedal and Lite blocks and the IR/NAM filter, with real-gear names or live look, do not fit in the firmware's free room together without the NAM store: with the store their modules move into the larger space the store build makes, so switch the NAM store on (or one of them off).");
  if (options.full) options = Object.assign({}, options, { store: false });   // NAM Full already includes the NAM store (no C)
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
