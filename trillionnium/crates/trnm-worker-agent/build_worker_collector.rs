use sha2::{Digest, Sha256};
use std::fs;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
mod binding {
    include!("native/worker_collector_binding.rs");
}
fn exact(path: &Path, length: u64, expected: &str, mode: Option<u32>) -> Vec<u8> {
    let before = fs::symlink_metadata(path).expect("Worker collector source metadata");
    assert!(
        before.file_type().is_file() && before.nlink() == 1,
        "Worker collector source must be one regular file"
    );
    if let Some(mode) = mode {
        assert_eq!(
            before.permissions().mode() & 0o777,
            mode,
            "Worker collector source mode"
        );
    }
    let bytes = fs::read(path).expect("Worker collector source read");
    let after = fs::symlink_metadata(path).expect("Worker collector source metadata after read");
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
        "Worker collector source changed during read"
    );
    assert_eq!(bytes.len() as u64, length, "Worker collector byte length");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        expected,
        "Worker collector source SHA256"
    );
    bytes
}
pub fn configure() {
    const PROFILE: &str = "TRNM_WORKER_COLLECTOR_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_collector_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = std::env::var_os(PROFILE) else {
        return;
    };
    assert!(
        std::env::var_os("CARGO_FEATURE_WORKER_COLLECTOR_CANDIDATE").is_some(),
        "Worker collector profile requires --features worker-collector-candidate"
    );
    assert_eq!(
        profile,
        std::ffi::OsStr::new("selfhost"),
        "unsupported Worker collector profile"
    );
    assert_eq!(
        std::env::var("HOST").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "Worker collector host"
    );
    assert_eq!(
        std::env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "Worker collector target"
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
    let meta = manifest.join("native/worker_collector_manifest.json");
    exact(
        &meta,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        None,
    );
    let hexpath = manifest.join("native/worker_collector_archive.hex");
    let encoded = exact(&hexpath, binding::HEX_BYTES, binding::HEX_SHA256, None);
    assert_eq!(encoded.last(), Some(&b'\n'));
    let hex = &encoded[..encoded.len() - 1];
    assert_eq!(hex.len(), binding::ARCHIVE_BYTES as usize * 2);
    fn digit(v: u8) -> u8 {
        match v {
            b'0'..=b'9' => v - b'0',
            b'a'..=b'f' => v - b'a' + 10,
            _ => panic!("Worker collector archive is not canonical hex"),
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
    let archive = output.join("libtrnm_worker_collector.a");
    fs::write(&archive, &bytes).expect("stage Worker collector archive");
    assert_eq!(fs::read(&archive).unwrap(), bytes);
    println!("cargo::rerun-if-changed={}", meta.display());
    println!("cargo::rerun-if-changed={}", hexpath.display());
    println!(
        "cargo::rerun-if-changed={}",
        manifest
            .join("native/worker_collector_binding.rs")
            .display()
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_collector");
    println!("cargo::rustc-cfg=worker_collector_hia");
}
