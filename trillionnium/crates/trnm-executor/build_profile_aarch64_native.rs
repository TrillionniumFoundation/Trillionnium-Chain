//! Explicit AArch64 actual-slice GroupingProfile publication loader.
use std::env;
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::{Component, Path, PathBuf};
use std::process::{Command, Stdio};
const PROFILE: &str = "TRNM_EXECUTOR_PROFILE_AARCH64";
const FEATURE: &str = "CARGO_FEATURE_HIA_PROFILE_AARCH64";
const SYMBOL: &str = "trnm_executor_profile_aarch64_hia_v1";
const CORE: &str = "ee6cfbf16fd99decbe0c46c737f646649792ffa360da9062d817370b992c7983";
const HEX: &str = "trillionnium/crates/trnm-executor/native/executor_profile_aarch64_slices.hex";
const MANIFEST: &str =
    "trillionnium/crates/trnm-executor/native/executor_profile_aarch64_slices.manifest";
const BINDING: &str =
    "trillionnium/crates/trnm-executor/native/executor_profile_aarch64_slices_binding.rs";
const QUALIFIED_ARCHIVE_BYTES: usize = 197206;
const QUALIFIED_ARCHIVE_SHA256: &str =
    "b1fdc3e05ff13634d7659821b2077e5083ab45f6eeb4fd1ec1134e2c4c91c980";
const QUALIFIED_OBJECT_BYTES: usize = 197032;
const QUALIFIED_OBJECT_SHA256: &str =
    "0f06ebdde93e20fea21565ceb675295b07dca4020212194a91ad64b5e5c804ac";
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_ARCHIVE_BYTES: usize = 64 * 1024 * 1024;
const SOURCES: &[&str] = &[
    "AGENTS.md",
    "hia/components.json",
    "hia/platform/executor_profile_aarch64_v1/README.md",
    "hia/platform/executor_profile_aarch64_v1/__init__.py",
    "hia/platform/executor_profile_aarch64_v1/abi.h",
    "hia/platform/executor_profile_aarch64_v1/borrowed_extents.py",
    "hia/platform/executor_profile_aarch64_v1/bridge.rs",
    "hia/platform/executor_profile_aarch64_v1/build.py",
    "hia/platform/executor_profile_aarch64_v1/c_consumer.c",
    "hia/platform/executor_profile_aarch64_v1/common.py",
    "hia/platform/executor_profile_aarch64_v1/elf_binding.py",
    "hia/platform/executor_profile_aarch64_v1/extent_probe.c",
    "hia/platform/executor_profile_aarch64_v1/freeze_image.py",
    "hia/platform/executor_profile_aarch64_v1/image_identity.py",
    "hia/platform/executor_profile_aarch64_v1/oracle.rs",
    "hia/platform/executor_profile_aarch64_v1/original_oracle.py",
    "hia/platform/executor_profile_aarch64_v1/publish.py",
    "hia/platform/executor_profile_aarch64_v1/qualify.py",
    "hia/platform/executor_profile_aarch64_v1/qualify_ordinary.py",
    "hia/platform/executor_profile_aarch64_v1/rust_consumer.rs",
    "hia/platform/executor_profile_aarch64_v1/source_roster.py",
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
    "hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py",
    "hia/platform/worker_process_aarch64_v1/elf_binding.py",
    "hia/src/bench/logarithm.hepta",
    "hia/src/bench/profile.hepta",
    "hia/src/bench/workload.hepta",
    "hia/src/executor/profile.hepta",
    "hia/src/math/binary64.hepta",
    "hia/tests/native_support.py",
    "hia/tests/test_executor_profile_aarch64_elf.py",
    "hia/tests/test_executor_profile_aarch64_native.py",
    "hia/tests/test_executor_profile_aarch64_publication.py",
    "hia/tests/test_executor_profile_aarch64_source.py",
    "hia/tests/test_executor_profile_native.py",
    "hia/tests/test_executor_profile_native_publication.py",
    "hia/toolchain-targets.lock.json",
    "hia/toolchain.lock.json",
    "hia/tools/direct_target.py",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "scripts/ci/project_boundary.py",
    "scripts/project-preflight.sh",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-bench/Cargo.toml",
    "trillionnium/crates/trnm-bench/src/main.rs",
    "trillionnium/crates/trnm-executor/Cargo.toml",
    "trillionnium/crates/trnm-executor/build.rs",
    "trillionnium/crates/trnm-executor/build_profile_aarch64_native.rs",
    "trillionnium/crates/trnm-executor/build_profile_native.rs",
    "trillionnium/crates/trnm-executor/build_schedule_aarch64_native.rs",
    "trillionnium/crates/trnm-executor/build_schedule_native.rs",
    "trillionnium/crates/trnm-executor/src/lib.rs",
    "trillionnium/crates/trnm-executor/src/profile_aarch64_native.rs",
    "trillionnium/crates/trnm-executor/src/profile_native.rs",
    "trillionnium/crates/trnm-executor/src/schedule_aarch64_native.rs",
    "trillionnium/crates/trnm-executor/src/schedule_native.rs",
    "trillionnium/crates/trnm-types/Cargo.toml",
    "trillionnium/crates/trnm-types/src/lib.rs",
];
fn canonical(path: &Path) {
    assert!(path.is_absolute(), "PROFILE_ARM_NONCANONICAL_PATH");
    let mut current = PathBuf::new();
    for component in path.components() {
        assert!(
            !matches!(component, Component::CurDir | Component::ParentDir),
            "PROFILE_ARM_NONCANONICAL_PATH"
        );
        current.push(component.as_os_str());
        assert!(
            !fs::symlink_metadata(&current)
                .expect("PROFILE_ARM_PATH_METADATA")
                .file_type()
                .is_symlink(),
            "PROFILE_ARM_LINKED_PATH"
        );
    }
    assert_eq!(
        fs::canonicalize(path).expect("PROFILE_ARM_CANONICAL_PATH"),
        path,
        "PROFILE_ARM_NONCANONICAL_PATH"
    );
}

