//! Public Rust ABI mock only; this executable must not link the HIA or transport.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_existing_owner_lock.rs"]
mod boundary;

use boundary::OwnerLockError;
use std::{
    env,
    ffi::OsString,
    fs::{self, File},
    io,
    os::{
        fd::{AsRawFd, IntoRawFd},
        unix::ffi::OsStringExt,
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
const BUSY: u64 = 0x1_0000_0003;

unsafe extern "C" {
    fn fcntl(fd: i32, command: i32, ...) -> i32;
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn trnm_node_existing_owner_lock_hia_v1(
    request: *const u8,
    length: usize,
    output: *mut u64,
) -> u64 {
    CALLS.fetch_add(1, Ordering::SeqCst);
    let bytes = unsafe { std::slice::from_raw_parts(request, length) };
    assert!(length >= 25);
    assert_eq!(&bytes[..4], &827_082_062_u32.to_le_bytes());
    assert_eq!(&bytes[4..24], &[0; 20]);
    assert_eq!(bytes.last(), Some(&0));
    *OBSERVED.lock().unwrap() = bytes[24..length - 1].to_vec();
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
            BUSY
        }
        4 => {
            unsafe { output.sub(1).write(0) };
            CONTRACT
        }
        5 => {
            unsafe { output.add(1).write(0) };
            CONTRACT
        }
        6 => 0,
        _ => CONTRACT,
    }
}

fn scratch() -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_EXISTING_OWNER_LOCK_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let path = root.join("abi-mock");
    fs::create_dir(&path).unwrap();
    path
}

fn as_io(error: OwnerLockError) -> io::Error {
    match error {
        OwnerLockError::Io(value) => value,
        OwnerLockError::Busy => panic!("expected typed I/O error"),
    }
}

#[test]
fn typed_busy_io_status_guards_and_unique_file_transfer_are_checked() {
    let root = scratch();
    let path = root.join("owned");
    fs::write(&path, b"ABI descriptor handoff").unwrap();
    // This descriptor is only an ownership fixture. Native flock behavior is
    // tested in the separately linked real filesystem/transport executables.
    let owned = File::open(&path).unwrap().into_raw_fd();
    MODE.store(0, Ordering::SeqCst);
    DESCRIPTOR.store(owned as u64, Ordering::SeqCst);
    let received = boundary::acquire_existing(&path).unwrap();
    assert_eq!(received.as_raw_fd(), owned);
    assert_eq!(DESCRIPTOR.load(Ordering::SeqCst), u64::MAX);
    assert!(unsafe { fcntl(owned, 1) } >= 0);
    drop(received);
    assert_eq!(unsafe { fcntl(owned, 1) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    MODE.store(1, Ordering::SeqCst);
    for status in [1, 2, 4, 11, 4095] {
        STATUS.store(status, Ordering::SeqCst);
        let error = as_io(boundary::acquire_existing(&path).unwrap_err());
        assert_eq!(error.raw_os_error(), Some(status as i32));
        assert_eq!(
            error.kind(),
            io::Error::from_raw_os_error(status as i32).kind()
        );
    }
    STATUS.store(BUSY, Ordering::SeqCst);
    let busy = boundary::acquire_existing(&path).unwrap_err();
    assert!(matches!(&busy, OwnerLockError::Busy));
    assert_eq!(busy.to_string(), "WRITER_BUSY");
    assert!(std::error::Error::source(&busy).is_none());
    for status in [4096, CONTRACT, 0x1_0000_0000, 0x1_0000_0004, u64::MAX] {
        STATUS.store(status, Ordering::SeqCst);
        assert_eq!(
            as_io(boundary::acquire_existing(&path).unwrap_err()).kind(),
            io::ErrorKind::InvalidData
        );
    }
    STATUS.store(NUL, Ordering::SeqCst);
    for bytes in [
        b"a\0b".to_vec(),
        [vec![b'q'; 383], vec![0], vec![b'r'; 9]].concat(),
        [vec![b'q'; 384], vec![0], vec![b'r'; 9]].concat(),
        [vec![b'q'; 1024], vec![0], vec![b'r'; 9]].concat(),
    ] {
        let count = CALLS.load(Ordering::SeqCst);
        let input = PathBuf::from(OsString::from_vec(bytes.clone()));
        let error = as_io(boundary::acquire_existing(&input).unwrap_err());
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
    for mode in [2, 3, 4, 5, 6] {
        MODE.store(mode, Ordering::SeqCst);
        assert_eq!(
            as_io(boundary::acquire_existing(&path).unwrap_err()).kind(),
            io::ErrorKind::InvalidData
        );
        assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
    }
}
