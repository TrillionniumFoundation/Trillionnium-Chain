//! Explicit selection of the separately archived Worker journal blank-record candidate.
use std::{
    env, fs,
    path::{Path, PathBuf},
};
mod binding {
    include!("native/current_profiles_v6/journal_blank_record_binding.rs");
}

pub(super) fn configure() {
    const PROFILE: &str = "TRNM_WORKER_JOURNAL_BLANK_RECORD_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_blank_record_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = env::var_os(PROFILE) else {
        return;
    };
    assert!(
        env::var_os("CARGO_FEATURE_JOURNAL_BLANK_RECORD_CANDIDATE").is_some(),
        "Worker journal blank-record profile requires journal-blank-record-candidate"
    );
    assert_eq!(
        profile,
        std::ffi::OsStr::new("selfhost"),
        "unsupported Worker journal blank-record profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker journal blank-record requires x86_64-unknown-linux-gnu host and target"
    );
    for (name, length, digest) in binding::SOURCES {
        let path = Path::new("../../..").join(name);
        println!("cargo::rerun-if-changed={}", path.display());
        super::bind_bytes(&super::acquire(&path, *length), *length, digest, name);
    }
    let manifest = Path::new("native/current_profiles_v6/journal_blank_record_manifest.json");
    println!("cargo::rerun-if-changed={}", manifest.display());
    super::bind_bytes(
        &super::acquire(manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "journal blank record manifest",
    );
    let image = Path::new("native/current_profiles_v6/journal_blank_record_archive.hex");
    println!("cargo::rerun-if-changed={}", image.display());
    let raw = super::acquire(image, binding::ARCHIVE_HEX_BYTES);
    let compact: String = std::str::from_utf8(&raw)
        .expect("journal blank record archive hex")
        .lines()
        .collect();
    let bytes = hex::decode(compact).expect("decode journal blank record archive");
    super::bind_bytes(
        &bytes,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "journal blank record archive",
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let path = out.join("libtrnm_worker_journal_blank_record_hia.a");
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(mut file) => {
            use std::io::Write;
            file.write_all(&bytes)
                .expect("write verified journal blank record archive");
            file.sync_all().expect("sync journal blank record archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            super::bind_bytes(
                &super::acquire(&path, binding::ARCHIVE_BYTES),
                binding::ARCHIVE_BYTES,
                binding::ARCHIVE_SHA256,
                "existing journal blank record archive",
            );
        }
        Err(error) => panic!("cannot stage journal blank record archive: {error}"),
    }
    println!("cargo::rustc-link-search=native={}", out.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_journal_blank_record_hia");
    println!("cargo::rustc-cfg=worker_journal_blank_record_hia");
    println!("cargo::metadata=WORKER_JOURNAL_BLANK_RECORD=selfhost");
}
