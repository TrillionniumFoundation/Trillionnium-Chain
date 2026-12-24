//! Borrowed leaf transport for the explicitly selected Worker shell classifier.
//!
//! The caller retains Rust Path leaf/fallback observation. HIA owns ASCII case
//! folding and exact full-name membership; this boundary performs neither.

use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidShellProgramDecision;

impl fmt::Display for InvalidShellProgramDecision {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("native shell classifier returned an invalid result")
    }
}

impl std::error::Error for InvalidShellProgramDecision {}

unsafe extern "C" {
    fn trnm_worker_shell_program_hia_v1(
        leaf: *const u8,
        leaf_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Classify the complete observed leaf without copying, capping or normalizing it.
pub fn is_forbidden(leaf: &str) -> Result<bool, InvalidShellProgramDecision> {
    let mut output = [0xa5; 7];
    let mut scratch = [0x7d; 17];
    // SAFETY: the source-bound Selfhost object implements exactly the six-buffer
    // f0(readbuf, mutbuf, mutbuf) -> u32 ABI. The borrowed UTF-8 leaf and exclusive
    // stack arrays are live and disjoint. The synchronous read-only entry retains
    // no pointer. Both otherwise-unused mutable spans are checked on return.
    let verdict = unsafe {
        trnm_worker_shell_program_hia_v1(
            leaf.as_ptr(),
            leaf.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output != [0xa5; 7] || scratch != [0x7d; 17] {
        return Err(InvalidShellProgramDecision);
    }
    match verdict {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(InvalidShellProgramDecision),
    }
}
