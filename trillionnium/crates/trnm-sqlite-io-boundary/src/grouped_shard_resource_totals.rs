//! Five ordered checked additions for one already validated grouped child.
//! Rust retains child ownership, subject, funding and transactional decisions.

const INPUT_BYTES: usize = 80;
const OUTPUT_BYTES: usize = 40;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_node_grouped_shard_resource_totals_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ResourceTotals {
    pub monetary: u64,
    pub resources: [u64; 4],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResourceTotalsError {
    Monetary,
    Resource,
    NativeContract,
}

/// Monetary addition precedes resource 0, 1, 2 and 3. Refusal writes no result.
pub fn advance(
    previous: ResourceTotals,
    increment: ResourceTotals,
) -> Result<ResourceTotals, ResourceTotalsError> {
    let mut input = [SENTINEL; INPUT_BYTES + GUARD * 2];
    let wire = &mut input[GUARD..GUARD + INPUT_BYTES];
    wire[0..8].copy_from_slice(&previous.monetary.to_le_bytes());
    for (bytes, value) in wire[8..40].chunks_exact_mut(8).zip(previous.resources) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    wire[40..48].copy_from_slice(&increment.monetary.to_le_bytes());
    for (bytes, value) in wire[48..80].chunks_exact_mut(8).zip(increment.resources) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let original = input;
    let mut output = [SENTINEL; OUTPUT_BYTES + GUARD * 2 + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: these are disjoint live arrays with explicit valid spans. The
    // admitted profile pins the complete native object, export and ABI. The
    // export retains no pointer; scratch and the output tail remain unchanged.
    let status = unsafe {
        trnm_node_grouped_shard_resource_totals_hia_v1(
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
        return Err(ResourceTotalsError::NativeContract);
    }
    if status != 0 {
        if output[GUARD..GUARD + OUTPUT_BYTES]
            .iter()
            .any(|byte| *byte != SENTINEL)
        {
            return Err(ResourceTotalsError::NativeContract);
        }
        return Err(match status {
            1 => ResourceTotalsError::Monetary,
            2 => ResourceTotalsError::Resource,
            _ => ResourceTotalsError::NativeContract,
        });
    }
    let mut values = [0_u64; 5];
    for (value, bytes) in values
        .iter_mut()
        .zip(output[GUARD..GUARD + OUTPUT_BYTES].chunks_exact(8))
    {
        let mut lane = [0; 8];
        lane.copy_from_slice(bytes);
        *value = u64::from_le_bytes(lane);
    }
    let next = ResourceTotals {
        monetary: values[0],
        resources: [values[1], values[2], values[3], values[4]],
    };
    if next.monetary < previous.monetary
        || next.monetary < increment.monetary
        || next
            .resources
            .iter()
            .zip(previous.resources)
            .any(|(next, old)| *next < old)
        || next
            .resources
            .iter()
            .zip(increment.resources)
            .any(|(next, amount)| *next < amount)
    {
        return Err(ResourceTotalsError::NativeContract);
    }
    Ok(next)
}
