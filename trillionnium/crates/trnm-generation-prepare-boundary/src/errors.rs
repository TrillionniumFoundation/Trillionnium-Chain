//! GE32 transports original failures without repeating business logic.
//!
//! The live, exclusively borrowed invocation owns every physical/callback error.
//! HIA returns only its matching token. No rusqlite/Io error is reconstructed
//! from text, and no failure packet contains an invocation checkpoint.
use std::{fmt, io};

pub const MAGIC: &[u8; 4] = b"GE32";
pub const PACKET_BYTES: usize = 64;
pub const ABI_VERSION: u32 = 1;

/// Stable IDs are one-based positions. Append only; never reorder or reuse.
pub const INVALID_REASONS: [&str; 57] = [
    "GENERATION_ARITHMETIC",
    "GENERATION_CANCEL_TOO_LATE",
    "GENERATION_CANONICAL_PAYMENT_BINDING",
    "GENERATION_CLOCK_CONTINUITY_UNKNOWN",
    "GENERATION_COMMITTED_READBACK",
    "GENERATION_DISPATCH_FENCE",
    "GENERATION_EVENT_SIZE",
    "GENERATION_EXTERNAL_EXPECTATION",
    "GENERATION_FAILURE_REPLAY",
    "GENERATION_FOREIGN_DATABASE",
    "GENERATION_FULL_VERDICT_BINDING",
    "GENERATION_JOB_REPLAY",
    "GENERATION_JOB_UNKNOWN",
    "GENERATION_JOURNAL_ENCODING",
    "GENERATION_JOURNAL_HEAD",
    "GENERATION_JOURNAL_IDENTITY",
    "GENERATION_JOURNAL_LIMIT",
    "GENERATION_JOURNAL_ROOT",
    "GENERATION_JOURNAL_ROOT_SIZE",
    "GENERATION_JOURNAL_SEQUENCE",
    "GENERATION_JOURNAL_WRITE",
    "GENERATION_NATIVE_CONTEXT",
    "GENERATION_NATIVE_OUTPUT",
    "GENERATION_NATIVE_PIN",
    "GENERATION_NATIVE_REPIN",
    "GENERATION_NATIVE_ROW",
    "GENERATION_NATIVE_SOURCE",
    "GENERATION_NATIVE_SOURCE_CLOSED",
    "GENERATION_NATIVE_SOURCE_MISSING",
    "GENERATION_ORIGINAL_DEADLINE",
    "GENERATION_PAYMENT_FENCE",
    "GENERATION_PAYMENT_JOURNAL_CHANGED",
    "GENERATION_PAYMENT_REOBSERVATION",
    "GENERATION_PAYMENT_UNRECORDED",
    "GENERATION_PROVIDER_IDENTITY",
    "GENERATION_RECEIPT_BINDING",
    "GENERATION_RECORD_LIMIT",
    "GENERATION_RECOVERY_TRANSACTION_HEAD",
    "GENERATION_SETTLEMENT_FENCE",
    "GENERATION_SETTLEMENT_REPLAY",
    "GENERATION_SETTLEMENT_UNKNOWN",
    "GENERATION_SETTLEMENT_WIRE",
    "GENERATION_STALE_OWNER_SNAPSHOT",
    "GENERATION_STATEMENT",
    "GENERATION_STATEMENT_REPLAY",
    "GENERATION_STORE_CONFIGURATION",
    "GENERATION_STORE_FILE",
    "GENERATION_STORE_SCHEMA",
    "GENERATION_TASK_REPLAY",
    "GENERATION_TERMINAL_REPLAY",
    "GENERATION_UNKNOWN",
    "GENERATION_UNKNOWN_FULL_RESERVATION",
    "GENERATION_VERDICT_REPLAY",
    "GENERATION_VERIFICATION_FENCE",
    "GENERATION_VERIFICATION_REPIN",
    "GENERATION_RECOVERY_FENCE_ACTIVE",
    "GENERATION_RECOVERY_SEQUENCE",
];

