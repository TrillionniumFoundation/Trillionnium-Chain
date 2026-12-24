//! Source-bound static native TCP framing, selected only with explicit feature/profile.
use std::env;

const PROFILE: &str = "TRNM_TCP_FRAME_PROFILE";
const NONBLOCK_PROFILE: &str = "TRNM_SOCKET_NONBLOCKING_PROFILE";
const NODELAY_PROFILE: &str = "TRNM_SOCKET_NODELAY_PROFILE";
const PEER_ADDR_PROFILE: &str = "TRNM_SOCKET_PEER_ADDR_PROFILE";
const TIMEOUT_PROFILE: &str = "TRNM_SOCKET_TIMEOUT_PROFILE";
#[cfg(feature = "hia-socket-nodelay-native")]
mod build_socket_nodelay;
#[cfg(all(
    feature = "hia-socket-nodelay-native",
    target_os = "linux",
    target_arch = "aarch64"
))]
mod build_socket_nodelay_aarch64;
#[cfg(feature = "hia-socket-nonblocking-native")]
mod build_socket_nonblocking;
#[cfg(all(
    feature = "hia-socket-nonblocking-native",
    target_os = "linux",
    target_arch = "aarch64"
))]
mod build_socket_nonblocking_aarch64;
#[cfg(feature = "hia-socket-peer-addr-native")]
mod build_socket_peer_addr;
#[cfg(all(
    feature = "hia-socket-peer-addr-native",
    target_os = "linux",
    target_arch = "aarch64"
))]
mod build_socket_peer_addr_aarch64;
#[cfg(feature = "hia-socket-timeout-native")]
mod build_socket_timeout;
#[cfg(all(
    feature = "hia-socket-timeout-native",
    target_os = "linux",
    target_arch = "aarch64"
))]
mod build_socket_timeout_aarch64;
#[cfg(all(
    feature = "hia-tcp-frame-native",
    target_os = "linux",
    target_arch = "aarch64"
))]
mod build_tcp_frame_aarch64;
fn main() {
    println!("cargo:rerun-if-env-changed={PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(tcp_frame_hia)");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "hia-tcp-frame-native"))]
    assert!(profile.is_none(), "{PROFILE} requires hia-tcp-frame-native");
    #[cfg(feature = "hia-tcp-frame-native")]
    {
        match profile.as_deref().and_then(|value| value.to_str()) {
            Some("selfhost") => selected::configure(),
            Some("aarch64-direct") => {
                #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
                build_tcp_frame_aarch64::configure();
                #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
                panic!("aarch64-direct TCP frame profile requires native Linux AArch64");
            }
            _ => panic!("hia-tcp-frame-native requires {PROFILE}=selfhost or aarch64-direct"),
        }
    }
    println!("cargo:rerun-if-env-changed={NONBLOCK_PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(socket_nonblocking_hia)");
    let profile = env::var_os(NONBLOCK_PROFILE);
    #[cfg(not(feature = "hia-socket-nonblocking-native"))]
    assert!(
        profile.is_none(),
        "{NONBLOCK_PROFILE} requires hia-socket-nonblocking-native"
    );
    #[cfg(feature = "hia-socket-nonblocking-native")]
    {
        if profile.as_deref() == Some(std::ffi::OsStr::new("aarch64-direct")) {
            #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
            build_socket_nonblocking_aarch64::configure();
            #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
            panic!("aarch64-direct socket nonblocking profile requires native Linux AArch64");
        } else {
            assert_eq!(
                profile.as_deref(),
                Some(std::ffi::OsStr::new("selfhost")),
                "hia-socket-nonblocking-native requires {NONBLOCK_PROFILE}=selfhost without fallback"
            );
            build_socket_nonblocking::configure();
        }
    }
    println!("cargo:rerun-if-env-changed={NODELAY_PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(socket_nodelay_hia)");
    let profile = env::var_os(NODELAY_PROFILE);
    #[cfg(not(feature = "hia-socket-nodelay-native"))]
    assert!(
        profile.is_none(),
        "{NODELAY_PROFILE} requires hia-socket-nodelay-native"
    );
    #[cfg(feature = "hia-socket-nodelay-native")]
    {
        if profile.as_deref() == Some(std::ffi::OsStr::new("aarch64-direct")) {
            #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
            build_socket_nodelay_aarch64::configure();
            #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
            panic!("aarch64-direct socket nodelay profile requires native Linux AArch64");
        } else {
            assert_eq!(
                profile.as_deref(),
                Some(std::ffi::OsStr::new("selfhost")),
                "hia-socket-nodelay-native requires {NODELAY_PROFILE}=selfhost without fallback"
            );
            build_socket_nodelay::configure();
        }
    }
    println!("cargo:rerun-if-env-changed={PEER_ADDR_PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(socket_peer_addr_hia)");
    let profile = env::var_os(PEER_ADDR_PROFILE);
    #[cfg(not(feature = "hia-socket-peer-addr-native"))]
    assert!(
        profile.is_none(),
        "{PEER_ADDR_PROFILE} requires hia-socket-peer-addr-native"
    );
    #[cfg(feature = "hia-socket-peer-addr-native")]
    {
        if profile.as_deref() == Some(std::ffi::OsStr::new("aarch64-direct")) {
            #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
            build_socket_peer_addr_aarch64::configure();
            #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
            panic!("aarch64-direct socket peer addr profile requires native Linux AArch64");
        } else {
            assert_eq!(
                profile.as_deref(),
                Some(std::ffi::OsStr::new("selfhost")),
                "hia-socket-peer-addr-native requires {PEER_ADDR_PROFILE}=selfhost without fallback"
            );
            build_socket_peer_addr::configure();
        }
    }
    println!("cargo:rerun-if-env-changed={TIMEOUT_PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(socket_timeout_hia)");
    let profile = env::var_os(TIMEOUT_PROFILE);
    #[cfg(not(feature = "hia-socket-timeout-native"))]
    assert!(
        profile.is_none(),
        "{TIMEOUT_PROFILE} requires hia-socket-timeout-native"
    );
    #[cfg(feature = "hia-socket-timeout-native")]
    {
        if profile.as_deref() == Some(std::ffi::OsStr::new("aarch64-direct")) {
            #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
            build_socket_timeout_aarch64::configure();
            #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
            panic!("aarch64-direct socket timeout profile requires native Linux AArch64");
        } else {
            assert_eq!(
                profile.as_deref(),
                Some(std::ffi::OsStr::new("selfhost")),
                "hia-socket-timeout-native requires {TIMEOUT_PROFILE}=selfhost without fallback"
            );
            build_socket_timeout::configure();
        }
    }
}

