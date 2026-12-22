//! Borrowed typed transport for one complete native audit JSON record.
//!
//! HIA owns JSON escaping, numeric formatting, field order, nulls and every
//! output byte. This bridge only frames the original fields, checks the
//! borrowed-buffer contract and converts the complete native UTF-8 result.
//! The caller retains its separate trailing-LF write and file/index ordering.

use std::fmt;

const HEADER_BYTES: usize = 108;
const GUARD_BYTES: usize = 17;
const UNUSED_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xfe;
const SCRATCH_FILL: u8 = 0x9c;
const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;
const MAX_NATIVE_BYTES: usize = 0xffff_fffd;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct AuditJsonlRow<'a> {
    pub request_id: &'a str,
    pub task_id: u64,
    pub status: &'a str,
    pub provider_request_id: Option<&'a str>,
    pub provenance_schema_version: Option<&'a str>,
    pub provenance_fingerprint: Option<&'a str>,
    pub provider: Option<&'a str>,
    pub model: Option<&'a str>,
    pub adapter: Option<&'a str>,
    pub agent_protocol: Option<&'a str>,
    pub compliance_profile: Option<&'a str>,
    pub reputation_label: Option<&'a str>,
    pub reputation_delta: Option<i32>,
    pub reputation_tier: Option<u8>,
    pub reputation_weight_bps: Option<u16>,
    pub reputation_score_bps: Option<i32>,
    pub reputation_rank_ordinal: Option<u8>,
    pub reputation_gap_bps_from_best: Option<i32>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum JsonlError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}

impl fmt::Display for JsonlError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::InvalidInput => "audit JSON fields exceed the WJL1 representation",
            Self::AllocationFailure => "audit JSON transport allocation failed",
            Self::NativeRefusal => "native audit JSON entry refused its typed request",
            Self::InvalidResponse => {
                "native audit JSON entry violated its output or buffer contract"
            }
        })
    }
}

impl std::error::Error for JsonlError {}

unsafe extern "C" {
    fn trnm_worker_audit_jsonl_line_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_audit_jsonl_line_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn text_fields<'a>(row: &AuditJsonlRow<'a>) -> [Option<&'a str>; 11] {
    [
        Some(row.request_id),
        Some(row.status),
        row.provider_request_id,
        row.provenance_schema_version,
        row.provenance_fingerprint,
        row.provider,
        row.model,
        row.adapter,
        row.agent_protocol,
        row.compliance_profile,
        row.reputation_label,
    ]
}

fn numeric_fields(row: &AuditJsonlRow<'_>) -> [Option<u64>; 6] {
    [
        row.reputation_delta.map(|value| u64::from(value as u32)),
        row.reputation_tier.map(u64::from),
        row.reputation_weight_bps.map(u64::from),
        row.reputation_score_bps
            .map(|value| u64::from(value as u32)),
        row.reputation_rank_ordinal.map(u64::from),
        row.reputation_gap_bps_from_best
            .map(|value| u64::from(value as u32)),
    ]
}

fn header(
    row: &AuditJsonlRow<'_>,
    fields: &[Option<&str>; 11],
) -> Result<([u8; HEADER_BYTES], usize), JsonlError> {
    let mut bytes = [0; HEADER_BYTES];
    bytes[..4].copy_from_slice(b"WJL1");
    bytes[8..16].copy_from_slice(&row.task_id.to_le_bytes());
    let mut mask = 0u32;
    let mut frame_bytes = HEADER_BYTES;
    for (index, field) in fields.iter().enumerate() {
        let length = field.map_or(0, str::len);
        let encoded = u32::try_from(length).map_err(|_| JsonlError::InvalidInput)?;
        frame_bytes = frame_bytes
            .checked_add(length)
            .ok_or(JsonlError::InvalidInput)?;
        let start = 64 + 4 * index;
        bytes[start..start + 4].copy_from_slice(&encoded.to_le_bytes());
        if index >= 2 && field.is_some() {
            mask |= 1 << (index - 2);
        }
    }
    for (index, value) in numeric_fields(row).into_iter().enumerate() {
        let start = 16 + 8 * index;
        bytes[start..start + 8].copy_from_slice(&value.unwrap_or(0).to_le_bytes());
        if value.is_some() {
            mask |= 1 << (9 + index);
        }
    }
    bytes[4..8].copy_from_slice(&mask.to_le_bytes());
    // This is the native wire's reserved-u32 representation boundary, not a
    // journal, fixture, line or production-output limit.
    if frame_bytes > MAX_NATIVE_BYTES {
        return Err(JsonlError::InvalidInput);
    }
    Ok((bytes, frame_bytes))
}

fn filled(length: usize, byte: u8) -> Result<Vec<u8>, JsonlError> {
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(length)
        .map_err(|_| JsonlError::AllocationFailure)?;
    bytes.resize(length, byte);
    Ok(bytes)
}

