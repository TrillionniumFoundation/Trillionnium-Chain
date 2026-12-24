//! Explicit source-bound native x86-64 HIA reserve-growth profile.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    path::{Path, PathBuf},
};
const MANIFEST: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.manifest";
const ARCHIVE: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.hex";
const ARCHIVE_SHA: &str = "5a590c281c0100b886245ecaca124d7ef35be67ebfd54013c5578f3c3c141503";
const SOURCES: &[&str] = &[
    "hia/components.json",
    "hia/platform/sqlite_reserve_growth_v1/CONTRACT.md",
    "hia/platform/sqlite_reserve_growth_v1/build_static.py",
    "hia/platform/sqlite_reserve_growth_v1/original_oracle.rs",
    "hia/platform/sqlite_reserve_growth_v1/qualify.py",
    "hia/platform/sqlite_reserve_growth_v1/step.hepta",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_reserve_growth.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs",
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
    fs::read(p).expect("read qualified reserve-growth source")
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
    println!("cargo:rustc-check-cfg=cfg(sqlite_reserve_growth_hia)");
    println!("cargo:rerun-if-env-changed=TRNM_SQLITE_RESERVE_GROWTH_PROFILE");
    let selected = env::var_os("CARGO_FEATURE_HIA_SQLITE_RESERVE_GROWTH_NATIVE").is_some();
    let profile = env::var("TRNM_SQLITE_RESERVE_GROWTH_PROFILE");
    if !selected {
        assert!(
            matches!(profile, Err(env::VarError::NotPresent)),
            "reserve-growth profile requested without explicit feature"
        );
        return;
    }
    assert_eq!(
        profile.as_deref(),
        Ok("selfhost"),
        "explicit selfhost reserve-growth profile required"
    );
    assert_eq!(env::var("HOST").as_deref(), Ok("x86_64-unknown-linux-gnu"));
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu")
    );
    let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"))
        .join("../../..")
        .canonicalize()
        .expect("root");
    let manifest = read(&root, MANIFEST);
    let text = std::str::from_utf8(&manifest).expect("manifest utf8");
    let mut rows = text.lines();
    assert_eq!(rows.next(), Some("trnm-sqlite-reserve-growth-selfhost-v1"));
    assert_eq!(
        rows.next(),
        Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
    );
    let archive = decode(&read(&root, ARCHIVE));
    assert_eq!(archive.len(), 9400);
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
        out.join("libtrnm_sqlite_reserve_growth_selfhost.a"),
        archive,
    )
    .expect("write qualified archive");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=trnm_sqlite_reserve_growth_selfhost");
    println!("cargo:rustc-cfg=sqlite_reserve_growth_hia");
}
