//! Explicit source-bound HIA grouped-shard-resource-totals architecture profiles.
#[path = "build_grouped_shard_resource_totals_aarch64.rs"]
mod aarch64;
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    path::{Path, PathBuf},
};
const MANIFEST: &str = "trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_selfhost.manifest";
const ARCHIVE: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_selfhost.hex";
const ARCHIVE_SHA: &str = "8852832bc3db55b2f2e1ea5f0ded5b3ed029407dcd48c2843f34afb2d0c4c794";
const SOURCES: &[&str] = &[
    "hia/components.json",
    "hia/platform/node_grouped_shard_resource_totals_v1/CONTRACT.md",
    "hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in",
    "hia/platform/node_grouped_shard_resource_totals_v1/build_static.py",
    "hia/platform/node_grouped_shard_resource_totals_v1/step.hepta",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/engine.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/version_grouped_shard_v3_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
];

fn digest(data: &[u8]) -> String {
    format!("{:x}", Sha256::digest(data))
}
fn read(root: &Path, rel: &str) -> Vec<u8> {
    let p = root.join(rel);
    println!("cargo:rerun-if-changed={}", p.display());
    assert_eq!(
        p.canonicalize().ok().as_deref(),
        Some(p.as_path()),
        "noncanonical source {rel}"
    );
    assert!(p.is_file(), "nonregular source {rel}");
    fs::read(p).expect("read qualified grouped-shard-resource-totals source")
}
fn decode(raw: &[u8]) -> Vec<u8> {
    let data = raw.strip_suffix(b"\n").expect("archive hex exact newline");
    assert!(
        data.len().is_multiple_of(2) && !data.is_empty(),
        "archive geometry"
    );
    data.chunks_exact(2)
        .map(|p| {
            let digit = |x| match x {
                b'0'..=b'9' => x - b'0',
                b'a'..=b'f' => x - b'a' + 10,
                _ => panic!("noncanonical hex"),
            };
            (digit(p[0]) << 4) | digit(p[1])
        })
        .collect()
}
pub(crate) fn configure() {
    println!("cargo:rustc-check-cfg=cfg(node_grouped_shard_resource_totals_hia)");
    println!("cargo:rerun-if-env-changed=TRNM_NODE_GROUPED_SHARD_RESOURCE_TOTALS_PROFILE");
    let selected =
        env::var_os("CARGO_FEATURE_HIA_NODE_GROUPED_SHARD_RESOURCE_TOTALS_NATIVE").is_some();
    let profile = env::var("TRNM_NODE_GROUPED_SHARD_RESOURCE_TOTALS_PROFILE");
    if !selected {
        assert!(
            matches!(profile, Err(env::VarError::NotPresent)),
            "grouped-shard-resource-totals profile requested without explicit feature"
        );
        return;
    }
    if profile.as_deref() == Ok("aarch64-direct") {
        aarch64::configure();
        return;
    }
    assert_eq!(
        profile.as_deref(),
        Ok("selfhost"),
        "explicit selfhost grouped-shard-resource-totals profile required"
    );
    assert_eq!(env::var("HOST").as_deref(), Ok("x86_64-unknown-linux-gnu"));
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu")
    );
    assert_eq!(env::var("CARGO_CFG_TARGET_ARCH").as_deref(), Ok("x86_64"));
    assert_eq!(env::var("CARGO_CFG_TARGET_OS").as_deref(), Ok("linux"));
    assert_eq!(env::var("CARGO_CFG_TARGET_ENDIAN").as_deref(), Ok("little"));
    assert_eq!(
        env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref(),
        Ok("64")
    );
    let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"))
        .join("../../..")
        .canonicalize()
        .expect("root");
    let manifest = read(&root, MANIFEST);
    let text = std::str::from_utf8(&manifest).expect("manifest utf8");
    let mut rows = text.lines();
    assert_eq!(
        rows.next(),
        Some("trnm-node-grouped-shard-resource-totals-selfhost-v1")
    );
    assert_eq!(
        rows.next(),
        Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
    );
    let archive = decode(&read(&root, ARCHIVE));
    assert_eq!(archive.len(), 6302);
    assert_eq!(
        digest(&archive),
        ARCHIVE_SHA,
        "independent native archive pin differs"
    );
    assert_eq!(
        rows.next(),
        Some(format!("archive {} {}", archive.len(), digest(&archive)).as_str())
    );
    for rel in SOURCES {
        let data = read(&root, rel);
        assert_eq!(
            rows.next(),
            Some(format!("source {} {} {}", data.len(), digest(&data), rel).as_str()),
            "source binding changed: {rel}"
        );
    }
    assert!(
        rows.next().is_none() && text.ends_with('\n'),
        "manifest roster differs"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("out dir"));
    fs::write(
        out.join("libtrnm_node_grouped_shard_resource_totals_selfhost.a"),
        archive,
    )
    .expect("write qualified archive");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=trnm_node_grouped_shard_resource_totals_selfhost");
    println!("cargo:rustc-cfg=node_grouped_shard_resource_totals_hia");
}
