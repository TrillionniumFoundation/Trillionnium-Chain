//! Safe borrowed-buffer boundary for the source-bound HIA ingress mutation.
//! The linked HIA entry owns validation, state transitions and output bytes.

const WORK_BYTES: usize = 256;
const CANARY: u8 = 0xa7;

#[derive(Debug, PartialEq, Eq)]
pub enum UpdateError {
    InvalidResponse,
    State(String),
}

unsafe extern "C" {
    fn trnm_worker_ingress_flush_update_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

fn word(raw: &[u8], at: usize) -> Result<u64, UpdateError> {
    let bytes = raw.get(at..at + 8).ok_or(UpdateError::InvalidResponse)?;
    Ok(u64::from_le_bytes(
        bytes.try_into().map_err(|_| UpdateError::InvalidResponse)?,
    ))
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Metadata {
    kind: u64,
    records: u64,
    matching: u64,
    required: usize,
    index: u64,
    source: u64,
    target: u64,
}

impl Metadata {
    fn read(raw: &[u8], records: u64, target: u64) -> Result<Self, UpdateError> {
        if raw.len() != WORK_BYTES + 17
            || raw.get(..8) != Some(b"WJIGFR01".as_slice())
            || raw[WORK_BYTES..] != [CANARY; 17]
        {
            return Err(UpdateError::InvalidResponse);
        }
        let result = Self {
            kind: word(raw, 8)?,
            records: word(raw, 16)?,
            matching: word(raw, 24)?,
            required: usize::try_from(word(raw, 32)?).map_err(|_| UpdateError::InvalidResponse)?,
            index: word(raw, 40)?,
            source: word(raw, 48)?,
            target: word(raw, 56)?,
        };
        if result.records != records
            || records > 100_000
            || result.matching > records
            || result.target != target
            || !matches!(target, 3 | 4 | 6)
        {
            return Err(UpdateError::InvalidResponse);
        }
        let valid = match result.kind {
            0 => {
                result.matching > 0
                    && result.required >= 16
                    && result.index == u64::MAX
                    && result.source == 255
            }
            1 => {
                result.matching == 0
                    && result.required == 0
                    && result.index == u64::MAX
                    && result.source == 255
            }
            2 => {
                result.matching > 0
                    && result.required >= 64
                    && result.index < records
                    && result.source == 255
            }
            3 => {
                result.matching > 0
                    && result.required >= 64
                    && result.index < records
                    && result.source < 7
            }
            _ => false,
        };
        if !valid {
            return Err(UpdateError::InvalidResponse);
        }
        Ok(result)
    }
}

fn invoke(
    input: &[u8],
    output: &mut [u8],
    scratch: &mut [u8; WORK_BYTES + 17],
) -> Result<u64, UpdateError> {
    // SAFETY: this uniquely named symbol is statically linked from the exact
    // source-bound, import-free Selfhost object. All three allocations are
    // live and disjoint for this synchronous call. The HIA entry validates
    // every extent and retains no address. The full u64 ABI return is checked,
    // including its otherwise-unused upper bits.
    let result = unsafe {
        trnm_worker_ingress_flush_update_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if result > u32::MAX as u64 || scratch[WORK_BYTES..] != [CANARY; 17] {
        return Err(UpdateError::InvalidResponse);
    }
    Ok(result)
}

fn state_display(raw: &[u8], meta: Metadata) -> Result<String, UpdateError> {
    if raw.len() != meta.required || raw.get(..8) != Some(b"RQSR0001".as_slice()) {
        return Err(UpdateError::InvalidResponse);
    }
    let (kind, source, target, code) = match meta.kind {
        2 => (1, 255, 255, b"RequestStateUnknown".as_slice()),
        3 => (
            2,
            meta.source,
            meta.target,
            b"RequestStateInvalidTransition".as_slice(),
        ),
        _ => return Err(UpdateError::InvalidResponse),
    };
    if word(raw, 8)? != kind || word(raw, 16)? != source || word(raw, 24)? != target {
        return Err(UpdateError::InvalidResponse);
    }
    let flags = word(raw, 32)?;
    if flags > 7 || (kind == 1 && flags != 0) || (kind == 2 && flags & 2 != 0) {
        return Err(UpdateError::InvalidResponse);
    }
    let sizes = [word(raw, 40)?, word(raw, 48)?, word(raw, 56)?];
    let mut cursor = 64_usize;
    let mut spans = Vec::with_capacity(3);
    for size in sizes {
        let length = usize::try_from(size).map_err(|_| UpdateError::InvalidResponse)?;
        let end = cursor
            .checked_add(length)
            .ok_or(UpdateError::InvalidResponse)?;
        let bytes = raw.get(cursor..end).ok_or(UpdateError::InvalidResponse)?;
        std::str::from_utf8(bytes).map_err(|_| UpdateError::InvalidResponse)?;
        spans.push(bytes);
        cursor = end;
    }
    if cursor != raw.len() || spans[2] != code {
        return Err(UpdateError::InvalidResponse);
    }
    Ok(std::str::from_utf8(spans[0])
        .map_err(|_| UpdateError::InvalidResponse)?
        .to_owned())
}

/// Execute the native measure pass, then the native publication pass. None
/// means no matching task. No Rust transition or retry is available here.
pub fn update(
    input: &[u8],
    expected_records: u64,
    expected_target: u64,
) -> Result<Option<Vec<u8>>, UpdateError> {
    let mut scratch = [CANARY; WORK_BYTES + 17];
    let status = invoke(input, &mut [], &mut scratch)?;
    if !matches!(status, 1 | 102) {
        return Err(UpdateError::InvalidResponse);
    }
    let measured = Metadata::read(&scratch, expected_records, expected_target)?;
    if status == 1 {
        return if measured.kind == 1 {
            Ok(None)
        } else {
            Err(UpdateError::InvalidResponse)
        };
    }
    if measured.kind == 1 || measured.required == 0 {
        return Err(UpdateError::InvalidResponse);
    }
    let capacity = measured
        .required
        .checked_add(17)
        .filter(|value| *value <= isize::MAX as usize)
        .ok_or(UpdateError::InvalidResponse)?;
    let mut output = vec![CANARY; capacity];
    scratch.fill(CANARY);
    let published = invoke(input, &mut output, &mut scratch)?;
    let observed = Metadata::read(&scratch, expected_records, expected_target)?;
    if observed != measured
        || published != measured.kind
        || output[measured.required..] != [CANARY; 17]
    {
        return Err(UpdateError::InvalidResponse);
    }
    output.truncate(measured.required);
    if published == 0 {
        if output.get(..8) != Some(b"WJINGE01".as_slice()) || word(&output, 8)? != expected_records
        {
            return Err(UpdateError::InvalidResponse);
        }
        Ok(Some(output))
    } else {
        Err(UpdateError::State(state_display(&output, measured)?))
    }
}
