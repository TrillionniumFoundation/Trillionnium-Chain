use sha2::{Digest, Sha256};
use std::{
    env,
    ffi::OsStr,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

const SOURCE: &str = "../../../hia/src/worker_agent/task_state_advance.hepta";
#[cfg(unix)]
mod ack_append_aarch64_build;
#[path = "ack_append_current_build.rs"]
mod ack_append_build;
mod clock_build;
#[cfg(unix)]
mod clock_direct_build;
mod decisions_build;
#[cfg(unix)]
mod decisions_direct_build;
#[cfg(unix)]
mod ingress_flush_update_aarch64_build;
#[path = "ingress_flush_update_current_build.rs"]
mod ingress_flush_update_build;
#[cfg(unix)]
mod ingress_snapshot_aarch64_build;
mod journal_append_line_break_build;
mod journal_blank_record_build;
mod journal_byte_extent_build;
mod journal_read_framing_build;
mod journal_record_capacity_build;
#[cfg(unix)]
mod log_append_aarch64_build;
#[path = "log_append_current_build.rs"]
mod log_append_build;
mod private_owner_bridge_build;
mod shell_leaf_build;
#[cfg(unix)]
mod shell_leaf_direct_build;
mod shell_program_build;
mod task_lock_aarch64_build;
mod task_lock_aarch64_main_build;
#[path = "task_lock_current_build.rs"]
mod task_lock_build;
const SOURCE_SHA: &str = "c2d98be27ead133f92716cbab7ecb4cc00626e2cc4b3143e5d4423500b38fbd9";
const ARCHIVE: &str = "native/selfhost.hex";
const ARCHIVE_SHA: &str = "35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786";
const ARCHIVE_LEN: usize = 5006;
const PROFILE: &str = "TRNM_WORKER_TASK_STATE_PROFILE";
const DIGEST_PROFILE: &str = "TRNM_WORKER_PAYLOAD_DIGEST_PROFILE";
const DIGEST_SOURCE: &str = "../../../hia/src/worker_agent/execute_payload_digest.hepta";
const DIGEST_CRYPTO: &str = "../../../hia/src/crypto/sha256_stream.hepta";
const DIGEST_HEX: &str = "native/payload_selfhost.hex";
const DIGEST_TOOLCHAIN: &str = "../../../hia/toolchain.lock.json";
// This archive contains the uniquely named import-free, frozen Selfhost object.
const DIGEST_ARCHIVE_SHA: &str = "03fc054853e4330f5aee56405b2b3b8e8be3295d864405b670b3dada213779fa";
const DIGEST_ARCHIVE_LEN: usize = 71792;

fn main() {
    println!("cargo::rustc-check-cfg=cfg(worker_task_state_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-changed=build.rs");
    println!("cargo::rerun-if-changed={SOURCE}");
    println!("cargo::rerun-if-changed={ARCHIVE}");
    println!("cargo::rustc-check-cfg=cfg(worker_payload_digest_hia)");
    println!("cargo::rerun-if-env-changed={DIGEST_PROFILE}");
    for path in [DIGEST_SOURCE, DIGEST_CRYPTO, DIGEST_HEX, DIGEST_TOOLCHAIN] {
        println!("cargo::rerun-if-changed={path}");
    }
    #[cfg(unix)]
    let direct_decisions = decisions_direct_build::prepare();
    #[cfg(unix)]
    let direct_leaf = shell_leaf_direct_build::prepare();
    #[cfg(unix)]
    let direct_decisions_selected = direct_decisions.is_some();
    #[cfg(not(unix))]
    let direct_decisions_selected = false;
    #[cfg(unix)]
    let direct_clock = clock_direct_build::prepare();
    #[cfg(not(unix))]
    assert!(
        env::var_os("TRNM_WORKER_CLOCK_PROFILE").is_none(),
        "direct Worker clock requires native Linux AArch64"
    );
    let clock = if direct_decisions_selected {
        None
    } else {
        clock_build::prepare()
    };
    select_task_state();
    select_payload_digest();
    if !task_lock_aarch64_main_build::configure_if_selected()
        && !task_lock_aarch64_build::configure_if_selected()
    {
        task_lock_build::configure();
    }
    #[cfg(unix)]
    let direct_log = log_append_aarch64_build::configure_if_selected();
    #[cfg(not(unix))]
    let direct_log = false;
    if !direct_log {
        log_append_build::configure();
    }
    #[cfg(unix)]
    let direct_ack = ack_append_aarch64_build::configure_if_selected();
    #[cfg(not(unix))]
    let direct_ack = false;
    if !direct_ack {
        ack_append_build::configure();
    }
    #[cfg(unix)]
    let direct_flush = ingress_flush_update_aarch64_build::configure_if_selected();
    #[cfg(not(unix))]
    let direct_flush = false;
    if !direct_flush {
        ingress_flush_update_build::configure();
    }
    #[cfg(unix)]
    let _ = ingress_snapshot_aarch64_build::configure_if_selected();
    #[cfg(not(unix))]
    assert!(
        env::var_os("TRNM_WORKER_INGRESS_SNAPSHOT_PROFILE").is_none(),
        "native Worker Snapshot requires Linux AArch64"
    );
    private_owner_bridge_build::configure();
    if !direct_decisions_selected {
        decisions_build::configure();
        shell_leaf_build::configure();
    }
    shell_program_build::configure();
    journal_record_capacity_build::configure();
    journal_byte_extent_build::configure();
    journal_append_line_break_build::configure();
    journal_blank_record_build::configure();
    journal_read_framing_build::configure();
    clock_build::configure(clock);
    #[cfg(unix)]
    clock_direct_build::configure(direct_clock);
    #[cfg(unix)]
    decisions_direct_build::configure(direct_decisions);
    #[cfg(unix)]
    shell_leaf_direct_build::configure(direct_leaf);
}

fn select_task_state() {
    let Some(mode) = env::var_os(PROFILE) else {
        // Merely building the crate (including cargo --all-features) does not
        // request native or link an architecture-specific archive.
        return;
    };
    assert_eq!(
        mode,
        OsStr::new("selfhost"),
        "unsupported Worker task-state build profile"
    );
    assert!(
        env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux")
            && env::var("CARGO_CFG_TARGET_ARCH").as_deref() == Ok("x86_64")
            && env::var("CARGO_CFG_TARGET_ENDIAN").as_deref() == Ok("little")
            && env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref() == Ok("64"),
        "native Worker task-state profile requires little-endian Linux x86_64"
    );
    let source = fs::read(SOURCE).expect("read pinned Worker task-state HIA source");
    assert_eq!(
        hex::encode(Sha256::digest(&source)),
        SOURCE_SHA,
        "Worker task-state HIA source identity differs"
    );
    let encoded = fs::read_to_string(ARCHIVE).expect("read pinned Worker task-state archive");
    let compact: String = encoded.lines().collect();
    let bytes = hex::decode(compact).expect("decode pinned Worker task-state archive");
    assert_eq!(bytes.len(), ARCHIVE_LEN, "Worker task-state archive length");
    assert_eq!(
        hex::encode(Sha256::digest(&bytes)),
        ARCHIVE_SHA,
        "Worker task-state static archive identity differs"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    fs::write(out.join("libtrnm_worker_task_state_hia.a"), bytes).expect("write reviewed archive");
    println!("cargo::rustc-link-search=native={}", out.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_task_state_hia");
    println!("cargo::rustc-cfg=worker_task_state_hia");
}

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
fn acquire(path: &Path, capacity: usize) -> Vec<u8> {
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

    const O_NONBLOCK: i32 = 0o4000;
    const O_NOFOLLOW: i32 = 0o400000;
    let named = fs::symlink_metadata(path).expect("read reviewed Worker digest input metadata");
    assert!(
        named.is_file(),
        "Worker digest input must be a regular file"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(O_NOFOLLOW | O_NONBLOCK)
        .open(path)
        .expect("open reviewed Worker digest input");
    let opened = file.metadata().expect("inspect opened Worker digest input");
    assert!(
        opened.is_file()
            && opened.dev() == named.dev()
            && opened.ino() == named.ino()
            && opened.len() == named.len()
            && opened.len() <= capacity as u64,
        "opened Worker digest input exceeds capacity or changed extent"
    );
    let mut raw = Vec::new();
    file.take(capacity as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read reviewed Worker digest bytes");
    assert_eq!(
        raw.len() as u64,
        opened.len(),
        "Worker digest input changed extent"
    );
    raw
}

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("Worker payload digest profile requires a Linux x86_64 build host")
}

fn bind_bytes(raw: &[u8], len: usize, digest: &str, role: &str) {
    assert_eq!(raw.len(), len, "{role} length differs");
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        digest,
        "{role} identity differs"
    );
}

fn select_payload_digest() {
    let Some(profile) = env::var_os(DIGEST_PROFILE) else {
        return;
    };
    assert_eq!(
        profile,
        OsStr::new("selfhost"),
        "unsupported Worker payload digest build profile"
    );
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "native Worker payload digest requires x86_64-unknown-linux-gnu host and target"
    );
    bind_bytes(
        &acquire(Path::new(DIGEST_SOURCE), 3073),
        3073,
        "529a982e04523f334c3c05e28af11738b26a0bec3238cc02f2e6f9f7b4a30a66",
        "Worker payload digest HIA source",
    );
    bind_bytes(
        &acquire(Path::new(DIGEST_CRYPTO), 115632),
        115632,
        "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
        "Worker payload digest SHA stream",
    );
    bind_bytes(
        &acquire(Path::new(DIGEST_TOOLCHAIN), 221),
        221,
        "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
        "Worker payload digest toolchain",
    );
    let encoded = acquire(Path::new(DIGEST_HEX), 200_000);
    let encoded = std::str::from_utf8(&encoded).expect("decode Worker payload digest hex text");
    let compact: String = encoded.lines().collect();
    let bytes = hex::decode(compact).expect("decode Worker payload digest static archive");
    bind_bytes(
        &bytes,
        DIGEST_ARCHIVE_LEN,
        DIGEST_ARCHIVE_SHA,
        "Worker payload digest static archive",
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let path = out.join("libtrnm_worker_payload_digest_hia.a");
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
    {
        Ok(mut output) => {
            output
                .write_all(&bytes)
                .expect("write verified Worker digest archive");
            output
                .sync_all()
                .expect("sync verified Worker digest archive");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            bind_bytes(
                &acquire(&path, DIGEST_ARCHIVE_LEN),
                DIGEST_ARCHIVE_LEN,
                DIGEST_ARCHIVE_SHA,
                "existing Worker payload digest archive",
            );
        }
        Err(error) => panic!("cannot stage verified Worker payload digest archive: {error}"),
    }
    println!("cargo::rustc-link-search=native={}", out.display());
    println!("cargo::rustc-link-lib=static=trnm_worker_payload_digest_hia");
    println!("cargo::rustc-cfg=worker_payload_digest_hia");
}
