//! Standalone preparation: link the two reviewed native objects before running.
//! These are scoped filesystem observations, never a Node/Cargo test target.
//! Set TRNM_NODE_INIT_CLEANUP_FIXTURES to an existing owned private directory.
//! Run serially. Each case keeps its exact fixtures for subsequent evidence.

#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs"]
mod native;

use std::ffi::OsString;
use std::fs::{self, File};
use std::io;
use std::os::unix::ffi::OsStringExt;
use std::os::unix::fs::symlink;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

static NEXT: AtomicU64 = AtomicU64::new(0);

fn roots(label: &str) -> [PathBuf; 2] {
    let base = PathBuf::from(
        std::env::var_os("TRNM_NODE_INIT_CLEANUP_FIXTURES")
            .expect("set the explicit private fixture root before filesystem tests"),
    );
    assert!(base.is_absolute() && base.is_dir());
    let run = base.join(format!(
        "{label}-{}-{}",
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    ));
    fs::create_dir(&run).unwrap();
    let pair = [run.join("original"), run.join("selected")];
    for directory in &pair {
        fs::create_dir(directory).unwrap();
    }
    pair
}

// Exact behavior of the retained two operations, including temporary File Drop.
fn original(marker: &Path, directory: &Path) -> io::Result<()> {
    fs::remove_file(marker)?;
    File::open(directory)?.sync_all()
}

fn outcome(result: io::Result<()>) -> Option<(io::ErrorKind, Option<i32>, String)> {
    result
        .err()
        .map(|error| (error.kind(), error.raw_os_error(), error.to_string()))
}

fn call(
    selected: bool,
    marker: &Path,
    directory: &Path,
) -> Option<(io::ErrorKind, Option<i32>, String)> {
    outcome(if selected {
        native::cleanup(marker, directory)
    } else {
        original(marker, directory)
    })
}

#[test]
fn actual_regular_marker_cleanup_matches_std_and_retains_directory() {
    let mut results = Vec::new();
    for (index, directory) in roots("regular").iter().enumerate() {
        let marker = directory.join("initializing.json");
        fs::write(&marker, b"owned marker").unwrap();
        results.push(call(index == 1, &marker, directory));
        assert!(!marker.exists());
        assert!(directory.is_dir());
    }
    assert_eq!(results[0], results[1]);
    assert_eq!(results[0], None);
}

#[test]
fn actual_unlink_error_precedes_directory_nul_and_no_directory_effect_occurs() {
    let mut results = Vec::new();
    for (index, directory) in roots("unlink-error").iter().enumerate() {
        let marker = directory.join("missing-marker");
        let invalid = PathBuf::from(OsString::from_vec(b"missing\0directory".to_vec()));
        results.push(call(index == 1, &marker, &invalid));
        assert!(directory.is_dir());
    }
    assert_eq!(results[0], results[1]);
    assert_eq!(results[0].as_ref().unwrap().0, io::ErrorKind::NotFound);
}

#[test]
fn actual_directory_path_and_open_errors_follow_successful_marker_removal() {
    for nul in [false, true] {
        let mut results = Vec::new();
        for (index, directory) in roots(if nul {
            "directory-nul"
        } else {
            "directory-missing"
        })
        .iter()
        .enumerate()
        {
            let marker = directory.join("initializing.json");
            fs::write(&marker, b"owned marker").unwrap();
            let target = if nul {
                PathBuf::from(OsString::from_vec(b"directory\0tail".to_vec()))
            } else {
                directory.join("missing")
            };
            results.push(call(index == 1, &marker, &target));
            assert!(!marker.exists(), "unlink must remain an earlier effect");
        }
        assert_eq!(results[0], results[1]);
        assert_eq!(
            results[0].as_ref().unwrap().0,
            if nul {
                io::ErrorKind::InvalidInput
            } else {
                io::ErrorKind::NotFound
            }
        );
    }
}

