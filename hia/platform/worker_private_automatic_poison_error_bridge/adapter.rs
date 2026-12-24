//! Genuine automatic poisoned-owner errors from an actual versioned Rust loan.
//!
//! The producer retains the original PoisonError<MutexGuard> until this factory
//! returns. This module cannot create a loan, release its guard, alter native
//! state, or infer poisoning from an ordinary copied result.

use crate::private_automatic_continuation::{BorrowedPoisonedOwner, LockObservation};
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RefusedPoisonedOwner(&'static str);

impl fmt::Display for RefusedPoisonedOwner {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}
impl std::error::Error for RefusedPoisonedOwner {}

/// Own the exact original Anyhow literal while the actual poisoned guard lives.
///
/// The sealed input comes only from the versioned automatic producer. No native
/// status, error string, path or descriptor is accepted. All other phases are
/// refused. The returned error carries no resource or mapping borrow.
pub fn map_poisoned_owner(
    owner: &BorrowedPoisonedOwner<'_>,
) -> Result<anyhow::Error, RefusedPoisonedOwner> {
    if owner.operation_stage() != 3 {
        return Err(RefusedPoisonedOwner(
            "the automatic poisoned owner is not at original lock acquisition",
        ));
    }
    if owner.rust_lock_observation() != LockObservation::Held || !owner.owner_is_poisoned() {
        return Err(RefusedPoisonedOwner(
            "the authentic automatic poisoned guard is not still held",
        ));
    }
    Ok(anyhow::anyhow!("submission owner lock poisoned"))
}
