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

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TransactionAction {
    Success,
    TerminalRejection,
    Exhausted,
    Continue,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ReceiptSource {
    None,
    Prior,
    Current,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TransactionTransition {
    pub action: TransactionAction,
    pub receipt_source: ReceiptSource,
    pub sleep_ms: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidTransactionTransition;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LlmAttemptOutcome {
    Success,
    RetriableError,
    NonRetriableError,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LlmAction {
    Success,
    NonRetriable,
    Exhausted,
    Continue,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct LlmTransition {
    pub action: LlmAction,
    pub sleep_ms: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidLlmTransition;

unsafe extern "C" {
    fn trnm_worker_adapter_retry_policy_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_adapter_attempt_transition_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_llm_attempt_transition_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Decide the complete post-attempt LLM transition without borrowing payloads.
///
/// The caller retains the original response or error. Only its discriminant
/// crosses this boundary; returned actions must agree with that result kind.
pub fn llm_transition(
    base_ms: u64,
    attempt: u32,
    max_retries: u32,
    outcome: LlmAttemptOutcome,
) -> Result<LlmTransition, InvalidLlmTransition> {
    let mut input = [0u8; 17];
    input[..8].copy_from_slice(&base_ms.to_le_bytes());
    input[8..12].copy_from_slice(&attempt.to_le_bytes());
    input[12..16].copy_from_slice(&max_retries.to_le_bytes());
    input[16] = match outcome {
        LlmAttemptOutcome::Success => 0,
        LlmAttemptOutcome::RetriableError => 1,
        LlmAttemptOutcome::NonRetriableError => 2,
    };
    let expected_input = input;
    let mut output = [0xa5u8; 25];
    let mut scratch = [0x9cu8; 17];
    // SAFETY: the source-bound import-free Selfhost entry uses the declared
    // six-argument borrowed-buffer ABI and u32 result. These live stack arrays
    // are disjoint, and the synchronous entry retains no pointer. The output
    // includes its complete nine-byte result and a checked sentinel tail.
    let status = unsafe {
        trnm_worker_llm_attempt_transition_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0 || input != expected_input || output[9..] != [0xa5; 16] || scratch != [0x9c; 17]
    {
        return Err(InvalidLlmTransition);
    }
    let action = match (output[0], outcome) {
        (0, LlmAttemptOutcome::Success) => LlmAction::Success,
        (1, LlmAttemptOutcome::NonRetriableError) => LlmAction::NonRetriable,
        (2, LlmAttemptOutcome::RetriableError) => LlmAction::Exhausted,
        (3, LlmAttemptOutcome::RetriableError) => LlmAction::Continue,
        _ => return Err(InvalidLlmTransition),
    };
    let mut delay = [0u8; 8];
    delay.copy_from_slice(&output[1..9]);
    let sleep_ms = u64::from_le_bytes(delay);
    if action != LlmAction::Continue && sleep_ms != 0 {
        return Err(InvalidLlmTransition);
    }
    Ok(LlmTransition { action, sleep_ms })
}

/// Decide the complete post-attempt transaction transition in the native owner.
///
/// Process execution and receipt parsing have already completed. The returned
/// source selects a caller-owned receipt; no receipt bytes or pointers cross
/// this fixed-size value boundary. Any ABI refusal remains an explicit error.
pub fn transaction_transition(
    succeeded: bool,
    current_receipt: bool,
    prior_receipt: bool,
    rc: i32,
    attempt: u32,
    max_retries: u32,
    base_ms: u64,
) -> Result<TransactionTransition, InvalidTransactionTransition> {
    let mut input = [0u8; 23];
    input[0] = u8::from(succeeded);
    input[1] = u8::from(current_receipt);
    input[2] = u8::from(prior_receipt);
    input[3..7].copy_from_slice(&rc.to_le_bytes());
    input[7..11].copy_from_slice(&attempt.to_le_bytes());
    input[11..15].copy_from_slice(&max_retries.to_le_bytes());
    input[15..].copy_from_slice(&base_ms.to_le_bytes());
    let expected_input = input;
    let mut output = [0xa5u8; 26];
    let mut scratch = [0x9cu8; 17];
    // SAFETY: the exact import-free Selfhost entry has the declared borrowed
    // six-argument ABI and u32 result. All live stack arrays are disjoint and
    // remain valid for this synchronous call; the entry retains no pointer.
    // The output has its complete ten-byte result and a checked sentinel tail.
    let status = unsafe {
        trnm_worker_adapter_attempt_transition_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0 || input != expected_input || output[10..] != [0xa5; 16] || scratch != [0x9c; 17]
    {
        return Err(InvalidTransactionTransition);
    }
    let action = match output[0] {
        0 => TransactionAction::Success,
        1 => TransactionAction::TerminalRejection,
        2 => TransactionAction::Exhausted,
        3 => TransactionAction::Continue,
        _ => return Err(InvalidTransactionTransition),
    };
    let receipt_source = match output[1] {
        0 if !current_receipt && !prior_receipt => ReceiptSource::None,
        1 if !current_receipt && prior_receipt => ReceiptSource::Prior,
        2 if current_receipt => ReceiptSource::Current,
        _ => return Err(InvalidTransactionTransition),
    };
    let mut delay = [0u8; 8];
    delay.copy_from_slice(&output[2..10]);
    let sleep_ms = u64::from_le_bytes(delay);
    if action != TransactionAction::Continue && sleep_ms != 0 {
        return Err(InvalidTransactionTransition);
    }
    Ok(TransactionTransition {
        action,
        receipt_source,
        sleep_ms,
    })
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
