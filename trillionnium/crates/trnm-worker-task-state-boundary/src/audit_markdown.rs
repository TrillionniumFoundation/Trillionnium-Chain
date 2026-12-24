//! Typed transport for the existing native audit Markdown fragments.
//!
//! Every appended output byte comes from HIA. Text packets may split UTF-8
//! code points; only the complete report is converted back to a Rust String.

pub const CELL_PAYLOAD_BYTES: usize = 524_288;
const GUARD_BYTES: usize = 16;
const FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;
const HEADER_CAPACITY: usize = 446;
const REPUTATION_CAPACITY: usize = 62;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidAuditMarkdown;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TableToken {
    Header,
    RowStart,
    Separator,
    RowEnd,
    TaskId(u64),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ReputationFields {
    pub delta: Option<i32>,
    pub tier: Option<u8>,
    pub weight_bps: Option<u16>,
    pub score_bps: Option<i32>,
    pub rank_ordinal: Option<u8>,
    pub gap_bps_from_best: Option<i32>,
}

type Entry = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u32;

unsafe extern "C" {
    fn trnm_worker_audit_table_tokens_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_audit_cell_fragment_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_audit_reputation_fragment_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn invoke(
    entry: Entry,
    input: &[u8],
    output: &mut [u8],
    capacity: usize,
) -> Result<usize, InvalidAuditMarkdown> {
    if capacity.checked_add(GUARD_BYTES) != Some(output.len()) {
        return Err(InvalidAuditMarkdown);
    }
    let mut scratch = [SCRATCH_FILL; 17];
    // SAFETY: each entry is the exact source-bound, import-free Selfhost object
    // with this six-argument borrowed-buffer ABI. The input, output and scratch
    // are distinct live allocations for this synchronous call; no pointer is
    // retained. The native output extent excludes the guard, so even the largest
    // cell packet has at most a one-MiB output. A zero-byte extent is valid for
    // a present empty cell and still points into the live guard allocation.
    let status = unsafe {
        entry(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            capacity,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    let written = status as usize;
    // The two refusal sentinels are larger than every admitted capacity. Zero
    // is a successful prefix length, including for Some("").
    if written > capacity
        || output[written..].iter().any(|&byte| byte != FILL)
        || scratch != [SCRATCH_FILL; 17]
    {
        return Err(InvalidAuditMarkdown);
    }
    Ok(written)
}

pub fn table_token(token: TableToken) -> Result<Vec<u8>, InvalidAuditMarkdown> {
    let mut input = [0u8; 9];
    let (tag, input_len, capacity) = match token {
        TableToken::Header => (0, 1, HEADER_CAPACITY),
        TableToken::RowStart => (1, 1, 2),
        TableToken::Separator => (2, 1, 3),
        TableToken::RowEnd => (3, 1, 3),
        TableToken::TaskId(value) => {
            input[1..].copy_from_slice(&value.to_le_bytes());
            (4, 9, 20)
        }
    };
    input[0] = tag;
    let expected_input = input;
    let mut output = [FILL; HEADER_CAPACITY + GUARD_BYTES];
    let written = invoke(
        trnm_worker_audit_table_tokens_hia_v1,
        &input[..input_len],
        &mut output[..capacity + GUARD_BYTES],
        capacity,
    )?;
    if input != expected_input {
        return Err(InvalidAuditMarkdown);
    }
    Ok(output[..written].to_vec())
}

/// Append all fragments of one optional cell without imposing a whole-cell cap.
pub fn append_cell(
    destination: &mut Vec<u8>,
    value: Option<&str>,
) -> Result<(), InvalidAuditMarkdown> {
    let present = value.is_some();
    let raw = value.unwrap_or("").as_bytes();
    let mut input = Vec::with_capacity(raw.len().min(CELL_PAYLOAD_BYTES) + 1);
    let mut output = Vec::new();
    let mut position = 0;
    loop {
        let length = (raw.len() - position).min(CELL_PAYLOAD_BYTES);
        let piece = &raw[position..position + length];
        let tag = if !present {
            0
        } else if position == 0 {
            1
        } else {
            2
        };
        input.clear();
        input.push(tag);
        input.extend_from_slice(piece);
        let capacity = if present { length * 2 } else { 1 };
        output.resize(capacity + GUARD_BYTES, FILL);
        output.fill(FILL);
        let written = invoke(
            trnm_worker_audit_cell_fragment_hia_v1,
            &input,
            &mut output,
            capacity,
        )?;
        if input[0] != tag || &input[1..] != piece {
            return Err(InvalidAuditMarkdown);
        }
        destination.extend_from_slice(&output[..written]);
        position += length;
        if position == raw.len() {
            break;
        }
    }
    Ok(())
}

pub fn reputation_tail(fields: ReputationFields) -> Result<Vec<u8>, InvalidAuditMarkdown> {
    let mut input = [0u8; 21];
    input[..4].copy_from_slice(b"WAR2");
    for (index, present) in [
        fields.delta.is_some(),
        fields.tier.is_some(),
        fields.weight_bps.is_some(),
        fields.score_bps.is_some(),
        fields.rank_ordinal.is_some(),
        fields.gap_bps_from_best.is_some(),
    ]
    .into_iter()
    .enumerate()
    {
        input[4] |= u8::from(present) << index;
    }
    input[5..9].copy_from_slice(&fields.delta.unwrap_or(0).to_le_bytes());
    input[9] = fields.tier.unwrap_or(0);
    input[10..12].copy_from_slice(&fields.weight_bps.unwrap_or(0).to_le_bytes());
    input[12..16].copy_from_slice(&fields.score_bps.unwrap_or(0).to_le_bytes());
    input[16] = fields.rank_ordinal.unwrap_or(0);
    input[17..21].copy_from_slice(&fields.gap_bps_from_best.unwrap_or(0).to_le_bytes());
    let expected_input = input;
    let mut output = [FILL; REPUTATION_CAPACITY + GUARD_BYTES];
    let written = invoke(
        trnm_worker_audit_reputation_fragment_hia_v1,
        &input,
        &mut output,
        REPUTATION_CAPACITY,
    )?;
    if input != expected_input {
        return Err(InvalidAuditMarkdown);
    }
    Ok(output[..written].to_vec())
}
