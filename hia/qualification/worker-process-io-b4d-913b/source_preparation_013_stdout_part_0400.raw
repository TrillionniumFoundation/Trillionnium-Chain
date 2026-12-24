//! Explicit selection and source binding for the two ordinary Worker decisions.
use std::{env, ffi::OsStr, fs, io::Write, path::Path, path::PathBuf};

mod binding {
    include!("native/current_profiles_v5/worker_decisions_binding.rs");
}

const PROFILE: &str = "TRNM_WORKER_DECISIONS_PROFILE";
const MANIFEST: &str = "native/current_profiles_v5/worker_decisions_source.json";
const ARCHIVE: &str = "native/current_profiles_v5/worker_decisions_selfhost.hex";

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Worker decisions source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect Worker decisions source path")
                .file_type()
                .is_symlink(),
            "Worker decisions source path is a symlink"
        );
    }
    path
}

fn check_sources(root: &Path) {
    for &(name, bytes, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        super::bind_bytes(
            &super::acquire(&path, bytes),
            bytes,
            digest,
            "Worker decisions source",
        );
    }
}

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_decisions_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for path in [
        "decisions_build.rs",
        "native/current_profiles_v5/worker_decisions_binding.rs",
        MANIFEST,
        ARCHIVE,
    ] {
        println!("cargo::rerun-if-changed={path}");
    }
    let Some(profile) = env::var_os(PROFILE) else {
        return;
    };
    assert!(
        env::var_os("CARGO_FEATURE_DECISIONS_CANDIDATE").is_some(),
        "Worker decisions profile requires the decisions-candidate boundary feature"
    );
    assert_eq!(
        profile,
        OsStr::new("selfhost"),
        "unsupported Worker decisions profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker decisions require x86_64-unknown-linux-gnu host and target"
    );
    assert_eq!(
        binding::COMPILER_SHA256,
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    );
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "f33d8da316de8fdf27b504371f1a5310997ff548"
    );
    assert!(
        !binding::SOURCES.is_empty()
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0),
        "Worker decisions source roster is empty, repeated or unordered"
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory.ancestors().nth(3).expect("Chain source root");
    let manifest_path = closed_path(&directory, MANIFEST);
    super::bind_bytes(
        &super::acquire(&manifest_path, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Worker decisions manifest",
    );
    check_sources(root);
    let encoded = super::acquire(
        &closed_path(&directory, ARCHIVE),
        binding::ARCHIVE_HEX_BYTES,
    );
    let encoded = std::str::from_utf8(&encoded).expect("Worker decisions archive hex text");
    let compact: String = encoded.lines().collect();
    let raw = hex::decode(compact).expect("decode Worker decisions static archive");
    super::bind_bytes(
        &raw,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "Worker decisions archive",
    );
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "Worker decisions archive header"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_decisions_hia_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    let path = output.join(format!("lib{library}.a"));
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(mut file) => {
            file.write_all(&raw)
                .expect("stage Worker decisions archive");
            file.sync_all().expect("sync Worker decisions archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            super::bind_bytes(
                &super::acquire(&path, raw.len()),
                raw.len(),
                binding::ARCHIVE_SHA256,
                "existing Worker decisions archive",
            );
        }
        Err(error) => panic!("cannot stage Worker decisions archive: {error}"),
    }
    check_sources(root);
    super::bind_bytes(
        &super::acquire(&manifest_path, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Worker decisions manifest after staging",
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=worker_decisions=selfhost");
    println!("cargo::rustc-cfg=worker_decisions_hia");
}
