//! Explicit direct AArch64 publication for the existing full Worker clock owner.
use std::{env, ffi::OsStr, fs, io::Write, path::Path, path::PathBuf};

mod binding {
    include!("native/worker_clock_aarch64_binding.rs");
}

const PROFILE: &str = "TRNM_WORKER_CLOCK_PROFILE";
const MANIFEST: &str = "native/worker_clock_aarch64_manifest.json";
const ARCHIVE: &str = "native/worker_clock_aarch64_archive.hex";

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        root.is_absolute() && root.canonicalize().expect("canonical clock root") == root,
        "Worker clock source root is aliased"
    );
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Worker clock source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect clock source")
                .file_type()
                .is_symlink(),
            "Worker clock source path is a symlink"
        );
    }
    path
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn acquire(path: &Path, length: usize) -> Vec<u8> {
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    fn stable(a: &fs::Metadata, b: &fs::Metadata) -> bool {
        a.dev() == b.dev()
            && a.ino() == b.ino()
            && a.len() == b.len()
            && a.nlink() == 1
            && b.nlink() == 1
            && a.mtime() == b.mtime()
            && a.mtime_nsec() == b.mtime_nsec()
            && a.ctime() == b.ctime()
            && a.ctime_nsec() == b.ctime_nsec()
    }
    let named = fs::symlink_metadata(path).expect("inspect Worker clock input");
    assert!(
        named.is_file() && named.nlink() == 1 && named.len() == length as u64,
        "Worker clock input is missing, aliased, or has another extent"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o400000 | 0o4000)
        .open(path)
        .expect("open Worker clock input without following aliases");
    let opened = file.metadata().expect("inspect opened Worker clock input");
    assert!(
        opened.is_file() && stable(&named, &opened),
        "Worker clock input changed while opening"
    );
    let mut raw = Vec::new();
    (&file)
        .take(length as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read Worker clock input");
    let after = file.metadata().expect("inspect clock input after reading");
    let named_after = fs::symlink_metadata(path).expect("inspect clock pathname after reading");
    assert!(
        raw.len() == length && stable(&opened, &after) && stable(&after, &named_after),
        "Worker clock input changed while reading"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker clock requires a Linux aarch64 build host")
}

fn check_sources(root: &Path) {
    use std::os::unix::fs::PermissionsExt;
    for &(name, bytes, mode, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            fs::symlink_metadata(&path)
                .expect("clock source mode")
                .permissions()
                .mode()
                & 0o777,
            mode,
            "clock source mode differs"
        );
        super::bind_bytes(&acquire(&path, bytes), bytes, digest, "Worker clock source");
    }
}

pub struct Prepared {
    root: PathBuf,
    manifest: PathBuf,
    encoded: PathBuf,
    archive: Vec<u8>,
}

fn recheck(prepared: &Prepared) {
    check_sources(&prepared.root);
    super::bind_bytes(
        &acquire(&prepared.manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Worker clock manifest",
    );
    super::bind_bytes(
        &acquire(&prepared.encoded, binding::ARCHIVE_HEX_BYTES),
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "Worker clock archive hex",
    );
}

/// Validate the explicit target and every input before the archive is staged.
pub fn prepare() -> Option<Prepared> {
    println!("cargo::rustc-check-cfg=cfg(worker_clock_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "clock_direct_build.rs",
        "native/worker_clock_aarch64_binding.rs",
        MANIFEST,
        ARCHIVE,
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    let profile = env::var_os(PROFILE)?;
    if let Some(decisions) = env::var_os("TRNM_WORKER_DECISIONS_PROFILE") {
        assert_eq!(
            decisions,
            OsStr::new("aarch64-direct"),
            "direct clock and the original selfhost decisions owner cannot be mixed"
        );
        assert!(
            env::var_os("CARGO_FEATURE_DECISIONS_CANDIDATE").is_some(),
            "direct Worker decisions require the decisions-candidate boundary feature"
        );
    }
    assert!(
        env::var_os("CARGO_FEATURE_CLOCK_CANDIDATE").is_some(),
        "Worker clock profile requires the clock-candidate boundary feature"
    );
    assert_eq!(
        profile,
        OsStr::new("aarch64-direct"),
        "unsupported Worker direct clock profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu"),
        "native Worker clock requires aarch64-unknown-linux-gnu host and target"
    );
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(binding::OBJECT_COUNT, 2);
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "62649f3b05e84ef1309837de52958ca6df8fb923"
    );
    assert!(
        !binding::SOURCES.is_empty()
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0),
        "Worker clock source roster is empty, repeated or unordered"
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory
        .ancestors()
        .nth(3)
        .expect("Chain source root")
        .to_path_buf();
    let manifest = closed_path(&directory, MANIFEST);
    let encoded = closed_path(&directory, ARCHIVE);
    super::bind_bytes(
        &acquire(&manifest, binding::MANIFEST_BYTES),
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "Worker clock manifest",
    );
    check_sources(&root);
    let text = acquire(&encoded, binding::ARCHIVE_HEX_BYTES);
    super::bind_bytes(
        &text,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "Worker clock archive hex",
    );
    let text = std::str::from_utf8(&text).expect("Worker clock archive hex text");
    let compact: String = text.lines().collect();
    let archive = hex::decode(compact).expect("decode Worker clock static archive");
    super::bind_bytes(
        &archive,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "Worker clock archive",
    );
    assert!(
        archive.starts_with(b"!<arch>\n"),
        "Worker clock archive header"
    );
    let prepared = Prepared {
        root,
        manifest,
        encoded,
        archive,
    };
    recheck(&prepared);
    Some(prepared)
}

pub fn configure(prepared: Option<Prepared>) {
    let Some(prepared) = prepared else {
        return;
    };
    recheck(&prepared);
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_clock_aarch64_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    let path = output.join(format!("lib{library}.a"));
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(mut file) => {
            file.write_all(&prepared.archive)
                .expect("stage Worker clock archive");
            file.sync_all().expect("sync Worker clock archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            super::bind_bytes(
                &acquire(&path, binding::ARCHIVE_BYTES),
                binding::ARCHIVE_BYTES,
                binding::ARCHIVE_SHA256,
                "existing Worker clock archive",
            );
        }
        Err(error) => panic!("cannot stage Worker clock archive: {error}"),
    }
    recheck(&prepared);
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=worker_clock=aarch64-direct");
    println!("cargo::rustc-cfg=worker_clock_hia");
}
