//! Explicit source-bound ARM Ack archive; the original x64 selector remains separate.
use std::{
    env,
    ffi::OsStr,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

mod binding {
    include!("native/ack_append_aarch64_v1/ack_append_binding.rs");
}

const PROFILE: &str = "TRNM_WORKER_ACK_APPEND_PROFILE";
const MANIFEST: &str = "native/ack_append_aarch64_v1/ack_append_source.json";
const ARCHIVE: &str = "native/ack_append_aarch64_v1/ack_append_direct.hex";
const SCRIPT: &str = "native/ack_append_aarch64_v1/ack_append_sections.ld";
const ORIGINAL_SCRIPT: &str = "hia/platform/worker_journal_ack_append_aarch64_v1/owner_sections.ld";

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        root.is_absolute() && root.canonicalize().expect("canonical Ack root") == root,
        "Worker Ack source root is aliased"
    );
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "invalid Worker Ack source path"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect Ack source")
                .file_type()
                .is_symlink(),
            "Worker Ack source path is a symlink"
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
    let named = fs::symlink_metadata(path).expect("inspect Worker Ack input");
    assert!(
        named.is_file() && named.nlink() == 1 && named.len() == length as u64,
        "Worker Ack input is missing, aliased, or has another extent"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o400000 | 0o4000)
        .open(path)
        .expect("open Worker Ack input without following aliases");
    let opened = file.metadata().expect("inspect opened Worker Ack input");
    assert!(
        opened.is_file() && stable(&named, &opened),
        "Worker Ack input changed while opening"
    );
    let mut raw = Vec::new();
    (&file)
        .take(length as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read Worker Ack input");
    let after = file.metadata().expect("inspect Ack input after reading");
    let named_after = fs::symlink_metadata(path).expect("inspect Ack pathname after reading");
    assert!(
        raw.len() == length && stable(&opened, &after) && stable(&after, &named_after),
        "Worker Ack input changed while reading"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("native Worker Ack requires a Linux aarch64 build host")
}

fn check_sources(root: &Path) {
    use std::os::unix::fs::PermissionsExt;
    for &(name, bytes, mode, digest) in binding::SOURCES {
        let path = closed_path(root, name);
        println!("cargo::rerun-if-changed={}", path.display());
        assert_eq!(
            fs::symlink_metadata(&path)
                .expect("Ack source mode")
                .permissions()
                .mode()
                & 0o777,
            mode,
            "Ack source mode differs"
        );
        super::bind_bytes(&acquire(&path, bytes), bytes, digest, "Worker Ack source");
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
                .expect("stage verified ARM Ack artifact");
            output.sync_all().expect("sync verified ARM Ack artifact");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "existing ARM Ack artifact differs"
            );
        }
        Err(error) => panic!("cannot stage verified ARM Ack artifact: {error}"),
    }
    assert_eq!(
        acquire(path, raw.len()),
        raw,
        "complete staged ARM Ack bytes differ"
    );
}

