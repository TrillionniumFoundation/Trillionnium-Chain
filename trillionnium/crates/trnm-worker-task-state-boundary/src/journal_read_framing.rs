//! Borrowed raw bytes to the exact retained final-newline framing predicate.
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidNativeReadFraming;

impl fmt::Display for InvalidNativeReadFraming {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("native worker journal read-framing returned an invalid result")
    }
}
impl std::error::Error for InvalidNativeReadFraming {}

unsafe extern "C" {
    fn trnm_worker_journal_read_framing_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

pub fn is_complete(bytes: &[u8]) -> Result<bool, InvalidNativeReadFraming> {
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: the exact source-bound synchronous import-free entry receives
    // an immutable raw byte slice and two disjoint live writable buffers.
    let status = unsafe {
        trnm_worker_journal_read_framing_hia_v1(
            bytes.as_ptr(),
            bytes.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] {
        return Err(InvalidNativeReadFraming);
    }
    match status {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(InvalidNativeReadFraming),
    }
}
