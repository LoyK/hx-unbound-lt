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
  "M": "42ddae6d1e818a1a26da46d83953fd6f",
  "SP": "54234136769fc600e8e75e20207c037e",
  "SM": "06cfffa67d74f448f328ebb9b8280942",
  "PM": "a096ee1a3489d71d88ee4d558e2aa95d",
  "SPM": "d754529fb5b17abb90445e8cc6edf78d",
  "N": "0da11e92c329dbae4910bfb3ba561ff0",
  "SN": "f71dc66585056ff49eda5d9bbaf4ee47",
  "PN": "745bd28e6d79cc016ec12749eb88bb30",
  "MN": "f8434b74e0cf588deeeffbaf80565bc1",
  "SPN": "44478f5e3a3a8bff4e5a3d597711e27c",
  "SMN": "a5f5c30ec12ecc275e0604c10d6f0cb9",
  "PMN": "85410347124362a48a97343bc997d222",
  "SPMN": "7313a7ca12b9c9f08f533202e5c4b19e",
  "ML": "40b7d934d13f8e6c2fd0132e4ab2d93c",
  "SML": "60813e5adf2efa6865c0d5c9379232f0",
  "PML": "157219565504581bec43fc0efcfc5e43",
  "SPML": "f44dfb7542525a3e86c70dc258afb352",
  "MNL": "1db850e42cbab0db884335fe14ef524f",
  "SMNL": "8158034bf81dd166dc082289494f5790",
  "PMNL": "14911042f1e1b2488edad3a8185ee147",
  "SPMNL": "dae865ef9477f4697af316a5ac172262",
  "C": "c9a69a985b3dc4fd8291ed899443c0ca",
  "SC": "9a1f6c78dfcf18683bdf13807da1cddc",
  "PC": "1bb92394ee0221df11facf658a0d5686",
  "MC": "7f9ebc90791aebac23544058c98303a0",
  "SPC": "7420d5a4fc8777a982fa743e0926b776",
  "SMC": "c7352c34b1c2a176a6a7ce79857016d8",
  "PMC": "82db8c75165540a872e89eb1cd503baf",
  "SPMC": "df2c12eb103ca0ad8871ed53330f160b",
  "NC": "b6f0886d6423abbd6a005f3d20ad6ab2",
  "SNC": "4c607d982269c3bbfcf12c86fc1c5359",
  "PNC": "c2c295ac28744546c23a8f79f2c49e7a",
  "MNC": "964592ea9c1f890e5e509541f608b77f",
  "SPNC": "94f8646a346ca863b94dffd2b08ebec4",
  "SMNC": "8c46a9a8e7fff642b5d7f6f41e34ada3",
  "PMNC": "76e0e391668d6230757c243f85e60666",
  "SPMNC": "d3c03558ace4d2135da28868b93ef3f8",
  "MLC": "8ddb8f80d93beb104b4c527caceeabad",
  "SMLC": "4ec8924b9991aa7212e74742d5371591",
  "PMLC": "6156febaa593d56b58d1e5ca3a3e2cd2",
  "SPMLC": "943d427fb48f47ac99c436e86d77e9ee",
  "MNLC": "79d37bb4a477165d0a0acb2f8c7a5b84",
  "SMNLC": "57d1520e25f2590b7f1599b62f79fd32",
  "PMNLC": "13d6bce3d2ba47f5ecfe2cab54856ac3",
  "SPMNLC": "049da8660564755702c36f3a8b5ddbd1",
  "F": "fed974db94e981212c014ae87f81b986",
  "SF": "7fa4c7d4ccdbe892ed53a6dd55b53fc3",
  "MF": "17e4d50fa78cc053f730bf0c4d7cb608",
  "SMF": "36f645d4a5937bb99dba64c03c866332",
  "NF": "824c47840599fb5d80bd8ac9f087b468",
  "SNF": "82e610d267ed1dad6d6d8b1e659b72a4",
  "MNF": "3760568a9f07b341f4e29f9c9cc40a3b",
  "SMNF": "1bc4ed9b90d57ed901b36d1c0d6cee6c",
  "MLF": "2202c03084b87adf4cae6bbdc725b4a2",
  "SMLF": "f017cc11fa141455032336593f56e019",
  "MNLF": "af8ea1e77b98a8e238a4a556a85b110a",
  "SMNLF": "d6ef4364b86b8e6ec0b3928881871b51",
  "I": "2cd3086522bc5e88fe7740544d6d820e",
  "SI": "24413155ecfe9ed2109559151f7e900a",
  "PI": "9403e65621bbe605c10ee49d5c5c9b47",
  "MI": "4b40b404ca8ee29dd1d8ea35f863e2df",
  "SPI": "839c911e3b103a5ae421f83474a0d5e4",
  "SMI": "c094570682ae955bb3b1d2da0cef6bd8",
  "PMI": "d1896f45347646dd8b2401c7fb78d055",
  "SPMI": "afaf2c589414d06f2a21a101f5e1ea91",
  "NI": "9142716418b33b5a27a7314b20eb0121",
  "SNI": "1ef033e8d2a6a8dbfe1b3f677d934d22",
  "PNI": "b59fc34b04314e03de5d33f9858ba892",
  "MNI": "1ba8dcbc4dae9bd9e4f4e3daa7620b04",
  "SPNI": "cb125781bb881c5bcccd8c5c52b14af6",
  "SMNI": "36c4398c93ba3d5e5cc380b33ea4134f",
  "PMNI": "2dc81f78fdffeaafb3fb1b87ab8561ce",
  "SPMNI": "0a992b5f667cfd720bc7e7c22cb0c7c5",
  "MLI": "c1e530a20e5abdabea524e4a18f7771e",
  "SMLI": "03a31ca7b667293ea7f1c1d5016d1cdc",
  "PMLI": "a481c0a6504ea3678dd5b9764d77ae25",
  "SPMLI": "4ee1807defb554091d7ebf0e447a5781",
  "MNLI": "2be8813f3f661b2bcf37914eecba2ac9",
  "SMNLI": "113350738b2790dbb9438653f259ac56",
  "CI": "6bea8c743c1f9a791bbaedbfa3897ce6",
  "SCI": "cbcf5d2b3ac96604f4f9c5a47c207305",
  "PCI": "d2e462c336c027e2282df756eab10836",
  "MCI": "3ac79b84e75bc812877b7da6303d5c59",
  "SPCI": "6136c3efa06e46a0e772c49c9c9c811e",
  "SMCI": "5ba45ab8e5fc9ad24d4385be3a53e40f",
  "PMCI": "39638e0e51f5c187e10c5a95c51eb811",
  "SPMCI": "b2a5ae1c023d6fff34651cfaf0fb4437",
  "NCI": "9fd2d0c6a308cbc58badc4e95435aa2e",
  "SNCI": "f30b3212614421d02b80dfed61642ad6",
  "PNCI": "b8c0af3fcb0304d2407bfbb630fa7c5d",
  "MNCI": "0f35129a0e2dac43e5a453f1d66bd507",
  "SPNCI": "799b32a918b34682de85a3f025e6865a",
  "SMNCI": "2d47c627ffef267f9783795832425735",
  "PMNCI": "d4432ebfd13318ac38ee197c91160346",
  "SPMNCI": "ffae17a54e02273d8a7d9b1004daf5e9",
  "MLCI": "64bc077ece76bc224202dc18bca7b43e",
  "SMLCI": "381af6c27e846fe62e2e2290bccc6624",
  "PMLCI": "57eababa012dd601d52eb3d188b30e26",
  "SPMLCI": "5848695ddbf4df53d71757713ce905c8",
  "MNLCI": "77e956336a540a07bc0aceec16b5d376",
  "SMNLCI": "d37a4f74257de9d4ec44f3da9a145ceb",
  "PMNLCI": "67b0cf53d13108fab294861da8efb5ae",
  "SPMNLCI": "ec1176195d4f31730d247f7360d7f2ec",
  "FI": "6ff92f68270cf58b466b7f41c6f7f651",
  "SFI": "79e217c2a2291b5c6923a28715fce03e",
  "MFI": "5da078c4d00976a42f6c394be30dfef4",
  "SMFI": "104f7bcfa3d31feb86bf8e8a1e687adb",
  "NFI": "30fc4e9906c726bf45239ce13fa085d8",
  "SNFI": "bae71caa7471c150d263fdb7226b46dc",
  "MNFI": "4a4df1029a14806e51a97ef3292f024d",
  "SMNFI": "cf173bb80b32841b8ce1f921cc5f96ba",
  "MLFI": "8b56b1a5711c8508f08cb0ce773b4075",
  "SMLFI": "f7d3a0e0956d6bb261d7e7236dc8bce8",
  "MNLFI": "ffb329061fc4f783b1504ce41b6b471d",
  "SMNLFI": "04bf6d61c4432b91829b734e10c129ff",
  "MV": "637275b6eae06557a0a92351d3edda11",
  "SMV": "b41d6b91b70ef130a6f39e095b87df21",
  "PMV": "8312a32e3f58d0b5d0f5c18de3dcab79",
  "SPMV": "526d1c2ca1f3a0c8ddf70304775b6d2e",
  "MNV": "700227c349c3ac8a7a3c416d5d1f7a35",
  "SMNV": "4601258c68df27901dbc6a216c46971c",
  "PMNV": "fe0a242cec1786858d8e8b2a56776be2",
  "SPMNV": "f9ed7d0659cd9d31034620a1cc4001a0",
  "MLV": "0311e9ec2c42cefdd35be1d8f80dd807",
  "SMLV": "5e2d0f1b81b97dd4a665c3635fa59f6e",
  "PMLV": "a2c0a227664c529d50503db812afff49",
  "SPMLV": "13262215234d33464a7fe27c507ed0b4",
  "MNLV": "4a7c24aa4520d6063076dad0f7baa0ae",
  "SMNLV": "51ef7f172c62a765e11d1e8ef40bb48c",
  "PMNLV": "218c8f767f463afde51f11bf937b6aec",
  "SPMNLV": "56e51ae0705a2cc5ebb4b6e0b572710c",
  "MCV": "cc7acafefd133d7053e72939c331558f",
  "SMCV": "334581da7b260a89e2172dc18fcd95c2",
  "PMCV": "348d42d1a43d4192f7cd73ad4f1e0034",
  "SPMCV": "c7a6c30c0c3af5e5de36aa355c9cc247",
  "MNCV": "127e10309f2827da9c02bc28af01551c",
  "SMNCV": "e79cc2b737f4dc42b9999af828a17462",
  "PMNCV": "f69df0abc1080d016acbceca0b201e4d",
  "SPMNCV": "0a501dd1fe6d8880b63d2b6f8cb0b495",
  "MLCV": "9dd9df920ea3c833f40e9efc61a06f28",
  "SMLCV": "823f65800497daf67e0b2cb3f3e2dbc3",
  "PMLCV": "ce50805c435bbb944329a3e3b9328da3",
  "SPMLCV": "4d3cbeace401b1917df4cd7f11390738",
  "MNLCV": "42f29ade672b998c1961ed6798ef8c7b",
  "SMNLCV": "ee3283b644acfb03620b774b527369cc",
  "PMNLCV": "40604c32ce689763baad89adf7388427",
  "SPMNLCV": "811bbcaf3bdc320d62f2515ca1a9ed29",
  "MFV": "439740ea192d8123f3111beff6167daa",
  "SMFV": "0b348ebed66ff9af4642f3cd4183e950",
  "MNFV": "afbc60e3ce2ba66853927535a49cc1d6",
  "SMNFV": "47fec8809df52b3a568c978768f0b835",
  "MLFV": "ca7bf06e61e2a3eb94b9be5a7306294a",
  "SMLFV": "36d2f0ba5a502d98d3c4a4d5484ce3b3",
  "MNLFV": "2d376e5502885edb57ec70a057008a3c",
  "SMNLFV": "2967ebf7b95bef26a76dcb7c2ed20f14",
  "MIV": "15357cacf719de7920d1f54784901013",
  "SMIV": "198374a97596fc38dc37dab3da35d55a",
  "PMIV": "4f27c6e17bd9101eec7702ef83fdfeff",
  "SPMIV": "2b6173857fe9dbed5c1ebcb21bbab5dd",
  "MNIV": "b410fc75ff05dceff31bdcd69ca81154",
  "SMNIV": "45821278829aff7490a7a5f441ccfa9a",
  "PMNIV": "cd351e58c1ca8528492f8e048bdc4a42",
  "SPMNIV": "b2d89e14fedeb826d495c1bd6e21fd6c",
  "MLIV": "5eb276a0d698ba11165c6915bda39333",
  "SMLIV": "39bc120327f732c533b4da0bc3812f42",
  "MNLIV": "4494ec0a57bac055205aba79f1168a88",
  "SMNLIV": "55526c695c9b3dfe9b974523c4bb63fc",
  "MCIV": "916314059e0c1e40401983dffee44fc3",
  "SMCIV": "534bd2b1dafff434ea360c7e1b6a0ee0",
  "PMCIV": "b379c5123e6b5758360b249ac86d1749",
  "SPMCIV": "5920f787a02614d098cad3ebf8cece63",
  "MNCIV": "eca613c3d9004b9db0a9639d85e592b8",
  "SMNCIV": "be2e487a7aec11cde80f4e85888aa910",
  "PMNCIV": "71713a933c91914becd4de134a20153c",
  "SPMNCIV": "00cf3ff15c90aaf0350d26847ab23335",
  "MLCIV": "e59f8598214a8cea2f2ffa3b3ed5b6b4",
  "SMLCIV": "bea89c1cb5278ff1a98b2a712c8e8acb",
  "PMLCIV": "a4a138262fc24dfee1586db4fc03a2b0",
  "SPMLCIV": "74c3ae2b6d23dd61c12501800c5aef32",
  "MNLCIV": "5a3c7407d27827da532fa0b9a99e4b8f",
  "SMNLCIV": "199a62f691b7e352afa23b1b999c140b",
  "PMNLCIV": "7e4e25eb47d673521a07589696a69c93",
  "SPMNLCIV": "5df68fbe64db627f3696b628285f0382",
  "MFIV": "50496a9e347830873f1ecf0df7a51a26",
  "SMFIV": "b4440244bfc3a9316144f6c3089e4eb4",
  "MNFIV": "30ad3974dfaac70d154eefbc6cea647f",
  "SMNFIV": "3a9f61420b9ce89b019df7a5c4b28995",
  "MLFIV": "b33949026a91251086bcee53c5521a2c",
  "SMLFIV": "82ed7fb67b1fc04b443c615dac71ef41",
  "MNLFIV": "7c9706141d576157a867e727451e67fd",
  "SMNLFIV": "827f4888c106efbe5746568095ca87aa",
};
var TESTED = {          // mix -> MD5 of the build that was run on a Helix Floor
  "SPMLI": "4ee1807defb554091d7ebf0e447a5781",
  "MNLFI": "ffb329061fc4f783b1504ce41b6b471d",
};
// The fingerprint of what the builds read (SOURCES, FULL_SOURCES, NAMES_CSV, SPLASH, BASE_ENV, TOGGLE_ENV; build_floor2.py)
// when REFERENCE was made.
// tests/test_floor_web_build.py fails when they change: rebuild the table with helix-floor/scripts/builder_references.py.
var INPUTS_SHA256 = "5e17283789d162bf6d4bc24a9c149cc59e87d1f9faff26e93ab1362b87c282a4";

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
