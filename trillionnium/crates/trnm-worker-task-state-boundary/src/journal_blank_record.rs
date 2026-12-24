//! Valid UTF-8 line to the exact retained Unicode White_Space classifier.
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidNativeBlankRecord;

impl fmt::Display for InvalidNativeBlankRecord {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("native worker journal blank-record returned an invalid result")
    }
}
impl std::error::Error for InvalidNativeBlankRecord {}

unsafe extern "C" {
    fn trnm_worker_journal_blank_record_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Same predicate as str::trim().is_empty() over a validated UTF-8 string.
pub fn is_blank(line: &str) -> Result<bool, InvalidNativeBlankRecord> {
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: the exact source-bound synchronous import-free entry receives
    // an immutable validated str and two disjoint writable live stack buffers.
    let status = unsafe {
        trnm_worker_journal_blank_record_hia_v1(
            line.as_ptr(),
            line.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] {
        return Err(InvalidNativeBlankRecord);
    }
    match status {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(InvalidNativeBlankRecord),
    }
}
