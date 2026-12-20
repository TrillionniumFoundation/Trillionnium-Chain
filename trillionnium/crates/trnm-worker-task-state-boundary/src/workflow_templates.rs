//! Complete display templates from the selected import-free Selfhost entry.
//!
//! This module owns only checked framing and buffers. All template literals,
//! quoting and decimal formatting are emitted by HIA. Display bytes are never
//! executed here. A rejected or malformed native result never selects Rust.

const HEADER: usize = 48;
const GUARD: usize = 17;
const FILL: u8 = 0xa5;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TemplateError {
    CapacityOverflow,
    AllocationFailed,
    NativeRefusal(u32),
    InvalidResponse,
}

unsafe extern "C" {
    fn trnm_worker_workflow_templates_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn filled(size: usize, byte: u8) -> Result<Vec<u8>, TemplateError> {
    if size > isize::MAX as usize {
        return Err(TemplateError::CapacityOverflow);
    }
    let mut result = Vec::new();
    result
        .try_reserve_exact(size)
        .map_err(|_| TemplateError::AllocationFailed)?;
    result.resize(size, byte);
    Ok(result)
}

fn render(
    kind: u64,
    task_id: u64,
    nonce: u64,
    first: &str,
    second: &str,
) -> Result<String, TemplateError> {
    let first_len = u64::try_from(first.len()).map_err(|_| TemplateError::CapacityOverflow)?;
    let second_len = u64::try_from(second.len()).map_err(|_| TemplateError::CapacityOverflow)?;
    let payload = first
        .len()
        .checked_add(second.len())
        .ok_or(TemplateError::CapacityOverflow)?;
    let input_size = payload
        .checked_add(HEADER)
        .ok_or(TemplateError::CapacityOverflow)?;
    // Each input byte expands to at most four display bytes. The constant
    // covers both u64 decimals, all fixed words/spaces, two quote pairs and
    // the eight-byte output length. This is a capacity bound, not formatting.
    let capacity = payload
        .checked_mul(4)
        .and_then(|size| size.checked_add(96))
        .ok_or(TemplateError::CapacityOverflow)?;
    let allocation = capacity
        .checked_add(GUARD)
        .ok_or(TemplateError::CapacityOverflow)?;
    let mut header = [0u8; HEADER];
    header[..8].copy_from_slice(b"WFTMPL01");
    for (slot, word) in header[8..]
        .chunks_exact_mut(8)
        .zip([kind, task_id, nonce, first_len, second_len])
    {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut input = filled(input_size, 0)?;
    input[..HEADER].copy_from_slice(&header);
    input[HEADER..HEADER + first.len()].copy_from_slice(first.as_bytes());
    input[HEADER + first.len()..].copy_from_slice(second.as_bytes());
    let mut output = filled(allocation, FILL)?;
    let mut scratch = [0x9cu8; GUARD];
    // SAFETY: the build binds the unique import-free Selfhost symbol to its
    // six-argument, u32-result borrowed-buffer ABI. The three live buffers are
    // disjoint; the output extent excludes the outer guard. The synchronous
    // native function retains no pointer and owns no process/filesystem state.
    let status = unsafe {
        trnm_worker_workflow_templates_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            capacity,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if input[..HEADER] != header
        || input[HEADER..HEADER + first.len()] != *first.as_bytes()
        || input[HEADER + first.len()..] != *second.as_bytes()
        || scratch != [0x9c; GUARD]
        || output[capacity..] != [FILL; GUARD]
    {
        return Err(TemplateError::InvalidResponse);
    }
    if status != 0 {
        return if matches!(status, 100 | 102 | 103) && output.iter().all(|&byte| byte == FILL) {
            Err(TemplateError::NativeRefusal(status))
        } else {
            Err(TemplateError::InvalidResponse)
        };
    }
    let mut word = [0u8; 8];
    word.copy_from_slice(&output[..8]);
    let written =
        usize::try_from(u64::from_le_bytes(word)).map_err(|_| TemplateError::InvalidResponse)?;
    if written > capacity - 8 || output[8 + written..].iter().any(|&byte| byte != FILL) {
        return Err(TemplateError::InvalidResponse);
    }
    output.copy_within(8..8 + written, 0);
    output.truncate(written);
    String::from_utf8(output).map_err(|_| TemplateError::InvalidResponse)
}

pub fn commit(
    task_id: u64,
    worker: &str,
    commit_hash: &str,
    nonce: u64,
) -> Result<String, TemplateError> {
    render(1, task_id, nonce, worker, commit_hash)
}

pub fn reveal(task_id: u64, result_hash: &str, salt_hex: &str) -> Result<String, TemplateError> {
    render(2, task_id, 0, result_hash, salt_hex)
}
