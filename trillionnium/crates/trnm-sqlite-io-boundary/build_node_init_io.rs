//! Explicit source-bound selection for ordinary Node initialization file I/O.
use sha2::{Digest, Sha256};
use std::{
    env,
    ffi::OsStr,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
};
mod directory_sync {
    include!("build_node_directory_sync.rs");
}
mod db_metadata_statx {
    include!("build_node_db_metadata_statx.rs");
}
mod owner_metadata_statx {
    include!("build_node_owner_metadata_statx.rs");
}
mod path_primitives {
    include!("build_node_path_primitives.rs");
}
mod existing_owner_lock {
    include!("build_node_existing_owner_lock.rs");
}
mod binding {
    include!("native/node_init_io_binding.rs");
}
const PROFILE: &str = "TRNM_NODE_INIT_IO_PROFILE";
const FEATURE: &str = "CARGO_FEATURE_HIA_NODE_INIT_IO_NATIVE";
const MANIFEST: &str = "native/node_init_io_selfhost.manifest.json";
const ARCHIVE: &str = "native/node_init_io_selfhost.hex";
fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Node initialization source path"
    );
    assert!(
        root.is_absolute(),
        "Node initialization source root must be absolute"
    );
    for part in root.ancestors() {
        assert!(
            fs::symlink_metadata(part)
                .expect("inspect source root")
                .is_dir(),
            "Node initialization source root is not a real directory"
        );
    }
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect source path")
                .file_type()
                .is_symlink(),
            "Node initialization source path is a symlink"
        );
    }
    path
}
fn acquire(path: &Path, expected: usize) -> Vec<u8> {
    let before = fs::symlink_metadata(path).expect("inspect Node initialization input");
    assert!(
        before.is_file() && before.len() == expected as u64,
        "Node initialization input type or length differs: {}",
        path.display()
    );
    let mut file = File::open(path).expect("open Node initialization input");
    let opened = file.metadata().expect("inspect opened input");
    assert!(
        opened.is_file() && opened.len() == before.len(),
        "opened input changed"
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert!(
            before.nlink() == 1
                && opened.nlink() == 1
                && before.dev() == opened.dev()
                && before.ino() == opened.ino(),
            "Node initialization input is aliased or replaced"
        );
    }
    let limit = u64::try_from(expected)
        .expect("input extent")
        .checked_add(1)
        .expect("extent overflow");
    let mut bytes = Vec::new();
    (&mut file)
        .take(limit)
        .read_to_end(&mut bytes)
        .expect("read bounded input");
    let after = fs::symlink_metadata(path).expect("reinspect input");
    assert!(
        after.is_file() && after.len() == before.len() && bytes.len() == expected,
        "Node initialization input changed during read"
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert!(
            after.nlink() == 1
                && after.dev() == opened.dev()
                && after.ino() == opened.ino()
                && after.mtime() == opened.mtime()
                && after.mtime_nsec() == opened.mtime_nsec()
                && after.ctime() == opened.ctime()
                && after.ctime_nsec() == opened.ctime_nsec(),
            "Node initialization input identity changed during read"
        );
    }
    bytes
}
fn bind(bytes: &[u8], expected: usize, digest: &str, label: &str) {
    assert_eq!(bytes.len(), expected, "{label}: byte length differs");
    assert_eq!(
        format!("{:x}", Sha256::digest(bytes)),
        digest,
        "{label}: source digest differs"
    );
}
fn check_sources(root: &Path) {
    assert!(
        !binding::SOURCES.is_empty()
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0),
        "Node initialization source roster is empty, repeated or unordered"
    );
    for &(name, bytes, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo:rerun-if-changed={}", path.display());
        bind(&acquire(&path, bytes), bytes, digest, name);
    }
}
fn decode_hex(encoded: &[u8]) -> Vec<u8> {
    let mut output = Vec::new();
    let mut high = None;
    for &byte in encoded {
        if byte == b'\n' {
            assert!(high.is_none(), "Node initialization hex line splits a byte");
            continue;
        }
        let value = match byte {
            b'0'..=b'9' => byte - b'0',
            b'a'..=b'f' => byte - b'a' + 10,
            _ => panic!("invalid Node initialization archive hex byte"),
        };
        if let Some(nibble) = high.take() {
            output.push(nibble * 16 + value);
        } else {
            high = Some(value);
        }
    }
    assert!(high.is_none(), "truncated Node initialization archive hex");
    output
}
pub fn configure() {
    println!("cargo:rustc-check-cfg=cfg(node_init_io_hia)");
    println!("cargo:rerun-if-env-changed={PROFILE}");
    println!("cargo:rerun-if-env-changed={FEATURE}");
    for path in [
        "build_node_init_io.rs",
        "native/node_init_io_binding.rs",
        MANIFEST,
        ARCHIVE,
    ] {
        println!("cargo:rerun-if-changed={path}");
    }
    let selected = env::var_os(FEATURE).is_some();
    let profile = env::var_os(PROFILE);
    if !selected && profile.is_none() {
        return;
    }
    assert!(
        selected,
        "Node initialization profile requires hia-node-init-io-native"
    );
    let profile =
        profile.expect("hia-node-init-io-native requires TRNM_NODE_INIT_IO_PROFILE=selfhost");
    assert_eq!(
        profile,
        OsStr::new("selfhost"),
        "unsupported Node initialization I/O profile"
    );
    assert!(
        env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little"),
        "native Node initialization I/O requires native Linux x86_64 GNU"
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
    let root = directory.ancestors().nth(3).expect("Chain source root");
    let manifest_path = closed_path(&directory, MANIFEST);
    bind(
        &acquire(&manifest_path, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Node initialization manifest",
    );
    check_sources(root);
    let archive_path = closed_path(&directory, ARCHIVE);
    let encoded = acquire(&archive_path, binding::ARCHIVE_HEX_BYTES);
    bind(
        &encoded,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "Node initialization archive encoding",
    );
    let raw = decode_hex(&encoded);
    bind(
        &raw,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "Node initialization static archive",
    );
    assert!(
        raw.starts_with(b"!<arch>\n"),
        "Node initialization archive header differs"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!("trnm_node_init_io_hia_{}", &binding::ARCHIVE_SHA256[..16]);
    let path = output.join(format!("lib{library}.a"));
    match OpenOptions::new().write(true).create_new(true).open(&path) {
        Ok(mut file) => {
            file.write_all(&raw)
                .expect("stage Node initialization archive");
            file.sync_all().expect("sync Node initialization archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            bind(
                &acquire(&path, raw.len()),
                raw.len(),
                binding::ARCHIVE_SHA256,
                "existing Node initialization archive",
            );
        }
        Err(error) => panic!("cannot stage Node initialization archive: {error}"),
    }
    check_sources(root);
    bind(
        &acquire(&manifest_path, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Node initialization manifest after staging",
    );
    bind(
        &acquire(&archive_path, binding::ARCHIVE_HEX_BYTES),
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "Node initialization archive encoding after staging",
    );
    println!("cargo:rustc-link-search=native={}", output.display());
    println!("cargo:rustc-link-lib=static={library}");
    directory_sync::configure(root, &directory, &output);
    db_metadata_statx::configure(root, &directory, &output);
    owner_metadata_statx::configure(root, &directory, &output);
    path_primitives::configure(root, &directory, &output);
    existing_owner_lock::configure(root, &directory, &output);
    println!("cargo:metadata=node_init_io=selfhost");
    println!("cargo:rustc-cfg=node_init_io_hia");
}
