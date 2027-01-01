//! Explicit M05 v3 source reader; original v2 and historical guards stay complete.
use std::env;
const PROFILE: &str = "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE";
pub(crate) fn profile() -> bool {
    println!("cargo:rerun-if-env-changed={PROFILE}");
    let Some(value) = env::var_os(PROFILE) else {
        return false;
    };
    assert_eq!(value, "typed-v3", "unknown current M05 source profile");
    #[cfg(not(any(
        feature = "hia-mempool-qos-native",
        feature = "hia-mempool-durable-native",
        feature = "hia-mempool-typed-metadata-native"
    )))]
    {
        panic!("current M05 source profile requires a native feature");
    }
    #[cfg(any(
        feature = "hia-mempool-qos-native",
        feature = "hia-mempool-durable-native",
        feature = "hia-mempool-typed-metadata-native"
    ))]
    {
        true
    }
}
#[cfg(any(
    feature = "hia-mempool-qos-native",
    feature = "hia-mempool-durable-native",
    feature = "hia-mempool-typed-metadata-native"
))]
pub(crate) fn select(label: &str) -> bool {
    if !profile() {
        return false;
    }
    selected::configure(label);
    true
}
#[cfg(any(
    feature = "hia-mempool-qos-native",
    feature = "hia-mempool-durable-native",
    feature = "hia-mempool-typed-metadata-native"
))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        collections::BTreeSet,
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };
    const MANIFEST: &str = "trillionnium/crates/trnm-mempool/native/current_source_v3.manifest";
    const DELTA: &str = "trillionnium/crates/trnm-mempool/native/current_source_v3_delta.manifest";
    const LEGACY: &[(&str, &str, &str)] = &[
        (
            "qos",
            "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest",
            "98c65e3a34142a9366df5857466af0e19d7f3fc23f9f569635fd5cfa8cbe082d",
        ),
        (
            "durable",
            "trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest",
            "d2e7f16e1eccf57d46e39eb93d80b1dfec569c5f890da27c83bf0afb69b726e1",
        ),
        (
            "typed",
            "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.manifest",
            "ee2c4f32475613842b0c4178349d0fab463ad66b4eeb4d0085df7bbbc4267312",
        ),
    ];
    const ALLOWED: &[(&str, &str)] = &[
        ("durable", "hia/components.json"),
        ("durable", "trillionnium/crates/trnm-mempool/Cargo.toml"),
        ("durable", "trillionnium/crates/trnm-mempool/build.rs"),
        (
            "durable",
            "trillionnium/crates/trnm-mempool/durable_build.rs",
        ),
        ("durable", "trillionnium/crates/trnm-mempool/src/lib.rs"),
        ("qos", "hia/components.json"),
        ("qos", "trillionnium/crates/trnm-mempool/Cargo.toml"),
        ("qos", "trillionnium/crates/trnm-mempool/build.rs"),
        ("qos", "trillionnium/crates/trnm-mempool/src/lib.rs"),
        ("qos", "trillionnium/crates/trnm-pon-node/Cargo.toml"),
        ("typed", "hia/components.json"),
        ("typed", "trillionnium/crates/trnm-mempool/build.rs"),
        (
            "typed",
            "trillionnium/crates/trnm-mempool/typed_metadata_build.rs",
        ),
    ];
    const SOURCES: &[&str] = &[
        "config/systemd/trnmponpublic.slice",
        "hia/components.json",
        "hia/platform/mempool_durable_batch_v1/README.md",
        "hia/platform/mempool_durable_batch_v1/abi.h",
        "hia/platform/mempool_durable_batch_v1/batch.hepta",
        "hia/platform/mempool_durable_batch_v1/build.py",
        "hia/platform/mempool_durable_batch_v1/c_abi.c",
        "hia/platform/mempool_durable_batch_v1/consumer.rs",
        "hia/platform/mempool_durable_batch_v1/consumer_tests.rs",
        "hia/platform/mempool_durable_batch_v1/corpus.py",
        "hia/platform/mempool_durable_batch_v1/original-binding.json",
        "hia/platform/mempool_durable_batch_v1/original-binding.rs",
        "hia/platform/mempool_durable_batch_v1/original-limits.rs",
        "hia/platform/mempool_durable_batch_v1/original-selection.rs",
        "hia/platform/mempool_durable_batch_v1/qualify.py",
        "hia/platform/mempool_durable_batch_v1/reference.py",
        "hia/platform/mempool_durable_node_v1/README.md",
        "hia/platform/mempool_durable_node_v1/publish.py",
        "hia/platform/mempool_durable_node_v1/qualify.py",
        "hia/platform/mempool_durable_node_v1/test_runner.py",
        "hia/platform/mempool_qos_consumer_v1/CONTRACT.md",
        "hia/platform/mempool_qos_consumer_v1/consumer_publish.py",
        "hia/platform/mempool_terminal_gc_v1/README.md",
        "hia/platform/mempool_terminal_gc_v1/bridge.h",
        "hia/platform/mempool_terminal_gc_v1/bridge.rs",
        "hia/platform/mempool_terminal_gc_v1/c_consumer.c",
        "hia/platform/mempool_terminal_gc_v1/c_fault_consumer.c",
        "hia/platform/mempool_terminal_gc_v1/decision.hepta",
        "hia/platform/mempool_terminal_gc_v1/fault_provider.c",
        "hia/platform/mempool_terminal_gc_v1/original_oracle.py",
        "hia/platform/mempool_terminal_gc_v1/rust_consumer.rs",
        "hia/platform/mempool_terminal_gc_v1/rust_fault_consumer.rs",
        "hia/platform/mempool_terminal_gc_v1/static_build.py",
        "hia/platform/worker_subreaper_current_v3/source-epoch.json",
        "hia/src/mempool/TYPED_CURRENT_V2.md",
        "hia/src/mempool/TYPED_CURRENT_V3.md",
        "hia/src/mempool/TYPED_PHASES_V2.md",
        "hia/src/mempool/lane_quota.hepta",
        "hia/src/mempool/typed_phases_v2.hepta",
        "hia/tests/mempool_current_source_epoch_v3.json",
        "hia/tests/mempool_current_source_epoch_v3.py",
        "hia/tests/mempool_current_source_epoch_v3_controls.py",
        "hia/tests/mempool_current_source_v3_cases.py",
        "hia/tests/mempool_typed_phases_current_route_v3_cases.py",
        "hia/tests/mempool_typed_phases_current_scope_v2.py",
        "hia/tests/mempool_typed_phases_current_scope_v3.py",
        "hia/tests/mempool_typed_phases_current_scope_v3_cases.py",
        "hia/tests/mempool_typed_phases_current_v3_cases.py",
        "hia/tests/native_support.py",
        "hia/tests/rust_mempool_pop_reference.rs",
        "hia/tests/rust_mempool_quota_reference.rs",
        "hia/tests/rust_mempool_snapshot_reference.rs",
        "hia/tests/rust_mempool_typed_metadata_v1_reference.rs",
        "hia/tests/rust_mempool_typed_phases_v2_reference.rs",
        "hia/tests/test_mempool_current_source_v2.py",
        "hia/tests/test_mempool_durable_batch.py",
        "hia/tests/test_mempool_durable_node_publication.py",
        "hia/tests/test_mempool_quota.py",
        "hia/tests/test_mempool_terminal_gc.py",
        "hia/tests/test_mempool_typed_metadata_v1.py",
        "hia/tests/test_mempool_typed_phases_current_route_v2.py",
        "hia/tests/test_mempool_typed_phases_current_scope_v2.py",
        "hia/tests/test_mempool_typed_phases_current_v2.py",
        "hia/tests/test_mempool_typed_phases_v2.py",
        "hia/toolchain.lock.json",
        "hia/tools/component_partition.py",
        "hia/tools/mempool_typed_phases_current_route_v2.py",
        "hia/tools/mempool_typed_phases_current_route_v3.py",
        "hia/tools/qualify.py",
        "hia/tools/qualify_components_ci.py",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/ci/public_host_ci_observation.py",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-mempool/Cargo.toml",
        "trillionnium/crates/trnm-mempool/build.rs",
        "trillionnium/crates/trnm-mempool/current_source_build.rs",
        "trillionnium/crates/trnm-mempool/current_source_build_v3.rs",
        "trillionnium/crates/trnm-mempool/current_source_route_v3.rs",
        "trillionnium/crates/trnm-mempool/durable_build.rs",
        "trillionnium/crates/trnm-mempool/native/current_source_v2.manifest",
        "trillionnium/crates/trnm-mempool/native/current_source_v2_delta.manifest",
        "trillionnium/crates/trnm-mempool/native/current_source_v2_publish.py",
        "trillionnium/crates/trnm-mempool/native/current_source_v3_delta.manifest",
        "trillionnium/crates/trnm-mempool/native/current_source_v3_publish.py",
        "trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest",
        "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest",
        "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_publish.py",
        "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.manifest",
        "trillionnium/crates/trnm-mempool/src/lib.rs",
        "trillionnium/crates/trnm-mempool/src/qos_native.rs",
        "trillionnium/crates/trnm-mempool/src/qos_native_tests.rs",
        "trillionnium/crates/trnm-mempool/src/typed_admission.rs",
        "trillionnium/crates/trnm-mempool/src/typed_metadata_native.rs",
        "trillionnium/crates/trnm-mempool/typed_metadata_build.rs",
        "trillionnium/crates/trnm-pon-node/Cargo.toml",
        "trillionnium/crates/trnm-pon-node/src/error.rs",
        "trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs",
        "trillionnium/crates/trnm-pon-node/src/lib.rs",
        "trillionnium/crates/trnm-pon-node/src/mining.rs",
        "trillionnium/crates/trnm-pon-node/src/pool_reconcile_control_tests.rs",
        "trillionnium/crates/trnm-pon-node/src/pool_run_control_tests.rs",
        "trillionnium/crates/trnm-pon-node/src/store/mempool.rs",
        "trillionnium/crates/trnm-pon-node/src/store/mempool_durable_tests.rs",
        "trillionnium/crates/trnm-pon-node/tests/local_mempool.rs",
        "trillionnium/crates/trnm-pon-node/tests/pool_mining.rs",
        "trillionnium/crates/trnm-pon-node/tests/public_pool_cli.rs",
        "trillionnium/crates/trnm-pon-node/tests/public_pool_v3.rs",
        "trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs",
    ];
    fn digest(data: &[u8]) -> String {
        format!("{:x}", Sha256::digest(data))
    }

    type FileIdentity = (u64, u64, u32, u64, u64, i64, i64, i64, i64);

    fn file_identity(metadata: &fs::Metadata) -> FileIdentity {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.mode(),
            metadata.nlink(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        )
    }

    fn read(root: &Path, relative: &str) -> Vec<u8> {
        let path = root.join(relative);
        println!("cargo:rerun-if-changed={}", path.display());
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "noncanonical typed metadata source {relative}"
        );
        let before = fs::symlink_metadata(&path).expect("typed metadata source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 << 20,
            "nonregular, multiply linked or oversized typed metadata source {relative}"
        );
        let expected = file_identity(&before);
        let mut file = fs::File::open(&path).expect("open qualified typed metadata pool source");
        assert_eq!(
            file_identity(
                &file
                    .metadata()
                    .expect("opened typed metadata source metadata")
            ),
            expected,
            "typed metadata source changed before read: {relative}"
        );
        let mut raw = Vec::new();
        file.by_ref()
            .take((16 << 20) + 1)
            .read_to_end(&mut raw)
            .expect("read qualified typed metadata pool source");
        assert_eq!(
            raw.len() as u64,
            before.len(),
            "typed metadata source extent changed: {relative}"
        );
        assert_eq!(
            file_identity(
                &file
                    .metadata()
                    .expect("final opened typed metadata source metadata")
            ),
            expected,
            "opened typed metadata source changed during read: {relative}"
        );
        assert_eq!(
            file_identity(
                &fs::symlink_metadata(&path).expect("final typed metadata source metadata")
            ),
            expected,
            "typed metadata source path changed during read: {relative}"
        );
        raw
    }

    fn decode(raw: &[u8]) -> Vec<u8> {
        assert!(
            !raw.is_empty() && raw.len().is_multiple_of(2),
            "typed metadata archive hex geometry"
        );
        raw.chunks_exact(2)
            .map(|pair| {
                let digit = |byte| match byte {
                    b'0'..=b'9' => byte - b'0',
                    b'a'..=b'f' => byte - b'a' + 10,
                    _ => panic!("noncanonical typed metadata archive hex"),
                };
                (digit(pair[0]) << 4) | digit(pair[1])
            })
            .collect()
    }

    fn replace_epoch_once(raw: Vec<u8>, before: &[u8], after: &[u8]) -> Vec<u8> {
        assert!(!before.is_empty(), "empty M05 v3 source edit");
        let offsets: Vec<_> = raw
            .windows(before.len())
            .enumerate()
            .filter_map(|(index, bytes)| (bytes == before).then_some(index))
            .collect();
        assert_eq!(offsets.len(), 1, "M05 v3 source edit occurrence differs");
        let offset = offsets[0];
        let mut result = Vec::with_capacity(raw.len() - before.len() + after.len());
        result.extend_from_slice(&raw[..offset]);
        result.extend_from_slice(after);
        result.extend_from_slice(&raw[offset + before.len()..]);
        result
    }

    fn source_epoch(root: &Path) {
        let relation = read(root, "hia/tests/mempool_current_source_epoch_v3.json");
        assert_eq!(
            (relation.len(), digest(&relation).as_str()),
            (
                25779,
                "841c7b3605c75b69853dcee8c321aab27714745d49d5733b0f7fdd71e6e26a2f"
            ),
            "M05 v3 complete relation changed"
        );
        let shared = read(
            root,
            "hia/platform/worker_subreaper_current_v3/source-epoch.json",
        );
        assert_eq!(
            (shared.len(), digest(&shared).as_str()),
            (
                1229,
                "4029cf62f8cfd37cc60c8c1732eb188f9cb4074838ef2ba8f1c5387373eaab9d"
            ),
            "M05 v3 shared registry relation changed"
        );
        let current_registry = read(root, "hia/components.json");
        assert_eq!(
            (current_registry.len(), digest(&current_registry).as_str()),
            (
                1101641,
                "855b64538907ec0eaea20d8edc5ac80b03956a1e5c65e3298d15f7a6cbfd6a35"
            ),
            "M05 v3 registry successor changed"
        );
        let mut restored_registry = current_registry.clone();
        restored_registry = replace_epoch_once(restored_registry, b"hepta\": [],\n    \"platform/confirmation_query_v1/query.hepta\": [],\n    \"platform/oracle_observed_outcome_callable_v1/entry.hepta\": []\n  },\n  \"schema\": \"trnm.hia.component-includes.v1\"\n}\n", b"hepta\": [],\n    \"platform/confirmation_query_v1/query.hepta\": []\n  },\n  \"schema\": \"trnm.hia.component-includes.v1\"\n}\n");
        assert_eq!(
            (restored_registry.len(), digest(&restored_registry).as_str()),
            (
                1101573,
                "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"
            ),
            "M05 v3 complete registry inverse changed"
        );
        {
            let current = read(root, "trillionnium/crates/trnm-mempool/build.rs");
            assert_eq!(
                (current.len(), digest(&current).as_str()),
                (
                    5194,
                    "bdb6a3ba445139456502ab01761845996b876b1c682b0d322844d65c0f129640"
                ),
                "Complete current M05 v3 selector source required"
            );
            let mut restored = current.clone();
            restored = replace_epoch_once(
                restored,
                b"crate::current_source_route_v3::select(\"qos\")",
                b"crate::current_source_build::select(\"qos\")",
            );
            restored = replace_epoch_once(
                restored,
                b"    current_source_route_v3::profile();\n",
                b"    current_source_build::profile();\n",
            );
            restored = replace_epoch_once(restored, b"mod current_source_build;\nmod current_source_build_v3;\nmod current_source_route_v3;\n", b"mod current_source_build;\n");
            assert_eq!(
                (restored.len(), digest(&restored).as_str()),
                (
                    5130,
                    "7f457b0ffd67867ab72eb95830b34af1233fc87f667ddc6e126a71e6429839a2"
                ),
                "M05 v3 complete caller inverse differs"
            );
            let marker = b"mod selected {";
            let current_start = current
                .windows(marker.len())
                .position(|bytes| bytes == marker)
                .expect("current selected guard");
            let old_start = restored
                .windows(marker.len())
                .position(|bytes| bytes == marker)
                .expect("retained selected guard");
            assert_eq!(
                &current[current_start..],
                &restored[old_start..],
                "Retained M05 selected guard bytes changed"
            );
            assert_eq!(
                (
                    current.len() - current_start,
                    digest(&current[current_start..]).as_str()
                ),
                (
                    4096,
                    "ee250ea2a81edb5c91381bda1e8f1e72ff661fddbbb4212683b6853b553470e6"
                ),
                "Retained M05 selected guard body changed"
            );
        }
        {
            let current = read(root, "trillionnium/crates/trnm-mempool/durable_build.rs");
            assert_eq!(
                (current.len(), digest(&current).as_str()),
                (
                    11069,
                    "a6c0d0c84da514249d3f539d83b46e8ab306d1f685ebc71ccc3f1782381fb1d3"
                ),
                "Complete current M05 v3 selector source required"
            );
            let mut restored = current.clone();
            restored = replace_epoch_once(
                restored,
                b"crate::current_source_route_v3::select(\"durable\")",
                b"crate::current_source_build::select(\"durable\")",
            );
            assert_eq!(
                (restored.len(), digest(&restored).as_str()),
                (
                    11066,
                    "c3da241fd7bced110690bd9277652182758d83325d5f719ddc2ae15a1193a69c"
                ),
                "M05 v3 complete caller inverse differs"
            );
            let marker = b"mod selected {";
            let current_start = current
                .windows(marker.len())
                .position(|bytes| bytes == marker)
                .expect("current selected guard");
            let old_start = restored
                .windows(marker.len())
                .position(|bytes| bytes == marker)
                .expect("retained selected guard");
            assert_eq!(
                &current[current_start..],
                &restored[old_start..],
                "Retained M05 selected guard bytes changed"
            );
            assert_eq!(
                (
                    current.len() - current_start,
                    digest(&current[current_start..]).as_str()
                ),
                (
                    10091,
                    "bc63756a34d1862cf753f7dc35c71e48ca301612e70a98429de2df840e68ada3"
                ),
                "Retained M05 selected guard body changed"
            );
        }
        {
            let current = read(
                root,
                "trillionnium/crates/trnm-mempool/typed_metadata_build.rs",
            );
            assert_eq!(
                (current.len(), digest(&current).as_str()),
                (
                    7640,
                    "9f8e3ee9fe3df1a2735fd185950b3492e6af83a0dd497d33da953bef01192be6"
                ),
                "Complete current M05 v3 selector source required"
            );
            let mut restored = current.clone();
            restored = replace_epoch_once(
                restored,
                b"crate::current_source_route_v3::select(\"typed\")",
                b"crate::current_source_build::select(\"typed\")",
            );
            assert_eq!(
                (restored.len(), digest(&restored).as_str()),
                (
                    7637,
                    "5c92044d5a969ff851de12ed617f5ead573438abc12c1eabdc7fa702add46e3c"
                ),
                "M05 v3 complete caller inverse differs"
            );
            let marker = b"mod selected {";
            let current_start = current
                .windows(marker.len())
                .position(|bytes| bytes == marker)
                .expect("current selected guard");
            let old_start = restored
                .windows(marker.len())
                .position(|bytes| bytes == marker)
                .expect("retained selected guard");
            assert_eq!(
                &current[current_start..],
                &restored[old_start..],
                "Retained M05 selected guard bytes changed"
            );
            assert_eq!(
                (
                    current.len() - current_start,
                    digest(&current[current_start..]).as_str()
                ),
                (
                    6683,
                    "967e1fe508daa7ecdccf540d33c8728054952b30adcea1eb7a7b3e9a3d953b13"
                ),
                "Retained M05 selected guard body changed"
            );
        }
        {
            let inherited_case = read(root, "hia/tests/mempool_typed_phases_current_v3_cases.py");
            assert_eq!(
                (inherited_case.len(), digest(&inherited_case).as_str()),
                (
                    10742,
                    "17f9ea7c0a9d662fbf9a3653390cb9e9a5355101ab3e23111898e0e4a9aef9f7"
                ),
                "Complete inherited M05 case source changed"
            );
        }
        {
            let inherited_case = read(root, "hia/tests/mempool_current_source_v3_cases.py");
            assert_eq!(
                (inherited_case.len(), digest(&inherited_case).as_str()),
                (
                    12479,
                    "e602371982a9e54b348c00b0176b3d3d7ae56ff04e9c6a9282f11a9bb609a0ad"
                ),
                "Complete inherited M05 case source changed"
            );
        }
        {
            let inherited_case = read(
                root,
                "hia/tests/mempool_typed_phases_current_scope_v3_cases.py",
            );
            assert_eq!(
                (inherited_case.len(), digest(&inherited_case).as_str()),
                (
                    6623,
                    "01fc0c6d140a480594b090d556812f1171dc9929b59a117af21210c46d725b2b"
                ),
                "Complete inherited M05 case source changed"
            );
        }
        {
            let inherited_case = read(
                root,
                "hia/tests/mempool_typed_phases_current_route_v3_cases.py",
            );
            assert_eq!(
                (inherited_case.len(), digest(&inherited_case).as_str()),
                (
                    12690,
                    "8b68fabd05385756c2396cf67f374ce0a5c066e141de0baf773d0d73e84861ac"
                ),
                "Complete inherited M05 case source changed"
            );
        }
        let original_manifest = read(
            root,
            "trillionnium/crates/trnm-mempool/native/current_source_v2.manifest",
        );
        assert_eq!(
            (original_manifest.len(), digest(&original_manifest).as_str()),
            (
                11996,
                "103c51a9d03110c70552509f95247aab8c9eda7527c3e94c57768f274f58b80e"
            ),
            "Complete retained M05 v2 publication changed"
        );
        let original_text = std::str::from_utf8(&original_manifest).expect("retained M05 v2 UTF-8");
        let mut original_names = BTreeSet::new();
        for row in original_text
            .lines()
            .filter(|line| line.starts_with("source "))
        {
            let parts: Vec<_> = row.split(' ').collect();
            assert_eq!(parts.len(), 4, "retained current M05 source row");
            let name = parts[3];
            assert!(
                original_names.insert(name) && SOURCES.contains(&name),
                "retained M05 source roster changed"
            );
            let current = read(root, name);
            let current_size = current.len().to_string();
            let current_sha = digest(&current);
            match name {
                "hia/components.json" => {
                    assert_eq!(
                        (parts[1], parts[2]),
                        (
                            "1101573",
                            "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"
                        ),
                        "M05 v3 source predecessor changed"
                    );
                    assert_eq!(
                        (current_size.as_str(), current_sha.as_str()),
                        (
                            "1101641",
                            "855b64538907ec0eaea20d8edc5ac80b03956a1e5c65e3298d15f7a6cbfd6a35"
                        ),
                        "M05 v3 source successor changed"
                    );
                }
                "trillionnium/crates/trnm-mempool/build.rs" => {
                    assert_eq!(
                        (parts[1], parts[2]),
                        (
                            "5130",
                            "7f457b0ffd67867ab72eb95830b34af1233fc87f667ddc6e126a71e6429839a2"
                        ),
                        "M05 v3 source predecessor changed"
                    );
                    assert_eq!(
                        (current_size.as_str(), current_sha.as_str()),
                        (
                            "5194",
                            "bdb6a3ba445139456502ab01761845996b876b1c682b0d322844d65c0f129640"
                        ),
                        "M05 v3 source successor changed"
                    );
                }
                "trillionnium/crates/trnm-mempool/durable_build.rs" => {
                    assert_eq!(
                        (parts[1], parts[2]),
                        (
                            "11066",
                            "c3da241fd7bced110690bd9277652182758d83325d5f719ddc2ae15a1193a69c"
                        ),
                        "M05 v3 source predecessor changed"
                    );
                    assert_eq!(
                        (current_size.as_str(), current_sha.as_str()),
                        (
                            "11069",
                            "a6c0d0c84da514249d3f539d83b46e8ab306d1f685ebc71ccc3f1782381fb1d3"
                        ),
                        "M05 v3 source successor changed"
                    );
                }
                "trillionnium/crates/trnm-mempool/typed_metadata_build.rs" => {
                    assert_eq!(
                        (parts[1], parts[2]),
                        (
                            "7637",
                            "5c92044d5a969ff851de12ed617f5ead573438abc12c1eabdc7fa702add46e3c"
                        ),
                        "M05 v3 source predecessor changed"
                    );
                    assert_eq!(
                        (current_size.as_str(), current_sha.as_str()),
                        (
                            "7640",
                            "9f8e3ee9fe3df1a2735fd185950b3492e6af83a0dd497d33da953bef01192be6"
                        ),
                        "M05 v3 source successor changed"
                    );
                }
                _ => assert_eq!(
                    (parts[1], parts[2]),
                    (current_size.as_str(), current_sha.as_str()),
                    "Retained M05 v2 source changed outside exact epoch: {name}"
                ),
            }
        }
        assert_eq!(
            original_names.len(),
            91,
            "Complete retained M05 v2 source domain differs"
        );
    }

    fn legacy_sources(root: &Path) {
        let delta = read(root, DELTA);
        let text = std::str::from_utf8(&delta).expect("current M05 delta UTF-8");
        assert!(
            text.ends_with('\n') && !text.contains('\r'),
            "current M05 delta framing"
        );
        let mut rows = text.lines();
        assert_eq!(rows.next(), Some("trnm-mempool-current-source-delta-v3"));
        let deltas: Vec<Vec<&str>> = rows.map(|row| row.split(' ').collect()).collect();
        assert!(
            deltas.iter().all(|row| row.len() == 7 && row[0] == "delta"),
            "current M05 delta geometry"
        );
        let allowed: BTreeSet<_> = ALLOWED.iter().copied().collect();
        let supplied: BTreeSet<_> = deltas.iter().map(|row| (row[1], row[6])).collect();
        assert_eq!(allowed, supplied, "current M05 finite delta roster");
        assert_eq!(deltas.len(), supplied.len(), "current M05 duplicate delta");
        let mut used = BTreeSet::new();
        for (label, path, expected) in LEGACY {
            let old = read(root, path);
            assert_eq!(
                digest(&old),
                *expected,
                "retained M05 legacy manifest changed"
            );
            for row in std::str::from_utf8(&old)
                .expect("legacy manifest UTF-8")
                .lines()
                .filter(|row| row.starts_with("source "))
            {
                let parts: Vec<_> = row.split(' ').collect();
                assert_eq!(parts.len(), 4, "retained source row");
                let relative = parts[3];
                let now = read(root, relative);
                let size = now.len().to_string();
                let sha = digest(&now);
                if let Some(change) = deltas
                    .iter()
                    .find(|entry| entry[1] == *label && entry[6] == relative)
                {
                    assert_eq!(
                        (change[2], change[3]),
                        (parts[1], parts[2]),
                        "current M05 delta predecessor"
                    );
                    assert_eq!(
                        (change[4], change[5]),
                        (size.as_str(), sha.as_str()),
                        "current M05 delta successor"
                    );
                    assert_ne!(
                        (change[2], change[3]),
                        (change[4], change[5]),
                        "current M05 redundant delta"
                    );
                    used.insert((*label, relative.to_owned()));
                } else {
                    assert_eq!(
                        (parts[1], parts[2]),
                        (size.as_str(), sha.as_str()),
                        "unadmitted current M05 source delta: {relative}"
                    );
                }
            }
        }
        assert_eq!(used.len(), deltas.len(), "current M05 unused delta");
        source_epoch(root);
    }

    pub(super) fn configure(selection: &str) {
        assert_eq!(env::var("HOST").as_deref(), Ok("x86_64-unknown-linux-gnu"));
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu")
        );
        assert!(
            ["qos", "durable", "typed"].contains(&selection),
            "current M05 selection"
        );
        let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"))
            .join("../../..")
            .canonicalize()
            .expect("repository root");
        legacy_sources(&root);
        let manifest = read(&root, MANIFEST);
        let text = std::str::from_utf8(&manifest).expect("current manifest UTF-8");
        assert!(
            text.ends_with('\n') && !text.contains('\r'),
            "current M05 manifest framing"
        );
        let mut rows = text.lines();
        assert_eq!(rows.next(), Some("trnm-mempool-current-source-selfhost-v3"));
        assert_eq!(
            rows.next(),
            Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
        );
        let products = [
            (
                "qos",
                "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.hex",
                "trnm_mempool_qos_selfhost",
                17390,
                "ace3e82a8b553b340c131fdcbebed8165ec0d8730c21ede3fe46cfcf42b6a58e",
            ),
            (
                "batch",
                "trillionnium/crates/trnm-mempool/native/mempool_durable_batch_selfhost.hex",
                "trnm_mempool_durable_batch_v1",
                25122,
                "03f7dbdebc7a10b27063c5506239517b7f631af28629fb4e4ff30bdd4c8e2fe4",
            ),
            (
                "gc",
                "trillionnium/crates/trnm-mempool/native/mempool_terminal_gc_selfhost.hex",
                "trnm_mempool_terminal_gc_selfhost",
                19168,
                "ac4c2a64673a9f4cbef052cd62a7a23a845fa7b2c88bd7ad989fa47ca94aaa2d",
            ),
            (
                "typed",
                "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.hex",
                "trnm_mempool_typed_phases_v2",
                10302,
                "33ccc46c7d66171db69a9eba2aa23490ca11318a8eeba4cffa3b1445df15c2c5",
            ),
        ];
        let mut linked = Vec::new();
        for (label, path, library, size, sha) in products {
            let archive = decode(&read(&root, path));
            assert_eq!(
                (archive.len(), digest(&archive).as_str()),
                (size, sha),
                "current M05 qualified archive changed"
            );
            assert_eq!(
                rows.next(),
                Some(format!("archive {label} {size} {sha}").as_str()),
                "current M05 archive manifest differs"
            );
            if label == selection || selection == "durable" && ["batch", "gc"].contains(&label) {
                linked.push((library, archive));
            }
        }
        for relative in SOURCES {
            let data = read(&root, relative);
            assert_eq!(
                rows.next(),
                Some(format!("source {} {} {relative}", data.len(), digest(&data)).as_str()),
                "current M05 source binding changed: {relative}"
            );
        }
        assert!(rows.next().is_none(), "current M05 manifest roster differs");
        let out = PathBuf::from(env::var_os("OUT_DIR").expect("out dir"));
        for (library, archive) in linked {
            fs::write(out.join(format!("lib{library}.a")), archive)
                .expect("write current M05 archive");
            println!("cargo:rustc-link-lib=static={library}");
        }
        println!("cargo:rustc-link-search=native={}", out.display());
        let cfg = match selection {
            "qos" => "mempool_qos_hia",
            "durable" => "mempool_durable_hia",
            "typed" => "mempool_typed_metadata_hia",
            _ => unreachable!(),
        };
        println!("cargo:rustc-cfg={cfg}");
    }
}
