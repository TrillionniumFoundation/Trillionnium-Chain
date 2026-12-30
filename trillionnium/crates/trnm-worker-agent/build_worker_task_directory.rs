//! Select only the qualified exact task directory iterator on its reviewed Rust ABI.
use std::env;

const PROFILE: &str = "TRNM_WORKER_TASK_DIRECTORY_PROFILE";

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_task_directory_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-env-changed=RUSTC");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "worker-task-directory-candidate"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires worker-task-directory-candidate"
    );
    #[cfg(feature = "worker-task-directory-candidate")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "worker-task-directory-candidate requires {PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        selected::configure();
        #[cfg(not(unix))]
        panic!("Worker task directory requires Linux x86-64");
    }
}

#[cfg(all(unix, feature = "worker-task-directory-candidate"))]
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
        "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.manifest";
    const ARCHIVE_HEX: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.hex";
    include!("native/worker_task_directory_binding.rs");
    const COMPILER_SHA256: &str =
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";

    const SOURCES: &[&str] = &[
        ".github/workflows/hia-worker-proc-children-v1.yml",
        "AGENTS.md",
        "config/portability-inventory-v1.json",
        "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
        "hia/components.json",
        "hia/platform/node_directory_names_v1/CONTRACT.md",
        "hia/platform/node_directory_names_v1/linux_x64.S",
        "hia/platform/node_directory_names_v1/step.hepta",
        "hia/platform/worker_proc_children_callable_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_callable_v1/binding.rs",
        "hia/platform/worker_proc_children_callable_v1/static_build.py",
        "hia/platform/worker_proc_children_callable_v1/worker_proc_children.h",
        "hia/platform/worker_proc_children_consumer_v1/CONTRACT.md",
        "hia/platform/worker_proc_children_consumer_v1/binding.rs",
        "hia/platform/worker_proc_children_consumer_v1/coexist.py",
        "hia/platform/worker_proc_children_consumer_v1/publish.py",
        "hia/platform/worker_proc_children_consumer_v1/qualify.py",
        "hia/platform/worker_task_directory_consumer_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_consumer_v1/__init__.py",
        "hia/platform/worker_task_directory_consumer_v1/coexist.py",
        "hia/platform/worker_task_directory_consumer_v1/contract.py",
        "hia/platform/worker_task_directory_consumer_v1/directory.rs",
        "hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs",
        "hia/platform/worker_task_directory_consumer_v1/native_build.py",
        "hia/platform/worker_task_directory_consumer_v1/publish.py",
        "hia/platform/worker_task_directory_consumer_v1/qualify.py",
        "hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py",
        "hia/platform/worker_task_directory_consumer_v1/source-transition.json",
        "hia/src/codec/json_primitives.hepta",
        "hia/src/worker_agent/audit_metadata_normalize.hepta",
        "hia/src/worker_agent/proc_children.hepta",
        "hia/src/worker_agent/proc_identity.hepta",
        "hia/tests/__init__.py",
        "hia/tests/c_worker_proc_children_callable.c",
        "hia/tests/native_support.py",
        "hia/tests/node_directory_names_native.rs",
        "hia/tests/node_directory_names_step.c",
        "hia/tests/node_directory_names_transport.c",
        "hia/tests/node_directory_names_wrapper.rs",
        "hia/tests/rust_worker_proc_children.rs",
        "hia/tests/rust_worker_proc_children_callable.rs",
        "hia/tests/test_worker_proc_children.py",
        "hia/tests/test_worker_proc_children_callable.py",
        "hia/tests/test_worker_proc_children_coexist.py",
        "hia/tests/test_worker_proc_children_consumer.py",
        "hia/tests/test_worker_task_directory_consumer.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/project-preflight.sh",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs",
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
            "noncanonical Worker task directory source"
        );
        let before = fs::symlink_metadata(&path).expect("Worker task directory source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "Worker task directory source is nonregular, multiply linked or oversized"
        );
        let expected_mode = if relative == "scripts/project-preflight.sh" {
            0o755
        } else {
            0o644
        };
        assert_eq!(
            before.mode() & 0o7777,
            expected_mode,
            "Worker task directory source mode changed: {relative}"
        );
        let mut file = fs::File::open(&path).expect("Worker task directory source open");
        assert_eq!(
            identity(
                &file
                    .metadata()
                    .expect("Worker task directory opened source")
            ),
            identity(&before),
            "Worker task directory source changed before read"
        );
        let mut bytes = Vec::new();
        file.by_ref()
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .expect("Worker task directory source read");
        assert_eq!(
            bytes.len() as u64,
            before.len(),
            "Worker task directory source extent changed"
        );
        assert_eq!(
            identity(
                &file
                    .metadata()
                    .expect("Worker task directory source read metadata")
            ),
            identity(&before),
            "Worker task directory source changed during read"
        );
        assert_eq!(
            identity(
                &fs::symlink_metadata(&path).expect("Worker task directory source path metadata")
            ),
            identity(&before),
            "Worker task directory source path changed during read"
        );
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "Worker task directory source parent changed during read"
        );
        bytes
    }

    fn verify_rustc() {
        const COMMIT: &str = "59807616e1fa2540724bfbac14d7976d7e4a3860";
        let rustc = PathBuf::from(env::var_os("RUSTC").expect("selected actual Rust compiler"));
        assert_eq!(
            rustc.canonicalize().ok().as_deref(),
            Some(rustc.as_path()),
            "Worker task directory requires the canonical actual Rust compiler"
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
                "Worker task directory requires the exact qualified Rust 1.95.0 commit and host"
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
            "Worker task directory host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Worker task directory target"
        );
        verify_rustc();
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Worker repository root");
        let raw_manifest = read(root, MANIFEST);
        assert_eq!(
            raw_manifest.len(),
            MANIFEST_BYTES,
            "task-directory complete manifest extent"
        );
        assert_eq!(
            digest(&raw_manifest),
            MANIFEST_SHA256,
            "task-directory complete manifest binding"
        );
        let manifest =
            std::str::from_utf8(&raw_manifest).expect("Worker task directory manifest UTF-8");
        assert!(
            manifest.ends_with('\n') && !manifest.contains('\r'),
            "noncanonical Worker task directory manifest line ending"
        );
        let rows: Vec<_> = manifest.split_terminator('\n').collect();
        assert_eq!(
            rows.len(),
            SOURCES.len() + 3,
            "Worker task directory manifest roster differs"
        );
        assert_eq!(
            rows[0], "trnm-worker-task-directory-selfhost-v1",
            "Worker task directory manifest header"
        );
        assert_eq!(
            rows[1],
            format!("compiler {COMPILER_SHA256}"),
            "Worker task directory compiler differs"
        );
        assert_eq!(
            rows[2],
            format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
            "Worker task directory qualified archive identity changed"
        );
        for (relative, row) in SOURCES.iter().zip(&rows[3..]) {
            let source = read(root, relative);
            assert_eq!(
                *row,
                format!("source {} {} {relative}", source.len(), digest(&source)),
                "Worker task directory source binding changed: {relative}"
            );
        }
        let encoded = read(root, ARCHIVE_HEX);
        assert_eq!(
            encoded.len(),
            ARCHIVE_BYTES * 2,
            "Worker task directory archive hex geometry"
        );
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical Worker task directory archive hex"),
        };
        let bytes: Vec<u8> = encoded
            .chunks_exact(2)
            .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
            .collect();
        assert_eq!(
            digest(&bytes),
            ARCHIVE_SHA256,
            "Worker task directory qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Worker task directory archive envelope"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Worker output directory"));
        let archive = output.join("libtrnm_worker_task_directory.a");
        if archive.exists() {
            assert_eq!(
                read(&output, "libtrnm_worker_task_directory.a"),
                bytes,
                "existing owned task-directory archive differs"
            );
        } else {
            use std::io::Write;
            use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(0o644)
                .open(&archive)
                .expect("create task-directory archive");
            file.set_permissions(fs::Permissions::from_mode(0o644))
                .expect("task-directory archive mode");
            file.write_all(&bytes)
                .expect("stage task-directory archive");
            file.sync_all().expect("sync task-directory archive");
        }
        assert_eq!(
            fs::read(&archive).unwrap(),
            bytes,
            "Worker task directory archive readback"
        );
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_worker_task_directory");
        println!("cargo::rustc-cfg=worker_task_directory_hia");
    }
}
