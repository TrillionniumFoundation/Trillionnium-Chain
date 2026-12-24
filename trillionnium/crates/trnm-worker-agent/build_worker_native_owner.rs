use sha2::{Digest, Sha256};
use std::fs;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
mod binding {
    include!("native/worker_native_owner_binding.rs");
}
fn exact(path: &Path, length: u64, expected: &str, mode: Option<u32>) -> Vec<u8> {
    let before = fs::symlink_metadata(path).expect("Worker native owner source metadata");
    assert!(
        before.file_type().is_file() && before.nlink() == 1,
        "Worker native owner source must be one regular file"
    );
    if let Some(mode) = mode {
        assert_eq!(
            before.permissions().mode() & 0o777,
            mode,
            "Worker native owner source mode"
        );
    }
    let bytes = fs::read(path).expect("Worker native owner source read");
    let after = fs::symlink_metadata(path).expect("Worker native owner source metadata after read");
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
        "Worker native owner source changed during read"
    );
    assert_eq!(
        bytes.len() as u64,
        length,
        "Worker native owner byte length"
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        expected,
        "Worker native owner source SHA256"
    );
    bytes
}
pub fn configure() {
    const PROFILE: &str = "TRNM_WORKER_NATIVE_OWNER_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_native_owner_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = std::env::var_os(PROFILE) else {
        return;
    };
    assert!(
        std::env::var_os("CARGO_FEATURE_WORKER_NATIVE_OWNER_CANDIDATE").is_some(),
        "Worker native owner profile requires --features worker-native-owner-candidate"
    );
    assert_eq!(
        profile,
        std::ffi::OsStr::new("selfhost"),
        "unsupported Worker native owner profile"
    );
    assert_eq!(
        std::env::var("HOST").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "Worker native owner host"
    );
    assert_eq!(
        std::env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "Worker native owner target"
    );
    let manifest =
        PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").expect("Worker manifest dir"));
    let root = manifest.ancestors().nth(3).expect("Worker repository root");
    for (relative, bytes, mode, sha) in binding::SOURCES {
        assert!(!Path::new(relative).is_absolute() && !relative.split('/').any(|s| s == ".."));
        let path = root.join(relative);
        exact(&path, *bytes, sha, Some(*mode));
        println!("cargo::rerun-if-changed={}", path.display());
    }
    let meta = manifest.join("native/worker_native_owner_manifest.json");
    exact(
        &meta,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        None,
    );
    let hexpath = manifest.join("native/worker_native_owner_archive.hex");
    let encoded = exact(&hexpath, binding::HEX_BYTES, binding::HEX_SHA256, None);
    assert_eq!(encoded.last(), Some(&b'\n'));
    let hex = &encoded[..encoded.len() - 1];
    assert_eq!(hex.len(), binding::ARCHIVE_BYTES as usize * 2);
    fn digit(v: u8) -> u8 {
        match v {
            b'0'..=b'9' => v - b'0',
            b'a'..=b'f' => v - b'a' + 10,
            _ => panic!("Worker archive is not canonical hex"),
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
    let archive = output.join("libtrnm_worker_native_owner.a");
    fs::write(&archive, &bytes).expect("stage Worker native owner archive");
    assert_eq!(fs::read(&archive).unwrap(), bytes);
    println!("cargo::rerun-if-changed={}", meta.display());
    println!("cargo::rerun-if-changed={}", hexpath.display());
    println!(
        "cargo::rerun-if-changed={}",
        manifest
            .join("native/worker_native_owner_binding.rs")
            .display()
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_native_owner");
    println!(
        "cargo::rustc-env=TRNM_WORKER_SHARED_IMAGE_SHA256={}",
        binding::SHARED_IMAGE_SHA256
    );
    println!(
        "cargo::rustc-env=TRNM_WORKER_REAP_IMAGE_SHA256={}",
        binding::REAP_IMAGE_SHA256
    );
    println!("cargo::rustc-cfg=worker_native_owner_hia");
}
