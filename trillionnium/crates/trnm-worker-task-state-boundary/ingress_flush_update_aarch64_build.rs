//! Explicit source-bound ARM Flush archive; the original x64 selector remains separate.
use std::{
    env,
    ffi::OsStr,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

mod binding {
    include!("native/ingress_flush_update_aarch64_v1/ingress_flush_update_binding.rs");
}

const PROFILE: &str = "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE";
const MANIFEST: &str = "native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json";
const ARCHIVE: &str = "native/ingress_flush_update_aarch64_v1/ingress_flush_update_direct.hex";

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        root.is_absolute() && root.canonicalize().expect("canonical Flush root") == root,
        "Worker Flush source root is aliased"
    );
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Worker Flush source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect Flush source")
                .file_type()
                .is_symlink(),
            "Worker Flush source path is a symlink"
        );
    }
    path
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn acquire(path: &Path, length: usize) -> Vec<u8> {
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    fn stable(a: &fs::Metadata, b: &fs::Metadata) -> bool {
        a.dev() == b.dev()
            && a.ino() == b.ino()
            && a.len() == b.len()
            && a.nlink() == 1
            && b.nlink() == 1
            && a.mtime() == b.mtime()
            && a.mtime_nsec() == b.mtime_nsec()
            && a.ctime() == b.ctime()
            && a.ctime_nsec() == b.ctime_nsec()
    }
    let named = fs::symlink_metadata(path).expect("inspect Worker Flush input");
    assert!(
        named.is_file() && named.nlink() == 1 && named.len() == length as u64,
        "Worker Flush input is missing, aliased, or has another extent"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o400000 | 0o4000)
        .open(path)
        .expect("open Worker Flush input without following aliases");
    let opened = file.metadata().expect("inspect opened Worker Flush input");
    assert!(
        opened.is_file() && stable(&named, &opened),
        "Worker Flush input changed while opening"
    );
    let mut raw = Vec::new();
    (&file)
        .take(length as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read Worker Flush input");
    let after = file.metadata().expect("inspect Flush input after reading");
    let named_after = fs::symlink_metadata(path).expect("inspect Flush pathname after reading");
    assert!(
        raw.len() == length && stable(&opened, &after) && stable(&after, &named_after),
        "Worker Flush input changed while reading"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker Flush requires a Linux aarch64 build host")
}

fn check_sources(root: &Path) {
    use std::os::unix::fs::PermissionsExt;
    for &(name, bytes, mode, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            fs::symlink_metadata(&path)
                .expect("Flush source mode")
                .permissions()
                .mode()
                & 0o777,
            mode,
            "Flush source mode differs"
        );
        super::bind_bytes(&acquire(&path, bytes), bytes, digest, "Worker Flush source");
    }
}

fn stage(path: &Path, raw: &[u8]) {
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
    {
        Ok(mut output) => {
            output
                .write_all(raw)
                .expect("stage verified ARM Flush artifact");
            output.sync_all().expect("sync verified ARM Flush artifact");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "existing ARM Flush artifact differs"
            );
        }
        Err(error) => panic!("cannot stage verified ARM Flush artifact: {error}"),
    }
    assert_eq!(
        acquire(path, raw.len()),
        raw,
        "complete staged ARM Flush bytes differ"
    );
}

/// Consume only the explicit ARM profile. Other values reach the original selector.
pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_flush_update_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "ingress_flush_update_aarch64_build.rs",
        "native/ingress_flush_update_aarch64_v1/ingress_flush_update_binding.rs",
        MANIFEST,
        ARCHIVE,
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "native ARM Flush requires a little-endian 64-bit Linux AArch64 host and target"
    );
    assert_eq!(
        binding::SCHEMA,
        "trnm.worker-ingress-flush-update-aarch64-static-binding.v1"
    );
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "62649f3b05e84ef1309837de52958ca6df8fb923"
    );
    assert_eq!(binding::OBJECT_COUNT, 1);
    assert_eq!(binding::ARCHIVE_BYTES, 147_618);
    assert_eq!(
        binding::ARCHIVE_SHA256,
        "72eea78bc81157eb7640d64d3288aff50d78bc6acb7e0369161320fd6af37426"
    );
    assert_eq!(
        binding::EXPORTS,
        &["trnm_worker_ingress_flush_update_hia_v1"]
    );
    assert_eq!(binding::RUNTIME_IMPORTS, &["abort"]);
    assert!(
        binding::SOURCES.len() >= 200
            && binding::SOURCES.len() <= 1024
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0)
            && binding::SOURCES
                .iter()
                .all(|(_, bytes, _, _)| *bytes <= 64 * 1024 * 1024),
        "complete ARM Flush source roster is invalid"
    );
    for required in [
        "hia/platform/worker_ingress_flush_update_aarch64_v1/authoring.py",
        "hia/platform/worker_ingress_flush_update_aarch64_v1/borrowed_operations.py",
        "hia/platform/worker_ingress_flush_update_aarch64_v1/build.py",
        "hia/platform/worker_ingress_flush_update_aarch64_v1/cargo.py",
        "hia/platform/worker_ingress_flush_update_aarch64_v1/contract.py",
        "hia/platform/worker_ingress_flush_update_aarch64_v1/elf_binding.py",
        "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/elf_binding.py",
        "hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py",
        "hia/platform/worker_ingress_flush_update/update.hepta",
        "hia/src/worker_agent/journal_ingress_encode.hepta",
        "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml",
        "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/ingress_flush_update_aarch64_build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/ingress_flush_update.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_ingress_flush_update_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ingress_flush_update.rs",
    ] {
        assert!(
            binding::SOURCES
                .iter()
                .any(|(name, _, _, _)| *name == required),
            "ARM Flush source closure omitted {required}"
        );
    }
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory.ancestors().nth(3).expect("Chain root");
    let manifest_path = closed_path(&directory, MANIFEST);
    let encoded_path = closed_path(&directory, ARCHIVE);
    let manifest = acquire(&manifest_path, binding::MANIFEST_BYTES);
    super::bind_bytes(
        &manifest,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "ARM Flush manifest",
    );
    check_sources(root);
    let encoded = acquire(&encoded_path, binding::ARCHIVE_HEX_BYTES);
    super::bind_bytes(
        &encoded,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "ARM Flush archive hex",
    );
    assert!(
        encoded
            .iter()
            .all(|b| *b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
        "ARM Flush archive hex is not canonical"
    );
    let text = std::str::from_utf8(&encoded).expect("ARM Flush archive hex UTF-8");
    let archive = hex::decode(text.lines().collect::<String>()).expect("decode ARM Flush archive");
    super::bind_bytes(
        &archive,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "ARM Flush archive",
    );
    assert!(
        archive.starts_with(b"!<arch>\n"),
        "ARM Flush archive header"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_ingress_flush_update_aarch64_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    stage(&output.join(format!("lib{library}.a")), &archive);
    check_sources(root);
    assert_eq!(
        acquire(&manifest_path, manifest.len()),
        manifest,
        "ARM Flush manifest changed"
    );
    assert_eq!(
        acquire(&encoded_path, encoded.len()),
        encoded,
        "ARM Flush archive hex changed"
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=ingress_flush_update=aarch64-direct");
    println!("cargo::rustc-cfg=worker_ingress_flush_update_hia");
    true
}
