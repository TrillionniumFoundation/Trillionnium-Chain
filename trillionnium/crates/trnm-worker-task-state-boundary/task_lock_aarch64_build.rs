//! Source-bound AArch64 TaskExecutionLock static selection.
//! The original x86_64 selector remains a separate unchanged module.

use sha2::{Digest, Sha256};
use std::ffi::OsStr;
use std::fs;
#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
use std::io::Read;
use std::io::Write;
use std::path::{Path, PathBuf};

const PROFILE: &str = "TRNM_WORKER_TASK_LOCK_PROFILE";
const MANIFEST: &str = "native/task_lock_aarch64_v1/task_lock_source.json";
const BINDING: &str = "native/task_lock_aarch64_v1/task_lock_binding.rs";
const ARCHIVE: &str = "native/task_lock_aarch64_v1/task_lock_direct.hex";
const SCRIPT: &str = "native/task_lock_aarch64_v1/task_lock_sections.ld";
const DIRECT_ENTRY: &str = "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8";
const TOOLCHAIN: &str = "62649f3b05e84ef1309837de52958ca6df8fb923";
const TARGET: &str = "aarch64-unknown-linux-gnu";
const MAX_INPUT_BYTES: usize = 64 * 1024 * 1024;

// This table is deterministically generated from the actual native build's
// manifest. Keeping a typed projection avoids changing the retained original
// Cargo dependency graph merely to parse build metadata. Qualification checks
// the complete table against the exact raw JSON whose digest is pinned below.
mod binding {
    include!("native/task_lock_aarch64_v1/task_lock_binding.rs");
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn acquire(path: &Path, maximum: usize) -> Vec<u8> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

    let named = fs::symlink_metadata(path).expect("inspect native Worker task-lock build input");
    assert!(named.is_file(), "task-lock input must be a regular file");
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o100000) // AArch64 O_NONBLOCK | O_NOFOLLOW
        .open(path)
        .expect("open native Worker task-lock build input");
    let opened = file.metadata().expect("inspect held task-lock build input");
    assert!(
        opened.is_file()
            && opened.nlink() == 1
            && opened.dev() == named.dev()
            && opened.ino() == named.ino()
            && opened.len() == named.len()
            && opened.len() <= maximum as u64,
        "task-lock input is aliased, replaced or exceeds its bound"
    );
    let mut raw = Vec::new();
    file.take(maximum as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read held native Worker task-lock input");
    assert_eq!(
        raw.len() as u64,
        opened.len(),
        "task-lock input extent changed"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker task-lock requires a Linux AArch64 build host")
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn kernel_page_bytes() -> usize {
    unsafe extern "C" {
        fn getpagesize() -> std::ffi::c_int;
    }
    // This libc query has no pointer arguments and does not mutate caller data.
    let page = unsafe { getpagesize() };
    assert!(
        page > 0,
        "cannot determine native TaskLock kernel page size"
    );
    page as usize
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn kernel_page_bytes() -> usize {
    panic!("native TaskLock requires a Linux AArch64 build host")
}

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid native Worker task-lock source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect native Worker task-lock source path")
                .file_type()
                .is_symlink(),
            "native Worker task-lock source path is a symlink"
        );
    }
    path
}

fn identity(bytes: usize, sha: &str) {
    assert!(bytes <= MAX_INPUT_BYTES, "task-lock input is too large");
    assert!(
        sha.len() == 64
            && sha
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "invalid task-lock input SHA-256"
    );
}

fn bind(raw: &[u8], bytes: usize, sha: &str) {
    identity(bytes, sha);
    assert_eq!(
        raw.len(),
        bytes,
        "native Worker task-lock byte count differs"
    );
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        sha,
        "native Worker task-lock source/artifact identity differs"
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
                .expect("stage verified native task-lock input");
            file.sync_all()
                .expect("sync verified native task-lock input");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "staged task-lock input differs"
            );
        }
        Err(error) => panic!("cannot stage verified native task-lock input: {error}"),
    }
}

pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_task_lock_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-changed=task_lock_aarch64_build.rs");
    for path in [MANIFEST, BINDING, ARCHIVE, SCRIPT] {
        println!("cargo::rerun-if-changed={path}");
    }
    let Some(profile) = std::env::var_os(PROFILE) else {
        // --all-features alone never selects an architecture-specific owner.
        return false;
    };
    if profile != OsStr::new("aarch64-direct") {
        return false;
    }
    assert_eq!(
        profile,
        OsStr::new("aarch64-direct"),
        "unsupported Worker task-lock profile"
    );
    assert!(
        std::env::var_os("CARGO_FEATURE_TASK_LOCK_CANDIDATE").is_some(),
        "native Worker task-lock requires the explicit task-lock-candidate feature"
    );
    assert!(
        std::env::var("TARGET").as_deref() == Ok(TARGET)
            && std::env::var("HOST").as_deref() == Ok(TARGET),
        "native Worker task-lock requires aarch64-unknown-linux-gnu host and target"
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
        "reviewed native Worker task-lock binding identity differs"
    );
    assert_eq!(
        binding::SCHEMA,
        "trnm.worker-task-lock-aarch64-static-binding.v2"
    );
    assert_eq!(binding::TARGET, TARGET);
    assert_eq!(binding::TOOLCHAIN_REVISION, TOOLCHAIN);
    assert_eq!(binding::DIRECT_ENTRY_SHA256, DIRECT_ENTRY);
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(
        binding::PATH_ENTRY_PROFILE,
        "trnm.worker-task-lock.aarch64-rust-slice-extent.v1"
    );
    const { assert!(!binding::PATH_HAS_FIXED_BUSINESS_CAPACITY) };
    assert_eq!(binding::PATH_LENGTH_REPRESENTATION_MAX, isize::MAX as usize);
    assert_eq!(binding::KERNEL_PAGE_BYTES, 4096);
    assert_eq!(kernel_page_bytes(), binding::KERNEL_PAGE_BYTES);
    assert_eq!(
        binding::EXPORTS,
        &[
            "trnm_worker_task_lock_acquire_v1",
            "trnm_worker_task_lock_release_v1",
            "trnm_worker_task_lock_snapshot_v1"
        ]
    );
    assert!(
        binding::RUNTIME_IMPORTS.is_empty(),
        "unexpected task-lock runtime import"
    );

    let sources = binding::SOURCES;
    assert!(
        !sources.is_empty()
            && sources.len() <= 512
            && sources.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "task-lock source roster is invalid"
    );
    for required in [
        "hia/src/worker_agent/task_lock_path.hepta",
        "hia/platform/worker_task_lock_aarch64_v1/adapter_linux_aarch64.S",
        "hia/platform/worker_task_lock_aarch64_v1/emitter.hepta",
        "hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld",
        "hia/platform/worker_task_lock_aarch64_v1/contract.py",
        "hia/platform/worker_task_lock_aarch64_v1/elf_binding.py",
        "hia/platform/worker_task_lock_aarch64_v1/static_binding.py",
        "hia/platform/worker_task_lock_aarch64_v1/static_build.py",
        "hia/platform/worker_task_lock_aarch64_v1/borrowed_extents.py",
        "hia/platform/worker_task_lock_aarch64_v1/wide_path_binding.py",
        "hia/platform/worker_clock_aarch64_v1/static_build.py",
        "hia/tools/direct_target.py",
        "hia/toolchain-targets.lock.json",
        "hia/platform/worker_journal_lock_aarch64_v1/contract.py",
        "hia/platform/worker_journal_file_aarch64_v1/contract.py",
        "hia/toolchain.lock.json",
    ] {
        assert!(
            sources.iter().any(|(name, _, _)| *name == required),
            "task-lock source closure omitted {required}"
        );
    }
    for &(name, bytes, sha) in sources {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        identity(bytes, sha);
        bind(&acquire(&path, bytes), bytes, sha);
    }

    let encoded = acquire(&closed_path(&directory, ARCHIVE), 4 * 1024 * 1024);
    let encoded =
        std::str::from_utf8(&encoded).expect("native task-lock archive hex must be UTF-8");
    assert!(
        encoded
            .bytes()
            .all(|b| b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "native task-lock archive has noncanonical hex text"
    );
    let compact: String = encoded.lines().collect();
    let archive = hex::decode(compact).expect("decode native task-lock static archive");
    bind(&archive, binding::ARCHIVE_BYTES, binding::ARCHIVE_SHA256);
    assert!(
        archive.starts_with(b"!<arch>\n"),
        "native task-lock artifact is not a static archive"
    );

    let script = acquire(&closed_path(&directory, SCRIPT), 16 * 1024);
    assert_eq!(
        binding::SCRIPT_PATH,
        "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_sections.ld"
    );
    bind(&script, binding::SCRIPT_BYTES, binding::SCRIPT_SHA256);
    let original_script = closed_path(
        root,
        "hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld",
    );
    assert_eq!(
        script,
        acquire(&original_script, 16 * 1024),
        "native task-lock final linker layout changed"
    );

    let output = PathBuf::from(std::env::var_os("OUT_DIR").expect("Cargo output directory"));
    let archive_digest = hex::encode(Sha256::digest(&archive));
    let library = format!("trnm_worker_task_lock_aarch64_{}", &archive_digest[..16]);
    stage(&output.join(format!("lib{library}.a")), &archive);
    let script_digest = hex::encode(Sha256::digest(&script));
    let staged_script = output.join(format!("task_lock_{}.ld", &script_digest[..16]));
    stage(&staged_script, &script);
    assert_eq!(
        acquire(&manifest_path, manifest_raw.len()),
        manifest_raw,
        "task-lock binding changed during staging"
    );
    for &(name, bytes, sha) in sources {
        let path = closed_path(root, name);
        bind(&acquire(&path, bytes), bytes, sha);
    }

    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!(
        "cargo::metadata=task_lock_linker_script={}",
        staged_script.display()
    );
    println!("cargo::metadata=task_lock_profile=aarch64-direct");
    println!("cargo::rustc-cfg=worker_task_lock_hia");
    true
}
