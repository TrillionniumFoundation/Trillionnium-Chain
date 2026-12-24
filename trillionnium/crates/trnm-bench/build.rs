//! Explicit source-bound development-only native report basename text.
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::{Read, Write},
    path::{Path, PathBuf},
};

const PINS: &[(&str, usize, &str)] = &[
    (
        "hia/platform/bench_profile_epoch_text_v1/build_static.py",
        3276,
        "49b84ba371162b78498b681f279bdc3215d3dd4e90a198ec03e457c0c58ea6d9",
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
        "hia/src/bench/text.hepta",
        15039,
        "70ece596e813feb515afe8c3abd08122fe6c44ef85bc80f47d17bc071ec5350d",
    ),
    (
        "hia/src/bench/workload.hepta",
        20555,
        "8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3",
    ),
    (
        "trillionnium/Cargo.lock",
        42774,
        "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae",
    ),
    (
        "trillionnium/crates/trnm-bench/Cargo.toml",
        568,
        "b3f083cc9dc160f20422a730947c3b0cf50862593389493293b4953e68cc1827",
    ),
    (
        "trillionnium/crates/trnm-bench/src/main.rs",
        54918,
        "1e9673b90d90c06b4ec72860961f63a65b07000847017946dfd205fa68ec4cf7",
    ),
    (
        "trillionnium/crates/trnm-bench/src/profile_epoch_text_native/mod.rs",
        4163,
        "1fa92a1e8825d4f68fb89bfc0e07e0a49e26fa5eab2f12ca039182108b0d682f",
    ),
    (
        "trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex",
        38897,
        "d44b1a0f97987d802559c5014becb7494c2d338a2808e20a6385fe88bf700c08",
    ),
];
const ARCHIVE: &str = "trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex";
const ARCHIVE_BYTES: usize = 19448;
const ARCHIVE_SHA: &str = "5276c2a7ac7faffa0178d33ace3bc601c5c373bd2bbabef80e748083164867a0";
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

fn epoch_main() {
    println!("cargo:rerun-if-env-changed=CARGO_FEATURE_HIA_PROFILE_EPOCH_TEXT_NATIVE");
    if env::var_os("CARGO_FEATURE_HIA_PROFILE_EPOCH_TEXT_NATIVE").is_none() {
        return;
    }
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "profile epoch text native target unqualified"
    );
    let crate_dir = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest directory"));
    let root = crate_dir.ancestors().nth(3).expect("chain root");
    assert_eq!(
        root.canonicalize().expect("canonical chain root"),
        root,
        "profile epoch text source root is not canonical"
    );
    let mut encoded = None;
    for &(name, extent, sha) in PINS {
        let bytes = read_pin(root, name, extent, sha, "profile epoch text");
        if name == ARCHIVE {
            encoded = Some(bytes);
        }
    }
    let encoded = encoded.expect("archive source is pinned");
    assert_eq!(encoded.len(), ARCHIVE_BYTES * 2 + 1);
    assert_eq!(encoded[ARCHIVE_BYTES * 2], b'\n');
    let archive: Vec<u8> = encoded[..ARCHIVE_BYTES * 2]
        .chunks_exact(2)
        .map(|pair| {
            nibble(pair[0], "profile epoch text") << 4 | nibble(pair[1], "profile epoch text")
        })
        .collect();
    assert_eq!(
        format!("{:x}", Sha256::digest(&archive)),
        ARCHIVE_SHA,
        "profile epoch text archive identity"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = out.join("libtrnm_bench_profile_epoch_text_hia.a");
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
        Err(error) => panic!("profile epoch text archive output: {error}"),
    }
    // Restrict linkage to this one binary, not the workspace.
    println!("cargo:rustc-link-arg-bin=trnm-bench={}", library.display());
}

