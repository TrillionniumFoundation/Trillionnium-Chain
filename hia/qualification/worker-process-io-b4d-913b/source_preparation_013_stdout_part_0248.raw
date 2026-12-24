//! Borrowed valid UTF-8 to the exact retained first raw CR/LF scanner.
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidNativeAppendLineBreak;

impl fmt::Display for InvalidNativeAppendLineBreak {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("native worker journal append line-break returned an invalid result")
    }
}
impl std::error::Error for InvalidNativeAppendLineBreak {}

unsafe extern "C" {
    fn trnm_worker_journal_append_line_break_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

pub fn has_break(line: &str) -> Result<bool, InvalidNativeAppendLineBreak> {
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: the exact source-bound synchronous import-free entry receives
    // an immutable validated string and two disjoint live writable buffers.
    let status = unsafe {
        trnm_worker_journal_append_line_break_hia_v1(
            line.as_ptr(),
            line.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] {
        return Err(InvalidNativeAppendLineBreak);
    }
    match status {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(InvalidNativeAppendLineBreak),
    }
}