fn same_file(before: &fs::Metadata, after: &fs::Metadata) {
    assert!(
        before.is_file() && after.is_file(),
        "PROFILE_ARM_REGULAR_SOURCE"
    );
    assert_eq!(before.len(), after.len(), "PROFILE_ARM_SOURCE_CHANGED");
    assert_eq!(
        before.modified().expect("PROFILE_ARM_SOURCE_MTIME"),
        after.modified().expect("PROFILE_ARM_SOURCE_MTIME"),
        "PROFILE_ARM_SOURCE_CHANGED"
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert_eq!(before.nlink(), 1, "PROFILE_ARM_HARDLINKED_SOURCE");
        assert_eq!(after.nlink(), 1, "PROFILE_ARM_HARDLINKED_SOURCE");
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
            "PROFILE_ARM_SOURCE_CHANGED"
        );
    }
}

fn read_regular(path: &Path, limit: u64) -> Vec<u8> {
    canonical(path);
    let before = fs::symlink_metadata(path).expect("PROFILE_ARM_SOURCE_METADATA");
    assert!(
        before.is_file() && before.len() <= limit,
        "PROFILE_ARM_SOURCE_EXTENT"
    );
    let mut stream = File::open(path).expect("PROFILE_ARM_OPEN_SOURCE");
    let opened = stream.metadata().expect("PROFILE_ARM_OPENED_METADATA");
    same_file(&before, &opened);
    let mut raw = Vec::new();
    (&mut stream)
        .take(limit + 1)
        .read_to_end(&mut raw)
        .expect("PROFILE_ARM_READ_SOURCE");
    assert_eq!(raw.len() as u64, before.len(), "PROFILE_ARM_SOURCE_CHANGED");
    same_file(
        &opened,
        &stream.metadata().expect("PROFILE_ARM_DESCRIPTOR_METADATA"),
    );
    same_file(
        &opened,
        &fs::symlink_metadata(path).expect("PROFILE_ARM_PATH_METADATA"),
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
        .expect("PROFILE_ARM_DIGEST_PROGRAM");
    let mut input = child.stdin.take().expect("PROFILE_ARM_DIGEST_STDIN");
    let written = input.write_all(raw);
    drop(input);
    let output = child.wait_with_output().expect("PROFILE_ARM_DIGEST_WAIT");
    written.expect("PROFILE_ARM_DIGEST_WRITE");
    assert!(
        output.status.success() && output.stderr.is_empty(),
        "PROFILE_ARM_DIGEST_FAILED"
    );
    assert!(
        output.stdout.len() == 68
            && output.stdout[64..] == *b"  -\n"
            && output.stdout[..64]
                .iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
        "PROFILE_ARM_DIGEST_PROTOCOL"
    );
    String::from_utf8(output.stdout[..64].to_vec()).expect("PROFILE_ARM_DIGEST_ASCII")
}

fn relative(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty() && !name.starts_with('/'),
        "PROFILE_ARM_SOURCE_NAME"
    );
    for segment in name.split('/') {
        assert!(
            !segment.is_empty() && segment != "." && segment != "..",
            "PROFILE_ARM_SOURCE_NAME"
        );
    }
    assert!(
        !name.bytes().any(|b| matches!(b, b'\r' | b'\n' | b'\\' | 0)),
        "PROFILE_ARM_SOURCE_NAME"
    );
    root.join(name)
}

