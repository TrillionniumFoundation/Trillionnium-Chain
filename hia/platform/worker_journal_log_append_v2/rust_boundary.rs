//! Synchronous borrowed Event/Progress fields for the complete native Log
//! owner. The caller supplies the original timestamp; this API reads no clock.

use super::{decode_append_diagnostic, require, Diagnostic, Rejected, APPEND_GATE};
pub use super::{AppendOutcome, BoundaryError, Error};
use std::ffi::c_void;
use std::marker::PhantomData;
use std::ptr::NonNull;

const FIELDS_MAGIC: u64 = u64::from_le_bytes(*b"WJLFB01\0");
const RESULT_MAGIC: u64 = u64::from_le_bytes(*b"WJLAP02\0");

#[derive(Debug, Clone, Copy)]
pub struct Event<'a> {
    pub ts_unix_ms: u128,
    pub run_id: &'a str,
    pub event_type: &'a str,
    pub task_id: u64,
    pub status: &'a str,
    pub reason_code: &'a str,
    pub commit_rc: i32,
    pub reveal_rc: i32,
}

#[derive(Debug, Clone, Copy)]
pub struct Progress<'a> {
    pub ts_unix_ms: u128,
    pub run_id: &'a str,
    pub task_id: u64,
    pub state: &'a str,
    pub note: &'a str,
}

unsafe extern "C" {
    fn trnm_worker_journal_append_log_borrowed_v2(
        path: *const u8,
        path_bytes: u64,
        fields: *const u64,
        fields_bytes: u64,
        result: *mut u64,
        diagnostic_owner: *mut *mut c_void,
    ) -> u64;
}

fn decode(status: u64, out: &[u64; 12], input_bytes: Option<u64>) -> Result<(), Error> {
    if out[0] != RESULT_MAGIC {
        return Err(Error::InvalidResponse);
    }
    if out[1] == 1 {
        if out[2..] != [0; 10] {
            return Err(Error::InvalidResponse);
        }
        return if status >> 32 == 5 {
            Err(Error::Allocation(status as u32 as i32))
        } else {
            // Rust typed fields always have the required kind, UTF-8 and
            // scalar widths. A native private DTO refusal cannot be an
            // ordinary serialization error for either original Rust type.
            Err(Error::InvalidResponse)
        };
    }
    let max_json = input_bytes
        .and_then(|bytes| bytes.checked_mul(6))
        .and_then(|bytes| bytes.checked_add(1024));
    if out[1] != 2 || out[2] == 0 || out[3] != 0 || max_json.is_none_or(|bytes| out[2] > bytes) {
        return Err(Error::InvalidResponse);
    }
    decode_append_diagnostic(status, &out[4..])
}

fn frame(kind: u64, timestamp: u128, task_id: u64) -> [u64; 16] {
    let mut fields = [0; 16];
    fields[0] = FIELDS_MAGIC;
    fields[1] = 128;
    fields[2] = kind;
    fields[3] = timestamp as u64;
    fields[4] = (timestamp >> 64) as u64;
    fields[5] = task_id;
    fields
}

