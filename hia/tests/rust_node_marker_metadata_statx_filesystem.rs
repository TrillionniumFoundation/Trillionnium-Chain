//! Borrowed-descriptor comparisons with explicit statx availability states.
//!
//! These actual filesystem cases require the tested host to support statx;
//! the pure HIA cases independently cover unavailable and probe-error routes.
//!
//! This file is linked only with the dedicated metadata native objects. The
//! runner must supply a fresh, canonical, absolute external scratch directory
//! through TRNM_MARKER_METADATA_TEST_ROOT. Fixtures are retained for inspection.
//! No invalid descriptor is ever made into a Rust File.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("marker metadata filesystem tests require Linux x86_64");

#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_metadata_statx.rs"]
mod node_marker_metadata;

use std::ffi::{c_void, CString};
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::os::fd::{AsFd, AsRawFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{symlink, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU8, Ordering};

const S_IFMT: u32 = 0o170000;
const S_IFREG: u32 = 0o100000;
const S_IFDIR: u32 = 0o040000;
const S_IFIFO: u32 = 0o010000;
const S_IFSOCK: u32 = 0o140000;
const S_IFLNK: u32 = 0o120000;
const O_NONBLOCK: i32 = 0o4000;
const O_NOFOLLOW: i32 = 0o400000;
const O_PATH: i32 = 0o10000000;

unsafe extern "C" {
    fn trnm_node_marker_metadata_statx_hia_v1(fd: i32, cache: *mut u8, metadata: *mut u64) -> u64;
    fn mkfifo(path: *const std::ffi::c_char, mode: u32) -> i32;
    #[link_name = "fstat"]
    fn libc_fstat(fd: i32, buffer: *mut c_void) -> i32;
}

fn case_directory(name: &str) -> PathBuf {
    let supplied = std::env::var_os("TRNM_MARKER_METADATA_TEST_ROOT")
        .expect("TRNM_MARKER_METADATA_TEST_ROOT must name fresh external scratch");
    let root = PathBuf::from(supplied);
    assert!(root.is_absolute(), "scratch root must be absolute");
    let canonical = fs::canonicalize(&root).expect("scratch root must exist");
    assert_eq!(canonical, root, "scratch root must be canonical");
    let metadata = fs::symlink_metadata(&root).expect("read scratch root");
    assert!(metadata.is_dir(), "scratch root must be a directory");
    assert!(
        !metadata.file_type().is_symlink(),
        "scratch root is a symlink"
    );
    let case = root.join(name);
    fs::create_dir(&case).expect("case directory must not already exist");
    fs::set_permissions(&case, fs::Permissions::from_mode(0o700))
        .expect("make only this new case directory private");
    case
}

fn compare_descriptor(file: &File, label: &str) -> node_marker_metadata::MarkerMetadata {
    let descriptor = file.as_raw_fd();
    let actual = node_marker_metadata::observe(file)
        .unwrap_or_else(|error| panic!("{label}: native observation failed: {error}"));
    let expected = file
        .metadata()
        .unwrap_or_else(|error| panic!("{label}: std metadata failed: {error}"));
    assert_eq!(actual.mode(), expected.mode(), "{label}: complete mode");
    assert_eq!(
        actual.nlink(),
        expected.nlink(),
        "{label}: complete link count"
    );
    assert_eq!(file.as_raw_fd(), descriptor, "{label}: borrowed descriptor");
    for initial in 0..=2 {
        let cache = [
            AtomicU8::new(0xa7),
            AtomicU8::new(initial),
            AtomicU8::new(0x69),
        ];
        let mut words = [
            0x1234_5678_9abc_def0,
            u64::MAX,
            u64::MAX,
            0xfedc_ba98_7654_3210,
        ];
        // SAFETY: fd is borrowed, all three atomic bytes and four output words
        // remain live. The middle cache byte and two middle words are writable.
        let status = unsafe {
            trnm_node_marker_metadata_statx_hia_v1(
                descriptor,
                cache[1].as_ptr(),
                words.as_mut_ptr().add(1),
            )
        };
        assert_eq!(status, 0, "{label}: explicit cache {initial}");
        assert_eq!(&words[1..3], &[expected.mode() as u64, expected.nlink()]);
        assert_eq!(words[0], 0x1234_5678_9abc_def0);
        assert_eq!(words[3], 0xfedc_ba98_7654_3210);
        assert_eq!(cache[0].load(Ordering::Relaxed), 0xa7);
        assert_eq!(cache[2].load(Ordering::Relaxed), 0x69);
        assert_eq!(
            cache[1].load(Ordering::Relaxed),
            if initial == 2 { 2 } else { 1 }
        );
    }
    actual
}

#[test]
fn regular_file_links_rename_unlink_and_offset_match_std() {
    let root = case_directory("regular-file");
    let original = root.join("original");
    let hardlink = root.join("hardlink");
    let renamed = root.join("renamed");
    let payload = b"marker metadata retains descriptor state";
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&original)
        .expect("create regular fixture exclusively");
    file.write_all(payload).expect("write fixture");
    file.seek(SeekFrom::Start(9))
        .expect("set descriptor offset");

    let first = compare_descriptor(&file, "regular");
    assert_eq!(first.mode() & S_IFMT, S_IFREG);
    assert_eq!(first.nlink(), 1);
    assert_eq!(file.stream_position().unwrap(), 9);

    fs::set_permissions(&original, fs::Permissions::from_mode(0o640))
        .expect("change only fixture permissions");
    assert_eq!(
        compare_descriptor(&file, "permissions").mode() & 0o777,
        0o640
    );
    assert_eq!(file.stream_position().unwrap(), 9);

    fs::hard_link(&original, &hardlink).expect("add fixture hardlink");
    assert_eq!(compare_descriptor(&file, "hardlink").nlink(), 2);
    assert_eq!(file.stream_position().unwrap(), 9);

    fs::rename(&original, &renamed).expect("rename fixture path");
    assert!(!original.exists());
    assert_eq!(compare_descriptor(&file, "renamed").nlink(), 2);
    assert_eq!(file.stream_position().unwrap(), 9);

    fs::remove_file(&hardlink).expect("remove fixture hardlink");
    assert_eq!(compare_descriptor(&file, "one-link").nlink(), 1);
    fs::remove_file(&renamed).expect("unlink still-open fixture");
    assert_eq!(compare_descriptor(&file, "unlinked").nlink(), 0);
    assert_eq!(file.stream_position().unwrap(), 9);

    let mut byte = [0_u8; 1];
    file.read_exact(&mut byte)
        .expect("borrowed descriptor remains open");
    assert_eq!(byte[0], payload[9]);
    file.seek(SeekFrom::Start(0)).unwrap();
    let mut retained = Vec::new();
    file.read_to_end(&mut retained).unwrap();
    assert_eq!(retained, payload);
}