#[derive(Debug)]
struct Qualified {
    archive_bytes: usize,
    archive_sha: String,
    object_bytes: usize,
    object_sha: String,
}

fn binding_bytes(q: &Qualified) -> Vec<u8> {
    format!(
        "// Generated only after the actual ARM Profile native qualification.\n\
pub const ARCHIVE_BYTES: usize = {};\n\
pub const ARCHIVE_SHA256: &str = \"{}\";\n\
pub const OBJECT_BYTES: usize = {};\n\
pub const OBJECT_SHA256: &str = \"{}\";\n\
pub const CORE_SHA256: &str = \"{CORE}\";\n\
pub const METHODS: usize = 50;\n\
pub const CONFIGURATIONS: usize = 4;\n\
pub const CONSUMERS: usize = 6;\n\
pub const SOURCE_ARCHIVE_CONTROLS: usize = 8;\n\
pub const TYPED_CONTROLS: usize = 3;\n\
pub const ACTUAL_SLICE_CONTROLS: usize = 40;\n\
pub const ORDINARY_QUALIFIED: bool = false;\n\
pub const SCHEDULE_CO_SELECTION_QUALIFIED: bool = false;\n",
        q.archive_bytes, q.archive_sha, q.object_bytes, q.object_sha
    )
    .into_bytes()
}

fn parse_binding(raw: &[u8]) -> Qualified {
    let text = std::str::from_utf8(raw).expect("PROFILE_ARM_BINDING_UTF8");
    let lines: Vec<&str> = text.lines().collect();
    assert_eq!(lines.len(), 14, "PROFILE_ARM_BINDING_LINES");
    let number = |line: &str, prefix: &str| {
        let value = line
            .strip_prefix(prefix)
            .and_then(|s| s.strip_suffix(';'))
            .expect("PROFILE_ARM_BINDING_NUMBER");
        let parsed: usize = value.parse().expect("PROFILE_ARM_BINDING_NUMBER");
        assert_eq!(parsed.to_string(), value, "PROFILE_ARM_BINDING_CANONICAL");
        assert!(
            parsed > 0 && parsed <= MAX_ARCHIVE_BYTES,
            "PROFILE_ARM_BINDING_SIZE"
        );
        parsed
    };
    let hash = |line: &str, prefix: &str| {
        let value = line
            .strip_prefix(prefix)
            .and_then(|s| s.strip_suffix("\";"))
            .expect("PROFILE_ARM_BINDING_HASH");
        assert!(
            value.len() == 64
                && value
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
            "PROFILE_ARM_BINDING_HASH"
        );
        value.to_owned()
    };
    let q = Qualified {
        archive_bytes: number(lines[1], "pub const ARCHIVE_BYTES: usize = "),
        archive_sha: hash(lines[2], "pub const ARCHIVE_SHA256: &str = \""),
        object_bytes: number(lines[3], "pub const OBJECT_BYTES: usize = "),
        object_sha: hash(lines[4], "pub const OBJECT_SHA256: &str = \""),
    };
    assert_eq!(binding_bytes(&q), raw, "PROFILE_ARM_COMPLETE_BINDING");
    q
}

