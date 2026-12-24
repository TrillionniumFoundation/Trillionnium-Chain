//! Separate source-bound Linux x86-64 socket setup profile.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    path::{Path, PathBuf},
};

const MANIFEST: &str =
    "trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.manifest";
const ARCHIVE: &str = "trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.hex";
const SOURCES: &[&str] = &[
    "hia/components.json",
    "hia/platform/socket_peer_addr_v1/CONSUMER.md",
    "hia/platform/socket_peer_addr_v1/CONTRACT.md",
    "hia/platform/socket_peer_addr_v1/abi_check.c",
    "hia/platform/socket_peer_addr_v1/consumer_publish.py",
    "hia/platform/socket_peer_addr_v1/external_guards.rs",
    "hia/platform/socket_peer_addr_v1/ingress-caller-original.txt",
    "hia/platform/socket_peer_addr_v1/linux_x64.S",
    "hia/platform/socket_peer_addr_v1/original-binding.json",
    "hia/platform/socket_peer_addr_v1/replay.rs",
    "hia/platform/socket_peer_addr_v1/socket_peer_addr.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-conversion-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-cvt-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-ipv4-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-ipv6-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-peer-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-sockname-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-v4-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-v6-original.rs",
    "hia/platform/socket_peer_addr_v1/step.hepta",
    "hia/platform/socket_peer_addr_v1/verify_original.py",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs",
    "trillionnium/crates/trnm-transport/Cargo.toml",
    "trillionnium/crates/trnm-transport/build.rs",
    "trillionnium/crates/trnm-transport/build_socket_peer_addr.rs",
    "trillionnium/crates/trnm-transport/src/lib.rs",
    "trillionnium/crates/trnm-transport/src/socket_peer_addr.rs",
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
    fs::read(path).expect("read qualified peer-address source bytes")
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
    assert_eq!(rows.next(), Some("trnm-socket-peer-addr-selfhost-v1"));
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
    fs::write(out.join("libtrnm_socket_peer_addr_selfhost.a"), archive)
        .expect("write qualified archive");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=trnm_socket_peer_addr_selfhost");
    println!("cargo:rustc-cfg=socket_peer_addr_hia");
}
