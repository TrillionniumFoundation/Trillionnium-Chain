//! Source-bound selected ordinary M05 QoS and durable-pool decisions.
mod current_source_build;
mod current_source_build_v3;
mod current_source_route_v3;
mod durable_build;
mod typed_metadata_build;
use std::env;
const PROFILE: &str = "TRNM_MEMPOOL_QOS_PROFILE";
fn main() {
    current_source_route_v3::profile();
    durable_build::configure();
    typed_metadata_build::configure();
    println!("cargo:rerun-if-env-changed={PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(mempool_qos_hia)");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "hia-mempool-qos-native"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires hia-mempool-qos-native"
    );
    #[cfg(feature = "hia-mempool-qos-native")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "hia-mempool-qos-native requires {PROFILE}=selfhost without fallback"
        );
        if !crate::current_source_route_v3::select("qos") {
            selected::configure();
        }
    }
}
#[cfg(feature = "hia-mempool-qos-native")]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        path::{Path, PathBuf},
    };

    const MANIFEST: &str = "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest";
    const ARCHIVE: &str = "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.hex";
    const SOURCES: &[&str] = &[
        "hia/components.json",
        "hia/platform/mempool_qos_consumer_v1/CONTRACT.md",
        "hia/platform/mempool_qos_consumer_v1/consumer_publish.py",
        "hia/src/mempool/lane_quota.hepta",
        "hia/tests/native_support.py",
        "hia/tests/rust_mempool_pop_reference.rs",
        "hia/tests/rust_mempool_quota_reference.rs",
        "hia/tests/rust_mempool_snapshot_reference.rs",
        "hia/tests/test_mempool_quota.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "trillionnium/Cargo.lock",
        "trillionnium/crates/trnm-mempool/Cargo.toml",
        "trillionnium/crates/trnm-mempool/build.rs",
        "trillionnium/crates/trnm-mempool/src/lib.rs",
        "trillionnium/crates/trnm-mempool/src/qos_native.rs",
        "trillionnium/crates/trnm-mempool/src/qos_native_tests.rs",
        "trillionnium/crates/trnm-pon-node/Cargo.toml",
    ];
    fn digest(data: &[u8]) -> String {
        format!("{:x}", Sha256::digest(data))
    }
    fn read(root: &Path, rel: &str) -> Vec<u8> {
        let path = root.join(rel);
        println!("cargo:rerun-if-changed={}", path.display());
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "noncanonical source {rel}"
        );
        assert!(path.is_file(), "nonregular source {rel}");
        fs::read(path).expect("read qualified M05 QoS source bytes")
    }
    fn decode(data: &[u8]) -> Vec<u8> {
        assert!(
            data.len().is_multiple_of(2) && !data.is_empty(),
            "archive hex geometry"
        );
        data.chunks_exact(2)
            .map(|p| {
                let digit = |b| match b {
                    b'0'..=b'9' => b - b'0',
                    b'a'..=b'f' => b - b'a' + 10,
                    _ => panic!("noncanonical archive hex"),
                };
                (digit(p[0]) << 4) | digit(p[1])
            })
            .collect()
    }
    pub(crate) fn configure() {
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
        assert_eq!(rows.next(), Some("trnm-mempool-qos-selfhost-v1"));
        assert_eq!(
            rows.next(),
            Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
        );
        let archive = decode(&read(&root, ARCHIVE));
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
        fs::write(out.join("libtrnm_mempool_qos_selfhost.a"), archive)
            .expect("write qualified archive");
        println!("cargo:rustc-link-search=native={}", out.display());
        println!("cargo:rustc-link-lib=static=trnm_mempool_qos_selfhost");
        println!("cargo:rustc-cfg=mempool_qos_hia");
    }
}