fn source_owned_identity() -> (usize, &'static str, usize, &'static str) {
    (
        QUALIFIED_ARCHIVE_BYTES,
        QUALIFIED_ARCHIVE_SHA256,
        QUALIFIED_OBJECT_BYTES,
        QUALIFIED_OBJECT_SHA256,
    )
}

fn require_source_owned_binding(q: &Qualified) {
    let (archive_bytes, archive_sha, object_bytes, object_sha) = source_owned_identity();
    assert!(
        archive_bytes > 0
            && archive_bytes <= MAX_ARCHIVE_BYTES
            && object_bytes > 0
            && object_bytes <= MAX_ARCHIVE_BYTES
            && archive_sha.len() == 64
            && object_sha.len() == 64,
        "PROFILE_ARM_IMAGE_UNFROZEN"
    );
    assert_eq!(
        (
            q.archive_bytes,
            q.archive_sha.as_str(),
            q.object_bytes,
            q.object_sha.as_str()
        ),
        (archive_bytes, archive_sha, object_bytes, object_sha),
        "PROFILE_ARM_SOURCE_OWNED_IMAGE"
    );
}

fn object_member(raw: &[u8]) -> &[u8] {
    assert!(
        raw.len() <= MAX_ARCHIVE_BYTES && raw.starts_with(b"!<arch>\n"),
        "PROFILE_ARM_ARCHIVE"
    );
    let mut pos: usize = 8;
    let mut members = Vec::new();
    while pos < raw.len() {
        let start = pos;
        let header = raw.get(pos..pos + 60).expect("PROFILE_ARM_ARCHIVE_HEADER");
        assert_eq!(&header[58..], b"\x60\n", "PROFILE_ARM_ARCHIVE_HEADER");
        for range in [16..28, 28..34, 34..40] {
            assert_eq!(
                std::str::from_utf8(&header[range])
                    .expect("PROFILE_ARM_ARCHIVE_ASCII")
                    .trim(),
                "0",
                "PROFILE_ARM_DETERMINISTIC_ARCHIVE"
            );
        }
        let mode = std::str::from_utf8(&header[40..48])
            .expect("PROFILE_ARM_ARCHIVE_ASCII")
            .trim();
        assert!(mode == "0" || mode == "644", "PROFILE_ARM_ARCHIVE_MODE");
        let name = std::str::from_utf8(&header[..16])
            .expect("PROFILE_ARM_ARCHIVE_ASCII")
            .trim_end();
        let size: usize = std::str::from_utf8(&header[48..58])
            .expect("PROFILE_ARM_ARCHIVE_ASCII")
            .trim()
            .parse()
            .expect("PROFILE_ARM_ARCHIVE_SIZE");
        assert!(size <= MAX_ARCHIVE_BYTES, "PROFILE_ARM_ARCHIVE_SIZE");
        pos += 60;
        let body = raw
            .get(pos..pos + size)
            .expect("PROFILE_ARM_ARCHIVE_EXTENT");
        pos += size;
        if size & 1 == 1 {
            assert_eq!(raw.get(pos), Some(&b'\n'), "PROFILE_ARM_ARCHIVE_PADDING");
            pos += 1;
        }
        members.push((name, start, body));
    }
    assert_eq!(pos, raw.len(), "PROFILE_ARM_ARCHIVE_TRAILING");
    assert_eq!(members.len(), 2, "PROFILE_ARM_ARCHIVE_MEMBERS");
    assert_eq!(members[0].0, "/", "PROFILE_ARM_ARCHIVE_INDEX");
    assert_eq!(members[1].0, "profile.o/", "PROFILE_ARM_ARCHIVE_OBJECT");
    let mut index = 1u32.to_be_bytes().to_vec();
    index.extend(
        u32::try_from(members[1].1)
            .expect("PROFILE_ARM_INDEX_OFFSET")
            .to_be_bytes(),
    );
    index.extend(SYMBOL.as_bytes());
    index.push(0);
    if index.len() & 1 == 1 {
        index.push(0);
    }
    assert_eq!(members[0].2, index, "PROFILE_ARM_COMPLETE_SYMBOL_INDEX");
    let object = members[1].2;
    assert!(
        object.len() >= 64 && object[..16] == *b"\x7fELF\x02\x01\x01\0\0\0\0\0\0\0\0\0",
        "PROFILE_ARM_OBJECT_IDENTIFICATION"
    );
    assert_eq!(
        u16::from_le_bytes([object[16], object[17]]),
        1,
        "PROFILE_ARM_OBJECT_TYPE"
    );
    assert_eq!(
        u16::from_le_bytes([object[18], object[19]]),
        183,
        "PROFILE_ARM_OBJECT_MACHINE"
    );
    object
}

