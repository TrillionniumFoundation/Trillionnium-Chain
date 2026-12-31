#![deny(warnings)]
use std::sync::atomic::{AtomicU64, Ordering};

const MAX_DEVIATION_BPS_CAP: u32 = 10_000;

fn deviation_reaches_boundary(deviation_bps: u32, max_deviation_bps: u32) -> bool {
    deviation_bps > max_deviation_bps
        || (max_deviation_bps != 0 && deviation_bps == max_deviation_bps)
}

fn deviation_bps(value: i128, baseline: i128) -> u32 {
    if baseline == value {
        return 0;
    }
    if baseline == 0 {
        return MAX_DEVIATION_BPS_CAP;
    }

    let numerator = value
        .abs_diff(baseline)
        .saturating_mul(MAX_DEVIATION_BPS_CAP as u128);
    let denominator = baseline.unsigned_abs();
    let scaled = numerator / denominator;
    scaled.min(MAX_DEVIATION_BPS_CAP as u128) as u32
}

unsafe extern "C" {
    fn trnm_oracle_deviation_v1(operation: u64, a: u64, b: u64, c: u64, d: u64) -> u64;
}

static NATIVE_CALLS: AtomicU64 = AtomicU64::new(0);

fn call(operation: u64, a: u64, b: u64, c: u64, d: u64) -> u64 {
    NATIVE_CALLS.fetch_add(1, Ordering::Relaxed);
    // The HIA entry has five scalar words and never reads pointers or memory.
    unsafe { trnm_oracle_deviation_v1(operation, a, b, c, d) }
}

fn compare(value: i128, baseline: i128) {
    let v = value as u128;
    let b = baseline as u128;
    let actual = call(0, v as u64, (v >> 64) as u64, b as u64, (b >> 64) as u64);
    assert_eq!(
        actual,
        u64::from(deviation_bps(value, baseline)),
        "value={value} baseline={baseline}"
    );
}

fn boundary(deviation: u32, maximum: u32) {
    assert_eq!(
        call(1, u64::from(deviation), u64::from(maximum), 0, 0),
        u64::from(deviation_reaches_boundary(deviation, maximum)),
        "deviation={deviation} maximum={maximum}"
    );
}

fn counted(body: impl FnOnce()) {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    body();
    let calls = NATIVE_CALLS.load(Ordering::Relaxed) - before;
    assert!(calls > 0);
    eprintln!("native_calls={calls}");
}

fn signed_edges() -> Vec<i128> {
    let mut values = vec![
        i128::MIN,
        i128::MIN + 1,
        i128::MIN + 2,
        -1,
        0,
        1,
        2,
        i128::MAX - 2,
        i128::MAX - 1,
        i128::MAX,
    ];
    for bit in [
        1, 2, 15, 16, 31, 32, 33, 62, 63, 64, 65, 95, 96, 97, 125, 126,
    ] {
        let magnitude = 1i128 << bit;
        for offset in [-1, 0, 1] {
            values.push(magnitude + offset);
            values.push(-magnitude + offset);
        }
    }
    values.sort_unstable();
    values.dedup();
    values
}

#[test]
fn equality_precedes_zero_and_preserves_signed_extremes() {
    counted(|| {
        for value in signed_edges() {
            compare(value, value);
            compare(value, 0);
            compare(0, value);
        }
    });
}

#[test]
fn every_i8_pair_matches_the_original_rust_function() {
    counted(|| {
        for value in i8::MIN..=i8::MAX {
            for baseline in i8::MIN..=i8::MAX {
                compare(i128::from(value), i128::from(baseline));
            }
        }
    });
}

#[test]
fn full_width_signed_order_and_word_carries_match() {
    counted(|| {
        let values = signed_edges();
        for &value in &values {
            for &baseline in &values {
                compare(value, baseline);
            }
        }
        for bit in 0..128 {
            let pattern = 1u128 << bit;
            for bits in [
                pattern,
                !pattern,
                pattern.wrapping_sub(1),
                pattern.wrapping_add(1),
            ] {
                compare(bits as i128, pattern as i128);
                compare(pattern as i128, bits as i128);
            }
        }
    });
}

