//! Ordinary selection of the complete process-shared subreaper image.
use std::env;

const PROFILE: &str = "TRNM_WORKER_SUBREAPER_PROFILE";

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_subreaper_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_subreaper_probe)");
    println!("cargo::rustc-check-cfg=cfg(worker_subreaper_pidfd_probe)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-env-changed=TRNM_WORKER_SUBREAPER_IMAGE");
    assert!(
        env::var_os("TRNM_WORKER_SUBREAPER_IMAGE").is_none(),
        "ordinary Worker accepts only its source-bound subreaper image"
    );
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "worker-subreaper-candidate"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires worker-subreaper-candidate"
    );
    #[cfg(feature = "worker-subreaper-candidate")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "worker-subreaper-candidate requires {PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        selected::configure();
        #[cfg(not(unix))]
        panic!("ordinary native subreaper requires Linux x86-64");
    }
}

#[cfg(all(unix, feature = "worker-subreaper-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::{Read, Write},
        os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
        path::{Path, PathBuf},
    };
    const MANIFEST: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.manifest";
    const IMAGE_HEX: &str =
        "trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.hex";
    const IMAGE_BYTES: usize = 40960;
    const IMAGE_SHA256: &str = "e50758cddb89b92be9123ad4a1b31255f6befc583d571efda43695e449e49cea";
    const COMPILER_SHA256: &str =
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
    const SOURCES: &[&str] = &[
        "hia/components.json",
        "hia/platform/bench/main_build.py",
        "hia/platform/build.py",
        "hia/platform/worker_pidfd_v1/CONTRACT.md",
        "hia/platform/worker_pidfd_v1/abi_check.c",
        "hia/platform/worker_pidfd_v1/linux_x64.S",
        "hia/platform/worker_pidfd_v1/static_build.py",
        "hia/platform/worker_pidfd_v1/step.hepta",
        "hia/platform/worker_pipe_drain/contract.py",
        "hia/platform/worker_pipe_drain/original.py",
        "hia/platform/worker_proc_children_callable_v1/static_build.py",
        "hia/platform/worker_proc_children_consumer_v1/coexist.py",
        "hia/platform/worker_proc_children_consumer_v1/publish.py",
        "hia/platform/worker_proc_identity/abi.json",
        "hia/platform/worker_proc_identity/adapter_linux_x64.S",
        "hia/platform/worker_proc_identity/authoring/generate_emitter.py",
        "hia/platform/worker_proc_identity/build.py",
        "hia/platform/worker_proc_identity/emitter.hepta",
        "hia/platform/worker_subreaper_consumer_v1/CONTRACT.md",
        "hia/platform/worker_subreaper_consumer_v1/authoring.py",
        "hia/platform/worker_subreaper_consumer_v1/binding.rs",
        "hia/platform/worker_subreaper_consumer_v1/constructor.py",
        "hia/platform/worker_subreaper_consumer_v1/controls.py",
        "hia/platform/worker_subreaper_consumer_v1/emitter.hepta",
        "hia/platform/worker_subreaper_consumer_v1/libc_profile.py",
        "hia/platform/worker_subreaper_consumer_v1/oracle.py",
        "hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S",
        "hia/platform/worker_subreaper_consumer_v1/provenance.py",
        "hia/platform/worker_subreaper_consumer_v1/publish.py",
        "hia/platform/worker_subreaper_consumer_v1/qualify.py",
        "hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs",
        "hia/platform/worker_subreaper_consumer_v1/source_contract.py",
        "hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S",
        "hia/platform/worker_subreaper_consumer_v1/verification.py",
        "hia/platform/worker_subreaper_install/README.md",
        "hia/platform/worker_subreaper_install/abi.json",
        "hia/platform/worker_subreaper_install/adapter_linux_x64.S",
        "hia/platform/worker_subreaper_install/authoring/generate_emitter.py",
        "hia/platform/worker_subreaper_install/build.py",
        "hia/platform/worker_subreaper_install/emitter.hepta",
        "hia/platform/worker_subreaper_install/libc_profile.py",
        "hia/platform/worker_subreaper_install/original.py",
        "hia/platform/worker_subreaper_shared/README.md",
        "hia/platform/worker_subreaper_shared/adapter_linux_x64.S",
        "hia/platform/worker_subreaper_shared/authoring/generate_emitter.py",
        "hia/platform/worker_subreaper_shared/build.py",
        "hia/platform/worker_subreaper_shared/contract.py",
        "hia/platform/worker_subreaper_shared/controls.py",
        "hia/platform/worker_subreaper_shared/emitter.hepta",
        "hia/platform/worker_subreaper_shared/normal.py",
        "hia/platform/worker_subreaper_shared/original.py",
        "hia/platform/worker_subreaper_shared/qualify.py",
        "hia/platform/worker_subreaper_shared/rust_reference.rs",
        "hia/platform/worker_subreaper_shared/verification.py",
        "hia/platform/worker_subreaper_shared/worker_subreaper_shared.h",
        "hia/qualification/compiler-binding.json",
        "hia/src/codec/json_primitives.hepta",
        "hia/src/worker_agent/audit_metadata_normalize.hepta",
        "hia/src/worker_agent/proc_identity.hepta",
        "hia/tests/__init__.py",
        "hia/tests/native_support.py",
        "hia/tests/test_worker_proc_identity.py",
        "hia/tests/test_worker_subreaper_consumer.py",
        "hia/toolchain.lock.json",
        "hia/tools/ml_dsa_original.py",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs",
        "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex",
        "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs",
        "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs",
    ];
    type Stamp = (u64, u64, u32, u32, u32, u64, u64, i64, i64, i64, i64);
    #[derive(Debug, PartialEq, Eq)]
    struct Observation {
        bytes: Vec<u8>,
        stamp: Stamp,
    }
    fn stamp(m: &fs::Metadata) -> Stamp {
        (
            m.dev(),
            m.ino(),
            m.mode(),
            m.uid(),
            m.gid(),
            m.nlink(),
            m.len(),
            m.mtime(),
            m.mtime_nsec(),
            m.ctime(),
            m.ctime_nsec(),
        )
    }
    fn digest(bytes: &[u8]) -> String {
        format!("{:x}", Sha256::digest(bytes))
    }
    fn read(path: &Path) -> Observation {
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path),
            "noncanonical ordinary subreaper input"
        );
        let before = fs::symlink_metadata(path).expect("subreaper input metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "subreaper input must be bounded, regular and singly linked"
        );
        assert!(
            matches!(before.mode() & 0o7777, 0o644 | 0o755),
            "subreaper input must retain its Git permission class"
        );
        let mut file = fs::File::open(path).expect("subreaper input open");
        let identity = stamp(&before);
        assert_eq!(stamp(&file.metadata().unwrap()), identity);
        let mut bytes = Vec::new();
        Read::by_ref(&mut file)
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .unwrap();
        assert_eq!(bytes.len() as u64, before.len());
        assert_eq!(stamp(&file.metadata().unwrap()), identity);
        assert_eq!(stamp(&fs::symlink_metadata(path).unwrap()), identity);
        Observation {
            bytes,
            stamp: identity,
        }
    }

    pub(super) fn configure() {
        assert_eq!(env::var("HOST").as_deref(), Ok("x86_64-unknown-linux-gnu"));
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu")
        );
        let manifest_dir = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap());
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("subreaper repository root");
        let manifest = read(&root.join(MANIFEST));
        let encoded_image = read(&root.join(IMAGE_HEX));
        let text = std::str::from_utf8(&manifest.bytes).expect("subreaper manifest UTF-8");
        assert!(text.ends_with('\n') && !text.contains('\r'));
        let rows: Vec<_> = text.split_terminator('\n').collect();
        assert_eq!(rows.len(), SOURCES.len() + 4);
        assert_eq!(rows[0], "trnm-worker-subreaper-consumer-selfhost-v1");
        assert_eq!(rows[1], format!("compiler {COMPILER_SHA256}"));
        assert_eq!(rows[2], format!("image {IMAGE_BYTES} {IMAGE_SHA256}"));
        assert_eq!(rows[3], "layout 36864 4096 744 1768 2024");
        let observed: Vec<_> = SOURCES.iter().map(|name| read(&root.join(name))).collect();
        for ((name, source), row) in SOURCES.iter().zip(&observed).zip(&rows[4..]) {
            assert_eq!(
                *row,
                format!(
                    "source {} {:o} {} {name}",
                    source.bytes.len(),
                    source.stamp.2 & 0o7777,
                    digest(&source.bytes)
                ),
                "ordinary subreaper source differs: {name}"
            );
        }
        assert_eq!(encoded_image.bytes.len(), IMAGE_BYTES * 2 + 1);
        assert_eq!(encoded_image.bytes.last(), Some(&b'\n'));
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical ordinary subreaper image hex"),
        };
        let image: Vec<u8> = encoded_image.bytes[..IMAGE_BYTES * 2]
            .chunks_exact(2)
            .map(|p| (digit(p[0]) << 4) | digit(p[1]))
            .collect();
        assert_eq!(digest(&image), IMAGE_SHA256);
        assert!(image.starts_with(b"\x7fELF\x02\x01\x01"));
        assert_eq!(image[36864], 3);
        assert!(image[36865..].iter().all(|value| *value == 0));
        let output = PathBuf::from(env::var_os("OUT_DIR").unwrap());
        assert_eq!(output.canonicalize().unwrap(), output);
        let path = output.join("worker-subreaper-selfhost.elf");
        match fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o644)
            .open(&path)
        {
            Ok(mut file) => {
                file.set_permissions(fs::Permissions::from_mode(0o644))
                    .unwrap();
                file.write_all(&image).unwrap();
                file.sync_all().unwrap();
            }
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(error) => panic!("stage ordinary subreaper image: {error}"),
        }
        assert_eq!(read(&path).bytes, image);
        for (name, before) in SOURCES.iter().zip(&observed) {
            assert_eq!(
                read(&root.join(name)),
                *before,
                "subreaper source changed during build"
            );
        }
        assert_eq!(read(&root.join(MANIFEST)), manifest);
        assert_eq!(read(&root.join(IMAGE_HEX)), encoded_image);
        let path = path.to_str().expect("ordinary image path UTF-8");
        assert!(!path.contains(['\n', '\r', '\0']));
        println!("cargo::rustc-env=TRNM_WORKER_SUBREAPER_IMAGE={path}");
        println!("cargo::rustc-cfg=worker_subreaper_hia");
    }
}
