//! Real read-only manifest CLI selection. No authentication or publication operation.

use std::{
    fs,
    path::Path,
    process::{Command, Output},
};
use trnm_data_availability::cell::{digest_hex, CellCacheConfigV4, CellContextV1, CellStoreV1};

fn manifest(store: &Path, value: &str, output: &Path, profile: Option<&str>) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_trnm-cell"));
    child
        .arg("manifest")
        .arg("--store")
        .arg(store)
        .arg("--manifest")
        .arg(value)
        .arg("--output")
        .arg(output);
    if let Some(profile) = profile {
        child.args(["--hash32-profile", profile]);
    }
    child.output().unwrap()
}

#[test]
fn manifest_cli_preserves_result_and_refusal_without_auth_selection() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let store_path = root.join("cache.sqlite");
    let config = CellCacheConfigV4 {
        max_database_bytes: 134217728,
        max_logical_bytes: 67108864,
        max_chunk_rows: 4096,
        max_manifest_rows: 256,
    };
    let store = CellStoreV1::open(&store_path, config).unwrap();
    let input = root.join("input");
    fs::write(&input, vec![7; 20_000]).unwrap();
    let result = store
        .pack_file(
            &input,
            CellContextV1 {
                family: "manifest-hash32-cli-v1".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: [5; 32],
            },
            16_384,
        )
        .unwrap();
    let digest = digest_hex(result.id());
    drop(store);
    let rust_path = root.join("rust.tcm");
    let original = manifest(&store_path, &digest, &rust_path, None);
    assert!(
        original.status.success(),
        "{}",
        String::from_utf8_lossy(&original.stderr)
    );
    assert_eq!(fs::read(&rust_path).unwrap(), result.encode());
    let selected_path = root.join("selected.tcm");
    let selected = manifest(
        &store_path,
        &digest,
        &selected_path,
        Some("selfhost-linux-x64-v1"),
    );
    if cfg!(feature = "hia-manifest-hash32-native") {
        assert!(
            selected.status.success(),
            "{}",
            String::from_utf8_lossy(&selected.stderr)
        );
        assert_eq!(fs::read(&selected_path).unwrap(), result.encode());
        assert_eq!(selected.stdout, original.stdout);
        assert_eq!(selected.stderr, original.stderr);
        for invalid in [
            "A".repeat(64),
            "0".repeat(63),
            "g".repeat(64),
            "é".repeat(32),
        ] {
            let absent = root.join("invalid.tcm");
            let rust = manifest(&store_path, &invalid, &absent, None);
            assert!(!rust.status.success() && !absent.exists());
            let native = manifest(
                &store_path,
                &invalid,
                &absent,
                Some("selfhost-linux-x64-v1"),
            );
            assert!(!native.status.success() && !absent.exists());
            assert_eq!(native.stderr, rust.stderr);
            assert_eq!(native.stdout, rust.stdout);
        }
        let duplicate = manifest(
            &store_path,
            &digest,
            &selected_path,
            Some("selfhost-linux-x64-v1"),
        );
        assert!(!duplicate.status.success());
        assert_eq!(fs::read(&selected_path).unwrap(), result.encode());
    } else {
        assert!(!selected.status.success() && !selected_path.exists());
        assert!(String::from_utf8_lossy(&selected.stderr)
            .contains("manifest hash32 native profile unavailable"));
    }
    let unknown = manifest(
        &store_path,
        &digest,
        &root.join("unknown.tcm"),
        Some("unknown"),
    );
    assert!(!unknown.status.success() && !root.join("unknown.tcm").exists());
}