fn source_mode(path: &Path) -> String {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let mode = fs::symlink_metadata(path)
            .expect("PROFILE_ARM_SOURCE_MODE")
            .permissions()
            .mode()
            & 0o7777;
        assert!(mode == 0o644 || mode == 0o755, "PROFILE_ARM_SOURCE_MODE");
        format!("{mode:04o}")
    }
    #[cfg(not(unix))]
    {
        let _ = path;
        panic!("PROFILE_ARM_UNIX_SOURCE_MODES");
    }
}

fn native_host() -> bool {
    cfg!(all(target_os = "linux", target_arch = "aarch64"))
}

pub(crate) fn run() {
    for name in [
        PROFILE,
        FEATURE,
        "HOST",
        "TARGET",
        "CARGO_FEATURE_HIA_PROFILE_NATIVE",
    ] {
        println!("cargo:rerun-if-env-changed={name}");
    }
    let feature = env::var_os(FEATURE);
    let profile = env::var_os(PROFILE);
    if feature.is_none() {
        assert!(profile.is_none(), "PROFILE_ARM_PROFILE_REQUIRES_FEATURE");
        return;
    }
    assert_eq!(
        feature.as_deref(),
        Some(OsStr::new("1")),
        "PROFILE_ARM_FEATURE_VALUE"
    );
    assert_eq!(
        profile.as_deref(),
        Some(OsStr::new("aarch64-direct-slices")),
        "PROFILE_ARM_FEATURE_REQUIRES_DIRECT_SLICES"
    );
    assert!(
        env::var_os("CARGO_FEATURE_HIA_PROFILE_NATIVE").is_none(),
        "PROFILE_ARM_MUTUALLY_EXCLUSIVE_NATIVE_PROFILE"
    );
    assert!(native_host(), "PROFILE_ARM_HOST_PLATFORM");
    for name in ["HOST", "TARGET"] {
        assert_eq!(
            env::var(name).as_deref(),
            Ok("aarch64-unknown-linux-gnu"),
            "PROFILE_ARM_TARGET_PLATFORM"
        );
    }
    let manifest_dir =
        PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("PROFILE_ARM_MANIFEST_DIR"));
    canonical(&manifest_dir);
    let root = manifest_dir
        .ancestors()
        .nth(3)
        .expect("PROFILE_ARM_REPOSITORY_ROOT");
    assert!(
        SOURCES.windows(2).all(|pair| pair[0] < pair[1]),
        "PROFILE_ARM_SOURCE_ROSTER"
    );
    let binding_path = relative(root, BINDING);
    let binding = read_regular(&binding_path, 4096);
    let q = parse_binding(&binding);
    require_source_owned_binding(&q);
    let mut expected=format!("trnm-executor-profile-aarch64-slices-v1\n\
compiler 62649f3b05e84ef1309837de52958ca6df8fb923 189b18b3532ac745743e4deed2d560ec10250f27\n\
core {CORE}\n\
profile trnm.executor-profile.aarch64-rust-slice-extent.v1\n\
archive profile {} {}\nobject profile {} {}\nqualification 50 4 6 8 3 40\nscope ordinary=false schedule=false\n",
        q.archive_bytes,q.archive_sha,q.object_bytes,q.object_sha);
    let mut captured = Vec::new();
    for &name in SOURCES {
        let path = relative(root, name);
        println!("cargo:rerun-if-changed={}", path.display());
        let raw = read_regular(&path, MAX_SOURCE_BYTES);
        let mode = source_mode(&path);
        expected.push_str(&format!(
            "source {name} {} {} {mode}\n",
            raw.len(),
            digest(&raw)
        ));
        captured.push((path, raw, mode));
    }
    let manifest_path = relative(root, MANIFEST);
    let hex_path = relative(root, HEX);
    for path in [&manifest_path, &hex_path, &binding_path] {
        println!("cargo:rerun-if-changed={}", path.display());
    }
    let manifest = read_regular(&manifest_path, MAX_SOURCE_BYTES);
    assert_eq!(manifest, expected.as_bytes(), "PROFILE_ARM_SOURCE_MANIFEST");
    let encoded = read_regular(&hex_path, (2 * q.archive_bytes) as u64);
    assert_eq!(
        encoded.len(),
        2 * q.archive_bytes,
        "PROFILE_ARM_ARCHIVE_HEX_LENGTH"
    );
    let nibble = |b| match b {
        b'0'..=b'9' => b - b'0',
        b'a'..=b'f' => b - b'a' + 10,
        _ => panic!("PROFILE_ARM_NONCANONICAL_HEX"),
    };
    let archive: Vec<u8> = encoded
        .chunks_exact(2)
        .map(|p| (nibble(p[0]) << 4) | nibble(p[1]))
        .collect();
    assert_eq!(
        digest(&archive),
        q.archive_sha,
        "PROFILE_ARM_ARCHIVE_IDENTITY"
    );
    let object = object_member(&archive);
    assert_eq!(object.len(), q.object_bytes, "PROFILE_ARM_OBJECT_SIZE");
    assert_eq!(digest(object), q.object_sha, "PROFILE_ARM_OBJECT_IDENTITY");
    for (path, bytes, mode) in &captured {
        assert_eq!(
            &read_regular(path, MAX_SOURCE_BYTES),
            bytes,
            "PROFILE_ARM_SOURCE_INTERVAL"
        );
        assert_eq!(&source_mode(path), mode, "PROFILE_ARM_SOURCE_MODE_INTERVAL");
    }
    assert_eq!(
        read_regular(&manifest_path, MAX_SOURCE_BYTES),
        manifest,
        "PROFILE_ARM_MANIFEST_INTERVAL"
    );
    assert_eq!(
        read_regular(&hex_path, (2 * q.archive_bytes) as u64),
        encoded,
        "PROFILE_ARM_ARCHIVE_INTERVAL"
    );
    assert_eq!(
        read_regular(&binding_path, 4096),
        binding,
        "PROFILE_ARM_BINDING_INTERVAL"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("PROFILE_ARM_OUT_DIR"));
    canonical(&output);
    let library = output.join("libtrnm_executor_profile_aarch64_v1.a");
    if library.exists() || library.is_symlink() {
        assert_eq!(
            read_regular(&library, q.archive_bytes as u64),
            archive,
            "PROFILE_ARM_EXISTING_OUTPUT"
        );
    } else {
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&library)
            .expect("PROFILE_ARM_CREATE_OUTPUT");
        file.write_all(&archive).expect("PROFILE_ARM_WRITE_OUTPUT");
        file.sync_all().expect("PROFILE_ARM_SYNC_OUTPUT");
    }
    println!("cargo:rustc-link-search=native={}", output.display());
    println!("cargo:rustc-link-lib=static=trnm_executor_profile_aarch64_v1");
}

