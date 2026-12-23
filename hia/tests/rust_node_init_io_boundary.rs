#![deny(unsafe_op_in_unsafe_fn)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs"]
mod boundary;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::net::Shutdown;
use std::os::fd::{AsRawFd, OwnedFd};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};
const G: usize = 16;
const S: u8 = 0xb9;
const C: usize = 0x7621_5c4d_a9f3_80be;
static NEXT: AtomicUsize = AtomicUsize::new(0);
unsafe extern "C" {
    fn trnm_node_init_marker_encode_hia_v1(
        i: *const u8,
        n: usize,
        o: *mut u8,
        c: usize,
        s: *mut u8,
        z: usize,
    ) -> u32;
    fn trnm_node_init_write_sync_hia_v1(fd: i32, bytes: *const u8, len: usize) -> u64;
    fn trnm_node_init_read_prefix_hia_v1(
        fd: i32,
        bytes: *mut u8,
        limit: usize,
        actual: *mut usize,
    ) -> u64;
    fn trnm_node_init_sync_hia_v1(fd: i32) -> u64;
}
fn fixture(name: &str) -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("TRNM_NODE_INIT_IO_TEST_ROOT").expect("private fixture root required"),
    );
    assert!(root.is_absolute());
    let path = root.join(format!(
        "{}-{}-{}",
        name,
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    ));
    fs::create_dir(&path).unwrap();
    path
}
fn file_at(path: &std::path::Path, bytes: &[u8]) -> File {
    fs::write(path, bytes).unwrap();
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .unwrap()
}
fn same_error(actual: io::Error, expected: io::Error) {
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
}
fn marker_oracle(genesis: &[u8; 32], parameters: &[u8; 32], schema: &[u8; 32]) -> Vec<u8> {
    let hex = |b: &[u8]| b.iter().map(|x| format!("{x:02x}")).collect::<String>();
    format!(
        "{{\"genesis\":\"{}\",\"parameters\":\"{}\",\"schema\":\"{}\"}}",
        hex(genesis),
        hex(parameters),
        hex(schema)
    )
    .into_bytes()
}
fn bounded_initialization_marker_bytes(
    reader: impl Read,
    expected_len: usize,
) -> std::io::Result<Vec<u8>> {
    // One excess byte rejects every oversized prefix alias without reading or
    // retaining its tail. Exact canonical equality remains the caller's check;
    // no length metadata, parsed JSON or cached verdict can authorize recovery.
    let mut bytes = Vec::new();
    reader
        .take(expected_len as u64 + 1)
        .read_to_end(&mut bytes)?;
    Ok(bytes)
}

