//! Selected HIA arithmetic for the ordinary grouped-shard storage allowance.
//! This computes a proposed allowance only. The original Node owns its commit.

const INPUT_BYTES: usize = 72;
const OUTPUT_BYTES: usize = 32;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_node_grouped_shard_reservation_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Usage {
    pub attempts: u32,
    pub input_bytes: u64,
    pub reconstruction_bytes: u64,
    pub cache_bytes: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Limits {
    pub attempts: u32,
    pub input_bytes: u64,
    pub reconstruction_bytes: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ReservationInput {
    pub chunks: u64,
    pub wire_bytes: u64,
    pub source_bytes: u64,
    pub used: Usage,
    pub limits: Limits,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ReservationError {
    Size,
    Reservation,
    NativeContract,
}

/// Execute the source-qualified HIA function with private, disjoint buffers.
/// No budget or external owner is mutated, including on native refusal.
pub fn reserve(request: ReservationInput) -> Result<Usage, ReservationError> {
    let mut input = [SENTINEL; INPUT_BYTES + GUARD * 2];
    let wire = &mut input[GUARD..GUARD + INPUT_BYTES];
    wire[0..8].copy_from_slice(&request.chunks.to_le_bytes());
    wire[8..16].copy_from_slice(&request.wire_bytes.to_le_bytes());
    wire[16..24].copy_from_slice(&request.source_bytes.to_le_bytes());
    wire[24..28].copy_from_slice(&request.used.attempts.to_le_bytes());
    wire[28..32].copy_from_slice(&request.limits.attempts.to_le_bytes());
    wire[32..40].copy_from_slice(&request.used.input_bytes.to_le_bytes());
    wire[40..48].copy_from_slice(&request.limits.input_bytes.to_le_bytes());
    wire[48..56].copy_from_slice(&request.used.reconstruction_bytes.to_le_bytes());
    wire[56..64].copy_from_slice(&request.limits.reconstruction_bytes.to_le_bytes());
    wire[64..72].copy_from_slice(&request.used.cache_bytes.to_le_bytes());
    let original = input;
    let mut output = [SENTINEL; OUTPUT_BYTES + GUARD * 2 + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: the three spans are disjoint live arrays with checked extents.
    // Both fixed profiles expose this exact synchronous symbol and retain no
    // pointers. The x86 selfhost object has no runtime imports; the AArch64
    // direct object permits only the verified C runtime abort trap. The build
    // checks complete source, archive, target and ABI identities. The entire
    // packed 64-bit status is matched below; high ABI bits are not discarded.
    let status = unsafe {
        trnm_node_grouped_shard_reservation_hia_v1(
            input.as_ptr().add(GUARD),
            INPUT_BYTES,
            output.as_mut_ptr().add(GUARD),
            OUTPUT_BYTES + TAIL,
            scratch.as_mut_ptr().add(GUARD),
            TAIL,
        )
    };
    if input != original
        || output[..GUARD].iter().any(|byte| *byte != SENTINEL)
        || output[GUARD + OUTPUT_BYTES..]
            .iter()
            .any(|byte| *byte != SENTINEL)
        || scratch.iter().any(|byte| *byte != SCRATCH)
    {
        return Err(ReservationError::NativeContract);
    }
    if status != 0 {
        if output[GUARD..GUARD + OUTPUT_BYTES]
            .iter()
            .any(|byte| *byte != SENTINEL)
        {
            return Err(ReservationError::NativeContract);
        }
        return Err(match status {
            1 => ReservationError::Size,
            2 => ReservationError::Reservation,
            _ => ReservationError::NativeContract,
        });
    }
    let mut words = [0_u64; 4];
    for (value, chunk) in words
        .iter_mut()
        .zip(output[GUARD..GUARD + OUTPUT_BYTES].chunks_exact(8))
    {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(chunk);
        *value = u64::from_le_bytes(bytes);
    }
    let attempts = u32::try_from(words[0]).map_err(|_| ReservationError::NativeContract)?;
    if attempts < request.used.attempts
        || attempts > request.limits.attempts
        || words[1] < request.used.input_bytes
        || words[1] > request.limits.input_bytes
        || words[2] < request.used.reconstruction_bytes
        || words[2] > request.limits.reconstruction_bytes
        || words[3] != request.used.cache_bytes
    {
        return Err(ReservationError::NativeContract);
    }
    Ok(Usage {
        attempts,
        input_bytes: words[1],
        reconstruction_bytes: words[2],
        cache_bytes: words[3],
    })
}
