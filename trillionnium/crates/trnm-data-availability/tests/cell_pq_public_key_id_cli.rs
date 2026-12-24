//! Real public SPKI serialization command. No private signing or TLS selection.
#![cfg(unix)]

use std::{
    fs::{self, OpenOptions},
    io::Write,
    os::unix::fs::{OpenOptionsExt, PermissionsExt},
    path::Path,
    process::{Command, Output},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;

fn seed(path: &Path, bytes: &[u8], mode: u32) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(mode)
        .open(path)
        .unwrap();
    file.write_all(bytes).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(mode)).unwrap();
}

fn public(seed: &Path, output: &Path, profile: Option<&str>) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_trnm-cell"));
    child
        .arg("pq-key-public")
        .arg("--pq-seed-file")
        .arg(seed)
        .arg("--output")
        .arg(output);
    if let Some(profile) = profile {
        child.args(["--key-id-profile", profile]);
    }
    child.output().unwrap()
}

#[test]
fn actual_original_and_selected_public_key_id_command() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    for byte in [0, 1, 7, 42, 255] {
        let input = root.join(format!("test-only-seed-{byte}"));
        let raw = [byte; 32];
        seed(&input, &raw, 0o600);
        let expected = PqNativeSigningKey::public_spki_from_seed(&zeroize::Zeroizing::new(raw));
        let expected_id = ml_dsa_65_key_id_from_spki(&expected).unwrap();
        let original_path = root.join(format!("rust-{byte}.der"));
        let original = public(&input, &original_path, None);
        assert!(original.status.success(), "{:?}", original.stderr);
        assert_eq!(fs::read(&original_path).unwrap(), expected);
        let json: serde_json::Value = serde_json::from_slice(&original.stdout).unwrap();
        assert_eq!(json["schema"], "trnm.cell.pq-key.v2");
        assert_eq!(json["key_id"], hex::encode(expected_id));
        assert_eq!(json["spki_bytes"], 1974);
        let explicit = root.join(format!("explicit-{byte}.der"));
        let rust = public(&input, &explicit, Some("rust-v1"));
        assert!(rust.status.success(), "{:?}", rust.stderr);
        assert_eq!(original.stdout, rust.stdout);
        assert_eq!(original.stderr, rust.stderr);
        assert_eq!(fs::read(&explicit).unwrap(), expected);

        let selected_path = root.join(format!("native-{byte}.der"));
        let selected = public(&input, &selected_path, Some("selfhost-linux-x64-v1"));
        if cfg!(feature = "hia-pq-public-key-id-native") {
            assert!(selected.status.success(), "{:?}", selected.stderr);
            assert_eq!(selected.stdout, original.stdout);
            assert_eq!(selected.stderr, original.stderr);
            assert_eq!(fs::read(&selected_path).unwrap(), expected);
            let duplicate = public(&input, &selected_path, Some("selfhost-linux-x64-v1"));
            assert!(!duplicate.status.success());
            assert_eq!(fs::read(&selected_path).unwrap(), expected);
        } else {
            assert!(!selected.status.success() && !selected_path.exists());
            assert!(String::from_utf8_lossy(&selected.stderr)
                .contains("PQ public key-id native profile unavailable"));
        }
        assert_eq!(fs::read(&input).unwrap(), raw);
    }
}

#[test]
fn profile_preflight_original_seed_refusals_and_command_scope() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    let missing = root.join("absent-seed");
    let output = root.join("not-created");
    let unknown = public(&missing, &output, Some("unknown"));
    assert!(!unknown.status.success() && !output.exists());
    assert!(String::from_utf8_lossy(&unknown.stderr).contains("PQ public key-id profile"));
    let bad_length = root.join("bad-length");
    let bad_mode = root.join("bad-mode");
    seed(&bad_length, &[1; 31], 0o600);
    seed(&bad_mode, &[1; 32], 0o644);
    for input in [&missing, &bad_length, &bad_mode] {
        let original = public(input, &output, None);
        let selected = public(input, &output, Some("selfhost-linux-x64-v1"));
        assert!(!original.status.success() && !selected.status.success() && !output.exists());
        if cfg!(feature = "hia-pq-public-key-id-native") {
            assert_eq!(selected.stdout, original.stdout);
            assert_eq!(selected.stderr, original.stderr);
        } else {
            assert!(String::from_utf8_lossy(&selected.stderr)
                .contains("PQ public key-id native profile unavailable"));
        }
    }
    let misplaced = Command::new(env!("CARGO_BIN_EXE_trnm-cell"))
        .arg("manifest")
        .arg("--store")
        .arg(root.join("absent-db"))
        .arg("--manifest")
        .arg("00".repeat(32))
        .arg("--output")
        .arg(&output)
        .args(["--key-id-profile", "selfhost-linux-x64-v1"])
        .output()
        .unwrap();
    assert!(!misplaced.status.success() && !output.exists());
    assert!(!root.join("absent-db").exists());
}
