//! Pinned explicit public verification; default bridge has no native link.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::Read,
    path::{Path, PathBuf},
};

const PINS: &[(&str, usize, &str)] = &[
    (
        "hia/platform/pq_public_verify_caller_v1/build_static.py",
        3323,
        "bac2a0f05f9fe84c7186a3efda73c9cc4845cfde4381cd4f25509ee2659ff629",
    ),
    (
        "hia/components.json",
        1100655,
        "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b",
    ),
    (
        "hia/toolchain.lock.json",
        221,
        "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    ),
    (
        "hia/tools/toolchain.py",
        14370,
        "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    ),
    (
        "hia/src/crypto/pq_auth_verify.hepta",
        9021,
        "999a20145a5aa4eef275283f4456395d37b0aebac3e6fb0191b092e7975f7f54",
    ),
    (
        "hia/src/crypto/ml_dsa.hepta",
        61970,
        "783dbcdd70bbf64c7a1f9f3ed14df78762d21b212be0671b12bc76abc8522358",
    ),
    (
        "hia/src/crypto/keccak_stream.hepta",
        58424,
        "c385ce2f0625fcf5be69150c8bea2c67639720fae259b4a29b563287c8a904ea",
    ),
    (
        "hia/src/crypto/ml_dsa_poly.hepta",
        23302,
        "95997b9573cd8b23c78358796531bb2fd7512d0e6e8f4c7123c9966573c5b3e2",
    ),
    (
        "trillionnium/Cargo.toml",
        2366,
        "8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d",
    ),
    (
        "trillionnium/Cargo.lock",
        42774,
        "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae",
    ),
    (
        "tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock",
        42774,
        "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2",
    ),
    (
        "config/pon/da-public-crypto-lock-transition-v2.json",
        2255,
        "9011a774731b32b45f69ae0f89eae24915cd10561a81b1e16ecd23b958381da6",
    ),
    (
        "trillionnium/crates/trnm-protocol/src/pq_frame.rs",
        13891,
        "9fd553c520759f05e0f81b5d740a25a045a8c0424349aa94ff786f74b881a429",
    ),
    (
        "trillionnium/crates/trnm-protocol/src/crypto_profile.rs",
        41595,
        "1913065a325e540797df6bf1b7319b331d76ac1c7c2ea1920d19a822e702654a",
    ),
    (
        "trillionnium/crates/trnm-crypto-primitives/Cargo.toml",
        1475,
        "4fca192b152328f744bb7292ec53d5e6f37b9298d291e0d56b3c9d5c96fa5c8b",
    ),
    (
        "trillionnium/crates/trnm-crypto-primitives/src/lib.rs",
        12198,
        "f7e94a77032f2fdcfd895fb3cef957c231d925dc0f6c255c32ea7e17f474283b",
    ),
    (
        "trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs",
        12902,
        "536270dab4fd54a243a10c90eff2a4269911ad1537196dc937b6e3a33082929b",
    ),
    (
        "trillionnium/crates/trnm-crypto-primitives/src/pq_public_verify_observation.rs",
        2380,
        "da858c77f635f79b42d5d800b0035238de45d8e61197a4e2116426acae5acf14",
    ),
    (
        "trillionnium/crates/trnm-data-availability/Cargo.toml",
        1623,
        "3827a0f22f91d12c7c1b4143a1a4258e5a09c69f504c17108095685f65968c96",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/cell/pq.rs",
        19119,
        "b01d16b0cffcec095acb93db8aa4334584ae9b2bb57b86c0ef5e8d5f6f82e145",
    ),
    (
        "trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml",
        376,
        "3f84b7394847cc0d92b62371575b7602d921f43893413a0972c4e11f2f60babd",
    ),
    (
        "trillionnium/crates/trnm-pq-public-verify-bridge/src/lib.rs",
        5384,
        "be74c713bf59106768f1a808bdfd509992d86849e82fb45342986eb526398426",
    ),
    (
        "trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex",
        250409,
        "74ff2e82cf99d5f6469c730037b41bcb492cd082cefe32766949526b1c490db2",
    ),
];
const ARCHIVE: &str =
    "trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex";
const ARCHIVE_BYTES: usize = 125204;
const ARCHIVE_SHA: &str = "b4311a673d47ca6b6383dec282d086172a74a1ee2498a778029a6f5b1641a7e4";

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn check(root: &Path, rel: &str, size: usize, hash: &str) -> Vec<u8> {
    let path = root.join(rel);
    assert_eq!(
        path.canonicalize().expect("public verify source path"),
        path,
        "public verify source path"
    );
    assert!(
        fs::symlink_metadata(&path)
            .expect("source access")
            .is_file(),
        "public verify source type"
    );
    let printable = path.to_str().expect("source text path");
    assert!(!printable.contains(['\r', '\n']), "source text path");
    println!("cargo:rerun-if-changed={printable}");
    let mut bytes = Vec::new();
    fs::File::open(&path)
        .expect("source open")
        .take((size + 1) as u64)
        .read_to_end(&mut bytes)
        .expect("source read");
    assert_eq!(bytes.len(), size, "public verify source extent");
    assert_eq!(digest(&bytes), hash, "public verify source identity");
    bytes
}

fn nibble(b: u8) -> u8 {
    match b {
        b'0'..=b'9' => b - b'0',
        b'a'..=b'f' => b - b'a' + 10,
        _ => panic!("public verify canonical archive hex"),
    }
}

fn main() {
    println!("cargo:rerun-if-env-changed=CARGO_FEATURE_SELFHOST_LINUX_X64_V1");
    if env::var_os("CARGO_FEATURE_SELFHOST_LINUX_X64_V1").is_none() {
        return;
    }
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "public verify target unsupported"
    );
    let manifest = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"));
    let root = manifest
        .ancestors()
        .nth(3)
        .expect("repository root")
        .canonicalize()
        .expect("repository root");
    let mut archive_hex = Vec::new();
    for &(path, size, hash) in PINS {
        let bytes = check(&root, path, size, hash);
        if path == ARCHIVE {
            archive_hex = bytes;
        }
    }
    assert_eq!(archive_hex.len(), ARCHIVE_BYTES * 2 + 1);
    assert_eq!(archive_hex.pop(), Some(b'\n'));
    let archive: Vec<u8> = archive_hex
        .chunks_exact(2)
        .map(|p| (nibble(p[0]) << 4) | nibble(p[1]))
        .collect();
    assert_eq!(archive.len(), ARCHIVE_BYTES);
    assert_eq!(digest(&archive), ARCHIVE_SHA);
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("OUT_DIR"));
    fs::write(
        out.join("libtrnm_pq_public_signature_verify_hia.a"),
        archive,
    )
    .expect("archive stage");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=trnm_pq_public_signature_verify_hia");
}
