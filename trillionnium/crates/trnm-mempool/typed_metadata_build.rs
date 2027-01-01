//! Load the explicit source-bound phased M05 typed-admission candidate.
use std::env;
const PROFILE: &str = "TRNM_MEMPOOL_TYPED_METADATA_PROFILE";

pub(crate) fn configure() {
    println!("cargo:rerun-if-env-changed={PROFILE}");
    println!("cargo:rustc-check-cfg=cfg(mempool_typed_metadata_hia)");
    let profile = env::var_os(PROFILE);
    #[cfg(not(feature = "hia-mempool-typed-metadata-native"))]
    assert!(
        profile.is_none(),
        "{PROFILE} requires hia-mempool-typed-metadata-native"
    );
    #[cfg(feature = "hia-mempool-typed-metadata-native")]
    {
        assert_eq!(
            profile.as_deref(),
            Some(std::ffi::OsStr::new("selfhost")),
            "hia-mempool-typed-metadata-native requires {PROFILE}=selfhost without fallback"
        );
        if !crate::current_source_route_v3::select("typed") {
            selected::configure();
        }
    }
}

#[cfg(feature = "hia-mempool-typed-metadata-native")]
mod selected {
    use sha2::{Digest, Sha256};
    use std::{
        env, fs,
        io::Read,
        os::unix::fs::MetadataExt,
        path::{Path, PathBuf},
    };
    const MANIFEST: &str =
        "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.manifest";
    const ARCHIVE: &str = "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.hex";
    const SOURCES: &[&str] = &[
        "hia/components.json",
        "hia/src/mempool/TYPED_PHASES_V2.md",
        "hia/src/mempool/typed_phases_v2.hepta",
        "hia/tests/native_support.py",
        "hia/tests/rust_mempool_typed_metadata_v1_reference.rs",
        "hia/tests/rust_mempool_typed_phases_v2_reference.rs",
        "hia/tests/test_mempool_typed_metadata_v1.py",
        "hia/tests/test_mempool_typed_phases_v2.py",
        "hia/toolchain.lock.json",
        "hia/tools/toolchain.py",
        "rust-toolchain.toml",
        "trillionnium/Cargo.lock",
        "trillionnium/Cargo.toml",
        "trillionnium/crates/trnm-mempool/Cargo.toml",
        "trillionnium/crates/trnm-mempool/build.rs",
        "trillionnium/crates/trnm-mempool/native/typed_metadata_v2_publish.py",
        "trillionnium/crates/trnm-mempool/src/lib.rs",
        "trillionnium/crates/trnm-mempool/src/typed_admission.rs",
        "trillionnium/crates/trnm-mempool/src/typed_metadata_native.rs",
        "trillionnium/crates/trnm-mempool/typed_metadata_build.rs",
    ];
    fn digest(data: &[u8]) -> String {
        format!("{:x}", Sha256::digest(data))
    }

    type FileIdentity = (u64, u64, u32, u64, u64, i64, i64, i64, i64);

    fn file_identity(metadata: &fs::Metadata) -> FileIdentity {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.mode(),
            metadata.nlink(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        )
    }

    fn read(root: &Path, relative: &str) -> Vec<u8> {
        let path = root.join(relative);
        println!("cargo:rerun-if-changed={}", path.display());
        assert_eq!(
            path.canonicalize().ok().as_deref(),
            Some(path.as_path()),
            "noncanonical typed metadata source {relative}"
        );
        let before = fs::symlink_metadata(&path).expect("typed metadata source metadata");
        assert!(
            before.is_file() && before.nlink() == 1 && before.len() <= 16 << 20,
            "nonregular, multiply linked or oversized typed metadata source {relative}"
        );
        let expected = file_identity(&before);
        let mut file = fs::File::open(&path).expect("open qualified typed metadata pool source");
        assert_eq!(
            file_identity(
                &file
                    .metadata()
                    .expect("opened typed metadata source metadata")
            ),
            expected,
            "typed metadata source changed before read: {relative}"
        );
        let mut raw = Vec::new();
        file.by_ref()
            .take((16 << 20) + 1)
            .read_to_end(&mut raw)
            .expect("read qualified typed metadata pool source");
        assert_eq!(
            raw.len() as u64,
            before.len(),
            "typed metadata source extent changed: {relative}"
        );
        assert_eq!(
            file_identity(
                &file
                    .metadata()
                    .expect("final opened typed metadata source metadata")
            ),
            expected,
            "opened typed metadata source changed during read: {relative}"
        );
        assert_eq!(
            file_identity(
                &fs::symlink_metadata(&path).expect("final typed metadata source metadata")
            ),
            expected,
            "typed metadata source path changed during read: {relative}"
        );
        raw
    }

    fn decode(raw: &[u8]) -> Vec<u8> {
        assert!(
            !raw.is_empty() && raw.len().is_multiple_of(2),
            "typed metadata archive hex geometry"
        );
        raw.chunks_exact(2)
            .map(|pair| {
                let digit = |byte| match byte {
                    b'0'..=b'9' => byte - b'0',
                    b'a'..=b'f' => byte - b'a' + 10,
                    _ => panic!("noncanonical typed metadata archive hex"),
                };
                (digit(pair[0]) << 4) | digit(pair[1])
            })
            .collect()
    }

    pub(super) fn configure() {
        assert_eq!(env::var("HOST").as_deref(), Ok("x86_64-unknown-linux-gnu"));
        assert_eq!(
            env::var("TARGET").as_deref(),
            Ok("x86_64-unknown-linux-gnu")
        );
        assert!(
            SOURCES.windows(2).all(|pair| pair[0] < pair[1]),
            "typed source roster order"
        );
        let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"))
            .join("../../..")
            .canonicalize()
            .expect("repository root");
        let manifest = read(&root, MANIFEST);
        let text = std::str::from_utf8(&manifest).expect("typed metadata manifest UTF-8");
        assert!(
            !text.contains('\r') && text.ends_with('\n'),
            "typed metadata manifest framing"
        );
        let mut rows = text.lines();
        assert_eq!(rows.next(), Some("trnm-mempool-typed-phases-selfhost-v2"));
        assert_eq!(
            rows.next(),
            Some("compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
        );
        let archive = decode(&read(&root, ARCHIVE));
        assert_eq!(
            rows.next(),
            Some(format!("archive {} {}", archive.len(), digest(&archive)).as_str()),
            "typed metadata archive changed"
        );
        for rel in SOURCES {
            let data = read(&root, rel);
            assert_eq!(
                rows.next(),
                Some(format!("source {} {} {}", data.len(), digest(&data), rel).as_str()),
                "typed metadata source binding changed: {rel}"
            );
        }
        assert!(
            rows.next().is_none(),
            "typed metadata manifest roster differs"
        );
        let out = PathBuf::from(env::var_os("OUT_DIR").expect("out dir"));
        fs::write(out.join("libtrnm_mempool_typed_phases_v2.a"), archive)
            .expect("write qualified typed archive");
        println!("cargo:rustc-link-search=native={}", out.display());
        println!("cargo:rustc-link-lib=static=trnm_mempool_typed_phases_v2");
        println!("cargo:rustc-cfg=mempool_typed_metadata_hia");
    }
}
