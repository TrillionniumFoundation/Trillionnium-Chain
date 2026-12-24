//! Explicit selection of the separately archived Worker journal append-line-break candidate.
use std::{
    env, fs,
    path::{Path, PathBuf},
};
mod binding {
    include!("native/current_profiles_v6/journal_append_line_break_binding.rs");
}

pub(super) fn configure() {
    const PROFILE: &str = "TRNM_WORKER_JOURNAL_APPEND_LINE_BREAK_PROFILE";
    println!("cargo::rustc-check-cfg=cfg(worker_journal_append_line_break_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let Some(profile) = env::var_os(PROFILE) else {
        return;
    };
    assert!(
        env::var_os("CARGO_FEATURE_JOURNAL_APPEND_LINE_BREAK_CANDIDATE").is_some(),
        "Worker journal append-line-break profile requires journal-append-line-break-candidate"
    );
    assert_eq!(
        profile,
        std::ffi::OsStr::new("selfhost"),
        "unsupported Worker journal append-line-break profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker journal append-line-break requires x86_64-unknown-linux-gnu host and target"
    );
    for (name, length, digest) in binding::SOURCES {
        let path = Path::new("../../..").join(name);
        println!("cargo::rerun-if-changed={}", path.display());
        super::bind_bytes(&super::acquire(&path, *length), *length, digest, name);
    }
    let manifest = Path::new("native/current_profiles_v6/journal_append_line_break_manifest.json");
    println!("cargo::rerun-if-changed={}", manifest.display());
    super::bind_bytes(
        &super::acquire(manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "journal append line break manifest",
    );
    let image = Path::new("native/current_profiles_v6/journal_append_line_break_archive.hex");
    println!("cargo::rerun-if-changed={}", image.display());
    let raw = super::acquire(image, binding::ARCHIVE_HEX_BYTES);
    let compact: String = std::str::from_utf8(&raw)
        .expect("journal append line break archive hex")
        .lines()
        .collect();
    let bytes = hex::decode(compact).expect("decode journal append line break archive");
    super::bind_bytes(
        &bytes,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "journal append line break archive",
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let path = out.join("libtrnm_worker_journal_append_line_break_hia.a");
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(mut file) => {
            use std::io::Write;
            file.write_all(&bytes)
                .expect("write verified journal append line break archive");
            file.sync_all()
                .expect("sync journal append line break archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            super::bind_bytes(
                &super::acquire(&path, binding::ARCHIVE_BYTES),
                binding::ARCHIVE_BYTES,
                binding::ARCHIVE_SHA256,
                "existing journal append line break archive",
            );
        }
        Err(error) => panic!("cannot stage journal append line break archive: {error}"),
    }
    println!("cargo::rustc-link-search=native={}", out.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_journal_append_line_break_hia");
    println!("cargo::rustc-cfg=worker_journal_append_line_break_hia");
    println!("cargo::metadata=WORKER_JOURNAL_APPEND_LINE_BREAK=selfhost");
}
