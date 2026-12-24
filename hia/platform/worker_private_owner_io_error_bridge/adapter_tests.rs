use super::*;
use serde_json::{json, Value};
use std::error::Error as _;
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{symlink, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use trnm_worker_task_state_boundary::private_owner::{
    AutomaticSubmission, SharedOwner, TypedSubmission,
};

const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const LINE: &str = "{\"manual\":true}";
const CASES: &[&str] = &[
    "parent-file",
    "ancestor-file",
    "parent-link-file",
    "parent-link-missing",
    "parent-link-loop",
    "leaf-directory",
    "leaf-link",
    "leaf-link-missing",
    "leaf-link-loop",
    "leaf-too-long",
    "parent-too-long",
    "leaf-nul-new-parent",
    "parent-nul",
    "empty-path",
    "nonutf8-parent-file",
    "nonutf8-leaf-link",
];
static NEXT: AtomicU64 = AtomicU64::new(0);

struct Temporary(PathBuf);
impl Temporary {
    fn new(label: &str) -> Self {
        let path = std::env::temp_dir().join(format!(
            "owned-io-{label}-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}
impl Drop for Temporary {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn save(name: &str, value: &Value) {
    let path = PathBuf::from(std::env::var_os("HIA_PRIVATE_OWNER_IO_OBSERVATIONS").unwrap());
    fs::write(path.join(name), serde_json::to_vec_pretty(value).unwrap()).unwrap();
}
fn raw_path(root: &Path, tail: &[u8]) -> PathBuf {
    root.join(OsStr::from_bytes(tail))
}
fn seed(path: &Path) {
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)
        .unwrap();
    file.write_all(b"fixture\n").unwrap();
    file.sync_all().unwrap();
}
fn setup(root: &Path, case: &str) -> PathBuf {
    fs::create_dir(root).unwrap();
    let journal = root.join("journal");
    match case {
        "parent-file" => {
            seed(&root.join("blocked"));
            root.join("blocked/journal")
        }
        "ancestor-file" => {
            seed(&root.join("blocked"));
            root.join("blocked/child/journal")
        }
        "parent-link-file" => {
            seed(&root.join("target"));
            symlink("target", root.join("parent")).unwrap();
            root.join("parent/journal")
        }
        "parent-link-missing" => {
            symlink("missing", root.join("parent")).unwrap();
            root.join("parent/journal")
        }
        "parent-link-loop" => {
            symlink("parent", root.join("parent")).unwrap();
            root.join("parent/journal")
        }
        "leaf-directory" => {
            fs::create_dir(&journal).unwrap();
            fs::set_permissions(&journal, fs::Permissions::from_mode(0o700)).unwrap();
            journal
        }
        "leaf-link" => {
            seed(&root.join("target"));
            symlink("target", &journal).unwrap();
            journal
        }
        "leaf-link-missing" => {
            symlink("missing", &journal).unwrap();
            journal
        }
        "leaf-link-loop" => {
            symlink("journal", &journal).unwrap();
            journal
        }
        "leaf-too-long" => root.join("x".repeat(256)),
        "parent-too-long" => root.join("x".repeat(256)).join("journal"),
        "leaf-nul-new-parent" => raw_path(root, b"new/sub/jo\0urnal"),
        "parent-nul" => raw_path(root, b"new/pa\0rent/journal"),
        "empty-path" => PathBuf::new(),
        "nonutf8-parent-file" => {
            let parent = raw_path(root, b"blocked-\xff");
            seed(&parent);
            parent.join("journal")
        }
        "nonutf8-leaf-link" => {
            seed(&root.join("target"));
            let path = raw_path(root, b"journal-\xff");
            symlink("target", &path).unwrap();
            path
        }
        _ => panic!("unknown owned I/O fixture"),
    }
}
fn shape(root: &Path) -> Value {
    fn visit(root: &Path, path: &Path, rows: &mut Vec<Value>) {
        let metadata = fs::symlink_metadata(path).unwrap();
        let kind = if metadata.file_type().is_symlink() {
            "symlink"
        } else if metadata.is_dir() {
            "directory"
        } else {
            assert!(metadata.is_file());
            "file"
        };
        let mut row = json!({
            "path_hex": hex::encode(path.strip_prefix(root).unwrap().as_os_str().as_bytes()),
            "kind": kind, "mode": metadata.mode() & 0o7777, "nlink": metadata.nlink(),
            "uid": metadata.uid(), "gid": metadata.gid(),
        });
        if kind == "file" {
            row["bytes_hex"] = json!(hex::encode(fs::read(path).unwrap()));
            row["size"] = json!(metadata.len());
        } else if kind == "symlink" {
            row["target_hex"] = json!(hex::encode(
                fs::read_link(path).unwrap().as_os_str().as_bytes()
            ));
        }
        rows.push(row);
        if kind == "directory" {
            let mut children: Vec<_> = fs::read_dir(path)
                .unwrap()
                .map(|entry| entry.unwrap().path())
                .collect();
            children.sort();
            for child in children {
                visit(root, &child, rows);
            }
        }
    }
    let mut rows = Vec::new();
    visit(root, root, &mut rows);
    json!(rows)
}
fn open_owned_descriptors(root: &Path) -> usize {
    fs::read_dir("/proc/self/fd")
        .unwrap()
        .filter_map(|entry| fs::read_link(entry.ok()?.path()).ok())
        .filter(|target| target.starts_with(root))
        .count()
}
fn std_error(error: &io::Error) -> Value {
    json!({
        "display": error.to_string(), "debug": format!("{error:?}"),
        "kind": format!("{:?}", error.kind()), "raw_os_error": error.raw_os_error(),
        "source": error.source().map(ToString::to_string),
        "inner": error.get_ref().map(ToString::to_string),
    })
}
fn rustix_error(error: &rustix::io::Errno) -> Value {
    json!({
        "display": error.to_string(), "debug": format!("{error:?}"),
        "raw_os_error": error.raw_os_error(),
        "source": error.source().map(ToString::to_string),
    })
}
fn observe(error: &anyhow::Error) -> Value {
    json!({
        "display": error.to_string(), "alternate_display": format!("{error:#}"),
        "debug": format!("{error:?}"), "alternate_debug": format!("{error:#?}"),
        "std_downcast": error.downcast_ref::<io::Error>().map(std_error),
        "rustix_downcast": error.downcast_ref::<rustix::io::Errno>().map(rustix_error),
        "root_std_downcast": error.root_cause().downcast_ref::<io::Error>().map(std_error),
        "root_rustix_downcast": error.root_cause().downcast_ref::<rustix::io::Errno>().map(rustix_error),
        "root_display": error.root_cause().to_string(),
        "root_debug": format!("{:?}", error.root_cause()),
        "chain": error.chain().map(|cause| json!({
            "display": cause.to_string(), "debug": format!("{cause:?}"),
            "std": cause.downcast_ref::<io::Error>().map(std_error),
            "rustix": cause.downcast_ref::<rustix::io::Errno>().map(rustix_error),
        })).collect::<Vec<_>>(),
        "backtrace_status": format!("{:?}", error.backtrace().status()),
    })
}
fn automatic() -> AutomaticSubmission<'static> {
    AutomaticSubmission {
        task_id: 9,
        worker: "worker",
        result_hash: HASH,
        proposed_salt: SALT,
    }
}
fn typed() -> TypedSubmission<'static> {
    TypedSubmission {
        task_id: 9,
        worker: "worker",
        commit_hash: HASH,
        result_hash: HASH,
        salt: SALT,
    }
}
fn original(kind: &str, path: &Path) -> anyhow::Result<()> {
    match kind {
        "raw" => crate::append_private_manual_submission(path, LINE),
        "typed" => crate::append_submission(path, 9, "worker", HASH, HASH, SALT),
        "automatic" => {
            crate::journal_automatic_submission(path, 9, "worker", HASH, SALT).map(|_| ())
        }
        _ => panic!("unknown original operation"),
    }
}
fn native_error(kind: &str, path: &Path) -> (anyhow::Error, NativeStatus, Vec<u64>) {
    let owner = SharedOwner::new();
    match kind {
        "raw" => {
            let result = owner.append_raw(path, LINE).unwrap();
            (
                from_raw(&result).unwrap(),
                result.status(),
                result.words().to_vec(),
            )
        }
        "typed" => {
            let result = owner.append_typed(path, typed()).unwrap();
            (
                from_typed(&result).unwrap(),
                result.status(),
                result.words().to_vec(),
            )
        }
        "automatic" => {
            let result = owner.automatic(path, automatic()).unwrap();
            assert!(result.diagnostic().is_none());
            (
                from_automatic(&result).unwrap(),
                result.status(),
                result.words().to_vec(),
            )
        }
        _ => panic!("unknown native operation"),
    }
}

#[test]
fn complete_original_and_shared_native_io_errors_match_for_all_three_entries() {
    let temporary = Temporary::new("matrix");
    let mut observations = Vec::new();
    let mut categories = std::collections::BTreeSet::new();
    for kind in ["raw", "typed", "automatic"] {
        for (index, case) in CASES.iter().enumerate() {
            let pair = temporary.0.join(format!("{kind}-{index:02}"));
            fs::create_dir(&pair).unwrap();
            let reference_root = pair.join("original");
            let candidate_root = pair.join("native");
            let reference_path = setup(&reference_root, case);
            let candidate_path = setup(&candidate_root, case);
            let before = shape(&reference_root);
            assert_eq!(before, shape(&candidate_root));
            assert_eq!(open_owned_descriptors(&pair), 0);
            let expected = original(kind, &reference_path).unwrap_err();
            assert!(expected.is::<io::Error>() || expected.is::<rustix::io::Errno>());
            let (actual, status, words) = native_error(kind, &candidate_path);
            let expected_observation = observe(&expected);
            let actual_observation = observe(&actual);
            assert_eq!(expected_observation, actual_observation, "{kind}/{case}");
            assert_eq!(expected.chain().count(), 1);
            let after = shape(&reference_root);
            assert_eq!(after, shape(&candidate_root), "File effects {kind}/{case}");
            assert_eq!(open_owned_descriptors(&pair), 0);
            let parent_creation = *case == "leaf-nul-new-parent";
            assert_eq!(before != after, parent_creation);
            crate::append_private_manual_submission(&reference_root.join("followup"), LINE)
                .unwrap();
            let followup = SharedOwner::new()
                .append_raw(&candidate_root.join("followup"), LINE)
                .unwrap();
            assert!(followup.status().is_success());
            assert_eq!(shape(&reference_root), shape(&candidate_root));
            assert_eq!(open_owned_descriptors(&pair), 0);
            assert_eq!(observe(&actual), actual_observation);
            categories.insert(format!("{:?}/{}", status.category, status.detail));
            observations.push(json!({
                "name": format!("{kind}/{case}"), "entry": kind, "case": case,
                "original": expected_observation, "candidate": actual_observation,
                "native_status_category": format!("{:?}", status.category), "native_status_detail": status.detail,
                "native_words": words, "before": before, "after_error": after,
                "file_effects_equal": true, "new_parents_retained_after_leaf_nul": parent_creation,
                "owned_descriptors_before_and_after": 0, "shared_owner_followup_succeeded": true,
                "error_survived_outcome_drop_and_owner_reuse": true,
            }));
        }
    }
    save(
        "matrix.json",
        &json!({
            "cases": observations, "count": 3 * CASES.len(), "categories": categories,
            "one_original_LOCAL_OWNER": true, "one_actual_native_context": true,
            "all_three_original_bodies_unchanged": true, "native_fault_injection": false,
            "filesystem_comparison_excludes": ["different fixture inode numbers", "wall-clock metadata timestamps"],
        }),
    );
}

#[test]
fn genuine_standard_specials_use_original_public_error_representations() {
    struct ZeroWriter;
    impl Write for ZeroWriter {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Ok(0)
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }
    let temporary = Temporary::new("specials");
    let empty_path = temporary.0.join("empty");
    File::create(&empty_path).unwrap();
    let expected_eof = File::open(&empty_path)
        .unwrap()
        .read_exact(&mut [0])
        .unwrap_err();
    let expected_zero = ZeroWriter.write_all(&[1]).unwrap_err();
    let expected_nul =
        fs::create_dir_all(raw_path(&temporary.0, b"bad\0parent/child")).unwrap_err();
    let mut cases = Vec::new();
    for (detail, error) in [
        (65536, expected_zero),
        (65537, expected_eof),
        (65538, expected_nul),
    ] {
        let expected = anyhow::Error::new(error);
        let actual = original_io_error(NativeStatus {
            category: Category::StandardIo,
            detail,
        })
        .unwrap();
        assert_eq!(observe(&expected), observe(&actual));
        assert!(actual
            .downcast_ref::<io::Error>()
            .unwrap()
            .get_ref()
            .is_none());
        assert!(actual
            .downcast_ref::<io::Error>()
            .unwrap()
            .raw_os_error()
            .is_none());
        cases.push(json!({"detail": detail, "original": observe(&expected), "candidate": observe(&actual)}));
    }
    assert_eq!(fs::read_dir(&temporary.0).unwrap().count(), 1);
    save(
        "specials.json",
        &json!({
            "cases": cases, "real_empty_File_read_exact_used": true,
            "real_std_Write_write_all_used": true, "real_original_parent_NUL_validation_used": true,
            "native_owner_write_zero_or_eof_branches_exercised": false,
            "native_owner_parent_NUL_covered_in_matrix": true,
        }),
    );
}

#[test]
fn unrelated_outcomes_and_unadmitted_status_details_are_refused() {
    let mut controls = Vec::new();
    for (category, values) in [
        (Category::StandardIo, vec![0, 4096, 65535, 65539, u32::MAX]),
        (Category::RustixIo, vec![0, 4096, 65536, u32::MAX]),
        (Category::Success, vec![0]),
        (Category::Domain, vec![9]),
        (Category::Abi, vec![1]),
        (Category::Allocation, vec![12]),
        (Category::Clock, vec![5]),
        (Category::Composition, vec![1]),
    ] {
        for detail in values {
            let refusal = original_io_error(NativeStatus { category, detail }).unwrap_err();
            controls.push(json!({"category": format!("{category:?}"), "detail": detail, "reason": refusal.to_string()}));
        }
    }
    let temporary = Temporary::new("refusals");
    let owner = SharedOwner::new();
    assert!(from_raw(&owner.append_raw(&temporary.0.join("raw"), LINE).unwrap()).is_err());
    assert!(from_typed(
        &owner
            .append_typed(&temporary.0.join("typed"), typed())
            .unwrap()
    )
    .is_err());
    assert!(from_automatic(
        &owner
            .automatic(&temporary.0.join("automatic"), automatic())
            .unwrap()
    )
    .is_err());
    let bad_raw = owner
        .append_raw(&temporary.0.join("bad-raw"), "two\nlines")
        .unwrap();
    assert_eq!(bad_raw.status().category, Category::Domain);
    assert!(from_raw(&bad_raw).is_err());
    let bad_automatic = owner
        .automatic(
            &temporary.0.join("bad-auto"),
            AutomaticSubmission {
                worker: "",
                ..automatic()
            },
        )
        .unwrap();
    assert_eq!(bad_automatic.status().category, Category::Domain);
    assert!(from_automatic(&bad_automatic).is_err());
    assert!(!temporary.0.join("bad-raw").exists() && !temporary.0.join("bad-auto").exists());
    save(
        "refusals.json",
        &json!({
            "copied_status_controls": controls, "copied_native_record_executed": false,
            "actual_success_outcomes_refused": 3, "actual_domain_outcomes_refused": 2,
            "all_other_categories_left_distinct": true,
        }),
    );
}

#[test]
fn owned_error_types_survive_owner_reuse_and_downcast_by_value() {
    let temporary = Temporary::new("ownership");
    let reference_root = temporary.0.join("original");
    let candidate_root = temporary.0.join("native");
    let reference_path = setup(&reference_root, "parent-file");
    let candidate_path = setup(&candidate_root, "parent-file");
    let expected = original("automatic", &reference_path).unwrap_err();
    let (actual, _, _) = native_error("automatic", &candidate_path);
    let before = observe(&actual);
    assert_eq!(observe(&expected), before);
    let owner = SharedOwner::new();
    for entry in ["raw", "typed", "automatic"] {
        let path = candidate_root.join(format!("reuse-{entry}"));
        original(entry, &reference_root.join(format!("reuse-{entry}"))).unwrap();
        let status = match entry {
            "raw" => owner.append_raw(&path, LINE).unwrap().status(),
            "typed" => owner.append_typed(&path, typed()).unwrap().status(),
            "automatic" => owner.automatic(&path, automatic()).unwrap().status(),
            _ => unreachable!(),
        };
        assert!(status.is_success());
        let metadata = fs::symlink_metadata(&path).unwrap();
        assert!(metadata.is_file() && metadata.nlink() == 1 && metadata.mode() & 0o777 == 0o600);
    }
    assert_eq!(observe(&actual), before);
    assert_eq!(open_owned_descriptors(&temporary.0), 0);
    let original_owned = expected.downcast::<io::Error>().unwrap();
    let candidate_owned = actual.downcast::<io::Error>().unwrap();
    assert_eq!(std_error(&original_owned), std_error(&candidate_owned));
    save(
        "ownership.json",
        &json!({
            "error_before_reuse": before, "error_after_owned_downcast": std_error(&candidate_owned),
            "all_three_followup_entries_succeeded": true, "owned_downcast_std_succeeded": true,
            "owned_descriptors_after": 0, "native": shape(&candidate_root), "original": shape(&reference_root),
            "success_journal_timestamps_compared": false,
            "success_followups_are_custody_observations_not_full_clock_equivalence": true,
        }),
    );
}

#[test]
fn genuine_std_and_rustix_errno_types_remain_distinct() {
    let temporary = Temporary::new("distinct");
    let standard = setup(&temporary.0.join("standard"), "parent-too-long");
    let rustix = setup(&temporary.0.join("rustix"), "leaf-too-long");
    let (standard_error, standard_status, _) = native_error("automatic", &standard);
    let (rustix_error_value, rustix_status, _) = native_error("automatic", &rustix);
    assert_eq!(
        standard_status,
        NativeStatus {
            category: Category::StandardIo,
            detail: 36
        }
    );
    assert_eq!(
        rustix_status,
        NativeStatus {
            category: Category::RustixIo,
            detail: 36
        }
    );
    assert_eq!(standard_error.to_string(), rustix_error_value.to_string());
    assert!(standard_error.is::<io::Error>() && !standard_error.is::<rustix::io::Errno>());
    assert!(rustix_error_value.is::<rustix::io::Errno>() && !rustix_error_value.is::<io::Error>());
    let standard_observation = observe(&standard_error);
    let rustix_observation = observe(&rustix_error_value);
    assert_ne!(standard_observation, rustix_observation);
    let standard_owned = standard_error.downcast::<io::Error>().unwrap();
    let rustix_owned = rustix_error_value.downcast::<rustix::io::Errno>().unwrap();
    assert_eq!(
        standard_owned.raw_os_error(),
        Some(rustix_owned.raw_os_error())
    );
    save(
        "distinct.json",
        &json!({
            "standard": standard_observation, "rustix": rustix_observation,
            "same_errno_and_Display": true, "different_genuine_types": true,
            "both_owned_downcasts_succeeded": true,
        }),
    );
}
