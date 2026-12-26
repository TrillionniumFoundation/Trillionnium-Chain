use sha2::{Digest, Sha256};
use std::fs;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};

mod binding {
    include!("native/worker_process_aarch64_binding.rs");
}

fn exact(path: &Path, length: u64, expected: &str, mode: Option<u32>) -> Vec<u8> {
    let before = fs::symlink_metadata(path).expect("Worker direct AArch64 source metadata");
    assert!(
        before.file_type().is_file() && before.nlink() == 1,
        "Worker direct AArch64 source must be one regular file"
    );
    if let Some(mode) = mode {
        assert_eq!(
            before.permissions().mode() & 0o777,
            mode,
            "Worker direct AArch64 source mode"
        );
    }
    let bytes = fs::read(path).expect("Worker direct AArch64 source read");
    let after =
        fs::symlink_metadata(path).expect("Worker direct AArch64 source metadata after read");
    assert_eq!(
        (
            before.dev(),
            before.ino(),
            before.len(),
            before.mode(),
            before.nlink(),
            before.mtime(),
            before.mtime_nsec(),
            before.ctime(),
            before.ctime_nsec()
        ),
        (
            after.dev(),
            after.ino(),
            after.len(),
            after.mode(),
            after.nlink(),
            after.mtime(),
            after.mtime_nsec(),
            after.ctime(),
            after.ctime_nsec()
        ),
        "Worker direct AArch64 source changed during read"
    );
    assert_eq!(
        bytes.len() as u64,
        length,
        "Worker direct AArch64 byte length"
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        expected,
        "Worker direct AArch64 source SHA256"
    );
    bytes
}

pub fn configure_if_selected() -> bool {
    const PROFILES: [(&str, &str, &str); 4] = [
        (
            "TRNM_WORKER_PIPE_DRAIN_PROFILE",
            "CARGO_FEATURE_WORKER_PIPE_DRAIN_CANDIDATE",
            "worker_pipe_drain_hia",
        ),
        (
            "TRNM_WORKER_WAITID_PROFILE",
            "CARGO_FEATURE_WORKER_WAITID_CANDIDATE",
            "worker_waitid_hia",
        ),
        (
            "TRNM_WORKER_PIDFD_PROFILE",
            "CARGO_FEATURE_WORKER_PIDFD_CANDIDATE",
            "worker_pidfd_hia",
        ),
        (
            "TRNM_WORKER_GROUP_SIGNAL_PROFILE",
            "CARGO_FEATURE_WORKER_GROUP_SIGNAL_CANDIDATE",
            "worker_group_signal_hia",
        ),
    ];
    let active = PROFILES.iter().any(|(name, _, _)| {
        std::env::var_os(name).as_deref() == Some(std::ffi::OsStr::new("aarch64-direct"))
    });
    if !active {
        return false;
    }
    assert_eq!(
        std::env::var("HOST").as_deref(),
        Ok("aarch64-unknown-linux-gnu"),
        "Worker direct profile requires a native Linux AArch64 host"
    );
    assert_eq!(
        std::env::var("TARGET").as_deref(),
        Ok(binding::TARGET),
        "Worker direct profile target differs"
    );
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(binding::OBJECT_COUNT, 8);
    let mut selected = Vec::new();
    for (name, feature, cfg) in PROFILES {
        println!("cargo::rustc-check-cfg=cfg({cfg})");
        println!("cargo::rerun-if-env-changed={name}");
        if let Some(profile) = std::env::var_os(name) {
            assert_eq!(
                profile,
                std::ffi::OsStr::new("aarch64-direct"),
                "Worker direct and selfhost profiles cannot be mixed"
            );
            assert!(
                std::env::var_os(feature).is_some(),
                "Worker direct profile requires its existing candidate feature"
            );
            selected.push(cfg);
        }
    }
    let manifest =
        PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
    let root = manifest.ancestors().nth(3).expect("Worker repository root");
    for (relative, bytes, mode, sha) in binding::SOURCES {
        assert!(!Path::new(relative).is_absolute() && !relative.split('/').any(|s| s == ".."));
        let path = root.join(relative);
        exact(&path, *bytes, sha, Some(*mode));
        println!("cargo::rerun-if-changed={}", path.display());
    }
    let meta = manifest.join("native/worker_process_aarch64_manifest.json");
    exact(
        &meta,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        Some(0o644),
    );
    let hexpath = manifest.join("native/worker_process_aarch64_archive.hex");
    let encoded = exact(
        &hexpath,
        binding::HEX_BYTES,
        binding::HEX_SHA256,
        Some(0o644),
    );
    assert_eq!(encoded.last(), Some(&b'\n'));
    let hex = &encoded[..encoded.len() - 1];
    assert_eq!(hex.len(), binding::ARCHIVE_BYTES as usize * 2);
    fn digit(v: u8) -> u8 {
        match v {
            b'0'..=b'9' => v - b'0',
            b'a'..=b'f' => v - b'a' + 10,
            _ => panic!("Worker direct archive is not canonical hex"),
        }
    }
    let bytes: Vec<u8> = hex
        .chunks_exact(2)
        .map(|b| (digit(b[0]) << 4) | digit(b[1]))
        .collect();
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        binding::ARCHIVE_SHA256
    );
    assert!(bytes.starts_with(b"!<arch>\n"));
    let output = PathBuf::from(std::env::var_os("OUT_DIR").expect("Worker output directory"));
    let archive = output.join("libtrnm_worker_process_aarch64.a");
    fs::write(&archive, &bytes).expect("stage Worker direct archive");
    assert_eq!(fs::read(&archive).unwrap(), bytes);
    for path in [
        &meta,
        &hexpath,
        &manifest.join("native/worker_process_aarch64_binding.rs"),
    ] {
        println!("cargo::rerun-if-changed={}", path.display());
    }
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_process_aarch64");
    for cfg in selected {
        println!("cargo::rustc-cfg={cfg}");
    }
    true
}
