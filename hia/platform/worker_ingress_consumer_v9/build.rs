//! Explicit selection of private, ingress, CAS, flush, task-lock, Ack-v2, Log-v2 and Ack lookup-v2 owners.
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeSet,
    env, fs,
    io::Write,
    path::{Path, PathBuf},
};

const PROFILE: &str = "TRNM_WORKER_COMPOSED_NATIVE_PROFILE";
const BASE: &str = "trillionnium/crates/trnm-worker-agent/composed_native_v9/";
const MAX_BYTES: usize = 64 * 1024 * 1024;
const ROLES: [&str; 9] = [
    "private",
    "ingress",
    "replace",
    "flush",
    "task_lock",
    "ack",
    "log",
    "ack_lookup",
    "persisted",
];
const LOOKUP_MEMBERS: [&str; 7] = [
    "ack.o",
    "contains.o",
    "ingress.o",
    "lookup.o",
    "plan.o",
    "set.o",
    "typed.o",
];
const LOOKUP_GLOBALS: [&str; 19] = [
    "trnm_worker_journal_ack_lookup_contains_v2",
    "trnm_worker_journal_ack_lookup_diagnostic_context_v2",
    "trnm_worker_journal_ack_lookup_diagnostic_release_v2",
    "trnm_worker_journal_ack_lookup_diagnostic_view_v2",
    "trnm_worker_journal_ack_lookup_is_task_acked_v2",
    "trnm_worker_journal_ack_lookup_load_v2",
    "trnm_worker_journal_ack_lookup_release_v2",
    "trnm_worker_journal_ack_lookup_view_v2",
    "wjals2_contains_hia",
    "wjals2_set_hia",
    "wjlk2_ack",
    "wjlk2_ingress",
    "wjlk2_plan",
    "wjlk2_typed_read_ack_v2",
    "wjlk2_typed_read_ingress_v2",
    "wjlk2_typed_read_record_v2",
    "wjlk2_typed_read_release_v2",
    "wjlk2_typed_read_snapshot_v2",
    "wjlk2_typed_read_view_v2",
];
const PERSISTED_MEMBERS: [&str; 2] = ["measure.o", "select.o"];
const PERSISTED_GLOBALS: [&str; 2] = [
    "trnm_worker_persisted_ack_measure_hia_v2",
    "trnm_worker_persisted_ack_select_hia_v2",
];
const PROFILE_WATCH: [&str; 10] = [
    "TRNM_WORKER_COMPOSED_NATIVE_PROFILE",
    "TRNM_WORKER_PRIVATE_SUBMISSION_PROFILE",
    "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE",
    "TRNM_WORKER_TASK_STATE_PROFILE",
    "TRNM_WORKER_PAYLOAD_DIGEST_PROFILE",
    "TRNM_WORKER_TASK_LOCK_PROFILE",
    "TRNM_WORKER_ACK_APPEND_PROFILE",
    "TRNM_WORKER_ACK_LOOKUP_PROFILE",
    "TRNM_WORKER_LOG_APPEND_PROFILE",
    "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE",
];
// These are the actual original bytes. The selected checkout instead binds
// their explicit transformed bytes through CANDIDATE_SOURCES below. The
// producer and final qualification verify the complete inverse independently.
const ORIGINALS: [(&str, usize, &str); 7] = [
    (
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        913,
        "59117dcaff39ed550f163603337efee31609af7d9cf17dc0f50b6401a70592a4",
    ),
    (
        "trillionnium/crates/trnm-worker-agent/build.rs",
        8444,
        "75c9282cdff3712a68a62eaa9414e9b7ee25499a9e7cf5553c45644cac535a40",
    ),
    (
        "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs",
        8679,
        "843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08",
    ),
    (
        "trillionnium/crates/trnm-worker-agent/src/flush_submission.rs",
        25973,
        "e1b9368369be4db59dc688bcc56f6af6bf4db78550aaf810d2725bfbe51c005c",
    ),
    (
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        70819,
        "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d",
    ),
    (
        "trillionnium/crates/trnm-worker-agent/src/native_ingress_flush_update.rs",
        19716,
        "45c2545e3a07cc72351e515f3735b047ba84bc5fc9f867de0f2399c3576ce03f",
    ),
    (
        "trillionnium/crates/trnm-worker-agent/src/native_task_lock.rs",
        9329,
        "aba202847c76a46212124c2a98a29d00e3deb6518a7a2b2453764b7382829938",
    ),
];

