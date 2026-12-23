//! Standalone original-std comparison for the complete HIA path owner.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_sync.rs"]
mod native;

use std::{
    ffi::OsString,
    fs::{self, File},
    io,
    os::unix::{
        ffi::OsStringExt,
        fs::{symlink, MetadataExt, PermissionsExt},
    },
    path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering},
};

static NEXT: AtomicUsize = AtomicUsize::new(0);
struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "trnm-node-directory-sync-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn original(path: &Path) -> io::Result<()> {
    File::open(path)?.sync_all()
}
fn outcome(result: io::Result<()>) -> Result<(), (io::ErrorKind, Option<i32>, String)> {
    result.map_err(|error| (error.kind(), error.raw_os_error(), error.to_string()))
}
fn pair(path: &Path) {
    let expected = outcome(original(path));
    let actual = outcome(native::sync(path));
    assert_eq!(
        actual,
        expected,
        "path length {}",
        path.as_os_str().as_encoded_bytes().len()
    );
    if let (Err(expected), Err(actual)) = (original(path), native::sync(path)) {
        assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
        assert_eq!(actual.get_ref().is_some(), expected.get_ref().is_some());
    }
}
fn fd_count() -> usize {
    fs::read_dir("/proc/self/fd").unwrap().count()
}

#[test]
fn directories_files_links_and_non_utf8_preserve_std_behavior_and_identity() {
    let root = Fixture::new();
    let directory = root.0.join("directory");
    let regular = root.0.join("regular");
    let directory_link = root.0.join("directory-link");
    let regular_link = root.0.join("regular-link");
    let raw = root.0.join(OsString::from_vec(vec![0xff, 0x80, b'\n']));
    fs::create_dir(&directory).unwrap();
    fs::create_dir(&raw).unwrap();
    fs::write(&regular, b"original bytes remain intact").unwrap();
    symlink(&directory, &directory_link).unwrap();
    symlink(&regular, &regular_link).unwrap();
    let before = fs::metadata(&regular).unwrap();
    let fds = fd_count();
    for _ in 0..64 {
        for path in [
            &root.0,
            &directory,
            &regular,
            &directory_link,
            &regular_link,
            &raw,
        ] {
            pair(path);
        }
    }
    assert_eq!(fd_count(), fds);
    let after = fs::metadata(&regular).unwrap();
    assert_eq!(
        (before.dev(), before.ino(), before.len()),
        (after.dev(), after.ino(), after.len())
    );
    assert_eq!(fs::read(&regular).unwrap(), b"original bytes remain intact");
    assert_eq!(fs::read_dir(&root.0).unwrap().count(), 5);
}

#[test]
fn empty_missing_non_directory_symlink_loop_and_permission_errors_match_std() {
    let root = Fixture::new();
    let regular = root.0.join("regular");
    fs::write(&regular, b"data").unwrap();
    let cycle = root.0.join("cycle");
    symlink(&cycle, &cycle).unwrap();
    let dangling = root.0.join("dangling");
    symlink(root.0.join("missing"), &dangling).unwrap();
    let closed = root.0.join("closed");
    fs::create_dir(&closed).unwrap();
    fs::set_permissions(&closed, fs::Permissions::from_mode(0)).unwrap();
    let fds = fd_count();
    for path in [
        PathBuf::new(),
        root.0.join("missing"),
        regular.join("child"),
        cycle,
        dangling,
        closed.clone(),
        closed.join("child"),
    ] {
        pair(&path);
    }
    fs::set_permissions(closed, fs::Permissions::from_mode(0o700)).unwrap();
    assert_eq!(fd_count(), fds);
}

#[test]
fn full_raw_path_nul_and_wide_path_errors_have_no_new_native_cap() {
    for raw in [vec![0], b"a\0tail".to_vec(), vec![0xff, 0, 0x80]] {
        pair(Path::new(&OsString::from_vec(raw)));
    }
    let wide = vec![b'x'; 17 * 1024 * 1024 + 257];
    pair(Path::new(&OsString::from_vec(wide.clone())));
    let mut nul = wide;
    nul.push(0);
    pair(Path::new(&OsString::from_vec(nul)));
}

#[test]
fn fsync_error_is_retained_and_every_acquired_descriptor_is_closed() {
    let fds = fd_count();
    for _ in 0..128 {
        pair(Path::new("/proc/self/stat"));
        pair(Path::new("/dev/null"));
    }
    assert_eq!(fd_count(), fds);
}
