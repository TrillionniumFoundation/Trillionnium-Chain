//! Borrowed valid Rust UTF-8 text to the exact pure record-capacity kernel.
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidNativeRecordCapacity;

impl fmt::Display for InvalidNativeRecordCapacity {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("native worker journal record count returned an invalid result")
    }
}
impl std::error::Error for InvalidNativeRecordCapacity {}

unsafe extern "C" {
    fn trnm_worker_journal_record_capacity_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Count nonblank LF-delimited lines, capped at the original limit plus one.
/// UTF-8 is guaranteed by the type; no bytes or pointers escape.
pub fn count(raw: &str) -> Result<usize, InvalidNativeRecordCapacity> {
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: source-bound import-free synchronous Selfhost entry takes an
    // immutable validated str and two disjoint live stack buffers.
    let count = unsafe {
        trnm_worker_journal_record_capacity_hia_v1(
            raw.as_ptr(),
            raw.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] || count > 100_001 {
        return Err(InvalidNativeRecordCapacity);
    }
    Ok(count as usize)
}
