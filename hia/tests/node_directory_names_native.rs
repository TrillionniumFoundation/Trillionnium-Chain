//! Native filesystem comparisons for HIA directory enumeration.
//! These tests execute only inside TRNM_DIRECTORY_NAMES_FIXTURE.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs"]
mod names;

use std::{
    ffi::OsString,
    fs, io,
    os::unix::{ffi::OsStringExt, fs::symlink},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
unsafe extern "C" {
    fn close(fd: i32) -> i32;
    fn dup(fd: i32) -> i32;
    fn dup2(old: i32, new: i32) -> i32;
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn trnm_node_directory_names_hia_v1(frame: *mut u8, len: usize, out: *mut u64) -> u64;
}
static NEXT: AtomicU64 = AtomicU64::new(0);
struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let root = PathBuf::from(std::env::var_os("TRNM_DIRECTORY_NAMES_FIXTURE").unwrap());
        assert!(root.is_absolute() && root.is_dir());
        let path = root.join(format!(
            "directory-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn actual(path: &Path) -> io::Result<Vec<Vec<u8>>> {
    let mut result = names::open(path)?
        .map(|r| r.map(OsString::into_vec))
        .collect::<io::Result<Vec<_>>>()?;
    result.sort();
    Ok(result)
}
fn expected(path: &Path) -> io::Result<Vec<Vec<u8>>> {
    let mut result = fs::read_dir(path)?
        .map(|r| r.map(|v| v.file_name().into_vec()))
        .collect::<io::Result<Vec<_>>>()?;
    result.sort();
    Ok(result)
}
fn fd_count() -> usize {
    fs::read_dir("/proc/self/fd").unwrap().count()
}
fn header(phase: u32, fd: u64) -> Vec<u8> {
    let mut frame = vec![0; 64];
    frame[..4].copy_from_slice(b"NDN1");
    frame[4..8].copy_from_slice(&phase.to_le_bytes());
    frame[8..16].copy_from_slice(&fd.to_le_bytes());
    frame
}
fn call(frame: &mut [u8]) -> (u64, [u64; 6]) {
    let mut guarded = vec![0xa7; frame.len() + 32];
    guarded[16..16 + frame.len()].copy_from_slice(frame);
    let mut out = [u64::MAX; 8];
    out[0] = 0x192837465;
    out[7] = 0x617283945;
    // SAFETY: live, disjoint guarded input/output with exact declared extents.
    let status = unsafe {
        trnm_node_directory_names_hia_v1(
            guarded.as_mut_ptr().add(16),
            frame.len(),
            out.as_mut_ptr().add(1),
        )
    };
    assert!(guarded[..16].iter().all(|&b| b == 0xa7));
    assert!(guarded[16 + frame.len()..].iter().all(|&b| b == 0xa7));
    assert_eq!(out[0], 0x192837465);
    assert_eq!(out[7], 0x617283945);
    frame.copy_from_slice(&guarded[16..16 + frame.len()]);
    (status, out[1..7].try_into().unwrap())
}
#[test]
fn empty_and_fused() {
    let fixture = Fixture::new();
    let before = fd_count();
    let mut iter = names::open(&fixture.0).unwrap();
    assert!(iter.next().is_none());
    assert!(iter.next().is_none());
    assert_eq!(fd_count(), before + 1);
    drop(iter);
    assert_eq!(fd_count(), before);
}
#[test]
fn ordinary_hidden_and_non_utf8_names_match_std() {
    let fixture = Fixture::new();
    for name in [
        b"a".as_slice(),
        b".hidden".as_slice(),
        b"...".as_slice(),
        b"..prefix".as_slice(),
        b"\xff\x80entry".as_slice(),
        "普通文件".as_bytes(),
    ] {
        fs::write(fixture.0.join(OsString::from_vec(name.to_vec())), []).unwrap();
    }
    fs::create_dir(fixture.0.join("child")).unwrap();
    symlink("absent-target", fixture.0.join("dangling-link")).unwrap();
    assert_eq!(actual(&fixture.0).unwrap(), expected(&fixture.0).unwrap());
}
#[test]
fn follows_directory_symlink_but_reports_file_and_dangling_errors() {
    let fixture = Fixture::new();
    fs::create_dir(fixture.0.join("target")).unwrap();
    fs::write(fixture.0.join("target/member"), []).unwrap();
    symlink("target", fixture.0.join("link")).unwrap();
    symlink("absent", fixture.0.join("dangling")).unwrap();
    fs::write(fixture.0.join("file"), []).unwrap();
    assert_eq!(
        actual(&fixture.0.join("link")).unwrap(),
        expected(&fixture.0.join("target")).unwrap()
    );
    for leaf in ["file", "dangling", "missing"] {
        let path = fixture.0.join(leaf);
        let before = fd_count();
        let left = names::open(&path).unwrap_err();
        let right = fs::read_dir(&path).unwrap_err();
        assert_eq!(left.raw_os_error(), right.raw_os_error());
        assert_eq!(fd_count(), before);
    }
}
#[test]
fn empty_path_and_embedded_nul_match_error_kind() {
    for path in [OsString::new(), OsString::from_vec(b"x\0y".to_vec())] {
        let path = PathBuf::from(path);
        let before = fd_count();
        let left = names::open(&path).unwrap_err();
        let right = fs::read_dir(&path).unwrap_err();
        assert_eq!(left.kind(), right.kind());
        assert_eq!(fd_count(), before);
    }
}
#[test]
fn multiple_getdents_buffers_preserve_every_name() {
    let fixture = Fixture::new();
    for index in 0..1800 {
        let name = format!("member-{index:04}-{}", "z".repeat(85));
        fs::write(fixture.0.join(name), []).unwrap();
    }
    let left = actual(&fixture.0).unwrap();
    assert_eq!(left.len(), 1800);
    assert_eq!(left, expected(&fixture.0).unwrap());
}
#[test]
fn dropping_before_and_during_iteration_releases_descriptor() {
    let fixture = Fixture::new();
    fs::write(fixture.0.join("member"), []).unwrap();
    let before = fd_count();
    for consume in [false, true] {
        let mut iter = names::open(&fixture.0).unwrap();
        assert_eq!(fd_count(), before + 1);
        if consume {
            assert_eq!(iter.next().unwrap().unwrap(), OsString::from("member"));
        }
        drop(iter);
        assert_eq!(fd_count(), before);
    }
}
#[test]
fn renamed_open_directory_remains_enumerable() {
    let fixture = Fixture::new();
    fs::create_dir(fixture.0.join("old")).unwrap();
    fs::write(fixture.0.join("old/member"), []).unwrap();
    let iter = names::open(&fixture.0.join("old")).unwrap();
    fs::rename(fixture.0.join("old"), fixture.0.join("new")).unwrap();
    let got = iter.collect::<io::Result<Vec<_>>>().unwrap();
    assert_eq!(got, [OsString::from("member")]);
}
#[test]
fn removed_empty_open_directory_is_end_of_stream() {
    let fixture = Fixture::new();
    fs::create_dir(fixture.0.join("child")).unwrap();
    let mut iter = names::open(&fixture.0.join("child")).unwrap();
    fs::remove_dir(fixture.0.join("child")).unwrap();
    assert!(iter.next().is_none());
    assert!(iter.next().is_none());
}
#[test]
fn descriptor_zero_is_owned_and_closed_once() {
    struct Restore(i32);
    impl Drop for Restore {
        fn drop(&mut self) {
            // SAFETY: saved is a duplicate owned by this test; restore fd zero.
            unsafe {
                assert_eq!(dup2(self.0, 0), 0);
                assert_eq!(close(self.0), 0);
            }
        }
    }
    let fixture = Fixture::new();
    fs::write(fixture.0.join("member"), []).unwrap();
    // SAFETY: tests are run serially in their own process, with a valid stdin.
    let saved = unsafe { dup(0) };
    assert!(saved >= 0);
    let _restore = Restore(saved);
    // SAFETY: the duplicate above retains the original stdin open description.
    assert_eq!(unsafe { close(0) }, 0);
    let mut iter = names::open(&fixture.0).unwrap();
    assert_eq!(fs::read_link("/proc/self/fd/0").unwrap(), fixture.0);
    assert_eq!(iter.next().unwrap().unwrap(), OsString::from("member"));
    drop(iter);
    // SAFETY: F_GETFD only inspects a descriptor.
    assert_eq!(unsafe { fcntl(0, 1) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
}
#[test]
fn transport_cloexec_and_close_output_contract() {
    use std::os::unix::ffi::OsStrExt;
    let fixture = Fixture::new();
    let mut frame = header(0, u64::MAX);
    frame.extend_from_slice(fixture.0.as_os_str().as_bytes());
    frame.push(0);
    let original = frame.clone();
    let (status, fields) = call(&mut frame);
    assert_eq!(status, 0);
    assert_eq!(frame, original);
    assert_eq!(fields[2..], [0, 0, 0, 0]);
    assert!((32768..=1048576).contains(&fields[1]));
    let fd = fields[0] as i32;
    // SAFETY: the successful native open returned this descriptor.
    assert_ne!(unsafe { fcntl(fd, 1) } & 1, 0);
    let mut close_frame = header(5, fields[0]);
    let before = close_frame.clone();
    assert_eq!(call(&mut close_frame), (0, [u64::MAX; 6]));
    assert_eq!(close_frame, before);
    // SAFETY: F_GETFD only inspects the now-closed descriptor.
    assert_eq!(unsafe { fcntl(fd, 1) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
}
#[test]
fn transport_bad_extent_and_magic_never_close_caller_fd() {
    let fixture = Fixture::new();
    let file = fs::File::open(&fixture.0).unwrap();
    use std::os::fd::AsRawFd;
    let fd = file.as_raw_fd();
    let mut frame = header(5, fd as u64);
    frame[0] ^= 1;
    let original = frame.clone();
    assert_eq!(call(&mut frame), (0x1_0000_0001, [u64::MAX; 6]));
    assert_eq!(frame, original);
    frame.pop();
    assert_eq!(call(&mut frame), (0x1_0000_0001, [u64::MAX; 6]));
    // SAFETY: the Rust File continues to own this valid descriptor.
    assert!(unsafe { fcntl(fd, 1) } >= 0);
}
