//! Source-bound, explicitly selected GroupingProfile Selfhost archive.
use std::env;
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::{Component, Path, PathBuf};
use std::process::{Command, Stdio};

const PROFILE: &str = "TRNM_EXECUTOR_PROFILE";
const FEATURE: &str = "CARGO_FEATURE_HIA_PROFILE_NATIVE";
const COMPILER_SHA256: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
const ARCHIVE_BYTES: usize = 145886;
const ARCHIVE_SHA256: &str = "43ce02af846bd70f14be5a8d7b1999a9210b02e61ed193d92c3bb2444f88c863";
const HEX: &str = "trillionnium/crates/trnm-executor/native/executor_profile_selfhost.hex";
const MANIFEST: &str =
    "trillionnium/crates/trnm-executor/native/executor_profile_selfhost.manifest";
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;

const SOURCES: &[&str] = &[
    "hia/components.json",
    "hia/platform/executor_profile_native_v1/README.md",
    "hia/platform/executor_profile_native_v1/abi.h",
    "hia/platform/executor_profile_native_v1/bridge.rs",
    "hia/platform/executor_profile_native_v1/build.py",
    "hia/platform/executor_profile_native_v1/c_consumer.c",
    "hia/platform/executor_profile_native_v1/log-compat-origin.json",
    "hia/platform/executor_profile_native_v1/oracle.rs",
    "hia/platform/executor_profile_native_v1/original_oracle.py",
    "hia/platform/executor_profile_native_v1/publish.py",
    "hia/platform/executor_profile_native_v1/qualify.py",
    "hia/platform/executor_profile_native_v1/qualify_ordinary.py",
    "hia/platform/executor_profile_native_v1/rust_consumer.rs",
    "hia/platform/executor_profile_native_v1/upstream-log-MIT.txt",
    "hia/src/bench/logarithm.hepta",
    "hia/src/bench/profile.hepta",
    "hia/src/bench/workload.hepta",
    "hia/src/executor/profile.hepta",
    "hia/src/math/binary64.hepta",
    "hia/tests/native_support.py",
    "hia/tests/test_executor_profile_native.py",
    "hia/tests/test_executor_profile_native_publication.py",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-bench/Cargo.toml",
    "trillionnium/crates/trnm-bench/src/main.rs",
    "trillionnium/crates/trnm-executor/Cargo.toml",
    "trillionnium/crates/trnm-executor/build.rs",
    "trillionnium/crates/trnm-executor/build_profile_native.rs",
    "trillionnium/crates/trnm-executor/build_schedule_native.rs",
    "trillionnium/crates/trnm-executor/src/lib.rs",
    "trillionnium/crates/trnm-executor/src/profile_native.rs",
    "trillionnium/crates/trnm-executor/src/schedule_native.rs",
    "trillionnium/crates/trnm-types/Cargo.toml",
    "trillionnium/crates/trnm-types/src/lib.rs",
];

fn canonical(path: &Path) {
    assert!(path.is_absolute(), "PROFILE_NATIVE_NONCANONICAL_PATH");
    let mut current = PathBuf::new();
    for component in path.components() {
        assert!(
            !matches!(component, Component::CurDir | Component::ParentDir),
            "PROFILE_NATIVE_NONCANONICAL_PATH"
        );
        current.push(component.as_os_str());
        assert!(
            !fs::symlink_metadata(&current)
                .expect("PROFILE_NATIVE_PATH_METADATA")
                .file_type()
                .is_symlink(),
            "PROFILE_NATIVE_LINKED_PATH"
        );
    }
    assert_eq!(
        fs::canonicalize(path).expect("PROFILE_NATIVE_CANONICAL_PATH"),
        path,
        "PROFILE_NATIVE_NONCANONICAL_PATH"
    );
}

