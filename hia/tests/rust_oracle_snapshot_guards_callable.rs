//! Execute the actual scalar HIA snapshot guards against the retained Rust rules.
unsafe extern "C" {
    fn trnm_oracle_snapshot_guards_v1(operation: u64, a: u64, b: u64, c: u64) -> u64;
}

fn native(operation: u64, a: u64, b: u64, c: u64) -> u64 {
    // This ABI accepts only scalar words and reads no host memory.
    unsafe { trnm_oracle_snapshot_guards_v1(operation, a, b, c) }
}

fn original(operation: u64, a: u64, b: u64, c: u64) -> u64 {
    match operation {
        0 => {
            if b < a {
                1
            } else if c < b {
                2
            } else {
                0
            }
        }
        1 => {
            if a > b {
                3
            } else if b - a > c {
                4
            } else {
                0
            }
        }
        2 => {
            if a > u32::MAX as u64 || b > u32::MAX as u64 || c != 0 {
                100
            } else if a == 0 {
                5
            } else if a < b {
                6
            } else {
                0
            }
        }
        3 => {
            if a > u32::MAX as u64 || c > u32::MAX as u64 {
                100
            } else if b < a || c < a {
                7
            } else {
                0
            }
        }
        4 => {
            if a > u32::MAX as u64 || b > u32::MAX as u64 || c != 0 {
                100
            } else if a > b {
                8
            } else {
                0
            }
        }
        _ => 100,
    }
}

fn check(words: [u64; 4]) {
    let [operation, a, b, c] = words;
    assert_eq!(
        native(operation, a, b, c),
        original(operation, a, b, c),
        "operation={operation} a={a} b={b} c={c}"
    );
}

#[test]
fn every_operation_matches_unsigned_and_width_boundaries() {
    let values = [
        0,
        1,
        2,
        63,
        64,
        255,
        256,
        u32::MAX as u64,
        1_u64 << 32,
        (1_u64 << 63) - 1,
        1_u64 << 63,
        u64::MAX - 1,
        u64::MAX,
    ];
    let mut calls = 0;
    for operation in 0..5 {
        for a in values {
            for b in values {
                for c in values {
                    check([operation, a, b, c]);
                    calls += 1;
                }
            }
        }
    }
    assert_eq!(calls, 10_985);
}

#[test]
fn every_full_width_bit_reaches_window_freshness_and_quorum() {
    let mut calls = 0;
    for bit in 0..64 {
        let value = 1_u64 << bit;
        for words in [
            [0, value, value, value],
            [0, 0, value, value],
            [0, value, 0, u64::MAX],
            [1, value, u64::MAX, u64::MAX - value],
            [1, value, u64::MAX, (u64::MAX - value).saturating_sub(1)],
            [3, 1, value, 1],
            [3, u32::MAX as u64, value, u32::MAX as u64],
            [3, 0, value, 0],
        ] {
            check(words);
            calls += 1;
        }
    }
    assert_eq!(calls, 512);
}

#[test]
fn invalid_operation_reserved_and_foreign_words_are_rejected() {
    for operation in [5, 6, 255, u32::MAX as u64, 1_u64 << 32, u64::MAX] {
        assert_eq!(native(operation, 0, 0, 0), 100);
    }
    for reserved in [1, 2, 255, 1_u64 << 32, 1_u64 << 63, u64::MAX] {
        assert_eq!(native(2, 1, 1, reserved), 100);
        assert_eq!(native(4, 1, 1, reserved), 100);
    }
    for bit in 32..64 {
        let foreign = 1_u64 << bit;
        assert_eq!(native(2, foreign, 0, 0), 100);
        assert_eq!(native(2, 1, foreign, 0), 100);
        assert_eq!(native(3, foreign, 0, 0), 100);
        assert_eq!(native(3, 0, 0, foreign), 100);
        assert_eq!(native(4, foreign, 0, 0), 100);
        assert_eq!(native(4, 0, foreign, 0), 100);
        // Quorum source count is the original usize width, unlike its u32 inputs.
        assert_eq!(native(3, 1, foreign, 1), 0);
    }
}

#[test]
fn original_error_order_and_equality_are_preserved() {
    for (words, expected) in [
        ([0, 2, 1, 0], 1),
        ([0, 0, 2, 1], 2),
        ([0, u64::MAX, u64::MAX, u64::MAX], 0),
        ([1, 1, 0, 0], 3),
        ([1, 0, u64::MAX, u64::MAX], 0),
        ([1, 0, u64::MAX, u64::MAX - 1], 4),
        ([1, u64::MAX, u64::MAX, 0], 0),
        ([2, 0, 1, 0], 5),
        ([2, 1, 2, 0], 6),
        ([2, u32::MAX as u64, u32::MAX as u64, 0], 0),
        ([3, 2, 1, 2], 7),
        ([3, 2, 2, 1], 7),
        ([3, 2, 2, 2], 0),
        ([3, u32::MAX as u64, u64::MAX, u32::MAX as u64], 0),
        ([4, 2, 1, 0], 8),
        ([4, u32::MAX as u64, u32::MAX as u64, 0], 0),
    ] {
        assert_eq!(native(words[0], words[1], words[2], words[3]), expected);
        assert_eq!(original(words[0], words[1], words[2], words[3]), expected);
    }
}
