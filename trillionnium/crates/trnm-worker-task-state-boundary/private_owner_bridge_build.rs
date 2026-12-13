//! Build-time selection of the complete source-bound private-owner bridge object.
use sha2::{Digest, Sha256};
use std::{
    env,
    ffi::OsStr,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

const PROFILE: &str = "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE";
const MANIFEST: &str = "native/private_owner_bridge_source.json";
const ARCHIVE: &str = "native/private_owner_bridge_selfhost.hex";
const MAX_BYTES: usize = 64 * 1024 * 1024;

mod binding {
    include!("native/private_owner_bridge_binding.rs");
}

#[cfg(target_os = "linux")]
fn acquire(path: &Path, maximum: usize) -> Vec<u8> {
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let named = fs::symlink_metadata(path).expect("inspect native private-owner bridge input");
    assert!(
        named.is_file(),
        "native private-owner bridge input is not a regular file"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o400000)
        .open(path)
        .expect("open native private-owner bridge input");
    let held = file
        .metadata()
        .expect("inspect held native private-owner bridge input");
    assert!(
        held.is_file()
            && held.nlink() == 1
            && held.dev() == named.dev()
            && held.ino() == named.ino()
            && held.len() == named.len()
            && held.len() <= maximum as u64,
        "native private-owner bridge input changed, is aliased or exceeds its bound"
    );
    let mut raw = Vec::new();
    file.take(maximum as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read native private-owner bridge input");
    assert_eq!(
        raw.len() as u64,
        held.len(),
        "native private-owner bridge input extent changed"
    );
    raw
}

#[cfg(not(target_os = "linux"))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native private-owner bridge requires a Linux build host")
}

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid native private-owner bridge source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect native private-owner bridge path")
                .file_type()
                .is_symlink(),
            "native private-owner bridge source path is a symlink"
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
        "invalid native private-owner bridge input identity"
    );
    assert_eq!(
        raw.len(),
        bytes,
        "native private-owner bridge input length differs"
    );
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        digest,
        "native private-owner bridge input identity differs"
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
                .expect("stage native private-owner bridge archive");
            file.sync_all()
                .expect("sync native private-owner bridge archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "staged native private-owner bridge archive differs"
            );
        }
        Err(error) => panic!("cannot stage native private-owner bridge archive: {error}"),
    }
}

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_private_owner_bridge_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "private_owner_bridge_build.rs",
        MANIFEST,
        ARCHIVE,
        "native/private_owner_bridge_binding.rs",
        "native/private_owner_bridge_sections.ld",
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    let Some(profile) = env::var_os(PROFILE) else {
        return;
    };
    assert_eq!(
        profile,
        OsStr::new("selfhost"),
        "unsupported Worker private-owner bridge profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker private-owner bridge requires x86_64-unknown-linux-gnu host and target"
    );
    assert_eq!(
        binding::COMPILER_SHA256,
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    );
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "f33d8da316de8fdf27b504371f1a5310997ff548"
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory.ancestors().nth(3).expect("Chain root");
    let manifest_path = closed_path(&directory, MANIFEST);
    let manifest = acquire(&manifest_path, 4 * 1024 * 1024);
    bind(&manifest, manifest.len(), binding::MANIFEST_SHA256);
    let sources = binding::SOURCES;
    assert!(
        (5..=512).contains(&sources.len()) && sources.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "native private-owner bridge source roster is incomplete or unordered"
    );
    for required in [
        "hia/platform/worker_private_owner_bridge/package.py",
        "hia/platform/worker_private_automatic_submission_v2/static_owner.py",
        "hia/platform/worker_private_automatic_submission_v2/build_owner.py",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/private_owner_bridge_build.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "hia/toolchain.lock.json",
    ] {
        assert!(
            sources.iter().any(|(name, _, _)| *name == required),
            "private owner bridge source roster omitted {required}"
        );
    }
    for &(name, bytes, digest) in sources {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        bind(&acquire(&path, bytes), bytes, digest);
    }
    let encoded = acquire(&closed_path(&directory, ARCHIVE), MAX_BYTES);
    let encoded =
        std::str::from_utf8(&encoded).expect("native private-owner bridge archive hex text");
    let compact: String = encoded.lines().collect();
    let raw = hex::decode(compact).expect("decode native private-owner bridge archive");
    bind(&raw, binding::ARCHIVE_BYTES, binding::ARCHIVE_SHA256);
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "native private-owner bridge archive header differs"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_private_owner_bridge_hia_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    stage(&output.join(format!("lib{library}.a")), &raw);
    bind(
        &acquire(&manifest_path, manifest.len()),
        manifest.len(),
        binding::MANIFEST_SHA256,
    );
    for &(name, bytes, digest) in sources {
        bind(&acquire(&closed_path(root, name), bytes), bytes, digest);
    }
    println!("cargo::rustc-link-search=native={}", output.display());
    let script = acquire(
        &closed_path(&directory, "native/private_owner_bridge_sections.ld"),
        MAX_BYTES,
    );
    bind(&script, binding::SCRIPT_BYTES, binding::SCRIPT_SHA256);
    let script_path = output.join("private_owner_bridge_sections.ld");
    stage(&script_path, &script);
    println!("cargo::rustc-link-lib=static:+whole-archive={library}");
    for symbol in [
        "trnm_worker_private_owner_context_v1",
        "trnm_worker_private_manual_append_v1",
        "trnm_worker_private_manual_submission_v1",
        "trnm_worker_private_automatic_submission_v1",
        "trnm_worker_private_automatic_submission_v2",
        "trnm_worker_private_automatic_diagnostic_release_v2",
    ] {
        println!("cargo::rustc-link-arg=-Wl,--undefined={symbol}");
    }
    println!("cargo::rustc-link-arg=-Wl,-T,{}", script_path.display());
    println!("cargo::rustc-link-arg=-Wl,-z,noexecstack,-z,relro,-z,now");
    println!("cargo::metadata=private_owner_bridge=selfhost");
    println!("cargo::rustc-cfg=worker_private_owner_bridge_hia");
}