fn same_file(before: &fs::Metadata, after: &fs::Metadata) {
    assert!(
        before.is_file() && after.is_file(),
        "PROFILE_NATIVE_REGULAR_SOURCE"
    );
    assert_eq!(before.len(), after.len(), "PROFILE_NATIVE_SOURCE_CHANGED");
    assert_eq!(
        before.modified().expect("PROFILE_NATIVE_SOURCE_MTIME"),
        after.modified().expect("PROFILE_NATIVE_SOURCE_MTIME"),
        "PROFILE_NATIVE_SOURCE_CHANGED"
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert_eq!(before.nlink(), 1, "PROFILE_NATIVE_HARDLINKED_SOURCE");
        assert_eq!(after.nlink(), 1, "PROFILE_NATIVE_HARDLINKED_SOURCE");
        assert_eq!(
            (
                before.dev(),
                before.ino(),
                before.mode(),
                before.ctime(),
                before.ctime_nsec()
            ),
            (
                after.dev(),
                after.ino(),
                after.mode(),
                after.ctime(),
                after.ctime_nsec()
            ),
            "PROFILE_NATIVE_SOURCE_CHANGED"
        );
    }
}

fn read_regular(path: &Path, limit: u64) -> Vec<u8> {
    canonical(path);
    let before = fs::symlink_metadata(path).expect("PROFILE_NATIVE_SOURCE_METADATA");
    assert!(
        before.is_file() && before.len() <= limit,
        "PROFILE_NATIVE_SOURCE_EXTENT"
    );
    let mut stream = File::open(path).expect("PROFILE_NATIVE_OPEN_SOURCE");
    let opened = stream.metadata().expect("PROFILE_NATIVE_OPENED_METADATA");
    same_file(&before, &opened);
    let mut raw = Vec::new();
    (&mut stream)
        .take(limit + 1)
        .read_to_end(&mut raw)
        .expect("PROFILE_NATIVE_READ_SOURCE");
    assert_eq!(
        raw.len() as u64,
        before.len(),
        "PROFILE_NATIVE_SOURCE_CHANGED"
    );
    same_file(
        &opened,
        &stream
            .metadata()
            .expect("PROFILE_NATIVE_DESCRIPTOR_METADATA"),
    );
    same_file(
        &opened,
        &fs::symlink_metadata(path).expect("PROFILE_NATIVE_PATH_METADATA"),
    );
    canonical(path);
    raw
}

fn digest(raw: &[u8]) -> String {
    // This loader introduces no Cargo dependency or lockfile change. The
    // qualified Linux host supplies this fixed absolute digest executable;
    // its input is the already captured byte sequence, never a reopened path.
    let mut child = Command::new("/usr/bin/sha256sum")
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("PROFILE_NATIVE_DIGEST_PROGRAM");
    let mut input = child.stdin.take().expect("PROFILE_NATIVE_DIGEST_STDIN");
    let written = input.write_all(raw);
    drop(input);
    let output = child
        .wait_with_output()
        .expect("PROFILE_NATIVE_DIGEST_WAIT");
    written.expect("PROFILE_NATIVE_DIGEST_WRITE");
    assert!(
        output.status.success() && output.stderr.is_empty(),
        "PROFILE_NATIVE_DIGEST_FAILED"
    );
    assert!(
        output.stdout.len() == 68
            && output.stdout[64..] == *b"  -\n"
            && output.stdout[..64]
                .iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
        "PROFILE_NATIVE_DIGEST_PROTOCOL"
    );
    String::from_utf8(output.stdout[..64].to_vec()).expect("PROFILE_NATIVE_DIGEST_ASCII")
}

fn relative(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty() && !name.starts_with('/'),
        "PROFILE_NATIVE_SOURCE_NAME"
    );
    for segment in name.split('/') {
        assert!(
            !segment.is_empty() && segment != "." && segment != "..",
            "PROFILE_NATIVE_SOURCE_NAME"
        );
    }
    assert!(
        !name.bytes().any(|b| matches!(b, b'\r' | b'\n' | b'\\' | 0)),
        "PROFILE_NATIVE_SOURCE_NAME"
    );
    root.join(name)
}

