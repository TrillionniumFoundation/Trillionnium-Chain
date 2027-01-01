//! Load only the published, source-bound ordinary Node HIA decisions.
use std::env;

const PROFILE: &str = "TRNM_MEMPOOL_DURABLE_PROFILE";

pub(crate) fn configure() {
    println!("cargo:rerun-if-env-changed={PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(mempool_durable_hia)");
    println!("cargo:rustc-check-cfg=cfg(trnm_tgc_direct_test_abi)");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "hia-mempool-durable-native"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires hia-mempool-durable-native"
    );
    #[cfg(feature = "hia-mempool-durable-native")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "hia-mempool-durable-native requires {PROFILE}=selfhost without fallback"
        );
        if !crate::current_source_route_v3::select("durable") {
            selected::configure();
        }
    }
}

#[cfg(feature = "hia-mempool-durable-native")]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };

    const MANIFEST: &str =
        "trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest";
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
        "hia/tests/native_support.py",
        "hia/tests/test_mempool_durable_batch.py",
        "hia/tests/test_mempool_durable_node_publication.py",
        "hia/tests/test_mempool_terminal_gc.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/ci/public_host_ci_observation.py",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-mempool/Cargo.toml",
        "trillionnium/crates/trnm-mempool/build.rs",
        "trillionnium/crates/trnm-mempool/durable_build.rs",
        "trillionnium/crates/trnm-mempool/src/lib.rs",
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
            "noncanonical durable source {relative}"
        );
        let before = fs::symlink_metadata(&path).expect("durable source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 << 20,
            "nonregular, multiply linked or oversized durable source {relative}"
        );
        let expected = file_identity(&before);
        let mut file = fs::File::open(&path).expect("open qualified durable pool source");
        assert_eq!(
            file_identity(&file.metadata().expect("opened durable source metadata")),
            expected,
            "durable source changed before read: {relative}"
        );
        let mut raw = Vec::new();
        file.by_ref()
            .take((16 << 20) + 1)
            .read_to_end(&mut raw)
            .expect("read qualified durable pool source");
        assert_eq!(
            raw.len() as u64,
            before.len(),
            "durable source extent changed: {relative}"
        );
        assert_eq!(
            file_identity(
                &file
                    .metadata()
                    .expect("final opened durable source metadata")
            ),
            expected,
            "opened durable source changed during read: {relative}"
        );
        assert_eq!(
            file_identity(&fs::symlink_metadata(&path).expect("final durable source metadata")),
            expected,
            "durable source path changed during read: {relative}"
        );
        raw
    }

    fn decode(raw: &[u8]) -> Vec<u8> {
        assert!(
            !raw.is_empty() && raw.len().is_multiple_of(2),
            "durable archive hex geometry"
        );
        raw.chunks_exact(2)
            .map(|pair| {
                let digit = |byte| match byte {
                    b'0'..=b'9' => byte - b'0',
                    b'a'..=b'f' => byte - b'a' + 10,
                    _ => panic!("noncanonical durable archive hex"),
                };
                (digit(pair[0]) << 4) | digit(pair[1])
            })
            .collect()
    }

    pub(super) fn configure() {
        assert_eq!(env::var("HOST").as_deref(), Ok("x86_64-unknown-linux-gnu"));
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu")
        );
        assert!(
            SOURCES.windows(2).all(|pair| pair[0] < pair[1]),
            "durable source roster order"
        );
        let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"))
            .join("../../..")
            .canonicalize()
            .expect("repository root");
        let manifest = read(&root, MANIFEST);
        let text = std::str::from_utf8(&manifest).expect("durable manifest UTF-8");
        assert!(
            !text.contains('\r'),
            "noncanonical durable manifest line ending"
        );
        let mut rows = text.lines();
        assert_eq!(rows.next(), Some("trnm-mempool-durable-selfhost-v1"));
        assert_eq!(
            rows.next(),
            Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
        );
        let archives = [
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
        ];
        let mut decoded = Vec::new();
        for (label, path, library, qualified_bytes, qualified_sha256) in archives {
            let archive = decode(&read(&root, path));
            assert_eq!(
                archive.len(),
                qualified_bytes,
                "durable qualified archive size changed: {label}"
            );
            assert_eq!(
                digest(&archive),
                qualified_sha256,
                "durable qualified archive identity changed: {label}"
            );
            assert_eq!(
                rows.next(),
                Some(format!("archive {label} {qualified_bytes} {qualified_sha256}").as_str()),
                "durable archive identity changed: {label}"
            );
            decoded.push((library, archive));
        }
        for relative in SOURCES {
            let data = read(&root, relative);
            assert_eq!(
                rows.next(),
                Some(format!("source {} {} {relative}", data.len(), digest(&data)).as_str()),
                "durable source binding changed: {relative}"
            );
        }
        assert!(
            rows.next().is_none() && text.ends_with('\n'),
            "durable manifest roster differs"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("out dir"));
        for (library, archive) in decoded {
            fs::write(output.join(format!("lib{library}.a")), archive)
                .expect("write qualified durable archive");
            println!("cargo:rustc-link-lib=static={library}");
        }
        println!("cargo:rustc-link-search=native={}", output.display());
        println!("cargo:rustc-cfg=mempool_durable_hia");
    }
}
