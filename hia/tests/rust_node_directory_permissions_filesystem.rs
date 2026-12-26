//! Actual native/std pathname permission comparisons in an owned fresh root.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs"]
mod boundary;

use std::{
    ffi::OsString,
    fs, io,
    os::unix::{
        ffi::{OsStrExt, OsStringExt},
        fs::{symlink, MetadataExt, PermissionsExt},
    },
    path::{Path, PathBuf},
};

fn case_root(name: &str) -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("TRNM_DIRECTORY_PERMISSIONS_TEST_ROOT").expect("owned root"),
    );
    assert!(root.is_absolute());
    assert_eq!(fs::canonicalize(&root).unwrap(), root);
    assert_eq!(
        std::env::current_dir().unwrap(),
        root,
        "run only in the explicit external root"
    );
    let out = root.join(name);
    fs::create_dir(&out).unwrap();
    out
}
fn standard(path: &Path) -> io::Result<()> {
    fs::set_permissions(path, fs::Permissions::from_mode(0o700))
}
fn mode(path: &Path) -> u32 {
    fs::metadata(path).unwrap().mode() & 0o7777
}
fn same_error(actual: io::Result<()>, expected: io::Result<()>) {
    let actual = actual.unwrap_err();
    let expected = expected.unwrap_err();
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
}
fn make_dir(path: &Path, permissions: u32) {
    fs::create_dir(path).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(permissions)).unwrap();
}

#[test]
fn permissions_filesystem_sets_exact_mode_without_requiring_a_directory() {
    let root = case_root("permissions-modes");
    let parent_mode = mode(&root);
    for initial in [0, 0o700, 0o755, 0o1777] {
        let actual = root.join(format!("native-{initial}"));
        let expected = root.join(format!("std-{initial}"));
        make_dir(&actual, initial);
        make_dir(&expected, initial);
        let before = fs::metadata(&actual).unwrap();
        boundary::set_mode_0700(&actual).unwrap();
        standard(&expected).unwrap();
        let after = fs::metadata(&actual).unwrap();
        assert_eq!(
            (after.dev(), after.ino(), after.nlink()),
            (before.dev(), before.ino(), before.nlink())
        );
        assert!(after.is_dir());
        assert_eq!(mode(&actual), mode(&expected));
        assert_eq!(mode(&actual), 0o700);
    }
    let actual = root.join("native-file");
    let expected = root.join("std-file");
    fs::write(&actual, b"unchanged file payload").unwrap();
    fs::write(&expected, b"unchanged file payload").unwrap();
    fs::set_permissions(&actual, fs::Permissions::from_mode(0o666)).unwrap();
    fs::set_permissions(&expected, fs::Permissions::from_mode(0o666)).unwrap();
    let before = fs::metadata(&actual).unwrap();
    boundary::set_mode_0700(&actual).unwrap();
    standard(&expected).unwrap();
    let after = fs::metadata(&actual).unwrap();
    assert_eq!(
        (before.dev(), before.ino(), before.len()),
        (after.dev(), after.ino(), after.len())
    );
    assert!(after.is_file());
    assert_eq!(mode(&actual), 0o700);
    assert_eq!(mode(&actual), mode(&expected));
    assert_eq!(fs::read(actual).unwrap(), fs::read(expected).unwrap());
    let actual = Path::new("permissions-modes/native-relative");
    let expected = Path::new("permissions-modes/std-relative");
    make_dir(actual, 0o755);
    make_dir(expected, 0o755);
    boundary::set_mode_0700(actual).unwrap();
    standard(expected).unwrap();
    assert_eq!(mode(actual), mode(expected));
    assert_eq!(mode(actual), 0o700);
    assert_eq!(mode(&root), parent_mode);
}