fn append(
    path: &[u8],
    mut fields: [u64; 16],
    strings: &[&str],
) -> Result<AppendOutcome, BoundaryError> {
    let _guard = APPEND_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    for (index, text) in strings.iter().enumerate() {
        fields[8 + index * 2] = text.as_ptr() as usize as u64;
        fields[9 + index * 2] = text.len() as u64;
    }
    let mut output = [0u64; 12];
    let mut token = std::ptr::null_mut();
    // SAFETY: the qualified six-argument Log v2 ABI borrows this live path
    // and typed field frame synchronously. The output and owner slots are
    // exclusive, disjoint stack storage. The parent's one exported gate
    // serializes the Ack/Event/Progress image's single native File cache.
    let status = unsafe {
        trnm_worker_journal_append_log_borrowed_v2(
            path.as_ptr(),
            path.len() as u64,
            fields.as_ptr(),
            128,
            output.as_mut_ptr(),
            &mut token,
        )
    };
    // Adopt the same-read allocation before decoding can return an error.
    let diagnostic = NonNull::new(token).map(|token| Diagnostic {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    let input_bytes = strings
        .iter()
        .try_fold(256u64, |length, text| length.checked_add(text.len() as u64));
    match decode(status, &output, input_bytes) {
        Ok(()) => {
            require(
                diagnostic.is_none(),
                "successful Log append returned a failure owner",
            )?;
            Ok(AppendOutcome::Appended)
        }
        Err(error) => {
            require(
                error != Error::InvalidResponse,
                "invalid native Log v2 response",
            )?;
            let owns_failure = matches!(error, Error::Utf8 { .. } | Error::Json(_));
            require(
                diagnostic.is_some() == owns_failure,
                "native Log failure ownership differs from its status",
            )?;
            let mut append_words = [0u64; 8];
            append_words.copy_from_slice(&output[4..]);
            let failure = Rejected {
                status,
                error,
                append_words,
                diagnostic,
            };
            if let Some(owner) = failure.diagnostic.as_ref() {
                owner.context(&failure)?;
            }
            Ok(AppendOutcome::Rejected(failure))
        }
    }
}

/// Append exactly one Event with its caller-supplied timestamp and signed RCs.
pub fn append_event(path: &[u8], event: Event<'_>) -> Result<AppendOutcome, BoundaryError> {
    let mut fields = frame(1, event.ts_unix_ms, event.task_id);
    fields[6] = u64::from(event.commit_rc as u32);
    fields[7] = u64::from(event.reveal_rc as u32);
    append(
        path,
        fields,
        &[
            event.run_id,
            event.event_type,
            event.status,
            event.reason_code,
        ],
    )
}

/// Append exactly one Progress record without manufacturing an Event field.
pub fn append_progress(
    path: &[u8],
    progress: Progress<'_>,
) -> Result<AppendOutcome, BoundaryError> {
    append(
        path,
        frame(2, progress.ts_unix_ms, progress.task_id),
        &[progress.run_id, progress.state, progress.note],
    )
}

#[cfg(test)]
mod tests {
    use super::super::{JsonCategory, JsonError};
    use super::*;

    fn appended() -> [u64; 12] {
        let mut result = [0; 12];
        result[0] = RESULT_MAGIC;
        result[1] = 2;
        result[2] = 100;
        result[4] = u64::from_le_bytes(*b"WJAPP02\0");
        result
    }

    #[test]
    fn complete_log_phases_preserve_the_shared_append_diagnostic() {
        let mut result = appended();
        assert_eq!(decode(0, &result, Some(256)), Ok(()));
        for (status, expected) in [
            ((1 << 32) | 13, Error::StandardIo(13)),
            ((1 << 32) | 0x10000, Error::WriteZero),
            ((2 << 32) | 11, Error::RustixIo(11)),
            ((3 << 32) | 5, Error::Journal(5)),
            ((3 << 32) | 6, Error::Journal(6)),
            ((5 << 32) | 12, Error::Allocation(12)),
        ] {
            assert_eq!(decode(status, &result, Some(256)), Err(expected));
        }
        result[5] = 1;
        result[6] = 7;
        result[7] = 3;
        result[8] = 3;
        result[9] = 2;
        assert_eq!(
            decode((9 << 32) | 3, &result, Some(256)),
            Err(Error::Json(JsonError {
                line: 1,
                column: 7,
                category: JsonCategory::Eof,
                reason: 3,
                history: true,
            }))
        );
        result = appended();
        result[10] = 42;
        result[11] = 2;
        assert_eq!(
            decode(6 << 32, &result, Some(256)),
            Err(Error::Utf8 {
                valid_up_to: 42,
                error_len: Some(2),
            })
        );
        let mut allocated = [0; 12];
        allocated[0] = RESULT_MAGIC;
        allocated[1] = 1;
        assert_eq!(
            decode((5 << 32) | 12, &allocated, Some(256)),
            Err(Error::Allocation(12))
        );
    }

    #[test]
    fn typed_log_response_refuses_wrong_phase_and_impossible_clock_or_encoder_errors() {
        let good = appended();
        for index in [0usize, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11] {
            let mut changed = good;
            changed[index] = u64::MAX;
            assert_eq!(decode(0, &changed, Some(256)), Err(Error::InvalidResponse));
        }
        for length in [0, 256 * 6 + 1025, u64::MAX] {
            let mut changed = good;
            changed[2] = length;
            assert_eq!(decode(0, &changed, Some(256)), Err(Error::InvalidResponse));
        }
        assert_eq!(decode(0, &good, None), Err(Error::InvalidResponse));
        for status in [(4 << 32) | 1, (7 << 32) | 1, (10 << 32) | 102] {
            assert_eq!(
                decode(status, &good, Some(256)),
                Err(Error::InvalidResponse)
            );
        }
        let mut serializing = [0; 12];
        serializing[0] = RESULT_MAGIC;
        serializing[1] = 1;
        for status in [0, (6 << 32) | 5, (7 << 32) | 1, (10 << 32) | 102] {
            assert_eq!(
                decode(status, &serializing, Some(256)),
                Err(Error::InvalidResponse)
            );
        }
        serializing[4] = 1;
        assert_eq!(
            decode((5 << 32) | 12, &serializing, Some(256)),
            Err(Error::InvalidResponse)
        );
    }

    #[test]
    fn borrowed_log_header_preserves_full_timestamp_and_progress_reserved_words() {
        let fields = frame(2, u128::MAX, u64::MAX);
        assert_eq!(
            fields[..6],
            [FIELDS_MAGIC, 128, 2, u64::MAX, u64::MAX, u64::MAX]
        );
        assert_eq!(fields[6..], [0; 10]);
    }
}