mod binding {
    // The complete generated binding is independently covered by the actual
    // candidate Git/source qualification; it does not claim a self-hash.
    include!("composed_native_v9/binding.rs");
}

#[cfg(target_os = "linux")]
fn acquire(path: &Path, maximum: usize) -> Vec<u8> {
    use std::io::Read;
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let named = fs::symlink_metadata(path).expect("inspect composed native input");
    assert!(
        named.is_file(),
        "composed native input is not a regular file"
    );
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0o4000 | 0o400000)
        .open(path)
        .expect("open composed native input");
    let held = file.metadata().expect("inspect composed held input");
    assert!(
        held.is_file()
            && held.nlink() == 1
            && held.dev() == named.dev()
            && held.ino() == named.ino()
            && held.len() == named.len()
            && held.len() <= maximum as u64,
        "composed native input changed, is aliased or oversized"
    );
    let mut raw = Vec::new();
    file.take(maximum as u64 + 1)
        .read_to_end(&mut raw)
        .expect("read composed native input");
    assert_eq!(
        raw.len() as u64,
        held.len(),
        "composed input extent changed"
    );
    raw
}

#[cfg(not(target_os = "linux"))]
fn acquire(_: &Path, _: usize) -> Vec<u8> {
    panic!("composed native selected build requires a Linux host")
}

fn closed_path(root: &Path, name: &str) -> PathBuf {
    assert!(
        !name.is_empty()
            && !name.starts_with('/')
            && !name.contains(['\\', '\n', '\r', '\0'])
            && name.split('/').all(|part| !matches!(part, "" | "." | "..")),
        "composed native source path is not canonical"
    );
    let mut path = root.to_path_buf();
    for part in name.split('/') {
        path.push(part);
        assert!(
            !fs::symlink_metadata(&path)
                .expect("inspect composed native source path")
                .file_type()
                .is_symlink(),
            "composed native source path is linked"
        );
    }
    path
}

fn bind(raw: &[u8], bytes: usize, digest: &str) {
    assert!(
        bytes <= MAX_BYTES
            && digest.len() == 64
            && digest
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)),
        "invalid composed native identity"
    );
    assert_eq!(raw.len(), bytes, "composed native input length differs");
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        digest,
        "composed native input identity differs"
    );
}

fn stage(path: &Path, raw: &[u8]) {
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
    {
        Ok(mut file) => {
            file.write_all(raw)
                .expect("write composed native link input");
            file.sync_all().expect("sync composed native link input");
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            assert_eq!(
                acquire(path, raw.len()),
                raw,
                "composed native staged input differs"
            );
        }
        Err(error) => panic!("cannot stage composed native input: {error}"),
    }
}

fn bound_file(root: &Path, name: &str, bytes: usize, digest: &str) -> Vec<u8> {
    let path = closed_path(root, name);
    println!("cargo::rerun-if-changed={}", path.display());
    let raw = acquire(&path, bytes);
    bind(&raw, bytes, digest);
    raw
}