#[cfg(test)]
mod data_controls {
    use super::*;
    fn sample() -> Qualified {
        Qualified {
            archive_bytes: 4096,
            archive_sha: "1".repeat(64),
            object_bytes: 3072,
            object_sha: "2".repeat(64),
        }
    }
    #[test]
    fn exact_binding_roundtrip_and_scope() {
        let value = sample();
        let raw = binding_bytes(&value);
        let actual = parse_binding(&raw);
        assert_eq!(actual.archive_bytes, value.archive_bytes);
        assert_eq!(actual.archive_sha, value.archive_sha);
        assert_eq!(actual.object_bytes, value.object_bytes);
        assert_eq!(actual.object_sha, value.object_sha);
        assert!(std::str::from_utf8(&raw)
            .unwrap()
            .contains("SCHEDULE_CO_SELECTION_QUALIFIED: bool = false"));
    }
    #[test]
    fn full_binding_tail_and_scope_rejections() {
        let raw = String::from_utf8(binding_bytes(&sample())).unwrap();
        for bad in [
            raw.clone() + "\n",
            raw.replace("false;", "true;"),
            raw.replace("50;", "49;"),
        ] {
            assert!(std::panic::catch_unwind(|| parse_binding(bad.as_bytes())).is_err());
        }
    }
    #[test]
    fn canonical_bounded_binding_numbers() {
        let raw = String::from_utf8(binding_bytes(&sample())).unwrap();
        for number in ["0", "04096", "-1", "67108865", "18446744073709551616"] {
            let bad = raw.replacen("4096;", &(number.to_owned() + ";"), 1);
            assert!(std::panic::catch_unwind(|| parse_binding(bad.as_bytes())).is_err());
        }
    }
    #[test]
    fn complete_lowercase_hashes() {
        let raw = String::from_utf8(binding_bytes(&sample())).unwrap();
        for hash in ["a".repeat(63), "A".repeat(64), "g".repeat(64)] {
            let bad = raw.replacen(&"1".repeat(64), &hash, 1);
            assert!(std::panic::catch_unwind(|| parse_binding(bad.as_bytes())).is_err());
        }
    }
    #[test]
    fn complete_archive_header_rejections() {
        for data in [
            Vec::new(),
            b"!<arch>\n".to_vec(),
            vec![0; 64],
            b"!<arch>\ntruncated".to_vec(),
        ] {
            assert!(std::panic::catch_unwind(|| object_member(&data)).is_err());
        }
    }
    #[test]
    fn source_owned_identity_rejects_unqualified_or_replaced_binding() {
        let (archive_bytes, archive_sha, object_bytes, object_sha) = source_owned_identity();
        if archive_bytes == 0 {
            assert!(std::panic::catch_unwind(|| require_source_owned_binding(&sample())).is_err());
        } else {
            let mut value = Qualified {
                archive_bytes,
                archive_sha: archive_sha.to_owned(),
                object_bytes,
                object_sha: object_sha.to_owned(),
            };
            require_source_owned_binding(&value);
            value.archive_sha = "0".repeat(64);
            assert!(std::panic::catch_unwind(|| require_source_owned_binding(&value)).is_err());
        }
    }

