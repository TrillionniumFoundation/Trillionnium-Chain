// Source-qualified ordinary Cargo selection for all seven Node initialization modules.
use super::{acquire, bind, closed_path, decode_hex};
use std::{
    env,
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

mod io_binding {
    include!("native/node_init_io_aarch64_binding.rs");
}
mod validation_binding {
    include!("native/node_init_validation_aarch64_binding.rs");
}
mod directory_binding {
    include!("../../../hia/platform/node_directory_sync_v1/node_directory_sync_aarch64_binding.rs");
}

const TARGET: &str = "aarch64-unknown-linux-gnu";
const IO_MANIFEST: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_aarch64_manifest.json";
const IO_ARCHIVE: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_aarch64_archive.hex";
const VALIDATION_MANIFEST: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_validation_aarch64_manifest.json";
const VALIDATION_ARCHIVE: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_validation_aarch64_archive.hex";
const DIRECTORY_MANIFEST: &str =
    "hia/platform/node_directory_sync_v1/node_directory_sync_aarch64_manifest.json";
const DIRECTORY_ARCHIVE: &str =
    "hia/platform/node_directory_sync_v1/node_directory_sync_aarch64_archive.hex";

type Source = (&'static str, usize, u32, &'static str);

struct Archive {
    name: &'static str,
    manifest: &'static str,
    manifest_bytes: usize,
    manifest_digest: &'static str,
    encoded: &'static str,
    encoded_bytes: usize,
    encoded_digest: &'static str,
    bytes: usize,
    digest: &'static str,
    sources: Vec<Source>,
}

fn extent(value: u64) -> usize {
    usize::try_from(value).expect("AArch64 Node initialization extent must fit the native host")
}

fn source_mode(path: &Path, expected: u32) {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            fs::symlink_metadata(path)
                .expect("inspect Node initialization source mode")
                .permissions()
                .mode()
                & 0o7777,
            expected,
            "Node initialization source mode differs: {}",
            path.display()
        );
    }
    #[cfg(not(unix))]
    {
        let _ = (path, expected);
        panic!("AArch64 Node initialization sources require a native Unix host");
    }
}

fn check_sources(root: &Path, sources: &[Source]) {
    assert!(
        !sources.is_empty() && sources.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "AArch64 Node initialization source roster is empty, repeated or unordered"
    );
    for &(name, bytes, mode, digest) in sources {
        let path = closed_path(root, name);
        println!("cargo:rerun-if-changed={}", path.display());
        source_mode(&path, mode);
        bind(&acquire(&path, bytes), bytes, digest, name);
        source_mode(&path, mode);
    }
}

fn metadata(root: &Path, name: &str, bytes: usize, digest: &str) -> Vec<u8> {
    let path = closed_path(root, name);
    println!("cargo:rerun-if-changed={}", path.display());
    source_mode(&path, 0o644);
    let raw = acquire(&path, bytes);
    bind(&raw, bytes, digest, name);
    source_mode(&path, 0o644);
    raw
}

fn stage(root: &Path, output: &Path, archive: &Archive) -> String {
    check_sources(root, &archive.sources);
    metadata(
        root,
        archive.manifest,
        archive.manifest_bytes,
        archive.manifest_digest,
    );
    let encoded = metadata(
        root,
        archive.encoded,
        archive.encoded_bytes,
        archive.encoded_digest,
    );
    let raw = decode_hex(&encoded);
    bind(&raw, archive.bytes, archive.digest, archive.name);
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "AArch64 Node initialization archive header differs"
    );
    assert!(
        output.is_absolute()
            && output.ancestors().all(|part| {
                fs::symlink_metadata(part)
                    .expect("inspect Cargo output directory")
                    .is_dir()
            }),
        "Node initialization Cargo output directory is not a real absolute directory"
    );
    let library = format!("{}_{}", archive.name, &archive.digest[..16]);
    let path = output.join(format!("lib{library}.a"));
    match OpenOptions::new().write(true).create_new(true).open(&path) {
        Ok(mut file) => {
            file.write_all(&raw)
                .expect("stage AArch64 Node initialization archive");
            file.sync_all()
                .expect("sync AArch64 Node initialization archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            bind(
                &acquire(&path, archive.bytes),
                archive.bytes,
                archive.digest,
                "existing AArch64 Node initialization archive",
            );
        }
        Err(error) => panic!("cannot stage AArch64 Node initialization archive: {error}"),
    }
    bind(
        &acquire(&path, archive.bytes),
        archive.bytes,
        archive.digest,
        "staged AArch64 Node initialization archive",
    );
    library
}

