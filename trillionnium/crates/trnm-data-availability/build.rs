//! Link only the source-bound, opt-in development manifest hash32 candidate.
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
        1329,
        "a411e308043ec01d1d3b3901d2ab630ee31442eab7ebd24a395573cb3649f997",
    ),
    (
        "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs",
        39350,
        "9770c79b07a70d875cc0fa40ff4edc439cd805662c6b0a98c9ff510c679b4cc7",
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

fn read_pin(root: &Path, name: &str, extent: usize, sha: &str) -> Vec<u8> {
    let mut path = root.to_path_buf();
    for segment in name.split('/') {
        assert!(!segment.is_empty() && segment != "." && segment != "..");
        path.push(segment);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect source pin")
                .file_type()
                .is_symlink(),
            "manifest hash32 pin symlink"
        );
    }
    println!("cargo:rerun-if-changed={}", path.display());
    let metadata = fs::symlink_metadata(&path).expect("inspect fixed source");
    assert!(
        metadata.is_file() && metadata.len() == extent as u64,
        "manifest hash32 source extent"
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
        assert_eq!(opened.nlink(), 1, "manifest hash32 hardlinked source");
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
    assert_eq!(bytes.len(), extent, "manifest hash32 source length");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        sha,
        "manifest hash32 source identity"
    );
    bytes
}

fn nibble(value: u8) -> u8 {
    match value {
        b'0'..=b'9' => value - b'0',
        b'a'..=b'f' => value - b'a' + 10,
        _ => panic!("noncanonical manifest hash32 archive hex"),
    }
}

fn main() {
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
        let bytes = read_pin(root, name, extent, sha);
        if name == ARCHIVE {
            encoded = Some(bytes);
        }
    }
    let encoded = encoded.expect("archive source is pinned");
    assert_eq!(encoded.len(), ARCHIVE_BYTES * 2 + 1);
    assert_eq!(encoded[ARCHIVE_BYTES * 2], b'\n');
    let archive: Vec<u8> = encoded[..ARCHIVE_BYTES * 2]
        .chunks_exact(2)
        .map(|pair| nibble(pair[0]) << 4 | nibble(pair[1]))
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
