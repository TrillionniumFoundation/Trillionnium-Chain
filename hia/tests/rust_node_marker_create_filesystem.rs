//! Native/std comparisons for the exact exclusive marker-creation operation.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_create.rs"]
mod boundary;

use std::{
    env,
    ffi::{CString, OsString},
    fs::{self, File, OpenOptions},
    io::{self, Read, Seek, Write},
    os::{
        fd::AsRawFd,
        unix::{
            ffi::{OsStrExt, OsStringExt},
            fs::{symlink, FileTypeExt, MetadataExt, OpenOptionsExt},
        },
    },
    path::{Path, PathBuf},
};

const CUSTOM_FLAGS: i32 = 0xa0000;
const F_GETFD: i32 = 1;
const F_GETFL: i32 = 3;

unsafe extern "C" {
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn mkfifo(path: *const std::ffi::c_char, mode: u32) -> i32;
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_MARKER_CREATE_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let directory = root.join(name);
    fs::create_dir(&directory).unwrap();
    directory
}

fn original(path: &Path) -> io::Result<File> {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(CUSTOM_FLAGS)
        .open(path)
}

fn flags(file: &File) -> (i32, i32) {
    let status = unsafe { fcntl(file.as_raw_fd(), F_GETFL) };
    let descriptor = unsafe { fcntl(file.as_raw_fd(), F_GETFD) };
    assert!(status >= 0 && descriptor >= 0);
    (status, descriptor)
}

fn fd_count() -> usize {
    fs::read_dir("/proc/self/fd")
        .unwrap()
        .map(|row| row.unwrap())
        .count()
}

fn retained(path: &Path) -> (u64, u64, u32, u64, u64) {
    let metadata = fs::symlink_metadata(path).unwrap();
    (
        metadata.dev(),
        metadata.ino(),
        metadata.mode(),
        metadata.nlink(),
        metadata.len(),
    )
}

fn same_error(path: &Path) {
    let before = fd_count();
    let expected = original(path).unwrap_err();
    let actual = boundary::create(path).unwrap_err();
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
    assert_eq!(fd_count(), before);
}

fn exact_length_path(root: &Path, label: &str, length: usize) -> PathBuf {
    let mut directory = root.join(label);
    fs::create_dir(&directory).unwrap();
    assert!(directory.as_os_str().as_bytes().len() + 2 < length);
    while directory.as_os_str().as_bytes().len() + 1 + 240 < length {
        directory.push("d".repeat(64));
        fs::create_dir(&directory).unwrap();
    }
    let remaining = length - directory.as_os_str().as_bytes().len() - 1;
    assert!((1..=240).contains(&remaining));
    let path = directory.join("p".repeat(remaining));
    assert_eq!(path.as_os_str().as_bytes().len(), length);
    path
}

