//! Genuine domain and UTF-8 errors from actual complete-owner outcomes.
//!
//! No caller path or journal bytes enter this adapter. Known literal domains
//! retain their actual Anyhow payload type. UTF-8 reconstruction uses the two
//! public error fields retained by the same native invocation, not an error
//! string or a second journal read. Extra allocation/time and custody remain
//! explicitly outside this normal error-type prerequisite.

use std::collections::TryReserveError;
use std::fmt;
use trnm_worker_task_state_boundary::private_owner::{
    AutomaticOutcome, Category, ManualOutcome, NativeStatus, TypedOutcome,
};

const MAX_HISTORY: u64 = 64 * 1024 * 1024;

#[derive(Debug)]
pub enum RefusedDomain {
    Unadmitted(&'static str),
    DiagnosticAllocation(TryReserveError),
}
impl fmt::Display for RefusedDomain {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unadmitted(reason) => f.write_str(reason),
            Self::DiagnosticAllocation(error) => {
                write!(f, "UTF-8 error construction allocation: {error}")
            }
        }
    }
}
impl std::error::Error for RefusedDomain {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Unadmitted(_) => None,
            Self::DiagnosticAllocation(error) => Some(error),
        }
    }
}
fn require(ok: bool, reason: &'static str) -> Result<(), RefusedDomain> {
    if ok {
        Ok(())
    } else {
        Err(RefusedDomain::Unadmitted(reason))
    }
}
fn raw_domain(status: NativeStatus) -> Result<anyhow::Error, RefusedDomain> {
    require(
        status.category == Category::Domain,
        "the manual outcome is not a domain failure",
    )?;
    Ok(match status.detail {
        1 => anyhow::anyhow!("manual submission requires one complete JSON line"),
        2 => anyhow::anyhow!("private manual submission journal required"),
        4 => anyhow::anyhow!("manual submission journal capacity"),
        5 => anyhow::anyhow!("incomplete manual submission log"),
        6 => anyhow::anyhow!("manual submission journal replaced during append"),
        // Safe Rust string extents cannot supply the raw length-overflow
        // history. The native context also has no original poison state.
        3 => {
            return Err(RefusedDomain::Unadmitted(
                "unqualified manual length-overflow history",
            ))
        }
        7 => {
            return Err(RefusedDomain::Unadmitted(
                "original owner poisoning remains a custody obligation",
            ))
        }
        _ => return Err(RefusedDomain::Unadmitted("unknown manual domain detail")),
    })
}

fn genuine_utf8_error(
    history_bytes: u64,
    valid_up_to: u64,
    error_len: u64,
) -> Result<std::str::Utf8Error, RefusedDomain> {
    require(
        history_bytes > 0 && history_bytes <= MAX_HISTORY,
        "invalid original UTF-8 history extent",
    )?;
    // The complete function first requires a final LF. An incomplete sequence
    // at EOF (None) is therefore not a reachable UTF-8 error in this operation.
    require(
        (1..=3).contains(&error_len),
        "unavailable or invalid complete-history UTF-8 error length",
    )?;
    require(
        valid_up_to
            .checked_add(error_len)
            .is_some_and(|end| end < history_bytes),
        "UTF-8 diagnostic exceeds the complete LF-terminated history",
    )?;
    let prefix = usize::try_from(valid_up_to)
        .map_err(|_| RefusedDomain::Unadmitted("UTF-8 position exceeds host size"))?;
    let suffix: &[u8] = match error_len {
        1 => &[0xff],
        2 => &[0xe1, 0x80, b'x'],
        3 => &[0xf1, 0x80, 0x80, b'x'],
        _ => unreachable!("admitted UTF-8 error length"),
    };
    let length = prefix
        .checked_add(suffix.len())
        .ok_or(RefusedDomain::Unadmitted(
            "UTF-8 construction extent overflow",
        ))?;
    let mut classified = Vec::new();
    classified
        .try_reserve_exact(length)
        .map_err(RefusedDomain::DiagnosticAllocation)?;
    classified.resize(prefix, 0);
    classified.extend_from_slice(suffix);
    // This public constructor materializes the genuine type from retained
    // diagnostic fields. The qualification's original error comes separately
    // from the unchanged complete function on its actual journal.
    let error = std::str::from_utf8(&classified)
        .err()
        .ok_or(RefusedDomain::Unadmitted(
            "classified UTF-8 construction unexpectedly succeeded",
        ))?;
    require(
        error.valid_up_to() == prefix && error.error_len() == Some(error_len as usize),
        "genuine UTF-8 error construction disagrees with native diagnostic",
    )?;
    Ok(error)
}

/// Map an actual raw-manual outcome; unknown and poisoning histories are refused.
pub fn from_raw(outcome: &ManualOutcome) -> Result<anyhow::Error, RefusedDomain> {
    raw_domain(outcome.status())
}

/// Only the actual nested manual phase has this original typed-entry meaning.
pub fn from_typed(outcome: &TypedOutcome) -> Result<anyhow::Error, RefusedDomain> {
    require(
        outcome.words()[2] == 6,
        "the typed outcome did not fail inside its original manual call",
    )?;
    raw_domain(outcome.status())
}

/// Map actual automatic literal domains or its retained genuine UTF-8 fields.
/// JSON Domain/9 is deliberately left to the separate live diagnostic adapter.
pub fn from_automatic(outcome: &AutomaticOutcome) -> Result<anyhow::Error, RefusedDomain> {
    let status = outcome.status();
    require(
        status.category == Category::Domain,
        "the automatic outcome is not a domain failure",
    )?;
    require(
        outcome.diagnostic().is_none(),
        "owned JSON errors require their live diagnostic adapter",
    )?;
    Ok(match status.detail {
        1 => anyhow::anyhow!("invalid worker identity"),
        2 => anyhow::anyhow!("invalid result digest"),
        3 => anyhow::anyhow!("invalid proposed salt"),
        4 => anyhow::anyhow!("private automatic submission journal required"),
        5 => anyhow::anyhow!("submission log capacity"),
        6 => anyhow::anyhow!("incomplete submission log; refuse replay"),
        7 => anyhow::Error::new(genuine_utf8_error(
            outcome.words()[6],
            outcome.words()[32],
            outcome.words()[33],
        )?),
        8 => anyhow::anyhow!("empty submission log row"),
        10 => anyhow::anyhow!("conflicting task submission identity"),
        11 => anyhow::anyhow!("tampered retained commitment"),
        12 => anyhow::anyhow!("conflicting duplicate submission records"),
        13 => anyhow::anyhow!("retained submission journal replaced during replay"),
        14 => anyhow::anyhow!("submission journal replaced during commit"),
        _ => {
            return Err(RefusedDomain::Unadmitted(
                "unknown or separately owned automatic domain detail",
            ))
        }
    })
}

#[cfg(test)]
#[path = "adapter_tests.rs"]
mod tests;
