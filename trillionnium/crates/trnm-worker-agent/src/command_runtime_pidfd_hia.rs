//! Selected pidfd acquisition; the real success descriptor stays a Rust OwnedFd.
use rustix::{io, process::Pid};
use std::os::fd::{FromRawFd, OwnedFd};

unsafe extern "C" {
    fn trnm_worker_pidfd_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_pidfd_open_once_v1(pid: u32, flags: u32) -> i64;
}
#[cfg(test)]
static NATIVE_CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

fn frame(pid: u32) -> [u8; 32] {
    let mut input = [0; 32];
    input[..4].copy_from_slice(b"WPF1");
    input[8..12].copy_from_slice(&pid.to_le_bytes());
    input
}
fn step(input: &[u8; 32]) -> [u64; 3] {
    let mut output = [0; 24];
    let mut scratch = [];
    // SAFETY: disjoint complete live byte arrays; the source-bound HIA validates
    // the entire input before writing its fixed-size action.
    let code = unsafe {
        trnm_worker_pidfd_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(code, 0, "verified Worker pidfd frame refused");
    std::array::from_fn(|i| u64::from_le_bytes(output[i * 8..i * 8 + 8].try_into().unwrap()))
}

/// Acquire the exact original flags-zero pidfd once. No retry or authority is added.
pub(super) fn open_owned(pid: Pid) -> io::Result<OwnedFd> {
    let mut input = frame(pid.as_raw_nonzero().get() as u32);
    let action = step(&input);
    assert_eq!(action[0], 1, "verified Worker pidfd action differs");
    #[cfg(test)]
    NATIVE_CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    // SAFETY: this fixed syscall has only scalar inputs. Success yields a fresh
    // descriptor owned by this call; errors do not construct an OwnedFd.
    let returned = unsafe {
        trnm_worker_pidfd_open_once_v1(
            action[1].try_into().expect("pidfd pid bits fit u32"),
            action[2].try_into().expect("pidfd flags fit u32"),
        )
    };
    input[4..8].copy_from_slice(&1u32.to_le_bytes());
    input[16..24].copy_from_slice(&returned.to_le_bytes());
    let completed = step(&input);
    assert_eq!(completed[2], 0);
    match completed[0] {
        0 => {
            let descriptor: i32 = completed[1].try_into().expect("pidfd descriptor fits i32");
            // SAFETY: the actual successful pidfd_open syscall created exactly
            // this descriptor. Transfer it once to the original Rust owner.
            Ok(unsafe { OwnedFd::from_raw_fd(descriptor) })
        }
        2 => {
            let errno: i32 = completed[1].try_into().expect("pidfd errno fits i32");
            assert!((1..=4095).contains(&errno));
            Err(io::Errno::from_raw_os_error(errno))
        }
        _ => panic!("verified Worker pidfd completion differs"),
    }
}
#[cfg(test)]
#[path = "command_runtime_pidfd_hia_tests.rs"]
mod tests;
