//! Complete validation of the original typed Worker audit index.
//!
//! Native code decides version, total and the first bad offset, and produces
//! the exact original Display diagnostic. Rust only frames original values,
//! checks the borrowed-buffer contract and transports the native result.

use std::collections::BTreeMap;
use std::fmt;

const HEADER_BYTES: usize = 24;
const GUARD_BYTES: usize = 17;
const UNUSED_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xfe;
const SCRATCH_FILL: u8 = 0x9c;
const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;
const ERROR_PREFIX_BYTES: usize = 8;
const ERROR_OVERHEAD_BYTES: usize = 136;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ValidationError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}
impl fmt::Display for ValidationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::InvalidInput => "audit index validation transport extent is not representable",
            Self::AllocationFailure => "audit index validation transport allocation failed",
            Self::NativeRefusal => "native audit index validation refused its typed request",
            Self::InvalidResponse => "native audit index validation violated its buffer contract",
        })
    }
}
impl std::error::Error for ValidationError {}

unsafe extern "C" {
    fn trnm_worker_audit_index_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}
fn filled(length: usize, value: u8) -> Result<Vec<u8>, ValidationError> {
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(length)
        .map_err(|_| ValidationError::AllocationFailure)?;
    bytes.resize(length, value);
    Ok(bytes)
}
fn word(value: usize) -> Result<[u8; 8], ValidationError> {
    Ok(u64::try_from(value)
        .map_err(|_| ValidationError::InvalidInput)?
        .to_le_bytes())
}
fn error_capacity(max_key_bytes: usize) -> Result<usize, ValidationError> {
    max_key_bytes
        .checked_add(ERROR_OVERHEAD_BYTES)
        .ok_or(ValidationError::InvalidInput)
}
fn guarded_extent(length: usize) -> Result<usize, ValidationError> {
    length
        .checked_add(GUARD_BYTES * 2)
        .ok_or(ValidationError::InvalidInput)
}

fn geometry(maps: &[&BTreeMap<String, Vec<usize>>; 8]) -> Result<(usize, usize), ValidationError> {
    let mut frame_bytes = HEADER_BYTES + 8 * 8;
    let mut max_key_bytes = 0;
    for map in maps {
        for (key, rows) in *map {
            let row_bytes = rows
                .len()
                .checked_mul(8)
                .ok_or(ValidationError::InvalidInput)?;
            frame_bytes = frame_bytes
                .checked_add(16)
                .and_then(|bytes| bytes.checked_add(key.len()))
                .and_then(|bytes| bytes.checked_add(row_bytes))
                .ok_or(ValidationError::InvalidInput)?;
            max_key_bytes = max_key_bytes.max(key.len());
        }
    }
    Ok((frame_bytes, error_capacity(max_key_bytes)?))
}
fn visit_frame(
    version: u8,
    total_records: usize,
    exports_len: usize,
    maps: &[&BTreeMap<String, Vec<usize>>; 8],
    mut visit: impl FnMut(&[u8]) -> Result<(), ValidationError>,
) -> Result<(), ValidationError> {
    let mut header = [0; HEADER_BYTES];
    header[..4].copy_from_slice(b"WIV1");
    header[4] = version;
    header[8..16].copy_from_slice(&word(total_records)?);
    header[16..24].copy_from_slice(&word(exports_len)?);
    visit(&header)?;
    for map in maps {
        visit(&word(map.len())?)?;
        for (key, rows) in *map {
            visit(&word(key.len())?)?;
            visit(&word(rows.len())?)?;
            visit(key.as_bytes())?;
            for value in rows {
                visit(&word(*value)?)?;
            }
        }
    }
    Ok(())
}

