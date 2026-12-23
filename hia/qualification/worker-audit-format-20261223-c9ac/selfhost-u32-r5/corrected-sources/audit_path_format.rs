//! Borrowed raw Unix path transport for the native audit export classifier.
//!
//! HIA owns filename/extension selection and ASCII-insensitive comparison. This
//! boundary passes the complete original byte slice without copying or capping it.

use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidNativeFormat;

impl fmt::Display for InvalidNativeFormat {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("native audit path format returned an invalid result")
    }
}

impl std::error::Error for InvalidNativeFormat {}

unsafe extern "C" {
    fn trnm_worker_audit_path_format_hia_v1(
        path: *const u8,
        path_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Classify the original raw path. No file is opened and no path is normalized.
pub fn is_markdown(path: &[u8]) -> Result<bool, InvalidNativeFormat> {
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: the pinned Selfhost entry implements exactly
    // f0(readbuf, mutbuf, mutbuf) -> u32 and retains no pointers. The read-only
    // path and both mutable stack buffers are live and disjoint throughout
    // the synchronous call. The unused buffers are checked on return.
    let verdict = unsafe {
        trnm_worker_audit_path_format_hia_v1(
            path.as_ptr(),
            path.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] {
        return Err(InvalidNativeFormat);
    }
    match verdict {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(InvalidNativeFormat),
    }
}
