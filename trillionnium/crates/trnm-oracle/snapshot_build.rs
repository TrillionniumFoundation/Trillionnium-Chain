//! Load the exact ordinary Oracle snapshot archive and its complete source binding.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::Read,
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
};

const MANIFEST: &str =
    "trillionnium/crates/trnm-oracle/native/oracle_snapshot_guards_selfhost.manifest";
const ARCHIVE_HEX: &str =
    "trillionnium/crates/trnm-oracle/native/oracle_snapshot_guards_selfhost.hex";
const ARCHIVE_BYTES: usize = 4614;
const ARCHIVE_SHA256: &str = "dfa05f477408d3045bd8b4040d9c8bd8a88c572bb9a054613acf728a8d228f69";
const COMPILER_SHA256: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";

const SOURCES: &[&str] = &[
    "config/hia-migration-additions-v2.json",
    "hia/components.json",
    "hia/platform/oracle_id_callable_v1/static_build.py",
    "hia/platform/oracle_id_consumer_v1/publish.py",
    "hia/platform/oracle_id_consumer_v1/qualify.py",
    "hia/platform/oracle_policy_callable_v1/static_build.py",
    "hia/platform/oracle_policy_consumer_v1/publish.py",
    "hia/platform/oracle_policy_consumer_v1/qualify.py",
    "hia/platform/oracle_snapshot_guards_callable_v1/CONTRACT.md",
    "hia/platform/oracle_snapshot_guards_callable_v1/entry.hepta",
    "hia/platform/oracle_snapshot_guards_callable_v1/static_build.py",
    "hia/platform/oracle_snapshot_guards_consumer_v1/CONTRACT.md",
    "hia/platform/oracle_snapshot_guards_consumer_v1/publish.py",
    "hia/platform/oracle_snapshot_guards_consumer_v1/qualify.py",
    "hia/tests/rust_oracle_snapshot_guards_callable.rs",
    "hia/tests/test_migration_external_oracle_snapshot_witness_paths.py",
    "hia/tests/test_oracle_snapshot_guards_callable.py",
    "hia/tests/test_oracle_snapshot_guards_consumer.py",
    "hia/toolchain.lock.json",
    "hia/tools/check_migration.py",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-oracle/Cargo.toml",
    "trillionnium/crates/trnm-oracle/build.rs",
    "trillionnium/crates/trnm-oracle/policy_build.rs",
    "trillionnium/crates/trnm-oracle/snapshot_build.rs",
    "trillionnium/crates/trnm-oracle/src/id_hia.rs",
    "trillionnium/crates/trnm-oracle/src/lib.rs",
    "trillionnium/crates/trnm-oracle/src/policy_hia.rs",
    "trillionnium/crates/trnm-oracle/src/snapshot_hia.rs",
];

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

type FileIdentity = (u64, u64, u32, u64, u64, i64, i64, i64, i64);

fn identity(metadata: &fs::Metadata) -> FileIdentity {
    (
        metadata.dev(),
        metadata.ino(),
        metadata.mode(),
        metadata.nlink(),
        metadata.len(),
        metadata.mtime(),
        metadata.mtime_nsec(),
        metadata.ctime(),
        metadata.ctime_nsec(),
    )
}

fn read(root: &Path, relative: &str) -> Vec<u8> {
    let path = root.join(relative);
    println!("cargo::rerun-if-changed={}", path.display());
    assert_eq!(
        path.canonicalize().ok().as_deref(),
        Some(path.as_path()),
        "noncanonical Oracle snapshot source"
    );
    let before = fs::symlink_metadata(&path).expect("Oracle snapshot source metadata");
    assert!(
        before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
        "Oracle snapshot source is nonregular, multiply linked or oversized"
    );
    let mut file = fs::File::open(&path).expect("Oracle snapshot source open");
    assert_eq!(
        identity(&file.metadata().expect("Oracle snapshot opened source")),
        identity(&before),
        "Oracle snapshot source changed before read"
    );
    let mut bytes = Vec::new();
    file.by_ref()
        .take(16 * 1024 * 1024 + 1)
        .read_to_end(&mut bytes)
        .expect("Oracle snapshot source read");
    assert_eq!(
        bytes.len() as u64,
        before.len(),
        "Oracle snapshot source extent changed"
    );
    assert_eq!(
        identity(
            &file
                .metadata()
                .expect("Oracle snapshot source read metadata")
        ),
        identity(&before),
        "Oracle snapshot source changed during read"
    );
    assert_eq!(
        identity(&fs::symlink_metadata(&path).expect("Oracle snapshot source path metadata")),
        identity(&before),
        "Oracle snapshot source path changed during read"
    );
    bytes
}

pub(super) fn configure() {
    assert_eq!(
        env::var("HOST").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "Oracle snapshot host"
    );
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "Oracle snapshot target"
    );
    let manifest_dir =
        PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Oracle manifest dir"));
    let root = manifest_dir
        .ancestors()
        .nth(3)
        .expect("Oracle repository root");
    let raw_manifest = read(root, MANIFEST);
    let manifest = std::str::from_utf8(&raw_manifest).expect("Oracle snapshot manifest UTF-8");
    assert!(
        manifest.ends_with('\n') && !manifest.contains('\r'),
        "noncanonical Oracle snapshot manifest line ending"
    );
    let rows: Vec<_> = manifest.split_terminator('\n').collect();
    assert_eq!(
        rows.len(),
        SOURCES.len() + 3,
        "Oracle snapshot manifest roster differs"
    );
    assert_eq!(
        rows[0], "trnm-oracle-snapshot-guards-selfhost-v1",
        "Oracle snapshot manifest header"
    );
    assert_eq!(
        rows[1],
        format!("compiler {COMPILER_SHA256}"),
        "Oracle snapshot compiler differs"
    );
    assert_eq!(
        rows[2],
        format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
        "Oracle snapshot qualified archive identity changed"
    );
    for (relative, row) in SOURCES.iter().zip(&rows[3..]) {
        let source = read(root, relative);
        assert_eq!(
            *row,
            format!("source {} {} {relative}", source.len(), digest(&source)),
            "Oracle snapshot source binding changed: {relative}"
        );
    }
    let encoded = read(root, ARCHIVE_HEX);
    assert_eq!(
        encoded.len(),
        ARCHIVE_BYTES * 2,
        "Oracle snapshot archive hex geometry"
    );
    let digit = |value| match value {
        b'0'..=b'9' => value - b'0',
        b'a'..=b'f' => value - b'a' + 10,
        _ => panic!("noncanonical Oracle snapshot archive hex"),
    };
    let bytes: Vec<u8> = encoded
        .chunks_exact(2)
        .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
        .collect();
    assert_eq!(
        digest(&bytes),
        ARCHIVE_SHA256,
        "Oracle snapshot qualified archive identity changed"
    );
    assert!(
        bytes.starts_with(b"!<arch>\n"),
        "Oracle snapshot archive envelope"
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Oracle output directory"));
    let archive = output.join("libtrnm_oracle_snapshot_guards_hia.a");
    fs::write(&archive, &bytes).expect("stage Oracle snapshot archive");
    assert_eq!(
        fs::read(&archive).unwrap(),
        bytes,
        "Oracle snapshot archive readback"
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static=trnm_oracle_snapshot_guards_hia");
    println!("cargo::rustc-cfg=oracle_snapshot_hia");
}
