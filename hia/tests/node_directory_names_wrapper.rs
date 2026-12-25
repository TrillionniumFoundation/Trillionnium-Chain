//! Rust ownership/representation checks against an explicit ABI test double.
//! No real descriptor is opened by this executable.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs"]
mod names;
use std::{
    ffi::OsString,
    io,
    os::unix::ffi::OsStringExt,
    path::Path,
    sync::atomic::{AtomicUsize, Ordering},
};
static MODE: AtomicUsize = AtomicUsize::new(0);
static READS: AtomicUsize = AtomicUsize::new(0);
static CLOSES: AtomicUsize = AtomicUsize::new(0);
fn put(frame: &mut [u8], offset: usize, value: u64) {
    frame[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_names_hia_v1(
    address: *mut u8,
    length: usize,
    output: *mut u64,
) -> u64 {
    // SAFETY: this test double is called only by the checked wrapper, which
    // allocates the complete spans and a guard on each side.
    let frame = unsafe { std::slice::from_raw_parts_mut(address, length) };
    let fields = unsafe { std::slice::from_raw_parts_mut(output, 6) };
    let phase = u32::from_le_bytes(frame[4..8].try_into().unwrap());
    let mode = MODE.load(Ordering::Relaxed);
    if phase == 5 {
        assert_eq!(length, 64);
        CLOSES.fetch_add(1, Ordering::Relaxed);
        return 4; // An interrupted close is never retried.
    }
    if phase == 0 {
        match mode {
            20 => return 2,
            21 => return 0x1_0000_0002,
            22 => {
                fields.copy_from_slice(&[7, 1, 0, 0, 0, 0]);
                return 0;
            }
            23 => {
                fields[0] = 7;
                return 2;
            }
            24 => {
                frame[64] ^= 1;
                return 2;
            }
            _ => {}
        }
        fields.copy_from_slice(&[7, 32768, 0, 0, 0, 0]);
        return 0;
    }
    assert_eq!(phase, 3);
    assert_eq!(length, 64 + 32768);
    READS.fetch_add(1, Ordering::Relaxed);
    match mode {
        1 => return 0x1_0000_0003,
        2 => return 4,
        3 => {
            put(frame, 8, 8);
            return 4;
        }
        4 => {
            // Deliberate guard mutation inside the wrapper's allocation.
            unsafe { output.sub(1).write(0) };
            return 4;
        }
        5 => {
            // Deliberate guard mutation inside the wrapper's allocation.
            unsafe { address.sub(1).write(0) };
            return 4;
        }
        6 => {
            fields[0] = 7;
            return 0x1_0000_0003;
        }
        7 => return u64::MAX,
        _ => {}
    }
    put(frame, 24, 24);
    put(frame, 32, 24);
    put(frame, 40, 0);
    frame[64 + 19..64 + 22].copy_from_slice(b"\xffx\0");
    fields.copy_from_slice(&[7, 32768, 24, 24, 19, 2]);
    match mode {
        8 => fields[4] = u64::MAX,
        9 => fields[5] = u64::MAX,
        10 => fields[2] = 21,
        11 => fields[3] = 32769,
        12 => frame[64 + 21] = b'z',
        13 => put(frame, 40, 1),
        14 => frame[4] = 4,
        _ => {}
    }
    0
}
fn reset(mode: usize) {
    MODE.store(mode, Ordering::Relaxed);
    READS.store(0, Ordering::Relaxed);
    CLOSES.store(0, Ordering::Relaxed);
}
#[test]
fn successful_names_preserve_bytes_and_drop_does_not_retry_close() {
    reset(0);
    let mut iter = names::open(Path::new("fixture")).unwrap();
    assert_eq!(
        iter.next().unwrap().unwrap(),
        OsString::from_vec(b"\xffx".to_vec())
    );
    drop(iter);
    assert_eq!(CLOSES.load(Ordering::Relaxed), 1);
}
#[test]
fn eos_and_each_error_are_fused_with_one_owned_close() {
    for mode in 1..=14 {
        reset(mode);
        let mut iter = names::open(Path::new("fixture")).unwrap();
        let result = iter.next();
        if mode == 1 {
            assert!(result.is_none());
        } else {
            let error = result.unwrap().unwrap_err();
            if mode == 2 {
                assert_eq!(error.raw_os_error(), Some(4));
            } else {
                assert_eq!(error.kind(), io::ErrorKind::InvalidData, "mode={mode}");
            }
        }
        assert!(iter.next().is_none());
        assert!(iter.next().is_none());
        assert_eq!(READS.load(Ordering::Relaxed), 1, "mode={mode}");
        drop(iter);
        assert_eq!(CLOSES.load(Ordering::Relaxed), 1, "mode={mode}");
    }
}
#[test]
fn rejected_open_never_claims_a_descriptor() {
    for mode in 20..=24 {
        reset(mode);
        let error = names::open(Path::new("fixture")).unwrap_err();
        match mode {
            20 => assert_eq!(error.raw_os_error(), Some(2)),
            21 => assert_eq!(error.kind(), io::ErrorKind::InvalidInput),
            _ => assert_eq!(error.kind(), io::ErrorKind::InvalidData),
        }
        assert_eq!(CLOSES.load(Ordering::Relaxed), 0);
        assert_eq!(READS.load(Ordering::Relaxed), 0);
    }
}