#[test]
fn descriptor_kinds_match_std_without_path_lookup() {
    let root = case_directory("descriptor-kinds");
    let directory = root.join("directory");
    fs::create_dir(&directory).expect("create directory fixture");
    let directory_file = File::open(&directory).expect("open directory descriptor");
    assert_eq!(
        compare_descriptor(&directory_file, "directory").mode() & S_IFMT,
        S_IFDIR
    );

    // A real local socket pair avoids the Unix pathname length limit. Cloning
    // its owned fd creates an independent File owner without borrowing a raw fd.
    let (socket, peer) = UnixStream::pair().expect("create local socket fixture");
    let socket_file = File::from(socket.as_fd().try_clone_to_owned().unwrap());
    assert_eq!(
        compare_descriptor(&socket_file, "socket").mode() & S_IFMT,
        S_IFSOCK
    );
    drop(peer);

    let fifo_path = root.join("fifo");
    let fifo_name = CString::new(fifo_path.as_os_str().as_bytes()).unwrap();
    // SAFETY: the NUL-terminated path is live for this call, and mode_t is u32
    // on the Linux x86_64 target required above.
    let fifo_result = unsafe { mkfifo(fifo_name.as_ptr(), 0o600) };
    assert_eq!(
        fifo_result,
        0,
        "create FIFO fixture: {}",
        io::Error::last_os_error()
    );
    let fifo = OpenOptions::new()
        .read(true)
        .custom_flags(O_NONBLOCK)
        .open(&fifo_path)
        .expect("open FIFO without waiting for a writer");
    assert_eq!(compare_descriptor(&fifo, "FIFO").mode() & S_IFMT, S_IFIFO);

    let target = root.join("target");
    let symlink_path = root.join("symlink");
    let renamed_symlink = root.join("renamed-symlink");
    let target_file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&target)
        .expect("create symlink target fixture");
    symlink("target", &symlink_path).expect("create symlink fixture");
    let symlink_file = OpenOptions::new()
        .read(true)
        .custom_flags(O_PATH | O_NOFOLLOW)
        .open(&symlink_path)
        .expect("open the symlink itself with O_PATH | O_NOFOLLOW");
    assert_eq!(
        compare_descriptor(&symlink_file, "O_PATH symlink").mode() & S_IFMT,
        S_IFLNK
    );
    fs::rename(&symlink_path, &renamed_symlink).expect("rename symlink fixture");
    fs::remove_file(&target).expect("unlink symlink target fixture");
    assert_eq!(
        compare_descriptor(&symlink_file, "dangling renamed symlink").mode() & S_IFMT,
        S_IFLNK
    );
    fs::remove_file(&renamed_symlink).expect("unlink open symlink fixture");
    let unlinked = compare_descriptor(&symlink_file, "unlinked O_PATH symlink");
    assert_eq!(unlinked.mode() & S_IFMT, S_IFLNK);
    assert_eq!(unlinked.nlink(), 0);
    assert_eq!(
        compare_descriptor(&target_file, "unlinked target descriptor").mode() & S_IFMT,
        S_IFREG
    );
}

