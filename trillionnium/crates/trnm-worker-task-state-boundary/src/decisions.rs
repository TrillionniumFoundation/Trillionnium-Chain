//! Borrowed model-output classification and exact assigned-task eligibility.
//!
//! This module exists only for an explicitly selected, source-bound Selfhost
//! build. A malformed native response is a separate contract error; it never
//! causes the Rust implementation to run again.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum InvalidDecision {
    FrameOverflow,
    Allocation,
    NativeResponse,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OutputVerdict {
    Accepted,
    Empty,
    TooLong,
}

impl OutputVerdict {
    pub fn accepted(self) -> bool {
        self == Self::Accepted
    }

    pub fn code(self) -> &'static str {
        match self {
            Self::Accepted => "ok",
            Self::Empty => "empty_output",
            Self::TooLong => "output_too_long",
        }
    }
}

unsafe extern "C" {
    fn trnm_worker_model_output_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_assigned_eligibility_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Classify the entire borrowed UTF-8 output without copying or allocating it.
pub fn verify_model_output(text: &str, max_chars: usize) -> Result<OutputVerdict, InvalidDecision> {
    let mut output = [0xa5u8; 17];
    let mut scratch = [0x9cu8; 24];
    scratch[..8].copy_from_slice(&(max_chars as u64).to_le_bytes());
    let expected_scratch = scratch;
    // SAFETY: the build script binds the unique import-free Selfhost symbol
    // and its six-argument borrowed-buffer ABI. `text` remains live and shared;
    // the two exclusive stack arrays are disjoint from it and from each other.
    // The synchronous HIA entry retains no pointer and owns no external state.
    let status = unsafe {
        trnm_worker_model_output_hia_v1(
            text.as_ptr(),
            text.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0 || output[1..] != [0xa5; 16] || scratch != expected_scratch {
        return Err(InvalidDecision::NativeResponse);
    }
    match output[0] {
        0 => Ok(OutputVerdict::Accepted),
        1 => Ok(OutputVerdict::Empty),
        2 => Ok(OutputVerdict::TooLong),
        _ => Err(InvalidDecision::NativeResponse),
    }
}

/// Preserve `None` versus `Some("")` and the original status-first decision.
///
/// Framing copies the three strings into one owned request; its checked size
/// has no policy ceiling. Allocation failure is explicit and is not a business
/// skip reason. The HIA component itself has no heap allocation or I/O.
pub fn assigned_skip_reason(
    status_text: &str,
    assigned_worker: Option<&str>,
    worker: &str,
) -> Result<Option<&'static str>, InvalidDecision> {
    let assigned = assigned_worker.unwrap_or("");
    let length = 40usize
        .checked_add(status_text.len())
        .and_then(|value| value.checked_add(assigned.len()))
        .and_then(|value| value.checked_add(worker.len()))
        .ok_or(InvalidDecision::FrameOverflow)?;
    let mut input = Vec::new();
    input
        .try_reserve_exact(length)
        .map_err(|_| InvalidDecision::Allocation)?;
    input.extend_from_slice(b"WAEL0001");
    for word in [
        u64::from(assigned_worker.is_some()),
        status_text.len() as u64,
        assigned.len() as u64,
        worker.len() as u64,
    ] {
        input.extend_from_slice(&word.to_le_bytes());
    }
    input.extend_from_slice(status_text.as_bytes());
    input.extend_from_slice(assigned.as_bytes());
    input.extend_from_slice(worker.as_bytes());
    let mut output = [0xa5u8; 32];
    let mut scratch = [0x9cu8; 17];
    // SAFETY: the archive and unique symbol are verified before linking. The
    // immutable request and both exclusive arrays have disjoint live extents;
    // no pointer survives this synchronous, import-free HIA call.
    let status = unsafe {
        trnm_worker_assigned_eligibility_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0
        || &output[..8] != b"WAER0001"
        || output[16..] != [0xa5; 16]
        || scratch != [0x9c; 17]
    {
        return Err(InvalidDecision::NativeResponse);
    }
    let mut reason = [0; 8];
    reason.copy_from_slice(&output[8..16]);
    match u64::from_le_bytes(reason) {
        0 => Ok(None),
        1 => Ok(Some("status_not_assigned")),
        2 => Ok(Some("assigned_worker_missing")),
        3 => Ok(Some("assigned_worker_mismatch")),
        _ => Err(InvalidDecision::NativeResponse),
    }
}
