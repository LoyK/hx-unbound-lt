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
  "M": "da7e0ff787cca93c5a855966fa06d240",
  "SP": "54234136769fc600e8e75e20207c037e",
  "SM": "e0ba045527aa64074491fd581e1a1a24",
  "PM": "72a80cae97052de5df983386e5cbda32",
  "SPM": "9b638dfd52fd42d2b4ce970f842c5c1a",
  "N": "0da11e92c329dbae4910bfb3ba561ff0",
  "SN": "f71dc66585056ff49eda5d9bbaf4ee47",
  "PN": "745bd28e6d79cc016ec12749eb88bb30",
  "MN": "62b9159878de1aa1a36e1cb6df353b9a",
  "SPN": "44478f5e3a3a8bff4e5a3d597711e27c",
  "SMN": "8db42dc13dd540d630852ae805c3a1d1",
  "PMN": "42ad8884aa31234b58052c2c120cdc10",
  "SPMN": "7f64a93af2f96749b42962494d9346e9",
  "ML": "e0687c72d568224a47c337c9502db23a",
  "SML": "90723e31b1d394eb6f4fae92fc760bbb",
  "PML": "fbac218fdde2c93f75346df1215723f8",
  "SPML": "e57f0d44d705bbfb449b41872caedd90",
  "MNL": "33a9e0a830b84b7f9ea41e75629fc2c1",
  "SMNL": "357a0726c760fa4a3fc12489ea7c3a14",
  "PMNL": "7d8d45d0cc9b1882983164b82854fed0",
  "SPMNL": "a99c6ba418f95dde984e33eabc6a8236",
  "C": "c9a69a985b3dc4fd8291ed899443c0ca",
  "SC": "9a1f6c78dfcf18683bdf13807da1cddc",
  "PC": "1bb92394ee0221df11facf658a0d5686",
  "MC": "0f615d5cedcddd194a60ef43af9b7bbc",
  "SPC": "7420d5a4fc8777a982fa743e0926b776",
  "SMC": "8dbc8977eb7ba17c85c5b89fa57eb42e",
  "PMC": "725a5c5c7d2417136bf6ead7652c8818",
  "SPMC": "f40e5a5c9b65a41f17d000ecd85fcb4e",
  "NC": "b6f0886d6423abbd6a005f3d20ad6ab2",
  "SNC": "4c607d982269c3bbfcf12c86fc1c5359",
  "PNC": "c2c295ac28744546c23a8f79f2c49e7a",
  "MNC": "41233e046407b2dc47505dff070c9e54",
  "SPNC": "94f8646a346ca863b94dffd2b08ebec4",
  "SMNC": "de129994a16ca10467d8fae28832f680",
  "PMNC": "3d3ccd99f20e8af2371b7dacfc79dd98",
  "SPMNC": "8ecb103ca7c6e1d2265ba369cf5a6e1f",
  "MLC": "31e9c1d37a88effd63dd12e7d3e2117c",
  "SMLC": "692019841355c3ae6ccc92713169e8a3",
  "PMLC": "10e3976f8c971b31021d1073e8255b4c",
  "SPMLC": "b5e6969f8c0b3b88d2a3b3e750a3b268",
  "MNLC": "c3c4c7379d87c91300d846fe62c2910c",
  "SMNLC": "88fe3e185d6e0f50e07d430a934db68b",
  "PMNLC": "f318410b53711da1fbc92ce041135c8a",
  "SPMNLC": "98acb5c1f87fef9e397d4463f56c8c63",
  "F": "6cdddc2de104515d533a1b715b050aee",
  "SF": "428497926a4af2d1e540c12c2e826fe2",
  "MF": "54f7876030d736865e68c740fcaa106f",
  "SMF": "96920cf3614838a80350ebe14653776b",
  "NF": "5ea0166978f651b7f01e8d445f978901",
  "SNF": "15a61d7e6e582cde5370b6bca9657736",
  "MNF": "aa185b0f2fef83121f23006e4ae43cef",
  "SMNF": "a4264f3776e38426246a5bf1ae28b5dc",
  "MLF": "9f04de92225f3007eb826492ff73d08b",
  "SMLF": "5ee471c458b8d41fb6a0cd357a664ee6",
  "MNLF": "6bdc0dd9dbd59cc2f7e3439735a1d3d1",
  "SMNLF": "945487e611dd9277e158ea93b4b9b358",
  "I": "2cd3086522bc5e88fe7740544d6d820e",
  "SI": "24413155ecfe9ed2109559151f7e900a",
  "PI": "9403e65621bbe605c10ee49d5c5c9b47",
  "MI": "4d97bc76c0a7eb0e0ea71eda3d7e2427",
  "SPI": "839c911e3b103a5ae421f83474a0d5e4",
  "SMI": "f6173df3054b88ab9d5d9ebd57792fa9",
  "PMI": "c7ea27b575a929b9c649b8f4e105cf00",
  "SPMI": "df97b6ed44e6822c90702cae324b3187",
  "NI": "9142716418b33b5a27a7314b20eb0121",
  "SNI": "1ef033e8d2a6a8dbfe1b3f677d934d22",
  "PNI": "b59fc34b04314e03de5d33f9858ba892",
  "MNI": "245e02d4cababccdbc0d1681807fee92",
  "SPNI": "cb125781bb881c5bcccd8c5c52b14af6",
  "SMNI": "d7bd96857f85c85be21d1529540d9cb1",
  "PMNI": "da849745b3fb3fee8a53748c92c7d31f",
  "SPMNI": "230d02cfcb77c6941851592bf5773aa3",
  "MLI": "1cac12e67edb5eda3f5331af763a41fc",
  "SMLI": "8916335929efac27f2c117a597a44d6b",
  "PMLI": "8a32dec64572d4507a9793e95c766910",
  "SPMLI": "643c8a9c77ab1f7f7c00c3212ef61b85",
  "MNLI": "fb1d93d2071b994816d95ae79d59bc57",
  "SMNLI": "0326da16912b821669108380d841adb3",
  "CI": "6bea8c743c1f9a791bbaedbfa3897ce6",
  "SCI": "cbcf5d2b3ac96604f4f9c5a47c207305",
  "PCI": "d2e462c336c027e2282df756eab10836",
  "MCI": "ca7614571ad301aab922b2cf3d60e9c3",
  "SPCI": "6136c3efa06e46a0e772c49c9c9c811e",
  "SMCI": "9f73ed7abab8fe6fe8a074b2002f654b",
  "PMCI": "c88892f011e7a7dc993ae08ee9976e3f",
  "SPMCI": "0b988d04f6f057a59c31808a4305cf10",
  "NCI": "9fd2d0c6a308cbc58badc4e95435aa2e",
  "SNCI": "f30b3212614421d02b80dfed61642ad6",
  "PNCI": "b8c0af3fcb0304d2407bfbb630fa7c5d",
  "MNCI": "8f97d61df48f68b83f92530d2f2d3523",
  "SPNCI": "799b32a918b34682de85a3f025e6865a",
  "SMNCI": "42818aba01ac998f09f3a7805d8366ab",
  "PMNCI": "7bd44b0a39faae90bdc9592b73e715a7",
  "SPMNCI": "f6412becd697f25b6795f8b3f00e7e57",
  "MLCI": "c5ba0f12575739a92cfdd467d066f993",
  "SMLCI": "c474570eb064fb1494c11de39dd3a5dd",
  "PMLCI": "0d5ed850686b1e81dbe30be3bf56d817",
  "SPMLCI": "af4cf054b77a2c4572410306c94c9276",
  "MNLCI": "ec51a3f22a274f262e330822344dab79",
  "SMNLCI": "6218bf20d865e8b29206a39d56fb3638",
  "PMNLCI": "3567c94537b9d60a722c1e7250a208e5",
  "SPMNLCI": "feb1d7639ce421bd2dfa7e808b94ecfc",
  "FI": "1ad11236086b4e16db4f77f5ef8a8894",
  "SFI": "1f187a3ab6ad0ce5468110e2f413388c",
  "MFI": "caa2efccec7a0ff9d749fa4d6d73f12c",
  "SMFI": "2415ff79ed32b4512fc36795bc452416",
  "NFI": "092419734e955ad0f46870834d5c7fc8",
  "SNFI": "54d8f4eeca963cb32d4962dfd21b36ae",
  "MNFI": "9ad1efcea31115aa7e9bf05872bfa53f",
  "SMNFI": "b58ac0494619f8fc06d2b1e9caf09c05",
  "MLFI": "44f44348a0e6ced5977d067e0da7b3f1",
  "SMLFI": "f4a74b81882f88c6cac10fafaf23c425",
  "MNLFI": "5c7ca1e079690a1ac7f56d791a0709d8",
  "SMNLFI": "5a58f9516bf0c2a41cb3e4735914c773",
  "MV": "08a8b8cbb00d74752d62e2b9bed9502e",
  "SMV": "fa91accabb9cfa179a818f55cc52c85e",
  "PMV": "8f51bca868af86320b19027357c381a7",
  "SPMV": "6da129fdcc0ed109bcebac6f3a68e4bf",
  "MNV": "c5dc4605227e0bb478e7230e2ffd38d4",
  "SMNV": "d6795df563d66f75653d4245f3428c78",
  "PMNV": "b441f1742f933e4b6db15de733433096",
  "SPMNV": "03fe5ade0e06249b79c4402ee9686ff5",
  "MLV": "2ed5c540a0d2fc6902fd9fc186b54a69",
  "SMLV": "ee1ad526ab8531b6038c4b6fe4d1c8f9",
  "PMLV": "4a886e25e0697e5dc91eed7315fda009",
  "SPMLV": "0595cfe5e4c627871455b0e0466b9466",
  "MNLV": "067d66faab20216dc65596e3c07fb4b7",
  "SMNLV": "7a1b6dbdc8cbae806347c5f1297e92ca",
  "PMNLV": "e43ab25ebfc49532b062694095f4d7c9",
  "SPMNLV": "4d459f21e14befbeeb61eb799f4b1fc4",
  "MCV": "b6925f8db3eab1ee976aca9492bd0fc3",
  "SMCV": "1e0815f4c33b149d23a72f0f63a12ba2",
  "PMCV": "9a984084c105acb4e5ec37ab66cb7f52",
  "SPMCV": "76b9003c2319ed7ac156a466d94c99bd",
  "MNCV": "75c741f9717203b3e07c4ec0d9247d70",
  "SMNCV": "82b2a51c037e9f3e66c7386c39723324",
  "PMNCV": "4c556f0ecc414de2743cbd7b2e0c0ebb",
  "SPMNCV": "710bd3659c259548e37b4162dfa54649",
  "MLCV": "29abe9dc8b42264d382e7abb83eecd85",
  "SMLCV": "408b6506b1475b82aad089a449adb99a",
  "PMLCV": "8d5ab8886b5e88a99e4c24ff665fd2d1",
  "SPMLCV": "265a2f1f016759be0f4ee7c3ec1abc33",
  "MNLCV": "90a43186e2aa1905e14aee943a3ed062",
  "SMNLCV": "e4c5baa12c3ec79b521f390c81f64025",
  "PMNLCV": "87ac1248909a51f6f7c4d578b6e7c05f",
  "SPMNLCV": "9c87c83596e1179a9f6e46cdaf302100",
  "MFV": "54f745782c255070de046cfc224cc1ef",
  "SMFV": "3e4a962b28c36f8c17e775f5a8389251",
  "MNFV": "7b2c5db910002a8f8330a8fbfda2ea12",
  "SMNFV": "6bce309253219208b4812a3a11dc445e",
  "MLFV": "94b55814c7acd3e585eeafe619ada9e1",
  "SMLFV": "9e1cc678b90878b11eacde3da77a9a2c",
  "MNLFV": "32596ae012b0ce70d3cc18833ca70336",
  "SMNLFV": "659591da71e2bae06f0e350c1145aed4",
  "MIV": "f7c21984b213df806e1a93ed6937851f",
  "SMIV": "432549bf2a2774f988ccbfa6593f101a",
  "PMIV": "00fa532931525e0d2c34c02ad8ccdf16",
  "SPMIV": "6ace237a10c853450b71ac73dab8eec1",
  "MNIV": "50365d97cfe35495152ccca9301d564d",
  "SMNIV": "d079d895aa9aee9f110c67566de5f34b",
  "PMNIV": "fd3887cbe4e7ef71d74dbeafe0782922",
  "SPMNIV": "2a9e288a7b78820125c14d367e0fcc1a",
  "MLIV": "51a1365a3e8427e793f2b2e8caa9ac03",
  "SMLIV": "12a3b9e13283ed8d9867a71b17afc59b",
  "MNLIV": "cc4a854e71119a9c10bdeaeeed8dd6e9",
  "SMNLIV": "0b0d93b686f74b208fc1845a8ff34bd4",
  "MCIV": "69afe9c7a2fcd100b783530c186fc1ca",
  "SMCIV": "005a7e716f715e68cfa14c07e255ee4c",
  "PMCIV": "bb8bb73aa0df21453cff86a92be17f2a",
  "SPMCIV": "f99564b699e486db36fb248b25c4360e",
  "MNCIV": "bfaa5f66d60db14d3124537a581fb1ec",
  "SMNCIV": "17117355bacdc9ae5622f9c6d3b9fec3",
  "PMNCIV": "dcd95e574c099a19a9db9b43df6ff759",
  "SPMNCIV": "79d18a5f7520df59f116f15dcb7e1c02",
  "MLCIV": "6ccebe903872fb5888dfdb1e381cb36b",
  "SMLCIV": "7526d335964f017e9083df1e90395a65",
  "PMLCIV": "e27e2fa3017665883b6562d222f6538d",
  "SPMLCIV": "744da929d0a689b1c6577ffe919c5dd5",
  "MNLCIV": "96488ee875169b4792dd6ae7c9cf8872",
  "SMNLCIV": "97f9b8f1f426be6aca48348d66364c3e",
  "PMNLCIV": "93ff868d465a3fe33d95a3c159ffccf6",
  "SPMNLCIV": "b68c4e3efcc39c1c96818cb886c4fed1",
  "MFIV": "571104c24a70b6e31a68b56510a21c2b",
  "SMFIV": "319924625b1e9e48447fa9bc443e29ce",
  "MNFIV": "fd7c5859a574bc064beb77a7cb6e6a9c",
  "SMNFIV": "7c0739e353deda702f3b468e1e927036",
  "MLFIV": "4de50c1010d04c1bb302ebfbd8979ae8",
  "SMLFIV": "7ab2755349a4c4f952b04e3c8f4359f0",
  "MNLFIV": "d9ec647a6e7ba067e6fb85d92d1aa324",
  "SMNLFIV": "c8efb8a2a76c0c39ecbfca6961552742",
};
var TESTED = {          // mix -> MD5 of the build that was run on a Helix Floor
  "SPMNLCI": "feb1d7639ce421bd2dfa7e808b94ecfc",
  "MNLFI": "5c7ca1e079690a1ac7f56d791a0709d8",
};
// The fingerprint of what the builds read (SOURCES, FULL_SOURCES, NAMES_CSV, SPLASH, BASE_ENV, TOGGLE_ENV; build_floor2.py)
// when REFERENCE was made.
// tests/test_floor_web_build.py fails when they change: rebuild the table with helix-floor/scripts/builder_references.py.
var INPUTS_SHA256 = "0eb4947ea1f8f64d23ebd341eb3adda37e239f4ebbc04569579861dbb63bb72d";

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
