//! Borrowed transport for the source-bound HIA Oracle ID classifier.

use std::error::Error;
use std::fmt;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum IdDecision {
    Canonical(String),
    Empty,
    NonCanonical(String),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InvalidNativeId;

impl fmt::Display for InvalidNativeId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("native Oracle ID ABI integrity failure")
    }
}

impl Error for InvalidNativeId {}

unsafe extern "C" {
    fn trnm_oracle_id_hia_v1(
        input: *const u8,
        input_length: usize,
        output: *mut u8,
        output_length: usize,
        workspace: *mut u8,
        workspace_length: usize,
    ) -> u32;
}

/// Classify an entire Rust string with one HIA call. Rust owns the buffers and
/// decodes the frame; trimming, ASCII case conversion, and character rejection
/// are performed by the retained HIA Oracle functions.
pub fn classify(raw: &str) -> Result<IdDecision, InvalidNativeId> {
    let output_capacity = raw.len().checked_add(8).ok_or(InvalidNativeId)?;
    let workspace_capacity = raw
        .len()
        .checked_mul(2)
        .and_then(|length| length.checked_add(512))
        .ok_or(InvalidNativeId)?;
    let output_extent = output_capacity.checked_add(16).ok_or(InvalidNativeId)?;
    let workspace_extent = workspace_capacity.checked_add(16).ok_or(InvalidNativeId)?;
    let mut output = vec![0xa5_u8; output_extent];
    let mut workspace = vec![0x6c_u8; workspace_extent];
    // SAFETY: all spans are live, disjoint and valid for the supplied lengths.
    // The pinned six-word ABI retains no pointer and performs a synchronous call.
    let status = unsafe {
        trnm_oracle_id_hia_v1(
            raw.as_ptr(),
            raw.len(),
            output.as_mut_ptr(),
            output_capacity,
            workspace.as_mut_ptr(),
            workspace_capacity,
        )
    };
    if output[output_capacity..] != [0xa5; 16]
        || workspace[workspace_capacity..] != [0x6c; 16]
        || status > 2
    {
        return Err(InvalidNativeId);
    }
    let length = u64::from_le_bytes(output[..8].try_into().map_err(|_| InvalidNativeId)?);
    let length = usize::try_from(length).map_err(|_| InvalidNativeId)?;
    if length > raw.len() {
        return Err(InvalidNativeId);
    }
    let end = 8 + length;
    if output[end..].iter().any(|byte| *byte != 0xa5) {
        return Err(InvalidNativeId);
    }
    if status == 1 {
        return if length == 0 {
            Ok(IdDecision::Empty)
        } else {
            Err(InvalidNativeId)
        };
    }
    if length == 0 {
        return Err(InvalidNativeId);
    }
    let canonical = String::from_utf8(output[8..end].to_vec()).map_err(|_| InvalidNativeId)?;
    match status {
        0 if canonical.as_bytes() == raw.as_bytes() => Ok(IdDecision::Canonical(canonical)),
        2 => Ok(IdDecision::NonCanonical(canonical)),
        _ => Err(InvalidNativeId),
    }
}
