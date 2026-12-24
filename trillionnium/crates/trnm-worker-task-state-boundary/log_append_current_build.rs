// Current publication adapter. Original selector and historical bindings remain unchanged.
//! Source-bound static Log append selection. No runtime library path is accepted.

use sha2::{Digest, Sha256};
use std::ffi::OsStr;
use std::fs;
#[cfg(target_os = "linux")]
use std::io::Read;
use std::io::Write;
use std::path::{Path, PathBuf};

const PROFILE: &str = "TRNM_WORKER_LOG_APPEND_PROFILE";
const MANIFEST: &str = "native/current_profiles_v1/log_append_source.json";
const BINDING: &str = "native/current_profiles_v1/log_append_binding.rs";
const ARCHIVE: &str = "native/current_profiles_v1/log_append_selfhost.hex";
const ACK_PROFILE: &str = "TRNM_WORKER_ACK_APPEND_PROFILE";
const ACK_MANIFEST: &str = "native/current_profiles_v1/ack_append_source.json";
const ACK_ARCHIVE: &str = "native/current_profiles_v1/ack_append_selfhost.hex";
const SCRIPT: &str = "native/current_profiles_v1/ack_append_sections.ld";
const COMPILER: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
const TOOLCHAIN: &str = "f33d8da316de8fdf27b504371f1a5310997ff548";
const TARGET: &str = "x86_64-unknown-linux-gnu";
const MAX_INPUT_BYTES: usize = 64 * 1024 * 1024;

// This table is deterministically generated from the actual native build's
// manifest. Keeping a typed projection avoids changing the retained original
// Cargo dependency graph merely to parse build metadata. Qualification checks
// the complete table against the exact raw JSON whose digest is pinned below.
mod binding {
    include!("native/current_profiles_v1/log_append_binding.rs");
}

#[cfg(target_os = "linux")]
fn acquire(path: &Path, maximum: usize) -> Vec<u8> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

    let named = fs::symlink_metadata(path).expect("inspect native Worker Log append build input");
    assert!(named.is_file(), "Log append input must be a regular file");
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o400000) // O_NONBLOCK | O_NOFOLLOW
        .open(path)
        .expect("open native Worker Log append build input");
    let opened = file
        .metadata()
        .expect("inspect held Log append build input");
    assert!(
        opened.is_file()
            && opened.nlink() == 1
            && opened.dev() == named.dev()
            && opened.ino() == named.ino()
            && opened.len() == named.len()
            && opened.len() <= maximum as u64,
        "Log append input is aliased, replaced or exceeds its bound"
    );
    let mut raw = Vec::new();
    file.take(maximum as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read held native Worker Log append input");
    assert_eq!(
        raw.len() as u64,
        opened.len(),
        "Log append input extent changed"
    );
    raw
}

#[cfg(not(target_os = "linux"))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker Log append requires a Linux build host")
}

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid native Worker Log append source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect native Worker Log append source path")
                .file_type()
                .is_symlink(),
            "native Worker Log append source path is a symlink"
        );
    }
    path
}

fn identity(bytes: usize, sha: &str) {
    assert!(bytes <= MAX_INPUT_BYTES, "Log append input is too large");
    assert!(
        sha.len() == 64
            && sha
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "invalid Log append input SHA-256"
    );
}

fn bind(raw: &[u8], bytes: usize, sha: &str) {
    identity(bytes, sha);
    assert_eq!(
        raw.len(),
        bytes,
        "native Worker Log append byte count differs"
    );
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        sha,
        "native Worker Log append source/artifact identity differs"
    );
}

fn stage(path: &Path, raw: &[u8]) {
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
    {
        Ok(mut file) => {
            file.write_all(raw)
                .expect("stage verified native Log append input");
            file.sync_all()
                .expect("sync verified native Log append input");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "staged Log append input differs"
            );
        }
        Err(error) => panic!("cannot stage verified native Log append input: {error}"),
    }
}

