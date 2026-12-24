#![deny(unsafe_op_in_unsafe_fn)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs"]
mod node_init_io;
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs"]
mod node_init_marker_validation;

use node_init_marker_validation::{prepare, MarkerVerdict};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

const HEADER: usize = 40;
const GUARD: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;
unsafe extern "C" {
    #[link_name = "trnm_node_init_marker_validate_hia_v1"]
    fn marker_native(i: *const u8, n: usize, o: *mut u8, on: usize, s: *mut u8, sn: usize) -> u64;
}

// Test-only convenience preserves the existing borrowed-File differential
// cases. The selected Node caller instead closes between prepare and finish.
fn validate(
    file: &mut File,
    mode: u32,
    links: u64,
    expected: &[u8],
) -> std::io::Result<MarkerVerdict> {
    prepare(file, mode, links, expected)?.finish()
}

#[derive(Clone, Copy, Debug)]
struct CloseOrderObservation {
    fd: i32,
    phase0_calls: u32,
    phase1_calls: u32,
    phase0_fd_open: bool,
    phase1_fd_closed: bool,
    unexpected_phase: bool,
}

std::thread_local! {
    static CLOSE_ORDER: std::cell::Cell<Option<CloseOrderObservation>> =
        const { std::cell::Cell::new(None) };
}

unsafe extern "C" {
    #[link_name = "__real_trnm_node_init_marker_validate_hia_v1"]
    fn real_marker_native(
        i: *const u8,
        n: usize,
        o: *mut u8,
        on: usize,
        s: *mut u8,
        sn: usize,
    ) -> u64;
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn __errno_location() -> *mut i32;
}

// The linker's --wrap redirects only this test executable's calls. Every
// argument and return value is forwarded unchanged to the actual HIA object.
// This observer records facts; it never panics across the native boundary.
#[no_mangle]
unsafe extern "C" fn __wrap_trnm_node_init_marker_validate_hia_v1(
    i: *const u8,
    n: usize,
    o: *mut u8,
    on: usize,
    s: *mut u8,
    sn: usize,
) -> u64 {
    let saved_errno = unsafe { *__errno_location() };
    let _ = CLOSE_ORDER.try_with(|slot| {
        if let Some(mut seen) = slot.get() {
            let status = unsafe { fcntl(seen.fd, 1) }; // Linux F_GETFD.
            let closed = status == -1 && unsafe { *__errno_location() } == 9; // EBADF.
            let phase = if !i.is_null() && n >= 5 {
                unsafe { *i.add(4) }
            } else {
                u8::MAX
            };
            match phase {
                0 => {
                    seen.phase0_calls = seen.phase0_calls.saturating_add(1);
                    seen.phase0_fd_open &= status >= 0;
                }
                1 => {
                    seen.phase1_calls = seen.phase1_calls.saturating_add(1);
                    seen.phase1_fd_closed &= closed;
                }
                _ => seen.unexpected_phase = true,
            }
            slot.set(Some(seen));
        }
    });
    unsafe { *__errno_location() = saved_errno };
    unsafe { real_marker_native(i, n, o, on, s, sn) }
}

fn finish_after_close(
    mut file: File,
    expected: &[u8],
) -> (std::io::Result<MarkerVerdict>, CloseOrderObservation) {
    use std::os::fd::AsRawFd;
    let metadata = file.metadata().unwrap();
    CLOSE_ORDER.with(|slot| {
        assert!(slot.get().is_none());
        slot.set(Some(CloseOrderObservation {
            fd: file.as_raw_fd(),
            phase0_calls: 0,
            phase1_calls: 0,
            phase0_fd_open: true,
            phase1_fd_closed: true,
            unexpected_phase: false,
        }));
    });
    let result = prepare(&mut file, metadata.mode(), metadata.nlink(), expected);
    CLOSE_ORDER.with(|slot| {
        let seen = slot.get().unwrap();
        assert_eq!(seen.phase0_calls, 1);
        assert_eq!(
            seen.phase1_calls, 0,
            "prepare must not enter the context phase"
        );
        assert!(seen.phase0_fd_open);
    });
    drop(file);
    let answer = result.and_then(|retained| retained.finish());
    let seen = CLOSE_ORDER.with(|slot| slot.take().unwrap());
    assert_eq!(seen.phase0_calls, 1);
    assert!(!seen.unexpected_phase);
    assert!(seen.phase0_fd_open);
    assert!(seen.phase1_fd_closed, "context entered before File close");
    (answer, seen)
}