pub fn invalid_reason(code: u32) -> Option<&'static str> {
    code.checked_sub(1)
        .and_then(|index| INVALID_REASONS.get(index as usize))
        .copied()
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u32)]
pub enum CommitPhase {
    /// No generation-journal COMMIT was issued. An external claim may exist.
    NotAttempted = 0,
    /// COMMIT was issued, but its successful completion was not established.
    AttemptedUncertain = 1,
    /// COMMIT completed; a later readback or cleanup still failed.
    Acknowledged = 2,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ErrorAbiFault(pub &'static str);

impl fmt::Display for ErrorAbiFault {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}

impl std::error::Error for ErrorAbiFault {}

/// Original objects retained by mechanical I/O or the real owner callback.
/// Arbitrary error sources inside rusqlite's boxed variants remain owned here.
#[derive(Debug)]
pub enum RetainedCause<E> {
    Callback(E),
    Store(rusqlite::Error),
    Io(io::Error),
}

impl<E> RetainedCause<E> {
    pub(crate) fn kind(&self) -> u32 {
        match self {
            Self::Callback(_) => 2,
            Self::Store(_) => 3,
            Self::Io(_) => 4,
        }
    }
}

/// One original failure retained until all invocation cleanup has completed.
/// The token is local to this live invocation; it is not serialized authority.
#[derive(Debug)]
pub struct RetainedError<E> {
    pub token: u64,
    pub cause: RetainedCause<E>,
}

#[derive(Debug)]
pub enum DecodedError<E> {
    Invalid(&'static str),
    Callback(E),
    Store(rusqlite::Error),
    Io(io::Error),
}

#[derive(Debug)]
pub struct DecodedFailure<E> {
    pub commit_phase: CommitPhase,
    pub error: DecodedError<E>,
}

fn word32(raw: &[u8], at: usize) -> u32 {
    let mut word = [0; 4];
    word.copy_from_slice(&raw[at..at + 4]);
    u32::from_le_bytes(word)
}

fn word64(raw: &[u8], at: usize) -> u64 {
    let mut word = [0; 8];
    word.copy_from_slice(&raw[at..at + 8]);
    u64::from_le_bytes(word)
}

fn need(condition: bool, message: &'static str) -> Result<(), ErrorAbiFault> {
    if condition {
        Ok(())
    } else {
        Err(ErrorAbiFault(message))
    }
}

/// Decode one complete failure, moving its original cause at most once.
/// Every validation finishes before the retained slot is consumed.
/// Neither a malformed packet nor an unrelated token discards the original cause.
pub fn decode_error<E>(
    raw: &[u8],
    retained: &mut Option<RetainedError<E>>,
) -> Result<DecodedFailure<E>, ErrorAbiFault> {
    need(
        raw.len() == PACKET_BYTES,
        "GE32 requires one exact 64-byte failure packet",
    )?;
    need(
        &raw[..4] == MAGIC && word32(raw, 4) == ABI_VERSION,
        "GE32 magic or version differs",
    )?;
    need(
        word64(raw, 24) == 0
            && word64(raw, 32) == 0
            && word64(raw, 40) == 0
            && word32(raw, 52) == 0
            && word64(raw, 56) == 0,
        "GE32 unused fields, diagnostic lengths or reserved fields are nonzero",
    )?;
    let commit_phase = match word32(raw, 48) {
        0 => CommitPhase::NotAttempted,
        1 => CommitPhase::AttemptedUncertain,
        2 => CommitPhase::Acknowledged,
        _ => return Err(ErrorAbiFault("GE32 commit phase is unknown")),
    };
    let kind = word32(raw, 8);
    let detail = word32(raw, 12);
    let argument = word64(raw, 16);
    let error = if kind == 1 {
        need(argument == 0, "GE32 Invalid carries no retained token")?;
        need(
            retained.is_none(),
            "GE32 Invalid cannot discard an original retained cause",
        )?;
        DecodedError::Invalid(
            invalid_reason(detail).ok_or(ErrorAbiFault("GE32 Invalid reason is unknown"))?,
        )
    } else {
        need(
            matches!(kind, 2..=4) && detail == 0 && argument != 0,
            "GE32 requires a recognized original-error token",
        )?;
        need(
            kind != 2 || commit_phase == CommitPhase::NotAttempted,
            "GE32 prepare callback failure cannot follow journal COMMIT",
        )?;
        need(
            retained
                .as_ref()
                .is_some_and(|saved| saved.token == argument && saved.cause.kind() == kind),
            "GE32 token or kind has no exact original retained cause",
        )?;
        let saved = retained
            .take()
            .ok_or(ErrorAbiFault("GE32 original cause was already consumed"))?;
        match saved.cause {
            RetainedCause::Callback(cause) => DecodedError::Callback(cause),
            RetainedCause::Store(cause) => DecodedError::Store(cause),
            RetainedCause::Io(cause) => DecodedError::Io(cause),
        }
    };
    Ok(DecodedFailure {
        commit_phase,
        error,
    })
}
