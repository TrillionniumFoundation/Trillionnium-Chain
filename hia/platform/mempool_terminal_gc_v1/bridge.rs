//! Typed owner of the immutable GC observation and borrowed native byte spans.
//! This adapter serializes observations; all eviction choices run in HIA.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NonceObservation {
    Value(u64),
    StateNonceError,
}

#[derive(Debug, Clone, Copy)]
pub struct Row {
    pub raw_bytes: u64,
    pub expiry: u64,
    pub nonce: u64,
    pub state_nonce: NonceObservation,
}

#[derive(Debug, Clone, Copy)]
pub struct Group<'a> {
    pub state: u64,
    pub rows: &'a [Row],
}

#[derive(Debug)]
pub struct Request<'a> {
    pub height: u64,
    pub new_records: u64,
    pub new_bytes: u64,
    pub max_records: u64,
    pub max_bytes: u64,
    pub groups: &'a [Group<'a>],
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Decision {
    pub kept_records: u64,
    pub kept_bytes: u64,
    pub eviction_indices: Vec<usize>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    InvalidFrame,
    InsufficientOutput,
    StateNonce,
    RecordLimit,
    ByteLimit,
    NativeAbi(u32),
    NativeProtocol,
}

extern "C" {
    #[cfg(not(trnm_tgc_direct_test_abi))]
    fn trnm_mempool_terminal_gc_hia_v1(
        input: *const u8,
        input_len: u64,
        output: *mut u8,
        output_len: u64,
        scratch: *mut u8,
        scratch_len: u64,
    ) -> u32;
    #[cfg(trnm_tgc_direct_test_abi)]
    fn trnm_mempool_terminal_gc_hia_v1(
        input: *const u8,
        input_len: u64,
        output: *mut u8,
        output_len: u64,
        scratch: *mut u8,
        scratch_len: u64,
    ) -> u64;
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().expect("bounded native word"))
}

pub fn decide(request: &Request<'_>) -> Result<Decision, Error> {
    if request.groups.len() > 256 {
        return Err(Error::InvalidFrame);
    }
    let mut frame = Vec::with_capacity(14408);
    for value in [
        826492756,
        request.height,
        request.new_records,
        request.new_bytes,
        request.max_records,
        request.max_bytes,
        request.groups.len() as u64,
        0,
        0,
    ] {
        frame.extend_from_slice(&value.to_le_bytes());
    }
    let mut records = 0usize;
    let mut bytes = 0u64;
    for group in request.groups {
        if group.rows.is_empty() || group.rows.len() > 16 || group.rows.len() > 256 - records {
            return Err(Error::InvalidFrame);
        }
        frame.extend_from_slice(&group.state.to_le_bytes());
        frame.extend_from_slice(&(group.rows.len() as u64).to_le_bytes());
        for row in group.rows {
            if !(1..=2048).contains(&row.raw_bytes) {
                return Err(Error::InvalidFrame);
            }
            let (observed, error) = match row.state_nonce {
                NonceObservation::Value(value) => (value, 0u64),
                NonceObservation::StateNonceError => (0, 1),
            };
            for value in [row.raw_bytes, row.expiry, row.nonce, observed, error] {
                frame.extend_from_slice(&value.to_le_bytes());
            }
            bytes += row.raw_bytes;
        }
        records += group.rows.len();
    }
    frame[56..64].copy_from_slice(&(records as u64).to_le_bytes());
    frame[64..72].copy_from_slice(&bytes.to_le_bytes());
    let before = frame.clone();
    let mut output = [0xa5u8; 2072];
    let mut scratch = [0x5au8];
    // Three separate owned allocations give the native entry valid disjoint
    // spans. Input stays immutable; no reference into output escapes this call.
    let result = unsafe {
        u64::from(trnm_mempool_terminal_gc_hia_v1(
            frame.as_mut_ptr().cast_const(),
            frame.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            scratch.as_mut_ptr(),
            1,
        ))
    };
    if frame != before || scratch != [0x5a] {
        return Err(Error::NativeProtocol);
    }
    if result != 0 && output.iter().any(|byte| *byte != 0xa5) {
        return Err(Error::NativeProtocol);
    }
    if result >> 32 != 0 {
        return Err(Error::NativeAbi((result >> 32) as u32));
    }
    match result as u32 {
        0 => (),
        2 => return Err(Error::StateNonce),
        3 => return Err(Error::RecordLimit),
        4 => return Err(Error::ByteLimit),
        u32::MAX => return Err(Error::InvalidFrame),
        value if value == u32::MAX - 1 => return Err(Error::InsufficientOutput),
        _ => return Err(Error::NativeProtocol),
    }
    let count = word(&output, 0) as usize;
    if count > request.groups.len() || output[24 + 8 * count..].iter().any(|byte| *byte != 0xa5) {
        return Err(Error::NativeProtocol);
    }
    let kept_records = word(&output, 8);
    let kept_bytes = word(&output, 16);
    if kept_records > records as u64 || kept_bytes > bytes {
        return Err(Error::NativeProtocol);
    }
    let mut indices = Vec::with_capacity(count);
    for k in 0..count {
        let raw = word(&output, 24 + 8 * k);
        if raw >= request.groups.len() as u64 {
            return Err(Error::NativeProtocol);
        }
        let index = raw as usize;
        if indices.last().is_some_and(|previous| *previous >= index) {
            return Err(Error::NativeProtocol);
        }
        indices.push(index);
    }
    Ok(Decision {
        kept_records,
        kept_bytes,
        eviction_indices: indices,
    })
}

/// Assign only after a complete successful native decision.
pub fn decide_into(request: &Request<'_>, destination: &mut Decision) -> Result<(), Error> {
    let prepared = decide(request)?;
    *destination = prepared;
    Ok(())
}
