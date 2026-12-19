//! Genuine owned errors from a borrowed, live automatic continuation failure.
//!
//! The sealed failure view borrows the actual continuation and its Rust guard.
//! This mapper neither releases resources nor resumes the operation. JSON uses
//! the same-invocation owned diagnostic; UTF-8 uses the actual retained history.
//! No caller-supplied record, address, journal path, or synthetic history is
//! admitted. Original allocation, clock, unwind, and Worker selection remain
//! separate qualification obligations.

use anyhow::Context as _;
use std::fmt;
use std::io::{Read, Write};

use crate::private_automatic_continuation::{BorrowedPendingFailure, Phase};
use trnm_worker_task_state_boundary::private_owner::{Category, NativeStatus};

#[path = "../worker_private_automatic_submission_v2/serde_error.rs"]
mod genuine;

const MAX_HISTORY: u64 = 64 * 1024 * 1024;
const NO_FIELD: u64 = u64::MAX;

/// Explicit refusal of an unavailable or unqualified error representation.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RefusedPending(&'static str);

impl fmt::Display for RefusedPending {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}
impl std::error::Error for RefusedPending {}

fn require(value: bool, reason: &'static str) -> Result<(), RefusedPending> {
    if value {
        Ok(())
    } else {
        Err(RefusedPending(reason))
    }
}

fn word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(
        raw[offset..offset + 8]
            .try_into()
            .expect("admitted fixed diagnostic header"),
    )
}

fn size(value: u64) -> Result<usize, RefusedPending> {
    usize::try_from(value).map_err(|_| RefusedPending("diagnostic extent exceeds host size"))
}

/// Check all published fields available without reading the original journal.
///
/// Row/LF contents and physical row counting were decided by the same genuine
/// native invocation. This view binds its retained header, exact decoder body
/// and decoded token. It does not independently reconstruct absent row bytes.
fn checked_diagnostic(raw: &[u8]) -> Result<genuine::SubmissionDiagnostic<'_>, RefusedPending> {
    require(raw.len() >= 320, "truncated owned JSON diagnostic")?;
    require(
        &raw[..8] == b"WARDS002",
        "owned JSON diagnostic tag differs",
    )?;
    require(
        word(raw, 8) == raw.len() as u64,
        "owned JSON diagnostic length differs",
    )?;
    let row_number = word(raw, 16);
    let row_offset = word(raw, 24);
    let row_bytes = word(raw, 32);
    let history_bytes = word(raw, 40);
    let payload_len = word(raw, 48);
    let active_field = word(raw, 56);
    require(
        history_bytes > 0 && history_bytes <= MAX_HISTORY,
        "invalid owned history extent",
    )?;
    require(
        row_bytes > 0,
        "empty rows cannot publish a JSON decoder diagnostic",
    )?;
    require(
        row_offset
            .checked_add(row_bytes)
            .is_some_and(|end| end < history_bytes),
        "owned row exceeds its complete history",
    )?;
    require(
        row_number > 0
            && row_number <= row_offset.saturating_add(1)
            && ((row_offset == 0) == (row_number == 1)),
        "owned physical row is inconsistent with its offset",
    )?;
    require(
        payload_len.checked_add(320) == Some(raw.len() as u64),
        "owned decoded payload length differs",
    )?;

    let header = &raw[64..320];
    require(
        &header[..8] == b"WJSUBD01",
        "SubmissionRecord diagnostic tag differs",
    )?;
    require(
        word(header, 8) == 256,
        "SubmissionRecord diagnostic extent differs",
    )?;
    require(
        header[96..].iter().all(|byte| *byte == 0),
        "SubmissionRecord reserved words differ",
    )?;
    let code = word(header, 40);
    let category = match code {
        1..=4 => 3,
        5..=19 => 1,
        40..=46 => 2,
        _ => return Err(RefusedPending("unknown SubmissionRecord diagnostic code")),
    };
    require(
        word(header, 32) == category,
        "SubmissionRecord category differs from its code",
    )?;
    require(
        word(header, 16) == 1,
        "an original journal row has one parser line",
    )?;
    let column = word(header, 24);
    require(
        column > 0 && column <= row_bytes,
        "SubmissionRecord column exceeds its row",
    )?;
    let kind = word(header, 48);
    let bits = word(header, 56);
    let begin = word(header, 64);
    let end = word(header, 72);
    require(
        begin <= end && end <= row_bytes,
        "unexpected token exceeds its row",
    )?;
    let field = word(header, 80);
    let sequence_len = word(header, 88);
    let active_matches = match code {
        40 | 41 => active_field == field,
        44 | 45 => matches!(active_field, 1 | 3),
        46 => matches!(active_field, 2 | 4..=8),
        _ => active_field == NO_FIELD,
    };
    require(
        active_matches,
        "active field differs from the original decoder branch",
    )?;
    if code < 43 {
        require(
            (begin, end, kind, bits) == (0, 0, 0, 0),
            "non-token diagnostic carries an unexpected token",
        )?;
    }
    let unexpected_str = if kind == 6 {
        require(
            matches!(code, 43 | 44),
            "this original error cannot carry a string",
        )?;
        require(
            bits == payload_len,
            "decoded token length differs from its kind payload",
        )?;
        require(
            end - begin >= 2 && payload_len <= end - begin - 2,
            "decoded string exceeds its original token extent",
        )?;
        Some(
            std::str::from_utf8(&raw[320..])
                .map_err(|_| RefusedPending("decoded token is not UTF-8"))?,
        )
    } else {
        require(
            payload_len == 0,
            "a non-string diagnostic carries decoded bytes",
        )?;
        None
    };
    Ok(genuine::SubmissionDiagnostic {
        line: 1,
        column: size(column)?,
        code,
        kind,
        bits,
        field,
        sequence_len: size(sequence_len)?,
        unexpected_str,
    })
}

