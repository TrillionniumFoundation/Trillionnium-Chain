#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_metadata_statx.rs"]
mod metadata;

use std::{
    cell::Cell,
    fs::File,
    io,
    sync::atomic::{AtomicU8, Ordering},
};

thread_local! {
    static CASE: Cell<(u64, u32, u64, u64)> = const { Cell::new((0, 0, 0, 0)) };
    static CALLS: Cell<usize> = const { Cell::new(0) };
}

// Deliberate ABI defects are contained inside the caller's four-word backing
// allocation. This fixture exercises only the Rust decoder, not native code.
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_marker_metadata_statx_hia_v1(
    _fd: i32,
    availability: *mut u8,
    output: *mut u64,
) -> u64 {
    CALLS.with(|n| n.set(n.get() + 1));
    let (status, kind, mode, links) = CASE.with(Cell::get);
    unsafe {
        AtomicU8::from_ptr(availability).store(0, Ordering::Relaxed);
        match kind {
            0 => {}
            1 => {
                output.write(mode);
                output.add(1).write(links);
            }
            2 => {
                output.sub(1).write(0);
            }
            3 => {
                output.add(2).write(0);
            }
            4 => {
                output.write(mode);
            }
            5 => {
                AtomicU8::from_ptr(availability).store(3, Ordering::Relaxed);
            }
            _ => panic!("unknown mock case"),
        }
    }
    status
}

fn invoke(file: &File, value: (u64, u32, u64, u64)) -> io::Result<metadata::MarkerMetadata> {
    CASE.with(|c| c.set(value));
    let before = CALLS.with(Cell::get);
    let result = metadata::observe(file);
    assert_eq!(CALLS.with(Cell::get), before + 1, "decoder replayed a call");
    result
}

#[test]
fn full_width_status_output_fields_and_guard_refusals() {
    let file = File::open("/dev/null").unwrap();
    for mode in [0, 0o100600, u32::MAX as u64] {
        for links in [0, 1, u32::MAX as u64 + 1, u64::MAX] {
            let actual = invoke(&file, (0, 1, mode, links)).unwrap();
            assert_eq!(actual.mode(), mode as u32);
            assert_eq!(actual.nlink(), links);
        }
    }
    for errno in [1, 4, 9, 22, 4095] {
        let actual = invoke(&file, (errno, 0, 0, 0)).unwrap_err();
        let original = io::Error::from_raw_os_error(errno as i32);
        assert_eq!(actual.kind(), original.kind());
        assert_eq!(actual.raw_os_error(), original.raw_os_error());
        assert_eq!(actual.to_string(), original.to_string());
    }
    for status in [4096, u32::MAX as u64, 1 << 32, 0x1_0000_0001, u64::MAX] {
        let error = invoke(&file, (status, 0, 0, 0)).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(error.raw_os_error(), None);
    }
    for mode in [1 << 32, u64::MAX] {
        assert_eq!(
            invoke(&file, (0, 1, mode, 1)).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    for kind in [1, 4] {
        assert_eq!(
            invoke(&file, (9, kind, 0o100600, 1)).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    for status in [0, 9] {
        for kind in [2, 3] {
            assert_eq!(
                invoke(&file, (status, kind, 0, 0)).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
    assert_eq!(
        invoke(&file, (0, 0, 0, 0)).unwrap_err().kind(),
        io::ErrorKind::InvalidData
    );
    for status in [0, 9] {
        assert_eq!(
            invoke(&file, (status, 5, 0, 0)).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
    println!("{} actual decoder calls", CALLS.with(Cell::get));
}
