//! Complete optional reputation projection for the ordinary Worker audit export.
//!
//! The source-bound HIA object owns classification, signed rounding and all
//! seven returned values. This boundary only frames the borrowed request and
//! decodes its result. A refusal never invokes the Rust projection.

const OUTPUT_BYTES: usize = 41;
const GUARD: usize = 17;
const FILL: u8 = 0xa5;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ProjectionError {
    NativeRefusal,
    InvalidResponse,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ReputationProjection {
    label: [u8; 23],
    label_len: u8,
    pub delta: i32,
    pub tier: u8,
    pub weight_bps: u16,
    pub score_bps: i32,
    pub rank_ordinal: u8,
    pub gap_bps_from_best: i32,
}

impl ReputationProjection {
    pub fn label(&self) -> &str {
        // The only constructor validates this entire prefix as ASCII.
        std::str::from_utf8(&self.label[..usize::from(self.label_len)])
            .expect("validated native audit label")
    }
}

unsafe extern "C" {
    fn trnm_worker_audit_reputation_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Project the full `Option<i32>` domain, preserving all seven absent fields.
pub fn project(delta: Option<i32>) -> Result<Option<ReputationProjection>, ProjectionError> {
    let mut input = [0u8; 9];
    input[..4].copy_from_slice(b"WJR1");
    input[4] = u8::from(delta.is_some());
    input[5..].copy_from_slice(&delta.unwrap_or(0).to_le_bytes());
    let expected_input = input;
    let mut output = [FILL; OUTPUT_BYTES + GUARD];
    let mut scratch = [0x9c; GUARD];
    // SAFETY: the build binds this exact import-free Selfhost entry and its
    // six-argument borrowed-buffer ABI. All three live stack arrays are
    // disjoint. Only OUTPUT_BYTES are admitted as writable output, leaving
    // an independent outer guard. No pointer or external authority is retained.
    let status = unsafe {
        trnm_worker_audit_reputation_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            OUTPUT_BYTES,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if input != expected_input
        || output[OUTPUT_BYTES..] != [FILL; GUARD]
        || scratch != [0x9c; GUARD]
    {
        return Err(ProjectionError::InvalidResponse);
    }
    if matches!(status, 0xffff_ffff | 0xffff_fffe) {
        return if output[..OUTPUT_BYTES] == [FILL; OUTPUT_BYTES] {
            Err(ProjectionError::NativeRefusal)
        } else {
            Err(ProjectionError::InvalidResponse)
        };
    }
    let count = status as usize;
    if count == 0 || count > OUTPUT_BYTES || output[count..].iter().any(|&byte| byte != FILL) {
        return Err(ProjectionError::InvalidResponse);
    }
    if count == 1 && output[0] == 0 {
        return Ok(None);
    }
    if count < 19 || output[0] != 1 || usize::from(output[17]) != count - 18 {
        return Err(ProjectionError::InvalidResponse);
    }
    let label_bytes = &output[18..count];
    if !label_bytes
        .iter()
        .all(|byte| byte.is_ascii_lowercase() || *byte == b'_')
    {
        return Err(ProjectionError::InvalidResponse);
    }
    let mut label = [0u8; 23];
    label[..label_bytes.len()].copy_from_slice(label_bytes);
    let mut delta_bytes = [0u8; 4];
    delta_bytes.copy_from_slice(&output[1..5]);
    let mut weight_bytes = [0u8; 2];
    weight_bytes.copy_from_slice(&output[6..8]);
    let mut score_bytes = [0u8; 4];
    score_bytes.copy_from_slice(&output[8..12]);
    let mut gap_bytes = [0u8; 4];
    gap_bytes.copy_from_slice(&output[13..17]);
    Ok(Some(ReputationProjection {
        label,
        label_len: output[17],
        delta: i32::from_le_bytes(delta_bytes),
        tier: output[5],
        weight_bps: u16::from_le_bytes(weight_bytes),
        score_bps: i32::from_le_bytes(score_bytes),
        rank_ordinal: output[12],
        gap_bps_from_best: i32::from_le_bytes(gap_bytes),
    }))
}
