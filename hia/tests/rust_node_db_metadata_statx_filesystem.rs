//! Bounded native/std pathname observations; every write uses an explicit new test root.
#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_db_metadata_statx.rs"]
mod metadata;

use std::{
    env,
    ffi::{CString, OsString},
    fs::{self, File},
    io::{self, Read, Seek, SeekFrom},
    os::{
        fd::AsRawFd,
        unix::{
            ffi::{OsStrExt, OsStringExt},
            fs::{symlink, MetadataExt},
            net::UnixListener,
        },
    },
    path::{Path, PathBuf},
    sync::atomic::{AtomicU8, Ordering},
};

const CONTRACT: u64 = 0x1_0000_0001;
const NUL: u64 = 0x1_0000_0002;
const WORD_GUARD: u64 = 0x123b_9a50_f762_0d84;
const SENTINEL: u8 = 0xa7;

unsafe extern "C" {
    fn trnm_node_db_metadata_statx_hia_v1(
        input: *const u8,
        input_len: usize,
        availability: *mut u8,
        fields: *mut u64,
    ) -> u64;
    fn fcntl(fd: i32, operation: i32, ...) -> i32;
    fn mkfifo(path: *const std::ffi::c_char, mode: u32) -> i32;
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_DB_METADATA_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let path = root.join(name);
    fs::create_dir(&path).unwrap();
    path
}

fn raw_observation(path: &Path, initial: u8) -> (u64, [u64; 5], u8) {
    let bytes = path.as_os_str().as_bytes();
    let len = 33 + bytes.len();
    let mut input = vec![SENTINEL; 16 + len + 16];
    input[16..48].fill(0);
    input[16..20].copy_from_slice(b"NDM1");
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
    let mut output = [
        WORD_GUARD,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        WORD_GUARD,
    ];
    // SAFETY: Separate live input, five-word output, and atomic byte cache.
    // Guards are allocated around every span and compared after the call.
    let status = unsafe {
        trnm_node_db_metadata_statx_hia_v1(
            input.as_mut_ptr().add(16).cast_const(),
            len,
            cache[1].as_ptr(),
            output.as_mut_ptr().add(1),
        )
    };
    assert_eq!(
        input, before,
        "native changed immutable request bytes or guards"
    );
    assert_eq!(cache[0].load(Ordering::Relaxed), 0xa3);
    assert_eq!(cache[2].load(Ordering::Relaxed), 0x5c);
    assert_eq!(output[0], WORD_GUARD);
    assert_eq!(output[6], WORD_GUARD);
    if status != 0 {
        assert_eq!(&output[1..6], &[u64::MAX; 5], "error published fields");
    }
    (
        status,
        [output[1], output[2], output[3], output[4], output[5]],
        cache[1].load(Ordering::Relaxed),
    )
}

fn same_error(actual: io::Error, expected: &io::Error) {
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
}

