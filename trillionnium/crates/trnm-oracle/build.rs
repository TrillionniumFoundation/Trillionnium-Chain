//! Select the source-bound ordinary Oracle ID candidate.
use std::env;

const PROFILE: &str = "TRNM_ORACLE_ID_PROFILE";
const POLICY_PROFILE: &str = "TRNM_ORACLE_POLICY_PROFILE";
#[cfg(all(unix, feature = "oracle-policy-candidate"))]
mod policy_build;
const SNAPSHOT_PROFILE: &str = "TRNM_ORACLE_SNAPSHOT_PROFILE";
#[cfg(all(unix, feature = "oracle-snapshot-candidate"))]
mod snapshot_build;
const DEVIATION_PROFILE: &str = "TRNM_ORACLE_DEVIATION_PROFILE";
#[cfg(all(unix, feature = "oracle-deviation-candidate"))]
mod deviation_build;
const OBSERVED_OUTCOME_PROFILE: &str = "TRNM_ORACLE_OBSERVED_OUTCOME_PROFILE";
#[cfg(all(unix, feature = "oracle-observed-outcome-candidate"))]
mod observed_outcome_build;

fn main() {
    println!("cargo::rustc-check-cfg=cfg(oracle_id_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "oracle-id-candidate"))]
    assert!(profile.is_none(), "{PROFILE} requires oracle-id-candidate");
    #[cfg(feature = "oracle-id-candidate")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "oracle-id-candidate requires {PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        selected::configure();
        #[cfg(not(unix))]
        panic!("Oracle ID requires Linux x86-64");
    }
    println!("cargo::rustc-check-cfg=cfg(oracle_policy_hia)");
    println!("cargo::rerun-if-env-changed={POLICY_PROFILE}");
    let policy_profile = env::var_os(POLICY_PROFILE);
    #[cfg(not(feature = "oracle-policy-candidate"))]
    assert!(
        policy_profile.is_none(),
        "{POLICY_PROFILE} requires oracle-policy-candidate"
    );
    #[cfg(feature = "oracle-policy-candidate")]
    {
        assert_eq!(
            policy_profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "oracle-policy-candidate requires {POLICY_PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        policy_build::configure();
        #[cfg(not(unix))]
        panic!("Oracle policy requires Linux x86-64");
    }
    println!("cargo::rustc-check-cfg=cfg(oracle_snapshot_hia)");
    println!("cargo::rerun-if-env-changed={SNAPSHOT_PROFILE}");
    let snapshot_profile = env::var_os(SNAPSHOT_PROFILE);
    #[cfg(not(feature = "oracle-snapshot-candidate"))]
    assert!(
        snapshot_profile.is_none(),
        "{SNAPSHOT_PROFILE} requires oracle-snapshot-candidate"
    );
    #[cfg(feature = "oracle-snapshot-candidate")]
    {
        assert_eq!(
            snapshot_profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "oracle-snapshot-candidate requires {SNAPSHOT_PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        snapshot_build::configure();
        #[cfg(not(unix))]
        panic!("Oracle snapshot requires Linux x86-64");
    }
    println!("cargo::rustc-check-cfg=cfg(oracle_deviation_hia)");
    println!("cargo::rerun-if-env-changed={DEVIATION_PROFILE}");
    let deviation_profile = env::var_os(DEVIATION_PROFILE);
    #[cfg(not(feature = "oracle-deviation-candidate"))]
    assert!(
        deviation_profile.is_none(),
        "{DEVIATION_PROFILE} requires oracle-deviation-candidate"
    );
    #[cfg(feature = "oracle-deviation-candidate")]
    {
        assert_eq!(
            deviation_profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "oracle-deviation-candidate requires {DEVIATION_PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        deviation_build::configure();
        #[cfg(not(unix))]
        panic!("Oracle deviation requires Linux x86-64");
    }
    println!("cargo::rustc-check-cfg=cfg(oracle_observed_outcome_hia)");
    println!("cargo::rerun-if-env-changed={OBSERVED_OUTCOME_PROFILE}");
    let observed_outcome_profile = env::var_os(OBSERVED_OUTCOME_PROFILE);
    #[cfg(not(feature = "oracle-observed-outcome-candidate"))]
    assert!(
        observed_outcome_profile.is_none(),
        "{OBSERVED_OUTCOME_PROFILE} requires oracle-observed-outcome-candidate"
    );
    #[cfg(feature = "oracle-observed-outcome-candidate")]
    {
        assert_eq!(
            observed_outcome_profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "oracle-observed-outcome-candidate requires {OBSERVED_OUTCOME_PROFILE}=selfhost without fallback"
        );
        #[cfg(unix)]
        observed_outcome_build::configure();
        #[cfg(not(unix))]
        panic!("Oracle observed outcome requires Linux x86-64");
    }
}

#[cfg(all(unix, feature = "oracle-id-candidate"))]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };

    const MANIFEST: &str = "trillionnium/crates/trnm-oracle/native/oracle_id_selfhost.manifest";
    const ARCHIVE_HEX: &str = "trillionnium/crates/trnm-oracle/native/oracle_id_selfhost.hex";
    const ARCHIVE_BYTES: usize = 33998;
    const ARCHIVE_SHA256: &str = "e7bf3cd1ebe6ef98d9ab4bc82c2ff96d5d3d06d03793fa8e6d8c3db3c8d27502";
    const COMPILER_SHA256: &str =
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";

    const SOURCES: &[&str] = &[
        "hia/components.json",
        "hia/platform/oracle_id_callable_v1/CONTRACT.md",
        "hia/platform/oracle_id_callable_v1/binding.rs",
        "hia/platform/oracle_id_callable_v1/entry.hepta",
        "hia/platform/oracle_id_callable_v1/oracle_id.h",
        "hia/platform/oracle_id_callable_v1/static_build.py",
        "hia/platform/oracle_id_consumer_v1/CONTRACT.md",
        "hia/platform/oracle_id_consumer_v1/publish.py",
        "hia/platform/oracle_id_consumer_v1/qualify.py",
        "hia/src/codec/json_primitives.hepta",
        "hia/src/control_plane/core.hepta",
        "hia/src/crypto/sha256_stream.hepta",
        "hia/src/oracle/values.hepta",
        "hia/tests/c_oracle_id_callable.c",
        "hia/tests/native_support.py",
        "hia/tests/oracle_cases.py",
        "hia/tests/oracle_native.py",
        "hia/tests/oracle_original.rs",
        "hia/tests/rust_oracle_id_callable.rs",
        "hia/tests/test_oracle.py",
        "hia/tests/test_oracle_id_callable.py",
        "hia/tests/test_oracle_id_consumer.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-oracle/Cargo.toml",
        "trillionnium/crates/trnm-oracle/build.rs",
        "trillionnium/crates/trnm-oracle/src/id_hia.rs",
        "trillionnium/crates/trnm-oracle/src/lib.rs",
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
            "noncanonical Oracle ID source"
        );
        let before = fs::symlink_metadata(&path).expect("Oracle ID source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 * 1024 * 1024,
            "Oracle ID source is nonregular, multiply linked or oversized"
        );
        let mut file = fs::File::open(&path).expect("Oracle ID source open");
        assert_eq!(
            identity(&file.metadata().expect("Oracle ID opened source")),
            identity(&before),
            "Oracle ID source changed before read"
        );
        let mut bytes = Vec::new();
        file.by_ref()
            .take(16 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .expect("Oracle ID source read");
        assert_eq!(
            bytes.len() as u64,
            before.len(),
            "Oracle ID source extent changed"
        );
        assert_eq!(
            identity(&file.metadata().expect("Oracle ID source read metadata")),
            identity(&before),
            "Oracle ID source changed during read"
        );
        assert_eq!(
            identity(&fs::symlink_metadata(&path).expect("Oracle ID source path metadata")),
            identity(&before),
            "Oracle ID source path changed during read"
        );
        bytes
    }

    pub(super) fn configure() {
        assert_eq!(
            env::var("HOST").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Oracle ID host"
        );
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "Oracle ID target"
        );
        let manifest_dir =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Oracle manifest dir"));
        let root = manifest_dir
            .ancestors()
            .nth(3)
            .expect("Oracle repository root");
        let raw_manifest = read(root, MANIFEST);
        let manifest = std::str::from_utf8(&raw_manifest).expect("Oracle ID manifest UTF-8");
        assert!(
            manifest.ends_with('\n') && !manifest.contains('\r'),
            "noncanonical Oracle ID manifest line ending"
        );
        let rows: Vec<_> = manifest.split_terminator('\n').collect();
        assert_eq!(
            rows.len(),
            SOURCES.len() + 3,
            "Oracle ID manifest roster differs"
        );
        assert_eq!(
            rows[0], "trnm-oracle-id-selfhost-v1",
            "Oracle ID manifest header"
        );
        assert_eq!(
            rows[1],
            format!("compiler {COMPILER_SHA256}"),
            "Oracle ID compiler differs"
        );
        assert_eq!(
            rows[2],
            format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA256}"),
            "Oracle ID qualified archive identity changed"
        );
        for (relative, row) in SOURCES.iter().zip(&rows[3..]) {
            let source = read(root, relative);
            assert_eq!(
                *row,
                format!("source {} {} {relative}", source.len(), digest(&source)),
                "Oracle ID source binding changed: {relative}"
            );
        }
        let encoded = read(root, ARCHIVE_HEX);
        assert_eq!(
            encoded.len(),
            ARCHIVE_BYTES * 2,
            "Oracle ID archive hex geometry"
        );
        let digit = |value| match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical Oracle ID archive hex"),
        };
        let bytes: Vec<u8> = encoded
            .chunks_exact(2)
            .map(|pair| digit(pair[0]) * 16 + digit(pair[1]))
            .collect();
        assert_eq!(
            digest(&bytes),
            ARCHIVE_SHA256,
            "Oracle ID qualified archive identity changed"
        );
        assert!(
            bytes.starts_with(b"!<arch>\n"),
            "Oracle ID archive envelope"
        );
        let output = PathBuf::from(env::var_os("OUT_DIR").expect("Oracle output directory"));
        let archive = output.join("libtrnm_oracle_id_hia.a");
        fs::write(&archive, &bytes).expect("stage Oracle ID archive");
        assert_eq!(
            fs::read(&archive).unwrap(),
            bytes,
            "Oracle ID archive readback"
        );
        println!("cargo::rustc-link-search=native={}", output.display());
        println!("cargo::rustc-link-lib=static=trnm_oracle_id_hia");
        println!("cargo::rustc-cfg=oracle_id_hia");
    }
}
