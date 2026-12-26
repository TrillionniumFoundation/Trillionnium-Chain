//! Actual borrowed-fd comparisons; each cache state also reaches the raw ABI.
//! The runner supplies a fresh external TRNM_OWNER_METADATA_TEST_ROOT directory.
#![deny(warnings)]

#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_metadata_statx.rs"]
mod node_owner_metadata;

use std::ffi::c_void;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::os::fd::{AsFd, AsRawFd};
use std::os::unix::fs::{symlink, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU8, Ordering};

unsafe extern "C" {
    fn trnm_node_owner_metadata_statx_hia_v1(fd: i32, cache: *mut u8, words: *mut u64) -> u64;
    fn flock(fd: i32, operation: i32) -> i32;
    #[link_name = "fstat"]
    fn libc_fstat(fd: i32, buffer: *mut c_void) -> i32;
}

fn directory(name: &str) -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("TRNM_OWNER_METADATA_TEST_ROOT").expect("fresh external scratch required"),
    );
    assert!(root.is_absolute());
    assert_eq!(fs::canonicalize(&root).unwrap(), root);
    let root_meta = fs::symlink_metadata(&root).unwrap();
    assert!(root_meta.is_dir() && !root_meta.file_type().is_symlink());
    let path = root.join(name);
    fs::create_dir(&path).unwrap();
    fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
    path
}

fn compare(file: &File) -> (u64, u64) {
    let fd = file.as_raw_fd();
    let expected = file.metadata().unwrap();
    let native = node_owner_metadata::observe(file).unwrap();
    let identity = (expected.dev(), expected.ino());
    assert_eq!((native.dev(), native.ino()), identity);
    assert_eq!(file.as_raw_fd(), fd);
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
        // SAFETY: A live borrowed fd, one atomic byte and two aligned output
        // words are disjoint and valid. Adjacent guards are outside writable spans.
        let status = unsafe {
            trnm_node_owner_metadata_statx_hia_v1(fd, cache[1].as_ptr(), words.as_mut_ptr().add(1))
        };
        assert_eq!(status, 0, "cache {initial}");
        assert_eq!((words[1], words[2]), identity);
        assert_eq!(words[0], 0x1234_5678_9abc_def0);
        assert_eq!(words[3], 0xfedc_ba98_7654_3210);
        assert_eq!(cache[0].load(Ordering::Relaxed), 0xa7);
        assert_eq!(cache[2].load(Ordering::Relaxed), 0x69);
        assert_eq!(
            cache[1].load(Ordering::Relaxed),
            if initial == 2 { 2 } else { 1 }
        );
    }
    identity
}

#[test]
fn held_identity_survives_named_replacement_unlink_and_preserves_owner_state() {
    let root = directory("held-and-named");
    let named = root.join("owner.lock");
    let retained = root.join("retained-owner.lock");
    let hardlink = root.join("hardlink-owner.lock");
    let payload = b"owner metadata preserves a borrowed live descriptor";
    let mut held = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&named)
        .unwrap();
    held.write_all(payload).unwrap();
    held.seek(SeekFrom::Start(9)).unwrap();
    // SAFETY: flock acts on a valid test-owned descriptor; the leaf never locks it.
    assert_eq!(unsafe { flock(held.as_raw_fd(), 2 | 4) }, 0);
    let first = compare(&held);
    assert_eq!(held.stream_position().unwrap(), 9);

    let competing = File::open(&named).unwrap();
    // SAFETY: This separate test-owned fd is valid. The existing lock must remain.
    assert_eq!(unsafe { flock(competing.as_raw_fd(), 2 | 4) }, -1);
    assert_eq!(io::Error::last_os_error().kind(), io::ErrorKind::WouldBlock);
    drop(competing);
    fs::hard_link(&named, &hardlink).unwrap();
    assert_eq!(compare(&held), first);
    fs::remove_file(&hardlink).unwrap();

    fs::rename(&named, &retained).unwrap();
    let replacement = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&named)
        .unwrap();
    let replacement_meta = replacement.metadata().unwrap();
    assert_ne!((replacement_meta.dev(), replacement_meta.ino()), first);
    assert_eq!(compare(&held), first);
    assert_eq!(held.stream_position().unwrap(), 9);

    let old_competing = File::open(&retained).unwrap();
    // SAFETY: The renamed original inode retains the same owner lock.
    assert_eq!(unsafe { flock(old_competing.as_raw_fd(), 2 | 4) }, -1);
    assert_eq!(io::Error::last_os_error().kind(), io::ErrorKind::WouldBlock);
    drop(old_competing);
    fs::remove_file(&retained).unwrap();
    assert_eq!(held.metadata().unwrap().nlink(), 0);
    assert_eq!(compare(&held), first);
    assert_eq!(held.stream_position().unwrap(), 9);
    let mut byte = [0_u8; 1];
    held.read_exact(&mut byte).unwrap();
    assert_eq!(byte[0], payload[9]);
    assert_eq!(fs::metadata(&named).unwrap().ino(), replacement_meta.ino());
}