fn bind_sources(root: &Path) {
    let candidate = binding::CANDIDATE_SOURCES;
    assert!(
        candidate.len() == 23 && candidate.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "composed candidate source roster differs"
    );
    for required in [
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/composed_native_v9_build.rs",
        "trillionnium/crates/trnm-worker-agent/private_submission_v6_build.rs",
        "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs",
        "trillionnium/crates/trnm-worker-agent/src/ingress_replace_consumer_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/ingress_snapshot_consumer_v1.rs",
        "trillionnium/crates/trnm-worker-agent/src/worker_journal_cas_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ingress_flush_update.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_task_lock.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_native_v6/custody.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_submission_consumer_tests.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_submission_dispatch.rs",
        "trillionnium/crates/trnm-worker-agent/src/private_submission_v6.rs",
        "trillionnium/crates/trnm-worker-agent/src/flush_submission.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ack_append_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_log_append_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/ack_append_composed_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ack_lookup_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/ack_lookup_original_v8.rs",
        "trillionnium/crates/trnm-worker-agent/src/ack_lookup_composed_v2.rs",
        "trillionnium/crates/trnm-worker-agent/src/ack_records_values_v9.rs",
    ] {
        assert!(
            candidate.iter().any(|(name, _, _)| *name == required),
            "composed candidate omitted {required}"
        );
    }
    assert!(
        (435..=8192).contains(&binding::SOURCES.len())
            && binding::SOURCES
                .windows(2)
                .all(|pair| pair[0].0 < pair[1].0),
        "composed reference source roster differs"
    );
    for expected in ORIGINALS {
        assert!(
            binding::SOURCES.contains(&expected),
            "composed package lost the actual original source identity"
        );
    }
    for required in [
        "hia/platform/worker_ingress_consumer_v9/transform.py",
        "hia/platform/worker_ingress_consumer_v9/build.rs",
        "hia/platform/worker_ingress_consumer_v9/package.py",
        "hia/platform/worker_ingress_consumer_v9/native.py",
        "hia/platform/worker_ingress_consumer_v9/contract.py",
        "hia/platform/worker_ingress_consumer_v9/worker.py",
        "hia/platform/worker_ingress_consumer_v9/qualify.py",
        "hia/platform/worker_ingress_consumer_v9/README.md",
        "hia/platform/worker_ingress_consumer_v9/rust_boundary.rs",
        "hia/platform/worker_ingress_consumer_v9/worker_adapter.rs",
        "hia/platform/worker_ingress_consumer_v9/records_extension.rs",
        "hia/src/worker_agent/persisted_ack_normalize_v2.hepta",
        "hia/src/worker_agent/persisted_ack_measure_v2.hepta",
        "hia/src/worker_agent/persisted_ack_select_v2.hepta",
        "hia/tools/generate_worker_persisted_ack_values_v2.py",
        "hia/tests/test_worker_persisted_ack_values_v2.py",
        "hia/platform/worker_persisted_ack_values_v2/build.py",
        "hia/platform/worker_persisted_ack_values_v2/README.md",
        "hia/platform/worker_ingress_consumer_v8/transform.py",
        "hia/platform/worker_ingress_consumer_v8/build.rs",
        "hia/platform/worker_ingress_consumer_v8/package.py",
        "hia/platform/worker_ingress_consumer_v8/native.py",
        "hia/platform/worker_ingress_consumer_v2/adapter.rs",
        "hia/platform/worker_ingress_consumer_v2/regression_tests.rs",
        "hia/platform/worker_ingress_consumer_v8/contract.py",
        "hia/platform/worker_ingress_consumer_v8/worker.py",
        "hia/platform/worker_ingress_consumer_v8/qualify.py",
        "hia/platform/worker_ingress_consumer_v8/README.md",
        "hia/platform/worker_ingress_consumer_v6/transform.py",
        "hia/platform/worker_ingress_consumer_v6/build.rs",
        "hia/platform/worker_ingress_consumer_v6/package.py",
        "hia/platform/worker_ingress_consumer_v6/native.py",
        "hia/platform/worker_ingress_consumer_v6/contract.py",
        "hia/platform/worker_ingress_consumer_v6/worker.py",
        "hia/platform/worker_ingress_consumer_v6/qualify.py",
        "hia/platform/worker_ingress_consumer_v6/README.md",
        "hia/platform/worker_journal_ack_records_v1/rust_boundary.rs",
        "hia/platform/worker_journal_ack_records_v1/worker_adapter.rs",
        "hia/platform/worker_journal_ack_lookup_v2/rust_boundary.rs",
        "hia/platform/worker_journal_ack_lookup_v2/worker_adapter.rs",
        "hia/platform/worker_journal_ack_lookup_static_v2/build.py",
        "hia/platform/worker_ingress_consumer_v5/transform.py",
        "hia/platform/worker_ingress_consumer_v5/build.rs",
        "hia/platform/worker_ingress_consumer_v5/package.py",
        "hia/platform/worker_ingress_consumer_v5/native.py",
        "hia/platform/worker_ingress_consumer_v5/contract.py",
        "hia/platform/worker_ingress_consumer_v5/worker.py",
        "hia/platform/worker_ingress_consumer_v5/qualify.py",
        "hia/platform/worker_ingress_consumer_v5/README.md",
        "hia/platform/worker_ingress_consumer_v4/transform.py",
        "hia/platform/worker_ingress_consumer_v4/build.rs",
        "hia/platform/worker_ingress_consumer_v4/package.py",
        "hia/platform/worker_ingress_consumer_v4/native.py",
        "hia/platform/worker_ingress_consumer_v4/contract.py",
        "hia/platform/worker_ingress_consumer_v4/worker.py",
        "hia/platform/worker_ingress_consumer_v4/qualify.py",
        "hia/platform/worker_ingress_consumer_v4/README.md",
        "hia/platform/worker_journal_ack_append_v2/rust_boundary.rs",
        "hia/platform/worker_journal_ack_append_v2/worker_adapter.rs",
        "hia/platform/worker_journal_log_append_v2/rust_boundary.rs",
        "hia/platform/worker_journal_log_append_v2/worker_adapter.rs",
        "hia/platform/worker_journal_log_append_static_v2/build.py",
        "trillionnium/crates/trnm-worker-agent/src/native_log_append.rs",
        "hia/platform/worker_ingress_consumer_v3/transform.py",
        "hia/platform/worker_ingress_consumer_v3/build.rs",
        "hia/platform/worker_ingress_consumer_v3/package.py",
        "hia/platform/worker_ingress_consumer_v3/native.py",
        "hia/platform/worker_ingress_consumer_v3/contract.py",
        "hia/platform/worker_ingress_consumer_v3/worker.py",
        "hia/platform/worker_ingress_consumer_v3/qualify.py",
        "hia/platform/worker_ingress_consumer_v3/README.md",
        "hia/platform/worker_task_lock_static_v2/build.py",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/task_lock.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_task_lock.rs",
        "hia/platform/worker_ingress_consumer_v2/transform.py",
        "hia/platform/worker_ingress_consumer_v2/build.rs",
        "hia/platform/worker_ingress_consumer_v2/package.py",
        "hia/platform/worker_ingress_consumer_v2/native.py",
        "hia/platform/worker_ingress_consumer_v2/contract.py",
        "hia/platform/worker_ingress_consumer_v2/worker.py",
        "hia/platform/worker_ingress_consumer_v2/qualify.py",
        "hia/platform/worker_ingress_consumer_v2/README.md",
        "hia/platform/worker_ingress_flush_update_static_v1/build.py",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/ingress_flush_update.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ingress_flush_update.rs",
        "hia/platform/worker_journal_replace_v2/rust_boundary.rs",
        "hia/platform/worker_journal_replace_v2/build.py",
        "hia/platform/worker_journal_replace_static_v2/build.py",
        "hia/platform/worker_ingress_consumer_v1/transform.py",
        "hia/platform/worker_ingress_consumer_v1/build.rs",
        "hia/platform/worker_ingress_consumer_v1/package.py",
        "hia/platform/worker_ingress_consumer_v1/native.py",
        "hia/platform/worker_ingress_consumer_v1/adapter.rs",
        "hia/platform/worker_ingress_consumer_v1/regression_tests.rs",
        "hia/platform/worker_journal_ingress_snapshot_static_v1/build.py",
        "hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs",
        "hia/platform/worker_journal_ingress_snapshot_v3/utf8_error.rs",
        "hia/platform/worker_journal_ingress_snapshot_v2/serde_error.rs",
        "hia/platform/worker_private_consumer_v3/transform.py",
        "hia/platform/worker_private_submission_facade_v6/entry.rs",
        "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
        "trillionnium/Cargo.lock",
    ] {
        assert!(
            binding::SOURCES
                .iter()
                .any(|(name, _, _)| *name == required),
            "composed reference roster omitted {required}"
        );
    }
    let mut overwritten = 0;
    for &(name, bytes, digest) in binding::SOURCES {
        if candidate.iter().any(|(effective, _, _)| *effective == name) {
            assert!(
                ORIGINALS.contains(&(name, bytes, digest)),
                "composed reference/candidate overlap is not an original path"
            );
            overwritten += 1;
            continue;
        }
        let _ = bound_file(root, name, bytes, digest);
    }
    assert_eq!(
        overwritten,
        ORIGINALS.len(),
        "composed original overlap differs"
    );
    for &(name, bytes, digest) in candidate {
        let _ = bound_file(root, name, bytes, digest);
    }
}

