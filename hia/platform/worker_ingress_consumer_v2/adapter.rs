//! Concrete Worker DTO transport and original owned replacement errors.
//!
//! The native encoder receives all typed fields; Rust does not serialize JSON,
//! read the current journal, hash its contents, acquire its locks or publish
//! replacement bytes. Native refusal never selects the original Rust operation.
//! Allocation growth, cleanup refusal and panic/unwind equivalence are not
//! claimed by this ownership conversion.

use super::replace_boundary;
use crate::{IngressSnapshot, MessageIngressRecord};
use anyhow::{anyhow, Result};
use std::path::Path;

fn string(output: &mut Vec<u8>, value: &str) {
    output.extend_from_slice(&(value.len() as u64).to_le_bytes());
    output.extend_from_slice(value.as_bytes());
}

fn optional<T>(output: &mut Vec<u8>, value: Option<T>, write: impl FnOnce(&mut Vec<u8>, T)) {
    match value {
        None => output.push(0),
        Some(value) => {
            output.push(1);
            write(output, value);
        }
    }
}

fn record(output: &mut Vec<u8>, value: &MessageIngressRecord) {
    string(output, &value.request_id);
    output.extend_from_slice(&value.task_id.to_le_bytes());
    string(output, &value.channel);
    string(output, &value.user_id);
    string(output, &value.session_id);
    string(output, &value.text);
    string(output, &value.idempotency_key);
    string(output, &value.status);
    output.extend_from_slice(&value.created_at_unix_ms.to_le_bytes());
    optional(output, value.assigned_worker.as_deref(), string);
    optional(output, value.assigned_at_unix_ms, |output, value| {
        output.extend_from_slice(&value.to_le_bytes());
    });
    optional(output, value.model_output.as_deref(), string);
    optional(output, value.provider_request_id.as_deref(), string);
    optional(output, value.provenance_schema_version.as_deref(), string);
    optional(
        output,
        value.llm_provenance.as_ref(),
        |output, provenance| {
            optional(output, provenance.provider.as_deref(), string);
            optional(output, provenance.model.as_deref(), string);
            optional(output, provenance.adapter.as_deref(), string);
            optional(output, provenance.agent_protocol.as_deref(), string);
            optional(output, provenance.compliance_profile.as_deref(), string);
        },
    );
    optional(output, value.result_hash.as_deref(), string);
    optional(output, value.verifier_status.as_deref(), string);
    optional(output, value.resolution_code.as_deref(), string);
    optional(output, value.commit_tx_hash.as_deref(), string);
    optional(output, value.reveal_tx_hash.as_deref(), string);
    optional(output, value.adapter_error.as_deref(), string);
    optional(output, value.reputation_delta, |output, value| {
        output.extend_from_slice(&value.to_le_bytes());
    });
}

/// Preserve complete typed values in the existing encoder's private wire.
/// The native encoder applies the original JSONL capacities and failure order;
/// this transport introduces no separate whole-wire or per-field byte limit.
pub(crate) fn typed_wire(records: &[MessageIngressRecord]) -> Vec<u8> {
    let mut output = Vec::new();
    output.extend_from_slice(b"WJINGE01");
    output.extend_from_slice(&(records.len() as u64).to_le_bytes());
    for value in records {
        record(&mut output, value);
    }
    output
}

fn original_nul_error() -> std::io::Error {
    // The pinned standard library returns its fixed NUL_ERR before any
    // filesystem call. No actual journal path enters this error factory.
    std::fs::metadata("\0").expect_err("the fixed NUL diagnostic cannot name a file")
}

fn original_write_zero() -> std::io::Error {
    // The standard Write implementation constructs its actual WRITE_ALL_EOF
    // representation. This public operation performs no journal or other I/O.
    let mut empty: &mut [u8] = &mut [];
    std::io::Write::write_all(&mut empty, &[0])
        .expect_err("an empty output slice cannot write a byte")
}

/// Construct the original concrete error while an actual failed owner is live.
/// The returned error owns its complete state and no longer borrows that owner.
pub(crate) fn original_failure(failure: &replace_boundary::Rejected) -> Result<anyhow::Error> {
    let status = failure.status();
    let code = status as u32;
    let errno = (1..=i32::MAX as u32).contains(&code);
    Ok(match status >> 32 {
        1 if errno => std::io::Error::from_raw_os_error(code as i32).into(),
        2 if errno => rustix::io::Errno::from_raw_os_error(code as i32).into(),
        3 => match code {
            1 => anyhow!("worker journal requires a regular file"),
            2 => anyhow!("worker journal must be owned locally and not writable by other users"),
            3 => anyhow!("worker journal path was replaced"),
            4 => anyhow!("worker journal inode was replaced"),
            5 => anyhow!("worker journal lock deadline"),
            6 => original_nul_error().into(),
            8 => anyhow!("worker journal byte capacity"),
            9 => anyhow!("incomplete worker journal record"),
            10 => anyhow!("worker journal record capacity"),
            11 => anyhow!("journal filename required"),
            12 => original_write_zero().into(),
            15 => anyhow!("ingress snapshot changed; reload before retry"),
            _ => return Err(replace_boundary::BoundaryError::Native(status).into()),
        },
        6 if code == 0 => {
            let loan = failure
                .utf8_failure()
                .ok_or(replace_boundary::BoundaryError::Protocol(
                    "replacement lost its UTF-8 failure loan",
                ))?;
            loan.original_error()?.into()
        }
        // atomic_write formats getrandom's Display into an owned Anyhow
        // string. It does not retain a downcastable getrandom or std I/O error.
        7 if errno => anyhow!("snapshot entropy: OS Error: {code}"),
        8 if code == 65537 => anyhow!("snapshot entropy: {}", getrandom::Error::ERRNO_NOT_POSITIVE),
        8 if code == 65538 => anyhow!("snapshot entropy: {}", getrandom::Error::UNEXPECTED),
        _ => return Err(replace_boundary::BoundaryError::Native(status).into()),
    })
}

/// Save through one complete native compare-and-replace transaction. The input
/// DTOs and their original read digest remain unchanged on every return.
pub(crate) fn save(path: &Path, snapshot: &IngressSnapshot) -> Result<()> {
    let wire = typed_wire(&snapshot.records);
    match replace_boundary::replace(path, &wire, &snapshot.digest)? {
        replace_boundary::ReplaceOutcome::Saved(_) => Ok(()),
        replace_boundary::ReplaceOutcome::Rejected(mut failure) => {
            let owns_failure = failure.utf8_failure().is_some();
            let error = original_failure(&failure).unwrap_or_else(std::convert::identity);
            let released = if owns_failure {
                failure.try_release()
            } else {
                Ok(())
            };
            if let Err(release) = released {
                // This explicitly unqualified cleanup branch preserves
                // the original concrete error in the context's source chain.
                return Err(error.context(format!(
                    "native Worker replacement release refused: {release}"
                )));
            }
            Err(error)
        }
    }
}