#[test]
fn descriptor_kinds_and_raw_failures_add_no_policy_or_output_mutation() {
    let root = directory("descriptor-kinds-and-errors");
    compare(&File::open(&root).unwrap());
    compare(&File::open("/dev/null").unwrap());
    let (socket, peer) = UnixStream::pair().unwrap();
    let socket_file = File::from(socket.as_fd().try_clone_to_owned().unwrap());
    compare(&socket_file);
    drop(peer);

    let target = root.join("target");
    fs::write(&target, b"target").unwrap();
    let link = root.join("link");
    symlink("target", &link).unwrap();
    let link_metadata = fs::symlink_metadata(&link).unwrap();
    let link_fd = OpenOptions::new()
        .read(true)
        .custom_flags(0o10000000 | 0o400000)
        .open(&link)
        .unwrap();
    let link_identity = (link_metadata.dev(), link_metadata.ino());
    assert_eq!(compare(&link_fd), link_identity);
    fs::remove_file(&target).unwrap();
    fs::remove_file(&link).unwrap();
    assert_eq!(compare(&link_fd), link_identity);

    for fd in [-1_i32, i32::MIN] {
        let mut buffer = [0xa5a5_a5a5_a5a5_a5a5_u64; 18];
        let before = buffer;
        // SAFETY: Negative raw fds are defined error inputs; no invalid File is
        // constructed. The x86-64 stat buffer is 144 bytes and sufficiently aligned.
        assert_eq!(
            unsafe { libc_fstat(fd, buffer.as_mut_ptr().cast::<c_void>()) },
            -1
        );
        let expected = io::Error::last_os_error();
        assert_eq!(expected.raw_os_error(), Some(9));
        assert_eq!(buffer, before);
        for initial in 0..=2 {
            let cache = AtomicU8::new(initial);
            let mut words = [0x1122_3344_5566_7788, 0, u64::MAX, 0x8877_6655_4433_2211];
            let before_words = words;
            // SAFETY: The ABI accepts raw fd error inputs and valid disjoint spans.
            let status = unsafe {
                trnm_node_owner_metadata_statx_hia_v1(fd, cache.as_ptr(), words.as_mut_ptr().add(1))
            };
            assert_eq!(status, 9);
            assert_eq!(words, before_words);
            assert_eq!(
                io::Error::from_raw_os_error(status as i32).kind(),
                expected.kind()
            );
        }
    }
    let file = File::open("/dev/null").unwrap();
    for invalid in [3, u8::MAX] {
        let cache = AtomicU8::new(invalid);
        let mut words = [0x1122_3344_5566_7788, 0, u64::MAX, 0x8877_6655_4433_2211];
        let before = words;
        // SAFETY: Invalid cache states are ordinary ABI contract inputs, not invalid pointers.
        let status = unsafe {
            trnm_node_owner_metadata_statx_hia_v1(
                file.as_raw_fd(),
                cache.as_ptr(),
                words.as_mut_ptr().add(1),
            )
        };
        assert_eq!(status, 0x1_0000_0001);
        assert_eq!(cache.load(Ordering::Relaxed), invalid);
        assert_eq!(words, before);
    }
}