pub fn configure() {
    assert!(
        env::var("HOST").as_deref() == Ok(TARGET)
            && env::var("TARGET").as_deref() == Ok(TARGET)
            && env::var("CARGO_CFG_TARGET_ARCH").as_deref() == Ok("aarch64")
            && env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux")
            && env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("gnu")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little"),
        "aarch64-direct Node initialization requires native Linux AArch64 GNU"
    );
    assert_eq!(io_binding::TARGET, TARGET);
    assert_eq!(validation_binding::TARGET, TARGET);
    assert_eq!(directory_binding::TARGET, TARGET);
    assert_eq!(io_binding::PROFILE, "aarch64-direct-io-cleanup");
    assert_eq!(
        validation_binding::PROFILE,
        "trnm.node-init-validation.direct-aarch64-borrowed-rust-slices.v1"
    );
    assert_eq!(
        directory_binding::PROFILE,
        "trnm.node-directory-sync.direct-aarch64-borrowed-rust-slices.v1"
    );
    assert_eq!(
        (
            io_binding::OBJECT_COUNT,
            validation_binding::OBJECT_COUNT,
            directory_binding::OBJECT_COUNT,
        ),
        (6, 8, 3)
    );
    assert_eq!(
        (
            io_binding::SOURCES.len(),
            validation_binding::SOURCES.len(),
            directory_binding::SOURCES.len(),
        ),
        (40, 41, 23)
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory.ancestors().nth(3).expect("Chain source root");
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let archives = [
        Archive {
            name: "trnm_node_init_io_aarch64",
            manifest: IO_MANIFEST,
            manifest_bytes: extent(io_binding::MANIFEST_BYTES),
            manifest_digest: io_binding::MANIFEST_SHA256,
            encoded: IO_ARCHIVE,
            encoded_bytes: extent(io_binding::HEX_BYTES),
            encoded_digest: io_binding::HEX_SHA256,
            bytes: extent(io_binding::ARCHIVE_BYTES),
            digest: io_binding::ARCHIVE_SHA256,
            sources: io_binding::SOURCES
                .iter()
                .map(|&(name, bytes, mode, digest)| (name, extent(bytes), mode, digest))
                .collect(),
        },
        Archive {
            name: "trnm_node_init_validation_aarch64",
            manifest: VALIDATION_MANIFEST,
            manifest_bytes: validation_binding::MANIFEST_BYTES,
            manifest_digest: validation_binding::MANIFEST_SHA256,
            encoded: VALIDATION_ARCHIVE,
            encoded_bytes: validation_binding::ARCHIVE_HEX_BYTES,
            encoded_digest: validation_binding::ARCHIVE_HEX_SHA256,
            bytes: validation_binding::ARCHIVE_BYTES,
            digest: validation_binding::ARCHIVE_SHA256,
            sources: validation_binding::SOURCES
                .iter()
                .map(|&(name, bytes, digest, mode)| (name, bytes, mode, digest))
                .collect(),
        },
        Archive {
            name: "trnm_node_directory_sync_aarch64",
            manifest: DIRECTORY_MANIFEST,
            manifest_bytes: directory_binding::MANIFEST_BYTES,
            manifest_digest: directory_binding::MANIFEST_SHA256,
            encoded: DIRECTORY_ARCHIVE,
            encoded_bytes: directory_binding::ARCHIVE_HEX_BYTES,
            encoded_digest: directory_binding::ARCHIVE_HEX_SHA256,
            bytes: directory_binding::ARCHIVE_BYTES,
            digest: directory_binding::ARCHIVE_SHA256,
            sources: directory_binding::SOURCES
                .iter()
                .map(|&(name, bytes, digest, mode)| (name, bytes, mode, digest))
                .collect(),
        },
    ];
    let libraries: Vec<_> = archives
        .iter()
        .map(|archive| stage(root, &output, archive))
        .collect();
    for archive in &archives {
        check_sources(root, &archive.sources);
        metadata(
            root,
            archive.manifest,
            archive.manifest_bytes,
            archive.manifest_digest,
        );
        metadata(
            root,
            archive.encoded,
            archive.encoded_bytes,
            archive.encoded_digest,
        );
    }
    println!("cargo:rustc-link-search=native={}", output.display());
    for library in libraries {
        println!("cargo:rustc-link-lib=static={library}");
    }
    println!("cargo:metadata=node_init_io=aarch64-direct");
    println!("cargo:rustc-cfg=node_init_io_aarch64_hia");
    println!("cargo:rustc-cfg=node_init_io_hia");
}
