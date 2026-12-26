// Generated from the actual AArch64 static owner; do not edit.
// The typed table is checked against the complete raw manifest.
#[rustfmt::skip]
pub const SCHEMA: &str = "trnm.worker-task-lock-aarch64-static-binding.v2";
#[rustfmt::skip]
pub const TARGET: &str = "aarch64-unknown-linux-gnu";
#[rustfmt::skip]
pub const PROFILE: &str = "aarch64-direct";
#[rustfmt::skip]
pub const TOOLCHAIN_REVISION: &str = "62649f3b05e84ef1309837de52958ca6df8fb923";
#[rustfmt::skip]
pub const PATH_ENTRY_PROFILE: &str = "trnm.worker-task-lock.aarch64-rust-slice-extent.v1";
#[rustfmt::skip]
pub const DIRECT_ENTRY_SHA256: &str = "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8";
#[rustfmt::skip]
pub const MANIFEST_SHA256: &str = "e9d9075ef5e207596371924b0a1679c37a60b680b00f1b392a52b71d5f985e66";
#[rustfmt::skip]
pub const ARCHIVE_SHA256: &str = "c5ca4d8cc4faa6af9b736447d3c8e98ae472de24a2012711c7366fd98f5ddbe7";
#[rustfmt::skip]
pub const SCRIPT_PATH: &str = "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_sections.ld";
#[rustfmt::skip]
pub const SCRIPT_SHA256: &str = "f9ef7382ccca8a3e6235bc20d7ae21dff7c0da40f49b193722c5a8590cd74fd1";
pub const ARCHIVE_BYTES: usize = 56964;
pub const SCRIPT_BYTES: usize = 445;
pub const KERNEL_PAGE_BYTES: usize = 4096;
pub const PATH_HAS_FIXED_BUSINESS_CAPACITY: bool = false;
pub const PATH_LENGTH_REPRESENTATION_MAX: usize = 9223372036854775807;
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
    ("hia/components.json", 1100655, "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"),
    ("hia/platform/worker_clock_aarch64_v1/static_build.py", 15980, "fdb6ba749905566aaad270b0e8396a294bf8a3fac69873c6378f3b2662b1e5d7"),
    ("hia/platform/worker_journal_file_aarch64_v1/abi.json", 1066, "2acb108fb9f33cafebd7fa23cabb576e30f7401b638778eeab402c0cca6a681f"),
    ("hia/platform/worker_journal_file_aarch64_v1/abi_check.c", 2254, "57ae0f18127b0e7dd633a0416ab28990f993f1ebf8234190cb0ca025cb4aa8b5"),
    ("hia/platform/worker_journal_file_aarch64_v1/adapter_linux_aarch64.S", 11792, "aa8ec11e4c66c07803a9fe7cc0e00f6e1139a0ed2e79a4b38a3fefcea951b33d"),
    ("hia/platform/worker_journal_file_aarch64_v1/authoring/generate_emitter.py", 3273, "87c81e455de92bb2fff444402d9ec92ace37863e28df9a403bfae5f7d871a3a2"),
    ("hia/platform/worker_journal_file_aarch64_v1/contract.py", 1405, "e002e6721796a3a56c03782292bf7f8138cb5d8f34235845bbf8cf094ec97a2a"),
    ("hia/platform/worker_journal_file_aarch64_v1/emitter.hepta", 86438, "da8b4327c3cde68d6d97cc5e61dfeeb482379c0bf1e85640dec934604c156cd3"),
    ("hia/platform/worker_journal_file_aarch64_v1/observe.py", 21445, "489e4cd8bd934ee98c29579de899fc7ea0fc2b21887e3d9e4c0f9e3ffb005b0e"),
    ("hia/platform/worker_journal_file_aarch64_v1/verification.py", 9118, "331dcbe749f4a997e8aef0c675c59699634d0b2e99fd358641bd0ff86cc9de2e"),
    ("hia/platform/worker_journal_file_aarch64_v1/worker_journal_file.h", 3395, "8864e8eaa435e07410552daf6c03e10d5221722714cb0858f92fc4c7adff0e31"),
    ("hia/platform/worker_journal_lock_aarch64_v1/abi.json", 1037, "9384b9216901716b4cf77716852a641a20beaa68e08995767e9effb0a1895d0c"),
    ("hia/platform/worker_journal_lock_aarch64_v1/abi_check.c", 2811, "35738e1164627b36f799ff2b8a82b7d14191387d5e2020fe5d04c4b276dfe8ac"),
    ("hia/platform/worker_journal_lock_aarch64_v1/adapter_linux_aarch64.S", 13110, "96054ced8b480f6db232f1643cbb0465d897981dda02ba62844bf45598192d7f"),
    ("hia/platform/worker_journal_lock_aarch64_v1/authoring/generate_emitter.py", 3275, "10a78ae018dbba9e9d41709a51162f20df99245753c4ce4dcc614ea780b0eb98"),
    ("hia/platform/worker_journal_lock_aarch64_v1/contract.py", 1978, "a64fef1705273d27697f7126e994191e5dbac6ed680be024847f814b8d12614b"),
    ("hia/platform/worker_journal_lock_aarch64_v1/emitter.hepta", 163247, "4808434312ca1854150c33dd4ddce8a5781cc720b69e016bf55f63dabc424f72"),
    ("hia/platform/worker_journal_lock_aarch64_v1/observe.py", 18033, "53b9816fa085048878168ed3ea95c508559ca95a99a2793b7ce60b47329d9ac6"),
    ("hia/platform/worker_journal_lock_aarch64_v1/verification.py", 14023, "9622c506c34d5684e82f38f56c04c4d4ad7039934b611d2ef1f0c08a58abfe42"),
    ("hia/platform/worker_journal_lock_aarch64_v1/worker_journal_lock.h", 2915, "b90534cb3e475c87a7983bdc2f17425ba11ad9611e77d4092b2e9c83a6119525"),
    ("hia/platform/worker_process_aarch64_v1/elf_binding.py", 14254, "9e7dc4e1150a50a722823d4ce2dee4bf0f4cb47e1a24a1eb1da9e7f3e0ad552e"),
    ("hia/platform/worker_task_lock/qualification/reuse_client.c", 5656, "533034aba7c60d5f85f64992e3dcac04cf539945919697d71c2880dc11f007cb"),
    ("hia/platform/worker_task_lock/worker_task_lock.h", 2953, "b91817007ff6bb430f8c06b678b51a8d84173e803cb017f59f41228aca8af9d1"),
    ("hia/platform/worker_task_lock_aarch64_v1/abi.json", 1304, "e26dbd7e50a423b064996a9f6892023a94bbb9988c4bbb37d09a5514fba0d64c"),
    ("hia/platform/worker_task_lock_aarch64_v1/abi_check.c", 2811, "35738e1164627b36f799ff2b8a82b7d14191387d5e2020fe5d04c4b276dfe8ac"),
    ("hia/platform/worker_task_lock_aarch64_v1/adapter_linux_aarch64.S", 4627, "806bd4eda1338079aa47ec39e92dd9a360d86bce5884572a664492c2ad999573"),
    ("hia/platform/worker_task_lock_aarch64_v1/authoring/generate_emitter.py", 5081, "cf08bd180c29c92c3ca695ddec7752fb5877c9613c75a12250d7d04f50dcac14"),
    ("hia/platform/worker_task_lock_aarch64_v1/borrowed_extents.py", 20093, "b832ab843455b4efcf208c60874866eb1f2a3a53b8e6b9098f71ef02088a5e43"),
    ("hia/platform/worker_task_lock_aarch64_v1/contract.py", 2331, "c58007ae5e8f4b8bf30b856816da1459155122ceb4ab29ccf364c18bd058e6e8"),
    ("hia/platform/worker_task_lock_aarch64_v1/elf_binding.py", 15134, "d42c554f88b2a928f9cea6cd909ff1db21285f8d4cb07070b9313599ec5d9a43"),
    ("hia/platform/worker_task_lock_aarch64_v1/emitter.hepta", 55667, "625affd8d89e69cdb28f20ce4c2e31b76620d857206f524eaf9e8c504b62f3c6"),
    ("hia/platform/worker_task_lock_aarch64_v1/observe.py", 8635, "7bde2434b7e971311c312d458342c8d189f045daeda1f81335fcfb0cc7f92d76"),
    ("hia/platform/worker_task_lock_aarch64_v1/owned.map", 126, "6fe6149f6a99bf5dc508349568cf183716df9d8e43a71f9be7bf41da1178b412"),
    ("hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld", 445, "f9ef7382ccca8a3e6235bc20d7ae21dff7c0da40f49b193722c5a8590cd74fd1"),
    ("hia/platform/worker_task_lock_aarch64_v1/static_binding.py", 16011, "b668b5bc978521ad0b266dad9870d9cad2512cb94f6d104c23658b4ca46d0567"),
    ("hia/platform/worker_task_lock_aarch64_v1/static_build.py", 16340, "8f56dd7355f53ab3be84cebff5a8e221d6408367383db8f93a0c90f70ee06b8b"),
    ("hia/platform/worker_task_lock_aarch64_v1/wide_path_binding.py", 8539, "935173659a67d463a8e7932f2221935116668915a7481a1ac6f891fc88bbc8ac"),
    ("hia/platform/worker_task_lock_aarch64_v1/worker_task_lock.h", 2953, "9f2f64e9c4bdaff456edf367ccdef0914f46060f2fd0fe601b8ffffb7b056c30"),
    ("hia/src/worker_agent/task_lock_path.hepta", 27965, "c0d62ef31b52830dd8a8921a2e285e0f962a11e70a4689ab499e0294b927ce60"),
    ("hia/toolchain-targets.lock.json", 734, "91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951"),
    ("hia/toolchain.lock.json", 221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    ("hia/tools/build_direct_target.py", 1559, "45883d9e93ce4d8e86af585465c35145812ed8d61ad6545108fd8240e3ffe417"),
    ("hia/tools/direct_target.py", 12500, "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8"),
    ("hia/tools/toolchain.py", 14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"),
    ("trillionnium/crates/trnm-worker-agent/Cargo.toml", 2121, "6cce2c72d451bc810113e218e66e684c641847dd4db23bd2a8b23a4a4f8dac37"),
    ("trillionnium/crates/trnm-worker-agent/build.rs", 22561, "3df732118aa591c0e61ae400ed523af75e51e9770a695412c33b1732af6a6e64"),
    ("trillionnium/crates/trnm-worker-agent/build_worker_task_lock_aarch64.rs", 4137, "def4592d2889ca1cc240d71855546943213000957a8163721a43236596ceea48"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml", 513, "7cdba1ca33306f72e7361dc85f15746f619277e50c98e7ce4c07028cc1f42edc"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/build.rs", 10326, "45b6b1b7ed1c9305562d75017cff16975e97a627eba926a7e6019c9fc9ed3ebb"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/src/task_lock.rs", 3762, "a656099ae97a6ca8d5b2ac4ef16b1aa4b9fd481a83b7efc2b3c728491bcd103f"),
    ("trillionnium/crates/trnm-worker-task-state-boundary/task_lock_aarch64_build.rs", 12198, "52e4b9b65048454389ad026e32d227c866ad9edb50eda2150f437aedc816a3c6"),
];