/// Consume only the explicit ARM profile. Other values reach the original selector.
pub fn configure_if_selected() -> bool {
    println!("cargo::rustc-check-cfg=cfg(worker_ack_append_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    for name in [
        "ack_append_aarch64_build.rs",
        "native/ack_append_aarch64_v1/ack_append_binding.rs",
        MANIFEST,
        ARCHIVE,
        SCRIPT,
    ] {
        println!("cargo::rerun-if-changed={name}");
    }
    if env::var_os(PROFILE).as_deref() != Some(OsStr::new("aarch64-direct")) {
        return false;
    }
    assert!(
        env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("aarch64-unknown-linux-gnu")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "native ARM Ack requires a little-endian 64-bit Linux AArch64 host and target"
    );
    assert_eq!(
        binding::SCHEMA,
        "trnm.worker-ack-append-aarch64-static-binding.v1"
    );
    assert_eq!(binding::TARGET, "aarch64-unknown-linux-gnu");
    assert_eq!(binding::PROFILE, "aarch64-direct");
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "62649f3b05e84ef1309837de52958ca6df8fb923"
    );
    assert_eq!(binding::OBJECT_COUNT, 6);
    assert_eq!(binding::ARCHIVE_BYTES, 368_938);
    assert_eq!(
        binding::ARCHIVE_SHA256,
        "7717be7c478820b0e0f443a353f88ad4dd263df85998d410597ea4163e3f8f43"
    );
    assert_eq!(
        binding::EXPORTS,
        &[
            "f0",
            "trnm_worker_journal_append_ack_borrowed_v1",
            "trnm_worker_journal_append_ack_v1",
            "trnm_worker_journal_append_v1",
            "trnm_worker_now_ms_v1",
            "wja_reader_image",
            "wja_reader_state",
            "wjaa_encode_hia",
            "wnow_millis_hia"
        ]
    );
    assert_eq!(
        binding::RUNTIME_IMPORTS,
        &["__errno_location", "abort", "clock_gettime", "memcpy"]
    );
    assert!(
        binding::SOURCES.len() >= 50
            && binding::SOURCES.len() <= 1024
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0)
            && binding::SOURCES
                .iter()
                .all(|(_, bytes, _, _)| *bytes <= 64 * 1024 * 1024),
        "complete ARM Ack source roster is invalid"
    );
    for required in [
        "hia/platform/worker_journal_ack_append_aarch64_v1/static_build.py",
        "hia/platform/worker_journal_ack_append_aarch64_v1/static_binding.py",
        "hia/platform/worker_journal_ack_append_aarch64_v1/adapter_linux_aarch64.S",
        "hia/platform/worker_journal_ack_append_aarch64_v1/emitter.hepta",
        "hia/platform/worker_journal_ack_append_aarch64_v1/append_shared_emitter.hepta",
        "hia/platform/worker_journal_read_aarch64_v1/emitter.hepta",
        "hia/platform/worker_journal_file_aarch64_v1/emitter.hepta",
        "hia/src/worker_agent/journal_ack_record_encode.hepta",
        "hia/src/worker_agent/journal_append_policy.hepta",
        "hia/src/worker_agent/journal_stream_validate.hepta",
        "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/ack_append_aarch64_build.rs",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_ack_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ack_json_error.rs",
        ORIGINAL_SCRIPT,
    ] {
        assert!(
            binding::SOURCES
                .iter()
                .any(|(name, _, _, _)| *name == required),
            "ARM Ack source closure omitted {required}"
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
        "ARM Ack manifest",
    );
    check_sources(root);
    let encoded = acquire(&encoded_path, binding::ARCHIVE_HEX_BYTES);
    super::bind_bytes(
        &encoded,
        binding::ARCHIVE_HEX_BYTES,
        binding::ARCHIVE_HEX_SHA256,
        "ARM Ack archive hex",
    );
    assert!(
        encoded
            .iter()
            .all(|b| *b == b'\n' || b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
        "ARM Ack archive hex is not canonical"
    );
    let text = std::str::from_utf8(&encoded).expect("ARM Ack archive hex UTF-8");
    let archive = hex::decode(text.lines().collect::<String>()).expect("decode ARM Ack archive");
    super::bind_bytes(
        &archive,
        binding::ARCHIVE_BYTES,
        binding::ARCHIVE_SHA256,
        "ARM Ack archive",
    );
    assert!(archive.starts_with(b"!<arch>\n"), "ARM Ack archive header");
    assert_eq!(binding::SCRIPT_PATH,
               "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld");
    let script = acquire(&script_path, binding::SCRIPT_BYTES);
    super::bind_bytes(
        &script,
        binding::SCRIPT_BYTES,
        binding::SCRIPT_SHA256,
        "ARM Ack linker script",
    );
    assert_eq!(
        script,
        acquire(&closed_path(root, ORIGINAL_SCRIPT), binding::SCRIPT_BYTES),
        "ARM Ack source-owned final layout changed"
    );

    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let library = format!(
        "trnm_worker_ack_append_aarch64_{}",
        &binding::ARCHIVE_SHA256[..16]
    );
    let staged_script = output.join(format!(
        "ack_append_aarch64_{}.ld",
        &binding::SCRIPT_SHA256[..16]
    ));
    stage(&output.join(format!("lib{library}.a")), &archive);
    stage(&staged_script, &script);
    check_sources(root);
    assert_eq!(
        acquire(&manifest_path, manifest.len()),
        manifest,
        "ARM Ack manifest changed"
    );
    assert_eq!(
        acquire(&encoded_path, encoded.len()),
        encoded,
        "ARM Ack archive hex changed"
    );
    assert_eq!(
        acquire(&script_path, script.len()),
        script,
        "ARM Ack linker script changed"
    );
    println!("cargo::rustc-link-search=native={}", output.display());
    println!("cargo::rustc-link-lib=static={library}");
    println!("cargo::metadata=worker_ack_append=aarch64-direct");
    println!(
        "cargo::metadata=ack_append_linker_script={}",
        staged_script.display()
    );
    println!("cargo::rustc-cfg=worker_ack_append_hia");
    true
}
