//! Checked synchronous transport for the selected GNU/Linux clock owner.
//!
//! The owner acquires CLOCK_REALTIME once and calls the genuine HIA conversion.
//! A refused acquisition is never retried through Rust or turned into zero.

const FRAME_BYTES: usize = 64;
const MAGIC: u64 = u64::from_le_bytes(*b"WWCLKR01");
const CANARY: u8 = 0xa5;

unsafe extern "C" {
    fn trnm_worker_now_ms_v1(result: *mut u8) -> u64;
}

#[derive(Debug, PartialEq, Eq)]
enum Refusal {
    Os(i32),
    InvalidResponse,
}

fn decode(status: u64, frame: &[u8; FRAME_BYTES + 17]) -> Result<u128, Refusal> {
    if frame[FRAME_BYTES..] != [CANARY; 17] {
        return Err(Refusal::InvalidResponse);
    }
    let words: [u64; 8] = std::array::from_fn(|index| {
        u64::from_le_bytes(frame[index * 8..index * 8 + 8].try_into().unwrap())
    });
    if words[0] != MAGIC || words[2] != status {
        return Err(Refusal::InvalidResponse);
    }
    if status == 0 {
        if words[1] != 3 || words[4] >= 1_000_000_000 || words[7] != 0 {
            return Err(Refusal::InvalidResponse);
        }
        let millis = u128::from(words[5]) | (u128::from(words[6]) << 64);
        if (words[3] as i64) < 0 && millis != 0 {
            return Err(Refusal::InvalidResponse);
        }
        return Ok(millis);
    }
    if status >> 32 == 6 && words[1] == 1 && words[3..] == [0; 5] {
        return Err(Refusal::Os(status as u32 as i32));
    }
    Err(Refusal::InvalidResponse)
}

fn finish(response: Result<u128, Refusal>) -> u128 {
    match response {
        Ok(millis) => millis,
        Err(Refusal::Os(error)) => {
            // Match the pinned original SystemTime acquisition's unwrap panic
            // payload after returning across the C ABI. No unwind crosses FFI.
            panic!(
                "called `Result::unwrap()` on an `Err` value: {:?}",
                std::io::Error::from_raw_os_error(error)
            );
        }
        Err(Refusal::InvalidResponse) => {
            panic!("native Worker clock returned an invalid ABI response");
        }
    }
}

/// Acquire and convert the current epoch milliseconds through the selected
/// source-bound owner. OS failures preserve the original Rust panic payload.
pub fn now_ms() -> u128 {
    let mut frame = [CANARY; FRAME_BYTES + 17];
    // SAFETY: a source-bound static archive supplies this exact C ABI. The
    // borrowed stack array has 64 writable bytes followed by checked canaries,
    // remains live and exclusive through the call, and the owner retains no
    // pointer. The owner calls libc synchronously and never unwinds into Rust.
    let status = unsafe { trnm_worker_now_ms_v1(frame.as_mut_ptr()) };
    finish(decode(status, &frame))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn frame(words: [u64; 8]) -> [u8; FRAME_BYTES + 17] {
        let mut bytes = [CANARY; FRAME_BYTES + 17];
        for (chunk, word) in bytes[..FRAME_BYTES].chunks_exact_mut(8).zip(words) {
            chunk.copy_from_slice(&word.to_le_bytes());
        }
        bytes
    }

    #[test]
    fn accepts_full_width_timestamp_and_signed_os_error_only_in_their_phases() {
        let millis = (i64::MAX as u128) * 1_000 + 999;
        let good = frame([
            MAGIC,
            3,
            0,
            i64::MAX as u64,
            999_999_999,
            millis as u64,
            (millis >> 64) as u64,
            0,
        ]);
        assert_eq!(decode(0, &good), Ok(millis));
        assert_eq!(
            decode(0, &frame([MAGIC, 3, 0, u64::MAX, 999_999_999, 0, 0, 0])),
            Ok(0)
        );
        for error in [0, 1, 5, 13, 22, i32::MIN, i32::MAX, -1] {
            let status = (6_u64 << 32) | u64::from(error as u32);
            assert_eq!(
                decode(status, &frame([MAGIC, 1, status, 0, 0, 0, 0, 0])),
                Err(Refusal::Os(error))
            );
        }
    }

    #[test]
    fn refuses_malformed_status_phase_and_preservation_without_a_clock_retry() {
        let words = [MAGIC, 3, 0, 1, 1, 1_000, 0, 0];
        for (index, value) in [
            (0, 0),
            (1, 1),
            (1, 2),
            (1, 4),
            (2, 1),
            (4, 1_000_000_000),
            (7, 1),
            (7, 102),
        ] {
            let mut changed = words;
            changed[index] = value;
            assert_eq!(decode(0, &frame(changed)), Err(Refusal::InvalidResponse));
        }
        let mut tail = frame(words);
        tail[FRAME_BYTES + 16] ^= 1;
        assert_eq!(decode(0, &tail), Err(Refusal::InvalidResponse));
        assert_eq!(decode(1, &frame(words)), Err(Refusal::InvalidResponse));
        assert_eq!(
            decode(0, &frame([MAGIC, 3, 0, u64::MAX, 1, 1, 0, 0])),
            Err(Refusal::InvalidResponse)
        );
        for status in [(4_u64 << 32) | 1, (7_u64 << 32) | 1, u64::MAX] {
            assert_eq!(
                decode(status, &frame([MAGIC, 1, status, 0, 0, 0, 0, 0])),
                Err(Refusal::InvalidResponse)
            );
        }
        let status = (6_u64 << 32) | 5;
        for index in 3..8 {
            let mut words = [MAGIC, 1, status, 0, 0, 0, 0, 0];
            words[index] = 1;
            assert_eq!(decode(status, &frame(words)), Err(Refusal::InvalidResponse));
        }
    }

    #[test]
    fn os_refusal_preserves_the_original_unwrap_panic_payload() {
        fn original_unwrap(value: Result<u128, std::io::Error>) -> u128 {
            value.unwrap()
        }
        for error in [0, 1, 5, 13, 22, i32::MIN, i32::MAX, -1] {
            let original = std::panic::catch_unwind(|| {
                original_unwrap(Err(std::io::Error::from_raw_os_error(error)))
            })
            .unwrap_err();
            let selected =
                std::panic::catch_unwind(|| finish(Err(Refusal::Os(error)))).unwrap_err();
            assert_eq!(
                original.downcast_ref::<String>(),
                selected.downcast_ref::<String>()
            );
            assert!(original.downcast_ref::<String>().is_some());
        }
    }
}
