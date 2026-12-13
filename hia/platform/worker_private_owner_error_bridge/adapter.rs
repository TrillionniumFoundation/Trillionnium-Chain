//! Genuine original JSON errors from the complete private owner's live mapping.
//!
//! The caller supplies only a safe, move-only native outcome. No journal path,
//! original row, mutable record, address, or replacement parser enters here.
//! The returned Anyhow error owns its genuine Serde error and outlives release
//! of the native mapping. Allocation, diagnostic time, panic/poisoning, and
//! ordinary Worker selection remain separate obligations.

use anyhow::Context;
use std::fmt;
use trnm_worker_task_state_boundary::private_owner::{AutomaticOutcome, Category};

#[path = "../worker_private_automatic_submission_v2/serde_error.rs"]
mod genuine;

const MAX_HISTORY: u64 = 64 * 1024 * 1024;
const NO_FIELD: u64 = u64::MAX;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RefusedDiagnostic(&'static str);

impl fmt::Display for RefusedDiagnostic {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}
impl std::error::Error for RefusedDiagnostic {}

fn require(value: bool, reason: &'static str) -> Result<(), RefusedDiagnostic> {
    if value {
        Ok(())
    } else {
        Err(RefusedDiagnostic(reason))
    }
}

fn word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(
        raw[offset..offset + 8]
            .try_into()
            .expect("admitted fixed diagnostic header"),
    )
}

fn size(value: u64) -> Result<usize, RefusedDiagnostic> {
    usize::try_from(value).map_err(|_| RefusedDiagnostic("diagnostic extent exceeds host size"))
}

/// Check all published fields available without reading the original journal.
///
/// Row/LF contents and physical row counting were decided by the same genuine
/// native invocation. This view binds its retained header, exact decoder body
/// and decoded token. It does not independently reconstruct absent row bytes.
fn checked_diagnostic(raw: &[u8]) -> Result<genuine::SubmissionDiagnostic<'_>, RefusedDiagnostic> {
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
        _ => {
            return Err(RefusedDiagnostic(
                "unknown SubmissionRecord diagnostic code",
            ))
        }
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
                .map_err(|_| RefusedDiagnostic("decoded token is not UTF-8"))?,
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

/// Rebuild the genuine Serde error and original Anyhow context for Domain/9.
///
/// Other statuses are refused explicitly. This narrow adapter neither maps
/// unrelated native errors nor selects ordinary Worker business operations.
pub fn original_submission_error(
    outcome: &AutomaticOutcome,
) -> Result<anyhow::Error, RefusedDiagnostic> {
    let status = outcome.status();
    require(
        status.category == Category::Domain && status.detail == 9,
        "the native outcome is not an owned SubmissionRecord JSON failure",
    )?;
    let view = outcome.diagnostic().ok_or(RefusedDiagnostic(
        "the JSON outcome has no live owned diagnostic",
    ))?;
    require(
        view.history_bytes() == outcome.words()[6],
        "owned diagnostic history differs from its complete operation",
    )?;
    let diagnostic = checked_diagnostic(view.bytes())?;
    require(
        diagnostic.unexpected_str == view.decoded_string(),
        "safe owned decoded-token views disagree",
    )?;
    let error = genuine::original_submission_error(&diagnostic).map_err(RefusedDiagnostic)?;
    Ok(Err::<(), serde_json::Error>(error)
        .context("invalid submission log row")
        .expect_err("a genuine Serde error cannot become success"))
}

#[cfg(test)]
#[path = "adapter_tests.rs"]
mod tests;