#[test]
fn actual_marker_nul_and_directory_marker_preserve_original_error_order() {
    for kind in ["nul", "directory"] {
        let mut results = Vec::new();
        for (index, directory) in roots(kind).iter().enumerate() {
            let marker = if kind == "nul" {
                PathBuf::from(OsString::from_vec(b"marker\0tail".to_vec()))
            } else {
                let marker = directory.join("marker-directory");
                fs::create_dir(&marker).unwrap();
                marker
            };
            results.push(call(index == 1, &marker, &directory.join("missing")));
            if kind == "directory" {
                assert!(marker.is_dir());
            }
        }
        assert_eq!(results[0], results[1]);
        assert!(results[0].is_some());
    }
}

#[test]
fn actual_symlink_hardlink_and_regular_directory_arguments_match_std() {
    for kind in [
        "marker-symlink",
        "marker-hardlink",
        "directory-file",
        "directory-symlink",
    ] {
        let mut results = Vec::new();
        for (index, directory) in roots(kind).iter().enumerate() {
            let target = directory.join("target");
            fs::write(&target, b"target must remain").unwrap();
            let marker = directory.join("initializing.json");
            match kind {
                "marker-symlink" => symlink("target", &marker).unwrap(),
                "marker-hardlink" => fs::hard_link(&target, &marker).unwrap(),
                _ => fs::write(&marker, b"owned marker").unwrap(),
            }
            let sync_path = match kind {
                "directory-file" => target.clone(),
                "directory-symlink" => {
                    let link = directory.join("directory-link");
                    symlink(".", &link).unwrap();
                    link
                }
                _ => directory.clone(),
            };
            results.push(call(index == 1, &marker, &sync_path));
            assert!(fs::symlink_metadata(&marker).is_err());
            assert_eq!(fs::read(&target).unwrap(), b"target must remain");
        }
        assert_eq!(results[0], results[1]);
        assert_eq!(results[0], None);
    }
}

#[test]
fn actual_non_utf8_and_control_pathnames_are_passed_complete() {
    let mut results = Vec::new();
    for (index, root) in roots("non-utf8").iter().enumerate() {
        let directory = root.join(OsString::from_vec(b"\xff\x80\n dir".to_vec()));
        fs::create_dir(&directory).unwrap();
        let marker = directory.join(OsString::from_vec(b"\xfe\tmarker".to_vec()));
        fs::write(&marker, b"owned marker").unwrap();
        results.push(call(index == 1, &marker, &directory));
        assert!(!marker.exists());
    }
    assert_eq!(results[0], results[1]);
    assert_eq!(results[0], None);
}

#[test]
fn actual_wide_path_uses_original_os_error_or_late_nul_without_host_cap() {
    let mut bytes = vec![b'x'; 17 * 1024 * 1024 + 257];
    for late_nul in [false, true] {
        if late_nul {
            bytes.push(0);
        }
        let mut results = Vec::new();
        for (index, root) in roots("wide").iter().enumerate() {
            let marker = PathBuf::from(OsString::from_vec(bytes.clone()));
            results.push(call(index == 1, &marker, root));
        }
        assert_eq!(results[0], results[1]);
        assert!(results[0].is_some());
        if late_nul {
            assert_eq!(results[0].as_ref().unwrap().0, io::ErrorKind::InvalidInput);
            assert_eq!(results[0].as_ref().unwrap().1, None);
        }
    }
}

#[test]
fn actual_sync_failure_still_closes_the_opened_descriptor_and_preserves_error() {
    let mut results = Vec::new();
    for (index, root) in roots("sync-error").iter().enumerate() {
        let marker = root.join("initializing.json");
        fs::write(&marker, b"owned marker").unwrap();
        // Linux /dev/null opens read-only successfully but rejects fsync.
        let path = root.join("sync-device-link");
        symlink("/dev/null", &path).unwrap();
        let before = fs::read_dir("/proc/self/fd").unwrap().count();
        results.push(call(index == 1, &marker, &path));
        let after = fs::read_dir("/proc/self/fd").unwrap().count();
        assert_eq!(before, after);
        assert!(!marker.exists());
    }
    assert_eq!(results[0], results[1]);
    assert!(results[0].is_some());
}
