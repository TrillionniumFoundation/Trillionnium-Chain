//! Native HIA scheduling for the pinned Linux File/Take read-to-end contract.
use anyhow::Result;
use std::{fs::File, io, os::fd::AsRawFd, path::Path};
extern "C" {
    fn trnm_worker_bounded_read_exact_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_bounded_read_exact_once_v1(fd: i32, output: *mut u8, length: usize) -> i64;
}
fn frame(
    phase: u64,
    bytes: &Vec<u8>,
    raw: i64,
    request: u64,
    planned: u64,
    maximum: u64,
    shorts: u64,
) -> [u8; 96] {
    let mut input = [0; 96];
    input[..4].copy_from_slice(b"BRD2");
    input[4..8].copy_from_slice(&(phase as u32).to_le_bytes());
    for (offset, value) in [
        (8, bytes.len() as u64),
        (16, bytes.capacity() as u64),
        (24, raw as u64),
        (32, request),
        (40, planned),
        (48, maximum),
        (56, shorts),
    ] {
        input[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    input
}
fn step(input: &[u8; 96]) -> [u64; 8] {
    let mut output = [0; 64];
    let mut scratch = [];
    // Exact disjoint live spans; the policy owns no pointers after returning.
    let result = unsafe {
        trnm_worker_bounded_read_exact_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(result, 0, "bounded-read exact HIA frame refused");
    std::array::from_fn(|n| u64::from_le_bytes(output[n * 8..n * 8 + 8].try_into().unwrap()))
}
pub fn read_bounded(path: &Path) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    let file = File::open(path)?;
    let mut probe = [0u8; 32];
    let mut input = frame(0, &bytes, 0, 0, 0, 8192, 0);
    loop {
        let action = step(&input);
        let amount = usize::try_from(action[2]).expect("bounded action fits usize");
        match action[0] {
            0 => {
                assert_eq!(bytes.len() as u64, action[1]);
                drop(file);
                return Ok(bytes);
            }
            1 => {
                assert_eq!(amount, probe.len());
                let raw = unsafe {
                    trnm_worker_bounded_read_exact_once_v1(
                        file.as_raw_fd(),
                        probe.as_mut_ptr(),
                        amount,
                    )
                };
                input = frame(
                    action[6], &bytes, raw, action[2], action[3], action[4], action[5],
                );
            }
            2 => {
                assert!(amount > 0 && amount <= probe.len());
                // Preserve the original initial probe's infallible append.
                bytes.extend_from_slice(&probe[..amount]);
                assert_eq!(bytes.len() as u64, action[1]);
                input = frame(action[6], &bytes, 0, 0, 0, action[4], action[5]);
            }
            3 => {
                assert_eq!(amount, 32);
                if let Err(error) = bytes.try_reserve(amount) {
                    let error = io::Error::from(error);
                    drop(file);
                    return Err(error.into());
                }
                input = frame(action[6], &bytes, 0, 0, 0, action[4], action[5]);
            }
            4 => {
                assert!(amount > 0 && amount <= bytes.capacity() - bytes.len());
                // HIA bounds the request by actual spare storage and Take's
                // remaining budget. Action 5 commits only initialized bytes.
                let raw = unsafe {
                    trnm_worker_bounded_read_exact_once_v1(
                        file.as_raw_fd(),
                        bytes.as_mut_ptr().add(bytes.len()),
                        amount,
                    )
                };
                input = frame(
                    action[6], &bytes, raw, action[2], action[3], action[4], action[5],
                );
            }
            5 => {
                assert!(amount > 0 && amount <= bytes.capacity() - bytes.len());
                assert_eq!(bytes.len() as u64 + action[2], action[1]);
                // The preceding successful raw read initialized these bytes
                // in the same live Vec allocation.
                unsafe {
                    bytes.set_len(bytes.len() + amount);
                }
                input = frame(action[6], &bytes, 0, 0, 0, action[4], action[5]);
            }
            6 => {
                let error = io::Error::from_raw_os_error(action[2] as i32);
                drop(file);
                return Err(error.into());
            }
            7 => {
                drop(file);
                anyhow::bail!("worker proc input limit");
            }
            _ => panic!("bounded-read exact HIA action differs"),
        }
    }
}
