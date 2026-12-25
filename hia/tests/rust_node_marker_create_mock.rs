//! Rust public-ABI mock only; this executable must not link HIA or transport.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_create.rs"]
mod boundary;

use std::{
    env,
    ffi::OsString,
    fs::{self, File, OpenOptions},
    io,
    os::{
        fd::{AsRawFd, IntoRawFd},
        unix::{ffi::OsStringExt, fs::OpenOptionsExt},
    },
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicU64, AtomicUsize, Ordering},
        Mutex,
    },
};

static MODE: AtomicUsize = AtomicUsize::new(0);
static STATUS: AtomicU64 = AtomicU64::new(0);
static DESCRIPTOR: AtomicU64 = AtomicU64::new(u64::MAX);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static OBSERVED: Mutex<Vec<u8>> = Mutex::new(Vec::new());
const CONTRACT: u64 = 0x1_0000_0001;
const NUL: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn fcntl(fd: i32, command: i32, ...) -> i32;
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn trnm_node_marker_create_hia_v1(
    request: *const u8,
    length: usize,
    output: *mut u64,
) -> u64 {
    CALLS.fetch_add(1, Ordering::SeqCst);
    let bytes = unsafe { std::slice::from_raw_parts(request, length) };
    assert!(length >= 17);
    assert_eq!(&bytes[..4], &826_494_286_u32.to_le_bytes());
    assert_eq!(&bytes[4..16], &[0; 12]);
    assert_eq!(bytes.last(), Some(&0));
    *OBSERVED.lock().unwrap() = bytes[16..length - 1].to_vec();
    match MODE.load(Ordering::SeqCst) {
        0 => {
            let fd = DESCRIPTOR.swap(u64::MAX, Ordering::SeqCst);
            unsafe { output.write(fd) };
            0
        }
        1 => STATUS.load(Ordering::SeqCst),
        2 => {
            unsafe { output.write(1_u64 << 32) };
            0
        }
        3 => {
            unsafe { output.write(DESCRIPTOR.load(Ordering::SeqCst)) };
            2
        }
        4 => {
            unsafe { output.sub(1).write(0) };
            CONTRACT
        }
        5 => {
            unsafe { output.add(1).write(0) };
            CONTRACT
        }
        _ => CONTRACT,
    }
}

fn scratch() -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_MARKER_CREATE_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let path = root.join("abi-mock");
    fs::create_dir(&path).unwrap();
    path
}

#[test]
fn full_width_status_guards_nul_and_unique_file_ownership_are_checked() {
    let root = scratch();
    let path = root.join("owned");
    // The mock supplies a real newly created descriptor; this is ABI evidence,
    // while the filesystem harness checks the actual HIA create operation.
    let owned = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(0xa0000)
        .open(&path)
        .unwrap()
        .into_raw_fd();
    MODE.store(0, Ordering::SeqCst);
    DESCRIPTOR.store(owned as u64, Ordering::SeqCst);
    let received = boundary::create(&path).unwrap();
    assert_eq!(received.as_raw_fd(), owned);
    assert_eq!(DESCRIPTOR.load(Ordering::SeqCst), u64::MAX);
    assert!(unsafe { fcntl(owned, 1) } >= 0);
    drop(received);
    assert_eq!(unsafe { fcntl(owned, 1) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    MODE.store(1, Ordering::SeqCst);
    for status in 1..=4095 {
        STATUS.store(status, Ordering::SeqCst);
        assert_eq!(
            boundary::create(&path).unwrap_err().raw_os_error(),
            Some(status as i32)
        );
    }
    for status in [4096, CONTRACT, 0x1_0000_0000, u64::MAX] {
        STATUS.store(status, Ordering::SeqCst);
        assert_eq!(
            boundary::create(&path).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    STATUS.store(NUL, Ordering::SeqCst);
    for bytes in [
        b"a\0b".to_vec(),
        [vec![b'q'; 384], vec![0], vec![b'r'; 9]].concat(),
    ] {
        let count = CALLS.load(Ordering::SeqCst);
        let input = PathBuf::from(OsString::from_vec(bytes.clone()));
        let error = boundary::create(&input).unwrap_err();
        assert_eq!(CALLS.load(Ordering::SeqCst), count + 1);
        assert_eq!(*OBSERVED.lock().unwrap(), bytes);
        assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(error.raw_os_error(), None);
        assert_eq!(
            error.to_string(),
            "file name contained an unexpected NUL byte"
        );
    }
    let external = File::open(&path).unwrap();
    DESCRIPTOR.store(external.as_raw_fd() as u64, Ordering::SeqCst);
    for mode in [2, 3, 4, 5] {
        MODE.store(mode, Ordering::SeqCst);
        assert_eq!(
            boundary::create(&path).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
        assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
    }
}