fn artifacts(root: &Path) -> Vec<(String, Vec<u8>, Vec<u8>)> {
    assert_eq!(
        binding::ARCHIVES.len(),
        ROLES.len(),
        "composed archive roster differs"
    );
    assert_eq!(
        binding::SCRIPTS.len(),
        ROLES.len(),
        "composed script roster differs"
    );
    ROLES
        .iter()
        .enumerate()
        .map(|(index, role)| {
            let (archive_role, name, encoded_bytes, encoded_digest, bytes, digest) =
                binding::ARCHIVES[index];
            assert_eq!(archive_role, *role, "composed archive role differs");
            assert_eq!(name, format!("{role}.hex"), "composed hex path differs");
            let encoded = bound_file(
                root,
                &(BASE.to_owned() + name),
                encoded_bytes,
                encoded_digest,
            );
            let encoded = std::str::from_utf8(&encoded).expect("composed archive hex is not UTF-8");
            let raw = hex::decode(encoded.lines().collect::<String>())
                .expect("decode composed native archive");
            bind(&raw, bytes, digest);
            assert!(
                raw.starts_with(b"!<arch>\n"),
                "composed archive header differs"
            );
            let (script_role, script_name, script_bytes, script_digest) = binding::SCRIPTS[index];
            assert_eq!(script_role, *role, "composed script role differs");
            assert_eq!(
                script_name,
                format!("{role}.ld"),
                "composed script path differs"
            );
            let script = bound_file(
                root,
                &(BASE.to_owned() + script_name),
                script_bytes,
                script_digest,
            );
            (
                format!("trnm_worker_composed_{role}_{}", &digest[..16]),
                raw,
                script,
            )
        })
        .collect()
}