fn standard_error(detail: u32) -> Result<std::io::Error, RefusedPending> {
    match detail {
        1..=4095 => Ok(std::io::Error::from_raw_os_error(detail as i32)),
        // Use public standard-library operations to obtain their real static
        // error representations; Error::new(ErrorKind, text) is not equivalent.
        65536 => {
            let mut empty: &mut [u8] = &mut [];
            empty
                .write_all(&[1])
                .err()
                .ok_or(RefusedPending("empty writer unexpectedly accepted a byte"))
        }
        65537 => std::io::empty()
            .read_exact(&mut [0])
            .err()
            .ok_or(RefusedPending("empty reader unexpectedly supplied a byte")),
        // The fixed impossible NUL path is rejected by std's own path
        // conversion before the filesystem closure can run. No caller path
        // is supplied, and no original journal is opened or reconstructed.
        65538 => std::fs::metadata("\0").err().ok_or(RefusedPending(
            "NUL path unexpectedly passed standard validation",
        )),
        _ => Err(RefusedPending("unadmitted standard I/O status detail")),
    }
}

fn original_io_error(status: NativeStatus) -> Result<anyhow::Error, RefusedPending> {
    match status.category {
        Category::StandardIo => Ok(anyhow::Error::new(standard_error(status.detail)?)),
        Category::RustixIo if (1..=4095).contains(&status.detail) => Ok(anyhow::Error::new(
            rustix::io::Errno::from_raw_os_error(status.detail as i32),
        )),
        Category::RustixIo => Err(RefusedPending("unadmitted rustix I/O status detail")),
        _ => Err(RefusedPending("the complete outcome is not an I/O error")),
    }
}

fn actual_history<'a>(failure: &BorrowedPendingFailure<'a>) -> Result<&'a [u8], RefusedPending> {
    require(
        failure.stage() == Phase::FailureHeld,
        "history errors require a live held continuation failure",
    )?;
    let bytes = failure.actual_history_bytes().ok_or(RefusedPending(
        "the continuation has no actual retained history",
    ))?;
    require(
        bytes.len() as u64 == failure.history_bytes_count()
            && !bytes.is_empty()
            && bytes.len() as u64 <= MAX_HISTORY,
        "actual history extent differs from its same-invocation count",
    )?;
    Ok(bytes)
}