const REPORT_PINS: &[(&str, usize, &str)] = &[
    (
        "hia/platform/bench_profile_report_v1/build_static.py",
        3623,
        "767458595a6a06a4605be331ff51ef36ce4326e154b0dcaf03c809f37542c1d2",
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
        "trillionnium/Cargo.lock",
        42774,
        "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae",
    ),
    (
        "trillionnium/crates/trnm-bench/Cargo.toml",
        568,
        "b3f083cc9dc160f20422a730947c3b0cf50862593389493293b4953e68cc1827",
    ),
    (
        "trillionnium/crates/trnm-bench/src/main.rs",
        54918,
        "1e9673b90d90c06b4ec72860961f63a65b07000847017946dfd205fa68ec4cf7",
    ),
    (
        "trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs",
        11235,
        "75c3fd69701adea7957a7bfc1ed3793eafa6e25a3db096095b096874bfe919f6",
    ),
    (
        "trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex",
        740933,
        "8fac32072a9314bb26ac6c9d6f6dd37441a67c60bcc3bcc3a17aa0da300acb5a",
    ),
    (
        "trillionnium/crates/trnm-executor/src/lib.rs",
        260802,
        "d5cf48dfe4daa00bd739b39bd3dbbc2148f6bddf171eb0e356b0f1df434db5f4",
    ),
    (
        "hia/components.json",
        1100655,
        "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b",
    ),
    (
        "hia/src/bench/decimal.hepta",
        30272,
        "61b35f2fa696d7910577a9e16f4849eca4c6d32327a07069c9cb2dcca6ce9c23",
    ),
    (
        "hia/src/bench/format_fixed.hepta",
        14338,
        "e02f1ec0b328c6c9f38154f405d51e524f8312df3fc66bcd0f26904daa3dbd99",
    ),
    (
        "hia/src/bench/format_value.hepta",
        4024,
        "e5465ba1869d2e80c258af7b14d665fe34d69eaaba30d0c6b7ea82ac5ac64b07",
    ),
    (
        "hia/src/bench/logarithm.hepta",
        24593,
        "91c1a032912e2ab39defdfd0c35b7c5a2ace3d8f2e667a4cddbaca231f77a73c",
    ),
    (
        "hia/src/bench/profile.hepta",
        41715,
        "62cda29ed7fa450f19098f6ec07a0c6b9013a676b6c18df5e08d67163b01060f",
    ),
    (
        "hia/src/bench/report.hepta",
        190088,
        "eab580538b0d731e1067a5d8fdead1804a7bc8c5d7c6406c1f4a6faeae34b965",
    ),
    (
        "hia/src/bench/text.hepta",
        15039,
        "70ece596e813feb515afe8c3abd08122fe6c44ef85bc80f47d17bc071ec5350d",
    ),
    (
        "hia/src/bench/workload.hepta",
        20555,
        "8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3",
    ),
    (
        "hia/src/codec/json_primitives.hepta",
        8258,
        "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
    ),
    (
        "hia/src/math/binary64.hepta",
        21416,
        "c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0",
    ),
];
const REPORT_ARCHIVE: &str = "trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex";
const REPORT_ARCHIVE_BYTES: usize = 370466;
const REPORT_ARCHIVE_SHA: &str = "59d1b555a94d8ef6afa4d6b35ca3eceee8a592051550d862e97c2c2f50fdd62d";
fn report_main() {
    println!("cargo:rerun-if-env-changed=CARGO_FEATURE_HIA_PROFILE_REPORT_NATIVE");
    if env::var_os("CARGO_FEATURE_HIA_PROFILE_REPORT_NATIVE").is_none() {
        return;
    }
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "profile report native target unqualified"
    );
    let crate_dir = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest directory"));
    let root = crate_dir.ancestors().nth(3).expect("chain root");
    assert_eq!(
        root.canonicalize().expect("canonical chain root"),
        root,
        "profile report source root is not canonical"
    );
    let mut encoded = None;
    for &(name, extent, sha) in REPORT_PINS {
        let bytes = read_pin(root, name, extent, sha, "profile report");
        if name == REPORT_ARCHIVE {
            encoded = Some(bytes);
        }
    }
    let encoded = encoded.expect("archive source is pinned");
    assert_eq!(encoded.len(), REPORT_ARCHIVE_BYTES * 2 + 1);
    assert_eq!(encoded[REPORT_ARCHIVE_BYTES * 2], b'\n');
    let archive: Vec<u8> = encoded[..REPORT_ARCHIVE_BYTES * 2]
        .chunks_exact(2)
        .map(|pair| nibble(pair[0], "profile report") << 4 | nibble(pair[1], "profile report"))
        .collect();
    assert_eq!(
        format!("{:x}", Sha256::digest(&archive)),
        REPORT_ARCHIVE_SHA,
        "profile report archive identity"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = out.join("libtrnm_bench_profile_report_hia.a");
    match fs::symlink_metadata(&library) {
        Ok(metadata) => {
            assert!(metadata.is_file() && metadata.len() == REPORT_ARCHIVE_BYTES as u64);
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
        Err(error) => panic!("profile report archive output: {error}"),
    }
    // Restrict linkage to this one binary, not the workspace.
    println!("cargo:rustc-link-arg-bin=trnm-bench={}", library.display());
}

fn main() {
    epoch_main();
    report_main();
}
