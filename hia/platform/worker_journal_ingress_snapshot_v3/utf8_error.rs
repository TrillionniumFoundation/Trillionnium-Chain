//! Genuine original Utf8Error from the actual same-read failed allocation.
//!
//! The sealed loan is the only input. No caller DTO, original path, descriptor,
//! synthetic prefix, private Error layout, or JSON record decoder is accepted.
//! std::str::from_utf8 constructs its real owned scalar error from those actual
//! immutable bytes. Its validation cost is additional error-boundary work;
//! original timing, allocation and backtrace/source positions are not claimed.

use super::rust_boundary::BorrowedUtf8Failure;
use std::fmt;

const MAX_RAW: u64 = 64 * 1024 * 1024;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct RefusedUtf8(&'static str);

impl fmt::Display for RefusedUtf8 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}
impl std::error::Error for RefusedUtf8 {}

fn require(value: bool, reason: &'static str) -> Result<(), RefusedUtf8> {
    if value {
        Ok(())
    } else {
        Err(RefusedUtf8(reason))
    }
}

/// Construct the genuine owned original error while its raw owner is borrowed.
pub fn original_utf8_error(
    loan: &BorrowedUtf8Failure<'_>,
) -> Result<std::str::Utf8Error, RefusedUtf8> {
    let raw = loan
        .bytes()
        .map_err(|_| RefusedUtf8("actual failed UTF-8 byte view refused"))?;
    let context = loan
        .context()
        .map_err(|_| RefusedUtf8("actual failed UTF-8 context refused"))?;
    require(
        loan.status() == 6u64 << 32
            && loan.error().phase() == 1
            && raw.len() as u64 == context.raw_bytes
            && (2..=MAX_RAW).contains(&context.raw_bytes)
            && raw.last() == Some(&b'\n')
            && context.read_calls > 0
            && context.metadata_length <= MAX_RAW
            && context.allocation_bytes >= context.raw_bytes + 4096
            && context.allocation_bytes % 4096 == 0,
        "actual original UTF-8 failure ownership context differs",
    )?;
    // The original final-LF requirement precedes UTF-8 validation. A truncated
    // trailing sequence cannot have error_len=None in this admitted branch.
    require(
        (1..=3).contains(&context.error_len)
            && context
                .valid_up_to
                .checked_add(context.error_len)
                .is_some_and(|end| end < context.raw_bytes)
            && loan.error().utf8_diagnostic()
                == Some((context.valid_up_to, Some(context.error_len))),
        "same-invocation UTF-8 diagnostic differs from actual complete bytes",
    )?;
    let error = std::str::from_utf8(raw)
        .err()
        .ok_or(RefusedUtf8("actual failed history is valid UTF-8"))?;
    require(
        error.valid_up_to() as u64 == context.valid_up_to
            && error.error_len().map(|length| length as u64) == Some(context.error_len),
        "genuine original Utf8Error differs from the same native invocation",
    )?;
    Ok(error)
}

/// read_locked's `?` adds no textual context. Preserve the concrete Utf8Error
/// inside the ordinary owned Anyhow conversion, including its real downcast.
pub fn original_journal_error(
    loan: &BorrowedUtf8Failure<'_>,
) -> Result<anyhow::Error, RefusedUtf8> {
    Ok(anyhow::Error::new(original_utf8_error(loan)?))
}
