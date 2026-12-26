// Generated from the complete actual ARM Log manifest; do not edit.
#[rustfmt::skip]
pub const SCHEMA: &str = "trnm.worker-log-append-aarch64-static-binding.v1";
#[rustfmt::skip]
pub const TARGET: &str = "aarch64-unknown-linux-gnu";
#[rustfmt::skip]
pub const PROFILE: &str = "aarch64-direct";
#[rustfmt::skip]
pub const TOOLCHAIN_COMMIT: &str = "62649f3b05e84ef1309837de52958ca6df8fb923";
#[rustfmt::skip]
pub const MANIFEST_SHA256: &str = "f822485cfe0aa65c39f3dc03526d588eb6c1924668cf26303dc6be6baf4f3000";
#[rustfmt::skip]
pub const ARCHIVE_SHA256: &str = "3e6ab9aad0f8598191f8943e2ec53f6fe774d683953a63d01aa89f0e2df840f6";
#[rustfmt::skip]
pub const ARCHIVE_HEX_SHA256: &str = "b41d95b2a0cb1519b5cb7d3ea6a6fa650dc0caaff4053cde316d912594011bdb";
#[rustfmt::skip]
pub const SHARED_ACK_ARCHIVE_SHA256: &str = "7717be7c478820b0e0f443a353f88ad4dd263df85998d410597ea4163e3f8f43";
#[rustfmt::skip]
pub const SHARED_ACK_MANIFEST_SHA256: &str = "31e50f5d966d84cc9abcfffe988c96f4092f09003ff7ab533756509ecc8a1241";
#[rustfmt::skip]
pub const SHARED_ACK_MANIFEST_PATH: &str = "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json";
pub const MANIFEST_BYTES: usize = 26888;
pub const ARCHIVE_BYTES: usize = 111390;
pub const ARCHIVE_HEX_BYTES: usize = 225101;
pub const OBJECT_COUNT: usize = 2;
pub const SHARED_ACK_OBJECT_COUNT: usize = 6;
pub const TOTAL_OBJECT_COUNT: usize = 8;
pub const SHARED_ACK_ARCHIVE_BYTES: usize = 368938;
pub const SHARED_ACK_MANIFEST_BYTES: usize = 22310;
#[rustfmt::skip]
pub const EXPORTS: &[&str] = &[
    "trnm_worker_journal_append_log_borrowed_v1",
    "trnm_worker_journal_log_append_event_v1",
    "trnm_worker_journal_log_append_progress_v1",
    "wjla_encode_hia",
];
#[rustfmt::skip]
pub const RUNTIME_IMPORTS: &[&str] = &[
    "abort",
    "memcpy",
];
#[rustfmt::skip]
pub const SHARED_IMPORTS: &[&str] = &[
    "trnm_worker_journal_append_v1",
];
#[rustfmt::skip]
pub const SOURCES: &[(&str, usize, u32, &str)] = &[
    ("hia/platform/worker_clock_aarch64_v1/abi_check.c", 952, 420, "2edc62cb511d759151671283444d20ccca422224c765a8e707c9084b73322bd5"),
    ("hia/platform/worker_clock_aarch64_v1/adapter_linux_aarch64.S", 1475, 420, "fb90cc47c14734de1d9d1b767b9ab2833d372ec8265397a0b32c63563bea7f16"),
    ("hia/platform/worker_clock_aarch64_v1/elf_binding.py", 6055, 420, "c74f74d29562510b38f97d73a64d51a13d704250b7c70c5fa10093e50d3d20c0"),
    ("hia/platform/worker_clock_aarch64_v1/static_build.py", 15980, 420, "fdb6ba749905566aaad270b0e8396a294bf8a3fac69873c6378f3b2662b1e5d7"),
    ("hia/platform/worker_journal_ack_append/borrowed_consumer.c", 27504, 420, "dd47defe8154eadbaabed40edb742e8e3f60a8a2187f992a7b21fd714a3642f6"),
    ("hia/platform/worker_journal_ack_append/borrowed_qualify.py", 17939, 420, "0348881fa99daa53469719f116d38d9b7248010d5998d1d2c3af8ab1d738dfa2"),
    ("hia/platform/worker_journal_ack_append/contract.py", 371, 420, "74748feb538dd8646a550ebfbd2ef1ebbd7e615a08ee5cd3735e4b996341e7bc"),
    ("hia/platform/worker_journal_ack_append/observe.c", 3227, 420, "28300623133a8530cc48f317b1818bac95424a59125c9d71995d9d3134c36379"),
    ("hia/platform/worker_journal_ack_append/qualify.py", 9350, 420, "6ca9c35a09977f69638dde6c15e3b6de8bf02af6d237847d4929672859f7fdea"),
    ("hia/platform/worker_journal_ack_append/rust_bridge_tests.rs", 7127, 420, "100ed071eb056f86d261c537995d60ee9e67274f4119911fd7bb5cce595b8ec3"),
    ("hia/platform/worker_journal_ack_append/rust_qualify.py", 9740, 420, "9b7200654ed80c08c3e5ca4139bdbadd7eaf3fb20c78685349807f7a0ad64c25"),
    ("hia/platform/worker_journal_ack_append/worker_journal_ack_append.h", 1735, 420, "7efbab574aa2b0990afb5e73e3886cb0947dfc09ae48c54235e72911beb5ef83"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/adapter_linux_aarch64.S", 7908, 420, "d2fab2ea64494c41fb1e04a506e31d673f34a882735f5d47ae48e308eadd7ec2"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/append_adapter_linux_aarch64.S", 7858, 420, "355dc1be5a9bbc296be57a7326ae32d3b8839be33f82958ed213d9d55a0c75c3"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/append_shared_emitter.hepta", 168405, 420, "41fa2b6d6cd7daeb0d2959ea52d761587c17950adb48b5a9d27f592fe4ca21ca"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/authoring/generate_append_shared.py", 6171, 420, "4dfbd083ded2f21a7e9acfc410f4e88b1e8987865ae93cfe98377692af871205"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/authoring/generate_emitter.py", 4975, 420, "8175bf862c2b82891572049ed910da1ff2955357111b37b1f9a57c1874a98a69"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/borrowed_extents.py", 20152, 420, "466dcc636fb3c244a737f8f0f10ff0ff30e5b0d36a4a0f6826445f6f4f324333"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/directory_helpers.inc", 6708, 420, "eb83a470e611e233758bf2ad06692fef460750079e4df61c079573b2ad23adc9"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/directory_macros.inc", 661, 420, "a57df6f6c076de0ce2a857529e7e7ff16ceea728fa4c6db9f5ecc9b159d98883"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/emitter.hepta", 96795, 420, "424a02846ba350fd60a030c4f88ffb94a9de200428811d36c52d4c900b72c468"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/owner_sections.ld", 893, 420, "eec0ca9548584ab91b14a32f9c170ba42d634fcf7ecb67856ee0b67e7e25a2b9"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/programs.py", 1823, 420, "ea538c465ad607343056e675222e1e6b0dd06b45aac317ae91f05d19495e9a28"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/qualified_linker_layout.py", 13405, 420, "f182d7ad0d1fd7af52dca17fb316f741eb57f340388fc723ace37ce3bf87c5f9"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/qualified_source_history.py", 3628, 420, "5d5bc3ec25a1333361a3ec076c2a8b73396bfffd1a82a42802b7eae440977ef9"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/static_binding.py", 15394, 420, "8e26533748a8ff9ef5affc28507fca0e609e93ee08395fb6804f865895ac839c"),
    ("hia/platform/worker_journal_ack_append_aarch64_v1/static_build.py", 17209, 420, "841eb0ce4166479004b3c9af509d84cc339fe7acc7776511d98dce94e9c0183c"),
    ("hia/platform/worker_journal_append/contract.py", 4331, 420, "f45746fe15b49430a6e70fdcb8c6e87b2d18ca0364d1ee4d565c6db2c7a8cd24"),
    ("hia/platform/worker_journal_append/fixtures.py", 8588, 420, "20de4a0448e062f91aff00863d9e175bad356fb1bc8b3ecb98ce9eeb2a5495bf"),
    ("hia/platform/worker_journal_file_aarch64_v1/abi.json", 1066, 420, "2acb108fb9f33cafebd7fa23cabb576e30f7401b638778eeab402c0cca6a681f"),
    ("hia/platform/worker_journal_file_aarch64_v1/abi_check.c", 2254, 420, "57ae0f18127b0e7dd633a0416ab28990f993f1ebf8234190cb0ca025cb4aa8b5"),
    ("hia/platform/worker_journal_file_aarch64_v1/adapter_linux_aarch64.S", 11792, 420, "aa8ec11e4c66c07803a9fe7cc0e00f6e1139a0ed2e79a4b38a3fefcea951b33d"),
    ("hia/platform/worker_journal_file_aarch64_v1/authoring/generate_emitter.py", 3273, 420, "87c81e455de92bb2fff444402d9ec92ace37863e28df9a403bfae5f7d871a3a2"),
    ("hia/platform/worker_journal_file_aarch64_v1/contract.py", 1405, 420, "e002e6721796a3a56c03782292bf7f8138cb5d8f34235845bbf8cf094ec97a2a"),
    ("hia/platform/worker_journal_file_aarch64_v1/emitter.hepta", 86438, 420, "da8b4327c3cde68d6d97cc5e61dfeeb482379c0bf1e85640dec934604c156cd3"),
    ("hia/platform/worker_journal_file_aarch64_v1/observe.py", 21445, 420, "489e4cd8bd934ee98c29579de899fc7ea0fc2b21887e3d9e4c0f9e3ffb005b0e"),
    ("hia/platform/worker_journal_file_aarch64_v1/verification.py", 9118, 420, "331dcbe749f4a997e8aef0c675c59699634d0b2e99fd358641bd0ff86cc9de2e"),
    ("hia/platform/worker_journal_file_aarch64_v1/worker_journal_file.h", 3395, 420, "8864e8eaa435e07410552daf6c03e10d5221722714cb0858f92fc4c7adff0e31"),
    ("hia/platform/worker_journal_log_append/adapter_linux_x64.S", 8284, 420, "02b471faf67811df29f6562a4de917a19aa671a5c0ed074f0591423ac0e50bb6"),
    ("hia/platform/worker_journal_log_append/authoring/generate_emitter.py", 3982, 420, "bd1d34b48dffbac36a81c1120cbc1738b13a1260527e66505b3355657cef5545"),
    ("hia/platform/worker_journal_log_append/borrowed_consumer.c", 30314, 420, "4b453f39fe17fe1191a9d3a7fec649d7622b9896ba909185c7e5cc0e23e080e6"),
    ("hia/platform/worker_journal_log_append/borrowed_qualify.py", 10309, 420, "b217ebb75f8a3441efffbfeeb40618e4dd5b148fd26ab9409b62a09a146a8df2"),
    ("hia/platform/worker_journal_log_append/build.py", 9740, 420, "910411a4f8b732e2f1791cc7111e60384661dbf5c0f55d72d054fb029ed526cb"),
    ("hia/platform/worker_journal_log_append/caller.c", 5110, 420, "7ab9759b4cbfedc5ad7af6d8eb87603e4518e8bdca6ee839cbc3de2d8df8ee32"),
    ("hia/platform/worker_journal_log_append/cases.py", 5025, 420, "37efcfda41be010ddcc55883a0a4227c9532e9e7e0d3b03e40806ebb073ebb09"),
    ("hia/platform/worker_journal_log_append/contract.py", 475, 420, "ba5e1ffd4177bf90f8dd172a7041370ee5c8f29e913401b3a55789cb5a02fa99"),
    ("hia/platform/worker_journal_log_append/emitter.hepta", 91486, 420, "56d4fbe8b74e3557839a5d82dd24c351f065b1dbe783f1edfdcbb84ae8e1bfb8"),
    ("hia/platform/worker_journal_log_append/observe.c", 2303, 420, "9578d40dc872858df72d8cae2f4dc7bc3594cc8ca29cbd961573dee893c92fb7"),
    ("hia/platform/worker_journal_log_append/original.py", 4145, 420, "9c3dadd6a6454e6a0083de9cfe026c3a25b08de2c3ee8f174691d0f358b3736d"),
    ("hia/platform/worker_journal_log_append/owned.map", 168, 420, "56ce3009a71255be517941a6a379b386a826e5255edb96c43393138cdb57ec57"),
    ("hia/platform/worker_journal_log_append/qualify.py", 17296, 420, "c0bdf3a021f48eff16ac1b8691fa31e7500589d76ac61ba3b95540f41796d202"),
    ("hia/platform/worker_journal_log_append/rust_reference.rs", 5642, 420, "f8bc9f3ba0f3fabb1dbd9c731a86a1992ec31f6fac106935d4823c9a1504aaeb"),
    ("hia/platform/worker_journal_log_append/static_build.py", 23220, 420, "372bd580d9e3df4460ff02498735ad05fcdf1df1bc9f2a9c58be08fd07aaf41f"),
    ("hia/platform/worker_journal_log_append/static_consumer.c", 12875, 420, "edc8dd16d403ef106d53fd610febf6f40b0d32cd44692256ac323e8f2656ad2b"),
    ("hia/platform/worker_journal_log_append/worker_journal_log_append.h", 3220, 420, "4b70513c834b25ad1a5e7f85fc3e43878ec79303690e9f25b1b391edd6219233"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/__init__.py", 80, 420, "3306919bb1266a0cc15d8e4414b350dfdfc6136abff2827a7b45a3b9e3d61f7d"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/adapter_linux_aarch64.S", 8078, 420, "aa2c774aa75f01e55c47b786b1010b112eca447b17a68ae13624441ee2c35428"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/authoring/__init__.py", 67, 420, "e5cbe3a8b46fb9396f3613dcffc2907cb73b47465f1e0cf072a19faeb3a6d12b"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/authoring/generate_emitter.py", 5001, 420, "5878999487883cd0a98ad57400da65ab7a5e7721fac2efc358c3a69ab549bc05"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/borrowed_extents.py", 20145, 420, "4542b2590600f165054cc9944f3f6f7b5992ee4d5c99f0b2b88d0abb508dd9e3"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/emitter.hepta", 97055, 420, "6e0430bfb1562ac7a729547d8cc8794884b6594dce0c0fd668127e46fe8d590c"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/programs.py", 1402, 420, "98ece9ee51a292269a836c6f41bc43128c8e672dc806bd98684de7e909d3c790"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/static_binding.py", 3276, 420, "4099623e77406df81579d4fbd6a6e8dfddfaea7f87fed4a2adfe8fa6ede8cabb"),
    ("hia/platform/worker_journal_log_append_aarch64_v1/static_build.py", 18367, 420, "ff73bd895ed3edcebe7148fe685ae14cfb672278246657251e80129eb1c7b8b5"),
    ("hia/platform/worker_journal_read_aarch64_v1/abi.json", 1851, 420, "02c7af21f2feb4a02ccc350ad57f668ebb05f00ea3c4a763e772a2544d35a6a6"),
    ("hia/platform/worker_journal_read_aarch64_v1/adapter_linux_aarch64.S", 9743, 420, "dc927cfdd8e68b4d37a8480b4421e878cbb9236c34a1f89a03cd3457d9cab961"),
    ("hia/platform/worker_journal_read_aarch64_v1/authoring/generate_emitter.py", 5256, 420, "09d17c2d8ad32e4a5abb28508b98cd0fde60291038a39827e70d56eff8185f13"),
    ("hia/platform/worker_journal_read_aarch64_v1/borrowed_extents.py", 20112, 420, "a3a64b2ddd0a39d79e3aecb91f7a6376f5ef27367f8ac52a76babea4d14a0532"),
    ("hia/platform/worker_journal_read_aarch64_v1/contract.py", 3301, 420, "db9ad81f9d225d3cb74a88ad6ab86763a61307c033548b3dbccc1bfc10b50781"),
    ("hia/platform/worker_journal_read_aarch64_v1/controls.py", 1179, 420, "b392092355dc392c4d9b292a5e773655b59577602286eea9046d7824ea992c7b"),
    ("hia/platform/worker_journal_read_aarch64_v1/emitter.hepta", 111450, 420, "1e1e3bb5e76c7ce17081451cb361711264f3ce8fe8ea98a7f4237d0d2201e440"),
    ("hia/platform/worker_journal_read_aarch64_v1/notification.py", 896, 420, "766add9106f15d0b0be5d6133bd7d0816fc14ccea3f513760f311924c2e943b3"),
    ("hia/platform/worker_journal_read_aarch64_v1/observe.py", 32835, 420, "7cc74814dd71dc96bab4f13215e2f62e513c6da47f64317e185f7535a329e465"),
    ("hia/platform/worker_journal_read_aarch64_v1/validator.py", 1777, 420, "9fe8e57bb883d8c8edebeff6fc5bed0fc20cb1e8edb2bdd35801b7ded394b7c0"),
    ("hia/platform/worker_journal_read_aarch64_v1/verification.py", 10819, 420, "a4ae39b1868ba4a83a0ecd34e99ee0f804f6c83e19cb21e1617848c016da4791"),
    ("hia/platform/worker_journal_read_aarch64_v1/worker_journal_read.h", 4465, 420, "7e11d2317573f7f3944c166b63594ff94ccbcee57f0bc79802502735e4ba7da0"),
    ("hia/platform/worker_process_aarch64_v1/elf_binding.py", 14254, 420, "9e7dc4e1150a50a722823d4ce2dee4bf0f4cb47e1a24a1eb1da9e7f3e0ad552e"),
    ("hia/src/worker_agent/journal_ack_record_encode.hepta", 38880, 420, "27a68948b567a3c5f1bc76f9950d9bc53d9c63ff35c9fb588e503a3496207eb1"),
    ("hia/src/worker_agent/journal_append_policy.hepta", 7838, 420, "d0854d13c34e82573b464934fba5ed5d4e7d699f54409ba818efd444c0c60bc2"),
    ("hia/src/worker_agent/journal_log_record_encode.hepta", 37989, 420, "1009c472273fd8390e4105f9ea3177c857d5969e73eb0f3ad1deca3dba253aa7"),
    ("hia/src/worker_agent/journal_stream_validate.hepta", 28810, 420, "a362756aa832dfee6ec8d09f3fbf4d432c72caba720b13087348f075fd47a72f"),
    ("hia/toolchain.lock.json", 221, 420, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    ("trillionnium/Cargo.lock", 42774, 420, "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"),
    ("trillionnium/Cargo.toml", 2366, 420, "8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d"),
    ("trillionnium/crates/trnm-worker-agent/Cargo.toml", 2121, 420, "6cce2c72d451bc810113e218e66e684c641847dd4db23bd2a8b23a4a4f8dac37"),
    ("trillionnium/crates/trnm-worker-agent/build.rs", 22561, 420, "3df732118aa591c0e61ae400ed523af75e51e9770a695412c33b1732af6a6e64"),
    ("trillionnium/crates/trnm-worker-agent/build_worker_ack_aarch64.rs", 1892, 420, "a01bd7bd936d9592e411a61f3a74c0fbbb257d73d27f1a5716e6927745ddf6c4"),
    ("trillionnium/crates/trnm-worker-agent/build_worker_log_aarch64.rs", 1744, 420, "b2289b8b035b84e8148193ef4b5031c96200a8c0e200f1909f2a3346d8d82458"),
    ("trillionnium/crates/trnm-worker-agent/src/main.rs", 79213, 420, "1c891a143c2fc6c03adce2a8e43e7a15b9e7c46684fc9c4709e1886aa0f4cc3a"),
    ("trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs", 13541, 420, "da1ef207cffcbe2e24e6a089df7a87f51f73fc3efc3cb5c6f1df44af91a7ada1"),
    ("trillionnium/crates/trnm-worker-agent/src/native_ack_json_error.rs", 15551, 420, "a2c0ed1443ccee0204f93adc6ab352ea51801d8e9fc6de1c12f8e22ebd152d7f"),
    ("trillionnium/crates/trnm-worker-agent/src/native_log_append.rs", 19794, 420, "24ba3bf06d7b7db85aeac85a4d8aa8fed803073143398f319d6cfcaedd20ff34"),
    ("trillionnium/crates/trnm-worker-agent/src/worker_journal.rs", 55846, 420, "70d4d00f92f3fed579a5a98a0d1ca9042eae0649088a98415c07c75f77366cc1"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml", 513, 420, "7cdba1ca33306f72e7361dc85f15746f619277e50c98e7ce4c07028cc1f42edc"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/ack_append_aarch64_build.rs", 11758, 420, "f80378609a1d3b2ec796cd5f4db9fcaf114ace2ee5cddaf6f6fecdc23059749b"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/build.rs", 10326, 420, "45b6b1b7ed1c9305562d75017cff16975e97a627eba926a7e6019c9fc9ed3ebb"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/log_append_aarch64_build.rs", 12242, 420, "ac3f49bcd52b607476d8d52cb16a29f7d9a02bb6592711c6e837748ca1e46b8f"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_binding.rs", 12112, 420, "1b82c7e729248c42595b51220eeeab719f58b5a0a4e94b9e7771fac4211b381d"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_direct.hex", 745563, 420, "98d4f3ffae657b4aa02b7a50ed577113d81d944171700dedc4efd96433155b6d"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld", 893, 420, "eec0ca9548584ab91b14a32f9c170ba42d634fcf7ecb67856ee0b67e7e25a2b9"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json", 22310, 420, "31e50f5d966d84cc9abcfffe988c96f4092f09003ff7ab533756509ecc8a1241"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/ack_append.rs", 9240, 420, "78ed03d0caaec217b5684c1c109d94c2d52b4cd5f8013245f8cbe5f49944c574"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs", 5922, 420, "cee49e9d1f5b7c3af7e0abf66c7a706aa857d848f19b92d3cb860c722a1d1984"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/log_append.rs", 7915, 420, "1f59f10e74215bb3f068366ef2c8f5fbe9109b7d8d164900d2f49d8b178faee5"),
];
