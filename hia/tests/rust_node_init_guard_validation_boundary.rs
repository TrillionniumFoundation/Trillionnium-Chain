use std::ffi::{OsStr, OsString};
use std::fs;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::{symlink, MetadataExt};
use std::sync::atomic::{AtomicUsize, Ordering};

extern crate self as trnm_sqlite_io_boundary;
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs"]
pub mod node_init_guard_validation;
use node_init_guard_validation::{classify, GuardObservation, GuardVerdict};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
fn ensure(ok: bool, message: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(message.into())
    }
}
include!("node_init_guard_source.rs");

static CALLS: AtomicUsize = AtomicUsize::new(0);
unsafe extern "C" {
    fn __real_trnm_node_init_guards_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}
#[no_mangle]
unsafe extern "C" fn __wrap_trnm_node_init_guards_validate_hia_v1(
    input: *const u8,
    input_len: usize,
    output: *mut u8,
    output_len: usize,
    scratch: *mut u8,
    scratch_len: usize,
) -> u64 {
    CALLS.fetch_add(1, Ordering::SeqCst);
    unsafe {
        __real_trnm_node_init_guards_validate_hia_v1(
            input,
            input_len,
            output,
            output_len,
            scratch,
            scratch_len,
        )
    }
}
fn header(tag: u8) -> [u8; 66] {
    let mut result = [0; 66];
    result[..4].copy_from_slice(b"NGV1");
    result[4] = tag;
    result
}
fn put(bytes: &mut [u8; 66], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn workers(count: u64) -> [u8; 66] {
    let mut result = header(0);
    put(&mut result, 8, count);
    result
}
fn directory(is_dir: bool, link: bool) -> [u8; 66] {
    let mut result = header(1);
    result[5] = is_dir.into();
    result[6] = link.into();
    result
}
fn entry(name: &[u8], required: bool) -> [u8; 66] {
    let mut result = header(2);
    result[5] = required.into();
    put(&mut result, 8, name.len() as u64);
    let copied = name.len().min(26);
    result[40..40 + copied].copy_from_slice(&name[..copied]);
    result
}
fn inode(previous: (u64, u64), current: (u64, u64)) -> [u8; 66] {
    let mut result = header(3);
    for (at, value) in [
        (8, previous.0),
        (16, previous.1),
        (24, current.0),
        (32, current.1),
    ] {
        put(&mut result, at, value);
    }
    result
}
fn invoke(input: &[u8], capacity: usize, scratch_len: usize) -> (u64, Vec<u8>) {
    let mut guarded_input = vec![0xa7; input.len() + 32];
    guarded_input[16..16 + input.len()].copy_from_slice(input);
    let original_input = guarded_input.clone();
    let mut output = vec![0xa7; capacity + 32];
    let mut scratch = vec![0x4d; scratch_len + 32];
    let code = unsafe {
        __wrap_trnm_node_init_guards_validate_hia_v1(
            guarded_input.as_ptr().add(16),
            input.len(),
            output.as_mut_ptr().add(16),
            capacity,
            scratch.as_mut_ptr().add(16),
            scratch_len,
        )
    };
    assert_eq!(guarded_input, original_input);
    assert!(scratch.iter().all(|&b| b == 0x4d));
    assert!(output[..16].iter().all(|&b| b == 0xa7));
    assert!(output[16 + capacity..].iter().all(|&b| b == 0xa7));
    if code == 0 {
        assert!(capacity >= 8);
        assert!(output[24..].iter().all(|&b| b == 0xa7));
    } else {
        assert!(output.iter().all(|&b| b == 0xa7));
    }
    (code, output[16..16 + capacity].to_vec())
}
fn verdict(frame: &[u8; 66]) -> u64 {
    let (code, bytes) = invoke(frame, 8, 32);
    assert_eq!(code, 0);
    u64::from_le_bytes(bytes.try_into().unwrap())
}
fn typed(observation: GuardObservation<'_>, wanted: GuardVerdict) {
    let before = CALLS.load(Ordering::SeqCst);
    assert_eq!(classify(observation).unwrap(), wanted);
    assert_eq!(CALLS.load(Ordering::SeqCst), before + 1);
}
fn result_code(result: Result<()>) -> Option<String> {
    result.err().map(|error| error.to_string())
}

#[test]
fn native_workers_preserve_allowed_values_and_full_width() {
    let values = (0..=20).chain([u32::MAX as u64, (1u64 << 32) + 1, 1u64 << 63, u64::MAX]);
    for count in values {
        let expected = if [1, 2, 4, 8].contains(&count) { 0 } else { 1 };
        assert_eq!(verdict(&workers(count)), expected, "workers={count}");
    }
}
#[test]
fn native_directory_matches_all_original_metadata_facts() {
    for is_dir in [false, true] {
        for link in [false, true] {
            assert_eq!(
                verdict(&directory(is_dir, link)),
                if is_dir && !link { 0 } else { 2 }
            );
        }
    }
}
#[test]
fn native_entry_preserves_exact_unix_bytes_and_full_name_length() {
    let cases: Vec<Vec<u8>> = vec![
        vec![],
        b"owner.lock".to_vec(),
        b"owner-task-policy.required".to_vec(),
        b"owner.lock.extra".to_vec(),
        b"owner-task-policy.required.extra".to_vec(),
        b"OWNER.LOCK".to_vec(),
        b"owner.lock\0".to_vec(),
        vec![0xff, 0xfe],
        vec![b'x'; 255],
        vec![b'x'; 4096],
    ];
    for required in [false, true] {
        for name in &cases {
            let allowed =
                name == b"owner.lock" || (required && name == b"owner-task-policy.required");
            assert_eq!(verdict(&entry(name, required)), if allowed { 0 } else { 3 });
        }
        for accepted in [
            b"owner.lock".as_slice(),
            b"owner-task-policy.required".as_slice(),
        ] {
            for at in 0..accepted.len() {
                for byte in 0u8..=255 {
                    if byte == accepted[at] {
                        continue;
                    }
                    let mut changed = accepted.to_vec();
                    changed[at] = byte;
                    assert_eq!(verdict(&entry(&changed, required)), 3);
                }
            }
        }
    }
    for length in [
        27,
        255,
        u32::MAX as u64,
        (1u64 << 32) + 10,
        (1u64 << 63) + 26,
        u64::MAX,
    ] {
        let mut frame = entry(b"owner-task-policy.required", true);
        put(&mut frame, 8, length);
        assert_eq!(verdict(&frame), 3, "full name length={length}");
    }
}
#[test]
fn native_inode_compares_both_full_width_device_and_inode() {
    let values = [0, 1, u32::MAX as u64, 1u64 << 32, 1u64 << 63, u64::MAX];
    for dev in values {
        for ino in values {
            assert_eq!(verdict(&inode((dev, ino), (dev, ino))), 0);
            assert_eq!(verdict(&inode((dev, ino), (dev ^ 1, ino))), 4);
            assert_eq!(verdict(&inode((dev, ino), (dev, ino ^ (1u64 << 63)))), 4);
        }
    }
}
#[test]
fn native_malformed_frames_precede_capacity_and_preserve_all_spans() {
    let base = workers(1);
    let mut malformed: Vec<Vec<u8>> = (0..66).map(|n| base[..n].to_vec()).collect();
    let mut long = base.to_vec();
    long.push(0);
    malformed.push(long);
    for at in 0..4 {
        let mut f = base;
        f[at] ^= 1;
        malformed.push(f.to_vec());
    }
    for tag in [4, 255] {
        let mut f = base;
        f[4] = tag;
        malformed.push(f.to_vec());
    }
    for at in 5..8 {
        for byte in [1, 2, 255] {
            let mut f = base;
            f[at] = byte;
            malformed.push(f.to_vec());
        }
    }
    for at in [16, 24, 32, 40, 65] {
        let mut f = base;
        f[at] = 1;
        malformed.push(f.to_vec());
    }
    for at in [7, 8, 16, 24, 32, 40, 65] {
        let mut f = directory(true, false);
        f[at] = 1;
        malformed.push(f.to_vec());
    }
    for at in [6, 7, 16, 24, 32, 50, 65] {
        let mut f = entry(b"owner.lock", true);
        f[at] = 1;
        malformed.push(f.to_vec());
    }
    for at in [5, 6, 7, 40, 65] {
        let mut f = inode((1, 2), (1, 2));
        f[at] = 1;
        malformed.push(f.to_vec());
    }
    for f in malformed {
        for capacity in [0, 7, 8, 24] {
            for scratch in [0, 32] {
                assert_eq!(invoke(&f, capacity, scratch).0, 0xffff_ffff);
            }
        }
    }
}
#[test]
fn native_short_output_is_atomic_for_each_guard_verdict() {
    let cases = [
        (workers(1), 0),
        (workers(3), 1),
        (directory(true, false), 0),
        (directory(false, false), 2),
        (entry(b"owner.lock", false), 0),
        (entry(b"other", true), 3),
        (inode((1, 2), (1, 2)), 0),
        (inode((1, 2), (1, 3)), 4),
    ];
    for (frame, action) in cases {
        for capacity in 0..8 {
            assert_eq!(invoke(&frame, capacity, 32).0, 0xffff_fffe);
        }
        for capacity in [8, 24] {
            for scratch in [0, 32] {
                let (code, bytes) = invoke(&frame, capacity, scratch);
                assert_eq!(code, 0);
                assert_eq!(u64::from_le_bytes(bytes[..8].try_into().unwrap()), action);
            }
        }
    }
}
#[test]
fn typed_boundary_transports_facts_and_calls_real_native_once() {
    for count in [
        0,
        1,
        2,
        3,
        4,
        8,
        16,
        u32::MAX as usize,
        (1usize << 32) + 1,
        usize::MAX,
    ] {
        typed(
            GuardObservation::Workers { count },
            if [1, 2, 4, 8].contains(&count) {
                GuardVerdict::Accepted
            } else {
                GuardVerdict::Workers
            },
        );
    }
    for is_dir in [false, true] {
        for link in [false, true] {
            typed(
                GuardObservation::Directory {
                    directory: is_dir,
                    symlink: link,
                },
                if is_dir && !link {
                    GuardVerdict::Accepted
                } else {
                    GuardVerdict::Namespace
                },
            );
        }
    }
    for required in [false, true] {
        for name in [
            b"owner.lock".as_slice(),
            b"owner-task-policy.required",
            b"other",
            b"owner.lock\0",
            b"\xff",
        ] {
            let allowed =
                name == b"owner.lock" || (required && name == b"owner-task-policy.required");
            typed(
                GuardObservation::Entry {
                    name,
                    owner_marker_required: required,
                },
                if allowed {
                    GuardVerdict::Accepted
                } else {
                    GuardVerdict::NamespaceNotEmpty
                },
            );
        }
    }
    typed(
        GuardObservation::Inode {
            previous: (u64::MAX, 1u64 << 63),
            current: (u64::MAX, 1u64 << 63),
        },
        GuardVerdict::Accepted,
    );
    typed(
        GuardObservation::Inode {
            previous: (1, 2),
            current: (1, 2 + (1u64 << 32)),
        },
        GuardVerdict::NamespaceChanged,
    );
}
#[test]
fn exact_node_guard_helpers_preserve_errors_and_real_metadata_routing() {
    let root = std::path::PathBuf::from(std::env::var_os("TRNM_NODE_GUARD_TEST_ROOT").unwrap());
    let namespace = root.join("namespace");
    fs::create_dir(&namespace).unwrap();
    for name in [
        OsString::from("owner.lock"),
        OsString::from("owner-task-policy.required"),
        OsString::from_vec(vec![b'x', 0xff]),
    ] {
        fs::write(namespace.join(name), b"").unwrap();
    }
    let linked = root.join("namespace-link");
    symlink(&namespace, &linked).unwrap();
    for count in [0, 1, 2, 3, 4, 8, usize::MAX] {
        let before = CALLS.load(Ordering::SeqCst);
        let old = result_code(initialization_workers(count, false));
        assert_eq!(CALLS.load(Ordering::SeqCst), before);
        assert_eq!(result_code(initialization_workers(count, true)), old);
        assert_eq!(CALLS.load(Ordering::SeqCst), before + 1);
        assert_eq!(
            old,
            if [1, 2, 4, 8].contains(&count) {
                None
            } else {
                Some("WORKERS".into())
            }
        );
    }
    for path in [&namespace, &linked, &namespace.join("owner.lock")] {
        let observed = fs::symlink_metadata(path).unwrap();
        let before = CALLS.load(Ordering::SeqCst);
        let old = result_code(initialization_directory(
            observed.is_dir(),
            observed.file_type().is_symlink(),
            false,
        ));
        assert_eq!(CALLS.load(Ordering::SeqCst), before);
        assert_eq!(
            result_code(initialization_directory(
                observed.is_dir(),
                observed.file_type().is_symlink(),
                true
            )),
            old
        );
        assert_eq!(CALLS.load(Ordering::SeqCst), before + 1);
        assert_eq!(
            old,
            if observed.is_dir() && !observed.file_type().is_symlink() {
                None
            } else {
                Some("NAMESPACE".into())
            }
        );
    }
    let mut names = fs::read_dir(&namespace)
        .unwrap()
        .map(|entry| entry.unwrap().file_name())
        .collect::<Vec<_>>();
    names.push(OsString::from_vec(b"owner.lock\0".to_vec()));
    for name in &names {
        for required in [false, true] {
            let before = CALLS.load(Ordering::SeqCst);
            let old = result_code(initialization_entry(name, required, false));
            assert_eq!(CALLS.load(Ordering::SeqCst), before);
            assert_eq!(result_code(initialization_entry(name, required, true)), old);
            assert_eq!(CALLS.load(Ordering::SeqCst), before + 1);
            let bytes = OsStr::new(name).as_bytes();
            let allowed =
                bytes == b"owner.lock" || (required && bytes == b"owner-task-policy.required");
            assert_eq!(
                old,
                if allowed {
                    None
                } else {
                    Some("NAMESPACE_NOT_EMPTY".into())
                }
            );
        }
    }
    let observed = fs::metadata(namespace.join("owner.lock")).unwrap();
    let current = (observed.dev(), observed.ino());
    for previous in [
        current,
        (current.0 ^ 1, current.1),
        (current.0, current.1 ^ (1u64 << 63)),
    ] {
        let before = CALLS.load(Ordering::SeqCst);
        let old = result_code(initialization_inode(previous, current, false));
        assert_eq!(CALLS.load(Ordering::SeqCst), before);
        assert_eq!(
            result_code(initialization_inode(previous, current, true)),
            old
        );
        assert_eq!(CALLS.load(Ordering::SeqCst), before + 1);
        assert_eq!(
            old,
            if previous == current {
                None
            } else {
                Some("NAMESPACE_CHANGED".into())
            }
        );
    }
}
