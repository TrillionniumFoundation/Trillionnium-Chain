//! Only owned filesystem entries and this process's FDs are observed.
#[path = "../../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs"]
mod adapter;
use std::{
    ffi::OsString,
    fs, io,
    os::unix::{ffi::OsStringExt, fs::symlink},
    path::PathBuf,
    sync::atomic::{AtomicUsize, Ordering},
};
static NEXT: AtomicUsize = AtomicUsize::new(0);
struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let parent = PathBuf::from(std::env::var_os("TRNM_DIRECTORY_NAMES_FIXTURE").unwrap());
        assert!(parent.is_absolute() && parent.is_dir());
        let path = parent.join(format!(
            "worker-adapter-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn text(&self) -> &str {
        self.0.to_str().unwrap()
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn fds() -> usize {
    fs::read_dir("/proc/self/fd").unwrap().count()
}
fn standard(path: &str) -> io::Result<Vec<(Vec<u8>, Vec<u8>)>> {
    let mut rows = fs::read_dir(path)?
        .map(|r| {
            r.map(|e| {
                (
                    e.file_name().into_vec(),
                    e.path().into_os_string().into_vec(),
                )
            })
        })
        .collect::<io::Result<Vec<_>>>()?;
    rows.sort();
    Ok(rows)
}
fn selected(path: &str) -> io::Result<Vec<(Vec<u8>, Vec<u8>)>> {
    let mut rows = adapter::read_dir(path)?
        .map(|r| {
            r.map(|e| {
                (
                    e.file_name().into_vec(),
                    e.path().into_os_string().into_vec(),
                )
            })
        })
        .collect::<io::Result<Vec<_>>>()?;
    rows.sort();
    Ok(rows)
}
#[test]
fn names_and_full_paths_match_std_without_encoding_or_numeric_decisions() {
    let f = Fixture::new();
    for n in [
        b"0".as_slice(),
        b"4294967295",
        b"4294967296",
        b"not-a-task",
        b".hidden",
        b"\xff",
    ] {
        fs::write(f.0.join(OsString::from_vec(n.to_vec())), []).unwrap();
    }
    let before = adapter::call_count();
    assert_eq!(selected(f.text()).unwrap(), standard(f.text()).unwrap());
    assert_eq!(adapter::call_count(), before + 1);
}
#[test]
fn original_path_spelling_and_symlink_parent_are_preserved() {
    let f = Fixture::new();
    fs::create_dir(f.0.join("target")).unwrap();
    fs::write(f.0.join("target/17"), []).unwrap();
    symlink("target", f.0.join("link")).unwrap();
    for path in [
        format!("{}/link", f.text()),
        format!("{}/./target/", f.text()),
    ] {
        assert_eq!(selected(&path).unwrap(), standard(&path).unwrap());
    }
}
#[test]
fn retained_entry_keeps_the_iterator_fd_until_its_own_drop() {
    let f = Fixture::new();
    fs::write(f.0.join("17"), []).unwrap();
    let count = fds();
    let mut iter = adapter::read_dir(f.text()).unwrap();
    let entry = iter.next().unwrap().unwrap();
    drop(iter);
    assert_eq!(fds(), count + 1);
    assert_eq!(entry.file_name(), OsString::from("17"));
    assert_eq!(entry.path(), f.0.join("17"));
    drop(entry);
    assert_eq!(fds(), count);
    let mut original = fs::read_dir(&f.0).unwrap();
    let retained = original.next().unwrap().unwrap();
    drop(original);
    assert_eq!(fds(), count + 1);
    drop(retained);
    assert_eq!(fds(), count);
}
#[test]
fn early_consumer_error_releases_the_owned_directory() {
    let f = Fixture::new();
    fs::write(f.0.join("17"), []).unwrap();
    let count = fds();
    let result = (|| -> io::Result<()> {
        for item in adapter::read_dir(f.text())? {
            let _ = item?;
            return Err(io::Error::from_raw_os_error(13));
        }
        Ok(())
    })();
    assert_eq!(result.unwrap_err().raw_os_error(), Some(13));
    assert_eq!(fds(), count);
}
#[test]
fn open_error_kind_and_errno_match_std_without_fd_claim() {
    let f = Fixture::new();
    fs::write(f.0.join("file"), []).unwrap();
    for path in [
        format!("{}/missing", f.text()),
        format!("{}/file", f.text()),
        String::new(),
        "a\0b".into(),
    ] {
        let count = fds();
        let actual = adapter::read_dir(&path).unwrap_err();
        let prior = fs::read_dir(&path).unwrap_err();
        assert_eq!(actual.kind(), prior.kind());
        assert_eq!(actual.raw_os_error(), prior.raw_os_error());
        assert_eq!(fds(), count);
    }
}
#[test]
fn disappearance_of_children_is_returned_to_the_original_caller() {
    let f = Fixture::new();
    fs::create_dir(f.0.join("7")).unwrap();
    fs::write(f.0.join("7/children"), b"3 9").unwrap();
    let count = fds();
    let mut iter = adapter::read_dir(f.text()).unwrap();
    let entry = iter.next().unwrap().unwrap();
    fs::remove_file(entry.path().join("children")).unwrap();
    let err = fs::read(entry.path().join("children")).unwrap_err();
    assert_eq!(err.kind(), io::ErrorKind::NotFound);
    drop(entry);
    drop(iter);
    assert_eq!(fds(), count);
}
