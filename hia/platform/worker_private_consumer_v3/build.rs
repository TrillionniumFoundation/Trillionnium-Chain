//! Explicit selection and exact source binding for all three private entries.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::Write,
    path::{Path, PathBuf},
};

const PROFILE: &str = "TRNM_WORKER_PRIVATE_SUBMISSION_PROFILE";
const BASE: &str = "trillionnium/crates/trnm-worker-task-state-boundary/native/";
const MAX_BYTES: usize = 64 * 1024 * 1024;

mod binding {
    include!("../trnm-worker-task-state-boundary/native/private_submission_v6_binding.rs");
}

#[cfg(target_os = "linux")]
fn acquire(path: &Path, maximum: usize) -> Vec<u8> {
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let named = fs::symlink_metadata(path).expect("inspect private v6 input");
    assert!(named.is_file(), "private v6 input is not a regular file");
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o400000)
        .open(path)
        .expect("open private v6 input");
    let held = file.metadata().expect("inspect private v6 held input");
    assert!(
        held.is_file()
            && held.nlink() == 1
            && held.dev() == named.dev()
            && held.ino() == named.ino()
            && held.len() == named.len()
            && held.len() <= maximum as u64,
        "private v6 source changed, is aliased or oversized"
    );
    let mut raw = Vec::new();
    file.take(maximum as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read private v6 input");
    assert_eq!(
        raw.len() as u64,
        held.len(),
        "private v6 input extent changed"
    );
    raw
}

#[cfg(not(target_os = "linux"))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("private v6 selected build requires a Linux host")
}

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "private v6 source path is not canonical"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect private v6 source path")
                .file_type()
                .is_symlink(),
            "private v6 source path is linked"
        );
    }
    path
}

fn bind(raw: &[u8], bytes: usize, digest: &str) {
    assert!(
        bytes <= MAX_BYTES
            && digest.len() == 64
            && digest
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)),
        "invalid private v6 identity"
    );
    assert_eq!(raw.len(), bytes, "private v6 source length differs");
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        digest,
        "private v6 source identity differs"
    );
}

fn stage(path: &Path, raw: &[u8]) {
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
    {
        Ok(mut file) => {
            file.write_all(raw).expect("write private v6 link input");
            file.sync_all().expect("sync private v6 link input");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "private v6 staged input differs"
            );
        }
        Err(error) => panic!("cannot stage private v6 input: {error}"),
    }
}

