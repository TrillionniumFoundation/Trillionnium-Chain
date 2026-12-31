//! Synchronous byte ABI for the exact bounded query input; no retained pointers.
#![deny(unsafe_op_in_unsafe_fn)]
use crate::pon_wire::Hash;

const HEADER: usize = 16;
const WIDTH: usize = 64;
const LIMIT: usize = 256;
const GUARD: usize = 16;
const MARK: u8 = 0xa5;
const CAPACITY: usize = HEADER + WIDTH * LIMIT;

unsafe extern "C" {
    fn trnm_confirmation_query_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[cfg(test)]
thread_local! {
    static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn decode(output: &[u8; 8]) -> Result<(), &'static str> {
    match u64::from_le_bytes(*output) {
        0 => Ok(()),
        1 => Err("CONFIRMATION_LIMIT"),
        2 => Err("DUPLICATE_QUERY"),
        code => panic!("confirmation query native result outside contract: {code}"),
    }
}

pub(super) fn validate(queries: &[(Hash, Hash)]) -> Result<(), &'static str> {
    let mut input = [MARK; CAPACITY + 2 * GUARD];
    let bounded = (1..=LIMIT).contains(&queries.len());
    let input_len = HEADER + if bounded { queries.len() * WIDTH } else { 0 };
    let frame = &mut input[GUARD..GUARD + input_len];
    frame[..HEADER].fill(0);
    frame[..4].copy_from_slice(b"CQB1");
    frame[8..16].copy_from_slice(
        &u64::try_from(queries.len())
            .expect("confirmation query native count width")
            .to_le_bytes(),
    );
    if bounded {
        for ((transaction, block), row) in
            queries.iter().zip(frame[HEADER..].chunks_exact_mut(WIDTH))
        {
            row[..32].copy_from_slice(transaction);
            row[32..].copy_from_slice(block);
        }
    }
    let original_input = input;
    let mut output = [MARK; 8 + 2 * GUARD];
    let mut scratch = [MARK; 19 + 2 * GUARD];
    #[cfg(test)]
    CALLS.with(|calls| calls.set(calls.get() + 1));
    // SAFETY: exact source-bound synchronous ABI, disjoint live bounded arrays.
    // The input contains copied hash bytes, never Rust tuple layout or owner state.
    let status = unsafe {
        trnm_confirmation_query_step_hia_v1(
            input[GUARD..].as_ptr(),
            input_len,
            output[GUARD..].as_mut_ptr(),
            8,
            scratch[GUARD..].as_mut_ptr(),
            19,
        )
    };
    assert_eq!(
        input, original_input,
        "confirmation query native input changed"
    );
    assert_eq!(
        scratch,
        [MARK; 19 + 2 * GUARD],
        "confirmation query scratch changed"
    );
    assert_eq!(
        output[..GUARD],
        [MARK; GUARD],
        "confirmation query output prefix"
    );
    assert_eq!(
        output[GUARD + 8..],
        [MARK; GUARD],
        "confirmation query output suffix"
    );
    assert_eq!(status, 0, "confirmation query native ABI failure");
    decode(
        output[GUARD..GUARD + 8]
            .try_into()
            .expect("exact result extent"),
    )
}

#[cfg(test)]
pub(super) fn calls() -> usize {
    CALLS.with(|calls| calls.get())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn malformed_native_results_never_select_the_reference() {
        for code in [3u64, 255, u32::MAX as u64, u64::MAX] {
            assert!(std::panic::catch_unwind(|| decode(&code.to_le_bytes())).is_err());
        }
    }
}
