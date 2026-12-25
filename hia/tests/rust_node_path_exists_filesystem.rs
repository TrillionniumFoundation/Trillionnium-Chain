//! Bounded follow-symlink existence comparisons under an explicit new scratch root.
#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs"]
mod exists;

use std::{
    env,
    ffi::{CString, OsString},
    fs::{self, File},
    io::{Read, Seek, SeekFrom},
    os::{
        fd::AsRawFd,
        unix::{
            ffi::{OsStrExt, OsStringExt},
            fs::symlink,
            net::UnixListener,
        },
    },
    path::{Path, PathBuf},
    sync::atomic::{AtomicU8, Ordering},
};

const CONTRACT: u64 = 0x1_0000_0001;
const WORD_GUARD: u64 = 0x123b_9a50_f762_0d84;
const SENTINEL: u8 = 0xa7;

unsafe extern "C" {
    fn trnm_node_path_exists_hia_v1(
        input: *const u8,
        input_len: usize,
        availability: *mut u8,
        result: *mut u64,
    ) -> u64;
    fn fcntl(fd: i32, operation: i32, ...) -> i32;
    fn mkfifo(path: *const std::ffi::c_char, mode: u32) -> i32;
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_PATH_EXISTS_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let path = root.join(name);
    fs::create_dir(&path).unwrap();
    path
}

fn raw_observation(path: &Path, initial: u8) -> (u64, u64, u8) {
    let bytes = path.as_os_str().as_bytes();
    let len = 33 + bytes.len();
    let mut input = vec![SENTINEL; 16 + len + 16];
    input[16..48].fill(0);
    input[16..20].copy_from_slice(b"NPE1");
    input[24..28].copy_from_slice(&u32::from(initial).to_le_bytes());
    input[28..32].copy_from_slice(&u32::from(initial).to_le_bytes());
    input[48..48 + bytes.len()].copy_from_slice(bytes);
    input[48 + bytes.len()] = 0;
    let before = input.clone();
    let cache = [
        AtomicU8::new(0xa3),
        AtomicU8::new(initial),
        AtomicU8::new(0x5c),
    ];
    let mut output = [WORD_GUARD, u64::MAX, WORD_GUARD];
    // SAFETY: Separate live input, one-word output and atomic byte cache.
    // Guards surround each span; native owns no descriptor.
    let status = unsafe {
        trnm_node_path_exists_hia_v1(
            input.as_ptr().add(16),
            len,
            cache[1].as_ptr(),
            output.as_mut_ptr().add(1),
        )
    };
    assert_eq!(input, before);
    assert_eq!(cache[0].load(Ordering::Relaxed), 0xa3);
    assert_eq!(cache[2].load(Ordering::Relaxed), 0x5c);
    assert_eq!(output[0], WORD_GUARD);
    assert_eq!(output[2], WORD_GUARD);
    if status != 0 {
        assert_eq!(output[1], u64::MAX, "contract failure published output");
    }
    (status, output[1], cache[1].load(Ordering::Relaxed))
}

