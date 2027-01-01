//! Checked byte-total arithmetic for one original grouped-shard chunk.
//! Node retains traversal order and owns every externally visible mutation.

const INPUT_BYTES: usize = 72;
const OUTPUT_BYTES: usize = 16;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_node_grouped_shard_byte_totals_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ByteTotals {
    pub source: u64,
    pub wire: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ChunkBytes {
    pub source: u32,
    pub wire: [u64; 6],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ByteTotalsError {
    Size,
    NativeContract,
}

/// Execute all seven checked additions in HIA. Refusal publishes no totals.
pub fn advance(previous: ByteTotals, chunk: ChunkBytes) -> Result<ByteTotals, ByteTotalsError> {
    let mut input = [SENTINEL; INPUT_BYTES + GUARD * 2];
    let wire = &mut input[GUARD..GUARD + INPUT_BYTES];
    wire[0..8].copy_from_slice(&previous.source.to_le_bytes());
    wire[8..16].copy_from_slice(&previous.wire.to_le_bytes());
    wire[16..20].copy_from_slice(&chunk.source.to_le_bytes());
    wire[20..24].fill(0);
    for (bytes, value) in wire[24..].chunks_exact_mut(8).zip(chunk.wire) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let original = input;
    let mut output = [SENTINEL; OUTPUT_BYTES + GUARD * 2 + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: all three spans are disjoint live arrays with exact bounds.
    // Each selected profile pins its complete borrowed-function object and ABI.
    // x86-64 E3 permits no imports; AArch64 direct permits only abort and pins
    // the nonzero entry extent. Neither profile retains these pointers.
    let status = unsafe {
        trnm_node_grouped_shard_byte_totals_hia_v1(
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
        return Err(ByteTotalsError::NativeContract);
    }
    if status != 0 {
        if output[GUARD..GUARD + OUTPUT_BYTES]
            .iter()
            .any(|byte| *byte != SENTINEL)
        {
            return Err(ByteTotalsError::NativeContract);
        }
        return Err(match status {
            1 => ByteTotalsError::Size,
            _ => ByteTotalsError::NativeContract,
        });
    }
    let mut source = [0; 8];
    let mut wire = [0; 8];
    source.copy_from_slice(&output[GUARD..GUARD + 8]);
    wire.copy_from_slice(&output[GUARD + 8..GUARD + OUTPUT_BYTES]);
    let next = ByteTotals {
        source: u64::from_le_bytes(source),
        wire: u64::from_le_bytes(wire),
    };
    if next.source < previous.source || next.wire < previous.wire {
        return Err(ByteTotalsError::NativeContract);
    }
    Ok(next)
}
