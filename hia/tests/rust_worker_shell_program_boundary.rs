//! Controlled native-response refusal fixture; no HIA entry is linked here.
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program_leaf.rs"]
mod boundary;

use std::sync::atomic::{AtomicU32, AtomicU8, AtomicUsize, Ordering};

static RETURN: AtomicU32 = AtomicU32::new(0);
static MUTATE: AtomicU8 = AtomicU8::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static INPUT_POINTER: AtomicUsize = AtomicUsize::new(0);
static INPUT_LENGTH: AtomicUsize = AtomicUsize::new(0);

#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_worker_shell_leaf_hia_v1(
    input: *const u8,
    input_len: usize,
    output: *mut u8,
    output_len: usize,
    scratch: *mut u8,
    scratch_len: usize,
) -> u32 {
    CALLS.fetch_add(1, Ordering::SeqCst);
    INPUT_POINTER.store(input as usize, Ordering::SeqCst);
    INPUT_LENGTH.store(input_len, Ordering::SeqCst);
    assert_eq!(output_len, 7);
    assert_eq!(scratch_len, 17);
    match MUTATE.load(Ordering::SeqCst) {
        // SAFETY: the actual safe boundary supplies these exact live spans.
        1 => unsafe { *output = 0 },
        2 => unsafe { *output.add(output_len - 1) = 0 },
        3 => unsafe { *scratch = 0 },
        4 => unsafe { *scratch.add(scratch_len - 1) = 0 },
        _ => {}
    }
    RETURN.load(Ordering::SeqCst)
}

#[test]
fn typed_u32_and_mutable_guard_refusals() {
    let leaf = "PoWeRsHeLl";
    for (value, expected) in [(0, false), (1, true)] {
        RETURN.store(value, Ordering::SeqCst);
        assert_eq!(boundary::is_forbidden(leaf).unwrap(), expected);
        assert_eq!(INPUT_POINTER.load(Ordering::SeqCst), leaf.as_ptr() as usize);
        assert_eq!(INPUT_LENGTH.load(Ordering::SeqCst), leaf.len());
    }
    for invalid in [2, 3, 255, 256, 257, 65536, 0xffff_fffe, 0xffff_ffff] {
        RETURN.store(invalid, Ordering::SeqCst);
        assert!(boundary::is_forbidden(leaf).is_err(), "full u32={invalid}");
    }
    for mutation in 1..=4 {
        MUTATE.store(mutation, Ordering::SeqCst);
        for value in [0, 1] {
            RETURN.store(value, Ordering::SeqCst);
            assert!(
                boundary::is_forbidden(leaf).is_err(),
                "mutation={mutation}, value={value}"
            );
        }
    }
    assert_eq!(CALLS.load(Ordering::SeqCst), 18);
}
