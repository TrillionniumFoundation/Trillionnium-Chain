//! Explicit source-bound ARM directory iteration and optional child composition.
use std::{env, ffi::OsStr};

const PROFILE: &str = "TRNM_WORKER_TASK_DIRECTORY_PROFILE";
const CHILD_PROFILE: &str = "TRNM_WORKER_PROC_CHILDREN_PROFILE";

pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_task_directory_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_task_directory_aarch64_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_proc_children_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-env-changed={CHILD_PROFILE}");
    println!("cargo::rerun-if-env-changed=RUSTC");
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    #[cfg(not(feature = "worker-task-directory-candidate"))]
    panic!("TRNM_WORKER_TASK_DIRECTORY_PROFILE requires worker-task-directory-candidate");
    #[cfg(all(feature = "worker-task-directory-candidate", not(unix)))]
    panic!("Worker task directory requires native Linux AArch64");
    #[cfg(all(feature = "worker-task-directory-candidate", unix))]
    {
        let child = cfg!(feature = "worker-proc-children-candidate");
        assert_eq!(
            env::var_os("CARGO_FEATURE_WORKER_PROC_CHILDREN_CANDIDATE").is_some(),
            child,
            "actual compiled child feature identity"
        );
        if child {
            assert_eq!(
                env::var_os(CHILD_PROFILE).as_deref(),
                Some(OsStr::new("aarch64-direct")),
                "ARM directory child composition requires aarch64-direct without fallback"
            );
        } else {
            assert!(
                env::var_os(CHILD_PROFILE).is_none(),
                "TRNM_WORKER_PROC_CHILDREN_PROFILE requires worker-proc-children-candidate"
            );
        }
        selected::configure(child);
        true
    }
}

