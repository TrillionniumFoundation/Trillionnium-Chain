use sha2::{Digest, Sha256};
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};

mod binding {
    include!("native/socket_nonblocking_aarch64_binding.rs");
}

fn exact(path: &Path, length: u64, expected: &str, mode: Option<u32>) -> Vec<u8> {
    let before =
        fs::symlink_metadata(path).expect("socket nonblocking direct AArch64 source metadata");
    assert!(
        before.file_type().is_file() && before.nlink() == 1,
        "socket nonblocking direct AArch64 source must be one regular file"
    );
    if let Some(mode) = mode {
        assert_eq!(
            before.permissions().mode() & 0o777,
            mode,
            "socket nonblocking direct AArch64 source mode"
        );
    }
    let bytes = fs::read(path).expect("socket nonblocking direct AArch64 source read");
    let after = fs::symlink_metadata(path)
        .expect("socket nonblocking direct AArch64 source metadata after read");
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
        "socket nonblocking direct AArch64 source changed during read"
    );
    assert_eq!(
        bytes.len() as u64,
        length,
        "socket nonblocking direct AArch64 byte length"
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        expected,
        "socket nonblocking direct AArch64 source SHA256"
    );
    bytes
}

pub fn configure() {
    for (name, value) in [
        ("HOST", "aarch64-unknown-linux-gnu"),
        ("TARGET", "aarch64-unknown-linux-gnu"),
        ("CARGO_CFG_TARGET_OS", "linux"),
        ("CARGO_CFG_TARGET_ARCH", "aarch64"),
        ("CARGO_CFG_TARGET_POINTER_WIDTH", "64"),
        ("CARGO_CFG_TARGET_ENDIAN", "little"),
        ("TRNM_SOCKET_NONBLOCKING_PROFILE", "aarch64-direct"),
    ] {
        assert_eq!(
            std::env::var(name).as_deref(),
            Ok(value),
            "socket nonblocking direct AArch64 build contract differs: {name}"
        );
    }
    assert!(
        std::env::var_os("CARGO_FEATURE_HIA_SOCKET_NONBLOCKING_NATIVE").is_some(),
        "socket nonblocking direct AArch64 requires its existing feature"
    );
    assert_eq!(binding::COMPONENT, "socket_nonblocking");
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(binding::OBJECT_COUNT, 2);
    let manifest = PathBuf::from(
        std::env::var_os("CARGO_MANIFEST_DIR").expect("socket nonblocking manifest dir"),
    );
    assert_eq!(
        manifest.canonicalize().ok().as_deref(),
        Some(manifest.as_path()),
        "socket nonblocking manifest directory must be canonical"
    );
    let root = manifest
        .ancestors()
        .nth(3)
        .expect("socket nonblocking repository root");
    let verify_sources = || {
        let mut previous = None;
        for (relative, length, mode, sha) in binding::SOURCES {
            assert!(
                !Path::new(relative).is_absolute()
                    && relative.split('/').all(|s| !matches!(s, "" | "." | "..")),
                "socket nonblocking source path is not canonical"
            );
            if let Some(previous) = previous {
                assert!(
                    previous < relative,
                    "socket nonblocking source roster order differs"
                );
            }
            previous = Some(relative);
            let path = root.join(relative);
            assert_eq!(
                path.canonicalize().ok().as_deref(),
                Some(path.as_path()),
                "socket nonblocking source path resolves elsewhere"
            );
            exact(&path, *length, sha, Some(*mode));
            println!("cargo::rerun-if-changed={}", path.display());
        }
        assert!(
            previous.is_some(),
            "socket nonblocking source roster is empty"
        );
    };
    verify_sources();
    let meta = manifest.join("native/socket_nonblocking_aarch64_manifest.json");
    let hexpath = manifest.join("native/socket_nonblocking_aarch64_archive.hex");
    for path in [&meta, &hexpath] {
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "socket nonblocking generated input path resolves elsewhere"
        );
    }
    let verify_manifest = || {
        exact(
            &meta,
            binding::MANIFEST_BYTES,
            binding::MANIFEST_SHA256,
            Some(0o644),
        )
    };
    let manifest_bytes = verify_manifest();
    let encoded = exact(
        &hexpath,
        binding::HEX_BYTES,
        binding::HEX_SHA256,
        Some(0o644),
    );
    assert_eq!(encoded.last(), Some(&b'\n'));
    let hex = &encoded[..encoded.len() - 1];
    let archive_len =
        usize::try_from(binding::ARCHIVE_BYTES).expect("socket nonblocking archive size");
    assert_eq!(
        hex.len(),
        archive_len
            .checked_mul(2)
            .expect("socket nonblocking encoded archive size")
    );
    fn digit(v: u8) -> u8 {
        match v {
            b'0'..=b'9' => v - b'0',
            b'a'..=b'f' => v - b'a' + 10,
            _ => panic!("socket nonblocking direct archive is not canonical hex"),
        }
    }
    let bytes: Vec<u8> = hex
        .chunks_exact(2)
        .map(|b| (digit(b[0]) << 4) | digit(b[1]))
        .collect();
    assert_eq!(bytes.len(), archive_len);
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        binding::ARCHIVE_SHA256
    );
    assert!(bytes.starts_with(b"!<arch>\n"));
    let output =
        PathBuf::from(std::env::var_os("OUT_DIR").expect("socket nonblocking output directory"));
    assert_eq!(
        output.canonicalize().ok().as_deref(),
        Some(output.as_path()),
        "socket nonblocking output directory must be canonical"
    );
    let archive = output.join("libtrnm_socket_nonblocking_aarch64.a");
    match OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&archive)
    {
        Ok(mut file) => {
            file.set_permissions(fs::Permissions::from_mode(0o600))
                .expect("socket nonblocking archive permissions");
            file.write_all(&bytes)
                .expect("stage socket nonblocking direct archive");
            file.sync_all()
                .expect("sync socket nonblocking direct archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {}
        Err(error) => panic!("stage socket nonblocking direct archive: {error}"),
    }
    assert_eq!(
        exact(
            &archive,
            binding::ARCHIVE_BYTES,
            binding::ARCHIVE_SHA256,
            Some(0o600)
        ),
        bytes,
        "socket nonblocking staged archive differs"
    );
    verify_sources();
    assert_eq!(verify_manifest(), manifest_bytes);
    assert_eq!(
        exact(
            &hexpath,
            binding::HEX_BYTES,
            binding::HEX_SHA256,
            Some(0o644)
        ),
        encoded
    );
    for path in [
        &meta,
        &hexpath,
        &manifest.join("native/socket_nonblocking_aarch64_binding.rs"),
    ] {
        println!("cargo::rerun-if-changed={}", path.display());
    }
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static=trnm_socket_nonblocking_aarch64");
    println!("cargo::rustc-cfg=socket_nonblocking_hia");
}
