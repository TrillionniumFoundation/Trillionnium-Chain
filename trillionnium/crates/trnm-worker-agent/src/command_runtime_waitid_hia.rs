//! Selected borrowed Linux waitid calls. Rust keeps every Child and OwnedFd.
use rustix::{io, process::Pid};
#[cfg(any(
    test,
    not(all(feature = "worker-native-owner-candidate", worker_native_owner_hia))
))]
use std::os::fd::{AsRawFd, BorrowedFd};

unsafe extern "C" {
    fn trnm_worker_waitid_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_waitid_once_v1(kind: u32, id: u32, information: *mut u8, options: u32) -> i64;
}

#[repr(C, align(8))]
struct Information([u8; 128]);

#[cfg(test)]
static NATIVE_CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

fn frame(mode: u32, id: u32) -> [u8; 160] {
    let mut input = [0; 160];
    input[..4].copy_from_slice(b"WWI1");
    input[8..12].copy_from_slice(&mode.to_le_bytes());
    input[12..16].copy_from_slice(&id.to_le_bytes());
    input
}

fn step(input: &[u8; 160]) -> [u64; 4] {
    let mut output = [0; 32];
    let mut scratch = [];
    // SAFETY: all buffers are disjoint and live for this synchronous call.
    // The source-bound HIA function checks the complete frame before writing.
    let code = unsafe {
        trnm_worker_waitid_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(code, 0, "verified Worker waitid frame refused");
    std::array::from_fn(|index| {
        u64::from_le_bytes(output[index * 8..index * 8 + 8].try_into().unwrap())
    })
}

fn wait_once(mode: u32, id: u32) -> io::Result<bool> {
    let mut input = frame(mode, id);
    let requested = step(&input);
    assert_eq!(requested[0], 1, "verified Worker waitid action differs");
    let mut information = Information([0; 128]);
    #[cfg(test)]
    NATIVE_CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    // SAFETY: HIA supplies the restricted original idtype/id/options. The
    // aligned, zeroed siginfo object is writable for the complete kernel ABI.
    // Borrowed pidfds stay live at the caller. No open, dup, close or retry.
    let returned = unsafe {
        trnm_worker_waitid_once_v1(
            requested[1].try_into().expect("waitid type fits u32"),
            requested[2].try_into().expect("waitid id fits u32"),
            information.0.as_mut_ptr(),
            requested[3].try_into().expect("waitid options fit u32"),
        )
    };
    input[4..8].copy_from_slice(&1u32.to_le_bytes());
    input[24..32].copy_from_slice(&returned.to_le_bytes());
    input[32..].copy_from_slice(&information.0);
    let completed = step(&input);
    assert_eq!(&completed[2..], &[0, 0]);
    match completed[0] {
        0 => {
            assert!(completed[1] <= 1);
            Ok(completed[1] != 0)
        }
        2 => {
            let errno: i32 = completed[1].try_into().expect("waitid errno fits i32");
            assert!((1..=4095).contains(&errno));
            Err(io::Errno::from_raw_os_error(errno))
        }
        _ => panic!("verified Worker waitid completion differs"),
    }
}

/// Observe the owned leader while preserving its unreaped PID/group pin.
pub(super) fn observe_leader(pid: Pid) -> io::Result<bool> {
    wait_once(0, pid.as_raw_nonzero().get() as u32)
}

/// Reap only the already-classified adopted child identified by this pidfd.
#[cfg(any(
    test,
    not(all(feature = "worker-native-owner-candidate", worker_native_owner_hia))
))]
pub(super) fn reap_adopted(descriptor: BorrowedFd<'_>) -> io::Result<()> {
    wait_once(1, descriptor.as_raw_fd() as u32).map(|_| ())
}

#[cfg(test)]
#[path = "command_runtime_waitid_hia_tests.rs"]
mod tests;
