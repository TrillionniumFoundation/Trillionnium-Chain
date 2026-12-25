// Generated from the complete actual ARM Ack manifest; do not edit.
#[rustfmt::skip]
pub const SCHEMA: &str = "trnm.worker-ack-append-aarch64-static-binding.v1";
#[rustfmt::skip]
pub const TARGET: &str = "aarch64-unknown-linux-gnu";
#[rustfmt::skip]
pub const PROFILE: &str = "aarch64-direct";
#[rustfmt::skip]
pub const TOOLCHAIN_COMMIT: &str = "62649f3b05e84ef1309837de52958ca6df8fb923";
#[rustfmt::skip]
pub const MANIFEST_SHA256: &str = "dc3b158774b7b659a70b7b0a4133a78e386d740eb40ca6d06630c007f39d5e69";
#[rustfmt::skip]
pub const ARCHIVE_SHA256: &str = "7717be7c478820b0e0f443a353f88ad4dd263df85998d410597ea4163e3f8f43";
#[rustfmt::skip]
pub const ARCHIVE_HEX_SHA256: &str = "98d4f3ffae657b4aa02b7a50ed577113d81d944171700dedc4efd96433155b6d";
#[rustfmt::skip]
pub const SCRIPT_SHA256: &str = "eec0ca9548584ab91b14a32f9c170ba42d634fcf7ecb67856ee0b67e7e25a2b9";
#[rustfmt::skip]
pub const SCRIPT_PATH: &str = "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld";
pub const MANIFEST_BYTES: usize = 22310;
pub const ARCHIVE_BYTES: usize = 368938;
pub const ARCHIVE_HEX_BYTES: usize = 745563;
pub const SCRIPT_BYTES: usize = 893;
pub const OBJECT_COUNT: usize = 6;
#[rustfmt::skip]
pub const EXPORTS: &[&str] = &[
    "f0",
    "trnm_worker_journal_append_ack_borrowed_v1",
    "trnm_worker_journal_append_ack_v1",
    "trnm_worker_journal_append_v1",
    "trnm_worker_now_ms_v1",
    "wja_reader_image",
    "wja_reader_state",
    "wjaa_encode_hia",
    "wnow_millis_hia",
];
#[rustfmt::skip]
pub const RUNTIME_IMPORTS: &[&str] = &[
    "__errno_location",
    "abort",
    "clock_gettime",
    "memcpy",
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
    ("hia/platform/worker_journal_log_append/cases.py", 5025, 420, "37efcfda41be010ddcc55883a0a4227c9532e9e7e0d3b03e40806ebb073ebb09"),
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
    ("hia/src/worker_agent/journal_stream_validate.hepta", 28810, 420, "a362756aa832dfee6ec8d09f3fbf4d432c72caba720b13087348f075fd47a72f"),
    ("hia/toolchain.lock.json", 221, 420, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    ("trillionnium/Cargo.lock", 42774, 420, "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"),
    ("trillionnium/Cargo.toml", 2366, 420, "8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d"),
    ("trillionnium/crates/trnm-worker-agent/Cargo.toml", 2121, 420, "6cce2c72d451bc810113e218e66e684c641847dd4db23bd2a8b23a4a4f8dac37"),
    ("trillionnium/crates/trnm-worker-agent/build.rs", 22376, 420, "a723d80ec0efd58f2c14293ac249d8a0a9251089b1110d16e95b2451f51ca6a0"),
    ("trillionnium/crates/trnm-worker-agent/build_worker_ack_aarch64.rs", 1892, 420, "a01bd7bd936d9592e411a61f3a74c0fbbb257d73d27f1a5716e6927745ddf6c4"),
    ("trillionnium/crates/trnm-worker-agent/src/main.rs", 79213, 420, "1c891a143c2fc6c03adce2a8e43e7a15b9e7c46684fc9c4709e1886aa0f4cc3a"),
    ("trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs", 13541, 420, "da1ef207cffcbe2e24e6a089df7a87f51f73fc3efc3cb5c6f1df44af91a7ada1"),
    ("trillionnium/crates/trnm-worker-agent/src/native_ack_json_error.rs", 15551, 420, "a2c0ed1443ccee0204f93adc6ab352ea51801d8e9fc6de1c12f8e22ebd152d7f"),
    ("trillionnium/crates/trnm-worker-agent/src/worker_journal.rs", 55846, 420, "70d4d00f92f3fed579a5a98a0d1ca9042eae0649088a98415c07c75f77366cc1"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml", 513, 420, "7cdba1ca33306f72e7361dc85f15746f619277e50c98e7ce4c07028cc1f42edc"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/ack_append_aarch64_build.rs", 11758, 420, "f80378609a1d3b2ec796cd5f4db9fcaf114ace2ee5cddaf6f6fecdc23059749b"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/build.rs", 10228, 420, "0ac6abce6635d6b59adab5e585542f2e6ec822152d191ed76d18fb94bb6544e5"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/ack_append.rs", 9240, 420, "78ed03d0caaec217b5684c1c109d94c2d52b4cd5f8013245f8cbe5f49944c574"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs", 5922, 420, "cee49e9d1f5b7c3af7e0abf66c7a706aa857d848f19b92d3cb860c722a1d1984"),
];