fn compare(path: &Path) {
    let standard = path.exists();
    assert_eq!(exists::exists(path).unwrap(), standard, "{path:?}");
    for initial in 0..=2 {
        let (status, value, after) = raw_observation(path, initial);
        assert_eq!(status, 0, "cache={initial}, path={path:?}");
        assert_eq!(value, u64::from(standard));
        assert!(after <= 2);
    }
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

struct RestoreCwd(PathBuf);
impl Drop for RestoreCwd {
    fn drop(&mut self) {
        env::set_current_dir(&self.0).expect("restore original cwd");
    }
}

#[test]
fn regular_paths_rename_unlink_and_open_descriptor_are_preserved() {
    let root = scratch("regular");
    let path = root.join("marker");
    let content = b"exists does not read or alter the open descriptor\n";
    fs::write(&path, content).unwrap();
    let mut guard = File::open(&path).unwrap();
    guard.seek(SeekFrom::Start(3)).unwrap();
    let hard = root.join("hard");
    fs::hard_link(&path, &hard).unwrap();
    compare(&path);
    compare(&hard);
    assert!(exists::exists(&path).unwrap());
    let renamed = root.join("renamed");
    fs::rename(&path, &renamed).unwrap();
    compare(&path);
    compare(&renamed);
    compare(&hard);
    assert!(!exists::exists(&path).unwrap());
    fs::remove_file(&hard).unwrap();
    compare(&renamed);
    assert_eq!(fs::read(&renamed).unwrap(), content);
    fs::remove_file(&renamed).unwrap();
    compare(&renamed);
    assert!(!exists::exists(&renamed).unwrap());
    assert!(unsafe { fcntl(guard.as_raw_fd(), 1) } >= 0);
    assert_eq!(guard.stream_position().unwrap(), 3);
    let mut tail = Vec::new();
    guard.read_to_end(&mut tail).unwrap();
    assert_eq!(tail.as_slice(), &content[3..]);
}

#[test]
fn symlinks_follow_targets_and_dangling_loops_are_false() {
    let root = scratch("kinds");
    let file = root.join("file");
    fs::write(&file, b"target").unwrap();
    let directory = root.join("directory");
    fs::create_dir(&directory).unwrap();
    fs::write(directory.join("child"), b"child").unwrap();
    let fifo = root.join("fifo");
    let cpath = CString::new(fifo.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { mkfifo(cpath.as_ptr(), 0o600) }, 0);
    let socket = root.join("socket");
    // Bind relative to the explicit root to respect sockaddr_un path limits.
    let previous = RestoreCwd(env::current_dir().unwrap());
    env::set_current_dir(&root).unwrap();
    let listener = UnixListener::bind("socket").unwrap();
    drop(previous);
    for path in [&file, &directory, &fifo, &socket] {
        compare(path);
        assert!(exists::exists(path).unwrap());
    }
    for (name, target) in [
        ("file-link", &file),
        ("directory-link", &directory),
        ("fifo-link", &fifo),
        ("socket-link", &socket),
    ] {
        let path = root.join(name);
        symlink(target, &path).unwrap();
        compare(&path);
        assert!(exists::exists(&path).unwrap());
    }
    let dangling = root.join("dangling");
    symlink(root.join("missing"), &dangling).unwrap();
    assert!(fs::symlink_metadata(&dangling).is_ok());
    compare(&dangling);
    assert!(!exists::exists(&dangling).unwrap());
    let loop_a = root.join("loop-a");
    let loop_b = root.join("loop-b");
    symlink("loop-b", &loop_a).unwrap();
    symlink("loop-a", &loop_b).unwrap();
    for path in [&loop_a, &loop_b] {
        compare(path);
        assert!(!exists::exists(path).unwrap());
    }
    let relative = root.join("relative-link");
    symlink("file", &relative).unwrap();
    compare(&relative);
    assert!(exists::exists(&relative).unwrap());
    let intermediate = root.join("directory-link").join("child");
    compare(&intermediate);
    assert!(exists::exists(&intermediate).unwrap());
    for (path, expected) in [(directory, true), (file, false)] {
        let mut trailing = path.into_os_string();
        trailing.push("/");
        let path = PathBuf::from(trailing);
        compare(&path);
        assert_eq!(exists::exists(&path).unwrap(), expected);
    }
    assert!(unsafe { fcntl(listener.as_raw_fd(), 1) } >= 0);
}

#[test]
fn byte_paths_long_paths_nul_errors_and_cache_refusals_are_exact() {
    let root = scratch("paths");
    let non_utf8 = root.join(OsString::from_vec(b"marker-\xff-\xfe".to_vec()));
    let mut files = vec![root.join("short"), non_utf8];
    files.push(exact_length_path(&root, "below-stack", 383));
    files.push(exact_length_path(&root, "at-stack", 384));
    files.push(exact_length_path(&root, "long-path", 1024));
    for path in &files {
        fs::write(path, b"marker").unwrap();
        compare(path);
        assert!(exists::exists(path).unwrap());
    }
    for path in [
        root.join("missing"),
        root.join("missing-parent").join("marker"),
        root.join("short").join("not-a-directory"),
        root.join(OsString::from_vec(vec![b'x'; 8192])),
    ] {
        compare(&path);
        assert!(!exists::exists(&path).unwrap());
    }
    let previous = RestoreCwd(env::current_dir().unwrap());
    env::set_current_dir(&root).unwrap();
    compare(Path::new("short"));
    compare(Path::new("./short"));
    compare(Path::new(""));
    compare(Path::new("missing"));
    compare(Path::new(&OsString::from_vec(b"marker-\xff-\xfe".to_vec())));
    drop(previous);
    for bytes in [
        b"\0".to_vec(),
        [root.as_os_str().as_bytes(), b"/prefix\0suffix"].concat(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 31]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        compare(&path);
        assert!(!exists::exists(&path).unwrap());
        for cache in 0..=2 {
            let (status, value, after) = raw_observation(&path, cache);
            assert_eq!(status, 0);
            assert_eq!(value, 0);
            assert_eq!(after, cache, "NUL path changed availability");
        }
    }
    for cache in [3, 255] {
        let (status, value, after) = raw_observation(&root.join("short"), cache);
        assert_eq!(status, CONTRACT);
        assert_eq!(value, u64::MAX);
        assert_eq!(after, cache);
    }
}