#[test]
fn invalid_descriptors_preserve_complete_output_and_errno() {
    let _root = case_directory("invalid-descriptors");
    for descriptor in [-1_i32, i32::MIN] {
        // Do not construct File or BorrowedFd from an invalid descriptor.
        // The independently compiled C witnesses establish the 144-byte stat
        // layout used by this libc error oracle. No success result is decoded.
        let mut stat_bytes = [0xa5a5_a5a5_a5a5_a5a5_u64; 18];
        let before_stat = stat_bytes;
        // SAFETY: a negative raw descriptor is a defined libc error input; the
        // stat buffer has the witnessed size and alignment and remains live.
        let libc_result =
            unsafe { libc_fstat(descriptor, stat_bytes.as_mut_ptr().cast::<c_void>()) };
        let expected = io::Error::last_os_error();
        assert_eq!(libc_result, -1);
        assert_eq!(expected.raw_os_error(), Some(9), "libc must report EBADF");
        assert_eq!(stat_bytes, before_stat, "failed libc fstat wrote output");

        for sentinels in [
            [
                0x53a1_f802_7bc4_d90e,
                0_u64,
                u64::MAX,
                0x86d2_409f_e751_ac3b,
            ],
            [
                0x53a1_f802_7bc4_d90e,
                0x1122_3344_5566_7788,
                0x8877_6655_4433_2211,
                0x86d2_409f_e751_ac3b,
            ],
        ] {
            for initial in 0..=2 {
                let cache = AtomicU8::new(initial);
                let mut words = sentinels;
                // SAFETY: native receives a raw fd, not an owned Rust descriptor.
                // The exact two-word output is aligned and flanked by live guards.
                let status = unsafe {
                    trnm_node_marker_metadata_statx_hia_v1(
                        descriptor,
                        cache.as_ptr(),
                        words.as_mut_ptr().add(1),
                    )
                };
                assert_eq!(status, expected.raw_os_error().unwrap() as u64);
                assert_eq!(words, sentinels, "native error modified output or guards");
                assert_eq!(
                    io::Error::from_raw_os_error(status as i32).kind(),
                    expected.kind(),
                    "native error uses the standard errno conversion"
                );
                assert_eq!(
                    cache.load(Ordering::Relaxed),
                    if initial == 2 { 2 } else { 1 }
                );
            }
        }
    }
}

#[test]
fn invalid_cache_values_refuse_before_output_and_preserve_guards() {
    let file = File::open("/dev/null").unwrap();
    for invalid in 3..=u8::MAX {
        let cache = [
            AtomicU8::new(0xa7),
            AtomicU8::new(invalid),
            AtomicU8::new(0x69),
        ];
        let mut words = [0x1234_5678_9abc_def0, 0, u64::MAX, 0xfedc_ba98_7654_3210];
        let before = words;
        // SAFETY: valid borrowed fd; the invalid state byte is an ordinary
        // contract input, with live disjoint cache and metadata allocations.
        let status = unsafe {
            trnm_node_marker_metadata_statx_hia_v1(
                file.as_raw_fd(),
                cache[1].as_ptr(),
                words.as_mut_ptr().add(1),
            )
        };
        assert_eq!(status, 0x1_0000_0001);
        assert_eq!(words, before);
        assert_eq!(cache[0].load(Ordering::Relaxed), 0xa7);
        assert_eq!(cache[1].load(Ordering::Relaxed), invalid);
        assert_eq!(cache[2].load(Ordering::Relaxed), 0x69);
    }
}