#[test]
fn permissions_filesystem_follows_symlinks_and_preserves_kernel_failures() {
    let root = case_root("permissions-links");
    for directory in [false, true] {
        let suffix = if directory { "directory" } else { "file" };
        let target = root.join(format!("native-target-{suffix}"));
        let std_target = root.join(format!("std-target-{suffix}"));
        if directory {
            make_dir(&target, 0o755);
            make_dir(&std_target, 0o755);
        } else {
            fs::write(&target, b"retained").unwrap();
            fs::write(&std_target, b"retained").unwrap();
        }
        let link = root.join(format!("native-link-{suffix}"));
        let std_link = root.join(format!("std-link-{suffix}"));
        symlink(&target, &link).unwrap();
        symlink(&std_target, &std_link).unwrap();
        let before = fs::symlink_metadata(&link).unwrap();
        boundary::set_mode_0700(&link).unwrap();
        standard(&std_link).unwrap();
        let after = fs::symlink_metadata(&link).unwrap();
        assert!(after.file_type().is_symlink());
        assert_eq!((before.dev(), before.ino()), (after.dev(), after.ino()));
        assert_eq!(mode(&target), mode(&std_target));
        assert_eq!(mode(&target), 0o700);
    }
    let dangling = root.join("dangling");
    let std_dangling = root.join("std-dangling");
    let absent = root.join("absent-target");
    let std_absent = root.join("std-absent-target");
    symlink(&absent, &dangling).unwrap();
    symlink(&std_absent, &std_dangling).unwrap();
    same_error(boundary::set_mode_0700(&dangling), standard(&std_dangling));
    assert!(!absent.exists());
    assert!(!std_absent.exists());
    let loop_path = root.join("loop");
    let std_loop = root.join("std-loop");
    symlink(&loop_path, &loop_path).unwrap();
    symlink(&std_loop, &std_loop).unwrap();
    same_error(boundary::set_mode_0700(&loop_path), standard(&std_loop));
    let file_parent = root.join("file-parent");
    fs::write(&file_parent, b"x").unwrap();
    for path in [
        PathBuf::new(),
        root.join("missing"),
        root.join("missing-parent/child"),
        file_parent.join("child"),
        root.join("x".repeat(256)),
    ] {
        same_error(boundary::set_mode_0700(&path), standard(&path));
    }
    assert_eq!(fs::read(file_parent).unwrap(), b"x");
}

fn path_of_length(base: &Path, length: usize, label: &str) -> PathBuf {
    let mut parent = base.join(label);
    fs::create_dir(&parent).unwrap();
    while parent.as_os_str().as_bytes().len() + 1 + 255 < length {
        parent.push("p".repeat(128));
        fs::create_dir(&parent).unwrap();
    }
    let remaining = length
        .checked_sub(parent.as_os_str().as_bytes().len() + 1)
        .unwrap();
    assert!(
        (1..=255).contains(&remaining),
        "test root must leave room for the requested length"
    );
    let result = parent.join("q".repeat(remaining));
    assert_eq!(result.as_os_str().as_bytes().len(), length);
    make_dir(&result, 0o755);
    result
}

#[test]
fn permissions_filesystem_preserves_raw_paths_thresholds_and_nul_errors() {
    let root = case_root("permissions-paths");
    assert!(root.as_os_str().as_bytes().len() < 300);
    for length in [383, 384, 513, 1024] {
        let actual = path_of_length(&root, length, &format!("native-{length}"));
        let expected = path_of_length(&root, length, &format!("std-{length}"));
        boundary::set_mode_0700(&actual).unwrap();
        standard(&expected).unwrap();
        assert_eq!(mode(&actual), mode(&expected));
        assert_eq!(mode(&actual), 0o700);
    }
    let actual = root.join(OsString::from_vec(vec![b'n', 0xff]));
    let expected = root.join(OsString::from_vec(vec![b's', 0xfe]));
    make_dir(&actual, 0o755);
    make_dir(&expected, 0o755);
    boundary::set_mode_0700(&actual).unwrap();
    standard(&expected).unwrap();
    assert_eq!(mode(&actual), mode(&expected));
    assert_eq!(mode(&actual), 0o700);
    let prefix = root.join("unmodified-prefix");
    make_dir(&prefix, 0o755);
    for suffix in [b"\0ignored".as_slice(), b"\0".as_slice()] {
        let mut bytes = prefix.as_os_str().as_bytes().to_vec();
        bytes.extend_from_slice(suffix);
        let path = PathBuf::from(OsString::from_vec(bytes));
        same_error(boundary::set_mode_0700(&path), standard(&path));
        assert_eq!(mode(&prefix), 0o755);
    }
    let path = PathBuf::from(OsString::from_vec([vec![b'x'; 2000], vec![0]].concat()));
    same_error(boundary::set_mode_0700(&path), standard(&path));
    let error = boundary::set_mode_0700(Path::new(std::ffi::OsStr::from_bytes(b"\0"))).unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
    assert_eq!(error.raw_os_error(), None);
    assert_eq!(
        error.to_string(),
        "file name contained an unexpected NUL byte"
    );
}
