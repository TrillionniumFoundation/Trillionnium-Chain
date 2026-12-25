//! Explicit source-bound ARM Log archive; the original x64 selector remains separate.
use std::{
    env,
    ffi::OsStr,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

mod binding {
    include!("native/log_append_aarch64_v1/log_append_binding.rs");
}

const PROFILE: &str = "TRNM_WORKER_LOG_APPEND_PROFILE";
const MANIFEST: &str = "native/log_append_aarch64_v1/log_append_source.json";
const ARCHIVE: &str = "native/log_append_aarch64_v1/log_append_direct.hex";

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        root.is_absolute() && root.canonicalize().expect("canonical Log root") == root,
        "Worker Log source root is aliased"
    );
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Worker Log source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect Log source")
                .file_type()
                .is_symlink(),
            "Worker Log source path is a symlink"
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
    let named = fs::symlink_metadata(path).expect("inspect Worker Log input");
    assert!(
        named.is_file() && named.nlink() == 1 && named.len() == length as u64,
        "Worker Log input is missing, aliased, or has another extent"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o400000 | 0o4000)
        .open(path)
        .expect("open Worker Log input without following aliases");
    let opened = file.metadata().expect("inspect opened Worker Log input");
    assert!(
        opened.is_file() && stable(&named, &opened),
        "Worker Log input changed while opening"
    );
    let mut raw = Vec::new();
    (&file)
        .take(length as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read Worker Log input");
    let after = file.metadata().expect("inspect Log input after reading");
    let named_after = fs::symlink_metadata(path).expect("inspect Log pathname after reading");
    assert!(
        raw.len() == length && stable(&opened, &after) && stable(&after, &named_after),
        "Worker Log input changed while reading"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker Log requires a Linux aarch64 build host")
}

fn check_sources(root: &Path) {
    use std::os::unix::fs::PermissionsExt;
    for &(name, bytes, mode, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            fs::symlink_metadata(&path)
                .expect("Log source mode")
                .permissions()
                .mode()
                & 0o777,
            mode,
            "Log source mode differs"
        );
        super::bind_bytes(&acquire(&path, bytes), bytes, digest, "Worker Log source");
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
                .expect("stage verified ARM Log artifact");
            output.sync_all().expect("sync verified ARM Log artifact");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "existing ARM Log artifact differs"
            );
        }
        Err(error) => panic!("cannot stage verified ARM Log artifact: {error}"),
    }
    assert_eq!(
        acquire(path, raw.len()),
        raw,
        "complete staged ARM Log bytes differ"
    );
}

