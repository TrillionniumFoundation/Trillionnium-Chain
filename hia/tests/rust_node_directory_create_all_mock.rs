//! Checked Rust ABI tests. This binary links a public mock, never native/HIA.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs"]
mod selected;
use std::{
    ffi::OsStr,
    io,
    os::unix::ffi::OsStrExt,
    path::Path,
    sync::atomic::{AtomicPtr, AtomicU64, AtomicUsize, Ordering},
};
static STATUS: AtomicU64 = AtomicU64::new(0);
static DAMAGE: AtomicUsize = AtomicUsize::new(0);
static LAST_CACHE: AtomicPtr<u8> = AtomicPtr::new(std::ptr::null_mut());
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_create_all_hia_v1(
    input: *mut u8,
    length: usize,
    availability: *mut u8,
) -> u64 {
    assert!(length >= 97);
    assert!(!input.is_null());
    assert!(!availability.is_null());
    LAST_CACHE.store(availability, Ordering::Relaxed);
    // The test writes only inside the actual owned allocation. Prefix/suffix
    // guards deliberately exceed the narrower advertised native span.
    match DAMAGE.load(Ordering::Relaxed) {
        0 => {}
        1 => unsafe {
            *input.add(8) ^= 1;
        },
        2 => unsafe {
            *input.add(96) ^= 1;
        },
        3 => unsafe {
            *input.add(length - 1) = 1;
        },
        4 => unsafe {
            *input.sub(1) = 0;
        },
        5 => unsafe {
            *input.add(length) = 0;
        },
        6 => unsafe {
            AtomicU8View::store(availability, 3);
        },
        _ => unreachable!(),
    }
    STATUS.load(Ordering::Relaxed)
}
struct AtomicU8View;
impl AtomicU8View {
    unsafe fn store(p: *mut u8, v: u8) {
        unsafe {
            (&*p.cast::<std::sync::atomic::AtomicU8>()).store(v, Ordering::Relaxed);
        }
    }
}
fn call(path: &[u8], status: u64, damage: usize) -> io::Result<()> {
    STATUS.store(status, Ordering::Relaxed);
    DAMAGE.store(damage, Ordering::Relaxed);
    let r = selected::create_dir_all(Path::new(OsStr::from_bytes(path)));
    let cache = LAST_CACHE.load(Ordering::Relaxed);
    assert!(!cache.is_null());
    unsafe {
        AtomicU8View::store(cache, 0);
    }
    r
}
#[test]
fn mkdir_checked_bridge_preserves_full_status_and_rejects_span_damage() {
    for len in [0, 1, 383, 384, 4096] {
        assert!(call(&vec![b'x'; len], 0, 0).is_ok());
    }
    for errno in 1..=4095_u64 {
        let error = call(b"x", errno, 0).unwrap_err();
        assert_eq!(error.raw_os_error(), Some(errno as i32));
    }
    let nul = call(b"x\0y", 0x1_0000_0002, 0).unwrap_err();
    assert_eq!(nul.kind(), io::ErrorKind::InvalidInput);
    assert_eq!(
        nul.to_string(),
        "file name contained an unexpected NUL byte"
    );
    for status in [
        4096,
        u32::MAX as u64,
        0x1_0000_0000,
        0x1_0000_0001,
        0x2_0000_0002,
        1 << 63,
        u64::MAX,
    ] {
        assert_eq!(
            call(b"x", status, 0).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    for damage in 1..=6 {
        for len in [1, 384] {
            assert_eq!(
                call(&vec![b'x'; len], 0, damage).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
}
