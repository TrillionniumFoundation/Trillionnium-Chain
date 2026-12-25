// Four unchanged validators with an explicit borrowed AArch64 ABI.
pub const PROFILE: &str = "trnm.node-init-validation.direct-aarch64-borrowed-rust-slices.v1";
pub const TARGET: &str = "aarch64-unknown-linux-gnu";
pub const OBJECT_COUNT: usize = 8;
pub const MANIFEST_BYTES: usize = 271561;
pub const MANIFEST_SHA256: &str = "d5abb8bd9dd91bdf93392fb6cec75c1b995db2954e6547824c38c55c76850cda";
pub const ARCHIVE_HEX_BYTES: usize = 137385;
pub const ARCHIVE_HEX_SHA256: &str = "c10b29622621dee5fef820228049bbee55422d0d16729d4c5794d83ec0a47d03";
pub const ARCHIVE_BYTES: usize = 68692;
pub const ARCHIVE_SHA256: &str = "376bf5ffdc1971627fc9b29d6fb03cf57dda615d6d3b4d0198a18580eadb03c5";
pub const SOURCES: &[(&str, usize, &str, u32)] = &[
    ("hia/components.json", 1100655, "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b", 420),
    ("hia/platform/node_init_guard_validation_v1/CONTRACT.md", 4424, "be8c14824e41aa19a70faedc3d327e5d676a28e3126213056ce8a4b79ca8b8de", 420),
    ("hia/platform/node_init_guard_validation_v1/borrowed_aarch64.S", 2928, "b500eb67bca9d819bd70c3fc9e4f2f09660f05ed54fbbcbea979b49d9e592ca5", 420),
    ("hia/platform/node_init_guard_validation_v1/rust_aarch64.rs", 4955, "45fadb73e9b530f51e9914a4d58082900d385e72645d186c4dba325c27900f83", 420),
    ("hia/platform/node_init_guard_validation_v1/static_build.py", 12101, "7633227ea311dadcb6d196216d013f440bacd4e9a225c877de5fd6cfdca80aeb", 420),
    ("hia/platform/node_init_guard_validation_v1/validate.hepta", 11662, "a91e53855978a6aa45919ff65e7274a40718e963eabdd33ca39bd40abe3375e6", 420),
    ("hia/platform/node_init_marker_validation_v1/CONTRACT.md", 8982, "f756770267280414adfe1bbf1671bc9b0f33cfe945740432558112862f57c948", 420),
    ("hia/platform/node_init_marker_validation_v1/borrowed_aarch64.S", 2931, "4c42c701acf179449a018c8d87de851ea612ca2761a63f4596c512cf8fb7eed1", 420),
    ("hia/platform/node_init_marker_validation_v1/rust_aarch64.rs", 10403, "10d622722b88b7cf0a1e5f5277a9be1f29fcd7b56a9a5c4f6c07158ade80d4f1", 420),
    ("hia/platform/node_init_marker_validation_v1/static_build.py", 11621, "37635db97c95cd2588cb6298e0d9620d047ec31784701eb7f8de5cd17581abdf", 420),
    ("hia/platform/node_init_marker_validation_v1/validate.hepta", 8576, "0be835e1bb09fe38a017813238634c29284ec95f34991fbee2a3449ebff2c8ed", 420),
    ("hia/platform/node_init_path_validation_v1/CONTRACT.md", 8584, "ff478f3efa94eb92d6c06b966e27026f15d715a621ce1a5cd89eb2bfef7bcccf", 420),
    ("hia/platform/node_init_path_validation_v1/borrowed_aarch64.S", 2913, "0d20cda7ee586b748c9ea77b3c6b797ced99f8d055a9eefe7bc7d3098f5542e5", 420),
    ("hia/platform/node_init_path_validation_v1/rust_aarch64.rs", 4262, "ef8532e3294d165723304ea1cb5f1b308156644bdc7864daacea7a232ddbc003", 420),
    ("hia/platform/node_init_path_validation_v1/static_build.py", 11866, "c5059a7c2de6eb6d1bcf0a820e47d0d75dbd3a259c6c85138b48e5a5263d2cd5", 420),
    ("hia/platform/node_init_path_validation_v1/validate.hepta", 6150, "9baf097213c01986e7ed29377f9355c15c71d682fd72505a0f7a4cbf36064fdc", 420),
    ("hia/platform/node_init_schema_validation_v1/CONTRACT.md", 7499, "14947d8508e48992d7efcf0f531d6227b35869e7bea681b11a8fe3b4005cffee", 420),
    ("hia/platform/node_init_schema_validation_v1/borrowed_aarch64.S", 2931, "0b16eabe432d9fc3546b5e2b8f74f98330c917f3ea5b533d004b4cfe897c18dc", 420),
    ("hia/platform/node_init_schema_validation_v1/rust_aarch64.rs", 10904, "9c5f681a0cde462b1d89f73fb313929d90233e9f9bcf5fa17e435856644d1640", 420),
    ("hia/platform/node_init_schema_validation_v1/static_build.py", 12266, "517dd61e20a30189b4f980b90697ed06bc597ab3e053ed38afca6477bcbe3d37", 420),
    ("hia/platform/node_init_schema_validation_v1/validate.hepta", 19439, "8438a5ea02a725371b0a91ae40ee69b7a5a3156492d4e046c4daf9665fecd529", 420),
    ("hia/platform/node_init_validation_aarch64_v1/AARCH64_PROFILE.md", 4266, "cd7173c3de5f179f6b06229d94f79f96f4111848e81ae004d39b4b1478252b29", 420),
    ("hia/platform/node_init_validation_aarch64_v1/aarch64_elf.py", 19468, "3abb88b94aa41c57ff2c4531e0f2909f617f8eba647918368de8bf6027804a05", 420),
    ("hia/platform/node_init_validation_aarch64_v1/static_build.py", 20779, "f03e62d97d817c1fd8ee21290aef908ae671242a019f384835e60b9227dc9b5b", 420),
    ("hia/tests/node_init_guard_source.rs", 2694, "8845b33b0dceefac4301f0acd53db86113f58b008cde082e722faeac1770386a", 420),
    ("hia/tests/node_init_path_plain_source.rs", 1607, "c149efb67c638013f7f09f30b8b210b26b91da14e801fbb9982320da91619146", 420),
    ("hia/tests/node_init_schema_source.rs", 1119, "e35f4410eb9322fa1b9385c3b92e84ecbad1611678dfd8fb6c2f83c45e4ba565", 420),
    ("hia/tests/rust_node_init_guard_validation_boundary.rs", 14955, "8815294a6416ba9648984e4aff7b2e3ea03cd992e1adf40c612ec88700749aaf", 420),
    ("hia/tests/rust_node_init_marker_validation_boundary.rs", 18602, "a0a30dfdd9c8ba4c216f496ed3f408d2f31e7e529fc0b01ad5329e500bc6864b", 420),
    ("hia/tests/rust_node_init_path_validation_boundary.rs", 14328, "32076d085cc7cfc0a77a94efc4ebe17499c0decd39da40a1b9b71bc3aef1b06b", 420),
    ("hia/tests/rust_node_init_schema_validation_boundary.rs", 18951, "984a1dc89c4b060ac031f12486e2fd7df2d4cf28f4ff0f13b36d741cbfa00e3e", 420),
    ("hia/toolchain-targets.lock.json", 734, "91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951", 420),
    ("hia/toolchain.lock.json", 221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71", 420),
    ("hia/tools/direct_target.py", 12500, "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8", 420),
    ("hia/tools/toolchain.py", 14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63", 420),
    ("trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs", 4953, "8abf6271fd54e2f1238ef3c3a1cfeed0f8eaf6322f9a565952a57130dfeb9b70", 420),
    ("trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs", 9630, "1fbfa6eb3aa8d0f65b554b2f575a07ed237cd5bee099671c83404c65a378c0fa", 420),
    ("trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs", 10401, "e0efce8bdd9eb9bb33a3c26762e0f9c5e14a10f01545f052c9f5249bb57b04ba", 420),
    ("trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs", 4260, "6ef69f98cad125f2dc82b207c8763454fbca52221f36df898f12998c936273e1", 420),
    ("trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs", 10902, "9633f5769a37bdb3f57077fe7eedf3937bad02db841c1d3a3db1b13d77ddfd5c", 420),
    ("trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c", 3256, "c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1", 420),
];