#[test]
fn fresh_exclusive_create_mode_flags_contents_offsets_and_single_close_match_std() {
    let root = scratch("regular");
    let actual_path = root.join("native-marker");
    let expected_path = root.join("std-marker");
    assert!(!actual_path.exists() && !expected_path.exists());
    let before = fd_count();
    let mut native = boundary::create(&actual_path).unwrap();
    let mut baseline = original(&expected_path).unwrap();
    assert_eq!(fd_count(), before + 2);
    assert_eq!(flags(&native), flags(&baseline));
    assert_eq!(flags(&native).0 & 3, 1);
    assert_eq!(flags(&native).0 & 0x800, 0);
    assert_ne!(flags(&native).1 & 1, 0);
    assert_eq!(native.metadata().unwrap().mode() & 0o7777, 0o600);
    assert_eq!(
        native.metadata().unwrap().mode() & 0o7777,
        baseline.metadata().unwrap().mode() & 0o7777
    );
    assert_eq!(native.metadata().unwrap().len(), 0);
    assert_eq!(baseline.metadata().unwrap().len(), 0);
    assert_eq!(native.stream_position().unwrap(), 0);
    assert_eq!(baseline.stream_position().unwrap(), 0);
    let content = b"initializing marker bytes\n";
    native.write_all(content).unwrap();
    baseline.write_all(content).unwrap();
    assert_eq!(native.stream_position().unwrap(), content.len() as u64);
    assert_eq!(
        native.stream_position().unwrap(),
        baseline.stream_position().unwrap()
    );
    let mut one = [0_u8; 1];
    assert_eq!(native.read(&mut one).unwrap_err().raw_os_error(), Some(9));
    assert_eq!(baseline.read(&mut one).unwrap_err().raw_os_error(), Some(9));
    assert_eq!(fs::read(&actual_path).unwrap(), content);
    assert_eq!(fs::read(&expected_path).unwrap(), content);

    // Only the first creation succeeds. Later calls must neither truncate nor
    // replace the original inode and must not retain an extra descriptor.
    let existing = retained(&actual_path);
    let open_count = fd_count();
    for _ in 0..16 {
        same_error(&actual_path);
        assert_eq!(retained(&actual_path), existing);
        assert_eq!(fs::read(&actual_path).unwrap(), content);
        assert_eq!(fd_count(), open_count);
    }
    same_error(&expected_path);
    let owned = native.as_raw_fd();
    let external = baseline.as_raw_fd();
    assert_ne!(owned, external);
    drop(native);
    assert_eq!(unsafe { fcntl(owned, F_GETFD) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    assert!(unsafe { fcntl(external, F_GETFD) } >= 0);
    drop(baseline);
    assert_eq!(fd_count(), before);
    assert_eq!(fs::read(&actual_path).unwrap(), content);
    assert_eq!(fs::read(&expected_path).unwrap(), content);
}

#[test]
fn non_utf8_empty_nul_and_threshold_paths_match_std_creation() {
    let root = scratch("paths");
    let non_utf8 = root.join(OsString::from_vec(b"marker-\xff-\xfe".to_vec()));
    let mut paths = vec![non_utf8, root.join("short")];
    paths.push(exact_length_path(&root, "below-stack-limit", 383));
    paths.push(exact_length_path(&root, "at-stack-limit", 384));
    paths.push(exact_length_path(&root, "long-path", 1024));
    for (index, path) in paths.iter().enumerate() {
        let input = path.as_os_str().as_bytes().to_vec();
        let contents = format!("path-{index}-content");
        let before = fd_count();
        assert!(!path.exists());
        let mut actual = boundary::create(path).unwrap();
        let native_flags = flags(&actual);
        let native_mode = actual.metadata().unwrap().mode() & 0o7777;
        assert_eq!(actual.stream_position().unwrap(), 0);
        actual.write_all(contents.as_bytes()).unwrap();
        let native_position = actual.stream_position().unwrap();
        let native_length = actual.metadata().unwrap().len();
        drop(actual);
        assert_eq!(fs::read(path).unwrap(), contents.as_bytes());
        // Both operations see a fresh pathname; removing only the successfully
        // created test fixture is not a production failure-cleanup operation.
        fs::remove_file(path).unwrap();
        let mut expected = original(path).unwrap();
        assert_eq!(flags(&expected), native_flags);
        assert_eq!(expected.metadata().unwrap().mode() & 0o7777, native_mode);
        assert_eq!(expected.stream_position().unwrap(), 0);
        expected.write_all(contents.as_bytes()).unwrap();
        assert_eq!(expected.stream_position().unwrap(), native_position);
        assert_eq!(expected.metadata().unwrap().len(), native_length);
        drop(expected);
        assert_eq!(fs::read(path).unwrap(), contents.as_bytes());
        assert_eq!(fd_count(), before);
        assert_eq!(path.as_os_str().as_bytes(), input);
    }
    same_error(Path::new(""));
    same_error(&root.join("missing-parent").join("marker"));
    same_error(&root.join(OsString::from_vec(vec![b'x'; 8192])));
    let prefix = root.join("prefix");
    assert!(!prefix.exists());
    for bytes in [
        b"\0".to_vec(),
        [root.as_os_str().as_bytes(), b"/prefix\0suffix"].concat(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 17]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        let before = fd_count();
        let actual = boundary::create(&path).unwrap_err();
        assert_eq!(actual.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(actual.raw_os_error(), None);
        assert_eq!(
            actual.to_string(),
            "file name contained an unexpected NUL byte"
        );
        same_error(&path);
        assert_eq!(fd_count(), before);
        assert!(!prefix.exists());
    }
}

#[test]
fn existing_file_directory_symlinks_and_fifo_are_preserved_on_exclusive_failure() {
    let root = scratch("existing");
    let regular = root.join("regular");
    let content = b"must not be replaced or truncated";
    fs::write(&regular, content).unwrap();
    let directory = root.join("directory");
    fs::create_dir(&directory).unwrap();
    fs::write(directory.join("sentinel"), b"directory remains").unwrap();
    let link = root.join("link");
    symlink(&regular, &link).unwrap();
    let dangling = root.join("dangling");
    let absent_target = root.join("absent-target");
    symlink(&absent_target, &dangling).unwrap();
    let fifo = root.join("fifo");
    let cpath = CString::new(fifo.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { mkfifo(cpath.as_ptr(), 0o600) }, 0);
    assert!(fs::symlink_metadata(&fifo).unwrap().file_type().is_fifo());
    let link_target = fs::read_link(&link).unwrap();
    let dangling_target = fs::read_link(&dangling).unwrap();
    for path in [&regular, &directory, &link, &dangling, &fifo] {
        let before = retained(path);
        same_error(path);
        assert_eq!(retained(path), before);
    }
    assert_eq!(fs::read(&regular).unwrap(), content);
    assert_eq!(
        fs::read(directory.join("sentinel")).unwrap(),
        b"directory remains"
    );
    assert_eq!(fs::read_link(&link).unwrap(), link_target);
    assert_eq!(fs::read_link(&dangling).unwrap(), dangling_target);
    assert!(!absent_target.exists());
    assert!(fs::symlink_metadata(&fifo).unwrap().file_type().is_fifo());
}