#[test]
fn native_marker_matches_fixed_original_canonical_bytes() {
    for seed in [0u8, 1, 7, 31, 127, 255] {
        let a = std::array::from_fn(|i| seed.wrapping_add(i as u8));
        let b = std::array::from_fn(|i| seed.wrapping_mul(3).wrapping_add((31 - i) as u8));
        let c = std::array::from_fn(|i| seed ^ (i as u8).wrapping_mul(17));
        let expected = marker_oracle(&a, &b, &c);
        assert_eq!(expected.len(), 234);
        assert_eq!(boundary::encode_marker(&a, &b, &c).unwrap(), expected);
    }
}
#[test]
fn raw_marker_refusals_preserve_complete_spans_and_success_tail() {
    let mut input = vec![S; 97 + 2 * G];
    for (i, b) in input[G..G + 97].iter_mut().enumerate() {
        *b = i as u8;
    }
    let before = input.clone();
    for length in [0usize, 1, 95, 96, 97] {
        for capacity in [0usize, 1, 232, 233, 234, 255] {
            let mut output = vec![S; capacity + 2 * G];
            let old = output.clone();
            let mut scratch = [0x4du8; 31 + 2 * G];
            // SAFETY: All disjoint initialized spans and guards are live.
            let status = unsafe {
                trnm_node_init_marker_encode_hia_v1(
                    input.as_ptr().add(G),
                    length,
                    output.as_mut_ptr().add(G),
                    capacity,
                    scratch.as_mut_ptr().add(G),
                    31,
                )
            };
            assert_eq!(input, before);
            assert_eq!(scratch, [0x4d; 31 + 2 * G]);
            if length == 96 && capacity >= 234 {
                assert_eq!(status, 234);
                let a: [u8; 32] = input[G..G + 32].try_into().unwrap();
                let b: [u8; 32] = input[G + 32..G + 64].try_into().unwrap();
                let c: [u8; 32] = input[G + 64..G + 96].try_into().unwrap();
                assert_eq!(&output[G..G + 234], marker_oracle(&a, &b, &c));
                assert!(output[..G].iter().all(|&b| b == S));
                assert!(output[G + 234..].iter().all(|&b| b == S));
            } else {
                assert_eq!(status, 0xffff_fffe);
                assert_eq!(output, old);
            }
        }
    }
}
#[test]
fn native_write_sync_matches_std_at_shared_offset_and_preserves_existing_tail() {
    let d = fixture("write-offset");
    let initial = b"head-original-tail-and-more";
    let mut a = file_at(&d.join("original"), initial);
    let mut b = file_at(&d.join("selected"), initial);
    a.seek(SeekFrom::Start(5)).unwrap();
    b.seek(SeekFrom::Start(5)).unwrap();
    a.write_all(b"NATIVE").unwrap();
    a.sync_all().unwrap();
    boundary::write_all_sync(&mut b, b"NATIVE").unwrap();
    assert_eq!(b.stream_position().unwrap(), a.stream_position().unwrap());
    assert_eq!(
        fs::read(d.join("selected")).unwrap(),
        fs::read(d.join("original")).unwrap()
    );
    assert_eq!(b.metadata().unwrap().len(), initial.len() as u64);
}
#[test]
fn native_prefix_matches_exact_original_bounded_reader_for_eof_and_offsets() {
    let d = fixture("read-prefix");
    let p = d.join("bytes");
    fs::write(&p, (0..1024).map(|i| (i % 251) as u8).collect::<Vec<_>>()).unwrap();
    for n in [0usize, 1, 7, 233, 234, 235, 512, 2048] {
        for offset in [0u64, 3, 1024, 4096] {
            let mut a = File::open(&p).unwrap();
            let mut b = File::open(&p).unwrap();
            a.seek(SeekFrom::Start(offset)).unwrap();
            b.seek(SeekFrom::Start(offset)).unwrap();
            let mut shared = a.try_clone().unwrap();
            let expected = bounded_initialization_marker_bytes(a, n).unwrap();
            assert_eq!(boundary::read_prefix(&mut b, n + 1).unwrap(), expected);
            assert_eq!(
                b.stream_position().unwrap(),
                shared.stream_position().unwrap()
            );
        }
    }
}
#[test]
fn native_marker_read_consumes_one_excess_byte_without_materializing_sparse_tail() {
    let d = fixture("sparse-tail");
    let p = d.join("sparse");
    let marker = marker_oracle(&[1; 32], &[2; 32], &[3; 32]);
    let mut file = file_at(&p, &marker);
    file.set_len(64 * 1024 * 1024).unwrap();
    file.seek(SeekFrom::Start(0)).unwrap();
    let expected = bounded_initialization_marker_bytes(File::open(&p).unwrap(), 234).unwrap();
    let actual = boundary::read_prefix(&mut file, 235).unwrap();
    assert_eq!(actual, expected);
    assert_eq!(actual.len(), 235);
    assert_eq!(&actual[..234], marker);
    assert_eq!(actual[234], 0);
    assert_eq!(file.stream_position().unwrap(), 235);
    assert_eq!(file.metadata().unwrap().len(), 64 * 1024 * 1024);
}
#[test]
fn native_operations_keep_borrowed_file_open_and_preserve_clone_shared_offset() {
    let d = fixture("borrowed");
    let p = d.join("bytes");
    let mut file = file_at(&p, b"0123456789abcdef");
    let mut clone = file.try_clone().unwrap();
    assert_eq!(boundary::read_prefix(&mut file, 3).unwrap(), b"012");
    let mut pair = [0u8; 2];
    clone.read_exact(&mut pair).unwrap();
    assert_eq!(&pair, b"34");
    boundary::write_all_sync(&mut file, b"XY").unwrap();
    assert_eq!(clone.stream_position().unwrap(), 7);
    boundary::sync(&file).unwrap();
    drop(file);
    clone.read_exact(&mut pair).unwrap();
    assert_eq!(&pair, b"78");
    assert_eq!(fs::read(&p).unwrap(), b"01234XY789abcdef");
}
#[test]
fn native_empty_write_still_fsyncs_and_preserves_fd() {
    let (socket, _peer) = UnixStream::pair().unwrap();
    let owned: OwnedFd = socket.into();
    let mut file = File::from(owned);
    let expected = file.sync_all().unwrap_err();
    same_error(
        boundary::write_all_sync(&mut file, &[]).unwrap_err(),
        expected,
    );
    assert!(file.metadata().is_ok());
}
#[test]
fn native_sync_failure_keeps_completed_socket_write_visible() {
    let (socket, mut peer) = UnixStream::pair().unwrap();
    let owned: OwnedFd = socket.into();
    let mut file = File::from(owned);
    let expected = file.sync_all().unwrap_err();
    let bytes = b"completed bytes before fsync";
    same_error(
        boundary::write_all_sync(&mut file, bytes).unwrap_err(),
        expected,
    );
    let mut observed = vec![0; bytes.len()];
    peer.read_exact(&mut observed).unwrap();
    assert_eq!(observed, bytes);
    file.write_all(b"!").unwrap();
    let mut last = [0];
    peer.read_exact(&mut last).unwrap();
    assert_eq!(&last, b"!");
}
#[test]
fn native_zero_read_and_file_read_errors_match_std() {
    let d = fixture("read-errors");
    let p = d.join("write-only");
    fs::write(&p, b"abc").unwrap();
    let mut file = OpenOptions::new().write(true).open(&p).unwrap();
    assert!(boundary::read_prefix(&mut file, 0).unwrap().is_empty());
    let expected =
        bounded_initialization_marker_bytes(OpenOptions::new().write(true).open(&p).unwrap(), 1)
            .unwrap_err();
    same_error(boundary::read_prefix(&mut file, 2).unwrap_err(), expected);
    let mut file = File::open(&d).unwrap();
    let expected = bounded_initialization_marker_bytes(File::open(&d).unwrap(), 1).unwrap_err();
    same_error(boundary::read_prefix(&mut file, 2).unwrap_err(), expected);
}
#[test]
fn raw_partial_read_error_retains_prefix_and_does_not_publish_actual() {
    let (socket, mut peer) = UnixStream::pair().unwrap();
    socket.set_nonblocking(true).unwrap();
    peer.write_all(b"abc").unwrap();
    let owned: OwnedFd = socket.into();
    let mut file = File::from(owned);
    let mut output = [S; 9 + 2 * G];
    let mut actual = [C, usize::MAX, C];
    // SAFETY: Live File and disjoint output/count spans cover the native operation.
    let status = unsafe {
        trnm_node_init_read_prefix_hia_v1(
            file.as_raw_fd(),
            output.as_mut_ptr().add(G),
            9,
            actual.as_mut_ptr().add(1),
        )
    };
    assert_eq!(status, 11);
    assert_eq!(actual, [C, usize::MAX, C]);
    assert!(output[..G].iter().all(|&b| b == S));
    assert_eq!(&output[G..G + 3], b"abc");
    assert!(output[G + 3..].iter().all(|&b| b == S));
    let mut byte = [0];
    assert_eq!(file.read(&mut byte).unwrap_err().raw_os_error(), Some(11));
    peer.shutdown(Shutdown::Write).unwrap();
    assert_eq!(file.read(&mut byte).unwrap(), 0);
}
#[test]
fn raw_zero_limit_read_does_not_touch_invalid_fd_and_publishes_zero() {
    let mut output = [S; 2 * G];
    let mut actual = [C, usize::MAX, C];
    // SAFETY: The zero-length output and aligned count slot are live.
    let status = unsafe {
        trnm_node_init_read_prefix_hia_v1(
            -1,
            output.as_mut_ptr().add(G),
            0,
            actual.as_mut_ptr().add(1),
        )
    };
    assert_eq!(status, 0);
    assert_eq!(actual, [C, 0, C]);
    assert_eq!(output, [S; 2 * G]);
}
#[test]
fn raw_invalid_fd_returns_real_errno_without_mutating_inputs_or_failed_counts() {
    let input = [0x31u8; 7 + 2 * G];
    for length in [0usize, 7] {
        // SAFETY: Invalid fd is intended syscall input; the input span is live.
        assert_eq!(
            unsafe { trnm_node_init_write_sync_hia_v1(-1, input.as_ptr().add(G), length) },
            9
        );
        assert_eq!(input, [0x31; 7 + 2 * G]);
    }
    // SAFETY: Native reports the kernel's EBADF for this invalid descriptor.
    assert_eq!(unsafe { trnm_node_init_sync_hia_v1(-1) }, 9);
    let mut output = [S; 3 + 2 * G];
    let mut actual = [C, usize::MAX, C];
    // SAFETY: Live disjoint spans surround an intentionally invalid descriptor.
    let status = unsafe {
        trnm_node_init_read_prefix_hia_v1(
            -1,
            output.as_mut_ptr().add(G),
            3,
            actual.as_mut_ptr().add(1),
        )
    };
    assert_eq!(status, 9);
    assert_eq!(output, [S; 3 + 2 * G]);
    assert_eq!(actual, [C, usize::MAX, C]);
}
#[test]
fn native_sync_matches_std_for_regular_directory_and_nonseekable_files() {
    let d = fixture("sync-kinds");
    let regular = file_at(&d.join("regular"), b"data");
    regular.sync_all().unwrap();
    boundary::sync(&regular).unwrap();
    let directory = File::open(&d).unwrap();
    directory.sync_all().unwrap();
    boundary::sync(&directory).unwrap();
    let (socket, _peer) = UnixStream::pair().unwrap();
    let owned: OwnedFd = socket.into();
    let file = File::from(owned);
    same_error(
        boundary::sync(&file).unwrap_err(),
        file.sync_all().unwrap_err(),
    );
    assert!(regular.metadata().is_ok());
    assert!(directory.metadata().is_ok());
    assert!(file.metadata().is_ok());
}
#[test]
fn native_wide_file_transport_exceeds_old_seventeen_mib_fixture_limits() {
    let d = fixture("wide");
    let mut payload = vec![0u8; 17 * 1024 * 1024 + 257];
    for (i, b) in payload.iter_mut().enumerate() {
        *b = (i % 251) as u8;
    }
    let mut a = file_at(&d.join("original"), b"start:");
    let mut b = file_at(&d.join("selected"), b"start:");
    a.seek(SeekFrom::End(0)).unwrap();
    b.seek(SeekFrom::End(0)).unwrap();
    a.write_all(&payload).unwrap();
    a.sync_all().unwrap();
    boundary::write_all_sync(&mut b, &payload).unwrap();
    assert_eq!(b.stream_position().unwrap(), a.stream_position().unwrap());
    assert_eq!(
        fs::read(d.join("selected")).unwrap(),
        fs::read(d.join("original")).unwrap()
    );
    a.seek(SeekFrom::Start(6)).unwrap();
    b.seek(SeekFrom::Start(6)).unwrap();
    let expected = bounded_initialization_marker_bytes(a, payload.len()).unwrap();
    let actual = boundary::read_prefix(&mut b, payload.len() + 1).unwrap();
    assert_eq!(actual, expected);
    assert_eq!(actual, payload);
}
