//! Typed transport for the complete original Worker audit provenance fields.
//!
//! The full original optional UTF-8 value reaches HIA unchanged. Native code
//! owns trimming, aliases, field admission and canonicalization. Rust checks
//! the returned representation and never substitutes a host projection.

use std::fmt;

const HEADER_BYTES: usize = 6;
const OUTPUT_BYTES: usize = 129;
const GUARD_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum ProvenanceField {
    ProviderRequestId = 0,
    AgentProtocol = 1,
    ComplianceProfile = 2,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ProjectionError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}

impl fmt::Display for ProjectionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::InvalidInput => "audit provenance frame extent is not representable",
            Self::AllocationFailure => "audit provenance frame allocation failed",
            Self::NativeRefusal => "native audit provenance projection refused its frame",
            Self::InvalidResponse => "native audit provenance projection returned invalid bytes",
        })
    }
}

impl std::error::Error for ProjectionError {}

unsafe extern "C" {
    fn trnm_worker_audit_provenance_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Project a complete optional source field without a whole-value fixture cap.
///
/// Original per-field bounds apply only inside HIA after the original trimming
/// rules. Arbitrarily long boundary whitespace, controls or invisible fillers
/// can surround a short valid provider request ID; protocol/profile values use
/// their distinct original Unicode whitespace rule.
pub fn project(
    field: ProvenanceField,
    value: Option<&str>,
) -> Result<Option<String>, ProjectionError> {
    let payload = value.unwrap_or("").as_bytes();
    let frame_bytes = HEADER_BYTES
        .checked_add(payload.len())
        .ok_or(ProjectionError::InvalidInput)?;
    let allocation = frame_bytes
        .checked_add(GUARD_BYTES)
        .ok_or(ProjectionError::InvalidInput)?;
    let kind = field as u8;
    let present = u8::from(value.is_some());
    let mut input = Vec::new();
    input
        .try_reserve_exact(allocation)
        .map_err(|_| ProjectionError::AllocationFailure)?;
    input.extend_from_slice(b"WPP1");
    input.extend_from_slice(&[kind, present]);
    input.extend_from_slice(payload);
    input.resize(allocation, INPUT_GUARD);
    let mut output = [OUTPUT_FILL; OUTPUT_BYTES + GUARD_BYTES];
    let mut scratch = [SCRATCH_FILL; GUARD_BYTES];
    // SAFETY: the exact pinned import-free Selfhost entry uses this borrowed
    // six-argument ABI and retains no pointer. All allocations are live and
    // disjoint. Input/output admitted spans exclude adjacent guards. The source
    // Rust string remains separate for complete input validation.
    let returned = unsafe {
        trnm_worker_audit_provenance_hia_v1(
            input.as_ptr(),
            frame_bytes,
            output.as_mut_ptr(),
            OUTPUT_BYTES,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if input[..4] != *b"WPP1"
        || input[4] != kind
        || input[5] != present
        || &input[HEADER_BYTES..frame_bytes] != payload
        || input[frame_bytes..] != [INPUT_GUARD; GUARD_BYTES]
        || output[OUTPUT_BYTES..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; GUARD_BYTES]
    {
        return Err(ProjectionError::InvalidResponse);
    }
    if matches!(returned, 0xffff_ffff | 0xffff_fffe) {
        return if output[..OUTPUT_BYTES]
            .iter()
            .all(|&byte| byte == OUTPUT_FILL)
        {
            Err(ProjectionError::NativeRefusal)
        } else {
            Err(ProjectionError::InvalidResponse)
        };
    }
    let written = returned as usize;
    if written == 0
        || written > OUTPUT_BYTES
        || output[written..].iter().any(|&byte| byte != OUTPUT_FILL)
    {
        return Err(ProjectionError::InvalidResponse);
    }
    if written == 1 && output[0] == 0 {
        return Ok(None);
    }
    if written < 2 || output[0] != 1 || value.is_none() {
        return Err(ProjectionError::InvalidResponse);
    }
    let canonical = &output[1..written];
    let valid = match field {
        ProvenanceField::ProviderRequestId => {
            canonical.len() <= 128
                && canonical
                    .iter()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(*b, b'-' | b'_' | b'.'))
                && canonical.first().is_some_and(u8::is_ascii_alphanumeric)
                && canonical.last().is_some_and(u8::is_ascii_alphanumeric)
        }
        ProvenanceField::AgentProtocol => canonical == b"mcp" || canonical == b"a2a",
        ProvenanceField::ComplianceProfile => {
            canonical.len() <= 64
                && canonical
                    .iter()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || *b == b'-')
                && canonical.first().is_some_and(u8::is_ascii_lowercase)
                && canonical.last().is_some_and(u8::is_ascii_alphanumeric)
                && canonical.contains(&b'-')
                && canonical.windows(2).all(|pair| pair != b"--")
        }
    };
    if !valid {
        return Err(ProjectionError::InvalidResponse);
    }
    let text = std::str::from_utf8(canonical).map_err(|_| ProjectionError::InvalidResponse)?;
    Ok(Some(text.to_owned()))
}