#[cfg(all(unix, feature = "worker-task-directory-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::{Read, Write},
        os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
        path::{Path, PathBuf},
        process::Command,
    };

    mod directory {
        include!("native/worker_task_directory_aarch64_current_binding.rs");
    }
    mod child {
        include!("native/worker_task_directory_child_aarch64_current_binding.rs");
    }

    const BACKEND_SHA256: &str = "d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c";
    const SOURCES: &[&str] = &[
        ".github/workflows/hia-worker-proc-children-v1.yml",
        "AGENTS.md",
        "config/portability-inventory-v1.json",
        "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
        "hia/components.json",
        "hia/platform/node_directory_names_v1/CONTRACT.md",
        "hia/platform/node_directory_names_v1/linux_x64.S",
        "hia/platform/node_directory_names_v1/step.hepta",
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
        "hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json",
        "hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py",
        "hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md",
        "hia/platform/worker_task_directory_aarch64_v1/__init__.py",
        "hia/platform/worker_task_directory_aarch64_v1/abi_probe.c",
        "hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c",
        "hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py",
        "hia/platform/worker_task_directory_aarch64_v1/contract.py",
        "hia/platform/worker_task_directory_aarch64_v1/elf_controls.py",
        "hia/platform/worker_task_directory_aarch64_v1/extent_probe.c",
        "hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py",
        "hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S",
        "hia/platform/worker_task_directory_aarch64_v1/qualify.py",
        "hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta",
        "hia/platform/worker_task_directory_aarch64_v1/source-transition.json",
        "hia/platform/worker_task_directory_aarch64_v1/static_build.py",
        "hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S",
        "hia/platform/worker_task_directory_aarch64_v1/test_source.py",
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
        "hia/tests/test_worker_proc_children_aarch64_consumer.py",
        "hia/tests/test_worker_proc_children_callable.py",
        "hia/tests/test_worker_proc_children_coexist.py",
        "hia/tests/test_worker_proc_children_consumer.py",
        "hia/tests/test_worker_proc_identity.py",
        "hia/tests/test_worker_task_directory_consumer.py",
        "hia/toolchain-targets.lock.json",
        "hia/toolchain.lock.json",
        "hia/tools/direct_target.py",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "scripts/project-preflight.sh",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs",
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
        let expected_mode = match relative {
            "scripts/project-preflight.sh" => 0o755,
            _ => 0o644,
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
        std::io::Read::by_ref(&mut file)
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
            ("host: ", "host: aarch64-unknown-linux-gnu".to_owned()),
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

    struct Carrier {
        role: &'static str,
        manifest: &'static str,
        hex: &'static str,
        output: &'static str,
        archive_bytes: usize,
        archive_sha256: &'static str,
        manifest_bytes: usize,
        manifest_sha256: &'static str,
    }

    const DIRECTORY: Carrier = Carrier {
        role: "directory",
        manifest: "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.manifest",
        hex: "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.hex",
        output: "libtrnm_worker_task_directory_aarch64.a",
        archive_bytes: directory::ARCHIVE_BYTES,
        archive_sha256: directory::ARCHIVE_SHA256,
        manifest_bytes: directory::MANIFEST_BYTES,
        manifest_sha256: directory::MANIFEST_SHA256,
    };
    const CHILD: Carrier = Carrier {
        role: "child",
        manifest: "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.manifest",
        hex: "trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.hex",
        output: "libtrnm_worker_proc_children_hia.a",
        archive_bytes: child::ARCHIVE_BYTES,
        archive_sha256: child::ARCHIVE_SHA256,
        manifest_bytes: child::MANIFEST_BYTES,
        manifest_sha256: child::MANIFEST_SHA256,
    };

    fn validated_archive(root: &Path, carrier: &Carrier) -> Vec<u8> {
        let raw = read(root, carrier.manifest);
        assert_eq!(
            raw.len(),
            carrier.manifest_bytes,
            "task-directory complete manifest extent"
        );
        assert_eq!(
            digest(&raw),
            carrier.manifest_sha256,
            "task-directory complete manifest binding"
        );
        let manifest = std::str::from_utf8(&raw).expect("Worker task directory manifest UTF-8");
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
            rows[0],
            format!(
                "trnm-worker-task-directory-aarch64-current-{}-v1",
                carrier.role
            ),
            "Worker task directory manifest header"
        );
        assert_eq!(
            rows[1],
            format!("backend {BACKEND_SHA256}"),
            "Worker task directory backend differs"
        );
        assert_eq!(
            rows[2],
            format!(
                "archive {} {}",
                carrier.archive_bytes, carrier.archive_sha256
            ),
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
        let encoded = read(root, carrier.hex);
        assert_eq!(
            encoded.len(),
            carrier.archive_bytes * 2,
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
            carrier.archive_sha256,
            "Worker task directory qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Worker task directory archive envelope"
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

    pub(super) fn configure(with_child: bool) {
        assert!(
            native_build_host(),
            "Worker task directory requires an actual native Linux AArch64 build script"
        );
        assert_eq!(
            env::var("HOST").as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "Worker task directory host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "Worker task directory target"
        );
        assert_eq!(
            env::var("CARGO_CFG_TARGET_ENDIAN").as_deref(),
            Ok("little"),
            "Worker task directory endian"
        );
        assert_eq!(
            env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref(),
            Ok("64"),
            "Worker task directory width"
        );
        verify_rustc();
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Worker repository root");
        let mut selected = vec![(&DIRECTORY, validated_archive(root, &DIRECTORY))];
        if with_child {
            selected.push((&CHILD, validated_archive(root, &CHILD)));
        }
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Worker output directory"));
        // Both complete source-bound archives are admitted before either output.
        // Existing outputs must all match before any new file can be created.
        for (carrier, bytes) in &selected {
            if output.join(carrier.output).exists() {
                assert_eq!(
                    read(&output, carrier.output),
                    *bytes,
                    "existing owned task-directory archive differs"
                );
            }
        }
        for (carrier, bytes) in &selected {
            let path = output.join(carrier.output);
            if !path.exists() {
                let mut file = fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .mode(0o644)
                    .open(&path)
                    .expect("create task-directory archive");
                file.set_permissions(fs::Permissions::from_mode(0o644))
                    .expect("task-directory archive mode");
                file.write_all(bytes).expect("stage task-directory archive");
                file.sync_all().expect("sync task-directory archive");
            }
            assert_eq!(
                read(&output, carrier.output),
                *bytes,
                "Worker task directory archive readback"
            );
        }
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_worker_task_directory_aarch64");
        println!("cargo::rustc-cfg=worker_task_directory_hia");
        println!("cargo::rustc-cfg=worker_task_directory_aarch64_hia");
        if with_child {
            println!("cargo::rustc-link-lib=static=trnm_worker_proc_children_hia");
            println!("cargo::rustc-cfg=worker_proc_children_hia");
        }
    }
}
