//! Selected ordinary Worker pipe transport. Rust retains the original owners.
use anyhow::Result;
use std::{
    io,
    os::fd::{AsFd, AsRawFd},
    process::{ChildStderr, ChildStdout},
};

mod sealed {
    pub trait Pipe {}
    impl Pipe for std::process::ChildStdout {}
    impl Pipe for std::process::ChildStderr {}
}
pub(super) trait Pipe: AsFd + sealed::Pipe {}
impl Pipe for ChildStdout {}
impl Pipe for ChildStderr {}

extern "C" {
    fn trnm_worker_pipe_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_pipe_read_once_v1(fd: i32, output: *mut u8, length: usize) -> i64;
    fn trnm_worker_pipe_fcntl_once_v1(fd: i32, command: u64, argument: u64) -> i64;
}

fn frame(phase: u32, remaining: usize, present: bool) -> [u8; 64] {
    let mut input = [0; 64];
    input[..4].copy_from_slice(b"WPB1");
    input[4..8].copy_from_slice(&phase.to_le_bytes());
    input[8..16].copy_from_slice(&(remaining as u64).to_le_bytes());
    input[48..56].copy_from_slice(&u64::from(present).to_le_bytes());
    input
}

fn step(input: &[u8; 64]) -> [u64; 6] {
    let mut output = [0u8; 48];
    let mut scratch = [];
    // All buffers are disjoint and live for the call; HIA checks the complete
    // frame before publishing a complete action and never borrows an FD.
    let code = unsafe {
        trnm_worker_pipe_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(code, 0, "verified Worker pipe HIA frame refused");
    std::array::from_fn(|index| {
        u64::from_le_bytes(output[index * 8..index * 8 + 8].try_into().unwrap())
    })
}

fn resume(input: &mut [u8; 64], action: &[u64; 6], returned: i64) {
    input[4..8].copy_from_slice(&(action[5] as u32).to_le_bytes());
    input[8..16].copy_from_slice(&action[1].to_le_bytes());
    input[16..24].copy_from_slice(&action[2].to_le_bytes());
    input[24..32].copy_from_slice(&action[3].to_le_bytes());
    input[32..40].copy_from_slice(&returned.to_le_bytes());
}

pub(super) fn nonblocking(pipe: &impl AsFd) -> Result<()> {
    let fd = pipe.as_fd();
    let mut input = frame(3, 0, false);
    loop {
        let action = step(&input);
        match action[0] {
            0 => return Ok(()),
            6 => {
                // One F_GETFL, without a Rust or transport retry.
                let returned =
                    unsafe { trnm_worker_pipe_fcntl_once_v1(fd.as_raw_fd(), 3, action[4]) };
                resume(&mut input, &action, returned);
            }
            7 => {
                // HIA computed the original flags | O_NONBLOCK.
                let returned =
                    unsafe { trnm_worker_pipe_fcntl_once_v1(fd.as_raw_fd(), 4, action[4]) };
                resume(&mut input, &action, returned);
            }
            8 => return Err(rustix::io::Errno::from_raw_os_error(action[4] as i32).into()),
            _ => panic!("verified Worker nonblocking action differs"),
        }
    }
}

pub(super) fn drain<R: Pipe>(
    pipe: &mut Option<R>,
    bytes: &mut Vec<u8>,
    remaining: &mut usize,
) -> Result<bool> {
    let mut input = frame(0, *remaining, pipe.is_some());
    let mut action = step(&input);
    if action[0] == 0 {
        return Ok(action[3] != 0);
    }
    let mut buffer = [0u8; 8192];
    loop {
        match action[0] {
            0 => return Ok(action[3] != 0),
            1 => {
                assert_eq!(action[4], buffer.len() as u64);
                let fd = pipe.as_ref().expect("live Worker pipe action").as_fd();
                // Borrow only. No dup, close, seek, ownership transfer or retry.
                let returned = unsafe {
                    trnm_worker_pipe_read_once_v1(fd.as_raw_fd(), buffer.as_mut_ptr(), buffer.len())
                };
                resume(&mut input, &action, returned);
            }
            2 => {
                let count = usize::try_from(action[4]).expect("Worker read count fits usize");
                assert!(count <= buffer.len());
                // Preserve the original ordering including allocation/panic:
                // debit first, append with the original Vec, then another read.
                *remaining = action[1] as usize;
                bytes.extend_from_slice(&buffer[..count]);
                resume(&mut input, &action, 0);
            }
            3 => {
                // The original Rust owner runs Drop at EOF. Native owns no FD.
                *pipe = None;
                return Ok(true);
            }
            4 => return Err(io::Error::from_raw_os_error(action[4] as i32).into()),
            5 => anyhow::bail!(
                "worker adapter output limit exceeded ({} bytes)",
                super::MAX_OUTPUT_BYTES
            ),
            _ => panic!("verified Worker drain action differs"),
        }
        action = step(&input);
    }
}

#[cfg(test)]
#[path = "command_runtime_pipe_hia_tests.rs"]
mod tests;
