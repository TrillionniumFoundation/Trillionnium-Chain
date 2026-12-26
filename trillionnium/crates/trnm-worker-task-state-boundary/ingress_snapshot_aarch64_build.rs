//! Explicit source-bound ARM Snapshot archive; the original x64 selector remains separate.
use std::{
    env,
    ffi::OsStr,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

mod binding {
    include!("native/ingress_snapshot_aarch64_v1/ingress_snapshot_binding.rs");
}

const PROFILE: &str = "TRNM_WORKER_INGRESS_SNAPSHOT_PROFILE";
const MANIFEST: &str = "native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json";
const ARCHIVE: &str = "native/ingress_snapshot_aarch64_v1/ingress_snapshot_direct.hex";
const SCRIPT: &str = "native/ingress_snapshot_aarch64_v1/ingress_snapshot_sections.ld";
const ORIGINAL_SCRIPT: &str =
    "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/owner_sections.ld";

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        root.is_absolute() && root.canonicalize().expect("canonical Snapshot root") == root,
        "Worker Snapshot source root is aliased"
    );
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Worker Snapshot source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect Snapshot source")
                .file_type()
                .is_symlink(),
            "Worker Snapshot source path is a symlink"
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
    let named = fs::symlink_metadata(path).expect("inspect Worker Snapshot input");
    assert!(
        named.is_file() && named.nlink() == 1 && named.len() == length as u64,
        "Worker Snapshot input is missing, aliased, or has another extent"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o400000 | 0o4000)
        .open(path)
        .expect("open Worker Snapshot input without following aliases");
    let opened = file
        .metadata()
        .expect("inspect opened Worker Snapshot input");
    assert!(
        opened.is_file() && stable(&named, &opened),
        "Worker Snapshot input changed while opening"
    );
    let mut raw = Vec::new();
    (&file)
        .take(length as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read Worker Snapshot input");
    let after = file
        .metadata()
        .expect("inspect Snapshot input after reading");
    let named_after = fs::symlink_metadata(path).expect("inspect Snapshot pathname after reading");
    assert!(
        raw.len() == length && stable(&opened, &after) && stable(&after, &named_after),
        "Worker Snapshot input changed while reading"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker Snapshot requires a Linux aarch64 build host")
}

fn check_sources(root: &Path) {
    use std::os::unix::fs::PermissionsExt;
    for &(name, bytes, mode, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            fs::symlink_metadata(&path)
                .expect("Snapshot source mode")
                .permissions()
                .mode()
                & 0o777,
            mode,
            "Snapshot source mode differs"
        );
        super::bind_bytes(
            &acquire(&path, bytes),
            bytes,
            digest,
            "Worker Snapshot source",
        );
    }
}

fn stage(path: &Path, raw: &[u8]) {
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
    {
        Ok(mut output) => {
            output
                .write_all(raw)
                .expect("stage verified ARM Snapshot artifact");
            output
                .sync_all()
                .expect("sync verified ARM Snapshot artifact");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "existing ARM Snapshot artifact differs"
            );
        }
        Err(error) => panic!("cannot stage verified ARM Snapshot artifact: {error}"),
    }
    assert_eq!(
        acquire(path, raw.len()),
        raw,
        "complete staged ARM Snapshot bytes differ"
    );
}

