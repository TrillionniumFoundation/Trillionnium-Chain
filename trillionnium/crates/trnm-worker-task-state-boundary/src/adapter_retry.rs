//! Fixed-size retry policy for the explicitly selected Worker Selfhost build.
//!
//! The request, response and unused scratch remain on the caller's stack. A
//! malformed native response is a contract error and cannot select Rust retry.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RetryDecision {
    pub delay_ms: u64,
    pub should_retry: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidRetryDecision;

unsafe extern "C" {
    fn trnm_worker_adapter_retry_policy_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Calculate the saturating delay and exact retry predicate in one native call.
pub fn policy(
    base_ms: u64,
    attempt: u32,
    max_retries: u32,
    retriable: bool,
) -> Result<RetryDecision, InvalidRetryDecision> {
    let mut input = [0u8; 17];
    input[..8].copy_from_slice(&base_ms.to_le_bytes());
    input[8..12].copy_from_slice(&attempt.to_le_bytes());
    input[12..16].copy_from_slice(&max_retries.to_le_bytes());
    input[16] = u8::from(retriable);
    let expected_input = input;
    let mut output = [0xa5u8; 25];
    let mut scratch = [0x9cu8; 17];
    // SAFETY: the build script binds the unique import-free Selfhost entry and
    // its six-argument borrowed-buffer ABI. All three live stack arrays have
    // disjoint extents, and the synchronous call retains no pointer. The exact
    // 17-byte request and complete response/scratch extents are passed below.
    let status = unsafe {
        trnm_worker_adapter_retry_policy_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0
        || input != expected_input
        || output[9..] != [0xa5; 16]
        || scratch != [0x9c; 17]
        || output[8] > 1
    {
        return Err(InvalidRetryDecision);
    }
    let mut delay = [0u8; 8];
    delay.copy_from_slice(&output[..8]);
    Ok(RetryDecision {
        delay_ms: u64::from_le_bytes(delay),
        should_retry: output[8] == 1,
    })
}
