//! Complete safe entry points over the one genuine private-submission custodian.
//!
//! The outer Result is an explicit protocol refusal. The inner Result contains
//! the original owned Anyhow error, without adding an error-chain wrapper.

use crate::private_automatic_continuation as automatic;
use crate::private_manual_continuation as manual;
use crate::private_owner::{AutomaticSubmission, TypedSubmission};
use std::path::Path;

/// A refusal is not an original submission error and never selects a fallback.
#[derive(Debug)]
pub struct RefusedPrivateEntry {
    operation: Operation,
    reason: Refusal,
}

#[derive(Clone, Copy, Debug)]
enum Operation {
    Raw,
    Typed,
    Automatic,
}

#[derive(Debug)]
enum Refusal {
    AutomaticBoundary(&'static str, automatic::BoundaryError),
    ManualBoundary(&'static str, manual::BoundaryError),
    AutomaticFactory(crate::pending_error_bridge::RefusedPending),
    AutomaticPoisonFactory(crate::automatic_poison_error_bridge::RefusedPoisonedOwner),
    ManualFactory(crate::manual_pending_error_bridge::RefusedPending),
    AutomaticPhase(automatic::Phase),
    ManualPhase(manual::Phase),
}

impl std::fmt::Display for RefusedPrivateEntry {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "private {:?} entry refused: ", self.operation)?;
        match &self.reason {
            Refusal::AutomaticBoundary(stage, error) => write!(f, "{stage}: {error:?}"),
            Refusal::ManualBoundary(stage, error) => write!(f, "{stage}: {error:?}"),
            Refusal::AutomaticFactory(error) => write!(f, "automatic error factory: {error}"),
            Refusal::AutomaticPoisonFactory(error) => {
                write!(f, "automatic poison factory: {error}")
            }
            Refusal::ManualFactory(error) => write!(f, "manual error factory: {error}"),
            Refusal::AutomaticPhase(phase) => write!(f, "unexpected automatic phase: {phase:?}"),
            Refusal::ManualPhase(phase) => write!(f, "unexpected manual phase: {phase:?}"),
        }
    }
}

impl std::error::Error for RefusedPrivateEntry {}

/// Keep a genuine business error separate from a boundary/protocol refusal.
pub type EntryResult<T> = std::result::Result<anyhow::Result<T>, RefusedPrivateEntry>;

fn manual_boundary(
    operation: Operation,
    stage: &'static str,
    error: manual::BoundaryError,
) -> RefusedPrivateEntry {
    RefusedPrivateEntry {
        operation,
        reason: Refusal::ManualBoundary(stage, error),
    }
}

fn automatic_boundary(stage: &'static str, error: automatic::BoundaryError) -> RefusedPrivateEntry {
    RefusedPrivateEntry {
        operation: Operation::Automatic,
        reason: Refusal::AutomaticBoundary(stage, error),
    }
}

fn finish_manual(mut pending: manual::Pending<'_>, operation: Operation) -> EntryResult<()> {
    if pending.phase() == manual::Phase::NeedsResources {
        pending = pending
            .acquire()
            .map_err(|error| manual_boundary(operation, "acquire", error))?;
    }
    if let Some(poisoned) = pending.poisoned_owner() {
        let error =
            crate::manual_pending_error_bridge::map_poisoned_owner(&poisoned).map_err(|error| {
                RefusedPrivateEntry {
                    operation,
                    reason: Refusal::ManualFactory(error),
                }
            })?;
        drop(pending);
        return Ok(Err(error));
    }
    if let Some(failure) = pending.failure() {
        let error =
            crate::manual_pending_error_bridge::map_pending_failure(&failure).map_err(|error| {
                RefusedPrivateEntry {
                    operation,
                    reason: Refusal::ManualFactory(error),
                }
            })?;
        drop(pending);
        return Ok(Err(error));
    }
    if pending.phase() != manual::Phase::SuccessHeld {
        return Err(RefusedPrivateEntry {
            operation,
            reason: Refusal::ManualPhase(pending.phase()),
        });
    }
    drop(pending);
    Ok(Ok(()))
}

/// Complete raw admission, parent creation, locking, append and cleanup.
pub fn append_raw(path: &Path, line: &str) -> EntryResult<()> {
    let pending = crate::custody_boundary::Owner::global()
        .prepare_raw(path, line, None)
        .map_err(|error| manual_boundary(Operation::Raw, "prepare", error))?;
    finish_manual(pending, Operation::Raw)
}

/// Complete typed templates and record encoding before the raw operation.
///
/// `original_clock` must be the source-bound original Rust `now_ms` function.
/// The function-pointer boundary cannot own a captured environment. Its one
/// actual call remains after both templates and before parent/guard acquisition.
pub fn append_typed(
    path: &Path,
    submission: TypedSubmission<'_>,
    original_clock: fn() -> u128,
) -> EntryResult<()> {
    let mut pending = crate::custody_boundary::Owner::global()
        .prepare_typed(path, submission, None)
        .map_err(|error| manual_boundary(Operation::Typed, "prepare", error))?;
    if pending.phase() == manual::Phase::AwaitClock {
        pending = pending
            .sample_and_prepare(original_clock)
            .map_err(|error| manual_boundary(Operation::Typed, "clock/record", error))?;
    }
    finish_manual(pending, Operation::Typed)
}

/// Complete automatic replay/hash, optional clock, append and owned salt return.
///
/// `original_clock` must be the source-bound original Rust `now_ms` function.
/// A retained prior record makes no clock call. All original error construction
/// and the owned successful salt construction occur before Pending is dropped.
pub fn journal_automatic(
    path: &Path,
    submission: AutomaticSubmission<'_>,
    original_clock: fn() -> u128,
) -> EntryResult<String> {
    let mut pending = crate::custody_boundary::Owner::global()
        .prepare_automatic_v5(path, submission, None)
        .map_err(|error| automatic_boundary("prepare", error))?;
    if pending.phase() == automatic::Phase::NeedsResources {
        pending = pending
            .acquire()
            .map_err(|error| automatic_boundary("acquire", error))?;
    }
    if pending.phase() == automatic::Phase::AwaitClock {
        pending = pending
            .sample_and_resume(original_clock)
            .map_err(|error| automatic_boundary("clock/record", error))?;
    }
    if let Some(poisoned) = pending.poisoned_owner() {
        let error = crate::automatic_poison_error_bridge::map_poisoned_owner(&poisoned).map_err(
            |error| RefusedPrivateEntry {
                operation: Operation::Automatic,
                reason: Refusal::AutomaticPoisonFactory(error),
            },
        )?;
        drop(pending);
        return Ok(Err(error));
    }
    if let Some(failure) = pending.failure() {
        let error =
            crate::pending_error_bridge::map_pending_failure(&failure).map_err(|error| {
                RefusedPrivateEntry {
                    operation: Operation::Automatic,
                    reason: Refusal::AutomaticFactory(error),
                }
            })?;
        drop(pending);
        return Ok(Err(error));
    }
    if pending.phase() != automatic::Phase::SuccessHeld {
        return Err(RefusedPrivateEntry {
            operation: Operation::Automatic,
            reason: Refusal::AutomaticPhase(pending.phase()),
        });
    }
    let salt = pending
        .owned_salt()
        .map_err(|error| automatic_boundary("owned salt", error))?;
    drop(pending);
    Ok(Ok(salt))
}