    struct Restore(Vec<(&'static str, Option<std::ffi::OsString>)>);
    impl Restore {
        fn begin() -> Self {
            let mut values = Vec::new();
            for key in [
                PROFILE,
                FEATURE,
                "HOST",
                "TARGET",
                "CARGO_FEATURE_HIA_PROFILE_NATIVE",
            ] {
                values.push((key, env::var_os(key)));
                env::remove_var(key);
            }
            Self(values)
        }
    }
    impl Drop for Restore {
        fn drop(&mut self) {
            for (key, value) in &self.0 {
                if let Some(value) = value {
                    env::set_var(key, value)
                } else {
                    env::remove_var(key)
                }
            }
        }
    }
    #[test]
    fn feature_profile_and_target_refusals_before_files() {
        let _restore = Restore::begin();
        env::set_var(PROFILE, "aarch64-direct-slices");
        assert!(std::panic::catch_unwind(run).is_err());
        env::remove_var(PROFILE);
        env::set_var(FEATURE, "1");
        assert!(std::panic::catch_unwind(run).is_err());
        env::set_var(PROFILE, "other");
        assert!(std::panic::catch_unwind(run).is_err());
        env::set_var(PROFILE, "aarch64-direct-slices");
        env::set_var("HOST", "unqualified-target");
        assert!(std::panic::catch_unwind(run).is_err());
    }
    #[test]
    fn inactive_feature_does_not_read_publication() {
        let _restore = Restore::begin();
        run();
    }
}
