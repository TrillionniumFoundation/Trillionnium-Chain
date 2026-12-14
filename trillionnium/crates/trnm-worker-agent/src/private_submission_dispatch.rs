//! One explicit dispatch selection for all ordinary private submission entries.
//!
//! Genuine business errors move unchanged through the inner result. A rejected
//! native protocol remains a concrete RefusedPrivateEntry, and never invokes
//! an original writer after a native attempt.

use anyhow::Result;
use std::path::Path;
use trnm_worker_private_submission_v6::{private_owner, private_submission_facade as native};

// The complete typed HIA entry enters its own raw continuation directly. Keep
// the independently callable historical raw dispatch contract checked even in
// the ordinary binary, where that entry currently has no direct CLI caller.
const _: fn(&Path, &str) -> Result<()> = crate::commit_salt::append_private_manual_submission;

fn complete<T>(outcome: native::EntryResult<T>) -> Result<T> {
    match outcome {
        Ok(original) => original,
        Err(refused) => Err(anyhow::Error::new(refused)),
    }
}

pub(crate) fn append_private_manual_submission(path: &Path, line: &str) -> Result<()> {
    complete(native::append_raw(path, line))
}

pub(crate) fn journal_automatic_submission(
    path: &Path,
    task_id: u64,
    worker: &str,
    result_hash: &str,
    proposed_salt: &str,
) -> Result<String> {
    complete(native::journal_automatic(
        path,
        private_owner::AutomaticSubmission {
            task_id,
            worker,
            result_hash,
            proposed_salt,
        },
        crate::now_ms,
    ))
}

pub(crate) fn append_submission(
    path: &Path,
    task_id: u64,
    worker: &str,
    commit_hash: &str,
    result_hash: &str,
    salt_hex: &str,
) -> Result<()> {
    complete(native::append_typed(
        path,
        private_owner::TypedSubmission {
            task_id,
            worker,
            commit_hash,
            result_hash,
            salt: salt_hex,
        },
        crate::now_ms,
    ))
}