pub(crate) fn run() {
    for name in [PROFILE, FEATURE, "HOST", "TARGET"] {
        println!("cargo:rerun-if-env-changed={name}");
    }
    let feature = env::var_os(FEATURE);
    let profile = env::var_os(PROFILE);
    if feature.is_none() {
        assert!(profile.is_none(), "PROFILE_NATIVE_PROFILE_REQUIRES_FEATURE");
        return;
    }
    assert_eq!(
        feature.as_deref(),
        Some(OsStr::new("1")),
        "PROFILE_NATIVE_FEATURE_VALUE"
    );
    assert_eq!(
        profile.as_deref(),
        Some(OsStr::new("selfhost")),
        "PROFILE_NATIVE_FEATURE_REQUIRES_SELFHOST"
    );
    assert_eq!(env::consts::OS, "linux", "PROFILE_NATIVE_HOST_PLATFORM");
    assert_eq!(env::consts::ARCH, "x86_64", "PROFILE_NATIVE_HOST_PLATFORM");
    for name in ["HOST", "TARGET"] {
        assert_eq!(
            env::var(name).as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "PROFILE_NATIVE_TARGET_PLATFORM"
        );
    }
    let manifest_dir =
        PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("PROFILE_NATIVE_MANIFEST_DIR"));
    canonical(&manifest_dir);
    let root = manifest_dir
        .ancestors()
        .nth(3)
        .expect("PROFILE_NATIVE_REPOSITORY_ROOT");
    assert!(
        SOURCES.windows(2).all(|pair| pair[0] < pair[1]),
        "PROFILE_NATIVE_SOURCE_ROSTER"
    );
    let mut expected = format!(
        "trnm-executor-profile-selfhost-v1\ncompiler {COMPILER_SHA256}\narchive profile {ARCHIVE_BYTES} {ARCHIVE_SHA256}\n"
    );
    let mut captured = Vec::new();
    for &name in SOURCES {
        let path = relative(root, name);
        println!("cargo:rerun-if-changed={}", path.display());
        let bytes = read_regular(&path, MAX_SOURCE_BYTES);
        expected.push_str(&format!(
            "source {name} {} {}\n",
            bytes.len(),
            digest(&bytes)
        ));
        captured.push((path, bytes));
    }
    let manifest_path = relative(root, MANIFEST);
    let hex_path = relative(root, HEX);
    for path in [&manifest_path, &hex_path] {
        println!("cargo:rerun-if-changed={}", path.display());
    }
    let manifest = read_regular(&manifest_path, MAX_SOURCE_BYTES);
    assert_eq!(
        manifest,
        expected.as_bytes(),
        "PROFILE_NATIVE_SOURCE_MANIFEST"
    );
    let encoded = read_regular(&hex_path, (2 * ARCHIVE_BYTES) as u64);
    assert_eq!(
        encoded.len(),
        2 * ARCHIVE_BYTES,
        "PROFILE_NATIVE_ARCHIVE_HEX_LENGTH"
    );
    let nibble = |b| match b {
        b'0'..=b'9' => b - b'0',
        b'a'..=b'f' => b - b'a' + 10,
        _ => panic!("PROFILE_NATIVE_NONCANONICAL_HEX"),
    };
    let archive: Vec<u8> = encoded
        .chunks_exact(2)
        .map(|pair| (nibble(pair[0]) << 4) | nibble(pair[1]))
        .collect();
    assert_eq!(
        digest(&archive),
        ARCHIVE_SHA256,
        "PROFILE_NATIVE_ARCHIVE_IDENTITY"
    );
    for (path, bytes) in &captured {
        assert_eq!(
            &read_regular(path, MAX_SOURCE_BYTES),
            bytes,
            "PROFILE_NATIVE_SOURCE_INTERVAL"
        );
    }
    assert_eq!(
        read_regular(&manifest_path, MAX_SOURCE_BYTES),
        manifest,
        "PROFILE_NATIVE_MANIFEST_INTERVAL"
    );
    assert_eq!(
        read_regular(&hex_path, (2 * ARCHIVE_BYTES) as u64),
        encoded,
        "PROFILE_NATIVE_ARCHIVE_INTERVAL"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("PROFILE_NATIVE_OUT_DIR"));
    canonical(&output);
    let library = output.join("libtrnm_executor_profile_v1.a");
    if library.exists() || library.is_symlink() {
        assert_eq!(
            read_regular(&library, ARCHIVE_BYTES as u64),
            archive,
            "PROFILE_NATIVE_EXISTING_OUTPUT"
        );
    } else {
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&library)
            .expect("PROFILE_NATIVE_CREATE_OUTPUT");
        file.write_all(&archive)
            .expect("PROFILE_NATIVE_WRITE_OUTPUT");
        file.sync_all().expect("PROFILE_NATIVE_SYNC_OUTPUT");
    }
    println!("cargo:rustc-link-search=native={}", output.display());
    println!("cargo:rustc-link-lib=static=trnm_executor_profile_v1");
}
