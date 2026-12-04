use sha2::{Digest, Sha256};
use std::{env, ffi::OsStr, fs, path::PathBuf};

const SOURCE: &str = "../../../hia/src/worker_agent/task_state_advance.hepta";
const SOURCE_SHA: &str = "c2d98be27ead133f92716cbab7ecb4cc00626e2cc4b3143e5d4423500b38fbd9";
const ARCHIVE: &str = "native/selfhost.hex";
const ARCHIVE_SHA: &str = "35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786";
const ARCHIVE_LEN: usize = 5006;
const PROFILE: &str = "TRNM_WORKER_TASK_STATE_PROFILE";

fn main() {
    println!("cargo::rustc-check-cfg=cfg(worker_task_state_hia)");
    println!("cargo::rerun-if-env-changed={PROFILE}");
    println!("cargo::rerun-if-changed=build.rs");
    println!("cargo::rerun-if-changed={SOURCE}");
    println!("cargo::rerun-if-changed={ARCHIVE}");
    let Some(mode) = env::var_os(PROFILE) else {
        // Merely building the crate (including cargo --all-features) does not
        // request native or link an architecture-specific archive.
        return;
    };
    assert_eq!(
        mode, OsStr::new("selfhost"),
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
