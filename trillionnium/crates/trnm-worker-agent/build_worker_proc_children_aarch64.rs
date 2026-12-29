//! Select the explicitly requested, source-bound native AArch64 child parser.
use std::{env, ffi::OsStr};

const PROFILE: &str = "TRNM_WORKER_PROC_CHILDREN_PROFILE";

/// Every other value reaches the retained original selector.
pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_proc_children_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    #[cfg(not(feature = "worker-proc-children-candidate"))]
    {
        panic!("Worker ARM children requires worker-proc-children-candidate");
    }
    #[cfg(all(feature = "worker-proc-children-candidate", not(unix)))]
    {
        panic!("Worker ARM children requires native Linux AArch64");
    }
    #[cfg(all(feature = "worker-proc-children-candidate", unix))]
    {
        selected::configure();
        true
    }
}

#[cfg(all(unix, feature = "worker-proc-children-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };

    const MANIFEST: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_direct.manifest";
    const ARCHIVE_HEX: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_direct.hex";
    const ARCHIVE_BYTES: usize = 65424;
    const ARCHIVE_SHA256: &str = "b9a2f583fb32d8871c8244b2ccd61fda0cd7a4a890f86958058432af76e71720";
    const BACKEND_SHA256: &str = "d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c";

    const SOURCES: &[&str] = &[
        ".github/workflows/hia-worker-proc-children-v1.yml",
        "hia/components.json",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py",
        "hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py",
        "hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_aarch64_v1/__init__.py",
        "hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S",
        "hia/platform/worker_proc_children_aarch64_v1/abi_probe.c",
        "hia/platform/worker_proc_children_aarch64_v1/qualify.py",
        "hia/platform/worker_proc_children_aarch64_v1/static_build.py",
        "hia/platform/worker_proc_children_callable_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_callable_v1/binding.rs",
        "hia/platform/worker_proc_children_callable_v1/static_build.py",
        "hia/platform/worker_proc_children_callable_v1/worker_proc_children.h",
        "hia/platform/worker_proc_children_consumer_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_consumer_v1/binding.rs",
        "hia/platform/worker_proc_children_consumer_v1/coexist.py",
        "hia/platform/worker_proc_children_consumer_v1/publish.py",
        "hia/platform/worker_proc_children_consumer_v1/qualify.py",
        "hia/platform/worker_process_aarch64_v1/elf_binding.py",
        "hia/platform/worker_process_aarch64_v1/static_build.py",
        "hia/src/codec/json_primitives.hepta",
        "hia/src/worker_agent/audit_metadata_normalize.hepta",
        "hia/src/worker_agent/proc_children.hepta",
        "hia/src/worker_agent/proc_identity.hepta",
        "hia/tests/c_worker_proc_children_callable.c",
        "hia/tests/native_support.py",
        "hia/tests/rust_worker_proc_children.rs",
        "hia/tests/rust_worker_proc_children_callable.rs",
        "hia/tests/test_worker_proc_children.py",
        "hia/tests/test_worker_proc_children_aarch64_consumer.py",
        "hia/tests/test_worker_proc_children_callable.py",
        "hia/tests/test_worker_proc_children_coexist.py",
        "hia/tests/test_worker_proc_children_consumer.py",
        "hia/tests/test_worker_proc_identity.py",
        "hia/toolchain-targets.lock.json",
        "hia/toolchain.lock.json",
        "hia/tools/direct_target.py",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
    ];

    fn digest(bytes: &[u8]) -> String {
        format!("{:x}", Sha256::digest(bytes))
    }

    type FileIdentity = (u64, u64, u32, u64, u64, i64, i64, i64, i64);

    fn identity(metadata: &fs::Metadata) -> FileIdentity {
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
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "noncanonical Worker proc children source"
        );
        let before = fs::symlink_metadata(&path).expect("Worker proc children source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "Worker proc children source is nonregular, multiply linked or oversized"
        );
        let mut file = fs::File::open(&path).expect("Worker proc children source open");
        assert_eq!(
            identity(&file.metadata().expect("Worker proc children opened source")),
            identity(&before),
            "Worker proc children source changed before read"
        );
        let mut bytes = Vec::new();
        file.by_ref()
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .expect("Worker proc children source read");
        assert_eq!(
            bytes.len() as u64,
            before.len(),
            "Worker proc children source extent changed"
        );
        assert_eq!(
            identity(
                &file
                    .metadata()
                    .expect("Worker proc children source read metadata")
            ),
            identity(&before),
            "Worker proc children source changed during read"
        );
        assert_eq!(
            identity(
                &fs::symlink_metadata(&path).expect("Worker proc children source path metadata")
            ),
            identity(&before),
            "Worker proc children source path changed during read"
        );
        bytes
    }

    fn native_build_host() -> bool {
        cfg!(all(
            target_os = "linux",
            target_arch = "aarch64",
            target_endian = "little",
            target_pointer_width = "64"
        ))
    }

    pub(super) fn configure() {
        assert!(
            native_build_host(),
            "Worker ARM children requires an actual native Linux AArch64 build script"
        );
        assert_eq!(
            env::var("CARGO_CFG_TARGET_ENDIAN").as_deref(),
            Ok("little"),
            "Worker ARM children endian"
        );
        assert_eq!(
            env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref(),
            Ok("64"),
            "Worker ARM children pointer width"
        );
        assert_eq!(
            env::var("HOST").as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "Worker proc children host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "Worker proc children target"
        );
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Worker repository root");
        let raw_manifest = read(root, MANIFEST);
        let manifest =
            std::str::from_utf8(&raw_manifest).expect("Worker proc children manifest UTF-8");
        assert!(
            manifest.ends_with('\n') && !manifest.contains('\r'),
            "noncanonical Worker proc children manifest line ending"
        );
        let rows: Vec<_> = manifest.split_terminator('\n').collect();
        assert_eq!(
            rows.len(),
            SOURCES.len() + 3,
            "Worker proc children manifest roster differs"
        );
        assert_eq!(
            rows[0], "trnm-worker-proc-children-aarch64-direct-v1",
            "Worker proc children manifest header"
        );
        assert_eq!(
            rows[1],
            format!("backend {BACKEND_SHA256}"),
            "Worker proc children direct backend differs"
        );
        assert_eq!(
            rows[2],
            format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
            "Worker proc children qualified archive identity changed"
        );
        for (relative, row) in SOURCES.iter().zip(&rows[3..]) {
            let source = read(root, relative);
            assert_eq!(
                *row,
                format!("source {} {} {relative}", source.len(), digest(&source)),
                "Worker proc children source binding changed: {relative}"
            );
        }
        let encoded = read(root, ARCHIVE_HEX);
        assert_eq!(
            encoded.len(),
            ARCHIVE_BYTES * 2,
            "Worker proc children archive hex geometry"
        );
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical Worker proc children archive hex"),
        };
        let bytes: Vec<u8> = encoded
            .chunks_exact(2)
            .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
            .collect();
        assert_eq!(
            digest(&bytes),
            ARCHIVE_SHA256,
            "Worker proc children qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Worker proc children archive envelope"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Worker output directory"));
        let archive = output.join("libtrnm_worker_proc_children_hia.a");
        fs::write(&archive, &bytes).expect("stage Worker proc children archive");
        assert_eq!(
            fs::read(&archive).unwrap(),
            bytes,
            "Worker proc children archive readback"
        );
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_worker_proc_children_hia");
        println!("cargo::rustc-cfg=worker_proc_children_hia");
    }
}
