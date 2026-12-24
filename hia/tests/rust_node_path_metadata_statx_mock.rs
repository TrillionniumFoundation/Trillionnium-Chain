//! Rust decoder mock only; do not link a native object into this harness.
#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_metadata_statx.rs"]
mod metadata;

use std::{
    cell::{Cell, RefCell},
    ffi::OsString,
    io,
    os::unix::ffi::OsStringExt,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU8, Ordering},
};

thread_local! {
    static CASE: Cell<(u64, u32, u64, u64, u8)> = const { Cell::new((0, 0, 0, 0, 0)) };
    static CALLS: Cell<usize> = const { Cell::new(0) };
    static OBSERVED: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

// Deliberate defects stay within the bridge's owned backing allocations.
// This mock verifies the decoder, not the HIA state machine or Linux syscalls.
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_path_metadata_statx_hia_v1(
    input: *const u8,
    input_len: usize,
    availability: *mut u8,
    output: *mut u64,
) -> u64 {
    CALLS.with(|n| n.set(n.get() + 1));
    let bytes = unsafe { std::slice::from_raw_parts(input, input_len) };
    assert!(input_len >= 33);
    assert_eq!(&bytes[..4], b"NPM1");
    assert_eq!(&bytes[4..8], &[0; 4]);
    assert_eq!(&bytes[16..32], &[0; 16]);
    assert_eq!(bytes.last(), Some(&0));
    let before = unsafe { AtomicU8::from_ptr(availability).load(Ordering::Relaxed) };
    assert_eq!(&bytes[8..12], &u32::from(before).to_le_bytes());
    assert_eq!(&bytes[12..16], &u32::from(before).to_le_bytes());
    OBSERVED.with(|seen| *seen.borrow_mut() = bytes[32..input_len - 1].to_vec());
    let (status, defect, links, tag, after) = CASE.with(Cell::get);
    unsafe {
        AtomicU8::from_ptr(availability).store(after, Ordering::Relaxed);
        match defect {
            0 => {}
            1 => {
                output.write(links);
                output.add(1).write(tag);
            }
            2 => output.sub(1).write(0),
            3 => output.add(2).write(0),
            4 => output.write(links),
            5 => input.sub(1).cast_mut().write(0),
            6 => input.add(input_len).cast_mut().write(0),
            7 => input.add(4).cast_mut().write(1),
            8 => input.add(32).cast_mut().write(b'z'),
            9 => input.add(input_len - 1).cast_mut().write(1),
            10 => input.add(input_len + 5).cast_mut().write(0),
            _ => panic!("unknown mock defect"),
        }
    }
    status
}

fn invoke(path: &Path, value: (u64, u32, u64, u64, u8)) -> io::Result<metadata::PathMetadata> {
    CASE.with(|c| c.set(value));
    let before = CALLS.with(Cell::get);
    let result = metadata::observe(path);
    assert_eq!(
        CALLS.with(Cell::get),
        before + 1,
        "decoder replayed the native call"
    );
    result
}

#[test]
fn full_width_fields_nul_cache_and_immutable_spans_are_checked() {
    let path = Path::new("ordinary/marker");
    for tag in 0..=2 {
        for links in [0, 1, u32::MAX as u64, 1_u64 << 32, 1_u64 << 63, u64::MAX] {
            for after in 0..=2 {
                let actual = invoke(path, (0, 1, links, tag, after)).unwrap();
                assert_eq!(actual.is_file(), tag == 1);
                assert_eq!(actual.is_symlink(), tag == 2);
                assert_eq!(actual.nlink(), links);
            }
        }
    }
    for errno in 1..=4095_u64 {
        let actual = invoke(path, (errno, 0, 0, 0, 0)).unwrap_err();
        let expected = io::Error::from_raw_os_error(errno as i32);
        assert_eq!(actual.kind(), expected.kind());
        assert_eq!(actual.raw_os_error(), expected.raw_os_error());
        assert_eq!(actual.to_string(), expected.to_string());
    }
    for status in [4096, u32::MAX as u64, 1_u64 << 32, 0x1_0000_0001, u64::MAX] {
        let error = invoke(path, (status, 0, 0, 0, 0)).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(error.raw_os_error(), None);
    }
    for tag in [3, 255, 1_u64 << 32, u64::MAX] {
        assert_eq!(
            invoke(path, (0, 1, 1, tag, 0)).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    for bytes in [
        b"prefix\0suffix".to_vec(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 31]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes.clone()));
        let error = invoke(&path, (0x1_0000_0002, 0, 0, 0, 2)).unwrap_err();
        OBSERVED.with(|seen| assert_eq!(*seen.borrow(), bytes));
        assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(error.raw_os_error(), None);
        assert_eq!(
            error.to_string(),
            "file name contained an unexpected NUL byte"
        );
    }
    for status in [1, 4, 4095, 0x1_0000_0002] {
        for defect in [1, 4] {
            assert_eq!(
                invoke(path, (status, defect, 7, 1, 0)).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
    for bytes in [b"short".to_vec(), vec![b'x'; 384], vec![b'x'; 8192]] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        for status in [0, 9] {
            for defect in 2..=10 {
                assert_eq!(
                    invoke(&path, (status, defect, 7, 1, 0)).unwrap_err().kind(),
                    io::ErrorKind::InvalidData
                );
            }
        }
    }
    assert_eq!(
        invoke(path, (0, 0, 0, 0, 0)).unwrap_err().kind(),
        io::ErrorKind::InvalidData
    );
    for invalid in [3, 255] {
        for status in [0, 9] {
            assert_eq!(
                invoke(path, (status, 0, 0, 0, invalid)).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
}