fn json_error(failure: &BorrowedPendingFailure<'_>) -> Result<anyhow::Error, RefusedPending> {
    let history = actual_history(failure)?;
    let raw = failure.actual_diagnostic().ok_or(RefusedPending(
        "the continuation has no live JSON diagnostic",
    ))?;
    let diagnostic = checked_diagnostic(raw)?;
    require(
        word(raw, 40) == history.len() as u64,
        "live JSON diagnostic differs from its actual retained history extent",
    )?;
    let error = genuine::original_submission_error(&diagnostic).map_err(RefusedPending)?;
    // Keep the concrete Serde error inside Result::context, as the original
    // parser does. Erasing it into Anyhow first changes chain[0] Debug.
    Err::<(), serde_json::Error>(error)
        .context("invalid submission log row")
        .err()
        .ok_or(RefusedPending(
            "captured JSON failure unexpectedly succeeded",
        ))
}

fn utf8_error(failure: &BorrowedPendingFailure<'_>) -> Result<anyhow::Error, RefusedPending> {
    let history = actual_history(failure)?;
    require(
        history.last() == Some(&b'\n'),
        "the original UTF-8 branch requires its preceding final-LF check",
    )?;
    let (position, length) = failure.utf8_diagnostic().ok_or(RefusedPending(
        "the continuation has no live UTF-8 diagnostic",
    ))?;
    require(
        (1..=3).contains(&length)
            && position
                .checked_add(length)
                .is_some_and(|end| end < history.len() as u64),
        "live UTF-8 diagnostic exceeds its complete actual history",
    )?;
    let error = std::str::from_utf8(history).err().ok_or(RefusedPending(
        "actual retained history is unexpectedly valid UTF-8",
    ))?;
    require(
        error.valid_up_to() as u64 == position
            && error.error_len().map(|value| value as u64) == Some(length),
        "genuine UTF-8 error differs from the same-invocation native diagnostic",
    )?;
    Ok(anyhow::Error::new(error))
}

fn literal_domain(failure: &BorrowedPendingFailure<'_>) -> Result<anyhow::Error, RefusedPending> {
    require(
        failure.actual_diagnostic().is_none(),
        "a literal domain cannot carry an owned JSON diagnostic",
    )?;
    Ok(match failure.status().detail {
        1 => anyhow::anyhow!("invalid worker identity"),
        2 => anyhow::anyhow!("invalid result digest"),
        3 => anyhow::anyhow!("invalid proposed salt"),
        4 => anyhow::anyhow!("private automatic submission journal required"),
        5 => anyhow::anyhow!("submission log capacity"),
        6 => anyhow::anyhow!("incomplete submission log; refuse replay"),
        8 => anyhow::anyhow!("empty submission log row"),
        10 => anyhow::anyhow!("conflicting task submission identity"),
        11 => anyhow::anyhow!("tampered retained commitment"),
        12 => anyhow::anyhow!("conflicting duplicate submission records"),
        13 => anyhow::anyhow!("retained submission journal replaced during replay"),
        14 => anyhow::anyhow!("submission journal replaced during commit"),
        _ => return Err(RefusedPending("unknown automatic literal domain detail")),
    })
}

/// Construct an owned original error while the authentic Pending remains live.
///
/// Only qualified JSON, UTF-8, I/O, and automatic literal domains are admitted.
/// Refusal must be handled explicitly; there is no fallback or panic path.
/// The returned error owns its values and carries no borrowed mapping or guard.
pub fn map_pending_failure(
    failure: &BorrowedPendingFailure<'_>,
) -> Result<anyhow::Error, RefusedPending> {
    require(
        matches!(failure.stage(), Phase::RequestError | Phase::FailureHeld),
        "the continuation is not at a qualified failure phase",
    )?;
    let status = failure.status();
    match status.category {
        Category::StandardIo | Category::RustixIo => original_io_error(status),
        Category::Domain if status.detail == 7 => utf8_error(failure),
        Category::Domain if status.detail == 9 => json_error(failure),
        Category::Domain => literal_domain(failure),
        _ => Err(RefusedPending(
            "this actual continuation failure is outside the borrowed mapper",
        )),
    }
}

#[cfg(test)]
#[path = "adapter_tests.rs"]
mod tests;