#[cfg(feature = "hia-tcp-frame-native")]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        path::{Path, PathBuf},
    };
    const MANIFEST: &str = "trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.manifest";
    const ARCHIVE: &str = "trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.hex";
    const SOURCES: &[&str] = &[
        "hia/components.json",
        "hia/platform/tcp_frame_io_v1/CONTRACT.md",
        "hia/platform/tcp_frame_io_v1/PUBLIC_CLIENT_WRITE.md",
        "hia/platform/tcp_frame_io_v1/consumer_publish.py",
        "hia/platform/tcp_frame_io_v1/frame_io.rs",
        "hia/platform/tcp_frame_io_v1/ingress-original-exact.rs",
        "hia/platform/tcp_frame_io_v1/ingress-slow-original-exact.rs",
        "hia/platform/tcp_frame_io_v1/linux_x64.S",
        "hia/platform/tcp_frame_io_v1/public-client-write-actual.rs",
        "hia/platform/tcp_frame_io_v1/public_v2-client-write-original.rs",
        "hia/platform/tcp_frame_io_v1/public_v3-client-write-original.rs",
        "hia/platform/tcp_frame_io_v1/qualify.py",
        "hia/platform/tcp_frame_io_v1/qualify_public_client_write.py",
        "hia/platform/tcp_frame_io_v1/step.hepta",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "trillionnium/Cargo.lock",
        "trillionnium/crates/trnm-pon-node/Cargo.toml",
        "trillionnium/crates/trnm-pon-node/src/ingress.rs",
        "trillionnium/crates/trnm-pon-node/src/ingress/public_v2.rs",
        "trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs",
        "trillionnium/crates/trnm-transport/Cargo.toml",
        "trillionnium/crates/trnm-transport/build.rs",
        "trillionnium/crates/trnm-transport/src/lib.rs",
        "trillionnium/crates/trnm-transport/src/tcp_frame.rs",
    ];
    fn hex_digest(data: &[u8]) -> String {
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
        fs::read(path).expect("read qualified source bytes")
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
    pub fn configure() {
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
        assert_eq!(rows.next(), Some("trnm-tcp-frame-selfhost-v1"));
        assert_eq!(
            rows.next(),
            Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
        );
        let archive = decode(&read(&root, ARCHIVE));
        assert_eq!(
            rows.next(),
            Some(format!("archive {} {}", archive.len(), hex_digest(&archive)).as_str())
        );
        for rel in SOURCES {
            let data = read(&root, rel);
            assert_eq!(
                rows.next(),
                Some(format!("source {} {} {}", data.len(), hex_digest(&data), rel).as_str()),
                "source binding changed: {rel}"
            );
        }
        assert!(
            rows.next().is_none() && text.ends_with('\n'),
            "manifest roster differs"
        );
        // Build links only the named, source-bound archive; no compiler or fallback here.
        let out = PathBuf::from(env::var_os("OUT_DIR").expect("out dir"));
        fs::write(out.join("libtrnm_tcp_frame_selfhost.a"), archive)
            .expect("write pinned static archive");
        println!("cargo:rustc-link-search=native={}", out.display());
        println!("cargo:rustc-link-lib=static=trnm_tcp_frame_selfhost");
        println!("cargo:rustc-cfg=tcp_frame_hia");
    }
}