/// Consume only the explicit ARM profile. Other values reach the original selector.
pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_log_append_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "log_append_aarch64_build.rs",
        "native/log_append_aarch64_v1/log_append_binding.rs",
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
        "native ARM Log requires a little-endian 64-bit Linux AArch64 host and target"
    );
    assert_eq!(
        binding::SCHEMA,
        "trnm.worker-log-append-aarch64-static-binding.v1"
    );
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "62649f3b05e84ef1309837de52958ca6df8fb923"
    );
    assert_eq!(binding::OBJECT_COUNT, 2);
    assert_eq!(binding::SHARED_ACK_OBJECT_COUNT, 6);
    assert_eq!(binding::TOTAL_OBJECT_COUNT, 8);
    assert_eq!(binding::ARCHIVE_BYTES, 111_390);
    assert_eq!(
        binding::ARCHIVE_SHA256,
        "3e6ab9aad0f8598191f8943e2ec53f6fe774d683953a63d01aa89f0e2df840f6"
    );
    assert_eq!(
        binding::EXPORTS,
        &[
            "trnm_worker_journal_append_log_borrowed_v1",
            "trnm_worker_journal_log_append_event_v1",
            "trnm_worker_journal_log_append_progress_v1",
            "wjla_encode_hia"
        ]
    );
    assert_eq!(binding::RUNTIME_IMPORTS, &["abort", "memcpy"]);
    assert_eq!(binding::SHARED_IMPORTS, &["trnm_worker_journal_append_v1"]);
    assert_eq!(binding::SHARED_ACK_ARCHIVE_BYTES, 368_938);
    assert_eq!(
        binding::SHARED_ACK_ARCHIVE_SHA256,
        "7717be7c478820b0e0f443a353f88ad4dd263df85998d410597ea4163e3f8f43"
    );
    assert_eq!(
        env::var_os("TRNM_WORKER_ACK_APPEND_PROFILE").as_deref(),
        Some(OsStr::new("aarch64-direct")),
        "ARM Log requires the explicit shared ARM Ack profile"
    );
    assert!(
        binding::SOURCES.len() >= 50
            && binding::SOURCES.len() <= 1024
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0)
            && binding::SOURCES
                .iter()
                .all(|(_, bytes, _, _)| *bytes <= 64 * 1024 * 1024),
        "complete ARM Log source roster is invalid"
    );
    for required in [
        "hia/platform/worker_journal_log_append_aarch64_v1/static_build.py",
        "hia/platform/worker_journal_log_append_aarch64_v1/static_binding.py",
        "hia/platform/worker_journal_log_append_aarch64_v1/adapter_linux_aarch64.S",
        "hia/platform/worker_journal_log_append_aarch64_v1/emitter.hepta",
        "hia/platform/worker_journal_log_append_aarch64_v1/borrowed_extents.py",
        "hia/platform/worker_journal_log_append_aarch64_v1/programs.py",
        "hia/platform/worker_journal_ack_append_aarch64_v1/static_build.py",
        "hia/platform/worker_journal_ack_append_aarch64_v1/static_binding.py",
        "hia/platform/worker_journal_ack_append_aarch64_v1/owner_sections.ld",
        "hia/src/worker_agent/journal_log_record_encode.hepta",
        "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/log_append_aarch64_build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/ack_append_aarch64_build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/log_append.rs",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_log_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_log_append.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json",
        "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_binding.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_direct.hex",
        "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld",
    ] {        assert!(
            binding::SOURCES
                .iter()
                .any(|(name, _, _, _)| *name == required),
            "ARM Log source closure omitted {required}"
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
        "ARM Log manifest",
    );
    check_sources(root);
    let encoded = acquire(&encoded_path, binding::ARCHIVE_HEX_BYTES);
    super::bind_bytes(
        &encoded,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "ARM Log archive hex",
    );
    assert!(
        encoded
            .iter()
            .all(|b| *b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
        "ARM Log archive hex is not canonical"
    );
    let text = std::str::from_utf8(&encoded).expect("ARM Log archive hex UTF-8");
    let archive = hex::decode(text.lines().collect::<String>()).expect("decode ARM Log archive");
    super::bind_bytes(
        &archive,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "ARM Log archive",
    );
    assert!(archive.starts_with(b"!<arch>\n"), "ARM Log archive header");
    assert_eq!(
        binding::SHARED_ACK_MANIFEST_PATH,
        "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json"
    );
    let shared_path = closed_path(root, binding::SHARED_ACK_MANIFEST_PATH);
    let shared = acquire(&shared_path, binding::SHARED_ACK_MANIFEST_BYTES);
    super::bind_bytes(
        &shared,
        binding::SHARED_ACK_MANIFEST_BYTES,
        binding::SHARED_ACK_MANIFEST_SHA256,
        "ARM Log shared Ack manifest",
    );

    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_log_append_aarch64_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    stage(&output.join(format!("lib{library}.a")), &archive);
    check_sources(root);
    assert_eq!(
        acquire(&manifest_path, manifest.len()),
        manifest,
        "ARM Log manifest changed"
    );
    assert_eq!(
        acquire(&encoded_path, encoded.len()),
        encoded,
        "ARM Log archive hex changed"
    );
    assert_eq!(
        acquire(&shared_path, shared.len()),
        shared,
        "ARM Log shared Ack manifest changed"
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=worker_log_append=aarch64-direct");
    println!("cargo::metadata=log_append_requires_ack=aarch64-direct");
    println!("cargo::rustc-cfg=worker_log_append_hia");
    true
}
