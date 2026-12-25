//! Decoder-only mock: no production native object belongs in this test ELF.
#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs"]
mod metadata;

use std::{
    cell::{Cell, RefCell},
    ffi::OsString,
    io,
    os::unix::ffi::OsStringExt,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU8, Ordering},
};

#[derive(Clone, Copy)]
struct Case {
    status: u64,
    defect: u32,
    fields: [u64; 5],
    cache: u8,
}

thread_local! {
    static CASE: Cell<Case> = const { Cell::new(Case { status: 0, defect: 0, fields: [0; 5], cache: 0 }) };
    static CALLS: Cell<usize> = const { Cell::new(0) };
    static OBSERVED: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

// Each deliberate write remains in the bridge's owned backing allocation.
// The bridge derives input from mutable provenance before casting to const.
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_metadata_statx_hia_v1(
    input: *const u8,
    input_len: usize,
    availability: *mut u8,
    output: *mut u64,
) -> u64 {
    CALLS.with(|n| n.set(n.get() + 1));
    let bytes = unsafe { std::slice::from_raw_parts(input, input_len) };
    assert!(input_len >= 33);
    assert_eq!(&bytes[..4], b"NDM1");
    assert_eq!(&bytes[4..8], &[0; 4]);
    assert_eq!(&bytes[16..32], &[0; 16]);
    assert_eq!(bytes.last(), Some(&0));
    let initial = unsafe { AtomicU8::from_ptr(availability).load(Ordering::Relaxed) };
    assert_eq!(&bytes[8..12], &u32::from(initial).to_le_bytes());
    assert_eq!(&bytes[12..16], &u32::from(initial).to_le_bytes());
    OBSERVED.with(|seen| *seen.borrow_mut() = bytes[32..input_len - 1].to_vec());
    let case = CASE.with(Cell::get);
    unsafe {
        AtomicU8::from_ptr(availability).store(case.cache, Ordering::Relaxed);
        match case.defect {
            0 => {}
            1 => {
                for (index, value) in case.fields.iter().enumerate() {
                    output.add(index).write(*value);
                }
            }
            2 => output.sub(1).write(0),
            3 => output.add(5).write(0),
            4 => output.write(7),
            5 => input.sub(1).cast_mut().write(0),
            6 => input.add(input_len).cast_mut().write(0),
            7 => input.add(4).cast_mut().write(1),
            8 => input.add(32).cast_mut().write(b'z'),
            9 => input.add(input_len - 1).cast_mut().write(1),
            10 => input.add(input_len + 5).cast_mut().write(0),
            _ => panic!("unknown mock defect"),
        }
    }
    case.status
}

fn invoke(
    path: &Path,
    status: u64,
    defect: u32,
    fields: [u64; 5],
    cache: u8,
) -> io::Result<metadata::DirectoryMetadata> {
    CASE.with(|c| {
        c.set(Case {
            status,
            defect,
            fields,
            cache,
        })
    });
    let before = CALLS.with(Cell::get);
    let result = metadata::observe(path);
    assert_eq!(
        CALLS.with(Cell::get),
        before + 1,
        "Rust replayed the native entry"
    );
    result
}

#[test]
fn directory_metadata_bridge_checks_full_width_and_every_span() {
    let path = Path::new("ordinary/directory");
    let values = [0, 1, u32::MAX as u64, 1 << 32, 1 << 63, u64::MAX];
    for tag in 0..=2 {
        for (index, &links) in values.iter().enumerate() {
            for cache in 0..=2 {
                let device = values[(index + 1) % values.len()];
                let inode = values[(index + 3) % values.len()];
                for mode in [0_u32, 0o40700, 0o120777, u32::MAX] {
                    let actual = invoke(
                        path,
                        0,
                        1,
                        [u64::from(mode), links, device, inode, tag],
                        cache,
                    )
                    .unwrap();
                    assert_eq!(actual.mode(), mode);
                    assert_eq!(actual.nlink(), links);
                    assert_eq!(actual.dev(), device);
                    assert_eq!(actual.ino(), inode);
                    assert_eq!(actual.is_dir(), tag == 1);
                    assert_eq!(actual.is_symlink(), tag == 2);
                }
            }
        }
    }
    for errno in 1..=4095_u64 {
        let actual = invoke(path, errno, 0, [0; 5], 0).unwrap_err();
        let expected = io::Error::from_raw_os_error(errno as i32);
        assert_eq!(actual.kind(), expected.kind());
        assert_eq!(actual.raw_os_error(), expected.raw_os_error());
        assert_eq!(actual.to_string(), expected.to_string());
    }
    for status in [4096, u32::MAX as u64, 1 << 32, 0x1_0000_0001, u64::MAX] {
        let error = invoke(path, status, 0, [0; 5], 0).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(error.raw_os_error(), None);
    }
    for mode in [1_u64 << 32, 1 << 63, u64::MAX] {
        assert_eq!(
            invoke(path, 0, 1, [mode, 1, 1, 1, 1], 0)
                .unwrap_err()
                .kind(),
            io::ErrorKind::InvalidData
        );
    }
    for tag in [3, 255, 1_u64 << 32, u64::MAX] {
        assert_eq!(
            invoke(path, 0, 1, [0, 1, 1, 1, tag], 0).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    for bytes in [
        b"prefix\0suffix".to_vec(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 31]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes.clone()));
        let error = invoke(&path, 0x1_0000_0002, 0, [0; 5], 2).unwrap_err();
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
                invoke(path, status, defect, [7, 8, 9, 10, 1], 0)
                    .unwrap_err()
                    .kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
    for bytes in [b"short".to_vec(), vec![b'x'; 384], vec![b'x'; 8192]] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        for status in [0, 9] {
            for defect in 2..=10 {
                assert_eq!(
                    invoke(&path, status, defect, [7, 8, 9, 10, 1], 0)
                        .unwrap_err()
                        .kind(),
                    io::ErrorKind::InvalidData
                );
            }
        }
    }
    assert_eq!(
        invoke(path, 0, 0, [0; 5], 0).unwrap_err().kind(),
        io::ErrorKind::InvalidData
    );
    for cache in [3, 255] {
        for status in [0, 9] {
            assert_eq!(
                invoke(path, status, 0, [0; 5], cache).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
}
