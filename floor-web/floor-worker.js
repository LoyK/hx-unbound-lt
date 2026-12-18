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
  "M": "29ba2c0af8ad15ca586c40f333ba986b",
  "SP": "54234136769fc600e8e75e20207c037e",
  "SM": "d56f8b284baf679e26ae5a23713415e5",
  "PM": "a397246413fbe32059d16633bb1bd3df",
  "SPM": "c44f8f28a0559ca7323a306354fbf670",
  "N": "0da11e92c329dbae4910bfb3ba561ff0",
  "SN": "f71dc66585056ff49eda5d9bbaf4ee47",
  "PN": "745bd28e6d79cc016ec12749eb88bb30",
  "MN": "14395c084c576834a2da1c4c6dc0eb3d",
  "SPN": "44478f5e3a3a8bff4e5a3d597711e27c",
  "SMN": "993db40398207620510f71385ae6d323",
  "PMN": "d665c76579e07fc36ba10c99b7697171",
  "SPMN": "3787f81dbf8d58b33dd1471aeee6594e",
  "ML": "202824568bee0e1dc44036c98504aca1",
  "SML": "fa0b9bf0df97e552f5f254d316942d9a",
  "PML": "4b117ed15ab913b8237b86711965cab2",
  "SPML": "223f46259277ea18ee4f4e69ae1444d0",
  "MNL": "6c0d83818bae91e16c282029652e86b1",
  "SMNL": "4c7c724a30a40e9d7a25d6f7fe23f925",
  "PMNL": "919266d3edf6b5b9439ba446266f2d9f",
  "SPMNL": "f3ccf655247b242e81dabd4977238663",
  "C": "c9a69a985b3dc4fd8291ed899443c0ca",
  "SC": "9a1f6c78dfcf18683bdf13807da1cddc",
  "PC": "1bb92394ee0221df11facf658a0d5686",
  "MC": "1621c6caef6b1761422f82d0616c850b",
  "SPC": "7420d5a4fc8777a982fa743e0926b776",
  "SMC": "0875844ada3fc21b7e42cf5149a4f8b5",
  "PMC": "61977a696df3009e172986e155e1acb2",
  "SPMC": "efc753e4404a62b31b005bb66b8047c8",
  "NC": "b6f0886d6423abbd6a005f3d20ad6ab2",
  "SNC": "4c607d982269c3bbfcf12c86fc1c5359",
  "PNC": "c2c295ac28744546c23a8f79f2c49e7a",
  "MNC": "2fe805fb98eb282a5399fa17aa7e48f0",
  "SPNC": "94f8646a346ca863b94dffd2b08ebec4",
  "SMNC": "f8112da0a4b93fe88f99db0359e71b37",
  "PMNC": "022661a74ae97c5b333544ad4c7b230a",
  "SPMNC": "c4f7ef922d02b7355074a0a4e659b29e",
  "MLC": "d254379cabf320afc3d7488af04de8a1",
  "SMLC": "edfe925586d1458885ad120ea3372ae2",
  "PMLC": "3446824aa0fa0cff14cad429e1acfeac",
  "SPMLC": "5ee4c371fec2b4244e21236ca895bbae",
  "MNLC": "f51d51091218ed3d31969f6036a52b2e",
  "SMNLC": "de2fbd430a896778b58011f2822bdc22",
  "PMNLC": "6bb46e7859e08adf8cec07def6ff8942",
  "SPMNLC": "cbe44242f8737bd46f1a8a881fce0482",
  "F": "fed974db94e981212c014ae87f81b986",
  "SF": "7fa4c7d4ccdbe892ed53a6dd55b53fc3",
  "MF": "21af23d06023cd01d74641b7ec82dadd",
  "SMF": "f50c0ff5089850ebd313ccfbf3b9e9d9",
  "NF": "824c47840599fb5d80bd8ac9f087b468",
  "SNF": "82e610d267ed1dad6d6d8b1e659b72a4",
  "MNF": "d8dbf2b149022993a4d75fdb0f36b0c3",
  "SMNF": "72004d58bbf7629f1da31f40a0c323b6",
  "MLF": "fdc253b7ef8ed3a2a961e5387d3b33a7",
  "SMLF": "80574d2983387829da8328f3dbfa927c",
  "MNLF": "e92938f5f17746b0313b4d65aeb26587",
  "SMNLF": "236860480a8267c1b4115d4e4e21b83c",
  "I": "36119a2ce8b7d88f2a78b5a8cd9e54cc",
  "SI": "4a9d0e3b2dea46302b444ea250d5e887",
  "PI": "66bfaff93f79c336d785faa9970cdf23",
  "MI": "5d257ba9a091ae4df42d23441aaa984f",
  "SPI": "232a64f959fe699a5ff7d0d5ceb31b5f",
  "SMI": "1cf04698a41eda524f49372297de3390",
  "PMI": "f5938eadceed9b9d2ae72a4279bde138",
  "SPMI": "b19d6020d216478877f40adaf131abcc",
  "NI": "bb003aa59ccb5f50004bc06193b18428",
  "SNI": "8899e652fc5e652e9ca7c83d1581d013",
  "PNI": "7178117db14b46f086193ec10beb9a02",
  "MNI": "81951e6af7e422306d8fe19644792529",
  "SPNI": "ff9408037365e84079c957fce3a74e75",
  "SMNI": "468bf5bb8797636ac192fa47704c8a9a",
  "PMNI": "aefeb77a659d25b01f946b194bdae5b8",
  "SPMNI": "c310b64527ae4a36a93033450eafc540",
  "MLI": "f161128479f7e185e255b96b888285a9",
  "SMLI": "31d939505f06f7886ebd437364a39527",
  "PMLI": "16d73e8bd1a60fe672422a291512e03c",
  "SPMLI": "bd5a6777c9591e3dca64764e92058abb",
  "MNLI": "6f4371593988edae4e873424a0629691",
  "SMNLI": "8f25b1fa8c2499155b3b764a295e0e1f",
  "CI": "3fd119b1a96884df9c109325a8de629c",
  "SCI": "ee72a7b2fa6950de555e6b4671bba53f",
  "PCI": "12d039f4cb97c0d1d1c95e07e951d3c1",
  "MCI": "4c73b738c98ae084b69e7e395794f80f",
  "SPCI": "6a75812e5fed19f29fe43779f9ae80e8",
  "SMCI": "b5062bcd52d200110e3832246dc3efd8",
  "PMCI": "404817deb923e462c6b0e575e52bb09c",
  "SPMCI": "051928f16962b5f7a63265c0b75017d0",
  "NCI": "b21b8ba623ac5aa6f45d3b7f9fcc53eb",
  "SNCI": "8b45e956eecb115ee7e4b37ce10a4e9e",
  "PNCI": "15b6f839d635edca7a60eff7d5201bb6",
  "MNCI": "048d7da6bea48ebe1f577a53194b327f",
  "SPNCI": "7a91575721b18b89e93526e7dc693637",
  "SMNCI": "5df1a9b53a4e5e9b18cb4ebc0eb2876d",
  "PMNCI": "de5ed752dfaba8f29cc159037178cdc4",
  "SPMNCI": "8430e2d834e8bcf583ffb08d041a2c00",
  "MLCI": "3e30ff3e600fbdff8376b1cc4cce3ba5",
  "SMLCI": "422e2e93e645f69f5cc9155fd3dd6517",
  "PMLCI": "d6c868c905f444956bdc986d22015831",
  "SPMLCI": "e24ed9847ca14ca123a2884d77a04af0",
  "MNLCI": "446dacb2fd7017dbdba523b8dd868e39",
  "SMNLCI": "5ef9405da92e7b9d075a195ae3e509dd",
  "PMNLCI": "893c8200863b3fcaa03a99f162c27a3d",
  "SPMNLCI": "94b39b7df0c8473055521774f206496d",
  "FI": "0d913b1dca1258d245853ba73309c1ec",
  "SFI": "15d512e69ef35eca9363e43a40145e24",
  "MFI": "5de3e0a95d51999e99ac2ca1afb13728",
  "SMFI": "91f7978e1777a37ba1529f9a95ee36b4",
  "NFI": "d6353f6ca0ba6b650d337e599d50ce26",
  "SNFI": "e863b0c1046ece803d3aaed0203e2628",
  "MNFI": "692ec242cc08894f00b6c58c2876febc",
  "SMNFI": "444de219030ec2f3a12155eaaed99641",
  "MLFI": "1ea727fd2c1ea9c837901dcc1abe15af",
  "SMLFI": "8d6c5ea8e3b49144c4f0111e42810f6c",
  "MNLFI": "9c0aa44e57b9c1715b347e7b2d93b221",
  "SMNLFI": "e094b3290dabe3c68cb2b6b987fd6de4",
  "MV": "9ef41274c76e1de554d1ec6613741e81",
  "SMV": "e42d578b61d183bd577b3f5f718be987",
  "PMV": "3f634c45ccf1fbdb582e19de0ed9af8d",
  "SPMV": "ae856bf7ef0fb26d43f5fc600fa468d1",
  "MNV": "7412b47710f744e31235d3612285df43",
  "SMNV": "58232596b9343de9513742eec92da7c5",
  "PMNV": "f5364bb29c4084d55d4284f340954df3",
  "SPMNV": "0291b8093332ae895f198da15866f8c9",
  "MLV": "54ce8812ce3ed33498cb16021f9ca756",
  "SMLV": "40e1273ccf17d1ad5a7a918529a0c5d2",
  "PMLV": "eb0d64e271d69fc137a8e257c750824b",
  "SPMLV": "70882953a978d02531f152f8667e44df",
  "MNLV": "2bed16499b6911eb700ed3c6baa93d1c",
  "SMNLV": "cee83b7a55bcedf814ebaf3498044ff0",
  "PMNLV": "77f1b5a4c3bb1a97d18fc3b71d605689",
  "SPMNLV": "1fcf19295e2dbe0108c4f8fa7501ee69",
  "MCV": "69ff2cae0b6a65fca8211ea69a239307",
  "SMCV": "b2b07163ecb0a63b657fdccfc15a72b4",
  "PMCV": "d865c3f0ccdc0333857d764ff1a79287",
  "SPMCV": "ed3f79343ee720bfdc1d3717c550797a",
  "MNCV": "c944b44748045c5baf6c92f536a3fc57",
  "SMNCV": "4a3841638ffe46db97f4679279bbc27b",
  "PMNCV": "c3e1180e4506e948fcd6a5710ed28a07",
  "SPMNCV": "e24d05d38eca07a3142bd3131833fb8f",
  "MLCV": "e7b5164ddc8dd215a6ac06a6e18c18a9",
  "SMLCV": "df492cb1bb0a23f37beb7565fe6b8be8",
  "PMLCV": "ab2e0f9466dea7c6eb6cfa63ee4176b2",
  "SPMLCV": "eef7e4ca544e0c4b602f1acfad04d53a",
  "MNLCV": "f6f9ee01c065444a41f802f5c68b52f6",
  "SMNLCV": "6a30ce68cd802fa88a89b3b800125f41",
  "PMNLCV": "01cbc6c196e01d08982194a9d6725448",
  "SPMNLCV": "a75ec3b528680f85fb89a3ece74bc436",
  "MFV": "2bcb93d9b98b0baba1b8b9cf9f1581c7",
  "SMFV": "843de41fb1d8c4f0039c2492d9a1b631",
  "MNFV": "a88a3ec3572f84c1ad1ba0a4545d2dd0",
  "SMNFV": "ac6be172668ba258ffd81422f6b2e7b5",
  "MLFV": "9ca9d07844bfca73169fa634dd72e0ee",
  "SMLFV": "f84b49ddfac5c12481c5dd1a1ad729cd",
  "MNLFV": "272c746aa5f0179f3e7b10e19c0e6214",
  "SMNLFV": "d65b2ffb7283a8a8f5af52423799e75d",
  "MIV": "544ec21ea0a85a042349527dcb4ebefe",
  "SMIV": "6b56aa8384be830c25f858b167bf78de",
  "PMIV": "052fbb9fba70055131eb7bb05ad3a490",
  "SPMIV": "9c8260eee27c7a1c5b273482c17c38c6",
  "MNIV": "50d243dc41d70664bd91f47e559e169d",
  "SMNIV": "2fa963700e9c9544c5154caff2445808",
  "PMNIV": "50a1f9258e4d05b326e412f11aa540e5",
  "SPMNIV": "059e91e6e6005b033389eab9c0e2d1d1",
  "MLIV": "64ea77f06c9afd835cba0c75dfe92486",
  "SMLIV": "27f34efdeea4a3e871265b3343ad4a39",
  "MNLIV": "4f4f7942e36983d69ca6b6f2263f936a",
  "SMNLIV": "e087afc5429feb5e1051159582526aab",
  "MCIV": "f9ced26d5f571109b13d33cbe6bf480d",
  "SMCIV": "4b6217ae0266ddbe0e834eb5965fd00b",
  "PMCIV": "979a60e44f8ace04c0b680ec7b6e221d",
  "SPMCIV": "b6aba1644dac52024d5f240f63302cb7",
  "MNCIV": "09302b4a9a54898bb8436df80167bfed",
  "SMNCIV": "74372b8fce506e4a0ef23e4f8c19c0a9",
  "PMNCIV": "306b4ac59f5c7a0247ec8bbc5c7a05de",
  "SPMNCIV": "5eb977258c38cd03e325e2da987c2d1f",
  "MLCIV": "5f8da643a29b6965c1b15856393a7c66",
  "SMLCIV": "7ccb9b372609f8cf88dff4e65624f9f8",
  "PMLCIV": "e80958891e5ad04c2a5999e5daa999eb",
  "SPMLCIV": "ec1c4972800e3e18f8e0d7c0d3545c79",
  "MNLCIV": "3d412182eb1d3ad07cc424e7973fb7eb",
  "SMNLCIV": "b4e17fcf8711df2f776ae872d37d2423",
  "PMNLCIV": "2deba38c053b8503ebb1492262432391",
  "SPMNLCIV": "ad0761f72125b33cc8213338ef958800",
  "MFIV": "9b1f97b23783740d0c2439887b355cab",
  "SMFIV": "38abc6bad41de140c8f211f7d6dfe7f3",
  "MNFIV": "933e8d61759da6fce053041a96249179",
  "SMNFIV": "0874214528f6fc205b3cf0c39b86c8aa",
  "MLFIV": "2566cf42097a6b7ad93a3903b7e1e14d",
  "SMLFIV": "e8d27afaaa0e83668ffa49573e6f2328",
  "MNLFIV": "c89f9ae307d5a9c0db20f39b25596a73",
  "SMNLFIV": "b34aac01f3bf5e292d08bfe24036be57",
};
var TESTED = {          // mix -> MD5 of the build that was run on a Helix Floor
  "SPMLI": "4ee1807defb554091d7ebf0e447a5781",
  "MNLFI": "ffb329061fc4f783b1504ce41b6b471d",
};
// The fingerprint of what the builds read (SOURCES, FULL_SOURCES, NAMES_CSV, SPLASH, BASE_ENV, TOGGLE_ENV; build_floor2.py)
// when REFERENCE was made.
// tests/test_floor_web_build.py fails when they change: rebuild the table with helix-floor/scripts/builder_references.py.
var INPUTS_SHA256 = "be71c63784d838b36343b564f89549c56d11d451156b6f1d332a03da4e304b97";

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