/// Consume only the explicit ARM profile. Other values reach the original selector.
pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_snapshot_v1_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "ingress_snapshot_aarch64_build.rs",
        "native/ingress_snapshot_aarch64_v1/ingress_snapshot_binding.rs",
        MANIFEST,
        ARCHIVE,
        SCRIPT,
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    let Some(profile) = env::var_os(PROFILE) else {
        return false;
    };
    assert_eq!(
        profile,
        OsStr::new("aarch64-direct"),
        "unsupported Worker Snapshot profile"
    );
    assert!(
        env::var_os("CARGO_FEATURE_INGRESS_SNAPSHOT_CANDIDATE").is_some(),
        "Worker ARM Snapshot requires --features ingress-snapshot-candidate"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "native ARM Snapshot requires a little-endian 64-bit Linux AArch64 host and target"
    );
    assert_eq!(
        binding::SCHEMA,
        "trnm.worker-ingress-snapshot-aarch64-static-binding.v1"
    );
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "62649f3b05e84ef1309837de52958ca6df8fb923"
    );
    assert_eq!(binding::OBJECT_COUNT, 6);
    assert_eq!(binding::ARCHIVE_BYTES, 1_104_736);
    assert_eq!(
        binding::ARCHIVE_SHA256,
        "9f2df35191deadf88534ed50a51665fed21cea612569f341bffeaa5d5ba3d277"
    );
    assert_eq!(
        binding::EXPORTS,
        &[
            "trnm_worker_journal_ingress_snapshot_diagnostic_context_v3",
            "trnm_worker_journal_ingress_snapshot_diagnostic_release_v3",
            "trnm_worker_journal_ingress_snapshot_diagnostic_view_v3",
            "trnm_worker_journal_ingress_snapshot_digest_v3",
            "trnm_worker_journal_ingress_snapshot_metadata_v3",
            "trnm_worker_journal_ingress_snapshot_read_v3",
            "trnm_worker_journal_ingress_snapshot_record_v3",
            "trnm_worker_journal_ingress_snapshot_release_v3",
            "trnm_worker_journal_ingress_snapshot_utf8_context_v3",
            "trnm_worker_journal_ingress_snapshot_utf8_release_v3",
            "trnm_worker_journal_ingress_snapshot_utf8_view_v3",
            "trnm_worker_journal_ingress_snapshot_view_v3",
            "wis3_ack",
            "wis3_capture",
            "wis3_digest",
            "wis3_ingress",
            "wis3_plan",
        ]
    );
    assert_eq!(binding::RUNTIME_IMPORTS, &["abort", "memcpy", "memset"]);
    assert!(
        binding::SOURCES.len() >= 48
            && binding::SOURCES.len() <= 1024
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0)
            && binding::SOURCES
                .iter()
                .all(|(_, bytes, _, _)| *bytes <= 64 * 1024 * 1024),
        "complete ARM Snapshot source roster is invalid"
    );
    for required in [
        "hia/platform/worker_journal_ingress_snapshot_aarch64_cargo_v1/cargo.py",
        "hia/platform/worker_journal_ingress_snapshot_aarch64_cargo_v1/README.md",
        "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/build.py",
        "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/elf_binding.py",
        "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/owner_sections.ld",
        "hia/platform/worker_ingress_consumer_v1/adapter.rs",
        "hia/platform/worker_ingress_consumer_v1/regression_tests.rs",
        "hia/platform/worker_ingress_consumer_v1/contract.py",
        "hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs",
        "hia/platform/worker_journal_ingress_snapshot_v3/utf8_error.rs",
        "hia/platform/worker_journal_ingress_snapshot_v2/serde_error.rs",
        "hia/toolchain.lock.json",
        "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml",
        "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/ingress_snapshot_aarch64_build.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_ingress_snapshot_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/ingress_snapshot_consumer_v1.rs",
    ] {
        assert!(
            binding::SOURCES
                .iter()
                .any(|(name, _, _, _)| *name == required),
            "ARM Snapshot source closure omitted {required}"
        );
    }
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("boundary directory"));
    let root = directory.ancestors().nth(3).expect("Chain root");
    let manifest_path = closed_path(&directory, MANIFEST);
    let encoded_path = closed_path(&directory, ARCHIVE);
    let script_path = closed_path(&directory, SCRIPT);
    let manifest = acquire(&manifest_path, binding::MANIFEST_BYTES);
    super::bind_bytes(
        &manifest,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
        "ARM Snapshot manifest",
    );
    check_sources(root);
    let encoded = acquire(&encoded_path, binding::ARCHIVE_HEX_BYTES);
    super::bind_bytes(
        &encoded,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "ARM Snapshot archive hex",
    );
    assert!(
        encoded
            .iter()
            .all(|b| *b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
        "ARM Snapshot archive hex is not canonical"
    );
    let text = std::str::from_utf8(&encoded).expect("ARM Snapshot archive hex UTF-8");
    let archive =
        hex::decode(text.lines().collect::<String>()).expect("decode ARM Snapshot archive");
    super::bind_bytes(
        &archive,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "ARM Snapshot archive",
    );
    assert!(
        archive.starts_with(b"!<arch>\n"),
        "ARM Snapshot archive header"
    );
    assert_eq!(binding::SCRIPT_PATH,
               "trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_sections.ld");
    let script = acquire(&script_path, binding::SCRIPT_BYTES);
    super::bind_bytes(
        &script,
        binding::SCRIPT_BYTES,
        binding::SCRIPT_SHA256,
        "ARM Snapshot linker script",
    );
    assert_eq!(
        script,
        acquire(&closed_path(root, ORIGINAL_SCRIPT), binding::SCRIPT_BYTES),
        "ARM Snapshot source-owned final layout changed"
    );

    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_ingress_snapshot_aarch64_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    let staged_script = output.join(format!(
        "ingress_snapshot_aarch64_{}.ld",
        &binding::SCRIPT_SHA256[..16]
    ));
    stage(&output.join(format!("lib{library}.a")), &archive);
    stage(&staged_script, &script);
    check_sources(root);
    assert_eq!(
        acquire(&manifest_path, manifest.len()),
        manifest,
        "ARM Snapshot manifest changed"
    );
    assert_eq!(
        acquire(&encoded_path, encoded.len()),
        encoded,
        "ARM Snapshot archive hex changed"
    );
    assert_eq!(
        acquire(&script_path, script.len()),
        script,
        "ARM Snapshot linker script changed"
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=worker_ingress_snapshot=aarch64-direct");
    println!(
        "cargo::metadata=ingress_snapshot_linker_script={}",
        staged_script.display()
    );
    println!("cargo::rustc-cfg=worker_ingress_snapshot_v1_hia");
    true
}
