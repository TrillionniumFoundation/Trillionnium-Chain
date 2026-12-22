//! Borrowed transport for the complete original opaque audit lookup label.
//!
//! Native code owns all Unicode boundary handling, the exact sixteen wrapper
//! iterations, final label admission and ASCII folding. Rust forwards every
//! original UTF-8 byte and validates the returned representation.

use std::fmt;

const HEADER_BYTES: usize = 4;
const OUTPUT_BYTES: usize = 129;
const GUARD_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LookupError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}

impl fmt::Display for LookupError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::InvalidInput => "audit lookup frame extent is not representable",
            Self::AllocationFailure => "audit lookup frame allocation failed",
            Self::NativeRefusal => "native audit lookup normalization refused its frame",
            Self::InvalidResponse => "native audit lookup normalization returned invalid bytes",
        })
    }
}

impl std::error::Error for LookupError {}

unsafe extern "C" {
    fn trnm_worker_audit_lookup_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame_extent(payload: usize) -> Result<(usize, usize), LookupError> {
    let frame = HEADER_BYTES
        .checked_add(payload)
        .ok_or(LookupError::InvalidInput)?;
    let allocation = frame
        .checked_add(GUARD_BYTES * 2)
        .ok_or(LookupError::InvalidInput)?;
    Ok((frame, allocation))
}

/// Normalize one complete source label, preserving the original per-call limit.
///
/// Repeated calls remain distinct: a value with more than sixteen outer quote
/// wrappers can produce a different result on its second call, including None.
/// There is no raw-input cap. The final 128-byte bound is decided inside HIA.
pub fn normalize(value: &str) -> Result<Option<String>, LookupError> {
    let payload = value.as_bytes();
    let (frame_bytes, allocation) = frame_extent(payload.len())?;
    let mut input = Vec::new();
    input
        .try_reserve_exact(allocation)
        .map_err(|_| LookupError::AllocationFailure)?;
    input.resize(GUARD_BYTES, INPUT_GUARD);
    input.extend_from_slice(b"WFL1");
    input.extend_from_slice(payload);
    input.resize(allocation, INPUT_GUARD);
    let frame_end = GUARD_BYTES + frame_bytes;
    let mut output = [OUTPUT_FILL; GUARD_BYTES + OUTPUT_BYTES + GUARD_BYTES];
    let mut scratch = [SCRATCH_FILL; GUARD_BYTES * 3];
    // SAFETY: the pinned import-free entry uses this exact borrowed six-argument
    // ABI and retains no pointer. These live allocations are disjoint. Both
    // sides of every admitted span have guards; the original str is separate.
    let returned = unsafe {
        trnm_worker_audit_lookup_hia_v1(
            input[GUARD_BYTES..].as_ptr(),
            frame_bytes,
            output[GUARD_BYTES..].as_mut_ptr(),
            OUTPUT_BYTES,
            scratch[GUARD_BYTES..].as_mut_ptr(),
            GUARD_BYTES,
        )
    };
    if input[..GUARD_BYTES] != [INPUT_GUARD; GUARD_BYTES]
        || input[GUARD_BYTES..GUARD_BYTES + HEADER_BYTES] != *b"WFL1"
        || &input[GUARD_BYTES + HEADER_BYTES..frame_end] != payload
        || input[frame_end..] != [INPUT_GUARD; GUARD_BYTES]
        || output[..GUARD_BYTES] != [OUTPUT_FILL; GUARD_BYTES]
        || output[GUARD_BYTES + OUTPUT_BYTES..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; GUARD_BYTES * 3]
    {
        return Err(LookupError::InvalidResponse);
    }
    let admitted = &output[GUARD_BYTES..GUARD_BYTES + OUTPUT_BYTES];
    if matches!(returned, 0xffff_ffff | 0xffff_fffe) {
        return if admitted.iter().all(|&byte| byte == OUTPUT_FILL) {
            Err(LookupError::NativeRefusal)
        } else {
            Err(LookupError::InvalidResponse)
        };
    }
    let written = returned as usize;
    if written == 0
        || written > OUTPUT_BYTES
        || admitted[written..].iter().any(|&byte| byte != OUTPUT_FILL)
    {
        return Err(LookupError::InvalidResponse);
    }
    if written == 1 && admitted[0] == 0 {
        return Ok(None);
    }
    if written < 2 || admitted[0] != 1 {
        return Err(LookupError::InvalidResponse);
    }
    let canonical = &admitted[1..written];
    if canonical
        .iter()
        .any(|byte| !(b' '..=b'~').contains(byte) || byte.is_ascii_uppercase())
        || canonical.first() == Some(&b' ')
        || canonical.last() == Some(&b' ')
    {
        return Err(LookupError::InvalidResponse);
    }
    let text = std::str::from_utf8(canonical).map_err(|_| LookupError::InvalidResponse)?;
    let mut owned = String::new();
    owned
        .try_reserve_exact(text.len())
        .map_err(|_| LookupError::AllocationFailure)?;
    owned.push_str(text);
    Ok(Some(owned))
}

#[cfg(test)]
mod extent_tests {
    use super::*;

    #[test]
    fn frame_geometry_has_no_u32_input_cap() {
        let large = (u32::MAX as usize).checked_add(1).unwrap();
        assert_eq!(frame_extent(large), Ok((large + 4, large + 38)));
    }

    #[test]
    fn frame_geometry_overflow_refuses_before_allocation() {
        assert_eq!(frame_extent(usize::MAX), Err(LookupError::InvalidInput));
        assert_eq!(frame_extent(usize::MAX - 4), Err(LookupError::InvalidInput));
        assert_eq!(
            frame_extent(usize::MAX - 38),
            Ok((usize::MAX - 34, usize::MAX))
        );
    }
}