fn compare(path: &Path) {
    let standard = fs::metadata(path);
    match (&standard, metadata::observe(path)) {
        (Ok(expected), Ok(actual)) => {
            assert_eq!(actual.is_dir(), expected.is_dir());
            assert_eq!(actual.is_symlink(), expected.file_type().is_symlink());
            assert_eq!(actual.nlink(), expected.nlink());
            assert_eq!(actual.mode(), expected.mode());
            assert_eq!(actual.dev(), expected.dev());
            assert_eq!(actual.ino(), expected.ino());
        }
        (Err(expected), Err(actual)) => same_error(actual, expected),
        (expected, actual) => panic!("native/std outcomes differ: {expected:?}; {actual:?}"),
    }
    for initial in 0..=2 {
        let (status, fields, after) = raw_observation(path, initial);
        assert!(after <= 2);
        match &standard {
            Ok(expected) => {
                assert_eq!(status, 0, "cache={initial}, path={path:?}");
                let kind = if expected.is_dir() {
                    1
                } else if expected.file_type().is_symlink() {
                    2
                } else {
                    0
                };
                assert_eq!(
                    fields,
                    [
                        u64::from(expected.mode()),
                        expected.nlink(),
                        expected.dev(),
                        expected.ino(),
                        kind
                    ]
                );
            }
            Err(expected) => {
                let actual = if status == NUL {
                    io::Error::new(
                        io::ErrorKind::InvalidInput,
                        "file name contained an unexpected NUL byte",
                    )
                } else {
                    assert!(
                        (1..=4095).contains(&status),
                        "unexpected native status {status:#x}"
                    );
                    io::Error::from_raw_os_error(status as i32)
                };
                same_error(actual, expected);
            }
        }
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
fn db_metadata_links_rename_and_descriptor_state_match_std() {
    let root = scratch("regular");
    let path = root.join("marker");
    let content = b"path metadata leaves the open descriptor alone\n";
    fs::write(&path, content).unwrap();
    let mut guard = File::open(&path).unwrap();
    guard.seek(SeekFrom::Start(3)).unwrap();
    let hard = root.join("hard");
    fs::hard_link(&path, &hard).unwrap();
    compare(&path);
    compare(&hard);
    assert_eq!(metadata::observe(&path).unwrap().nlink(), 2);
    let renamed = root.join("renamed");
    fs::rename(&path, &renamed).unwrap();
    compare(&path);
    compare(&renamed);
    compare(&hard);
    fs::remove_file(&hard).unwrap();
    compare(&renamed);
    assert_eq!(metadata::observe(&renamed).unwrap().nlink(), 1);
    assert_eq!(fs::read(&renamed).unwrap(), content);
    fs::remove_file(&renamed).unwrap();
    compare(&renamed);
    assert!(unsafe { fcntl(guard.as_raw_fd(), 1) } >= 0);
    assert_eq!(guard.stream_position().unwrap(), 3);
    let mut tail = Vec::new();
    guard.read_to_end(&mut tail).unwrap();
    assert_eq!(tail.as_slice(), &content[3..]);
}

#[test]
fn db_metadata_follows_symlinks_and_preserves_special_file_facts_match_std() {
    let root = scratch("kinds");
    let file = root.join("file");
    let hard = root.join("file-hard");
    fs::write(&file, b"target").unwrap();
    fs::hard_link(&file, &hard).unwrap();
    let directory = root.join("directory");
    fs::create_dir(&directory).unwrap();
    let fifo = root.join("fifo");
    let cpath = CString::new(fifo.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { mkfifo(cpath.as_ptr(), 0o600) }, 0);
    let socket = root.join("socket");
    // AF_UNIX limits sockaddr path length; bind relative to the explicit scratch
    // directory while all metadata observations keep using its absolute path.
    let previous = RestoreCwd(env::current_dir().unwrap());
    env::set_current_dir(&root).unwrap();
    let listener = UnixListener::bind("socket").unwrap();
    drop(previous);
    for path in [&directory, &fifo, &socket] {
        compare(path);
        let value = metadata::observe(path).unwrap();
        assert_eq!(value.is_dir(), path == &directory);
        assert!(!value.is_symlink());
    }
    let missing = root.join("missing");
    for (name, target) in [
        ("file-link", &file),
        ("directory-link", &directory),
        ("fifo-link", &fifo),
        ("socket-link", &socket),
        ("dangling", &missing),
    ] {
        let path = root.join(name);
        symlink(target, &path).unwrap();
        compare(&path);
        if target == &missing {
            assert_eq!(
                metadata::observe(&path).unwrap_err().raw_os_error(),
                Some(2)
            );
        } else {
            let actual = metadata::observe(&path).unwrap();
            let expected = metadata::observe(target).unwrap();
            assert_eq!(actual, expected, "followed target differs: {path:?}");
            assert!(!actual.is_symlink());
            assert_eq!(actual.is_dir(), target == &directory);
        }
    }
    let mut trailing = root.join("directory-link").into_os_string();
    trailing.push("/");
    compare(&PathBuf::from(trailing));
    let relative = root.join("relative-link");
    symlink("file", &relative).unwrap();
    compare(&relative);
    assert_eq!(
        metadata::observe(&relative).unwrap(),
        metadata::observe(&file).unwrap()
    );
    let relative_chain = root.join("relative-chain");
    symlink("relative-link", &relative_chain).unwrap();
    compare(&relative_chain);
    assert_eq!(
        metadata::observe(&relative_chain).unwrap(),
        metadata::observe(&file).unwrap()
    );
    let absolute_chain = root.join("absolute-chain");
    symlink(&relative_chain, &absolute_chain).unwrap();
    compare(&absolute_chain);
    assert_eq!(
        metadata::observe(&absolute_chain).unwrap(),
        metadata::observe(&file).unwrap()
    );
    let self_loop = root.join("self-loop");
    symlink("self-loop", &self_loop).unwrap();
    compare(&self_loop);
    assert_eq!(
        metadata::observe(&self_loop).unwrap_err().raw_os_error(),
        Some(40)
    );
    let first = root.join("cycle-first");
    let second = root.join("cycle-second");
    symlink("cycle-second", &first).unwrap();
    symlink("cycle-first", &second).unwrap();
    for path in [&first, &second] {
        compare(path);
        assert_eq!(
            metadata::observe(path).unwrap_err().raw_os_error(),
            Some(40)
        );
    }
    assert!(unsafe { fcntl(listener.as_raw_fd(), 1) } >= 0);
}

#[test]
fn db_metadata_raw_paths_nul_and_cache_match_std() {
    let root = scratch("paths");
    let non_utf8 = root.join(OsString::from_vec(b"marker-\xff-\xfe".to_vec()));
    let mut files = vec![root.join("short"), non_utf8];
    files.push(exact_length_path(&root, "below-stack-limit", 383));
    files.push(exact_length_path(&root, "at-stack-limit", 384));
    files.push(exact_length_path(&root, "long-path", 1024));
    for path in &files {
        fs::write(path, b"marker").unwrap();
        compare(path);
    }
    compare(&root.join("missing"));
    compare(&root.join("missing-parent").join("marker"));
    compare(&root.join("short").join("not-a-directory"));
    compare(&root.join(OsString::from_vec(vec![b'x'; 8192])));
    let original_cwd = RestoreCwd(env::current_dir().unwrap());
    env::set_current_dir(&root).unwrap();
    compare(Path::new("short"));
    compare(Path::new("./short"));
    compare(Path::new("."));
    compare(Path::new("./"));
    compare(Path::new(".///"));
    compare(Path::new("below-stack-limit/../short"));
    compare(Path::new(""));
    compare(Path::new("missing"));
    compare(Path::new(&OsString::from_vec(b"marker-\xff-\xfe".to_vec())));
    drop(original_cwd);
    for bytes in [
        b"\0".to_vec(),
        [root.as_os_str().as_bytes(), b"/prefix\0suffix"].concat(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 31]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        compare(&path);
        let error = metadata::observe(&path).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(error.raw_os_error(), None);
        assert_eq!(
            error.to_string(),
            "file name contained an unexpected NUL byte"
        );
        for cache in 0..=2 {
            let (status, fields, after) = raw_observation(&path, cache);
            assert_eq!(status, NUL);
            assert_eq!(fields, [u64::MAX; 5]);
            assert_eq!(after, cache, "NUL path changed availability");
        }
    }
    for cache in [3, 255] {
        let (status, fields, after) = raw_observation(&root.join("short"), cache);
        assert_eq!(status, CONTRACT);
        assert_eq!(fields, [u64::MAX; 5]);
        assert_eq!(after, cache);
    }
}
