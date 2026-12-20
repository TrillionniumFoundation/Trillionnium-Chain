//! Checked six-fact Ack verdict from the selected import-free HIA entry.
//!
//! Receipt I/O, receipt normalization and diagnostic strings belong to the
//! caller. This boundary transfers only six booleans and never retries Rust.

const GUARD: usize = 17;
const FILL: u8 = 0xa5;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AckFlushVerdict {
    Accepted,
    MissingReceipt,
    CommitRejected,
    DeterministicRejected,
    Transient,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VerdictError {
    NativeRefusal,
    InvalidResponse,
}

unsafe extern "C" {
    fn trnm_worker_ack_flush_verdict_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Facts are commit/reveal success, commit/reveal receipt presence, then
/// commit/reveal terminal status. The HIA kernel owns their full precedence.
pub fn classify(facts: [bool; 6]) -> Result<AckFlushVerdict, VerdictError> {
    let input = facts.map(u8::from);
    let mut output = [FILL; 5 + GUARD];
    let mut scratch = [0x9c; GUARD];
    // SAFETY: the source-bound build supplies this exact import-free symbol
    // with six borrowed-buffer arguments and a u32 return. Three disjoint
    // stack arrays remain live during the synchronous call. Its five-byte
    // output extent excludes the outer guard; no pointer is retained.
    let status = unsafe {
        trnm_worker_ack_flush_verdict_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            5,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if input != facts.map(u8::from) || output[5..] != [FILL; GUARD] || scratch != [0x9c; GUARD] {
        return Err(VerdictError::InvalidResponse);
    }
    if status != 0 {
        return if status == 1 && output[..5] == [FILL; 5] {
            Err(VerdictError::NativeRefusal)
        } else {
            Err(VerdictError::InvalidResponse)
        };
    }
    if output[1..5] != [0; 4] {
        return Err(VerdictError::InvalidResponse);
    }
    match output[0] {
        0 => Ok(AckFlushVerdict::Accepted),
        1 => Ok(AckFlushVerdict::MissingReceipt),
        2 => Ok(AckFlushVerdict::CommitRejected),
        3 => Ok(AckFlushVerdict::DeterministicRejected),
        4 => Ok(AckFlushVerdict::Transient),
        _ => Err(VerdictError::InvalidResponse),
    }
}
