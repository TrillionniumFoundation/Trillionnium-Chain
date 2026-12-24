//! Link only the explicitly selected source-bound development public observations.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::{Read, Write},
    path::{Path, PathBuf},
};

const PINS: &[(&str, usize, &str)] = &[
    (
        "hia/platform/fixed_hash32_text_caller_v1/build_static.py",
        3592,
        "c05a17b4ce64268def43df4a99c0a10c4873a792a575e0eb6ef951192b68c56a",
    ),
    (
        "hia/src/crypto/fixed_hash32_text.hepta",
        3599,
        "2f6034435a63b59f96dd6ba979de0c9c1a8b863a97c6b018752d11a7c8e23f2d",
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
        "trillionnium/crates/trnm-data-availability/src/cell.rs",
        16077,
        "19b52fd2ef2e08cdfb461276965e3a22d8b1282780625a2cd147898644d2e3e1",
    ),
    (
        "trillionnium/crates/trnm-data-availability/Cargo.toml",
        1623,
        "3827a0f22f91d12c7c1b4143a1a4258e5a09c69f504c17108095685f65968c96",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs",
        40729,
        "6b4629df528f586644b0568be0304865444365da59e296d4e52e4fe1614f5473",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/bin/cell_manifest_hash32_native/mod.rs",
        2984,
        "dc09e72c17139c6fa826c2b67eaaee8a8af744360212d0b63a9c3db833046739",
    ),
    (
        "trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex",
        10141,
        "1e430dbf4fcbb1dd6a3078a6e2ddb8e33bc5206e7726d3be52a1b84f13269805",
    ),
];
const ARCHIVE: &str =
    "trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex";
const ARCHIVE_BYTES: usize = 5070;
const ARCHIVE_SHA: &str = "c5d615ed06aec35174818f37e4894facb71009f07f1ced7f1a4b03736e5a4cf5";

const PQ_PINS: &[(&str, usize, &str)] = &[
    (
        "hia/platform/pq_spki_id_caller_v1/build_static.py",
        3241,
        "c42071dd314943da6dac1763f1aa762bbf14bcafc40e5824ea4edbd18983606f",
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
        "hia/src/crypto/pq_frame.hepta",
        52081,
        "8f2d27766e7cfec3db30d01ee20bf681b3ccc8cb80a741c9f86a61b9ad0b746e",
    ),
    (
        "hia/src/crypto/keccak_stream.hepta",
        58424,
        "c385ce2f0625fcf5be69150c8bea2c67639720fae259b4a29b563287c8a904ea",
    ),
    (
        "hia/src/crypto/ml_dsa.hepta",
        61970,
        "783dbcdd70bbf64c7a1f9f3ed14df78762d21b212be0671b12bc76abc8522358",
    ),
    (
        "hia/src/crypto/ml_dsa_poly.hepta",
        23302,
        "95997b9573cd8b23c78358796531bb2fd7512d0e6e8f4c7123c9966573c5b3e2",
    ),
    (
        "hia/src/crypto/ml_dsa_keygen.hepta",
        31245,
        "372d4e425d6387057e1ac2a5fc4e3613a1d2167dcee5f03753e074e35b6230ea",
    ),
    (
        "hia/src/crypto/sha256_stream.hepta",
        115632,
        "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
    ),
    (
        "hia/src/crypto/sha512_arena.hepta",
        33204,
        "ca215a8059b0c3d459f852e8c9e5e86924a7a051b2d27595580097be51677e02",
    ),
    (
        "hia/src/crypto/sha512_stream.hepta",
        19160,
        "a8317ed7222d89153c87ddafabf8232c7e68dbe87d2431691f9af0cd3bd564a0",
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
        "trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs",
        12902,
        "536270dab4fd54a243a10c90eff2a4269911ad1537196dc937b6e3a33082929b",
    ),
    (
        "trillionnium/crates/trnm-data-availability/Cargo.toml",
        1623,
        "3827a0f22f91d12c7c1b4143a1a4258e5a09c69f504c17108095685f65968c96",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs",
        40729,
        "6b4629df528f586644b0568be0304865444365da59e296d4e52e4fe1614f5473",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/bin/cell_pq/mod.rs",
        2562,
        "a78a31d81cf04a34391a339aa476527176d17cb80cc8f66da5a83f09fba642f5",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/bin/cell_pq_spki_id_native/mod.rs",
        6416,
        "6c4ac8d0efec9cc8937af9de50db6a11b1aa9d8dfaca7ec4c73318f12ce5e599",
    ),
    (
        "trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex",
        372361,
        "015c828967cd553ba2db53806fd74499e9e583288194a409ea1c78e65feb73af",
    ),
];
const PQ_ARCHIVE: &str =
    "trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex";
const PQ_ARCHIVE_BYTES: usize = 186180;
const PQ_ARCHIVE_SHA: &str = "e4fbee7fb578cf9a120b20280f1c28dd135356ea6abc9035425bdd8200c4d1a3";

