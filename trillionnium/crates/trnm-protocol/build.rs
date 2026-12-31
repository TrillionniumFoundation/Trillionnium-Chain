//! Native query selection requires both the explicit feature and selfhost profile.
fn main() {
    println!("cargo:rustc-check-cfg=cfg(confirmation_query_hia)");
    println!("cargo:rerun-if-env-changed=TRNM_CONFIRMATION_QUERY_PROFILE");
    match std::env::var("TRNM_CONFIRMATION_QUERY_PROFILE") {
        Err(std::env::VarError::NotPresent) => {
            #[cfg(feature = "hia-confirmation-query-native")]
            panic!("confirmation query native feature requires selfhost profile");
            #[cfg(not(feature = "hia-confirmation-query-native"))]
            return;
        }
        Ok(value) if value == "selfhost" => {}
        _ => panic!("unqualified confirmation query profile"),
    }
    #[cfg(feature = "hia-confirmation-query-native")]
    selected::link();
    #[cfg(not(feature = "hia-confirmation-query-native"))]
    panic!("confirmation query selfhost profile requires feature");
}

#[cfg(feature = "hia-confirmation-query-native")]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::{Read, Write},
        path::{Path, PathBuf},
    };
    const COMPILER: &str = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54";
    const ARCHIVE_BYTES: usize = 7798;
    const ARCHIVE_SHA: &str = "2f085e7ed36c983034f1430c61b92f81e9bf3a4617e39c5ce39fd487df479c06";
    const LIBRARY: &str = "trnm_confirmation_query_hia_2f085e7ed36c9830";
    const BASE: &str = "trillionnium/crates/trnm-protocol/native/";
    const SOURCES: &[&str] = &[
        "config/hia-migration-additions-v2.json",
        "hia/components.json",
        "hia/platform/confirmation_query_v1/CONTRACT.md",
        "hia/platform/confirmation_query_v1/build_static.py",
        "hia/platform/confirmation_query_v1/native_abi_controls.py",
        "hia/platform/confirmation_query_v1/qualify.py",
        "hia/platform/confirmation_query_v1/query.hepta",
        "hia/toolchain.lock.json",
        "hia/tools/check_migration.py",
        "hia/tools/toolchain.py",
        "trillionnium/Cargo.lock",
        "trillionnium/crates/trnm-pon-node/Cargo.toml",
        "trillionnium/crates/trnm-pon-node/src/store.rs",
        "trillionnium/crates/trnm-pon-node/src/store/confirmation_query_tests.rs",
        "trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs",
        "trillionnium/crates/trnm-protocol/Cargo.toml",
        "trillionnium/crates/trnm-protocol/build.rs",
        "trillionnium/crates/trnm-protocol/src/confirmation_query/mod.rs",
        "trillionnium/crates/trnm-protocol/src/confirmation_query/selected.rs",
        "trillionnium/crates/trnm-protocol/src/confirmation_query/tests.rs",
        "trillionnium/crates/trnm-protocol/src/lib.rs",
    ];

    fn read(root: &Path, relative: &str, limit: usize, mode: u32) -> Vec<u8> {
        let mut path = root.to_path_buf();
        for part in relative.split('/') {
            assert!(!part.is_empty() && part != "." && part != "..");
            path.push(part);
            assert!(
                !fs::symlink_metadata(&path)
                    .expect("query pin component")
                    .file_type()
                    .is_symlink(),
                "aliased query source"
            );
        }
        println!("cargo:rerun-if-changed={}", path.display());
        let before = fs::symlink_metadata(&path).expect("query pin metadata");
        assert!(before.is_file() && before.len() <= limit as u64);
        let mut file = fs::File::open(&path).expect("query pin open");
        let opened = file.metadata().expect("query opened metadata");
        #[cfg(unix)]
        {
            use std::os::unix::fs::{MetadataExt, PermissionsExt};
            assert_eq!(
                (before.dev(), before.ino(), before.len()),
                (opened.dev(), opened.ino(), opened.len())
            );
            assert_eq!(opened.nlink(), 1, "hardlinked query source");
            assert_eq!(
                opened.permissions().mode() & 0o7777,
                mode,
                "query source mode"
            );
        }
        let mut raw = Vec::new();
        (&mut file)
            .take(limit as u64 + 1)
            .read_to_end(&mut raw)
            .expect("bounded query source");
        let after = fs::symlink_metadata(&path).expect("query pin after");
        assert!(after.is_file() && after.len() == opened.len() && raw.len() as u64 == opened.len());
        #[cfg(unix)]
        {
            use std::os::unix::fs::{MetadataExt, PermissionsExt};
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
            assert_eq!(after.permissions().mode() & 0o7777, mode);
        }
        raw
    }
    fn hash(raw: &[u8]) -> String {
        format!("{:x}", Sha256::digest(raw))
    }
    fn nibble(value: u8) -> u8 {
        match value {
            b'0'..=b'9' => value - b'0',
            b'a'..=b'f' => value - b'a' + 10,
            _ => panic!("noncanonical query archive"),
        }
    }
    pub(super) fn link() {
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu"),
            "unqualified query target"
        );
        let crate_root =
            PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("query crate root"));
        let root = crate_root.ancestors().nth(3).expect("query chain root");
        assert_eq!(root.canonicalize().expect("canonical query root"), root);
        let manifest = read(
            root,
            &format!("{BASE}confirmation_query_selfhost.manifest"),
            16384,
            0o644,
        );
        let text = std::str::from_utf8(&manifest).expect("query manifest UTF-8");
        assert!(text.ends_with('\n') && !text.contains('\r'));
        let mut lines = text.lines();
        assert_eq!(lines.next(), Some("trnm-confirmation-query-selfhost-v1"));
        assert_eq!(lines.next(), Some(&*format!("compiler {COMPILER}")));
        assert_eq!(
            lines.next(),
            Some(&*format!("archive {ARCHIVE_BYTES} {ARCHIVE_SHA}"))
        );
        for expected in SOURCES {
            let row: Vec<_> = lines.next().expect("query source row").split(' ').collect();
            assert_eq!(row.len(), 5);
            assert_eq!(row[0], "source");
            assert_eq!(row[4], *expected);
            let length = row[1].parse::<usize>().expect("query source length");
            assert!(length <= 8 * 1024 * 1024);
            assert_eq!(row[1], length.to_string());
            let mode = u32::from_str_radix(row[3], 8).expect("query source mode");
            assert!(mode == 0o644 || mode == 0o755);
            assert_eq!(row[3], format!("{mode:04o}"));
            let data = read(root, expected, length, mode);
            assert_eq!(data.len(), length);
            assert_eq!(hash(&data), row[2], "confirmation query source pin");
        }
        assert!(lines.next().is_none(), "extra query source row");
        let encoded = read(
            root,
            &format!("{BASE}confirmation_query_selfhost.hex"),
            ARCHIVE_BYTES * 2 + 1,
            0o644,
        );
        assert_eq!(encoded.len(), ARCHIVE_BYTES * 2 + 1);
        assert_eq!(encoded[ARCHIVE_BYTES * 2], b'\n');
        let archive: Vec<_> = encoded[..ARCHIVE_BYTES * 2]
            .chunks_exact(2)
            .map(|pair| nibble(pair[0]) << 4 | nibble(pair[1]))
            .collect();
        assert_eq!(
            hash(&archive),
            ARCHIVE_SHA,
            "confirmation query archive pin"
        );
        let out = PathBuf::from(env::var_os("OUT_DIR").expect("query Cargo output"));
        assert_eq!(out.canonicalize().expect("canonical query output"), out);
        let library = out.join(format!("lib{LIBRARY}.a"));
        match fs::symlink_metadata(&library) {
            Ok(_) => assert_eq!(
                read(&out, &format!("lib{LIBRARY}.a"), ARCHIVE_BYTES, 0o644),
                archive
            ),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                let mut file = fs::OpenOptions::new()
                    .create_new(true)
                    .write(true)
                    .open(&library)
                    .expect("private query archive");
                file.write_all(&archive).expect("write query archive");
                file.sync_all().expect("sync query archive");
                #[cfg(unix)]
                {
                    use std::os::unix::fs::PermissionsExt;
                    fs::set_permissions(&library, fs::Permissions::from_mode(0o644))
                        .expect("query archive mode");
                }
            }
            Err(error) => panic!("query archive output: {error}"),
        }
        assert_eq!(
            read(&out, &format!("lib{LIBRARY}.a"), ARCHIVE_BYTES, 0o644),
            archive
        );
        println!("cargo:rustc-link-search=native={}", out.display());
        println!("cargo:rustc-link-lib=static={LIBRARY}");
        println!("cargo:rustc-cfg=confirmation_query_hia");
        println!("cargo:metadata=confirmation_query=selfhost");
    }
}
