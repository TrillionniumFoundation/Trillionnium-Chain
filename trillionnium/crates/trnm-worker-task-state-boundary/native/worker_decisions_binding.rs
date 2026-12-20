// Generated from the pinned Selfhost build; reproduce before changing.
pub const MANIFEST_SHA256: &str = "4c72712f176664522d2d6b003202ad17122b9554c73b97f0ed8e42424dc75a66";
pub const MANIFEST_BYTES: usize = 12657;
pub const COMPILER_SHA256: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
pub const TOOLCHAIN_COMMIT: &str = "f33d8da316de8fdf27b504371f1a5310997ff548";
pub const ARCHIVE_BYTES: usize = 155602;
pub const ARCHIVE_HEX_BYTES: usize = 314446;
pub const ARCHIVE_SHA256: &str = "498786a57ffe76523fc1193630125d7354775d33250db96a49f5a24b4cbfea1a";
pub const SOURCES: &[(&str, usize, &str)] = &[
    ("hia/components.json", 1087873, "9b82ffd125ebf1b680f3d328c5ed7d18e112451473203f7513d22e57cd7d2f6b"),
    ("hia/platform/worker_decisions/static_build.py", 14523, "81014f28081e8421fb09585538520a6eee7ca0d8e0dbc984937474406fbf89bc"),
    ("hia/platform/worker_journal_write/contract.py", 10053, "bfbd49c1213bb2042da3f0c4aa8f78f4f64265e7ae1063fb868d4e85bbe83d0e"),
    ("hia/src/codec/json_primitives.hepta", 8258, "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f"),
    ("hia/src/control_plane/core.hepta", 109130, "4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8"),
    ("hia/src/crypto/sha256_stream.hepta", 115632, "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe"),
    ("hia/src/oracle/values.hepta", 180671, "4b7ccdbf345a94c1e2599406ba4717107c130d5a091797afbe5b7a3835b891ed"),
    ("hia/src/types/request_status.hepta", 33847, "360d41dbb16870e3a8ff6dcee5a5a638987ee2a785a5294938dc3e956db91f16"),
    ("hia/src/worker_agent/ack_flush_verdict.hepta", 2405, "0e6faac9abbd48f7f32c1baa156ef914418fb69781cc7ca44a6bbb3610cf329c"),
    ("hia/src/worker_agent/adapter_error_truncate_v2.hepta", 6046, "de84719445b2f07814af487f7fa6036acbc3982b616955bacd43a5dd4b934a62"),
    ("hia/src/worker_agent/adapter_retry_config_v2.hepta", 12999, "11a264d48845e60f9931df766c92f4a8b2a1add373a20b312b859af2f65e22db"),
    ("hia/src/worker_agent/adapter_retry_policy.hepta", 3774, "fde8f82aaec6f996b13b7107f9461e47263c40eef3698166bda3ea72d2136abd"),
    ("hia/src/worker_agent/adapter_terminal_strip.hepta", 9647, "6b355e0a43057b24e8ef7f60975db5fc77f0405d4129f51c30a73df919d8ffd8"),
    ("hia/src/worker_agent/assigned_eligibility.hepta", 6934, "dc0c885ea23596577038f6aad8e294891329ea675cd3e72a32f6b5cf645f4d3e"),
    ("hia/src/worker_agent/model_output_verify.hepta", 5533, "ca4c332a8f892ce370daf719a9b9f6a24e43e9d780ef1ac7fffe9e658a1f414c"),
    ("hia/src/worker_agent/workflow_templates.hepta", 22133, "b7e5812609637b76323100fb08d9ef509979ef60fbb1cb377f0de68b2090920d"),
    ("hia/tests/worker_journal_original_v2.py", 5548, "ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f"),
    ("hia/toolchain.lock.json", 221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    ("hia/tools/toolchain.py", 14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"),
    ("trillionnium/crates/trnm-worker-agent/Cargo.toml", 1048, "985a30d130c0ba72c28f8d26d3e7d26bc3c6e1dc754d42d5c86d15dea1969077"),
    ("trillionnium/crates/trnm-worker-agent/build.rs", 9836, "ca9b62f1478219a4a9c3ec0dc88a604de05f8bd8dc7f415acd19893925ff2b17"),
    ("trillionnium/crates/trnm-worker-agent/src/assigned.rs", 13232, "4b7732cfa315a208a88038a4a23799a4ef1a5053b36b404484c5c0ccca0a9bd2"),
    ("trillionnium/crates/trnm-worker-agent/src/flush_submission.rs", 35731, "00f6176dcd8578cbcb4fffe732b421a78796173e6ec02c852b5c8744eadae416"),
    ("trillionnium/crates/trnm-worker-agent/src/main.rs", 77658, "2b0de21bfac0fe11ca3b20dd63f7d7ab10422d67bbd8483a6c8bc5908db8f8b7"),
    ("trillionnium/crates/trnm-worker-agent/src/proof_adapter.rs", 64567, "43bdd773503c60fbcdc51a9cd595deea7894f214faa98457168b95424c7e65c2"),
    ("trillionnium/crates/trnm-worker-agent/src/worker_journal.rs", 17316, "ad9d72872e44e5a04a84581584eed4506f0ddd2429716689c57f7a975385facc"),
    ("trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs", 10067, "5390e49c3c1979e8c997e841e452bc6005d7d7dcc9394f372208df0ea4fb6185"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml", 312, "02577c2e29d6a9ccd14fe2cf912b0b6469dd44a61b36eee6a45ae495bffcee3f"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/build.rs", 8455, "403013505f43d2a42f2f7244bd3ba28e932ba07a70bfda4052f010d2d7aefe45"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/clock_build.rs", 8150, "7d6816c011ebc7e706cb5ef77ebf61ada587af1323759e9a10e5a8e858ab6488"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/decisions_build.rs", 5369, "d1151b6134c17e688de2cf0d64295b66be2bb7e5953bd5a1f5608b8af0fc6946"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/ack_flush_verdict.rs", 2473, "64b5754e0f408194a199f57364afc2cfaf0f4542530a2bb106cb75c0119ebae5"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/adapter_retry.rs", 2234, "d0b4520abc76555f716dfc3f6c393a2078f4ece196c44bbf27dad43aba22ecce"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/clock.rs", 6072, "fdd55927fd7dceed97bfbff7b4d9e8327b92d6f7c524150845519d4757e22937"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/decisions.rs", 4958, "632a28e6dc3ada9c802f6c10b94e0f0279ec7d40f09c5409f4d72af3576538fa"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/error_truncate.rs", 3104, "52f9cf671210f81f27a5beab9b94b5ba04d8b3ebdefe9b6977665376ab43b568"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs", 4911, "f2e81f29772d693bfbeb082d0cffe5cb92c71b2366d966dfcecd3413fe6f924f"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/numeric_config.rs", 2469, "77c3378298d226b494ff1ec5b15673ce533760fe5f31ed2774f0a2d53e553789"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/terminal_control.rs", 2318, "f67d3dc49c02edcf0ba3c620c7b2e356781882a2943a03049a7d080d524e28cb"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/workflow_templates.rs", 4722, "5a0225af24b325173592ff7f2ea23c007f16a7a118dd5c3fffdbf99d8f57ea1c"),
];
