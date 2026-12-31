#!/usr/bin/env python3
"""Physical ARM64 replay of the finite archived RequestStatus scalar Core.
Full composed byte f0 remains correctly refused by the reviewed borrowed ABI.
"""
from __future__ import annotations
import argparse, hashlib, io, json, os, pathlib, platform, re, stat, struct, subprocess, sys, tarfile, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
REPO="TrillionniumFoundation/Trillionnium-Chain"
BRANCH="refs/heads/feature/chain-hia-native"
SOURCE_PARENT="1b25848bf5db26fa990039872fc076c0617745c1"
SOURCE_TREE="cc15fbbbc9b38b5fe6868cbe42338299b97f486b"
HEPTA_PIN="f33d8da316de8fdf27b504371f1a5310997ff548"
HEPTA_TREE="378bc0dc613befc7006f1514bd2229357ae0d07c"
EVIDENCE="hia/qualification/chain-m00-request-status-scalar-cross-target-20261224"
OBS_SHA="66f32a006a7ec299f69fc359f2db7f5eb8a83b7ea072fa28e979ca6ee115fe0b"
ARC_SHA="4a74e77de4d2428f977e53711f614013a3144d473865e6ff07b2d40678eb9407"
OBJECT_SHA="7b735d9ef03ae2b7b25a9b05b85e813384c183d1c4260f30de6c10361b18c54e"
CORE_SHA="dbc1aa9e2aee28cb0c09b030ffdbd69b6e1f52abea6c4dd372f8ca6754c69f62"
LOCK_SHA="7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
PINNED_RUSTC_COMMIT="59807616e1fa2540724bfbac14d7976d7e4a3860"
SCALARS=("rs_terminal","rs_can","rs_flags")
MIXED={"or_space","rs_can","rs_flags","rs_literal_byte","rs_literal_len","rs_normal_byte","rs_terminal"}
SOURCE_PINS={'hia/components.json': {'bytes': 1100655, 'git_blob': 'c90fc158da92ac97bf57b749a66a949882e62005', 'sha256': '94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b'}, 'hia/src/codec/json_primitives.hepta': {'bytes': 8258, 'git_blob': '659234f8508a42d9bbdcad7653b3f44cc66c8ce4', 'sha256': '63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f'}, 'hia/src/control_plane/core.hepta': {'bytes': 109130, 'git_blob': '269ef614f1f7f02737d6dbf8087b6da1424e9834', 'sha256': '4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8'}, 'hia/src/crypto/sha256_stream.hepta': {'bytes': 115632, 'git_blob': '94b234b26a3a094f496829ef8bafdeb4ea7c8732', 'sha256': 'a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe'}, 'hia/src/oracle/values.hepta': {'bytes': 180671, 'git_blob': 'af555d227be161856339d97b4fdfe01da322b089', 'sha256': '4b7ccdbf345a94c1e2599406ba4717107c130d5a091797afbe5b7a3835b891ed'}, 'hia/src/types/request_status.hepta': {'bytes': 33847, 'git_blob': 'b06512293ee12aac52a9e8a6e6b67f9865dcbeb8', 'sha256': '360d41dbb16870e3a8ff6dcee5a5a638987ee2a785a5294938dc3e956db91f16'}, 'hia/tests/rust_request_status_reference.rs': {'bytes': 3789, 'git_blob': 'a2a1e3c2f6a39ce3617de9cb86070d45a20d1aeb', 'sha256': 'bb6ce9fba6523ad9c873bb659bb8cf6ad7d2c284c0cf8918ab2f00c7fe2232c8'}, 'hia/tests/test_request_status.py': {'bytes': 13528, 'git_blob': '4bff7521863547a737454e4dcec83e01ad356a39', 'sha256': '74f1b9e2bbc8e17eb5496b23ca38e324cb2423b4bfe1724426dd7af5fb40bd39'}, 'hia/toolchain.lock.json': {'bytes': 221, 'git_blob': '72455394a26b79b134218b1f3a6d010ac9f7c0f6', 'sha256': '8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71'}, 'hia/tools/toolchain.py': {'bytes': 14370, 'git_blob': 'fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8', 'sha256': 'c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63'}, 'rust-toolchain.toml': {'bytes': 86, 'git_blob': '8770b1d875864c5356dc4abad904b69ec484817f', 'sha256': '24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a'}, 'trillionnium/Cargo.lock': {'bytes': 42774, 'git_blob': '6427d6a15c34747ca49768ef271b6fd102e67e4f', 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'}, 'trillionnium/crates/trnm-types/src/request_status/mod.rs': {'bytes': 5459, 'git_blob': '2c2a8700b279b59c7b0bf30364aa78c99311d018', 'sha256': '6a7c533ac80bc312768d05985f57b5f55fed1c909f6c0f051006da0e8a8a2695'}, 'trillionnium/crates/trnm-types/src/request_status/models.rs': {'bytes': 859, 'git_blob': 'c1cb7e8e87bc0444fc0d34f5aa8fef90865b294b', 'sha256': 'b6edaa492be5f74533955f11ba02d67ca1f3fbca2da7e92de5ede7e9fe845312'}, 'trillionnium/crates/trnm-types/src/request_status/parsing.rs': {'bytes': 3152, 'git_blob': '104240f0a5bbfb1d915ff368abd124cd6420035b', 'sha256': 'c10c87fb6b5ee5409017bad70fad63ea08a820a0738874ba986359847fe916d2'}, 'trillionnium/crates/trnm-types/src/request_status/selected.rs': {'bytes': 9665, 'git_blob': 'e26dc4316f4ffad589cc4ce5c034dfe8de937c67', 'sha256': '9ba4924f59c5bf0f7e2321c8a3e0d06afeb1004bce41408b34a6961b295c36a0'}, 'trillionnium/crates/trnm-types/src/request_status/transitions.rs': {'bytes': 1356, 'git_blob': 'f9d04aa4d651e2c59ef80012a9dba6315e4b6214', 'sha256': '48067606ba9612669f198b20541d82ce312bb99f34b866d3fd4d69ed22d1aa7f'}}
ORIGINAL_PINS={'hia/tests/rust_request_status_reference.rs': {'bytes': 3789, 'git_blob': 'a2a1e3c2f6a39ce3617de9cb86070d45a20d1aeb', 'sha256': 'bb6ce9fba6523ad9c873bb659bb8cf6ad7d2c284c0cf8918ab2f00c7fe2232c8'}, 'rust-toolchain.toml': {'bytes': 86, 'git_blob': '8770b1d875864c5356dc4abad904b69ec484817f', 'sha256': '24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a'}, 'trillionnium/Cargo.lock': {'bytes': 42774, 'git_blob': '6427d6a15c34747ca49768ef271b6fd102e67e4f', 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'}, 'trillionnium/Cargo.toml': {'bytes': 2366, 'git_blob': '97489b8835be600182af1323349bf7778c5e2b03', 'sha256': '8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d'}, 'trillionnium/crates/trnm-audit-events/Cargo.toml': {'bytes': 273, 'git_blob': '0252a6a570ac9ac64745697706d994a255602a5a', 'sha256': '3b3ea395d825949d15125b2de9ebb3f3a1f737ea2fba1f6655123bfe0bc94b81'}, 'trillionnium/crates/trnm-bench/Cargo.toml': {'bytes': 341, 'git_blob': '70d56f08c4892ec14c7e16b10e534b53224689fd', 'sha256': 'cf2a27c3fd866bb156da9798f2a261d3b53e765c53522d9876e8b468f104d9a3'}, 'trillionnium/crates/trnm-checkpoint-store/Cargo.toml': {'bytes': 1076, 'git_blob': '55f5d41a3c6dcb329f7136b1e665ffe5d8f6d9b3', 'sha256': 'be08a5d633f6f5be655738a4e1579fe31a135b50633ad15a4f02fa272aba936c'}, 'trillionnium/crates/trnm-checkpoint-types/Cargo.toml': {'bytes': 331, 'git_blob': '957d104fd3bab32bfdd69c9dd54a67d025eea8bd', 'sha256': 'fb881e814d9837952b0e291edbbb3bcfa498b8281e139321c556420cf313df15'}, 'trillionnium/crates/trnm-control-plane/Cargo.toml': {'bytes': 333, 'git_blob': '4b41ec5aa5901ba9fb330e0e6990af5e5fbafa47', 'sha256': '680461e37dc91dfac8c9eff9a3e713922fc117f88e0291f0e7fdf4cc735a9adf'}, 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': {'bytes': 1475, 'git_blob': 'baa0c33724cd74ac86e7b3553f5ed57683d09753', 'sha256': '4fca192b152328f744bb7292ec53d5e6f37b9298d291e0d56b3c9d5c96fa5c8b'}, 'trillionnium/crates/trnm-data-availability/Cargo.toml': {'bytes': 1623, 'git_blob': 'd86f6f2e506630a68adbec1ea1026d7b107faaff', 'sha256': '3827a0f22f91d12c7c1b4143a1a4258e5a09c69f504c17108095685f65968c96'}, 'trillionnium/crates/trnm-escrow-vault/Cargo.toml': {'bytes': 347, 'git_blob': '6ff7598967a829c71b634264947e3871cd99c1bd', 'sha256': 'd7d15fe56bffccf5035e99702fbff36f19cde68adb978cddcb99cc81c909283e'}, 'trillionnium/crates/trnm-executor/Cargo.toml': {'bytes': 184, 'git_blob': '6ed0a58b6557204f2384bba131305d3634ef347e', 'sha256': '56b26002797bad62e4c078e10357a4cb529a209e80192490394161128a9824a3'}, 'trillionnium/crates/trnm-generation-prepare-boundary/Cargo.toml': {'bytes': 827, 'git_blob': '6b0255d298f64e4fe8c1a70461ec88cf629a2dd4', 'sha256': '980f113631642951d7ab0dfa0028ea7e8fbedd75de33179db382f881bc843e3b'}, 'trillionnium/crates/trnm-governance-guard/Cargo.toml': {'bytes': 351, 'git_blob': 'c2196efdc03ccc339c50c98017e3925d2ef3bf98', 'sha256': '0beb309f98afc7188026936d9c670be343acc969371cfa552eeb6f3444f1a7bf'}, 'trillionnium/crates/trnm-mempool/Cargo.toml': {'bytes': 290, 'git_blob': '5f8e00ae2c88d5cd971c7951fa3f6f3c963b1766', 'sha256': 'bb428dc88e25ec394b366b7adc2d9decd5238ab85890358d4ec31315111655d0'}, 'trillionnium/crates/trnm-mvcc-fee/Cargo.toml': {'bytes': 998, 'git_blob': '303c9cf5670099d7b544a4aa1a9507f9545f87ca', 'sha256': '7ff196fc05c1b008998108d4504b359b9ef7e5a43e537e8004eb7053adc8f27b'}, 'trillionnium/crates/trnm-oracle/Cargo.toml': {'bytes': 251, 'git_blob': '7c04204d59971846729f5dd6133e1fee708cb251', 'sha256': '550c843e163be4790c8e237a80a8d09f70e846206874e42c81dc7d75f4ca8004'}, 'trillionnium/crates/trnm-peer-lease/Cargo.toml': {'bytes': 2011, 'git_blob': '73687c9dbc823eb90062efb8b21d5c878bb97f7c', 'sha256': 'b7e5569c90986694983fcbdcd7ceb36b792f2111bdf277a07dacacd8ef85344f'}, 'trillionnium/crates/trnm-pon-node/Cargo.toml': {'bytes': 5038, 'git_blob': 'c263399fa239735622802270181077497a1607f8', 'sha256': '33a3241bc927e096a1437a5ef56e9d5d3ceadb24706861e10e53292f7fa49328'}, 'trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml': {'bytes': 376, 'git_blob': 'bfe283b816f3439a69c53020b1609bb2cb4fab6f', 'sha256': '3f84b7394847cc0d92b62371575b7602d921f43893413a0972c4e11f2f60babd'}, 'trillionnium/crates/trnm-protocol/Cargo.toml': {'bytes': 684, 'git_blob': 'ed83f028c9b961cf356d7a8fb96c8c916fe768a5', 'sha256': '8572aedaaa984786b22725108c5b376cc52664ccff24f0c493042c64acad3ccc'}, 'trillionnium/crates/trnm-release-bundle/Cargo.toml': {'bytes': 673, 'git_blob': '3bb6a071982b4c21be5a8a4481d0e46276f42a57', 'sha256': '5fde65e85f21d1325b1868004e63f115ec8f48e966495dab6e3fbf9f79205e5e'}, 'trillionnium/crates/trnm-research-protocol/Cargo.toml': {'bytes': 442, 'git_blob': '0cc1c71d4fee1bb88f5db32cf09ae9599109b2a9', 'sha256': '141e0e26e82b4f655698de913d7f5fbaddff49a1dfeca76f108e38f7b4b91f4b'}, 'trillionnium/crates/trnm-service-settlement/Cargo.toml': {'bytes': 1692, 'git_blob': 'cd0baf750f0f17ad02f33400911579ea8bedfc8d', 'sha256': 'd64fb69c78524143aef819b770755027c41b3bf0d63e4eefb80f7a15e46b6589'}, 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml': {'bytes': 686, 'git_blob': '6e8d020b0604138535d196a4a289a91a30301789', 'sha256': '04db258a376c4aaafc80e06489ec767f42a1535126ce0245922e1be7b64a67b8'}, 'trillionnium/crates/trnm-state-import/Cargo.toml': {'bytes': 408, 'git_blob': '4a30501a73aa419fd16e130f8b0c69e990fd631c', 'sha256': '202625d6c27e15d30eacdf73590ff84af2d3cbdb21ab387948e0bc649aff3c04'}, 'trillionnium/crates/trnm-task-kernel/Cargo.toml': {'bytes': 563, 'git_blob': '27b44911eaefd67ab18a8185b4237a6dd6e9325f', 'sha256': '91c4bbe354e2edb578951bdd4aab473fd777d4b88e46dade4e8ae9547e176738'}, 'trillionnium/crates/trnm-transport/Cargo.toml': {'bytes': 696, 'git_blob': 'e3c68378771a42cc61b4cb30b728b69ef4f7f8f4', 'sha256': '405c72add7e079e07ee09f563d6176bf76bde6407e609459858534d043d24b00'}, 'trillionnium/crates/trnm-types/Cargo.toml': {'bytes': 434, 'git_blob': 'bffdd75110f20bd0fb1f89eaabfe92af0e316066', 'sha256': '6d50da1b6f871cdcbab96ff60e07f80aad7cba09a307c176717097bc72b640e0'}, 'trillionnium/crates/trnm-types/src/interop_identity.rs': {'bytes': 191686, 'git_blob': '355a3ab285f6e77ca1c441f42cf98387c6a7941c', 'sha256': 'db9dad83b84525476871f07e148a3b770c9372e8f2c7cf7ee7f7f3846b65d80d'}, 'trillionnium/crates/trnm-types/src/interop_identity/error.rs': {'bytes': 7539, 'git_blob': 'd80bba053d5c7d3b7cdc9b1a5e05a88829d2d47b', 'sha256': '142cfdbeef3339353304b299e4d609213522415b8645b00b3e3bd8e6eb071c18'}, 'trillionnium/crates/trnm-types/src/interop_identity/hashing.rs': {'bytes': 2762, 'git_blob': 'd2fea3f6b6a514c455663c4809eae69f3b531280', 'sha256': 'de90fa6d5444493bbde4a5013436c9912bf7a023b1abb7fc4d588a035981510f'}, 'trillionnium/crates/trnm-types/src/interop_identity/identity.rs': {'bytes': 4614, 'git_blob': '819b72af296e6ce0fe514ebf89cfb81984bffeea', 'sha256': 'ed49366431a246740dddf8482cc9f7c72d2f19df3b05dbf423d64b4871e98c04'}, 'trillionnium/crates/trnm-types/src/interop_identity/identity/audit.rs': {'bytes': 1754, 'git_blob': 'c3936410516ff16d7c470c3f6c02a7750b0cec5f', 'sha256': '653f5c68e0d51f551473aba3990ab673cb977dc600b1f3d638b198015b137c28'}, 'trillionnium/crates/trnm-types/src/interop_identity/identity/capability.rs': {'bytes': 6876, 'git_blob': '5069dc5ef693357cd01bf67eb0ba21ad8a0a6bb3', 'sha256': 'f5b18ad7f433304daf6cee0524f032ec10d58c96ef256df15429c74891b8eddb'}, 'trillionnium/crates/trnm-types/src/interop_identity/identity/did_validation.rs': {'bytes': 4938, 'git_blob': 'f72ddbcd0b8767c30cc9cab720691df85eb19f63', 'sha256': 'd9cd4e6823f8ad289e02e414c5771b16a825113fa03e7b1ff73ceafe20d74b03'}, 'trillionnium/crates/trnm-types/src/interop_identity/normalize.rs': {'bytes': 2718, 'git_blob': '0fd3c44612298af7bf58d782a0a88f71e53f33b3', 'sha256': 'fd180288e5c247aa10736286b1b17f33f9c5e22f1367b599cbc4d3fb2f1ee5d6'}, 'trillionnium/crates/trnm-types/src/interop_identity/settlement.rs': {'bytes': 6399, 'git_blob': '1428c4d0f8366db6b528c82d91bb1fdad614b3df', 'sha256': 'dc1c4d75677607a25534831ae1d7d89ee59526f851d566c7be00f7cfc5d14bd1'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/mod.rs': {'bytes': 45, 'git_blob': '5ccd2c610ed430ac8347ccb059b46ba81fd2ee24', 'sha256': '7dd23e7ba58eb27ada79c4a60d8ca4be4ef1f16c559f4481fe456004969286ae'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry.rs': {'bytes': 301, 'git_blob': '6911f6338ae48a73f278f5d81ae6886727561155', 'sha256': 'ca38d2a6ab1370be6f00c07559a3988fe2f77d121487c7940f1a70d86828884e'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/audit.rs': {'bytes': 6528, 'git_blob': '1ced1629faf31e705f330116fca00f362c44102b', 'sha256': '3f27e5bdafabaf9372dd9456f028664a9578dbc835bbac88e8c863e245dbf765'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability.rs': {'bytes': 300, 'git_blob': 'ffeef1a2920b0d4e3496dfd188cd7afbbb7c677c', 'sha256': '2cf9d42e00a1e2762fd3224517aa4f0488b6815ae0a7b63d0c3b4ee21ba46ce9'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/activity_windows.rs': {'bytes': 1571, 'git_blob': '90b92fab3b0db09cf01171e5be74bd72dffab152', 'sha256': '27bbbbbbfdc8815499a37ff60d91720673e0d99c25650987efba0d0d5a85b98c'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/issuance.rs': {'bytes': 1575, 'git_blob': 'f28edca5a9cf470d513f0f375f48c44cdc90bbea', 'sha256': '9d68cad00ef645dab18c52b91885e0f0059668afa9d9c8b633edade79087ebd9'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/renewal.rs': {'bytes': 5650, 'git_blob': 'd34333188e40913aa3fcc17cc69fdb4c6195c8f2', 'sha256': '801eeb60f065f5eeff1625299571596544e8a13128e5fce7b83d2d217a4bfccf'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/renewal_error_paths.rs': {'bytes': 4394, 'git_blob': '768403d4bafde4e6309d81c47bfe1a93c56d5afe', 'sha256': '6571dd9266cfb50aa61d770418c101234a3c2488bfe32cdb60e5919c1da7c103'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/revocation.rs': {'bytes': 5486, 'git_blob': 'c5b762615831343c1dabba7ad0c335c02cde3397', 'sha256': 'bafe0ffacf1a3bfebb10397aef8830b22ab78d740719baaac219fe661ed64b8d'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/did.rs': {'bytes': 9648, 'git_blob': '529d823dd35125b6d1265b99cb489db7dfbcd1c5', 'sha256': 'e5528c6acf9610bb03165014b7d0e9a9acce6a3451e83422849fac0d10eba61d'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths.rs': {'bytes': 523, 'git_blob': '6756ff732ff1031b53a29dfe024f57b6c73582e2', 'sha256': '462d21721be07de66a0fe18db162970dca4ce5facccb0d3010333409ce1a233c'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/controller_mismatch.rs': {'bytes': 4500, 'git_blob': 'de08a295a7a24af25027af2c94a849bb711d9b14', 'sha256': 'd5b237562b6c6d521a08aca4f2ec12a313414503b16e20de58aae8941ecc5fd2'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/lifecycle_and_issue_inputs.rs': {'bytes': 7187, 'git_blob': '619689a1cf58180d1bc4a25b2dfc25c4865ec555', 'sha256': '40a986f4ab75d78793bc2cf03e1502c09911853d83f8bbcb1bb179ec0a38c8f2'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/missing_subject_and_unknown_token.rs': {'bytes': 3846, 'git_blob': 'f0030b060727fd572de2768e338bac42ed4c1dc9', 'sha256': '2c5aed83e848dab466ab426aff51ad92459adb0bc90b96a9e4608a45e31e8537'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/renew_actor_sanitation.rs': {'bytes': 8529, 'git_blob': 'd93eb6dce1b3a0c9269028ce0e8d1954464a4ba0', 'sha256': '97f8591533593300dfcead07e47e2939a1f6d24501436bdb0d2f9164364ca10a'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/revoke_actor_sanitation.rs': {'bytes': 6619, 'git_blob': '6a76a8eeccb65314ac356b8ef6af1ebec29b2f80', 'sha256': '04b4d0d0f4e6073efb234c8f77fdf75bd47c8d9eebb549edb45d735d3e41c4c3'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/verify_actor_sanitation.rs': {'bytes': 8800, 'git_blob': '8a61566a1ae2effb65dbe908c15924dfceb29968', 'sha256': '62fcb2737f1befdb8af6a3205fd8e18dfb010773d18706efe10df75fd404c783'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/registry_core.rs': {'bytes': 10571, 'git_blob': '936f77ccc17dbcd1edfd0b97adcb4ea1f5ee97bc', 'sha256': 'ecbd08c54b28303db1d6c9055db8e4321cf1f0c399aff8e00f9636d1e3483b1a'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify.rs': {'bytes': 231, 'git_blob': 'e5afdf2380751ec6d6bdb7229972e61ebd5ae7af', 'sha256': 'd9ec28b8e5f96cb22a5d687dcde14c26d2633c9edf5ec90c5f327c39de757891'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/controller.rs': {'bytes': 2999, 'git_blob': '463aaec1e704e3ec94029ff0b9d7dfbc45323959', 'sha256': 'b3cf0a3a2b0745126e4d5d7f8c6197510269943e372a5bfdc69629814f6d8c51'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/error_paths.rs': {'bytes': 5877, 'git_blob': 'd66821944a3bd65c3a779c58283603507eac1db2', 'sha256': 'b1255b15c05c49163809c0a151faab16051b9836b8da65c8bd40dac641c0ecde'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/happy_path.rs': {'bytes': 2597, 'git_blob': 'be9cfae14c57a281bc9d127040cb300a28809501', 'sha256': 'ea8aaeafe99382dad4673df3f78af46cf39f4b8150070b56e538f9b428a4ac09'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/proof_claim_binding.rs': {'bytes': 2132, 'git_blob': '49bd4997db5c1c9e43125b6dba6e5119111ece24', 'sha256': '42b145e46c05ffd33125d65ed5cad2e71dfd42e2c95c3f1f742957611d7cb34a'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement.rs': {'bytes': 70, 'git_blob': 'c46cc246a597e607aaffb4835611c403918a7325', 'sha256': '6a417085ff58fbd317109fdeb8b5f0f03679b823a1e6f2d84881c349408a205e'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/error_paths.rs': {'bytes': 2566, 'git_blob': 'd97a684194dd17c8558f6a7b0981e7100246be59', 'sha256': '813d6a25fac9e2afd460b939a41465b09b13406420ded52e7ed2994da9623fbc'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle.rs': {'bytes': 221, 'git_blob': '9b15269f6dd296dc3286bc596b8b1b8209610e5a', 'sha256': '18b49dd0bc562369dae41c6ab2fc21c84f586e8b074b58e2591603b404909176'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle/revert_reason_aliases.rs': {'bytes': 2621, 'git_blob': '3483aa747f6b6459b0f9f5918c792e5091b62104', 'sha256': 'fea9edd4b6ba2292ae0066f97b714d54a396465f94ea13781f115e5462d14e26'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle/terminal_conflicts.rs': {'bytes': 5765, 'git_blob': '6189f18296a45027caa25b4199ea97d4831f6bc2', 'sha256': 'abf23c37feaea6020e95448e8376e2a3bab7dffb650cfcfeefffb950485673a9'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle/terminal_reapply.rs': {'bytes': 3466, 'git_blob': 'a66a52e529cc9adeddd9466d7380a473536a0ca0', 'sha256': 'eb071c9b7bdac807143ed69179e0547747ee12e782b6391f2701ecb84c59e18b'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/route.rs': {'bytes': 12697, 'git_blob': 'e0e4de25f76b8c48ccc33213931d5eee1d1fe0dc', 'sha256': '4a0f911d1a4af6d682d38f6e0a23d12a29c4840ff05823dceee86d71507ddad3'}, 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/status.rs': {'bytes': 7780, 'git_blob': '43e70a11dd927c3edbd2e3f44e5fba7b6383e59e', 'sha256': '499beca6aa11baa102fee173d1b9dffc8cd36eb5ebca2b158bd7914927054906'}, 'trillionnium/crates/trnm-types/src/lib.rs': {'bytes': 71974, 'git_blob': '4cab95896e3851222a81f02afab2c8bfbbfe0ddd', 'sha256': '02a267a189cec97bf421c2841368281d0491a246fccfb4df2c083c4edb7e7cc6'}, 'trillionnium/crates/trnm-types/src/market_reputation.rs': {'bytes': 3858, 'git_blob': '5579dde5b81e177d597df8d3d78dcc332539a091', 'sha256': 'e27ce377793f6230d97fed3cc05a1337fd19cff64aca5859bea5be0f8c269b0a'}, 'trillionnium/crates/trnm-types/src/market_reputation_selected.rs': {'bytes': 3087, 'git_blob': 'c72f8fd7c0ef99f82fdb435e0d816c639308c955', 'sha256': '7a7b89fdf41a79e3d6ed8fbe4b0f5ff366267d1d85a2815fe81c084e9ef87d2e'}, 'trillionnium/crates/trnm-types/src/relay.rs': {'bytes': 56420, 'git_blob': 'e090f7807a8f039fecc05fa98446a20263b830ab', 'sha256': '05f2445b550f19f564efabe5710d428a382d93b4256772b661885e28da1c1979'}, 'trillionnium/crates/trnm-types/src/relay/auth_envelope.rs': {'bytes': 3710, 'git_blob': 'c0dd1bbb152acf7a3f2958d976c08fed0c9fd3b8', 'sha256': 'c67c1ad0cb77fbd71b59aa40acb593ab5abffb138a8992ff211a8388132d281d'}, 'trillionnium/crates/trnm-types/src/relay/records.rs': {'bytes': 695, 'git_blob': 'd5cdab18edcf3e88862cf245baa1e570020ccc71', 'sha256': 'ec7a92c3c19b72c78d7fa84457e2f3e04543ce3849670a1d66f53f4d1ff20ec0'}, 'trillionnium/crates/trnm-types/src/relay/verifier.rs': {'bytes': 9373, 'git_blob': '01e1c9f39044d2e43eb9505f7e59da0dffe1aafa', 'sha256': '4528d2e108d16bb395b1be9ea08da1ca49cce8a9f5c28036593a889a594cadc6'}, 'trillionnium/crates/trnm-types/src/request_status/mod.rs': {'bytes': 5459, 'git_blob': '2c2a8700b279b59c7b0bf30364aa78c99311d018', 'sha256': '6a7c533ac80bc312768d05985f57b5f55fed1c909f6c0f051006da0e8a8a2695'}, 'trillionnium/crates/trnm-types/src/request_status/models.rs': {'bytes': 859, 'git_blob': 'c1cb7e8e87bc0444fc0d34f5aa8fef90865b294b', 'sha256': 'b6edaa492be5f74533955f11ba02d67ca1f3fbca2da7e92de5ede7e9fe845312'}, 'trillionnium/crates/trnm-types/src/request_status/parsing.rs': {'bytes': 3152, 'git_blob': '104240f0a5bbfb1d915ff368abd124cd6420035b', 'sha256': 'c10c87fb6b5ee5409017bad70fad63ea08a820a0738874ba986359847fe916d2'}, 'trillionnium/crates/trnm-types/src/request_status/selected.rs': {'bytes': 9665, 'git_blob': 'e26dc4316f4ffad589cc4ce5c034dfe8de937c67', 'sha256': '9ba4924f59c5bf0f7e2321c8a3e0d06afeb1004bce41408b34a6961b295c36a0'}, 'trillionnium/crates/trnm-types/src/request_status/transitions.rs': {'bytes': 1356, 'git_blob': 'f9d04aa4d651e2c59ef80012a9dba6315e4b6214', 'sha256': '48067606ba9612669f198b20541d82ce312bb99f34b866d3fd4d69ed22d1aa7f'}, 'trillionnium/crates/trnm-types/src/transcript/mod.rs': {'bytes': 6478, 'git_blob': 'c180596a888f8705876354dc317f656d50999c7c', 'sha256': '148f9b49806364b04ca14002595356ffd0756883730893e5ceaab73c569b2ea6'}, 'trillionnium/crates/trnm-types/src/transcript/normalization.rs': {'bytes': 2141, 'git_blob': '07da3166b2b244b81e8272fdcb69b0e8ef9ec971', 'sha256': '796f7c2fe656bb9912d25eb3d6f0b61b89ed10a428a315c60aeee8c452c35bd3'}, 'trillionnium/crates/trnm-types/src/transcript/records.rs': {'bytes': 2424, 'git_blob': 'ec7efff288eb1515a704ee39b18486b2b9de8462', 'sha256': 'bfac6fff2efbee48450234aa61be9c725332f5cea1a8c34515787ebc75870376'}, 'trillionnium/crates/trnm-types/src/transcript/verification.rs': {'bytes': 1437, 'git_blob': '7b25ae36192a3fcea7dab15b71b49c3ac91a75bf', 'sha256': '7335373a5d2cc7edac0da2f1e68e32deb214b70334b6ed349ccd9825234a2b99'}, 'trillionnium/crates/trnm-types/src/transfer.rs': {'bytes': 9102, 'git_blob': '21b5107f4e1ed1cded4ce67cb6e692acba4edaf6', 'sha256': '05ab34afcfa625248315ddd23bf46a147f7c111d338bc6a11be8885b9584d083'}, 'trillionnium/crates/trnm-verification-profiles/Cargo.toml': {'bytes': 336, 'git_blob': '40c52b49b2bb599e5e4d3fc77281b98b8f0ea24b', 'sha256': 'a834c59008c5f2ff6c131cba6ed73d7c7ef61ead7ad9eeb154eedae31dc21155'}, 'trillionnium/crates/trnm-w1-tile-bridge/Cargo.toml': {'bytes': 298, 'git_blob': 'f21ee07d02dc123c95570e3785deff2318f0164e', 'sha256': 'a3942387f7cb4271a23fb96861cde1502c653143026c43221c7bdc64b8ab85e2'}, 'trillionnium/crates/trnm-worker-agent/Cargo.toml': {'bytes': 1990, 'git_blob': '3c9e7244253f6ca43b3bb6258590524fe2a159a2', 'sha256': 'a88551aa23d5cc11ee0f66c1c63940beae4e9f46a5e74406afc4bbdc53f6e154'}, 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml': {'bytes': 528, 'git_blob': '8235819927859055b3b6a666de046f66d675fdbd', 'sha256': '46e53b468c336b09e63c73dc29a41f676b6d953311d7b3c72b06447af31467f7'}}
MEMBERS=('aarch64-compile-public.json', 'aarch64.ll', 'aarch64.o', 'aarch64/original-output.txt', 'aarch64/scalar-boundary-pairs.output.bin', 'aarch64/valid-pairs.output.bin', 'actual-cross-target-result.json', 'composed.hepta', 'full-composed-byte-probe-refusal.json', 'original-input.txt', 'original-source-identities.json', 'replay.rs', 'request_status.hepta', 'rust_request_status_reference.rs', 'scalar-boundary-pairs.bin', 'scalar-fragment.hepta', 'source-composition.json', 'stock-direct-public-receipt.json', 'stock-direct.o', 'stock-direct/scalar-boundary-pairs.output.bin', 'stock-direct/valid-pairs.output.bin', 'valid-pairs.bin', 'x86_64-compile-public.json', 'x86_64.ll', 'x86_64.o', 'x86_64/original-output.txt', 'x86_64/scalar-boundary-pairs.output.bin', 'x86_64/valid-pairs.output.bin')

COMPONENTS_HISTORY_PIN = {"bytes":1100655,"git_blob":"c90fc158da92ac97bf57b749a66a949882e62005","sha256":"94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"}
COMPONENTS_CURRENT_VERSIONS = (
    ({"bytes":1101333,"git_blob":"297d7f953eb4ff4b94708d32f4a1b5f16a652eec","sha256":"ddd5d3e0dcaaa4743c1dec364e146ca36011694e1d85fef43af0d59e0599ff4e"}, {"platform/oracle_id_callable_v1/entry.hepta":[{"functions":["or_char_size","or_character","or_error_str","or_id","or_normalize","or_space","or_trim_end","or_trim_start"],"source":"src/oracle/values.hepta"},{"functions":["cp_copy","cp_equal","cp_get","cp_put","cp_wout"],"source":"src/control_plane/core.hepta"},{"functions":["value_utf8"],"source":"src/codec/json_primitives.hepta"}]}),
    ({"bytes":1101573,"git_blob":"4fe454773746513a42fec7cebc1a6113b29d206e","sha256":"817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"}, {"platform/confirmation_query_v1/query.hepta":[],"platform/oracle_deviation_callable_v1/entry.hepta":[],"platform/oracle_id_callable_v1/entry.hepta":[{"functions":["or_char_size","or_character","or_error_str","or_id","or_normalize","or_space","or_trim_end","or_trim_start"],"source":"src/oracle/values.hepta"},{"functions":["cp_copy","cp_equal","cp_get","cp_put","cp_wout"],"source":"src/control_plane/core.hepta"},{"functions":["value_utf8"],"source":"src/codec/json_primitives.hepta"}],"platform/oracle_policy_callable_v1/entry.hepta":[],"platform/oracle_snapshot_guards_callable_v1/entry.hepta":[]}),
)

def need(ok, reason):
    if not ok: raise ValueError(reason)

def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def strict_json(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            need(k not in result,"duplicate JSON key");result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs)

def regular(root,rel,limit=4<<20):
    p=pathlib.PurePosixPath(rel);need(not p.is_absolute() and p.as_posix()==rel and all(x not in (".","..","") for x in p.parts),"source path")
    q=root
    for part in p.parts:q=q/part;need(not q.is_symlink(),"source symlink")
    m=q.stat();need(stat.S_ISREG(m.st_mode) and m.st_nlink==1 and 0<m.st_size<=limit,"source extent/type")
    b=q.read_bytes();need(len(b)==m.st_size,"source read changed");return b

def git(root,*args,raw=False):
    x=subprocess.check_output(["git","--no-replace-objects",*args],cwd=root,timeout=45,env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
    return x if raw else x.decode().strip()

def checked_registry_history(raw):
    """Project two exact reviewed registry versions onto the unchanged archive."""
    need(SOURCE_PINS["hia/components.json"] == COMPONENTS_HISTORY_PIN,
         "historical components pin changed")
    manifest = strict_json(raw)
    need(isinstance(manifest, dict) and set(manifest) == {"schema", "includes"}
         and manifest["schema"] == "trnm.hia.component-includes.v1"
         and isinstance(manifest["includes"], dict), "components registry schema")
    observed = ident(raw) | {"git_blob": blob(raw)}
    if observed == COMPONENTS_HISTORY_PIN:
        need(len(manifest["includes"]) == 767, "historical components roster")
        return raw
    versions = [additions for pin, additions in COMPONENTS_CURRENT_VERSIONS if observed == pin]
    need(len(versions) == 1, "current components whole-file pin")
    additions = versions[0]
    need(len(manifest["includes"]) == 767 + len(additions), "current components roster")
    for name, rows in additions.items():
        need(name in manifest["includes"] and manifest["includes"][name] == rows,
             "reviewed component registration differs")
        del manifest["includes"][name]
    # The historical registry contains deliberately preserved unsorted entries.
    historical = (json.dumps(manifest, indent=2) + "\n").encode()
    need(ident(historical) | {"git_blob": blob(historical)} == COMPONENTS_HISTORY_PIN,
         "historical components projection differs")
    return historical

def checked_composition_input(root, path, raw):
    if path.relative_to(root).as_posix() != "hia/components.json":
        return raw
    need(raw == regular(root, "hia/components.json"), "current registry capture changed")
    need(git(root, "rev-parse", "HEAD:hia/components.json") == blob(raw),
         "current registry Git blob")
    return checked_registry_history(raw)


def verify_source(root,head):
    need(re.fullmatch("[0-9a-f]{40}",head) is not None and git(root,"rev-parse","HEAD")==head,"current head")
    need(git(root,"rev-parse",SOURCE_PARENT+"^{tree}")==SOURCE_TREE,"historical public source tree")
    for rel,r in SOURCE_PINS.items():
        current=regular(root,rel)
        b=checked_registry_history(current) if rel=="hia/components.json" else current
        need(ident(b)|{"git_blob":blob(b)}==r,"exact source identity")
        for revision in (head,SOURCE_PARENT):
            expected=blob(current) if revision==head else r["git_blob"]
            need(git(root,"rev-parse",revision+":"+rel)==expected,"source Git blob")
    for rel in (EVIDENCE+"/observation.json",EVIDENCE+"/artifacts.tar.xz"):
        b=regular(root,rel);need(git(root,"rev-parse",head+":"+rel)==blob(b),"artifact Git blob")

def elf_machine(raw, expected_type, machine):
    need(len(raw)>=64 and raw[:7]==b"\x7fELF\x02\x01\x01","ELF LP64 little endian")
    kind,arch=struct.unpack_from("<HH",raw,16)
    need(kind==expected_type if isinstance(expected_type,int) else kind in expected_type,"ELF object kind")
    need(arch==machine,"ELF machine")

def hosted_binding(root,head,env=os.environ):
    need(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_REPOSITORY")==REPO and env.get("GITHUB_REF")==BRANCH and env.get("GITHUB_SHA")==head,"hosted event binding")
    need(env.get("RUNNER_OS")=="Linux" and env.get("RUNNER_ARCH")=="ARM64" and platform.system()=="Linux" and platform.machine()=="aarch64","physical ARM64 runner")
    eventpath=pathlib.Path(env["GITHUB_EVENT_PATH"]);event=strict_json(eventpath.read_bytes())
    need(event["ref"]==BRANCH and event["after"]==head and event["repository"]["full_name"]==REPO and event.get("forced") is False,"exact push tuple")
    need(git(root,"rev-parse","HEAD")==head and not git(root,"status","--porcelain","--untracked-files=no"),"exact clean hosted head")


def verify_original_source(old,strict=False):
    need(git(old,"rev-parse","HEAD")==SOURCE_PARENT and git(old,"rev-parse","HEAD^{tree}")==SOURCE_TREE,"historical exact workspace")
    if strict:need(not git(old,"status","--porcelain","--untracked-files=no"),"historical tracked drift")
    need(len(ORIGINAL_PINS)==91,"historical source roster")
    for rel,row in ORIGINAL_PINS.items():
        b=regular(old,rel,16<<20)
        need(ident(b)|{"git_blob":blob(b)}==row,"historical original source identity")
        need(git(old,"rev-parse","HEAD:"+rel)==row["git_blob"],"historical source Git object")
    need(ident(regular(old,"trillionnium/Cargo.lock"))["sha256"]==LOCK_SHA,"historical patched lock")

def verify_archive(observation,archive):
    need(ident(observation)=={"bytes":47138,"sha256":OBS_SHA},"observation identity")
    need(ident(archive)=={"bytes":38908,"sha256":ARC_SHA},"archive identity")
    obs=strict_json(observation)
    need(obs["source_parent"]==SOURCE_PARENT and obs["source_tree"]==SOURCE_TREE and obs["hepta"]["revision"]==HEPTA_PIN and obs["hepta"]["tree"]==HEPTA_TREE,"source/compiler binding")
    need(obs["actual_original_public_source_identities"]==ORIGINAL_PINS,"exact original source roster")
    need(obs["full_request_status_byte_abi_qualified"] is False and obs["physical_arm64_qualified"] is False and obs["ordinary_selected_consumer_aarch64_qualified"] is False and obs["production_activation"] is False,"historical scope")
    roster=obs["archive_members"];need(set(roster)==set(MEMBERS),"archive member roster")
    need(obs["public_artifact_archive"]==ident(archive),"archive binding")
    members={}
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as tar:
        for i,entry in enumerate(tar):
            need(i<len(MEMBERS) and entry.name in MEMBERS and entry.name not in members and entry.isreg() and not entry.issym() and not entry.islnk(),"archive member kind/name")
            need(entry.size==roster[entry.name]["bytes"] and entry.size<=4<<20,"archive member extent")
            raw=tar.extractfile(entry).read(entry.size+1);need(ident(raw)==roster[entry.name],"archive member identity")
            members[entry.name]=raw
    need(set(members)==set(MEMBERS),"archive completeness")
    need(strict_json(members["original-source-identities.json"])==ORIGINAL_PINS,"archived original source roster")
    need(ident(members["aarch64.o"])["sha256"]==OBJECT_SHA,"exact AArch64 object")
    receipt=strict_json(members["aarch64-compile-public.json"])
    need(receipt==obs["actual_compilation"]["aarch64"] and receipt["target"]=="aarch64-unknown-linux-gnu" and receipt["core_sha256"]==CORE_SHA
         and receipt["artifact_sha256"]==OBJECT_SHA and set(receipt["exports"])==set(SCALARS) and not receipt["claims"]["native_execution_qualified"],"exact archived scalar compiler receipt")
    elf_machine(members["aarch64.o"],1,183)
    refused=strict_json(members["full-composed-byte-probe-refusal.json"])
    need(set(refused["composed_scalar_entrypoints"])==MIXED and refused["stock_guard_unchanged"] is True and refused["full_request_status_byte_abi_qualified"] is False,"intrinsic mixed byte hold")
    need(set(refused["actual_refusals"])=={"x86_64-unknown-linux-gnu","aarch64-unknown-linux-gnu"} and all(r["result"]=="REFUSED" and r["error"]=="E_HIA_LLVM_BYTE_PROBE: probe cannot extend a scalar or nominal export contract" for r in refused["actual_refusals"].values()),"historical mixed refusal")
    return obs,members

def verify_composition(root,hepta,members):
    need(git(hepta,"rev-parse","HEAD")==HEPTA_PIN and git(hepta,"rev-parse","HEAD^{tree}")==HEPTA_TREE and not git(hepta,"status","--porcelain","--untracked-files=no"),"locked Hepta tree")
    sys.path[:0]=[str(root),str(hepta)]
    from hia.tools.toolchain import compose_source
    from hepta.hia_agent_assembly import assemble_program
    import hia.tools.toolchain as tc
    import hepta as hepta_module
    need(pathlib.Path(tc.__file__).resolve()==root/"hia/tools/toolchain.py" and pathlib.Path(hepta_module.__file__).resolve().parent==hepta/"hepta","locked Python source")
    composed,rows=compose_source(root/"hia/src/types/request_status.hepta")
    src=regular(root,"hia/src/types/request_status.hepta")
    need(src==members["request_status.hepta"] and composed==members["composed.hepta"],"exact original full component")
    source_pins=strict_json(members["source-composition.json"])
    for f,b in rows:need(ident(checked_composition_input(root,f,b))==source_pins[f.relative_to(root/"hia").as_posix()],"exact composition input")
    full=assemble_program(composed)
    need(set(full.scalar_entrypoints)==MIXED and full.structured_bytes is None,"intrinsic mixed export hold")
    parts=[]
    for name in SCALARS:
        [part]=re.findall(rb"(?ms)^fn "+name.encode()+rb"\(.*?^end\n",src);parts.append(part)
    fragment=src.splitlines(keepends=True)[0]+b"".join(parts)
    need(fragment==members["scalar-fragment.hepta"],"exact unmodified scalar declarations")
    core=assemble_program(fragment)
    need(core.sha256==CORE_SHA and set(core.scalar_entrypoints)==set(SCALARS) and core.structured_bytes is None,"verified scalar-only fragment")

def verify_values(original,valid,boundary,members):
    need(original==members["x86_64/original-output.txt"]==members["aarch64/original-output.txt"],"actual original public record parity")
    need(valid==members["x86_64/valid-pairs.output.bin"]==members["aarch64/valid-pairs.output.bin"]==members["stock-direct/valid-pairs.output.bin"],"actual scalar valid pairs")
    need(boundary==members["x86_64/scalar-boundary-pairs.output.bin"]==members["aarch64/scalar-boundary-pairs.output.bin"]==members["stock-direct/scalar-boundary-pairs.output.bin"],"actual scalar boundary pairs")
    pairs=list(struct.iter_unpack("<2Q",members["valid-pairs.bin"]));records=[bytes.fromhex(x.decode()) for x in original.splitlines()]
    need(len(pairs)==len(records)==49 and set(pairs)=={(a,b) for a in range(7) for b in range(7)},"original pair roster")
    terminal={};can={}
    for (a,b),r in zip(pairs,records,strict=True):
        need(r[:8]==b"RQSR0001","original record tag")
        kind,origin,dest,flags,*_=struct.unpack("<7Q",r[8:64]);need((a,b)==(origin,dest) and flags<=7,"original record fields")
        ta,tb,c=flags&1,(flags>>2)&1,(flags>>1)&1
        need(kind==(0 if c else 2) and terminal.get(a,ta)==ta and terminal.get(b,tb)==tb,"original public flag relation")
        terminal[a]=ta;terminal[b]=tb;can[(a,b)]=c
    need(sum(can.values())==14 and len(terminal)==7,"original state denominator")
    def row(a,b):
        x,y,c=terminal.get(a,0),terminal.get(b,0),can.get((a,b),0)
        return struct.pack("<4Q",x,y,c,x|(c<<1)|(y<<2))
    need(valid==b"".join(row(a,b) for a,b in pairs),"original public scalar output")
    domain=list(struct.iter_unpack("<2Q",members["scalar-boundary-pairs.bin"]))
    need(len(domain)==69696 and len(set(domain))==69696,"scalar boundary denominator")
    need(boundary==b"".join(row(a,b) for a,b in domain),"scalar-domain guard output")
    return {"original_public_states":7,"original_public_pairs":49,"original_allowed_pairs":14,"scalar_boundary_pairs":69696,"invalid_domain_controls_not_original_enum":69647}

def verify_locked_original_build_graph(events,old,target):
    need(events[-1]=={"reason":"build-finished","success":True},"actual Cargo terminal")
    [rlib_event]=[r for r in events if r.get("reason")=="compiler-artifact" and r["target"]["name"]=="trnm_types" and "lib" in r["target"]["kind"]]
    need(not rlib_event["fresh"] and pathlib.Path(rlib_event["manifest_path"])==old/"trillionnium/crates/trnm-types/Cargo.toml" and rlib_event["features"]==["default"],"actual original Rust default graph")
    [rlib]=[pathlib.Path(x) for x in rlib_event["filenames"] if x.endswith(".rlib")]
    need(rlib.is_relative_to(target) and rlib.is_file(),"actual external RLIB")
    [serde]=[r for r in events if r.get("reason")=="compiler-artifact" and r["target"]["name"]=="serde" and "lib" in r["target"]["kind"]]
    need(serde["package_id"].endswith("#serde@1.0.229") and serde["features"]==["default","derive","serde_derive","std"] and not serde["fresh"],"actual exact original Serde graph")
    need(not any(r.get("reason")=="compiler-artifact" and r["target"]["name"]=="serde_json" for r in events),"unreviewed serde_json crate in actual original default graph")
    return rlib

def execute_native(old,members,work):
    rust=subprocess.check_output(["rustc","-Vv"],text=True,timeout=15)
    need(rust.startswith("rustc 1.95.0 ") and "host: aarch64-unknown-linux-gnu" in rust and ("commit-hash: "+PINNED_RUSTC_COMMIT) in rust,"native pinned Rust")
    need(subprocess.check_output(["cargo","--version"],text=True,timeout=15).startswith("cargo 1.95.0 "),"native pinned Cargo")
    need(not any(k.startswith("TRNM_") and k.endswith("_PROFILE") for k in os.environ),"unexpected selected profile")
    need(not any(k in os.environ for k in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","CARGO_BUILD_TARGET","CARGO_TARGET_DIR")),"unexpected Cargo profile override")
    target=work/"target";env={**os.environ,"CARGO_NET_OFFLINE":"true","CARGO_BUILD_JOBS":"2","CARGO_INCREMENTAL":"0","CARGO_PROFILE_DEV_DEBUG":"0"}
    common=["--locked","--offline","--manifest-path",str(old/"trillionnium/Cargo.toml"),"-p","trnm-types","--target-dir",str(target)]
    build=subprocess.run(["cargo","build",*common,"--message-format=json"],env=env,capture_output=True,timeout=420)
    need(build.returncode==0,"actual locked original Cargo build")
    events=[strict_json(line) for line in build.stdout.splitlines()]
    rlib=verify_locked_original_build_graph(events,old,target)
    tests=subprocess.run(["cargo","test",*common,"--lib","request_status::tests::","--","--test-threads=1"],env=env,capture_output=True,timeout=240)
    need(tests.returncode==0 and b"7 passed; 0 failed; 0 ignored" in tests.stdout,"seven original RequestStatus tests")
    adapter=old/"hia/tests/rust_request_status_reference.rs"
    need(adapter.read_bytes()==members["rust_request_status_reference.rs"],"exact original adapter")
    for name in ("replay.rs","aarch64.o"):
        with (work/name).open("xb") as f:f.write(members[name])
    for role,src,extra in (("original",adapter,["--extern","trnm_types="+str(rlib),"-L","dependency="+str(target/"debug/deps")]),("scalar",work/"replay.rs",["-C","link-arg="+str(work/"aarch64.o")])):
        exe=work/role
        b=subprocess.run(["rustc","--edition=2021","-O","-D","warnings",*extra,str(src),"-o",str(exe)],env=env,capture_output=True,timeout=120)
        need(b.returncode==0 and not b.stdout and not b.stderr,"native exact Rust linkage")
        elf_machine(exe.read_bytes(),(2,3),183)
    outputs=[]
    for role,name in (("original","original-input.txt"),("scalar","valid-pairs.bin"),("scalar","scalar-boundary-pairs.bin")):
        r=subprocess.run([str(work/role)],input=members[name],env=env,capture_output=True,timeout=60)
        need(r.returncode==0 and not r.stderr,"native scalar driver result");outputs.append(r.stdout)
    result=verify_values(*outputs,members)
    result.update({"original_rust_tests":7,"workspace_lock_serde_json_version":"1.0.157","actual_original_serde_version":"1.0.229","actual_original_serde_json_linked":False,"actual_original_cargo_json":ident(build.stdout),"actual_original_rust_test_stdout":ident(tests.stdout),"original_executable":ident((work/"original").read_bytes()),"scalar_executable":ident((work/"scalar").read_bytes()),"original_records":ident(outputs[0]),"valid_records":ident(outputs[1]),"boundary_records":ident(outputs[2])})
    return result

def main():
    a=argparse.ArgumentParser();a.add_argument("--mode",choices=("hosted-arm64","local-audit"),required=True);a.add_argument("--head",required=True);a.add_argument("--hepta",type=pathlib.Path,required=True);a.add_argument("--historical-root",type=pathlib.Path,required=True);a.add_argument("--output",type=pathlib.Path,required=True);args=a.parse_args()
    output=args.output.absolute();old=args.historical_root.resolve(strict=True);need(not output.exists() and not output.is_relative_to(ROOT) and not output.is_relative_to(old) and output.parent.is_dir(),"fresh external result")
    stage="source"
    try:
        verify_source(ROOT,args.head);verify_original_source(old,strict=args.mode=="hosted-arm64")
        stage="archive";obs,members=verify_archive(regular(ROOT,EVIDENCE+"/observation.json"),regular(ROOT,EVIDENCE+"/artifacts.tar.xz"))
        stage="composition";verify_composition(ROOT,args.hepta.resolve(strict=True),members)
        stage="archived_value_controls";verify_values(members["aarch64/original-output.txt"],members["aarch64/valid-pairs.output.bin"],members["aarch64/scalar-boundary-pairs.output.bin"],members)
        result={"schema":"TRNM-REQUEST-STATUS-SCALAR-HOSTED-ARM64-OBSERVATION-v1","head":args.head,"historical_original_head":SOURCE_PARENT,"artifact_sha256":OBJECT_SHA,"scope":"finite scalar fragment only","full_mixed_byte_f0_qualified":False,"hosted_physical_arm64_qualified":False,"native_compiler_reemitted":False,"production_activation":False,"whole_chain_qualified":False}
        if args.mode=="hosted-arm64":
            stage="host";hosted_binding(ROOT,args.head)
            stage="execution"
            with tempfile.TemporaryDirectory(prefix="request-status-arm64-") as t:result["actual"]=execute_native(old,members,pathlib.Path(t))
            stage="final_identity";hosted_binding(ROOT,args.head);verify_source(ROOT,args.head);verify_original_source(old,strict=True)
            result.update(status="PASS_NATIVE_ARM64_FINITE_REQUEST_STATUS_SCALARS",hosted_physical_arm64_qualified=True)
        else:result["status"]="PASS_LOCAL_SOURCE_ARCHIVE_AUDIT_NO_NATIVE_EXECUTION"
    except Exception:
        result={"schema":"TRNM-REQUEST-STATUS-SCALAR-HOSTED-ARM64-OBSERVATION-v1","status":"FAIL_CLOSED","stage":stage,"full_mixed_byte_f0_qualified":False,"hosted_physical_arm64_qualified":False,"production_activation":False,"whole_chain_qualified":False}
        with output.open("x") as f:f.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
        raise SystemExit(1)
    with output.open("x") as f:f.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result["status"])

if __name__=="__main__":main()