fn bind_native_rosters() {
    assert_eq!(
        binding::NATIVE_MEMBERS.len(),
        ROLES.len(),
        "native member roles differ"
    );
    assert_eq!(
        binding::COMPONENT_GLOBALS.len(),
        ROLES.len(),
        "native global roles differ"
    );
    let mut object_count = 0_usize;
    let mut globals = BTreeSet::new();
    for (index, role) in ROLES.iter().enumerate() {
        let (member_role, members) = binding::NATIVE_MEMBERS[index];
        let (global_role, component_globals) = binding::COMPONENT_GLOBALS[index];
        assert_eq!(member_role, *role, "native member role differs");
        assert_eq!(global_role, *role, "native global role differs");
        assert!(
            !members.is_empty() && members.windows(2).all(|pair| pair[0] < pair[1]),
            "native complete member roster differs"
        );
        assert!(
            !component_globals.is_empty()
                && component_globals.windows(2).all(|pair| pair[0] < pair[1]),
            "native complete component global roster differs"
        );
        for member in members {
            assert!(
                member.ends_with(".o")
                    && *member != ".o"
                    && member.bytes().all(|byte| {
                        byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-' | b'.')
                    }),
                "native member name is not canonical"
            );
        }
        match *role {
            "private" => {
                assert_eq!(members.len(), 19, "frozen private member count differs");
                assert_eq!(
                    component_globals.len(),
                    43,
                    "frozen private global count differs"
                );
            }
            "ingress" => {
                assert_eq!(members.len(), 6, "retained ingress member count differs");
                assert_eq!(
                    component_globals.len(),
                    17,
                    "retained ingress global count differs"
                );
            }
            "replace" => {}
            "flush" => {
                assert_eq!(members.len(), 1, "flush member count differs");
                assert_eq!(
                    component_globals,
                    ["trnm_worker_ingress_flush_update_hia_v1"],
                    "flush global differs"
                );
            }
            "task_lock" => {
                assert_eq!(members.len(), 2, "task-lock member count differs");
                assert_eq!(
                    component_globals,
                    [
                        "trnm_worker_task_lock_acquire_v1",
                        "trnm_worker_task_lock_release_v1",
                        "trnm_worker_task_lock_snapshot_v1",
                        "wtl_path_hia",
                    ],
                    "task-lock global roster differs"
                );
            }
            "ack" => {
                assert_eq!(members.len(), 6, "complete Ack-v2 member count differs");
                assert_eq!(
                    component_globals,
                    [
                        "trnm_worker_journal_append_ack_borrowed_v2",
                        "trnm_worker_journal_append_ack_v2",
                        "trnm_worker_journal_append_diagnostic_context_v2",
                        "trnm_worker_journal_append_diagnostic_release_v2",
                        "trnm_worker_journal_append_diagnostic_view_v2",
                        "trnm_worker_journal_append_v2",
                        "wja2_policy_hia",
                        "wja2_reader_image",
                        "wja2_reader_state",
                        "wjaa2_encode_hia",
                        "wjaa2_millis_hia",
                        "wjaa2_now_ms"
                    ],
                    "complete Ack-v2 global roster differs"
                );
            }
            "log" => {
                assert_eq!(members.len(), 2, "complete Log-v2 member count differs");
                assert_eq!(
                    component_globals,
                    [
                        "trnm_worker_journal_append_log_borrowed_v2",
                        "trnm_worker_journal_log_append_event_v2",
                        "trnm_worker_journal_log_append_progress_v2",
                        "wjla2_encode_hia",
                    ],
                    "complete Log-v2 global roster differs"
                );
            }
            "ack_lookup" => {
                assert_eq!(
                    members, LOOKUP_MEMBERS,
                    "complete Ack lookup-v2 members differ"
                );
                assert_eq!(
                    component_globals, LOOKUP_GLOBALS,
                    "complete Ack lookup-v2 globals differ"
                );
            }
            "persisted" => {
                assert_eq!(members, PERSISTED_MEMBERS, "persisted-Ack members differ");
                assert_eq!(
                    component_globals, PERSISTED_GLOBALS,
                    "persisted-Ack globals differ"
                );
            }
            _ => unreachable!("native component role was already admitted"),
        }
        object_count = object_count
            .checked_add(members.len())
            .expect("native member count overflow");
        for symbol in component_globals {
            assert!(
                !symbol.is_empty()
                    && symbol
                        .bytes()
                        .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_'),
                "composed native global name is invalid"
            );
            assert!(globals.insert(*symbol), "native component globals collide");
        }
    }
    assert_eq!(
        object_count,
        binding::NATIVE_OBJECT_COUNT,
        "actual native member total differs"
    );
    assert_eq!(
        object_count,
        42 + LOOKUP_MEMBERS.len(),
        "nine-role member total differs"
    );
    let complete: Vec<_> = globals.into_iter().collect();
    assert_eq!(
        complete.len(),
        97 + LOOKUP_GLOBALS.len(),
        "nine-role global total differs"
    );
    assert_eq!(
        complete.as_slice(),
        binding::NATIVE_GLOBALS,
        "native complete global union differs"
    );
    assert_eq!(
        complete.len(),
        60 + binding::COMPONENT_GLOBALS[2].1.len()
            + binding::COMPONENT_GLOBALS[3].1.len()
            + binding::COMPONENT_GLOBALS[4].1.len()
            + binding::COMPONENT_GLOBALS[5].1.len()
            + binding::COMPONENT_GLOBALS[6].1.len()
            + binding::COMPONENT_GLOBALS[7].1.len()
            + binding::COMPONENT_GLOBALS[8].1.len(),
        "replacement global extension differs"
    );
}

