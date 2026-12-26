//! Source-bound leaf owner selected by the existing Worker decisions profile.
use std::{env, ffi::OsStr, fs, io::Write, path::Path, path::PathBuf};

mod binding {
    include!("native/shell_leaf_v1/shell_leaf_binding.rs");
}

const MANIFEST: &str = "native/shell_leaf_v1/shell_leaf_manifest.json";
const ARCHIVE: &str = "native/shell_leaf_v1/shell_leaf_archive.hex";

fn check_sources(root: &Path) {
    assert!(
        !binding::SOURCES.is_empty()
            && binding::SOURCES
                .windows(2)
                .all(|rows| rows[0].0 < rows[1].0),
        "Worker shell leaf source roster is empty, repeated or unordered"
    );
    for &(name, length, digest) in binding::SOURCES {
        assert!(
            !name.is_empty()
                && !name.starts_with('/')
                && !name.contains(['\\', '\n', '\r', '\0'])
                && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
            "invalid Worker shell leaf source path"
        );
        let path = root.join(name);
        println!("cargo::rerun-if-changed={}", path.display());
        super::bind_bytes(&super::acquire(&path, length), length, digest, name);
    }
}

pub(super) fn configure() {
    const PROFILE: &str = "TRNM_WORKER_DECISIONS_PROFILE";
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "shell_leaf_build.rs",
        "native/shell_leaf_v1/shell_leaf_binding.rs",
        MANIFEST,
        ARCHIVE,
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    let Some(profile) = env::var_os(PROFILE) else {
        return;
    };
    assert!(
        env::var_os("CARGO_FEATURE_DECISIONS_CANDIDATE").is_some(),
        "Worker shell leaf requires the decisions-candidate boundary feature"
    );
    assert_eq!(
        profile,
        OsStr::new("selfhost"),
        "unsupported Worker decisions profile"
    );
    assert!(
        env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker shell leaf requires x86_64-unknown-linux-gnu host and target"
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory.ancestors().nth(3).expect("Chain source root");
    check_sources(root);
    let manifest = directory.join(MANIFEST);
    super::bind_bytes(
        &super::acquire(&manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Worker shell leaf manifest",
    );
    let encoded = super::acquire(&directory.join(ARCHIVE), binding::ARCHIVE_HEX_BYTES);
    let compact: String = std::str::from_utf8(&encoded)
        .expect("Worker shell leaf archive hex")
        .lines()
        .collect();
    let raw = hex::decode(compact).expect("decode Worker shell leaf archive");
    super::bind_bytes(
        &raw,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "Worker shell leaf archive",
    );
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "Worker shell leaf archive header"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_shell_leaf_hia_{}",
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
                .expect("stage verified Worker shell leaf archive");
            file.sync_all().expect("sync Worker shell leaf archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            super::bind_bytes(
                &super::acquire(&path, binding::ARCHIVE_BYTES),
                binding::ARCHIVE_BYTES,
                binding::ARCHIVE_SHA256,
                "existing Worker shell leaf archive",
            );
        }
        Err(error) => panic!("cannot stage Worker shell leaf archive: {error}"),
    }
    check_sources(root);
    super::bind_bytes(
        &super::acquire(&manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Worker shell leaf manifest after staging",
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=WORKER_SHELL_LEAF=selfhost");
}