#[test]
fn saturation_before_division_matches_the_original_order() {
    counted(|| {
        assert_eq!(deviation_bps(i128::MAX, i128::MIN), 1);
        assert_eq!(deviation_bps(i128::MIN, i128::MAX), 2);
        compare(i128::MAX, i128::MIN);
        compare(i128::MIN, i128::MAX);
        let threshold = (u128::MAX / 10_000) as i128;
        for delta in (threshold - 2)..=(threshold + 2) {
            for baseline in [
                i128::MIN,
                i128::MIN + 1,
                -(1i128 << 126),
                -1,
                0,
                1,
                1i128 << 64,
                1i128 << 126,
                i128::MAX - 1,
                i128::MAX,
            ] {
                if let Some(value) = baseline.checked_add(delta) {
                    compare(value, baseline);
                }
                if let Some(value) = baseline.checked_sub(delta) {
                    compare(value, baseline);
                }
            }
        }
    });
}

#[test]
fn floor_division_and_cap_boundaries_match() {
    counted(|| {
        for magnitude in [
            1i128,
            2,
            3,
            7,
            10,
            99,
            100,
            9999,
            10000,
            10001,
            65535,
            (1i128 << 32) - 1,
            (1i128 << 64) + 1,
            (1i128 << 96) - 1,
        ] {
            for quotient in [0i128, 1, 2, 17, 4999, 5000, 9998, 9999, 10000, 10001] {
                let delta = magnitude * quotient / 10_000;
                for offset in [-1, 0, 1] {
                    for baseline in [magnitude, -magnitude] {
                        compare(baseline + delta + offset, baseline);
                        compare(baseline - delta + offset, baseline);
                    }
                }
            }
        }
    });
}

#[test]
fn deterministic_full_width_pairs_match() {
    counted(|| {
        let mut state = 0x5acb_2917_103e_fedc_3819_42ab_67dd_0113u128;
        for _ in 0..32768 {
            state = state
                .wrapping_mul(0x2360_ed05_1fc6_5da4_4385_df64_9fcc_f645)
                .wrapping_add(17);
            let value = state as i128;
            state = state
                .wrapping_mul(0x2360_ed05_1fc6_5da4_4385_df64_9fcc_f645)
                .wrapping_add(17);
            compare(value, state as i128);
        }
    });
}

#[test]
fn boundary_operation_preserves_zero_limit_and_u32_width() {
    counted(|| {
        for deviation in 0u32..=255 {
            for maximum in 0u32..=255 {
                boundary(deviation, maximum);
            }
        }
        let mut values = vec![0, 1, 2, 9999, 10000, 10001, u32::MAX - 1, u32::MAX];
        for bit in 1..32 {
            let value = 1u32 << bit;
            values.extend([value - 1, value, value + 1]);
        }
        values.sort_unstable();
        values.dedup();
        for &deviation in &values {
            for &maximum in &values {
                boundary(deviation, maximum);
            }
        }
    });
}

#[test]
fn foreign_operations_reserved_words_and_narrow_overflow_are_rejected() {
    counted(|| {
        for operation in [2, 3, 7, 100000, u32::MAX as u64, u64::MAX] {
            assert_eq!(call(operation, 0, 0, 0, 0), 100000);
            assert_eq!(
                call(operation, u64::MAX, u64::MAX, u64::MAX, u64::MAX),
                100000
            );
        }
        for value in [u64::from(u32::MAX) + 1, 1u64 << 63, u64::MAX] {
            assert_eq!(call(1, value, 0, 0, 0), 100000);
            assert_eq!(call(1, 0, value, 0, 0), 100000);
        }
        for reserved in [1, 1u64 << 32, 1u64 << 63, u64::MAX] {
            assert_eq!(call(1, 0, 0, reserved, 0), 100000);
            assert_eq!(call(1, 0, 0, 0, reserved), 100000);
        }
    });
}
