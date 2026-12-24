//! Genuine original manual errors from a sealed, live continuation failure.
//!
//! The public input borrows the real Pending, Rust guard, and native resources.
//! Typed failures are admitted only after entering the unchanged raw operation.
//! This factory does not resume, release, clock, read a path, or parse a journal.
//! Allocator behavior, backtrace locations, and production selection remain
//! independent obligations.

use std::fmt;
use std::io::{Read, Write};

use crate::private_manual_continuation::{
    BorrowedPendingFailure, BorrowedPoisonedOwner, LockObservation, Phase, Role,
};
use trnm_worker_task_state_boundary::private_owner::{Category, NativeStatus};

/// Explicit refusal of an unavailable or unqualified original representation.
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

fn standard_error(detail: u32, stage: u64) -> Result<std::io::Error, RefusedPending> {
    require(
        matches!(stage, 2 | 6 | 9 | 10 | 12..=16 | 18 | 19),
        "the raw stage is not an original standard I/O operation",
    )?;
    match detail {
        1..=4095 => Ok(std::io::Error::from_raw_os_error(detail as i32)),
        // Obtain the real standard-library static representation through its
        // public operation, rather than attaching a similar error string.
        65536 if matches!(stage, 13 | 14) => {
            let mut empty: &mut [u8] = &mut [];
            empty
                .write_all(&[1])
                .err()
                .ok_or(RefusedPending("empty writer unexpectedly accepted a byte"))
        }
        65537 if stage == 10 => std::io::empty()
            .read_exact(&mut [0])
            .err()
            .ok_or(RefusedPending("empty reader unexpectedly supplied a byte")),
        // This impossible fixed path fails std path conversion before any
        // filesystem access. It is not the caller's path or a second read.
        65538 if matches!(stage, 2 | 16 | 18) => std::fs::metadata("\0").err().ok_or(
            RefusedPending("NUL path unexpectedly passed standard validation"),
        ),
        _ => Err(RefusedPending(
            "the standard I/O detail is not qualified for this raw stage",
        )),
    }
}

fn literal_domain(detail: u32, stage: u64) -> Result<anyhow::Error, RefusedPending> {
    Ok(match (detail, stage) {
        (1, 1) => anyhow::anyhow!("manual submission requires one complete JSON line"),
        (2, 7) => anyhow::anyhow!("private manual submission journal required"),
        (4, 8) => anyhow::anyhow!("manual submission journal capacity"),
        (5, 11) => anyhow::anyhow!("incomplete manual submission log"),
        (6, 17) => anyhow::anyhow!("manual submission journal replaced during append"),
        (3, _) => {
            return Err(RefusedPending(
                "manual length-overflow has no qualified safe-string history",
            ))
        }
        (7, _) => {
            return Err(RefusedPending(
                "mutex poisoning must come from the genuine Rust guard",
            ))
        }
        _ => {
            return Err(RefusedPending(
                "the manual domain is not qualified for this raw stage",
            ))
        }
    })
}

fn original_error(status: NativeStatus, stage: u64) -> Result<anyhow::Error, RefusedPending> {
    match status.category {
        Category::StandardIo => Ok(anyhow::Error::new(standard_error(status.detail, stage)?)),
        Category::RustixIo => {
            require(
                matches!(stage, 4 | 5) && (1..=4095).contains(&status.detail),
                "the rustix error is not qualified for its original raw syscall",
            )?;
            Ok(anyhow::Error::new(rustix::io::Errno::from_raw_os_error(
                status.detail as i32,
            )))
        }
        Category::Domain => literal_domain(status.detail, stage),
        _ => Err(RefusedPending(
            "this manual failure is outside the genuine error factory",
        )),
    }
}

/// Construct a completely owned original error while authentic custody is live.
///
/// Raw and typed roles are read from the sealed loan. Typed preparation,
/// templates, serialization, clock, and allocation failures are not reclassified
/// as raw errors. Unknown status/stage pairs are refused with no fallback.
/// The returned Anyhow value does not borrow a File, mapping, or MutexGuard.
pub fn map_pending_failure(
    failure: &BorrowedPendingFailure<'_>,
) -> Result<anyhow::Error, RefusedPending> {
    match failure.role() {
        Role::Raw => require(
            failure.typed_stage().is_none(),
            "the raw failure carries an unexpected typed phase",
        )?,
        Role::Typed => require(
            failure.typed_stage() == Some(6),
            "the typed continuation did not enter its original raw call",
        )?,
    }
    let stage = failure.operation_stage();
    match failure.stage() {
        Phase::RequestError => require(
            matches!(stage, 1 | 2),
            "the request failure is not original raw admission or parent creation",
        )?,
        Phase::FailureHeld => require(
            (4..=19).contains(&stage),
            "the held failure is outside the original raw resource lifetime",
        )?,
        _ => {
            return Err(RefusedPending(
                "the continuation is not at an admitted failure phase",
            ))
        }
    }
    original_error(failure.status(), stage)
}

/// Construct the original poisoned-owner literal while its real guard is held.
///
/// This separate loan retains the actual PoisonError<MutexGuard>. It is never
/// synthesized from a native status, and the returned error owns its payload.
pub fn map_poisoned_owner(
    poisoned: &BorrowedPoisonedOwner<'_>,
) -> Result<anyhow::Error, RefusedPending> {
    match poisoned.role() {
        Role::Raw => require(
            poisoned.typed_stage().is_none(),
            "the raw poisoned owner carries an unexpected typed phase",
        )?,
        Role::Typed => require(
            poisoned.typed_stage() == Some(6),
            "the typed poisoned owner did not enter its original raw call",
        )?,
    }
    require(
        poisoned.operation_stage() == 3,
        "the poisoned owner is not at original raw lock acquisition",
    )?;
    require(
        poisoned.rust_lock_observation() == LockObservation::Held && poisoned.owner_is_poisoned(),
        "the authentic poisoned guard is not still held",
    )?;
    Ok(anyhow::anyhow!("submission owner lock poisoned"))
}

#[cfg(test)]
#[path = "adapter_tests.rs"]
mod tests;