fn input_unchanged(
    input: &[u8],
    original_header: &[u8; HEADER_BYTES],
    fields: &[Option<&str>; 11],
    frame_bytes: usize,
) -> bool {
    if input[..HEADER_BYTES] != *original_header
        || input[frame_bytes..] != [INPUT_GUARD; GUARD_BYTES]
    {
        return false;
    }
    let mut position = HEADER_BYTES;
    for field in fields {
        let expected = field.unwrap_or("").as_bytes();
        if &input[position..position + expected.len()] != expected {
            return false;
        }
        position += expected.len();
    }
    position == frame_bytes
}

/// Encode the complete original eighteen fields through the actual HIA entries.
///
/// None is explicitly JSON null; Some("") is an explicitly present empty string.
/// All strings remain complete UTF-8 and every integer retains its original Rust
/// domain. There is no host serializer, normalization, per-field fixture limit
/// or 1-MiB/64-MiB output cap. The returned String never includes the caller's LF.
pub fn encode_line(row: &AuditJsonlRow<'_>) -> Result<String, JsonlError> {
    let fields = text_fields(row);
    let (original_header, frame_bytes) = header(row, &fields)?;
    let input_allocation = frame_bytes
        .checked_add(GUARD_BYTES)
        .ok_or(JsonlError::InvalidInput)?;
    let mut input = filled(input_allocation, INPUT_GUARD)?;
    input[..HEADER_BYTES].copy_from_slice(&original_header);
    let mut position = HEADER_BYTES;
    for field in fields {
        let value = field.unwrap_or("").as_bytes();
        input[position..position + value.len()].copy_from_slice(value);
        position += value.len();
    }
    let mut measurement = [OUTPUT_FILL; UNUSED_BYTES + GUARD_BYTES];
    let mut scratch = [SCRATCH_FILL; UNUSED_BYTES + GUARD_BYTES];
    // SAFETY: both symbols are exact source-bound, import-free native objects
    // with this six-argument synchronous borrowed-buffer ABI. The copied input,
    // output and scratch allocations are live and disjoint, and no pointer is
    // retained. Guards lie beyond every admitted span. The original borrowed
    // fields are distinct from the copied frame, permitting a complete input
    // comparison without cloning another potentially large frame.
    let measured = unsafe {
        trnm_worker_audit_jsonl_line_measure_hia_v1(
            input.as_ptr(),
            frame_bytes,
            measurement.as_mut_ptr(),
            UNUSED_BYTES,
            scratch.as_mut_ptr(),
            UNUSED_BYTES,
        )
    };
    if !input_unchanged(&input, &original_header, &fields, frame_bytes)
        || measurement != [OUTPUT_FILL; UNUSED_BYTES + GUARD_BYTES]
        || scratch != [SCRATCH_FILL; UNUSED_BYTES + GUARD_BYTES]
    {
        return Err(JsonlError::InvalidResponse);
    }
    if matches!(measured, INVALID | CAPACITY) {
        return Err(JsonlError::NativeRefusal);
    }
    let needed = measured as usize;
    if needed == 0 {
        return Err(JsonlError::InvalidResponse);
    }
    let output_allocation = needed
        .checked_add(GUARD_BYTES)
        .ok_or(JsonlError::InvalidResponse)?;
    let mut output = filled(output_allocation, OUTPUT_FILL)?;
    // SAFETY: the same immutable, completely validated frame is reused without
    // re-encoding. Output capacity is exactly the actual native measurement;
    // the output guard remains outside it. Other lifetimes and disjointness
    // are identical to the measure call above.
    let emitted = unsafe {
        trnm_worker_audit_jsonl_line_hia_v1(
            input.as_ptr(),
            frame_bytes,
            output.as_mut_ptr(),
            needed,
            scratch.as_mut_ptr(),
            UNUSED_BYTES,
        )
    };
    if !input_unchanged(&input, &original_header, &fields, frame_bytes)
        || output[needed..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; UNUSED_BYTES + GUARD_BYTES]
    {
        return Err(JsonlError::InvalidResponse);
    }
    if matches!(emitted, INVALID | CAPACITY) {
        return if output[..needed].iter().all(|&byte| byte == OUTPUT_FILL) {
            Err(JsonlError::NativeRefusal)
        } else {
            Err(JsonlError::InvalidResponse)
        };
    }
    if emitted != measured
        || !output[..needed].starts_with(b"{\"request_id\":")
        || output[needed - 1] != b'}'
        || output[..needed].iter().any(|&byte| byte < 0x20)
    {
        return Err(JsonlError::InvalidResponse);
    }
    output.truncate(needed);
    String::from_utf8(output).map_err(|_| JsonlError::InvalidResponse)
}
