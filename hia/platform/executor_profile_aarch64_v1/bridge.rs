//! Safe borrowed-span bridge for the qualified Selfhost u32 ABI.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OverflowPolicy {
    Wrapping = 0,
    Checked = 1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Native(u32),
    MalformedOutput,
}

pub const OVERFLOW: u32 = 6;

extern "C" {
    fn trnm_executor_profile_aarch64_hia_v1(
        input: *const u8,
        input_bytes: usize,
        output: *mut u8,
        output_bytes: usize,
        scratch: *mut u8,
        scratch_bytes: usize,
    ) -> u32;
}

/// Execute with live disjoint Rust slices. No pointer escapes the call.
pub fn raw(input: &[u8], output: &mut [u8], scratch: &mut [u8]) -> u32 {
    // Slice borrowing supplies valid non-null, disjoint spans, including
    // zero-length slices. HIA validates every frame and extent before access.
    unsafe {
        trnm_executor_profile_aarch64_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    }
}

/// Return the selected native metric's exact integer, stage, or binary64 bits.
pub fn value(metric: u64, policy: OverflowPolicy, words: &[u64; 17]) -> Result<u64, Error> {
    let mut input = [0u8; 160];
    input[..8].copy_from_slice(b"EXPM0001");
    input[8..16].copy_from_slice(&metric.to_le_bytes());
    input[16..24].copy_from_slice(&(policy as u64).to_le_bytes());
    for (chunk, word) in input[24..].chunks_exact_mut(8).zip(words) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0xa7; 24];
    let mut scratch = [0xc4; 2048];
    let status = raw(&input, &mut output, &mut scratch);
    if status != 0 {
        return Err(Error::Native(status));
    }
    if &output[..8] != b"EXPMOUT1" || output[8..16] != metric.to_le_bytes() {
        return Err(Error::MalformedOutput);
    }
    Ok(u64::from_le_bytes(
        output[16..24].try_into().expect("fixed result word"),
    ))
}
