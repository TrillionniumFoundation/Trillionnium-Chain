//! Behavioral ABI refusal fixture with an explicit mock entry, not HIA execution.
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs"]
mod boundary;

use std::sync::atomic::{AtomicU64, AtomicU8, AtomicUsize, Ordering};

static RETURN: AtomicU64 = AtomicU64::new(0);
static MUTATE: AtomicU8 = AtomicU8::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);

// This stand-in can return an ABI error with an otherwise valid Core Boolean.
// It intentionally does not link or execute the HIA classifier.
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_worker_audit_path_format_hia_v1(
    _: *const u8,
    _: usize,
    output: *mut u8,
    output_len: usize,
    scratch: *mut u8,
    scratch_len: usize,
) -> u64 {
    CALLS.fetch_add(1, Ordering::SeqCst);
    match MUTATE.load(Ordering::SeqCst) {
        1 => {
            assert!(output_len > 0);
            // SAFETY: the actual safe boundary supplies a live mutable span.
            unsafe { *output = 0 };
        }
        2 => {
            assert!(scratch_len > 0);
            // SAFETY: the actual safe boundary supplies a live mutable span.
            unsafe { *scratch = 0 };
        }
        _ => {}
    }
    RETURN.load(Ordering::SeqCst)
}

#[test]
fn packed_status_and_mutable_guard_contract() {
    let path = b"example.md";
    for (status, expected) in [(0, false), (1, true)] {
        RETURN.store(status, Ordering::SeqCst);
        assert_eq!(boundary::is_markdown(path).unwrap(), expected);
    }
    for low in [2, 3, 0xffff_fffe, 0xffff_ffff] {
        RETURN.store(low, Ordering::SeqCst);
        assert!(boundary::is_markdown(path).is_err(), "invalid low={low}");
    }
    for high in [1_u64, 2, 3, 0x8000_0000, 0xffff_ffff] {
        for low in [0_u64, 1, 2, 0xffff_ffff] {
            RETURN.store((high << 32) | low, Ordering::SeqCst);
            assert!(
                boundary::is_markdown(path).is_err(),
                "nonzero ABI status high={high}, Core low={low}"
            );
        }
    }
    for mutation in [1, 2] {
        MUTATE.store(mutation, Ordering::SeqCst);
        for low in [0, 1] {
            RETURN.store(low, Ordering::SeqCst);
            assert!(
                boundary::is_markdown(path).is_err(),
                "guard mutation={mutation}, Core low={low}"
            );
        }
    }
    assert_eq!(CALLS.load(Ordering::SeqCst), 30);
}
