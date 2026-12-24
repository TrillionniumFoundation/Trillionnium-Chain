//! Explicit selection of the separately archived Worker journal read-framing candidate.
use std::{
    env, fs,
    path::{Path, PathBuf},
};
mod binding {
    include!("native/journal_read_framing_binding.rs");
}

pub(super) fn configure() {
    const PROFILE: &str = "TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_read_framing_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = env::var_os(PROFILE) else {
        return;
    };
    assert!(
        env::var_os("CARGO_FEATURE_JOURNAL_READ_FRAMING_CANDIDATE").is_some(),
        "Worker journal read-framing profile requires journal-read-framing-candidate"
    );
    assert_eq!(
        profile,
        std::ffi::OsStr::new("selfhost"),
        "unsupported Worker journal read-framing profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker journal read-framing requires x86_64-unknown-linux-gnu host and target"
    );
    for (name, length, digest) in binding::SOURCES {
        let path = Path::new("../../..").join(name);
        println!("cargo::rerun-if-changed={}", path.display());
        super::bind_bytes(&super::acquire(&path, *length), *length, digest, name);
    }
    let manifest = Path::new("native/journal_read_framing_manifest.json");
    println!("cargo::rerun-if-changed={}", manifest.display());
    super::bind_bytes(
        &super::acquire(manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "journal read framing manifest",
    );
    let image = Path::new("native/journal_read_framing_archive.hex");
    println!("cargo::rerun-if-changed={}", image.display());
    let raw = super::acquire(image, binding::ARCHIVE_HEX_BYTES);
    let compact: String = std::str::from_utf8(&raw)
        .expect("journal read framing archive hex")
        .lines()
        .collect();
    let bytes = hex::decode(compact).expect("decode journal read framing archive");
    super::bind_bytes(
        &bytes,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "journal read framing archive",
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let path = out.join("libtrnm_worker_journal_read_framing_hia.a");
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(mut file) => {
            use std::io::Write;
            file.write_all(&bytes)
                .expect("write verified journal read framing archive");
            file.sync_all().expect("sync journal read framing archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            super::bind_bytes(
                &super::acquire(&path, binding::ARCHIVE_BYTES),
                binding::ARCHIVE_BYTES,
                binding::ARCHIVE_SHA256,
                "existing journal read framing archive",
            );
        }
        Err(error) => panic!("cannot stage journal read framing archive: {error}"),
    }
    println!("cargo::rustc-link-search=native={}", out.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_journal_read_framing_hia");
    println!("cargo::rustc-cfg=worker_journal_read_framing_hia");
    println!("cargo::metadata=WORKER_JOURNAL_READ_FRAMING=selfhost");
}
