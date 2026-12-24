//! Exact pure byte-extent decision for a UTF-8 JSON payload plus LF.
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ByteExtentError {
    Overflow,
    Capacity,
    InvalidNativeResponse,
}

impl fmt::Display for ByteExtentError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::Overflow => "worker journal length overflow",
            Self::Capacity => "worker journal byte capacity",
            Self::InvalidNativeResponse => {
                "native worker journal byte extent returned an invalid result"
            }
        })
    }
}
impl std::error::Error for ByteExtentError {}

unsafe extern "C" {
    fn trnm_worker_journal_byte_extent_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Preserve checked addition before the byte capacity comparison.
pub fn check(left: usize, right: usize) -> Result<(), ByteExtentError> {
    let mut raw = [0_u8; 16];
    raw[..8].copy_from_slice(&(left as u64).to_le_bytes());
    raw[8..].copy_from_slice(&(right as u64).to_le_bytes());
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: the pinned synchronous import-free entry takes an immutable
    // fixed-size input and two disjoint writable live stack buffers.
    let status = unsafe {
        trnm_worker_journal_byte_extent_hia_v1(
            raw.as_ptr(),
            raw.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] {
        return Err(ByteExtentError::InvalidNativeResponse);
    }
    match status {
        0 => Ok(()),
        1 => Err(ByteExtentError::Overflow),
        2 => Err(ByteExtentError::Capacity),
        _ => Err(ByteExtentError::InvalidNativeResponse),
    }
}