fn read_pin(root: &Path, name: &str, extent: usize, sha: &str, profile: &str) -> Vec<u8> {
    let mut path = root.to_path_buf();
    for segment in name.split('/') {
        assert!(!segment.is_empty() && segment != "." && segment != "..");
        path.push(segment);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect source pin")
                .file_type()
                .is_symlink(),
            "{profile} pin symlink"
        );
    }
    println!("cargo:rerun-if-changed={}", path.display());
    let metadata = fs::symlink_metadata(&path).expect("inspect fixed source");
    assert!(
        metadata.is_file() && metadata.len() == extent as u64,
        "{profile} source extent"
    );
    let mut stream = fs::File::open(&path).expect("open fixed source pin");
    let opened = stream.metadata().expect("inspect opened source");
    assert!(opened.is_file() && opened.len() == extent as u64);
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert_eq!(
            (metadata.dev(), metadata.ino()),
            (opened.dev(), opened.ino())
        );
        assert_eq!(opened.nlink(), 1, "{profile} hardlinked source");
    }
    let mut bytes = Vec::with_capacity(extent);
    (&mut stream)
        .take(extent as u64 + 1)
        .read_to_end(&mut bytes)
        .expect("read bounded fixed source pin");
    let after = fs::symlink_metadata(&path).expect("reinspect fixed source");
    assert!(after.is_file() && after.len() == extent as u64);
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        assert_eq!((after.dev(), after.ino()), (opened.dev(), opened.ino()));
        assert_eq!(after.nlink(), 1);
    }
    assert_eq!(bytes.len(), extent, "{profile} source length");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        sha,
        "{profile} source identity"
    );
    bytes
}

fn nibble(value: u8, profile: &str) -> u8 {
    match value {
        b'0'..=b'9' => value - b'0',
        b'a'..=b'f' => value - b'a' + 10,
        _ => panic!("noncanonical {profile} archive hex"),
    }
}

fn manifest_hash32_main() {
    println!("cargo:rerun-if-env-changed=CARGO_FEATURE_HIA_MANIFEST_HASH32_NATIVE");
    if env::var_os("CARGO_FEATURE_HIA_MANIFEST_HASH32_NATIVE").is_none() {
        return;
    }
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "manifest hash32 native target unqualified"
    );
    let crate_dir = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest directory"));
    let root = crate_dir.ancestors().nth(3).expect("chain root");
    assert_eq!(
        root.canonicalize().expect("canonical chain root"),
        root,
        "manifest hash32 source root is not canonical"
    );
    let mut encoded = None;
    for &(name, extent, sha) in PINS {
        let bytes = read_pin(root, name, extent, sha, "manifest hash32");
        if name == ARCHIVE {
            encoded = Some(bytes);
        }
    }
    let encoded = encoded.expect("archive source is pinned");
    assert_eq!(encoded.len(), ARCHIVE_BYTES * 2 + 1);
    assert_eq!(encoded[ARCHIVE_BYTES * 2], b'\n');
    let archive: Vec<u8> = encoded[..ARCHIVE_BYTES * 2]
        .chunks_exact(2)
        .map(|pair| nibble(pair[0], "manifest hash32") << 4 | nibble(pair[1], "manifest hash32"))
        .collect();
    assert_eq!(
        format!("{:x}", Sha256::digest(&archive)),
        ARCHIVE_SHA,
        "manifest hash32 archive identity"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = out.join("libtrnm_manifest_hash32_hia.a");
    match fs::symlink_metadata(&library) {
        Ok(metadata) => {
            assert!(metadata.is_file() && metadata.len() == ARCHIVE_BYTES as u64);
            assert_eq!(fs::read(&library).expect("read existing archive"), archive);
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&library)
                .expect("create private archive");
            file.write_all(&archive).expect("write pinned archive");
            file.sync_all().expect("sync pinned archive");
        }
        Err(error) => panic!("manifest hash32 archive output: {error}"),
    }
    // Restrict linkage to this one binary, not the data-availability library.
    println!("cargo:rustc-link-arg-bin=trnm-cell={}", library.display());
}

fn pq_spki_id_main() {
    const PROFILE: &str = "PQ public key-id";
    println!("cargo:rerun-if-env-changed=CARGO_FEATURE_HIA_PQ_PUBLIC_KEY_ID_NATIVE");
    if env::var_os("CARGO_FEATURE_HIA_PQ_PUBLIC_KEY_ID_NATIVE").is_none() {
        return;
    }
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "PQ public key-id native target unqualified"
    );
    let crate_dir = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest directory"));
    let root = crate_dir.ancestors().nth(3).expect("chain root");
    assert_eq!(
        root.canonicalize().expect("canonical chain root"),
        root,
        "PQ public key-id source root is not canonical"
    );
    let mut encoded = None;
    for &(name, extent, sha) in PQ_PINS {
        let bytes = read_pin(root, name, extent, sha, PROFILE);
        if name == PQ_ARCHIVE {
            encoded = Some(bytes);
        }
    }
    let encoded = encoded.expect("archive source is pinned");
    assert_eq!(encoded.len(), PQ_ARCHIVE_BYTES * 2 + 1);
    assert_eq!(encoded[PQ_ARCHIVE_BYTES * 2], b'\n');
    let archive: Vec<u8> = encoded[..PQ_ARCHIVE_BYTES * 2]
        .chunks_exact(2)
        .map(|pair| nibble(pair[0], PROFILE) << 4 | nibble(pair[1], PROFILE))
        .collect();
    assert_eq!(
        format!("{:x}", Sha256::digest(&archive)),
        PQ_ARCHIVE_SHA,
        "PQ public key-id native archive identity"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = out.join("libtrnm_pq_public_spki_id_hia.a");
    match fs::symlink_metadata(&library) {
        Ok(metadata) => {
            assert!(metadata.is_file() && metadata.len() == PQ_ARCHIVE_BYTES as u64);
            assert_eq!(fs::read(&library).expect("read existing archive"), archive);
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&library)
                .expect("create private archive");
            file.write_all(&archive).expect("write pinned archive");
            file.sync_all().expect("sync pinned archive");
        }
        Err(error) => panic!("PQ public key-id archive output: {error}"),
    }
    // Link only the explicit public-key serialization command's binary; no
    // library, network identity, TLS, signing or other authorization consumer.
    println!("cargo:rustc-link-arg-bin=trnm-cell={}", library.display());
}

fn main() {
    manifest_hash32_main();
    pq_spki_id_main();
}
