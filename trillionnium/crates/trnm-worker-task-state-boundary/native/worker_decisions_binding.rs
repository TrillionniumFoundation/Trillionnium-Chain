// Generated from the pinned Selfhost build; reproduce before changing.
pub const MANIFEST_SHA256: &str = "928897ba32f8c95ad2f5e287d423ecfc26fbf39ca22744209b40c62279800ffb";
pub const MANIFEST_BYTES: usize = 7644;
pub const COMPILER_SHA256: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
pub const TOOLCHAIN_COMMIT: &str = "f33d8da316de8fdf27b504371f1a5310997ff548";
pub const ARCHIVE_BYTES: usize = 86688;
pub const ARCHIVE_HEX_BYTES: usize = 175182;
pub const ARCHIVE_SHA256: &str = "a5d87a871f87d88e04615031eb3f6b70157c999c952dbc5650d0d3ccdeb1534c";
pub const SOURCES: &[(&str, usize, &str)] = &[
    ("hia/components.json", 1086573, "74805d548d48a75ddde6092889869cd150f147cd59325d0a938b26f40d59bf80"),
    ("hia/platform/worker_decisions/static_build.py", 12789, "7f66dcbe295f052691ceab01d18ba2c5f8b366f4b463b1d90639796301df6bba"),
    ("hia/platform/worker_journal_write/contract.py", 10053, "bfbd49c1213bb2042da3f0c4aa8f78f4f64265e7ae1063fb868d4e85bbe83d0e"),
    ("hia/src/codec/json_primitives.hepta", 8258, "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f"),
    ("hia/src/control_plane/core.hepta", 109130, "4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8"),
    ("hia/src/crypto/sha256_stream.hepta", 115632, "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe"),
    ("hia/src/oracle/values.hepta", 180671, "4b7ccdbf345a94c1e2599406ba4717107c130d5a091797afbe5b7a3835b891ed"),
    ("hia/src/types/request_status.hepta", 33847, "360d41dbb16870e3a8ff6dcee5a5a638987ee2a785a5294938dc3e956db91f16"),
    ("hia/src/worker_agent/adapter_retry_policy.hepta", 3774, "fde8f82aaec6f996b13b7107f9461e47263c40eef3698166bda3ea72d2136abd"),
    ("hia/src/worker_agent/assigned_eligibility.hepta", 6934, "dc0c885ea23596577038f6aad8e294891329ea675cd3e72a32f6b5cf645f4d3e"),
    ("hia/src/worker_agent/model_output_verify.hepta", 5533, "ca4c332a8f892ce370daf719a9b9f6a24e43e9d780ef1ac7fffe9e658a1f414c"),
    ("hia/src/worker_agent/workflow_templates.hepta", 22133, "b7e5812609637b76323100fb08d9ef509979ef60fbb1cb377f0de68b2090920d"),
    ("hia/toolchain.lock.json", 221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    ("hia/tools/toolchain.py", 14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"),
    ("trillionnium/crates/trnm-worker-agent/Cargo.toml", 1048, "985a30d130c0ba72c28f8d26d3e7d26bc3c6e1dc754d42d5c86d15dea1969077"),
    ("trillionnium/crates/trnm-worker-agent/build.rs", 9624, "497b601bb05ad6ba0d7069a59f992f9ba2b7344d633b5c13ab49d3ad4513eaa6"),
    ("trillionnium/crates/trnm-worker-agent/src/assigned.rs", 13232, "4b7732cfa315a208a88038a4a23799a4ef1a5053b36b404484c5c0ccca0a9bd2"),
    ("trillionnium/crates/trnm-worker-agent/src/main.rs", 75515, "8e9804a49445841eb21018956eccf5a05ef6888126aaca609feb5005d3a864f0"),
    ("trillionnium/crates/trnm-worker-agent/src/proof_adapter.rs", 64017, "1155ab4ae4a79f349aaebe2ce1d3afcbabd3b5c3dee2044a698aae1e294e2c17"),
    ("trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs", 10067, "5390e49c3c1979e8c997e841e452bc6005d7d7dcc9394f372208df0ea4fb6185"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml", 312, "02577c2e29d6a9ccd14fe2cf912b0b6469dd44a61b36eee6a45ae495bffcee3f"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/build.rs", 8363, "76bf61365ec65a37024f4c3b39635499dbb7e797dd3ce0f335c1d0328226f6c5"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/decisions_build.rs", 5369, "d1151b6134c17e688de2cf0d64295b66be2bb7e5953bd5a1f5608b8af0fc6946"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/adapter_retry.rs", 2234, "d0b4520abc76555f716dfc3f6c393a2078f4ece196c44bbf27dad43aba22ecce"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/decisions.rs", 4958, "632a28e6dc3ada9c802f6c10b94e0f0279ec7d40f09c5409f4d72af3576538fa"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs", 4649, "c1c10b9fcb200ebc83a7ca1fe831c5a6fc6f3e106681e20e17af7a30cfe01667"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/workflow_templates.rs", 4722, "5a0225af24b325173592ff7f2ea23c007f16a7a118dd5c3fffdbf99d8f57ea1c"),
];
