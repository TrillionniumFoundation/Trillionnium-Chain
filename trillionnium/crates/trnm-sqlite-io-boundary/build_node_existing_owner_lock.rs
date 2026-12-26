// Checked archive for existing-only owner-lock HIA.
use super::{acquire, bind, closed_path, decode_hex};
use std::{fs::OpenOptions, io::Write, path::Path};
mod binding {
    include!("native/node_existing_owner_lock_binding.rs");
}
const MANIFEST: &str = "native/node_existing_owner_lock_selfhost.manifest.json";
const ARCHIVE: &str = "native/node_existing_owner_lock_selfhost.hex";

fn check_sources(root: &Path) {
    assert!(
        !binding::SOURCES.is_empty()
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0),
        "Node existing owner lock source inventory is empty, repeated or unordered"
    );
    for &(name, bytes, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo:rerun-if-changed={}", path.display());
        bind(&acquire(&path, bytes), bytes, digest, name);
    }
}

pub(super) fn configure(root: &Path, directory: &Path, output: &Path) {
    assert_eq!(
        binding::COMPILER_SHA256,
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    );
    for path in [
        "build_node_existing_owner_lock.rs",
        "native/node_existing_owner_lock_binding.rs",
        MANIFEST,
        ARCHIVE,
    ] {
        println!("cargo:rerun-if-changed={path}");
    }
    let manifest_path = closed_path(directory, MANIFEST);
    bind(
        &acquire(&manifest_path, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Node existing owner lock manifest",
    );
    check_sources(root);
    let archive_path = closed_path(directory, ARCHIVE);
    let encoded = acquire(&archive_path, binding::ARCHIVE_HEX_BYTES);
    bind(
        &encoded,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "Node existing owner lock archive encoding",
    );
    let raw = decode_hex(&encoded);
    bind(
        &raw,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "Node existing owner lock archive",
    );
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "Node existing owner lock archive header differs"
    );
    let library = format!(
        "trnm_node_existing_owner_lock_hia_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    let path = output.join(format!("lib{library}.a"));
    match OpenOptions::new().write(true).create_new(true).open(&path) {
        Ok(mut file) => {
            file.write_all(&raw)
                .expect("stage Node existing owner lock archive");
            file.sync_all()
                .expect("sync Node existing owner lock archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            bind(
                &acquire(&path, raw.len()),
                raw.len(),
                binding::ARCHIVE_SHA256,
                "existing Node existing owner lock archive",
            );
        }
        Err(error) => panic!("cannot stage Node existing owner lock archive: {error}"),
    }
    check_sources(root);
    bind(
        &acquire(&manifest_path, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Node existing owner lock manifest after staging",
    );
    bind(
        &acquire(&archive_path, binding::ARCHIVE_HEX_BYTES),
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "Node existing owner lock archive encoding after staging",
    );
    println!("cargo:rustc-link-lib=static={library}");
}
