//! Explicit current source successor; the legacy loaders and manifests remain exact.
use std::env;
const PROFILE: &str = "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE";
pub(crate) fn profile() -> bool {
    println!("cargo:rerun-if-env-changed={PROFILE}");
    let Some(value) = env::var_os(PROFILE) else {
        return false;
    };
    assert_eq!(value, "typed-v2", "unknown current M05 source profile");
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
    const MANIFEST: &str = "trillionnium/crates/trnm-mempool/native/current_source_v2.manifest";
    const DELTA: &str = "trillionnium/crates/trnm-mempool/native/current_source_v2_delta.manifest";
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
        ("durable", "trillionnium/crates/trnm-mempool/Cargo.toml"),
        ("durable", "trillionnium/crates/trnm-mempool/build.rs"),
        (
            "durable",
            "trillionnium/crates/trnm-mempool/durable_build.rs",
        ),
        ("durable", "trillionnium/crates/trnm-mempool/src/lib.rs"),
        ("durable", "trillionnium/crates/trnm-pon-node/Cargo.toml"),
        ("qos", "hia/components.json"),
        ("qos", "trillionnium/crates/trnm-mempool/Cargo.toml"),
        ("qos", "trillionnium/crates/trnm-mempool/build.rs"),
        ("qos", "trillionnium/crates/trnm-mempool/src/lib.rs"),
        ("qos", "trillionnium/crates/trnm-pon-node/Cargo.toml"),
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
        "hia/src/mempool/TYPED_CURRENT_V2.md",
        "hia/src/mempool/TYPED_PHASES_V2.md",
        "hia/src/mempool/lane_quota.hepta",
        "hia/src/mempool/typed_phases_v2.hepta",
        "hia/tests/mempool_typed_phases_current_scope_v2.py",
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
        "hia/tools/mempool_typed_phases_current_route_v2.py",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/ci/public_host_ci_observation.py",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-mempool/Cargo.toml",
        "trillionnium/crates/trnm-mempool/build.rs",
        "trillionnium/crates/trnm-mempool/current_source_build.rs",
        "trillionnium/crates/trnm-mempool/durable_build.rs",
        "trillionnium/crates/trnm-mempool/native/current_source_v2_delta.manifest",
        "trillionnium/crates/trnm-mempool/native/current_source_v2_publish.py",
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

    fn legacy_sources(root: &Path) {
        let delta = read(root, DELTA);
        let text = std::str::from_utf8(&delta).expect("current M05 delta UTF-8");
        assert!(
            text.ends_with('\n') && !text.contains('\r'),
            "current M05 delta framing"
        );
        let mut rows = text.lines();
        assert_eq!(rows.next(), Some("trnm-mempool-current-source-delta-v2"));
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
        assert_eq!(rows.next(), Some("trnm-mempool-current-source-selfhost-v2"));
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