fn bind_sources(root: &Path) {
    let candidate = binding::CANDIDATE_SOURCES;
    assert!(
        candidate.len() == 9 && candidate.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "private v6 candidate source roster differs"
    );
    for required in [
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/src/private_submission_dispatch.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_submission_v6.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_native_v6/custody.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_submission_consumer_tests.rs",
        "trillionnium/crates/trnm-worker-agent/private_submission_v6_build.rs",
    ] {
        assert!(
            candidate.iter().any(|(name, _, _)| *name == required),
            "private v6 candidate omitted {required}"
        );
    }
    assert!(
        (20..=4096).contains(&binding::SOURCES.len())
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0),
        "private v6 base source roster differs"
    );
    for required in [
        "hia/platform/worker_private_consumer_v3/transform.py",
        "hia/platform/worker_private_consumer_v3/dispatch.rs",
        "hia/platform/worker_private_consumer_v3/build.rs",
        "hia/platform/worker_private_submission_facade_v6/entry.rs",
        "hia/platform/worker_private_resource_custody_v3/rust_boundary.rs",
        "hia/platform/worker_private_automatic_continuation_v5/rust_boundary.rs",
        "hia/platform/worker_private_manual_continuation_v4/rust_boundary.rs",
        "trillionnium/Cargo.lock",
    ] {
        assert!(
            binding::SOURCES
                .iter()
                .any(|(name, _, _)| *name == required),
            "private v6 source roster omitted {required}"
        );
    }
    for &(name, bytes, digest) in binding::SOURCES {
        if candidate.iter().any(|(effective, _, _)| *effective == name) {
            continue;
        }
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        bind(&acquire(&path, bytes), bytes, digest);
    }
    for &(name, bytes, digest) in candidate {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        bind(&acquire(&path, bytes), bytes, digest);
    }
}

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_private_submission_v6_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-changed=private_submission_v6_build.rs");
    for artifact in [
        "private_submission_v6_source.json",
        "private_submission_v6_selfhost.hex",
        "private_submission_v6_sections.ld",
        "private_submission_v6_binding.rs",
    ] {
        println!("cargo::rerun-if-changed=../trnm-worker-task-state-boundary/native/{artifact}");
    }
    let Some(mode) = env::var_os(PROFILE) else {
        return;
    };
    assert_eq!(
        mode,
        std::ffi::OsStr::new("selfhost-v6"),
        "unsupported private submission profile"
    );
    assert!(
        env::var_os("CARGO_FEATURE_WORKER_PRIVATE_SUBMISSION_CANDIDATE").is_some(),
        "private v6 selection requires worker-private-submission-candidate"
    );
    assert!(
        env::var_os("TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE").is_none(),
        "private v6 selection cannot mix the legacy private owner bridge"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "private v6 selection requires x86_64-unknown-linux-gnu host and target"
    );
    assert_eq!(
        binding::COMPILER_SHA256,
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    );
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "f33d8da316de8fdf27b504371f1a5310997ff548"
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker directory"));
    let root = directory.ancestors().nth(3).expect("Chain root");
    let manifest_path = closed_path(
        root,
        &(BASE.to_owned() + "private_submission_v6_source.json"),
    );
    let manifest = acquire(&manifest_path, 4 * 1024 * 1024);
    bind(&manifest, manifest.len(), binding::MANIFEST_SHA256);
    bind_sources(root);
    let encoded = acquire(
        &closed_path(
            root,
            &(BASE.to_owned() + "private_submission_v6_selfhost.hex"),
        ),
        MAX_BYTES,
    );
    let encoded = std::str::from_utf8(&encoded).expect("private v6 archive hex");
    let raw = hex::decode(encoded.lines().collect::<String>()).expect("decode private v6 archive");
    bind(&raw, binding::ARCHIVE_BYTES, binding::ARCHIVE_SHA256);
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "private v6 archive header differs"
    );
    let script = acquire(
        &closed_path(
            root,
            &(BASE.to_owned() + "private_submission_v6_sections.ld"),
        ),
        MAX_BYTES,
    );
    bind(&script, binding::SCRIPT_BYTES, binding::SCRIPT_SHA256);
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_private_submission_v6_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    stage(&out.join(format!("lib{library}.a")), &raw);
    let script_path = out.join("private_submission_v6_sections.ld");
    assert!(
        script_path.is_absolute()
            && !script_path
                .as_os_str()
                .to_string_lossy()
                .contains([',', '\n', '\r', '\0']),
        "private v6 linker path is invalid"
    );
    stage(&script_path, &script);
    bind(
        &acquire(&manifest_path, manifest.len()),
        manifest.len(),
        binding::MANIFEST_SHA256,
    );
    bind_sources(root);
    println!("cargo::rustc-link-search=native={}", out.display());
    println!("cargo::rustc-link-lib=static:+whole-archive={library}");
    // Rust's section garbage collection can otherwise discard unused legacy
    // clock entries from the required complete nineteen-object image. Pin all
    // exact source-bound global definitions, including every genuine HIA text.
    assert!(
        binding::NATIVE_GLOBALS.len() == 43
            && binding::NATIVE_GLOBALS
                .windows(2)
                .all(|pair| pair[0] < pair[1]),
        "private v6 complete native global roster differs"
    );
    for symbol in binding::NATIVE_GLOBALS {
        assert!(
            !symbol.is_empty()
                && symbol
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_'),
            "private v6 native global name is invalid"
        );
        println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,--undefined={symbol}");
    }
    println!(
        "cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-T,{}",
        script_path.display()
    );
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,noexecstack,-z,relro,-z,now");
    println!("cargo::rustc-cfg=worker_private_submission_v6_hia");
}