#[test]
fn typed_close_precedes_actual_hia_context_phase_and_error_conversion() {
    let dir = fixture("close-order");
    let path = write_file(&dir, "marker", b"marker\0\xff");
    for (expected, verdict) in [
        (&b"marker\0\xff"[..], MarkerVerdict::Accepted),
        (&b"marker\0\xfe"[..], MarkerVerdict::ContextMismatch),
    ] {
        let (answer, seen) = finish_after_close(File::open(&path).unwrap(), expected);
        assert_eq!(answer.unwrap(), verdict);
        assert_eq!(seen.phase1_calls, 1);
    }
    let (answer, seen) = finish_after_close(File::open(&dir).unwrap(), b"marker");
    assert_eq!(answer.unwrap(), MarkerVerdict::Namespace);
    assert_eq!(seen.phase1_calls, 0);

    let original =
        bounded_initialization_marker_bytes(OpenOptions::new().write(true).open(&path).unwrap(), 9)
            .unwrap_err();
    let (answer, seen) = finish_after_close(
        OpenOptions::new().write(true).open(&path).unwrap(),
        b"different",
    );
    let actual = answer.unwrap_err();
    assert_eq!(seen.phase1_calls, 0);
    assert_eq!(actual.kind(), original.kind());
    assert_eq!(actual.raw_os_error(), original.raw_os_error());
    assert_eq!(actual.to_string(), original.to_string());
}

fn header(phase: u8, mode: u64, links: u64, expected: u64, retained: u64) -> Vec<u8> {
    let mut f = vec![0; HEADER];
    f[..4].copy_from_slice(b"NMV1");
    f[4] = phase;
    for (at, value) in [(8, mode), (16, links), (24, expected), (32, retained)] {
        f[at..at + 8].copy_from_slice(&value.to_le_bytes());
    }
    f
}
fn complete(mode: u64, links: u64, expected: &[u8], retained: &[u8]) -> Vec<u8> {
    let mut f = header(1, mode, links, expected.len() as u64, retained.len() as u64);
    f.extend_from_slice(expected);
    f.extend_from_slice(retained);
    f
}
fn observe(frame: &[u8], capacity: usize, scratch_len: usize) -> (u64, Vec<u8>) {
    let mut input = vec![SENTINEL; frame.len() + GUARD * 2];
    input[GUARD..GUARD + frame.len()].copy_from_slice(frame);
    let original = input.clone();
    let mut output = vec![SENTINEL; capacity + GUARD * 2];
    let mut scratch = vec![SCRATCH; scratch_len + GUARD * 2];
    let status = unsafe {
        marker_native(
            input.as_ptr().add(GUARD),
            frame.len(),
            output.as_mut_ptr().add(GUARD),
            capacity,
            scratch.as_mut_ptr().add(GUARD),
            scratch_len,
        )
    };
    assert_eq!(input, original, "native input including guards");
    assert!(scratch.iter().all(|&b| b == SCRATCH), "scratch entire span");
    assert!(output[..GUARD].iter().all(|&b| b == SENTINEL));
    if status == 0 {
        assert!(capacity >= 16);
        assert!(output[GUARD + 16..].iter().all(|&b| b == SENTINEL));
    } else {
        assert!(output.iter().all(|&b| b == SENTINEL), "refusal atomicity");
    }
    (status, output[GUARD..GUARD + capacity].to_vec())
}
fn action(frame: &[u8], expected: u64, limit: u64) {
    let (status, out) = observe(frame, 48, 31);
    assert_eq!(status, 0);
    assert_eq!(u64::from_le_bytes(out[..8].try_into().unwrap()), expected);
    assert_eq!(u64::from_le_bytes(out[8..16].try_into().unwrap()), limit);
}
fn fixture(name: &str) -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("TRNM_NODE_MARKER_TEST_ROOT").expect("explicit external fixture root"),
    );
    assert!(root.is_absolute() && root.is_dir());
    let path = root.join(name);
    fs::create_dir(&path).unwrap();
    path
}
fn write_file(directory: &Path, name: &str, data: &[u8]) -> PathBuf {
    let path = directory.join(name);
    let mut f = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&path)
        .unwrap();
    f.write_all(data).unwrap();
    path
}

