//! Explicit selected growth-decision owner. Preserve exact original ledger and receipt code.
include!("ledger.rs");

const _: fn(&mut Ledger, usize, u64) -> Code<()> = Ledger::reserve_growth;

const INPUT_BYTES: usize = 64;
const OUTPUT_BYTES: usize = 56;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_sqlite_reserve_growth_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct GrowthPlan {
    operations: u64,
    denied: u64,
    action: u64,
    water: u64,
    event: u64,
    request: u64,
    status: u64,
}

fn native_plan(words: [u64; 8]) -> Code<GrowthPlan> {
    let mut input = [SENTINEL; INPUT_BYTES + GUARD * 2];
    for (chunk, value) in input[GUARD..GUARD + INPUT_BYTES]
        .chunks_exact_mut(8)
        .zip(words)
    {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let original = input;
    let mut output = [SENTINEL; OUTPUT_BYTES + GUARD * 2 + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: all live spans are disjoint and have exact checked extents.
    // The source-qualified HIA object retains no pointers or imports.
    let result = unsafe {
        trnm_sqlite_reserve_growth_hia_v1(
            input.as_ptr().add(GUARD),
            INPUT_BYTES,
            output.as_mut_ptr().add(GUARD),
            OUTPUT_BYTES + TAIL,
            scratch.as_mut_ptr().add(GUARD),
            TAIL,
        )
    };
    if result != 0
        || input != original
        || output[..GUARD].iter().any(|value| *value != SENTINEL)
        || output[GUARD + OUTPUT_BYTES..]
            .iter()
            .any(|value| *value != SENTINEL)
        || scratch.iter().any(|value| *value != SCRATCH)
    {
        return Err(ffi::SQLITE_IOERR);
    }
    let mut values = [0_u64; 7];
    for (value, chunk) in values
        .iter_mut()
        .zip(output[GUARD..GUARD + OUTPUT_BYTES].chunks_exact(8))
    {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(chunk);
        *value = u64::from_le_bytes(bytes);
    }
    let plan = GrowthPlan {
        operations: values[0],
        denied: values[1],
        action: values[2],
        water: values[3],
        event: values[4],
        request: values[5],
        status: values[6],
    };
    // ABI shape only: HIA owns the precedence, arithmetic and event decision.
    let legal = match (plan.action, plan.status, plan.event) {
        (0 | 3, 10, 0) | (1 | 2, 13, 0) | (4, 0, 0) | (5, 0, 0 | 1) => plan.request == 0,
        (5, 0, 3) => true,
        _ => false,
    };
    if !legal || (plan.action != 5 && plan.water != words[7]) {
        return Err(ffi::SQLITE_IOERR);
    }
    Ok(plan)
}

impl Ledger {
    pub(crate) fn reserve_growth_native(&mut self, slot: usize, endpoint: u64) -> Code<()> {
        // Observing a potentially absent/out-of-range slot is side-effect free.
        // The original indexing panic is executed only if the admitted plan
        // reaches that operation, after earlier admission/extent refusals.
        let (slot_tag, water) = match self.slots.get(slot) {
            Some(Some(object)) => (1, object.receipt.high_water_bytes),
            Some(None) => (0, 0),
            None => (2, 0),
        };
        let plan = native_plan([
            u64::from(self.policy == GrowthPolicy::Reserve64KiBV2),
            u64::from(self.failed.is_some()),
            self.lifecycle.len() as u64,
            self.operations,
            self.denied,
            endpoint,
            slot_tag,
            water,
        ])?;
        self.operations = plan.operations;
        match plan.action {
            0 | 3 => {
                if self.denied != plan.denied {
                    return Err(ffi::SQLITE_IOERR);
                }
                Err(ffi::SQLITE_IOERR)
            }
            1 | 2 => {
                let why = if plan.action == 1 {
                    "bounded lifecycle evidence capacity"
                } else {
                    "pre-growth inode length cap"
                };
                let error: Code<()> = self.fail(why, ffi::SQLITE_FULL);
                if self.denied != plan.denied {
                    return Err(ffi::SQLITE_IOERR);
                }
                error
            }
            4 => {
                // Preserve original index-out-of-bounds panic (not IOERR).
                let _ = &self.slots[slot];
                unreachable!("native plan returned invalid slot for an in-range index");
            }
            5 => {
                if self.denied != plan.denied {
                    return Err(ffi::SQLITE_IOERR);
                }
                let Some(object) = self.slots[slot].as_mut() else {
                    return Err(ffi::SQLITE_IOERR);
                };
                object.receipt.high_water_bytes = plan.water;
                self.peak();
                if plan.event != 0 {
                    // Keep the genuine original serialization, event extent,
                    // capacity, next sequence overflow and error semantics.
                    let requested_endpoint = (plan.event == 3).then_some(plan.request);
                    self.record_with_request(slot, "reserve-growth", false, requested_endpoint)?;
                }
                Ok(())
            }
            _ => Err(ffi::SQLITE_IOERR),
        }
    }
}

#[cfg(test)]
#[path = "ledger_selected_tests.rs"]
mod selected_growth_tests;
