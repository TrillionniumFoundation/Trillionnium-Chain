//! Explicit Worker Selfhost candidates. Task-state and digest APIs are pure
//! values; the separately selected task_lock module owns a real native lock.
#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(worker_shell_program_hia)]
pub mod shell_program;

#[cfg(worker_journal_record_capacity_hia)]
pub mod journal_record_capacity;

#[cfg(worker_journal_byte_extent_hia)]
pub mod journal_byte_extent;

#[cfg(worker_journal_append_line_break_hia)]
pub mod journal_append_line_break;

#[cfg(worker_journal_blank_record_hia)]
pub mod journal_blank_record;

#[cfg(worker_journal_read_framing_hia)]
pub mod journal_read_framing;

#[cfg(worker_decisions_hia)]
pub mod ack_flush_verdict;

#[cfg(worker_decisions_hia)]
pub mod adapter_retry;

#[cfg(worker_decisions_hia)]
pub mod audit_display;

#[cfg(worker_decisions_hia)]
pub mod audit_index;

#[cfg(worker_decisions_hia)]
pub mod audit_jsonl;

#[cfg(worker_decisions_hia)]
pub mod audit_markdown;

#[cfg(worker_decisions_hia)]
pub mod audit_provenance;

#[cfg(worker_decisions_hia)]
pub mod audit_query;

#[cfg(worker_decisions_hia)]
pub mod audit_index_validation;

#[cfg(worker_decisions_hia)]
pub mod audit_lookup;

#[cfg(worker_decisions_hia)]
pub mod audit_path_format;
#[cfg(worker_decisions_hia)]
pub mod audit_query_offsets;

#[cfg(worker_decisions_hia)]
pub mod audit_reputation;

#[cfg(worker_decisions_hia)]
pub mod audit_selection;

#[cfg(worker_decisions_hia)]
pub mod error_truncate;

#[cfg(worker_clock_hia)]
pub mod clock;

#[cfg(worker_decisions_hia)]
pub mod decisions;

#[cfg(worker_decisions_hia)]
pub mod numeric_config;

#[cfg(worker_decisions_hia)]
pub mod shell_program_leaf;

#[cfg(worker_decisions_hia)]
pub mod terminal_control;

#[cfg(worker_decisions_hia)]
pub mod workflow_templates;

#[cfg(worker_private_owner_bridge_hia)]
pub mod private_owner;

#[cfg(worker_ack_append_hia)]
pub mod ack_append;

#[cfg(worker_ingress_snapshot_v1_hia)]
#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs"]
pub mod ingress_snapshot;

#[cfg(worker_ingress_flush_update_hia)]
pub mod ingress_flush_update;

#[cfg(worker_log_append_hia)]
pub mod log_append;

#[cfg(worker_task_lock_hia)]
pub mod task_lock;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AdvanceError {
    Exhausted,
    InvalidResponse,
}

pub struct Advanced {
    identity: u64,
    bytes: [u8; 51],
    count: usize,
}

impl Advanced {
    pub fn identity(&self) -> u64 {
        self.identity
    }

    pub fn json(&self) -> &[u8] {
        &self.bytes[8..self.count]
    }
}

#[cfg(worker_task_state_hia)]
unsafe extern "C" {
    fn trnm_worker_task_state_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// `None` means this build never selected a native profile. An enabled build
/// always returns `Some`; a failed call must not be retried by a Rust writer.
pub fn advance(old: u64) -> Option<Result<Advanced, AdvanceError>> {
    #[cfg(worker_task_state_hia)]
    {
        Some(call(old))
    }
    #[cfg(not(worker_task_state_hia))]
    {
        let _ = old;
        None
    }
}

#[cfg(worker_task_state_hia)]
fn call(old: u64) -> Result<Advanced, AdvanceError> {
    let input = old.to_le_bytes();
    let mut bytes = [0xa5; 51];
    let mut scratch = [0x9c; 17];
    // SAFETY: the sole static symbol is from the exact pinned Selfhost object,
    // and has this C ABI (u32 result). Three disjoint fixed-size stack arrays
    // remain live for the synchronous call. The image retains no pointer and
    // has no imports. Neither this API nor its caller accepts a raw pointer.
    let status = unsafe {
        trnm_worker_task_state_hia_v1(
            input.as_ptr(),
            input.len(),
            bytes.as_mut_ptr(),
            bytes.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if scratch != [0x9c; 17] {
        return Err(AdvanceError::InvalidResponse);
    }
    if status == 0xffff_fffd && old == u64::MAX && bytes == [0xa5; 51] {
        return Err(AdvanceError::Exhausted);
    }
    let count = status as usize;
    if !(32..=51).contains(&count) || bytes[count..].iter().any(|&b| b != 0xa5) {
        return Err(AdvanceError::InvalidResponse);
    }
    let mut identity = [0; 8];
    identity.copy_from_slice(&bytes[..8]);
    let identity = u64::from_le_bytes(identity);
    if identity.checked_sub(1) != Some(old) {
        return Err(AdvanceError::InvalidResponse);
    }
    Ok(Advanced {
        identity,
        bytes,
        count,
    })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidPayloadDigest;

#[cfg(worker_payload_digest_hia)]
unsafe extern "C" {
    fn trnm_worker_payload_digest_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Candidate checked lower-case SHA-256 hex; no OS entropy or I/O crosses it.
pub fn payload_digest(input: &[u8]) -> Option<Result<[u8; 64], InvalidPayloadDigest>> {
    #[cfg(worker_payload_digest_hia)]
    {
        let mut output = [0xa5; 64];
        let mut scratch = [0x9c; 1225];
        // SAFETY: the exact reviewed import-free Selfhost object takes six
        // borrowed arguments and returns u32. These slices are live/disjoint,
        // and no pointer or authority escapes this synchronous call.
        let status = unsafe {
            trnm_worker_payload_digest_hia_v1(
                input.as_ptr(),
                input.len(),
                output.as_mut_ptr(),
                output.len(),
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        let expected = status == 0
            && scratch[1208..] == [0x9c; 17]
            && output
                .iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b));
        Some(if expected {
            Ok(output)
        } else {
            Err(InvalidPayloadDigest)
        })
    }
    #[cfg(not(worker_payload_digest_hia))]
    {
        let _ = input;
        None
    }
}