#[test]
fn native_metadata_full_mode_link_domain_and_wide_plan_arithmetic() {
    for mode in [
        0_u64,
        0o100000,
        0o100644,
        0o040755,
        0o120777,
        0o010600,
        0o020600,
        0o060600,
        0o140600,
        0xffff_81ff,
        u32::MAX as u64,
    ] {
        for links in [0, 1, 2, u64::MAX] {
            for length in [0, 1, 234, (1_u64 << 32) + 19, u64::MAX - 1] {
                let allowed = mode & 0o170000 == 0o100000 && links == 1;
                action(
                    &header(0, mode, links, length, 0),
                    if allowed { 3 } else { 1 },
                    if allowed { length + 1 } else { 0 },
                );
            }
        }
    }
}

#[test]
fn native_malformed_header_refuses_before_short_output_atomically() {
    let good = header(0, 0o100600, 1, 234, 0);
    let mut bad = (0..HEADER).map(|n| good[..n].to_vec()).collect::<Vec<_>>();
    for at in [0, 1, 2, 3, 5, 6, 7, 12, 32] {
        let mut f = good.clone();
        f[at] ^= 1;
        bad.push(f);
    }
    for phase in [2, u8::MAX] {
        let mut f = good.clone();
        f[4] = phase;
        bad.push(f);
    }
    let mut extra = good.clone();
    extra.push(0);
    bad.push(extra);
    bad.push(header(0, 0o100600, 1, u64::MAX, 0));
    for f in bad {
        for capacity in [0, 15, 16, 48] {
            assert_eq!(observe(&f, capacity, 17).0, 0xffff_ffff);
        }
    }
}

#[test]
fn native_retained_extent_reserved_and_bounded_read_shape_refusals() {
    let good = complete(0o100600, 1, b"abc", b"abc");
    let mut bad = Vec::new();
    for at in [24, 31, 32, 39] {
        let mut f = good.clone();
        f[at] ^= 0x80;
        bad.push(f);
    }
    let mut trailing = good.clone();
    trailing.push(0);
    bad.push(trailing);
    bad.push(good[..good.len() - 1].to_vec());
    bad.push(complete(0o100600, 1, b"a", b"abc"));
    bad.push(complete(1_u64 << 32, 1, b"", b""));
    for f in bad {
        assert_eq!(observe(&f, 64, 0).0, 0xffff_ffff);
        assert_eq!(observe(&f, 0, 32).0, 0xffff_ffff);
    }
}

#[test]
fn native_every_short_output_preserves_all_spans_for_valid_states() {
    for f in [
        header(0, 0o100600, 1, 234, 0),
        header(0, 0o040700, 1, 234, 0),
        complete(0o100600, 1, b"x", b"x"),
        complete(0o100600, 1, b"x", b"y"),
    ] {
        for capacity in 0..16 {
            for scratch in [0, 1, 17] {
                assert_eq!(observe(&f, capacity, scratch).0, 0xffff_fffe);
            }
        }
        assert_eq!(observe(&f, 16, 0).0, 0);
    }
}

