//! Borrowed transport for generic audit query offset selection.
//!
//! HIA owns the original ordered selection of offsets below the actual export
//! slice length. Rust frames all offsets without a business limit, checks the
//! ABI spans, and decodes the resulting ordered offsets.

use std::fmt;

const HEADER_BYTES: usize = 24;
const COUNT_BYTES: usize = 8;
const WORD_BYTES: usize = 8;
const GUARD_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OffsetsError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}

impl fmt::Display for OffsetsError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::InvalidInput => "audit query offset frame extent is not representable",
            Self::AllocationFailure => "audit query offset frame allocation failed",
            Self::NativeRefusal => "native audit query offset selection refused its frame",
            Self::InvalidResponse => "native audit query offset selection returned invalid bytes",
        })
    }
}

impl std::error::Error for OffsetsError {}

unsafe extern "C" {
    fn trnm_worker_audit_query_offsets_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn extents(count: usize) -> Result<(usize, usize, usize, usize), OffsetsError> {
    let payload = count
        .checked_mul(WORD_BYTES)
        .ok_or(OffsetsError::InvalidInput)?;
    let frame = HEADER_BYTES
        .checked_add(payload)
        .ok_or(OffsetsError::InvalidInput)?;
    let input_allocation = frame
        .checked_add(GUARD_BYTES * 2)
        .ok_or(OffsetsError::InvalidInput)?;
    let output = COUNT_BYTES
        .checked_add(payload)
        .ok_or(OffsetsError::InvalidInput)?;
    let output_allocation = output
        .checked_add(GUARD_BYTES * 2)
        .ok_or(OffsetsError::InvalidInput)?;
    Ok((frame, input_allocation, output, output_allocation))
}

fn read_word(bytes: &[u8]) -> Result<u64, OffsetsError> {
    let word: [u8; WORD_BYTES] = bytes
        .try_into()
        .map_err(|_| OffsetsError::InvalidResponse)?;
    Ok(u64::from_le_bytes(word))
}

/// Select the original ordered offsets that address the actual export slice.
///
/// This deliberately does not receive an index version, declared total, map key,
/// or record contents. Those do not govern the original generic helper's offset
/// selection. Duplicate and unordered in-range offsets remain in their input
/// order. No normalization, sorting, deduplication, or host predicate is used.
pub fn select(exports_len: usize, offsets: &[usize]) -> Result<Vec<usize>, OffsetsError> {
    let exports_word = u64::try_from(exports_len).map_err(|_| OffsetsError::InvalidInput)?;
    let count_word = u64::try_from(offsets.len()).map_err(|_| OffsetsError::InvalidInput)?;
    let (frame_bytes, input_allocation, output_bytes, output_allocation) = extents(offsets.len())?;
    let mut input = Vec::new();
    input
        .try_reserve_exact(input_allocation)
        .map_err(|_| OffsetsError::AllocationFailure)?;
    input.resize(GUARD_BYTES, INPUT_GUARD);
    input.extend_from_slice(b"WQO1");
    input.extend_from_slice(&[0; 4]);
    input.extend_from_slice(&exports_word.to_le_bytes());
    input.extend_from_slice(&count_word.to_le_bytes());
    for &offset in offsets {
        input.extend_from_slice(
            &u64::try_from(offset)
                .map_err(|_| OffsetsError::InvalidInput)?
                .to_le_bytes(),
        );
    }
    input.resize(input_allocation, INPUT_GUARD);
    let frame_end = GUARD_BYTES + frame_bytes;
    let mut output = Vec::new();
    output
        .try_reserve_exact(output_allocation)
        .map_err(|_| OffsetsError::AllocationFailure)?;
    output.resize(output_allocation, OUTPUT_FILL);
    let mut scratch = [SCRATCH_FILL; GUARD_BYTES * 3];
    // SAFETY: the pinned entry retains no pointers and uses this exact borrowed
    // ABI. The three allocations are live and disjoint. Every admitted span is
    // surrounded by guards; the caller's original offset slice is separate.
    let returned = unsafe {
        trnm_worker_audit_query_offsets_hia_v1(
            input[GUARD_BYTES..].as_ptr(),
            frame_bytes,
            output[GUARD_BYTES..].as_mut_ptr(),
            output_bytes,
            scratch[GUARD_BYTES..].as_mut_ptr(),
            GUARD_BYTES,
        )
    };
    if input[..GUARD_BYTES] != [INPUT_GUARD; GUARD_BYTES]
        || input[GUARD_BYTES..GUARD_BYTES + 4] != *b"WQO1"
        || input[GUARD_BYTES + 4..GUARD_BYTES + 8] != [0; 4]
        || input[GUARD_BYTES + 8..GUARD_BYTES + 16] != exports_word.to_le_bytes()
        || input[GUARD_BYTES + 16..GUARD_BYTES + HEADER_BYTES] != count_word.to_le_bytes()
        || input[frame_end..] != [INPUT_GUARD; GUARD_BYTES]
        || output[..GUARD_BYTES] != [OUTPUT_FILL; GUARD_BYTES]
        || output[GUARD_BYTES + output_bytes..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; GUARD_BYTES * 3]
    {
        return Err(OffsetsError::InvalidResponse);
    }
    for (bytes, &original) in input[GUARD_BYTES + HEADER_BYTES..frame_end]
        .chunks_exact(WORD_BYTES)
        .zip(offsets)
    {
        if read_word(bytes)?
            != u64::try_from(original).map_err(|_| OffsetsError::InvalidResponse)?
        {
            return Err(OffsetsError::InvalidResponse);
        }
    }
    let admitted = &output[GUARD_BYTES..GUARD_BYTES + output_bytes];
    if matches!(returned, 0xffff_ffff | 0xffff_fffe) {
        return if admitted.iter().all(|&byte| byte == OUTPUT_FILL) {
            Err(OffsetsError::NativeRefusal)
        } else {
            Err(OffsetsError::InvalidResponse)
        };
    }
    if returned != 0 {
        return Err(OffsetsError::InvalidResponse);
    }
    let count = usize::try_from(read_word(&admitted[..COUNT_BYTES])?)
        .map_err(|_| OffsetsError::InvalidResponse)?;
    if count > offsets.len() {
        return Err(OffsetsError::InvalidResponse);
    }
    let written = COUNT_BYTES
        .checked_add(
            count
                .checked_mul(WORD_BYTES)
                .ok_or(OffsetsError::InvalidResponse)?,
        )
        .ok_or(OffsetsError::InvalidResponse)?;
    if written > admitted.len() || admitted[written..].iter().any(|&byte| byte != OUTPUT_FILL) {
        return Err(OffsetsError::InvalidResponse);
    }
    let mut selected = Vec::new();
    selected
        .try_reserve_exact(count)
        .map_err(|_| OffsetsError::AllocationFailure)?;
    for bytes in admitted[COUNT_BYTES..written].chunks_exact(WORD_BYTES) {
        let offset =
            usize::try_from(read_word(bytes)?).map_err(|_| OffsetsError::InvalidResponse)?;
        if offset >= exports_len {
            return Err(OffsetsError::InvalidResponse);
        }
        selected.push(offset);
    }
    Ok(selected)
}

#[cfg(test)]
mod extent_tests {
    use super::*;

    #[test]
    fn frame_geometry_has_no_u32_input_or_output_limit() {
        let count = (u32::MAX as usize) / WORD_BYTES + 1;
        let payload = count * WORD_BYTES;
        assert!(payload > u32::MAX as usize);
        assert_eq!(
            extents(count),
            Ok((payload + 24, payload + 58, payload + 8, payload + 42))
        );
    }

    #[test]
    fn frame_geometry_overflow_refuses_before_allocation() {
        assert_eq!(extents(usize::MAX), Err(OffsetsError::InvalidInput));
        assert_eq!(
            extents(usize::MAX / WORD_BYTES),
            Err(OffsetsError::InvalidInput)
        );
        assert_eq!(extents(0), Ok((24, 58, 8, 42)));
    }
}
