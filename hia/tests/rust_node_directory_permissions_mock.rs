//! Typed status/encoding boundary only; no HIA or transport object is linked.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs"]
mod boundary;

use std::{
    ffi::OsStr,
    io,
    os::unix::ffi::OsStrExt,
    path::Path,
    sync::{
        atomic::{AtomicU64, Ordering},
        Mutex,
    },
};

static STATUS: AtomicU64 = AtomicU64::new(0);
static LAST: Mutex<Vec<u8>> = Mutex::new(Vec::new());

#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_permissions_hia_v1(
    request: *const u8,
    length: usize,
) -> u64 {
    assert!(!request.is_null());
    assert!(length >= 17);
    // This mock reads the immutable request. It never writes through a const
    // pointer, constructs an FD or invokes a filesystem operation.
    let bytes = unsafe { std::slice::from_raw_parts(request, length) };
    *LAST.lock().unwrap() = bytes.to_vec();
    STATUS.load(Ordering::SeqCst)
}

#[test]
fn permissions_bridge_preserves_full_width_status_and_encoding() {
    for path in [
        Vec::new(),
        vec![b'a'],
        vec![0xff],
        vec![b'x'; 383],
        vec![b'y'; 384],
        vec![b'z'; 1024],
        b"prefix\0suffix".to_vec(),
    ] {
        STATUS.store(0, Ordering::SeqCst);
        boundary::set_mode_0700(Path::new(OsStr::from_bytes(&path))).unwrap();
        let mut expected = Vec::from(827_343_950_u32.to_le_bytes());
        expected.extend_from_slice(&[0; 12]);
        expected.extend_from_slice(&path);
        expected.push(0);
        assert_eq!(*LAST.lock().unwrap(), expected);
    }
    let path = Path::new("mocked");
    for errno in 1..=4095_u64 {
        STATUS.store(errno, Ordering::SeqCst);
        let error = boundary::set_mode_0700(path).unwrap_err();
        let expected = io::Error::from_raw_os_error(errno as i32);
        assert_eq!(error.raw_os_error(), Some(errno as i32));
        assert_eq!(error.kind(), expected.kind());
        assert_eq!(error.to_string(), expected.to_string());
    }
    STATUS.store(0x1_0000_0002, Ordering::SeqCst);
    let error = boundary::set_mode_0700(path).unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
    assert_eq!(error.raw_os_error(), None);
    assert_eq!(
        error.to_string(),
        "file name contained an unexpected NUL byte"
    );
    for status in [
        4096,
        1_u64 << 32,
        0x1_0000_0001,
        0x1_0000_0003,
        0x1_0000_0004,
        0x1_ffff_ffff,
        1_u64 << 63,
        u64::MAX,
    ] {
        STATUS.store(status, Ordering::SeqCst);
        let error = boundary::set_mode_0700(path).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(error.raw_os_error(), None);
    }
    STATUS.store(0, Ordering::SeqCst);
    boundary::set_mode_0700(path).unwrap();
}