#[test]
fn native_exact_context_matches_original_raw_byte_comparison() {
    let all = (0..=u8::MAX).collect::<Vec<_>>();
    for expected in [&b""[..], &b"x\0\xff\n"[..], all.as_slice()] {
        for length in 0..=expected.len() + 1 {
            let mut actual = expected.to_vec();
            actual.resize(length, 0x91);
            action(
                &complete(0o100600, 1, expected, &actual),
                if expected == actual.as_slice() { 0 } else { 2 },
                0,
            );
        }
        if !expected.is_empty() {
            for at in [0, expected.len() / 2, expected.len() - 1] {
                let mut actual = expected.to_vec();
                actual[at] ^= 1;
                action(&complete(0o100600, 1, expected, &actual), 2, 0);
            }
        }
    }
}

#[test]
fn native_metadata_refusal_precedes_context_verdict_in_final_state() {
    for (mode, links) in [(0o040700, 1), (0o100600, 0), (0o100600, 2), (0o120777, 1)] {
        action(&complete(mode, links, b"expected", b"different"), 1, 0);
    }
    action(&complete(0o100600, 1, b"expected", b"different"), 2, 0);
}

#[test]
fn typed_borrowed_file_retains_original_shared_offset_and_ownership() {
    let dir = fixture("borrowed");
    let expected = b"marker\0\xff";
    let mut contents = b"XX".to_vec();
    contents.extend_from_slice(expected);
    let path = write_file(&dir, "marker", &contents);
    let mut file = File::open(&path).unwrap();
    file.seek(SeekFrom::Start(2)).unwrap();
    let mut shared = file.try_clone().unwrap();
    let m = file.metadata().unwrap();
    let answer = validate(&mut file, m.mode(), m.nlink(), expected).unwrap();
    assert_eq!(answer, MarkerVerdict::Accepted);
    assert_eq!(shared.stream_position().unwrap(), contents.len() as u64);
    assert_eq!(file.metadata().unwrap().ino(), m.ino());
    let mut original = File::open(&path).unwrap();
    original.seek(SeekFrom::Start(2)).unwrap();
    assert_eq!(
        bounded_initialization_marker_bytes(&mut original, expected.len()).unwrap(),
        expected
    );
    assert_eq!(
        original.stream_position().unwrap(),
        shared.stream_position().unwrap()
    );
}

#[test]
fn typed_oversized_prefix_keeps_original_excess_byte_read_bound() {
    let dir = fixture("oversized");
    let expected = vec![b'x'; 234];
    let path = write_file(&dir, "marker", &expected);
    OpenOptions::new()
        .write(true)
        .open(&path)
        .unwrap()
        .set_len(64 * 1024 * 1024)
        .unwrap();
    let mut original = File::open(&path).unwrap();
    let retained = bounded_initialization_marker_bytes(&mut original, expected.len()).unwrap();
    assert_eq!(retained.len(), 235);
    let mut file = File::open(&path).unwrap();
    let before = file.metadata().unwrap();
    assert_eq!(
        validate(&mut file, before.mode(), before.nlink(), &expected).unwrap(),
        MarkerVerdict::ContextMismatch
    );
    assert_eq!(
        file.stream_position().unwrap(),
        original.stream_position().unwrap()
    );
    assert_eq!(file.stream_position().unwrap(), 235);
    let after = file.metadata().unwrap();
    assert_eq!((after.ino(), after.len()), (before.ino(), before.len()));
}

