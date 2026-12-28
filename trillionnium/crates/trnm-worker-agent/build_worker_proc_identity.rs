//! Select only the qualified, source-bound ordinary Worker proc parser.
use std::env;

const PROFILE: &str = "TRNM_WORKER_PROC_IDENTITY_PROFILE";

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_proc_identity_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "worker-proc-identity-candidate"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires worker-proc-identity-candidate"
    );
    #[cfg(feature = "worker-proc-identity-candidate")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "worker-proc-identity-candidate requires {PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        selected::configure();
        #[cfg(not(unix))]
        panic!("Worker proc identity requires Linux x86-64");
    }
}

#[cfg(all(unix, feature = "worker-proc-identity-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };

    const MANIFEST: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest";
    const ARCHIVE_HEX: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.hex";
    const ARCHIVE_BYTES: usize = 21710;
    const ARCHIVE_SHA256: &str = "f886ac1792b80bdeb60d5cec836a8534c45812c777b29e07601867b4921ea24e";
    const COMPILER_SHA256: &str =
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";

    const SOURCES: &[&str] = &[
        ".github/workflows/hia-worker-proc-identity-v1.yml",
        "hia/components.json",
        "hia/platform/worker_proc_identity_callable_v1/CONTRACT.md",
        "hia/platform/worker_proc_identity_callable_v1/binding.rs",
        "hia/platform/worker_proc_identity_callable_v1/static_build.py",
        "hia/platform/worker_proc_identity_callable_v1/worker_proc_identity.h",
        "hia/platform/worker_proc_identity_consumer_v1/CONTRACT.md",
        "hia/platform/worker_proc_identity_consumer_v1/publish.py",
        "hia/platform/worker_proc_identity_consumer_v1/qualify.py",
        "hia/src/codec/json_primitives.hepta",
        "hia/src/worker_agent/audit_metadata_normalize.hepta",
        "hia/src/worker_agent/proc_identity.hepta",
        "hia/tests/c_worker_proc_identity_callable.c",
        "hia/tests/native_support.py",
        "hia/tests/rust_worker_proc_identity.rs",
        "hia/tests/rust_worker_proc_identity_callable.rs",
        "hia/tests/test_worker_proc_identity.py",
        "hia/tests/test_worker_proc_identity_callable.py",
        "hia/tests/test_worker_proc_identity_consumer.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_identity.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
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
            "noncanonical Worker proc identity source"
        );
        let before = fs::symlink_metadata(&path).expect("Worker proc identity source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "Worker proc identity source is nonregular, multiply linked or oversized"
        );
        let mut file = fs::File::open(&path).expect("Worker proc identity source open");
        assert_eq!(
            identity(&file.metadata().expect("Worker proc identity opened source")),
            identity(&before),
            "Worker proc identity source changed before read"
        );
        let mut bytes = Vec::new();
        file.by_ref()
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .expect("Worker proc identity source read");
        assert_eq!(
            bytes.len() as u64,
            before.len(),
            "Worker proc identity source extent changed"
        );
        assert_eq!(
            identity(
                &file
                    .metadata()
                    .expect("Worker proc identity source read metadata")
            ),
            identity(&before),
            "Worker proc identity source changed during read"
        );
        assert_eq!(
            identity(
                &fs::symlink_metadata(&path).expect("Worker proc identity source path metadata")
            ),
            identity(&before),
            "Worker proc identity source path changed during read"
        );
        bytes
    }

    pub(super) fn configure() {
        assert_eq!(
            env::var("HOST").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Worker proc identity host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Worker proc identity target"
        );
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Worker repository root");
        let raw_manifest = read(root, MANIFEST);
        let manifest =
            std::str::from_utf8(&raw_manifest).expect("Worker proc identity manifest UTF-8");
        assert!(
            manifest.ends_with('\n') && !manifest.contains('\r'),
            "noncanonical Worker proc identity manifest line ending"
        );
        let rows: Vec<_> = manifest.split_terminator('\n').collect();
        assert_eq!(
            rows.len(),
            SOURCES.len() + 3,
            "Worker proc identity manifest roster differs"
        );
        assert_eq!(
            rows[0], "trnm-worker-proc-identity-selfhost-v1",
            "Worker proc identity manifest header"
        );
        assert_eq!(
            rows[1],
            format!("compiler {COMPILER_SHA256}"),
            "Worker proc identity compiler differs"
        );
        assert_eq!(
            rows[2],
            format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
            "Worker proc identity qualified archive identity changed"
        );
        for (relative, row) in SOURCES.iter().zip(&rows[3..]) {
            let source = read(root, relative);
            assert_eq!(
                *row,
                format!("source {} {} {relative}", source.len(), digest(&source)),
                "Worker proc identity source binding changed: {relative}"
            );
        }
        let encoded = read(root, ARCHIVE_HEX);
        assert_eq!(
            encoded.len(),
            ARCHIVE_BYTES * 2,
            "Worker proc identity archive hex geometry"
        );
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical Worker proc identity archive hex"),
        };
        let bytes: Vec<u8> = encoded
            .chunks_exact(2)
            .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
            .collect();
        assert_eq!(
            digest(&bytes),
            ARCHIVE_SHA256,
            "Worker proc identity qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Worker proc identity archive envelope"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Worker output directory"));
        let archive = output.join("libtrnm_worker_proc_identity_hia.a");
        fs::write(&archive, &bytes).expect("stage Worker proc identity archive");
        assert_eq!(
            fs::read(&archive).unwrap(),
            bytes,
            "Worker proc identity archive readback"
        );
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_worker_proc_identity_hia");
        println!("cargo::rustc-cfg=worker_proc_identity_hia");
    }
}
