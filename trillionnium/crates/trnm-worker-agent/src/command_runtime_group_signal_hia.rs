//! One actual signal to the already-owned Worker process group.
use rustix::{io, process::Pid};

unsafe extern "C" {
    fn trnm_worker_group_signal_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_group_kill_once_v1(target: i64, signal: u32) -> i64;
}
#[cfg(test)]
static NATIVE_CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

fn frame(group: u32) -> [u8; 32] {
    let mut input = [0; 32];
    input[..4].copy_from_slice(b"WGS1");
    input[8..12].copy_from_slice(&group.to_le_bytes());
    input
}
fn step(input: &[u8; 32]) -> [u64; 3] {
    let mut output = [0; 24];
    let mut scratch = [];
    // SAFETY: these are disjoint complete live arrays. HIA validates the
    // entire frame before writing its fixed-size action.
    let code = unsafe {
        trnm_worker_group_signal_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(code, 0, "verified Worker group signal frame refused");
    std::array::from_fn(|i| u64::from_le_bytes(output[i * 8..i * 8 + 8].try_into().unwrap()))
}

/// Preserve the existing group's single SIGKILL cleanup call without retry.
pub(super) fn kill_group(group: Pid) -> io::Result<()> {
    let mut input = frame(group.as_raw_nonzero().get() as u32);
    let action = step(&input);
    assert_eq!(action[0], 1, "verified Worker group signal action differs");
    #[cfg(test)]
    NATIVE_CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    // SAFETY: scalar-only Linux syscall. HIA preserves Rustix's wrapping
    // signed PID negation and the original SIGKILL; the caller retains every
    // ownership check, Child owner, cleanup order and deadline.
    let returned = unsafe {
        trnm_worker_group_kill_once_v1(
            action[1] as i64,
            action[2].try_into().expect("signal fits u32"),
        )
    };
    input[4..8].copy_from_slice(&1u32.to_le_bytes());
    input[16..24].copy_from_slice(&returned.to_le_bytes());
    let completed = step(&input);
    assert_eq!(completed[2], 0);
    match completed[0] {
        0 => {
            assert_eq!(completed[1], 0);
            Ok(())
        }
        2 => {
            let errno: i32 = completed[1].try_into().expect("signal errno fits i32");
            assert!((1..=4095).contains(&errno));
            Err(io::Errno::from_raw_os_error(errno))
        }
        _ => panic!("verified Worker group signal completion differs"),
    }
}
#[cfg(test)]
#[path = "command_runtime_group_signal_hia_tests.rs"]
mod tests;