#[test]
fn typed_namespace_verdict_does_not_read_or_close_the_borrowed_file() {
    let dir = fixture("namespace");
    let path = write_file(&dir, "marker", b"content");
    fs::hard_link(&path, dir.join("second")).unwrap();
    let mut file = OpenOptions::new().write(true).open(&path).unwrap();
    file.seek(SeekFrom::Start(3)).unwrap();
    let m = file.metadata().unwrap();
    assert!(!(m.is_file() && m.nlink() == 1));
    assert_eq!(
        validate(&mut file, m.mode(), m.nlink(), b"content").unwrap(),
        MarkerVerdict::Namespace
    );
    assert_eq!(file.stream_position().unwrap(), 3);
    assert_eq!(file.metadata().unwrap().ino(), m.ino());
}

#[test]
fn typed_read_error_precedes_context_and_preserves_original_error() {
    let dir = fixture("read-error");
    let path = write_file(&dir, "marker", b"content");
    let mut original = OpenOptions::new().write(true).open(&path).unwrap();
    let expected = bounded_initialization_marker_bytes(&mut original, 9).unwrap_err();
    let mut file = OpenOptions::new().write(true).open(&path).unwrap();
    let m = file.metadata().unwrap();
    let actual = validate(&mut file, m.mode(), m.nlink(), b"different").unwrap_err();
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
    assert_eq!(
        file.stream_position().unwrap(),
        original.stream_position().unwrap()
    );
    assert_eq!(file.metadata().unwrap().ino(), m.ino());
}

#[test]
fn typed_canonical_and_malformed_bytes_follow_original_exact_oracle() {
    let dir = fixture("canonical");
    let expected = format!(
        r#"{{"genesis":"{}","parameters":"{}","schema":"{}"}}"#,
        "1".repeat(64),
        "2".repeat(64),
        "3".repeat(64)
    )
    .into_bytes();
    assert_eq!(expected.len(), 234);
    let mut different = expected.clone();
    different[0] ^= 1;
    let mut trailing = expected.clone();
    trailing.push(b'\n');
    let reordered = format!(
        r#"{{"schema":"{}","parameters":"{}","genesis":"{}"}}"#,
        "3".repeat(64),
        "2".repeat(64),
        "1".repeat(64)
    )
    .into_bytes();
    let rows = [
        expected.clone(),
        vec![],
        expected[..233].to_vec(),
        different,
        trailing,
        reordered,
    ];
    for (j, row) in rows.iter().enumerate() {
        let path = write_file(&dir, &format!("marker-{j}"), row);
        let original =
            bounded_initialization_marker_bytes(File::open(&path).unwrap(), expected.len())
                .unwrap();
        let mut file = File::open(&path).unwrap();
        let m = file.metadata().unwrap();
        let actual = validate(&mut file, m.mode(), m.nlink(), &expected).unwrap();
        assert_eq!(
            actual,
            if original == expected {
                MarkerVerdict::Accepted
            } else {
                MarkerVerdict::ContextMismatch
            }
        );
        assert_eq!(fs::read(&path).unwrap(), *row);
    }
}

#[test]
fn typed_full_seventeen_mib_binary_context_is_not_length_capped() {
    let dir = fixture("wide");
    let mut expected = vec![0; 17 * 1024 * 1024 + 257];
    for (j, b) in expected.iter_mut().enumerate() {
        *b = (j % 256) as u8;
    }
    let path = write_file(&dir, "marker", &expected);
    let mut original = File::open(&path).unwrap();
    let retained = bounded_initialization_marker_bytes(&mut original, expected.len()).unwrap();
    assert_eq!(retained, expected);
    let mut file = File::open(&path).unwrap();
    let m = file.metadata().unwrap();
    assert_eq!(
        validate(&mut file, m.mode(), m.nlink(), &expected).unwrap(),
        MarkerVerdict::Accepted
    );
    assert_eq!(file.stream_position().unwrap(), expected.len() as u64);
    *expected.last_mut().unwrap() ^= 1;
    file.seek(SeekFrom::Start(0)).unwrap();
    assert_eq!(
        validate(&mut file, m.mode(), m.nlink(), &expected).unwrap(),
        MarkerVerdict::ContextMismatch
    );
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
