//! Native/std comparisons for this exact marker-opening configuration.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_open.rs"]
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
            fs::{symlink, OpenOptionsExt},
        },
    },
    path::{Path, PathBuf},
};

const FLAGS: i32 = 0xa0800;
const F_GETFD: i32 = 1;
const F_GETFL: i32 = 3;

unsafe extern "C" {
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn mkfifo(path: *const std::ffi::c_char, mode: u32) -> i32;
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_MARKER_OPEN_TEST_ROOT").expect("explicit external test root"),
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
    OpenOptions::new().read(true).custom_flags(FLAGS).open(path)
}

fn flags(file: &File) -> (i32, i32) {
    let status = unsafe { fcntl(file.as_raw_fd(), F_GETFL) };
    let descriptor = unsafe { fcntl(file.as_raw_fd(), F_GETFD) };
    assert!(status >= 0 && descriptor >= 0);
    (status, descriptor)
}

fn same_error(path: &Path) {
    let expected = original(path).unwrap_err();
    let actual = boundary::open(path).unwrap_err();
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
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
fn regular_file_content_flags_offsets_and_single_close_match_std() {
    let root = scratch("regular");
    let path = root.join("marker");
    let content = b"initializing marker bytes\n";
    fs::write(&path, content).unwrap();
    let mut native = boundary::open(&path).unwrap();
    let mut baseline = original(&path).unwrap();
    assert_eq!(flags(&native), flags(&baseline));
    assert_eq!(flags(&native).0 & 3, 0);
    assert_ne!(flags(&native).0 & 0x800, 0);
    assert_ne!(flags(&native).1 & 1, 0);
    assert_eq!(native.stream_position().unwrap(), 0);
    assert_eq!(baseline.stream_position().unwrap(), 0);
    let mut left = [0; 5];
    let mut right = [0; 5];
    native.read_exact(&mut left).unwrap();
    baseline.read_exact(&mut right).unwrap();
    assert_eq!(left, right);
    assert_eq!(
        native.stream_position().unwrap(),
        baseline.stream_position().unwrap()
    );
    assert_eq!(native.write_all(b"x").unwrap_err().raw_os_error(), Some(9));
    assert_eq!(
        baseline.write_all(b"x").unwrap_err().raw_os_error(),
        Some(9)
    );
    let renamed = root.join("renamed");
    fs::rename(&path, &renamed).unwrap();
    fs::remove_file(&renamed).unwrap();
    let mut native_tail = Vec::new();
    let mut baseline_tail = Vec::new();
    native.read_to_end(&mut native_tail).unwrap();
    baseline.read_to_end(&mut baseline_tail).unwrap();
    assert_eq!(native_tail, baseline_tail);
    let owned = native.as_raw_fd();
    let external = baseline.as_raw_fd();
    assert_ne!(owned, external);
    drop(native);
    assert_eq!(unsafe { fcntl(owned, F_GETFD) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    assert!(unsafe { fcntl(external, F_GETFD) } >= 0);
}

#[test]
fn non_utf8_short_long_missing_and_nul_paths_match_std() {
    let root = scratch("paths");
    let non_utf8 = root.join(OsString::from_vec(b"marker-\xff-\xfe".to_vec()));
    let mut paths = vec![non_utf8, root.join("short")];
    paths.push(exact_length_path(&root, "below-stack-limit", 383));
    paths.push(exact_length_path(&root, "at-stack-limit", 384));
    paths.push(exact_length_path(&root, "long-path", 1024));
    for (index, path) in paths.iter().enumerate() {
        let bytes = format!("path-{index}-content");
        fs::write(path, bytes.as_bytes()).unwrap();
        let mut actual = boundary::open(path).unwrap();
        let mut expected = original(path).unwrap();
        assert_eq!(flags(&actual), flags(&expected));
        let mut actual_content = Vec::new();
        let mut expected_content = Vec::new();
        actual.read_to_end(&mut actual_content).unwrap();
        expected.read_to_end(&mut expected_content).unwrap();
        assert_eq!(actual_content, expected_content);
    }
    same_error(Path::new(""));
    same_error(&root.join("missing"));
    same_error(&root.join("missing-parent").join("marker"));
    same_error(&root.join(OsString::from_vec(vec![b'x'; 8192])));
    for bytes in [
        b"\0".to_vec(),
        [root.as_os_str().as_bytes(), b"/prefix\0suffix"].concat(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 17]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        let actual = boundary::open(&path).unwrap_err();
        assert_eq!(actual.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(actual.raw_os_error(), None);
        assert_eq!(
            actual.to_string(),
            "file name contained an unexpected NUL byte"
        );
        same_error(&path);
    }
}

#[test]
fn directory_symlink_and_fifo_obey_the_original_flags() {
    let root = scratch("special");
    let directory = root.join("directory");
    fs::create_dir(&directory).unwrap();
    let actual_directory = boundary::open(&directory).unwrap();
    let expected_directory = original(&directory).unwrap();
    assert!(actual_directory.metadata().unwrap().is_dir());
    assert_eq!(flags(&actual_directory), flags(&expected_directory));
    let regular = root.join("regular");
    fs::write(&regular, b"marker").unwrap();
    let link = root.join("link");
    symlink(&regular, &link).unwrap();
    same_error(&link);
    let dangling = root.join("dangling");
    symlink(root.join("absent"), &dangling).unwrap();
    same_error(&dangling);
    let fifo = root.join("fifo");
    let cpath = CString::new(fifo.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { mkfifo(cpath.as_ptr(), 0o600) }, 0);
    let mut actual_fifo = boundary::open(&fifo).unwrap();
    let mut expected_fifo = original(&fifo).unwrap();
    assert_eq!(flags(&actual_fifo), flags(&expected_fifo));
    assert_ne!(flags(&actual_fifo).0 & 0x800, 0);
    let mut one = [0; 1];
    assert_eq!(actual_fifo.read(&mut one).unwrap(), 0);
    assert_eq!(expected_fifo.read(&mut one).unwrap(), 0);
}
