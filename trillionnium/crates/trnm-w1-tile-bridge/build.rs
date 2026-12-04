use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::Read,
    path::{Path, PathBuf},
};

const ARCHIVE_SHA: &str = "e573f6221de8d2a5f2ad0859e55093e64d307f08d5caa52e802cd1891fb1a5aa";
const SOURCE_SHA: &str = "214a523972340501fdd6cc5b735486bf6856d48ebd58472203e963e221149fa3";
const COMPILER_LOCK_SHA: &str = "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71";

fn checked_bytes(path: &Path, limit: u64, expected: &str, category: &str) -> Vec<u8> {
    let name = path.to_str().expect("W1_SELFHOST_INPUT_PATH");
    assert!(
        path.is_absolute() && !name.contains(['\r', '\n']),
        "W1_SELFHOST_INPUT_PATH"
    );
    println!("cargo:rerun-if-changed={name}");
    assert!(
        fs::symlink_metadata(path)
            .expect("W1_SELFHOST_INPUT_ACCESS")
            .is_file(),
        "W1_SELFHOST_INPUT_PATH"
    );
    let stream = fs::File::open(path).expect("W1_SELFHOST_INPUT_ACCESS");
    assert!(
        stream
            .metadata()
            .expect("W1_SELFHOST_INPUT_ACCESS")
            .is_file(),
        "W1_SELFHOST_INPUT_PATH"
    );
    let mut bytes = Vec::new();
    stream
        .take(limit + 1)
        .read_to_end(&mut bytes)
        .expect("W1_SELFHOST_INPUT_READ");
    assert!(
        bytes.len() as u64 <= limit && format!("{:x}", Sha256::digest(&bytes)) == expected,
        "{category}"
    );
    bytes
}

fn main() {
    const PROFILE: &str = "TRNM_W1_LINK_PROFILE";
    const BUNDLE: &str = "TRNM_W1_SELFHOST_BUNDLE";
    println!("cargo:rustc-check-cfg=cfg(trnm_w1_selfhost_linked)");
    println!("cargo:rerun-if-env-changed={PROFILE}");
    let Some(profile) = env::var_os(PROFILE) else {
        // Cargo features alone provide only the safe API, not native linkage.
        return;
    };
    assert_eq!(
        profile, "selfhost-linux-x64-v1",
        "W1_SELFHOST_PROFILE_UNREVIEWED"
    );
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("x86_64-unknown-linux-gnu"),
        "W1_SELFHOST_TARGET_UNQUALIFIED"
    );
    println!("cargo:rerun-if-env-changed={BUNDLE}");
    let bundle = PathBuf::from(env::var_os(BUNDLE).expect("W1_SELFHOST_BUNDLE_REQUIRED"));
    assert!(
        bundle.is_absolute()
            && bundle.canonicalize().ok().as_ref() == Some(&bundle)
            && bundle.is_dir(),
        "W1_SELFHOST_BUNDLE_PATH"
    );
    checked_bytes(
        &bundle.join("transcript_tile.hepta"),
        65536,
        SOURCE_SHA,
        "W1_SELFHOST_SOURCE_IDENTITY",
    );
    checked_bytes(
        &bundle.join("toolchain.lock.json"),
        4096,
        COMPILER_LOCK_SHA,
        "W1_SELFHOST_COMPILER_PROFILE_IDENTITY",
    );
    let captured = checked_bytes(
        &bundle.join("libw1_selfhost.a"),
        8192,
        ARCHIVE_SHA,
        "W1_SELFHOST_ARCHIVE_IDENTITY",
    );
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("OUT_DIR"));
    fs::write(output.join("libtrnm_w1_selfhost_v1.a"), captured)
        .expect("W1_SELFHOST_ARCHIVE_STAGE");
    println!("cargo:rustc-link-search=native={}", output.display());
    println!("cargo:rustc-link-lib=static=trnm_w1_selfhost_v1");
    println!("cargo:rustc-cfg=trnm_w1_selfhost_linked");
}
