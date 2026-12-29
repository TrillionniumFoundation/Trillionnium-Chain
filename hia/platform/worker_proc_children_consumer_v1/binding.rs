//! Borrowed HIA child-list transport with typed standard-error reconstruction.

use std::error::Error;
use std::fmt;

pub type ChildrenResult<T> = Result<T, Box<dyn Error + Send + Sync>>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InvalidNativeChildren;

impl fmt::Display for InvalidNativeChildren {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("native proc children ABI integrity failure")
    }
}

impl Error for InvalidNativeChildren {}

unsafe extern "C" {
    fn trnm_worker_proc_children_hia_v1(
        input: *const u8,
        input_length: usize,
        output: *mut u8,
        output_length: usize,
        scratch: *mut u8,
        scratch_length: usize,
    ) -> u32;
}

/// Decode one bounded proc children file through exactly one native HIA call.
pub fn parse_children(bytes: &[u8]) -> ChildrenResult<Vec<u32>> {
    // Each token uses at least one byte, each large ID at least five, and
    // adjacent tokens need at least one whitespace byte. These are allocation
    // bounds only; the HIA parser decides UTF-8, numbers, ordering and uniqueness.
    let extent = bytes.len().min(1 << 20);
    let tokens = extent.div_ceil(2);
    let large = (extent + 1) / 6;
    let output_capacity = 8 + 4 * (tokens.min(10_000) + large);
    let scratch_capacity = if extent == 0 { 0 } else { 1_250 + 4 * large };
    let mut output = vec![0xa5_u8; output_capacity + 16];
    let mut scratch = vec![0x6c_u8; scratch_capacity + 16];
    // SAFETY: all spans are live, disjoint and valid for the supplied lengths.
    // The pinned six-word ABI retains no pointer and performs a synchronous call.
    let status = unsafe {
        trnm_worker_proc_children_hia_v1(
            bytes.as_ptr(),
            bytes.len(),
            output.as_mut_ptr(),
            output_capacity,
            scratch.as_mut_ptr(),
            scratch_capacity,
        )
    };
    if output[output_capacity..] != [0xa5; 16]
        || scratch[scratch_capacity..] != [0x6c; 16]
        || (status != 0
            && (output.iter().any(|byte| *byte != 0xa5)
                || scratch.iter().any(|byte| *byte != 0x6c)))
    {
        return Err(InvalidNativeChildren.into());
    }
    match status {
        0 => {
            let count = u64::from_le_bytes(output[..8].try_into().unwrap());
            if count > ((output_capacity - 8) / 4) as u64 || count > tokens as u64 {
                return Err(InvalidNativeChildren.into());
            }
            let end = 8 + count as usize * 4;
            if output[end..].iter().any(|byte| *byte != 0xa5) {
                return Err(InvalidNativeChildren.into());
            }
            let mut values = Vec::with_capacity(count as usize);
            for raw in output[8..end].chunks_exact(4) {
                let value = u32::from_le_bytes(raw.try_into().unwrap());
                if values.last().is_some_and(|previous| *previous >= value) {
                    return Err(InvalidNativeChildren.into());
                }
                values.push(value);
            }
            Ok(values)
        }
        // Standard error metadata is reconstructed only after a native refusal.
        1 => match std::str::from_utf8(bytes) {
            Err(error) => Err(error.into()),
            Ok(_) => Err(InvalidNativeChildren.into()),
        },
        4 => Err("".parse::<u32>().unwrap_err().into()),
        5 => Err("x".parse::<u32>().unwrap_err().into()),
        6 => Err("4294967296".parse::<u32>().unwrap_err().into()),
        100 if bytes.len() > (1 << 20) => Err("worker proc input limit".into()),
        _ => Err(InvalidNativeChildren.into()),
    }
}
