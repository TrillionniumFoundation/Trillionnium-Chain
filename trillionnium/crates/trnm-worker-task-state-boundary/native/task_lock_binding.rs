// Generated from the actually qualified static owner; do not edit.
// No JSON parser or new Cargo dependency is needed by the build.
#[rustfmt::skip]
pub const SCHEMA: &str = "trnm.worker-task-lock-static-binding.v1";
#[rustfmt::skip]
pub const TARGET: &str = "x86_64-unknown-linux-gnu";
#[rustfmt::skip]
pub const TOOLCHAIN_REVISION: &str = "f33d8da316de8fdf27b504371f1a5310997ff548";
#[rustfmt::skip]
pub const COMPILER_SHA256: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
#[rustfmt::skip]
pub const MANIFEST_SHA256: &str = "3ac34399fd6e60bb755c30e2739801784964cd9aa7061f467b9cc87ba862503e";
#[rustfmt::skip]
pub const ARCHIVE_SHA256: &str = "8a2e8a394f8a26fe9929775785bfe1be6382434aeaa879855a54f6275fe945ce";
#[rustfmt::skip]
pub const SCRIPT_PATH: &str = "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_sections.ld";
#[rustfmt::skip]
pub const SCRIPT_SHA256: &str = "f9ef7382ccca8a3e6235bc20d7ae21dff7c0da40f49b193722c5a8590cd74fd1";
pub const ARCHIVE_BYTES: usize = 51506;
pub const SCRIPT_BYTES: usize = 445;
#[rustfmt::skip]
pub const EXPORTS: &[&str] = &[
    "trnm_worker_task_lock_acquire_v1",
    "trnm_worker_task_lock_release_v1",
    "trnm_worker_task_lock_snapshot_v1",
];
#[rustfmt::skip]
pub const RUNTIME_IMPORTS: &[&str] = &[
];
#[rustfmt::skip]
pub const SOURCES: &[(&str, usize, &str)] = &[
    ("PROJECT_BOUNDARY.json", 2002, "3ba7894e49ab212718bcf4876affc0db931fa33a0d38d8ba0529c6b164a26ae9"),
    ("PROJECT_ID", 19, "67555b51a147a066d333e4290feac768b851affb9ba970973f1555061b8fc9c9"),
    ("config/portability-inventory-v1.json", 31818, "1240fec3f3f04c71e53f49b867bc9d091ff57ea30dfbb6c3411126a7746f73a9"),
    ("hia/components.json", 1087049, "afff99ffb322b836fd00d924f8aa6c528cc682f23440d7269472eb482321b6b1"),
    ("hia/platform/bench/main_build.py", 20825, "41face7f054b9eeb3b1180b05f50d404cb7a97fe59a41f5eeaa59b997efb78f3"),
    ("hia/platform/build.py", 11808, "b99abc5b06230d186b45dab86af4124246515de4a294531c69d83747e8a05129"),
    ("hia/platform/elf_object_storage.md", 2506, "c8ac4cc4de4ed9a344400e53d171748dd9985b056decd9659b2c873959890649"),
    ("hia/platform/elf_object_storage.py", 6237, "7733dd43eb625a37b2d2f8d690637833f2808daf21a83bd9fcd746ccdf05b82f"),
    ("hia/platform/qualification_preflight.py", 1904, "5e870ef20c2feb0eeb2408398172e6089b2143a9b5d1163326fea76e70d21c2a"),
    ("hia/platform/worker_clock/preflight.py", 13548, "92156cfe1ed70f683c946933a04c29e0fbd3a4c3aeda7446a98bef44c32e0b79"),
    ("hia/platform/worker_clock/workspace-roster-v1.json", 4073, "02474d29d6d99fc66f632689fab061151b3b4a8e5c3c0899b42631225d18f809"),
    ("hia/platform/worker_journal_append/contract.py", 4331, "f45746fe15b49430a6e70fdcb8c6e87b2d18ca0364d1ee4d565c6db2c7a8cd24"),
    ("hia/platform/worker_journal_file/README.md", 10978, "1bd9041dd005c958fb62c5f9f697b893cdbb0c72d9e33ae40a689996dc6c1dc0"),
    ("hia/platform/worker_journal_file/abi.json", 1572, "d511d5dc3f742b8678c3843ddcced5960e9e7c8950418eae9fd7cc3e0eaa225e"),
    ("hia/platform/worker_journal_file/adapter_linux_x64.S", 18919, "7b65ae06fadb65c3653951577fa72d39211c0e791155c751eadb93b79b1c59a3"),
    ("hia/platform/worker_journal_file/authoring/generate_emitter.py", 4212, "309ab5729de83ec6eb325505d811505748886dd8e606ce20ba76c9030c34369a"),
    ("hia/platform/worker_journal_file/build.py", 14119, "c5615c0e03854ed078c473cb5dde75c6c5f74a9ba0983d0bfdd2dd2ae38c8645"),
    ("hia/platform/worker_journal_file/contract.py", 3345, "b3c9a3dd9da8145c1cdd2201a091ff3f39799ec1bdff15a26f7709c9777576bf"),
    ("hia/platform/worker_journal_file/emitter.hepta", 114455, "4cc9f95cc3967583d204d7fc110c943b268c5fc94a81421d3efbe8fbdae50a81"),
    ("hia/platform/worker_journal_file/observe.py", 27004, "9096bd096c5cc23f3b8728babd456944755cdfa72a3a1460309c3bb662376406"),
    ("hia/platform/worker_journal_file/original.py", 8583, "f1fb76999fcd20fa294fd4b5cf12e3efc46e00a4471faade6c00d7c2ba446f5f"),
    ("hia/platform/worker_journal_file/worker_journal_file.h", 3391, "1e2710c9e1957194ea689964ca2f8d6fa966dc2ba3d9668688692122e2390a94"),
    ("hia/platform/worker_journal_lock/README.md", 8184, "6c91d1d90c6f2c95ea69fe9b84b044c2c16407019d4396e3e2fb7c8e37ddd05c"),
    ("hia/platform/worker_journal_lock/abi.json", 961, "f033a2be50f57c4e25f566c10ec0e9176b5d03e4481a26a3faf8ad168716fa9d"),
    ("hia/platform/worker_journal_lock/adapter_linux_x64.S", 14385, "42b5744ee378c626e8d8da92dacafc3b306ad7b0b0e75691e4bd50f6a5546a09"),
    ("hia/platform/worker_journal_lock/authoring/generate_emitter.py", 6123, "f0a78f34c8798b80632a7663412a2a93922084fa76e9fc35342fa9cbb1b96d3d"),
    ("hia/platform/worker_journal_lock/authoring/path_parts_source.json", 1713, "9629c4339cd3a1455ed9498e8c36fae7f8d59e09e4ef59b6f01775ebb79fdfe4"),
    ("hia/platform/worker_journal_lock/build.py", 13242, "0e9c4cbafbcd5df6fa46a4621fad8298a716fed15953004821d9b3f591eed41d"),
    ("hia/platform/worker_journal_lock/contract.py", 3824, "2de3f3059a56e5ba9302c597809f727f4790a01a27425112a795d67ac4de5b9b"),
    ("hia/platform/worker_journal_lock/emitter.hepta", 152638, "6b9341fc3ed9e05de54625f789025da5a6e159927d1a9b7d871dcb7dbeccca9d"),
    ("hia/platform/worker_journal_lock/observe.py", 18011, "5a49124706823a20043233af10fcf67e1a0aa291fd45f9fbf2f9e3e3467b8d4a"),
    ("hia/platform/worker_journal_lock/original.py", 9921, "338374e294357df4f87a2b48f733f3dd6aa4adbd4a06c312b44d70e8027fb8c8"),
    ("hia/platform/worker_journal_lock/rust_reference.rs", 6982, "2411e5c3a75af1a4ed164d7b944d2d04fc225d1c760f2d4265910415e5c0e329"),
    ("hia/platform/worker_journal_lock/worker_journal_lock.h", 2915, "ceec422f3343ab861699a6d95daa439d8d0c5326c48bc39b99e97dddf63b20ca"),
    ("hia/platform/worker_journal_next_task/contract.py", 12834, "b0d4d0c9de7697b2c99b6d3d1e406193880458e22e8177ab2edd3aa1aeb458a4"),
    ("hia/platform/worker_journal_next_task/state_parser.py", 11982, "15b7bbff92f01cd2b09682db72622d0728c0d89f985403971456731123f24eb2"),
    ("hia/platform/worker_journal_read/contract.py", 4630, "a04baa8f3506e64ddea33fea457f48ff6965f54e435fc7033455aa2e2c296518"),
    ("hia/platform/worker_journal_write/contract.py", 10053, "bfbd49c1213bb2042da3f0c4aa8f78f4f64265e7ae1063fb868d4e85bbe83d0e"),
    ("hia/platform/worker_pipe_drain/contract.py", 1932, "6fe3f149e21ce9cbdedad38449bcc262b978933b4b961bbce900aa80f6800508"),
    ("hia/platform/worker_pipe_drain/original.py", 10116, "63453085070c43689f91fc07c0a0a670aad619705ccda5c8c6b1db3c5b5ebc42"),
    ("hia/platform/worker_proc_identity/authoring/generate_emitter.py", 9375, "1fb765c4b0e21493ae0df891f5d7c51535a61518435fb21a125a1a2abc410cc8"),
    ("hia/platform/worker_proc_identity/build.py", 12291, "8d065ac837542237563b2054bdc6aa6eb20338466c41c44fef7198d3c065f1d9"),
    ("hia/platform/worker_subreaper_install/original.py", 11579, "a4fcd045f8287851b0fd4cfe1ce5ab98f93bf3e2e353c202109d33baa382b449"),
    ("hia/platform/worker_task_lock/README.md", 5069, "7502e4f845169a0b100d0380d62338c396c8db28fb492127b18591107eff1983"),
    ("hia/platform/worker_task_lock/abi.json", 1345, "db02e0cbd5c5f2c4c3d1c8c7f0d7b134598c5b184a1d80517b5f1f842bfde2bb"),
    ("hia/platform/worker_task_lock/adapter_linux_x64.S", 3681, "9428cda43dbd66075b551d8428bbb9658485fe7be25885e133467cba991db24c"),
    ("hia/platform/worker_task_lock/authoring/generate_emitter.py", 6576, "a699332f6f8f266becf38986ae85c384bfe072fb122d3dfb0fc231800c59ee86"),
    ("hia/platform/worker_task_lock/authoring/generate_path.py", 10419, "8353c67fc57b875f354cfc1c5139081bf04f460ddee502e4357339a732273ad8"),
    ("hia/platform/worker_task_lock/authoring/path_helpers.json", 306, "d43d41ad267b98db4f378c184e0049583e1af972c14e89fed92b4abf0d2700e3"),
    ("hia/platform/worker_task_lock/build.py", 12773, "6cfcc98e0151a79f353f138184b888d2af0cfdf37ff7a84ccc7c7441e17b93c9"),
    ("hia/platform/worker_task_lock/cases.py", 4491, "09fa03218072605715f8cd9d6f8743fcb2702b0488b8929dc5d501f4c9a948cd"),
    ("hia/platform/worker_task_lock/contract.py", 1747, "5b6d467127a86411714919064ffbf4548fd77c8a64666a320c53fb82590bb242"),
    ("hia/platform/worker_task_lock/emitter.hepta", 46298, "a91d4ec3256d77a68d0227fe4b3e1c00884e47860f01677c948f56a690b55ba3"),
    ("hia/platform/worker_task_lock/observe.py", 8581, "dfdd2175c2f6fb3ace512395612476e4ac24088f8a0110667d2b6f79560a7f96"),
    ("hia/platform/worker_task_lock/original.py", 4849, "9be060977b4dbcb220257085bf0b3678559783e75996c35a17897d5c0a752632"),
    ("hia/platform/worker_task_lock/owned.map", 126, "6fe6149f6a99bf5dc508349568cf183716df9d8e43a71f9be7bf41da1178b412"),
    ("hia/platform/worker_task_lock/owner_sections.ld", 445, "f9ef7382ccca8a3e6235bc20d7ae21dff7c0da40f49b193722c5a8590cd74fd1"),
    ("hia/platform/worker_task_lock/qualification/reuse_client.c", 5656, "533034aba7c60d5f85f64992e3dcac04cf539945919697d71c2880dc11f007cb"),
    ("hia/platform/worker_task_lock/qualify.py", 14726, "dbf5b9bd85ce164e9373161df1236776a598a5f8bdc4c12d70af862abd33dfc8"),
    ("hia/platform/worker_task_lock/rust_reference.rs", 4299, "480e4ce91f522316ac3b3aa1bca17169b376e2c33b23b9e027ad18afeeacbb68"),
    ("hia/platform/worker_task_lock/static_build.py", 12520, "46dcd4a7de1ba4e4310a340cb7f033496b9318928e670db8a62b66952a607e40"),
    ("hia/platform/worker_task_lock/value_qualification.py", 6713, "44097f119e62992273a97a62956b547ec16cd6d2fec4a8fedf7613280d28ec2b"),
    ("hia/platform/worker_task_lock/worker_task_lock.h", 2953, "b91817007ff6bb430f8c06b678b51a8d84173e803cb017f59f41228aca8af9d1"),
    ("hia/qualification/compiler-binding.json", 878, "06d76a266bfe06b9cbef4bc4d58cc956e1e9fb94d1ae992e2338834572a67636"),
    ("hia/src/bench/text.hepta", 15039, "70ece596e813feb515afe8c3abd08122fe6c44ef85bc80f47d17bc071ec5350d"),
    ("hia/src/codec/json_primitives.hepta", 8258, "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f"),
    ("hia/src/crypto/sha256_stream.hepta", 115632, "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe"),
    ("hia/src/worker_agent/task_lock_path.hepta", 27965, "c0d62ef31b52830dd8a8921a2e285e0f962a11e70a4689ab499e0294b927ce60"),
    ("hia/tests/native_support.py", 11826, "dd811b4b314d5e7420fba1e1e33a789345c4de92e28ba3c38f8e92418be3345b"),
    ("hia/tests/original_locked_graph.py", 6238, "a5562e8fc8f9f7fdb430f45d4849cc40f664c5020eb72892721cf8edd9361c0e"),
    ("hia/tests/test_elf_object_storage.py", 6014, "c54777071154c0ade586aaee1253c713b1df6c18023ca82423f279f1b7fcc64f"),
    ("hia/tests/test_worker_task_lock.py", 5648, "71600e7da1ac97e5d580e07b024da736d803ac81306c33f86c2ad4f0d1b536e7"),
    ("hia/toolchain.lock.json", 221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    ("hia/tools/generate_worker_automatic_submission_replay.py", 24438, "6b1941f943b3be20b892f296eb32d29ac0498b6fef23b2aa9543aa309bffacc7"),
    ("hia/tools/generate_worker_commitment_hash.py", 10071, "8ab21223ad5c7ac1e15ecf252223f707685f242259ea11487991fdc4a651be0c"),
    ("hia/tools/ml_dsa_original.py", 16262, "431f2db8c40a43e9fc66f2910438aba1e013d87f5ba0662ef680838f0571b992"),
    ("hia/tools/toolchain.py", 14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"),
    ("rust-toolchain.toml", 86, "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a"),
    ("scripts/ci/project_boundary.py", 12796, "e16f2f7de5f774417ab8832c867e340e7def58a4e4b04421eed6de713e03b85c"),
    ("scripts/project-preflight.sh", 242, "08645a9c6c8ab5cd9a92aa24e1c19fb71e7330d28e379b805d8e3f81ce8ede1f"),
    ("trillionnium/Cargo.lock", 42586, "e6dd72ad4a17616c5384641a3e880985f5b62fb99a12fc74012d50e1c505346c"),
    ("trillionnium/Cargo.toml", 2325, "839b96802937793163c55ca63cc03837331bc53382d033840076d424c845e4e9"),
    ("trillionnium/crates/trnm-audit-events/Cargo.toml", 273, "3b3ea395d825949d15125b2de9ebb3f3a1f737ea2fba1f6655123bfe0bc94b81"),
    ("trillionnium/crates/trnm-bench/Cargo.toml", 341, "cf2a27c3fd866bb156da9798f2a261d3b53e765c53522d9876e8b468f104d9a3"),
    ("trillionnium/crates/trnm-checkpoint-store/Cargo.toml", 1076, "be08a5d633f6f5be655738a4e1579fe31a135b50633ad15a4f02fa272aba936c"),
    ("trillionnium/crates/trnm-checkpoint-types/Cargo.toml", 331, "fb881e814d9837952b0e291edbbb3bcfa498b8281e139321c556420cf313df15"),
    ("trillionnium/crates/trnm-control-plane/Cargo.toml", 333, "680461e37dc91dfac8c9eff9a3e713922fc117f88e0291f0e7fdf4cc735a9adf"),
    ("trillionnium/crates/trnm-crypto-primitives/Cargo.toml", 1164, "9dfa9b531417acf49ba2ae8150f7d932c7bd1abf4b02137dab9fb45bbf301dd7"),
    ("trillionnium/crates/trnm-data-availability/Cargo.toml", 1261, "885c85345ad8cd5454c3f801945661f10a8e5ca861fa37a0280fdb1729bd6cf9"),
    ("trillionnium/crates/trnm-escrow-vault/Cargo.toml", 347, "d7d15fe56bffccf5035e99702fbff36f19cde68adb978cddcb99cc81c909283e"),
    ("trillionnium/crates/trnm-executor/Cargo.toml", 184, "56b26002797bad62e4c078e10357a4cb529a209e80192490394161128a9824a3"),
    ("trillionnium/crates/trnm-generation-prepare-boundary/Cargo.toml", 827, "980f113631642951d7ab0dfa0028ea7e8fbedd75de33179db382f881bc843e3b"),
    ("trillionnium/crates/trnm-governance-guard/Cargo.toml", 351, "0beb309f98afc7188026936d9c670be343acc969371cfa552eeb6f3444f1a7bf"),
    ("trillionnium/crates/trnm-mempool/Cargo.toml", 157, "a10979af23378c55c2709057f28e1e52c72f76b5092a4d037e33b37444e0d624"),
    ("trillionnium/crates/trnm-mvcc-fee/Cargo.toml", 998, "7ff196fc05c1b008998108d4504b359b9ef7e5a43e537e8004eb7053adc8f27b"),
    ("trillionnium/crates/trnm-oracle/Cargo.toml", 251, "550c843e163be4790c8e237a80a8d09f70e846206874e42c81dc7d75f4ca8004"),
    ("trillionnium/crates/trnm-peer-lease/Cargo.toml", 2011, "b7e5569c90986694983fcbdcd7ceb36b792f2111bdf277a07dacacd8ef85344f"),
    ("trillionnium/crates/trnm-pon-node/Cargo.toml", 3777, "85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb"),
    ("trillionnium/crates/trnm-protocol/Cargo.toml", 684, "8572aedaaa984786b22725108c5b376cc52664ccff24f0c493042c64acad3ccc"),
    ("trillionnium/crates/trnm-release-bundle/Cargo.toml", 673, "5fde65e85f21d1325b1868004e63f115ec8f48e966495dab6e3fbf9f79205e5e"),
    ("trillionnium/crates/trnm-research-protocol/Cargo.toml", 442, "141e0e26e82b4f655698de913d7f5fbaddff49a1dfeca76f108e38f7b4b91f4b"),
    ("trillionnium/crates/trnm-service-settlement/Cargo.toml", 1692, "d64fb69c78524143aef819b770755027c41b3bf0d63e4eefb80f7a15e46b6589"),
    ("trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml", 594, "30a55f3a808da3eef0a0f3d73083955edf39fedcb06ebe8ccbc3d483d73cc986"),
    ("trillionnium/crates/trnm-state-import/Cargo.toml", 408, "202625d6c27e15d30eacdf73590ff84af2d3cbdb21ab387948e0bc649aff3c04"),
    ("trillionnium/crates/trnm-task-kernel/Cargo.toml", 563, "91c4bbe354e2edb578951bdd4aab473fd777d4b88e46dade4e8ae9547e176738"),
    ("trillionnium/crates/trnm-transport/Cargo.toml", 395, "720d1ac4ca279d52da65eb63ecbbea94d9b880f2befc1d873ab2a9b654a71ed7"),
    ("trillionnium/crates/trnm-types/Cargo.toml", 254, "a1575bd0372e63bdc5f733a8754ec2ec03caf288d43a74f7383e7953c9657538"),
    ("trillionnium/crates/trnm-verification-profiles/Cargo.toml", 336, "a834c59008c5f2ff6c131cba6ed73d7c7ef61ead7ad9eeb154eedae31dc21155"),
    ("trillionnium/crates/trnm-w1-tile-bridge/Cargo.toml", 298, "a3942387f7cb4271a23fb96861cde1502c653143026c43221c7bdc64b8ab85e2"),
    ("trillionnium/crates/trnm-worker-agent/Cargo.toml", 1048, "985a30d130c0ba72c28f8d26d3e7d26bc3c6e1dc754d42d5c86d15dea1969077"),
    ("trillionnium/crates/trnm-worker-agent/src/main.rs", 76007, "285748d9e78721ce93c5111d8419dd37c6d7b894fe3c1aa64eb22f637de27ea9"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml", 312, "02577c2e29d6a9ccd14fe2cf912b0b6469dd44a61b36eee6a45ae495bffcee3f"),
];
