//! Source-bound explicit native reputation profile. The feature alone keeps Rust.
fn main() {
    market_profile();
    request_status_profile();
}

fn market_profile() {
    println!("cargo:rustc-check-cfg=cfg(market_reputation_hia)");
    println!("cargo:rerun-if-env-changed=TRNM_MARKET_REPUTATION_PROFILE");
    match std::env::var("TRNM_MARKET_REPUTATION_PROFILE") {
        Err(std::env::VarError::NotPresent) => return,
        Ok(value) if value == "selfhost" => {}
        _ => panic!("unqualified market reputation profile"),
    }
    #[cfg(feature = "hia-market-reputation-native")]
    selected::link();
    #[cfg(not(feature = "hia-market-reputation-native"))]
    panic!("market reputation selfhost profile requires feature");
}
#[cfg(feature = "hia-market-reputation-native")]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::{Read, Write},
        path::{Path, PathBuf},
    };
    const COMPILER: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
    const ARCHIVE_BYTES: usize = 2374;
    const ARCHIVE_SHA: &str = "8edf74ed0cc76a6cc455dfe598eb7b3010140c33e1ef5b8aa007829ff4b71718";
    const BASE: &str = "trillionnium/crates/trnm-types/native/";
    const SOURCES: &[&str] = &[
        "hia/components.json",
        "hia/platform/market_reputation_selected_v1/CONTRACT.md",
        "hia/platform/market_reputation_selected_v1/build_static.py",
        "hia/src/types/market_reputation.hepta",
        "hia/tests/test_market_reputation.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "trillionnium/Cargo.lock",
        "trillionnium/crates/trnm-types/Cargo.toml",
        "trillionnium/crates/trnm-types/build.rs",
        "trillionnium/crates/trnm-types/src/lib.rs",
        "trillionnium/crates/trnm-types/src/market_reputation.rs",
        "trillionnium/crates/trnm-types/src/market_reputation_selected.rs",
    ];
    fn read(root: &Path, rel: &str, limit: usize) -> Vec<u8> {
        let mut path = root.to_path_buf();
        for part in rel.split('/') {
            assert!(!part.is_empty() && part != "." && part != "..");
            path.push(part);
            assert!(
                !fs::symlink_metadata(&path)
                    .expect("inspect reputation pin")
                    .file_type()
                    .is_symlink(),
                "aliased reputation pin"
            );
        }
        println!("cargo:rerun-if-changed={}", path.display());
        let before = fs::symlink_metadata(&path).expect("inspect reputation file");
        assert!(
            before.is_file() && before.len() <= limit as u64,
            "reputation pin extent"
        );
        let mut handle = fs::File::open(&path).expect("open reputation pin");
        let opened = handle.metadata().expect("inspect opened reputation pin");
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            assert_eq!(
                (before.dev(), before.ino(), before.len()),
                (opened.dev(), opened.ino(), opened.len())
            );
            assert_eq!(opened.nlink(), 1, "hardlinked reputation pin");
        }
        let mut data = Vec::new();
        (&mut handle)
            .take(limit as u64 + 1)
            .read_to_end(&mut data)
            .expect("read bounded reputation pin");
        let after = fs::symlink_metadata(&path).expect("reinspect reputation pin");
        assert_eq!(data.len() as u64, opened.len());
        assert!(after.is_file() && after.len() == opened.len());
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            assert_eq!(
                (
                    opened.dev(),
                    opened.ino(),
                    opened.mtime(),
                    opened.mtime_nsec(),
                    opened.ctime(),
                    opened.ctime_nsec()
                ),
                (
                    after.dev(),
                    after.ino(),
                    after.mtime(),
                    after.mtime_nsec(),
                    after.ctime(),
                    after.ctime_nsec()
                )
            );
            assert_eq!(after.nlink(), 1);
        }
        data
    }
    fn hash(data: &[u8]) -> String {
        format!("{:x}", Sha256::digest(data))
    }
    fn nibble(c: u8) -> u8 {
        match c {
            b'0'..=b'9' => c - b'0',
            b'a'..=b'f' => c - b'a' + 10,
            _ => panic!("noncanonical reputation archive"),
        }
    }
    pub(super) fn link() {
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "unqualified reputation target"
        );
        let crate_root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("crate root"));
        let root = crate_root.ancestors().nth(3).expect("chain root");
        assert_eq!(root.canonicalize().expect("canonical root"), root);
        let manifest = read(
            root,
            &format!("{BASE}market_reputation_selfhost.manifest"),
            8192,
        );
        let text = std::str::from_utf8(&manifest).expect("manifest utf8");
        assert!(text.ends_with('\n') && !text.contains('\r'));
        let mut lines = text.lines();
        assert_eq!(lines.next(), Some("trnm-market-reputation-selfhost-v1"));
        assert_eq!(lines.next(), Some(&*format!("compiler {COMPILER}")));
        assert_eq!(
            lines.next(),
            Some(&*format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA}"))
        );
        for expected in SOURCES {
            let row = lines
                .next()
                .expect("source roster")
                .split(' ')
                .collect::<Vec<_>>();
            assert_eq!(row.len(), 4);
            assert_eq!(row[0], "source");
            assert_eq!(row[3], *expected);
            let length = row[1].parse::<usize>().expect("source extent");
            assert!(length <= 8 * 1024 * 1024);
            let data = read(root, expected, length);
            assert_eq!(data.len(), length);
            assert_eq!(hash(&data), row[2], "reputation source pin");
        }
        assert!(lines.next().is_none(), "extra reputation source row");
        let encoded = read(
            root,
            &format!("{BASE}market_reputation_selfhost.hex"),
            ARCHIVE_BYTES * 2 + 1,
        );
        assert_eq!(encoded.len(), ARCHIVE_BYTES * 2 + 1);
        assert_eq!(encoded[ARCHIVE_BYTES * 2], b'\n');
        let archive: Vec<u8> = encoded[..ARCHIVE_BYTES * 2]
            .chunks_exact(2)
            .map(|p| nibble(p[0]) << 4 | nibble(p[1]))
            .collect();
        assert_eq!(hash(&archive), ARCHIVE_SHA);
        let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output"));
        let library = out.join("libtrnm_market_reputation_selfhost.a");
        match fs::symlink_metadata(&library) {
            Ok(m) => {
                assert!(m.is_file() && m.len() == ARCHIVE_BYTES as u64);
                assert_eq!(fs::read(&library).expect("read prior archive"), archive);
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
                let mut f = fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&library)
                    .expect("private static archive");
                f.write_all(&archive).expect("write archive");
                f.sync_all().expect("sync archive");
            }
            Err(e) => panic!("archive output: {e}"),
        }
        println!("cargo:rustc-link-search=native={}", out.display());
        println!("cargo:rustc-link-lib=static=trnm_market_reputation_selfhost");
        println!("cargo:rustc-cfg=market_reputation_hia");
    }
}

#[cfg(feature = "hia-request-status-native")]
#[path = "build_request_status.rs"]
mod request_status_selected;

fn request_status_profile() {
    println!("cargo:rustc-check-cfg=cfg(request_status_hia)");
    println!("cargo:rerun-if-env-changed=TRNM_REQUEST_STATUS_PROFILE");
    match std::env::var("TRNM_REQUEST_STATUS_PROFILE") {
        Err(std::env::VarError::NotPresent) => return,
        Ok(value) if value == "selfhost" => {}
        _ => panic!("unqualified request status profile"),
    }
    #[cfg(feature = "hia-request-status-native")]
    request_status_selected::link();
    #[cfg(not(feature = "hia-request-status-native"))]
    panic!("request status selfhost profile requires feature");
}