fn archive(directory: &Path, name: &str, bytes: usize, sha: &str) -> Vec<u8> {
    let encoded = acquire(&closed_path(directory, name), 4 * 1024 * 1024);
    let encoded =
        std::str::from_utf8(&encoded).expect("native Log append archive hex must be UTF-8");
    assert!(
        encoded
            .bytes()
            .all(|b| b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "native Log append archive has noncanonical hex text"
    );
    let compact: String = encoded.lines().collect();
    let raw = hex::decode(compact).expect("decode native Log append static archive");
    bind(&raw, bytes, sha);
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "native Log append artifact is not a static archive"
    );
    raw
}

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_log_append_hia)");
    for name in [PROFILE, ACK_PROFILE] {
        println!("cargo::rerun-if-env-changed={name}");
    }
    println!("cargo::rerun-if-changed=log_append_current_build.rs");
    for name in [
        MANIFEST,
        BINDING,
        ARCHIVE,
        ACK_MANIFEST,
        ACK_ARCHIVE,
        SCRIPT,
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    let Some(profile) = std::env::var_os(PROFILE) else {
        return;
    };
    assert_eq!(
        binding::PUBLICATION_NAMESPACE,
        "trnm.worker-four-profiles-current.v1"
    );
    assert_eq!(
        profile,
        OsStr::new("selfhost"),
        "unsupported Worker Log append profile"
    );
    assert_eq!(
        std::env::var_os(ACK_PROFILE).as_deref(),
        Some(OsStr::new("selfhost")),
        "native Worker Log append requires the shared Ack selfhost owner"
    );
    assert!(
        std::env::var("TARGET").as_deref() == Ok(TARGET)
            && std::env::var("HOST").as_deref() == Ok(TARGET),
        "native Worker Log append requires x86_64-unknown-linux-gnu host and target"
    );
    let directory =
        PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").expect("Cargo manifest directory"))
            .canonicalize()
            .expect("canonical Worker boundary directory");
    let root = directory.ancestors().nth(3).expect("Chain checkout root");
    let manifest_path = closed_path(&directory, MANIFEST);
    let manifest_raw = acquire(&manifest_path, 4 * 1024 * 1024);
    assert_eq!(
        hex::encode(Sha256::digest(&manifest_raw)),
        binding::MANIFEST_SHA256,
        "reviewed native Worker Log append binding identity differs"
    );
    assert_eq!(binding::SCHEMA, "trnm.worker-log-append-static-binding.v1");
    assert_eq!(binding::TARGET, TARGET);
    assert_eq!(binding::TOOLCHAIN_REVISION, TOOLCHAIN);
    assert_eq!(binding::COMPILER_SHA256, COMPILER);
    assert_eq!(
        binding::EXPORTS,
        &[
            "trnm_worker_journal_append_log_borrowed_v1",
            "trnm_worker_journal_log_append_event_v1",
            "trnm_worker_journal_log_append_progress_v1",
        ]
    );
    assert_eq!(
        binding::REQUIRED_IMPORTS,
        &["trnm_worker_journal_append_v1"],
        "unexpected thin Log append import"
    );
    let sources = binding::SOURCES;
    assert!(
        !sources.is_empty()
            && sources.len() <= 10_000
            && sources.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "Log append source roster is invalid"
    );
    for required in [
        "hia/src/worker_agent/journal_log_record_encode.hepta",
        "hia/platform/worker_journal_log_append/adapter_linux_x64.S",
        "hia/platform/worker_journal_log_append/emitter.hepta",
        "hia/platform/worker_journal_log_append/contract.py",
        "hia/platform/worker_journal_log_append/static_build.py",
        "hia/platform/worker_journal_append/owner_sections.ld",
        "hia/platform/worker_journal_ack_append/static_build.py",
        "hia/toolchain.lock.json",
    ] {
        assert!(
            sources.iter().any(|(name, _, _)| *name == required),
            "Log append source closure omitted {required}"
        );
    }
    for &(name, bytes, sha) in sources {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        bind(&acquire(&path, bytes), bytes, sha);
    }
    let raw = archive(
        &directory,
        ARCHIVE,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
    );
    // Verify the actual shared artifact before staging the thin library. The
    // Ack configure call owns staging, source rechecks and its single linker
    // script. A second append object, reader image or cache is never linked.
    let ack_manifest_path = closed_path(&directory, ACK_MANIFEST);
    let ack_manifest = acquire(&ack_manifest_path, 4 * 1024 * 1024);
    assert_eq!(
        hex::encode(Sha256::digest(&ack_manifest)),
        binding::ACK_MANIFEST_SHA256,
        "Log append shared Ack manifest identity differs"
    );
    let ack = archive(
        &directory,
        ACK_ARCHIVE,
        binding::ACK_ARCHIVE_BYTES,
        binding::ACK_ARCHIVE_SHA256,
    );
    let script = acquire(&closed_path(&directory, SCRIPT), 16 * 1024);
    assert_eq!(
        binding::SHARED_SCRIPT_PATH,
        "trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v1/ack_append_sections.ld"
    );
    bind(
        &script,
        binding::SHARED_SCRIPT_BYTES,
        binding::SHARED_SCRIPT_SHA256,
    );
    assert_eq!(
        script,
        acquire(
            &closed_path(root, "hia/platform/worker_journal_append/owner_sections.ld"),
            16 * 1024
        ),
        "Log append shared final linker layout changed"
    );
    let output = PathBuf::from(std::env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_log_append_hia_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    stage(&output.join(format!("lib{library}.a")), &raw);
    assert_eq!(
        acquire(&manifest_path, manifest_raw.len()),
        manifest_raw,
        "Log append binding changed during staging"
    );
    assert_eq!(
        acquire(&ack_manifest_path, ack_manifest.len()),
        ack_manifest,
        "Log append shared Ack binding changed during staging"
    );
    assert_eq!(
        archive(
            &directory,
            ACK_ARCHIVE,
            binding::ACK_ARCHIVE_BYTES,
            binding::ACK_ARCHIVE_SHA256
        ),
        ack,
        "Log append shared Ack archive changed during staging"
    );
    assert_eq!(
        acquire(&closed_path(&directory, SCRIPT), 16 * 1024),
        script,
        "Log append shared script changed during staging"
    );
    for &(name, bytes, sha) in sources {
        bind(&acquire(&closed_path(root, name), bytes), bytes, sha);
    }
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=log_append_requires_ack=selfhost");
    println!("cargo::rustc-cfg=worker_log_append_hia");
}
