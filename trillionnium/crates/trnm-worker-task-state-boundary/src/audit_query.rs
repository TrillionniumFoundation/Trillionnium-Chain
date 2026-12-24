//! Complete native pretty text for From-constructed Worker query output.
//!
//! Native entries own the twenty-one row fields and every layout token.
//! Rust transports original borrowed values and assembles one complete String.
//! Aggregate length and allocation use usize without an aggregate u32 ceiling.

use std::fmt;

const HEADER_BYTES: usize = 108;
const LAYOUT_HEADER_BYTES: usize = 22;
const GUARD_BYTES: usize = 17;
const UNUSED_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xfe;
const SCRATCH_FILL: u8 = 0x9c;
const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;
const MAX_NATIVE_BYTES: usize = 0xffff_fffd;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct AuditQueryRow<'a> {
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
pub enum QueryError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}

impl fmt::Display for QueryError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::InvalidInput => "audit query fragment extent is not representable",
            Self::AllocationFailure => "audit query transport allocation failed",
            Self::NativeRefusal => "native audit query entry refused its typed request",
            Self::InvalidResponse => "native audit query entry violated its buffer contract",
        })
    }
}

impl std::error::Error for QueryError {}

type NativeEntry = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u32;

unsafe extern "C" {
    fn trnm_worker_audit_query_row_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_query_row_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_query_layout_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_query_layout_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

#[derive(Clone, Copy)]
enum Entry {
    Row,
    Layout,
}

impl Entry {
    fn functions(self) -> (NativeEntry, NativeEntry) {
        match self {
            Self::Row => (
                trnm_worker_audit_query_row_measure_hia_v1,
                trnm_worker_audit_query_row_hia_v1,
            ),
            Self::Layout => (
                trnm_worker_audit_query_layout_measure_hia_v1,
                trnm_worker_audit_query_layout_hia_v1,
            ),
        }
    }
}
fn text_fields<'a>(row: &AuditQueryRow<'a>) -> [Option<&'a str>; 11] {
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

fn numeric_fields(row: &AuditQueryRow<'_>) -> [Option<u64>; 6] {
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

fn row_header(
    row: &AuditQueryRow<'_>,
    fields: &[Option<&str>; 11],
) -> Result<([u8; HEADER_BYTES], usize), QueryError> {
    let mut bytes = [0; HEADER_BYTES];
    bytes[..4].copy_from_slice(b"WJL1");
    bytes[8..16].copy_from_slice(&row.task_id.to_le_bytes());
    let mut mask = 0u32;
    let mut frame_bytes = HEADER_BYTES;
    for (index, field) in fields.iter().enumerate() {
        let length = field.map_or(0, str::len);
        let encoded = u32::try_from(length).map_err(|_| QueryError::InvalidInput)?;
        frame_bytes = frame_bytes
            .checked_add(length)
            .ok_or(QueryError::InvalidInput)?;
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
        return Err(QueryError::InvalidInput);
    }
    Ok((bytes, frame_bytes))
}

fn filled(length: usize, byte: u8) -> Result<Vec<u8>, QueryError> {
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(length)
        .map_err(|_| QueryError::AllocationFailure)?;
    bytes.resize(length, byte);
    Ok(bytes)
}

struct Frame<'a> {
    input: Vec<u8>,
    header: [u8; HEADER_BYTES],
    header_bytes: usize,
    fields: [Option<&'a str>; 11],
    field_count: usize,
    frame_bytes: usize,
    entry: Entry,
}

impl<'a> Frame<'a> {
    fn build(
        header: [u8; HEADER_BYTES],
        header_bytes: usize,
        fields: [Option<&'a str>; 11],
        field_count: usize,
        frame_bytes: usize,
        entry: Entry,
    ) -> Result<Self, QueryError> {
        let allocation = frame_bytes
            .checked_add(GUARD_BYTES)
            .ok_or(QueryError::InvalidInput)?;
        let mut input = filled(allocation, INPUT_GUARD)?;
        input[..header_bytes].copy_from_slice(&header[..header_bytes]);
        let mut position = header_bytes;
        for field in &fields[..field_count] {
            let bytes = field.unwrap_or("").as_bytes();
            input[position..position + bytes.len()].copy_from_slice(bytes);
            position += bytes.len();
        }
        if position != frame_bytes {
            return Err(QueryError::InvalidInput);
        }
        Ok(Self {
            input,
            header,
            header_bytes,
            fields,
            field_count,
            frame_bytes,
            entry,
        })
    }

    fn row(row: &AuditQueryRow<'a>) -> Result<Self, QueryError> {
        let fields = text_fields(row);
        let (header, frame_bytes) = row_header(row, &fields)?;
        Self::build(header, HEADER_BYTES, fields, 11, frame_bytes, Entry::Row)
    }

    fn layout(kind: u8, arg0: u64, arg1: u64, value: Option<&'a str>) -> Result<Self, QueryError> {
        let mut header = [0; HEADER_BYTES];
        header[..4].copy_from_slice(b"WQF1");
        header[4] = kind;
        header[5] = u8::from(value.is_some());
        header[6..14].copy_from_slice(&arg0.to_le_bytes());
        header[14..22].copy_from_slice(&arg1.to_le_bytes());
        let frame_bytes = LAYOUT_HEADER_BYTES
            .checked_add(value.map_or(0, str::len))
            .ok_or(QueryError::InvalidInput)?;
        if frame_bytes > MAX_NATIVE_BYTES {
            return Err(QueryError::InvalidInput);
        }
        let mut fields = [None; 11];
        fields[0] = value;
        Self::build(
            header,
            LAYOUT_HEADER_BYTES,
            fields,
            1,
            frame_bytes,
            Entry::Layout,
        )
    }

    fn unchanged(&self) -> bool {
        if self.input[..self.header_bytes] != self.header[..self.header_bytes]
            || self.input[self.frame_bytes..] != [INPUT_GUARD; GUARD_BYTES]
        {
            return false;
        }
        let mut position = self.header_bytes;
        for field in &self.fields[..self.field_count] {
            let expected = field.unwrap_or("").as_bytes();
            if &self.input[position..position + expected.len()] != expected {
                return false;
            }
            position += expected.len();
        }
        position == self.frame_bytes
    }

    fn render(self) -> Result<Vec<u8>, QueryError> {
        let (measure, emit) = self.entry.functions();
        let mut measurement = [OUTPUT_FILL; UNUSED_BYTES + GUARD_BYTES];
        let mut scratch = [SCRATCH_FILL; UNUSED_BYTES + GUARD_BYTES];
        // SAFETY: these two source-bound native objects use the exact borrowed
        // six-argument ABI, have no imports and retain no pointer. Copied input,
        // output and scratch allocations are live and disjoint. The adjacent
        // guards are outside admitted spans. Original borrowed fields remain
        // separate so the complete input can be checked after each call.
        let measured = unsafe {
            measure(
                self.input.as_ptr(),
                self.frame_bytes,
                measurement.as_mut_ptr(),
                UNUSED_BYTES,
                scratch.as_mut_ptr(),
                UNUSED_BYTES,
            )
        };
        if !self.unchanged()
            || measurement != [OUTPUT_FILL; UNUSED_BYTES + GUARD_BYTES]
            || scratch != [SCRATCH_FILL; UNUSED_BYTES + GUARD_BYTES]
        {
            return Err(QueryError::InvalidResponse);
        }
        if matches!(measured, INVALID | CAPACITY) {
            return Err(QueryError::NativeRefusal);
        }
        let needed = measured as usize;
        if needed == 0 {
            return Err(QueryError::InvalidResponse);
        }
        let allocation = needed
            .checked_add(GUARD_BYTES)
            .ok_or(QueryError::InvalidResponse)?;
        let mut output = filled(allocation, OUTPUT_FILL)?;
        // SAFETY: reuse the unchanged measured frame. Output capacity is exactly
        // the measured fragment length; the suffix guard remains outside it.
        let emitted = unsafe {
            emit(
                self.input.as_ptr(),
                self.frame_bytes,
                output.as_mut_ptr(),
                needed,
                scratch.as_mut_ptr(),
                UNUSED_BYTES,
            )
        };
        if !self.unchanged()
            || output[needed..] != [OUTPUT_FILL; GUARD_BYTES]
            || scratch != [SCRATCH_FILL; UNUSED_BYTES + GUARD_BYTES]
        {
            return Err(QueryError::InvalidResponse);
        }
        if matches!(emitted, INVALID | CAPACITY) {
            return if output[..needed].iter().all(|&byte| byte == OUTPUT_FILL) {
                Err(QueryError::NativeRefusal)
            } else {
                Err(QueryError::InvalidResponse)
            };
        }
        if emitted != measured || std::str::from_utf8(&output[..needed]).is_err() {
            return Err(QueryError::InvalidResponse);
        }
        output.truncate(needed);
        Ok(output)
    }
}

fn full_count(value: usize) -> Result<u64, QueryError> {
    u64::try_from(value).map_err(|_| QueryError::InvalidInput)
}

fn aggregate_extent(current: usize, fragment: usize) -> Result<usize, QueryError> {
    current
        .checked_add(fragment)
        .ok_or(QueryError::InvalidInput)
}

fn append(output: &mut Vec<u8>, fragment: Vec<u8>) -> Result<(), QueryError> {
    aggregate_extent(output.len(), fragment.len())?;
    output
        .try_reserve(fragment.len())
        .map_err(|_| QueryError::AllocationFailure)?;
    output.extend_from_slice(&fragment);
    Ok(())
}

/// Render the complete From-constructed query result without its final println LF.
///
/// All eighteen borrowed row fields preserve their original generic domains.
/// Native rendering adds only proof_type=null, settlement_status=exact status,
/// timestamp_unix_ms=null. Custom decorators are outside this typed surface.
/// Ordinals may be duplicated, unsorted, or independent of the row count.
/// The optional top fingerprint is opaque text, including Some("").
///
/// Each native frame has its reserved-u32 representation boundary. The complete
/// String uses checked usize allocation with no aggregate u32 or fixture cap.
/// No layout byte, JSON field, numeric spelling or escape is produced by Rust.
pub fn encode_output(
    hit_indexes: &[u64],
    records: &[AuditQueryRow<'_>],
    provenance_fingerprint: Option<&str>,
) -> Result<String, QueryError> {
    let mut output = Vec::new();
    append(&mut output, Frame::layout(0, 0, 0, None)?.render()?)?;
    for (position, &ordinal) in hit_indexes.iter().enumerate() {
        append(
            &mut output,
            Frame::layout(1, full_count(position)?, ordinal, None)?.render()?,
        )?;
    }
    append(
        &mut output,
        Frame::layout(2, full_count(hit_indexes.len())?, 0, None)?.render()?,
    )?;
    for (position, row) in records.iter().enumerate() {
        append(
            &mut output,
            Frame::layout(3, full_count(position)?, 0, None)?.render()?,
        )?;
        append(&mut output, Frame::row(row)?.render()?)?;
    }
    append(
        &mut output,
        Frame::layout(4, full_count(records.len())?, 0, provenance_fingerprint)?.render()?,
    )?;
    String::from_utf8(output).map_err(|_| QueryError::InvalidResponse)
}

#[cfg(test)]
mod length_tests {
    use super::*;

    #[cfg(target_pointer_width = "64")]
    #[test]
    fn complete_query_extent_above_u32_is_not_a_native_fragment_limit() {
        assert_eq!(aggregate_extent(u32::MAX as usize, 4097), Ok(4_294_971_392));
        assert_eq!(
            aggregate_extent(4_294_971_392, 4_294_971_392),
            Ok(8_589_942_784)
        );
    }

    #[test]
    fn complete_query_usize_overflow_is_refused_before_allocation() {
        assert_eq!(
            aggregate_extent(usize::MAX, 1),
            Err(QueryError::InvalidInput)
        );
        assert_eq!(aggregate_extent(usize::MAX - 1, 1), Ok(usize::MAX));
    }
}