/// Validate all eight original maps in their fixed declaration order.
///
/// Maps are task ID, status, status phase, provider, model, agent protocol,
/// compliance profile and provenance fingerprint. Keys are transported exactly;
/// each BTreeMap's existing order and every Vec's original order are retained.
/// None is native acceptance; Some is the complete native Display diagnostic.
/// There is no record-count, key-length or u32 aggregate-size cap.
pub fn validate(
    version: u8,
    total_records: usize,
    exports_len: usize,
    maps: [&BTreeMap<String, Vec<usize>>; 8],
) -> Result<Option<String>, ValidationError> {
    let (frame_bytes, output_bytes) = geometry(&maps)?;
    let mut input = filled(guarded_extent(frame_bytes)?, INPUT_GUARD)?;
    let mut at = GUARD_BYTES;
    visit_frame(version, total_records, exports_len, &maps, |part| {
        let end = at
            .checked_add(part.len())
            .ok_or(ValidationError::InvalidInput)?;
        input
            .get_mut(at..end)
            .ok_or(ValidationError::InvalidInput)?
            .copy_from_slice(part);
        at = end;
        Ok(())
    })?;
    if at != GUARD_BYTES + frame_bytes {
        return Err(ValidationError::InvalidInput);
    }
    let mut output = filled(guarded_extent(output_bytes)?, OUTPUT_FILL)?;
    let mut scratch = [SCRATCH_FILL; GUARD_BYTES * 2 + UNUSED_BYTES];

    // SAFETY: the source-bound native object implements the six-argument
    // borrowed-buffer ABI, imports nothing and retains no pointer. All three
    // admitted spans are live and disjoint; guards surround each span.
    // Original typed values remain separate for complete input verification.
    let returned = unsafe {
        trnm_worker_audit_index_validate_hia_v1(
            input.as_ptr().add(GUARD_BYTES),
            frame_bytes,
            output.as_mut_ptr().add(GUARD_BYTES),
            output_bytes,
            scratch.as_mut_ptr().add(GUARD_BYTES),
            UNUSED_BYTES,
        )
    };
    if input[..GUARD_BYTES] != [INPUT_GUARD; GUARD_BYTES]
        || input[GUARD_BYTES + frame_bytes..] != [INPUT_GUARD; GUARD_BYTES]
        || output[..GUARD_BYTES] != [OUTPUT_FILL; GUARD_BYTES]
        || output[GUARD_BYTES + output_bytes..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; GUARD_BYTES * 2 + UNUSED_BYTES]
    {
        return Err(ValidationError::InvalidResponse);
    }
    // Verify every original frame byte without a second potentially large
    // frame allocation. This visitor contains no validation policy.
    at = GUARD_BYTES;
    visit_frame(version, total_records, exports_len, &maps, |part| {
        let end = at
            .checked_add(part.len())
            .ok_or(ValidationError::InvalidResponse)?;
        if input.get(at..end) != Some(part) {
            return Err(ValidationError::InvalidResponse);
        }
        at = end;
        Ok(())
    })?;
    if at != GUARD_BYTES + frame_bytes {
        return Err(ValidationError::InvalidResponse);
    }
    let body = &output[GUARD_BYTES..GUARD_BYTES + output_bytes];
    match returned {
        0 => {
            if body.iter().any(|byte| *byte != OUTPUT_FILL) {
                return Err(ValidationError::InvalidResponse);
            }
            Ok(None)
        }
        1 => {
            let length = u64::from_le_bytes(
                body[..ERROR_PREFIX_BYTES]
                    .try_into()
                    .map_err(|_| ValidationError::InvalidResponse)?,
            );
            let length = usize::try_from(length).map_err(|_| ValidationError::InvalidResponse)?;
            let end = ERROR_PREFIX_BYTES
                .checked_add(length)
                .ok_or(ValidationError::InvalidResponse)?;
            if length == 0 || end > output_bytes {
                return Err(ValidationError::InvalidResponse);
            }
            if body[end..].iter().any(|byte| *byte != OUTPUT_FILL) {
                return Err(ValidationError::InvalidResponse);
            }
            let text = std::str::from_utf8(&body[ERROR_PREFIX_BYTES..end])
                .map_err(|_| ValidationError::InvalidResponse)?;
            let mut owned = String::new();
            owned
                .try_reserve_exact(text.len())
                .map_err(|_| ValidationError::AllocationFailure)?;
            owned.push_str(text);
            Ok(Some(owned))
        }
        INVALID | CAPACITY => {
            if body.iter().any(|byte| *byte != OUTPUT_FILL) {
                return Err(ValidationError::InvalidResponse);
            }
            Err(ValidationError::NativeRefusal)
        }
        _ => Err(ValidationError::InvalidResponse),
    }
}

#[cfg(test)]
mod extent_tests {
    use super::*;

    #[test]
    #[cfg(target_pointer_width = "64")]
    fn diagnostic_extent_above_u32_is_not_a_status_length_limit() {
        let key_bytes = u32::MAX as usize;
        assert_eq!(error_capacity(key_bytes).unwrap(), key_bytes + 136);
        assert!(guarded_extent(error_capacity(key_bytes).unwrap()).unwrap() > key_bytes);
    }

    #[test]
    fn transport_extent_overflow_is_refused_before_allocation() {
        assert_eq!(
            error_capacity(usize::MAX),
            Err(ValidationError::InvalidInput)
        );
        assert_eq!(
            guarded_extent(usize::MAX),
            Err(ValidationError::InvalidInput)
        );
    }
}