pub fn configure() {
    println!("cargo::rustc-check-cfg=cfg(worker_private_submission_v6_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_snapshot_v1_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_replace_v2_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_ingress_flush_update_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_task_lock_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_ack_append_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_log_append_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_ack_lookup_v2_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_ack_records_v1_hia)");
    println!("cargo::rustc-check-cfg=cfg(worker_persisted_ack_values_v2_hia)");
    for profile in PROFILE_WATCH {
        println!("cargo::rerun-if-env-changed={profile}");
    }
    println!("cargo::rerun-if-changed=composed_native_v9_build.rs");
    for artifact in [
        "manifest.json",
        "binding.rs",
        "private.hex",
        "private.ld",
        "ingress.hex",
        "ingress.ld",
        "replace.hex",
        "replace.ld",
        "flush.hex",
        "flush.ld",
        "task_lock.hex",
        "task_lock.ld",
        "ack.hex",
        "ack.ld",
        "log.hex",
        "log.ld",
        "ack_lookup.hex",
        "ack_lookup.ld",
        "persisted.hex",
        "persisted.ld",
    ] {
        println!("cargo::rerun-if-changed=composed_native_v9/{artifact}");
    }
    let Some(mode) = env::var_os(PROFILE) else {
        return;
    };
    assert_eq!(
        mode,
        std::ffi::OsStr::new(
            "private-v6-ingress-v3-replace-v2-flush-v1-lock-v1-ack-v2-log-v2-ack-lookup-v2-records-v1-persisted-values-v2"
        ),
        "unsupported composed native profile"
    );
    assert!(
        env::var_os("CARGO_FEATURE_WORKER_COMPOSED_NATIVE_V9_CANDIDATE").is_some(),
        "composed native selection requires worker-composed-native-v9-candidate"
    );
    for (name, _) in env::vars_os() {
        let name = name.to_string_lossy();
        if name.starts_with("TRNM_") && name.ends_with("_PROFILE") {
            assert_eq!(
                name.as_ref(),
                PROFILE,
                "composed native profile cannot mix another TRNM profile"
            );
        }
    }
    assert!(
        env::var("TARGET").as_deref() == Ok("x86_64-unknown-linux-gnu")
            && env::var("HOST").as_deref() == Ok("x86_64-unknown-linux-gnu"),
        "composed native selection requires x86_64-unknown-linux-gnu host and target"
    );
    assert_eq!(
        binding::COMPILER_SHA256,
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    );
    assert_eq!(
        binding::TOOLCHAIN_COMMIT,
        "f33d8da316de8fdf27b504371f1a5310997ff548"
    );
    let directory = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Worker directory"));
    let root = directory.ancestors().nth(3).expect("Chain root");
    let manifest_name = BASE.to_owned() + "manifest.json";
    let _ = bound_file(
        root,
        &manifest_name,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
    );
    bind_sources(root);
    let inputs = artifacts(root);
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let mut scripts = Vec::new();
    for ((library, archive, script), role) in inputs.iter().zip(ROLES) {
        stage(&out.join(format!("lib{library}.a")), archive);
        let script_path = out.join(format!("composed_{role}_sections.ld"));
        assert!(
            script_path.is_absolute()
                && !script_path
                    .as_os_str()
                    .to_string_lossy()
                    .contains([',', '\n', '\r', '\0']),
            "composed native linker path is invalid"
        );
        stage(&script_path, script);
        scripts.push(script_path);
    }
    let _ = bound_file(
        root,
        &manifest_name,
        binding::MANIFEST_BYTES,
        binding::MANIFEST_SHA256,
    );
    bind_sources(root);
    assert_eq!(
        artifacts(root),
        inputs,
        "composed native inputs changed during staging"
    );
    bind_native_rosters();
    println!("cargo::rustc-link-search=native={}", out.display());
    for (library, _, _) in &inputs {
        println!("cargo::rustc-link-lib=static:+whole-archive={library}");
    }
    for symbol in binding::NATIVE_GLOBALS {
        println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,--undefined={symbol}");
    }
    for script in scripts {
        println!(
            "cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-T,{}",
            script.display()
        );
    }
    println!("cargo::rustc-link-arg-bin=trnm-worker-agent=-Wl,-z,noexecstack,-z,relro,-z,now");
    println!("cargo::rustc-cfg=worker_private_submission_v6_hia");
    println!("cargo::rustc-cfg=worker_ingress_snapshot_v1_hia");
    println!("cargo::rustc-cfg=worker_ingress_replace_v2_hia");
    println!("cargo::rustc-cfg=worker_ingress_flush_update_hia");
    println!("cargo::rustc-cfg=worker_task_lock_hia");
    println!("cargo::rustc-cfg=worker_ack_append_hia");
    println!("cargo::rustc-cfg=worker_log_append_hia");
    println!("cargo::rustc-cfg=worker_ack_lookup_v2_hia");
    println!("cargo::rustc-cfg=worker_ack_records_v1_hia");
    println!("cargo::rustc-cfg=worker_persisted_ack_values_v2_hia");
}
