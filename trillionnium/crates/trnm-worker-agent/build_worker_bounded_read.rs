//! Select only the qualified exact bounded File reader on its reviewed Rust ABI.
use std::env;

const PROFILE: &str = "TRNM_WORKER_BOUNDED_READ_PROFILE";

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_bounded_read_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-env-changed=RUSTC");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "worker-bounded-read-candidate"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires worker-bounded-read-candidate"
    );
    #[cfg(feature = "worker-bounded-read-candidate")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "worker-bounded-read-candidate requires {PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        selected::configure();
        #[cfg(not(unix))]
        panic!("Worker bounded read requires Linux x86-64");
    }
}

#[cfg(all(unix, feature = "worker-bounded-read-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
        process::Command,
    };

    const MANIFEST: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.manifest";
    const ARCHIVE_HEX: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_bounded_read_exact_selfhost.hex";
    const ARCHIVE_BYTES: usize = 27300;
    const ARCHIVE_SHA256: &str = "e83ba5d137e7200c0154771fe8d305cc6157bd9ab5257530279dc3d7a4a02bfb";
    const COMPILER_SHA256: &str =
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";

    const SOURCES: &[&str] = &[
        "AGENTS.md",
        "config/portability-inventory-v1.json",
        "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
        "hia/components.json",
        "hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md",
        "hia/platform/worker_bounded_read_consumer_v1/__init__.py",
        "hia/platform/worker_bounded_read_consumer_v1/publish.py",
        "hia/platform/worker_bounded_read_consumer_v1/qualify.py",
        "hia/platform/worker_bounded_read_exact_v1/CONTRACT.md",
        "hia/platform/worker_bounded_read_exact_v1/__init__.py",
        "hia/platform/worker_bounded_read_exact_v1/adapter.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs",
        "hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs",
        "hia/platform/worker_bounded_read_exact_v1/linux_x64.S",
        "hia/platform/worker_bounded_read_exact_v1/native_build.py",
        "hia/platform/worker_bounded_read_exact_v1/qualify.py",
        "hia/platform/worker_bounded_read_exact_v1/step.hepta",
        "hia/tests/test_worker_bounded_read_consumer.py",
        "hia/tests/test_worker_bounded_read_exact_source.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/project-preflight.sh",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
    ];

    fn digest(bytes: &[u8]) -> String {
        format!("{:x}", Sha256::digest(bytes))
    }

    type FileIdentity = (u64, u64, u32, u64, u64, u32, u32, i64, i64, i64, i64);

    fn identity(metadata: &fs::Metadata) -> FileIdentity {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.mode(),
            metadata.nlink(),
            metadata.len(),
            metadata.uid(),
            metadata.gid(),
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
            "noncanonical Worker bounded read source"
        );
        let before = fs::symlink_metadata(&path).expect("Worker bounded read source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "Worker bounded read source is nonregular, multiply linked or oversized"
        );
        let expected_mode = if relative == "scripts/project-preflight.sh" {
            0o755
        } else {
            0o644
        };
        assert_eq!(
            before.mode() & 0o7777,
            expected_mode,
            "Worker bounded read source mode changed: {relative}"
        );
        let mut file = fs::File::open(&path).expect("Worker bounded read source open");
        assert_eq!(
            identity(&file.metadata().expect("Worker bounded read opened source")),
            identity(&before),
            "Worker bounded read source changed before read"
        );
        let mut bytes = Vec::new();
        file.by_ref()
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .expect("Worker bounded read source read");
        assert_eq!(
            bytes.len() as u64,
            before.len(),
            "Worker bounded read source extent changed"
        );
        assert_eq!(
            identity(
                &file
                    .metadata()
                    .expect("Worker bounded read source read metadata")
            ),
            identity(&before),
            "Worker bounded read source changed during read"
        );
        assert_eq!(
            identity(
                &fs::symlink_metadata(&path).expect("Worker bounded read source path metadata")
            ),
            identity(&before),
            "Worker bounded read source path changed during read"
        );
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "Worker bounded read source parent changed during read"
        );
        bytes
    }

    fn verify_rustc() {
        const COMMIT: &str = "59807616e1fa2540724bfbac14d7976d7e4a3860";
        let rustc = PathBuf::from(env::var_os("RUSTC").expect("selected actual Rust compiler"));
        assert_eq!(
            rustc.canonicalize().ok().as_deref(),
            Some(rustc.as_path()),
            "Worker bounded read requires the canonical actual Rust compiler"
        );
        let before = fs::symlink_metadata(&rustc).expect("actual Rust compiler metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.mode() & 0o111 != 0,
            "actual Rust compiler must be one executable regular file"
        );
        let held = fs::File::open(&rustc).expect("hold actual Rust compiler");
        assert_eq!(
            identity(&held.metadata().expect("held Rust compiler metadata")),
            identity(&before),
            "actual Rust compiler changed before invocation"
        );
        let version = Command::new(&rustc)
            .args(["--version", "--verbose"])
            .output()
            .expect("invoke actual Rust compiler version");
        assert!(
            version.status.success() && version.stderr.is_empty(),
            "actual Rust compiler version command failed"
        );
        let version = std::str::from_utf8(&version.stdout).expect("actual Rust version UTF-8");
        assert!(
            version.ends_with('\n') && !version.contains('\r'),
            "noncanonical actual Rust compiler version output"
        );
        for (key, expected) in [
            ("release: ", "release: 1.95.0".to_owned()),
            ("commit-hash: ", format!("commit-hash: {COMMIT}")),
            ("host: ", "host: x86_64-unknown-linux-gnu".to_owned()),
        ] {
            let fields: Vec<_> = version
                .lines()
                .filter(|line| line.starts_with(key))
                .collect();
            assert_eq!(
                fields.as_slice(),
                [expected.as_str()],
                "Worker bounded read requires the exact qualified Rust 1.95.0 commit and host"
            );
        }
        assert_eq!(
            identity(
                &held
                    .metadata()
                    .expect("held Rust compiler after invocation")
            ),
            identity(&before),
            "actual Rust compiler changed during invocation"
        );
        assert_eq!(
            identity(&fs::symlink_metadata(&rustc).expect("actual Rust compiler path")),
            identity(&before),
            "actual Rust compiler path changed during invocation"
        );
        assert_eq!(
            rustc.canonicalize().ok().as_deref(),
            Some(rustc.as_path()),
            "actual Rust compiler parent changed during invocation"
        );
    }

    pub(super) fn configure() {
        assert_eq!(
            env::var("HOST").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Worker bounded read host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Worker bounded read target"
        );
        verify_rustc();
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Worker repository root");
        let raw_manifest = read(root, MANIFEST);
        let manifest =
            std::str::from_utf8(&raw_manifest).expect("Worker bounded read manifest UTF-8");
        assert!(
            manifest.ends_with('\n') && !manifest.contains('\r'),
            "noncanonical Worker bounded read manifest line ending"
        );
        let rows: Vec<_> = manifest.split_terminator('\n').collect();
        assert_eq!(
            rows.len(),
            SOURCES.len() + 3,
            "Worker bounded read manifest roster differs"
        );
        assert_eq!(
            rows[0], "trnm-worker-bounded-read-selfhost-v1",
            "Worker bounded read manifest header"
        );
        assert_eq!(
            rows[1],
            format!("compiler {COMPILER_SHA256}"),
            "Worker bounded read compiler differs"
        );
        assert_eq!(
            rows[2],
            format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
            "Worker bounded read qualified archive identity changed"
        );
        for (relative, row) in SOURCES.iter().zip(&rows[3..]) {
            let source = read(root, relative);
            assert_eq!(
                *row,
                format!("source {} {} {relative}", source.len(), digest(&source)),
                "Worker bounded read source binding changed: {relative}"
            );
        }
        let encoded = read(root, ARCHIVE_HEX);
        assert_eq!(
            encoded.len(),
            ARCHIVE_BYTES * 2,
            "Worker bounded read archive hex geometry"
        );
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical Worker bounded read archive hex"),
        };
        let bytes: Vec<u8> = encoded
            .chunks_exact(2)
            .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
            .collect();
        assert_eq!(
            digest(&bytes),
            ARCHIVE_SHA256,
            "Worker bounded read qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Worker bounded read archive envelope"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Worker output directory"));
        let archive = output.join("libtrnm_worker_bounded_read_exact.a");
        fs::write(&archive, &bytes).expect("stage Worker bounded read archive");
        assert_eq!(
            fs::read(&archive).unwrap(),
            bytes,
            "Worker bounded read archive readback"
        );
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_worker_bounded_read_exact");
        println!("cargo::rustc-cfg=worker_bounded_read_hia");
    }
}
