//! Exhaustive finite ABI checks against the retained original result mapping.
extern "C" {
    fn trnm_oracle_observed_outcome_v1(
        tag: u64,
        revision: u64,
        reserved0: u64,
        reserved1: u64,
    ) -> u64;
}

const EXPECTED: [u64; 21] = [
    8, 514, 514, 514, 514, 257, 257, 514, 514, 514, 514, 1026, 514, 1024, 514, 257, 257, 514, 772,
    514, 1280,
];

fn call(tag: u64, revision: u64, reserved0: u64, reserved1: u64) -> u64 {
    // Four scalar words; this boundary neither reads nor writes caller memory.
    unsafe { trnm_oracle_observed_outcome_v1(tag, revision, reserved0, reserved1) }
}

#[test]
fn all_original_result_tags_match_the_retained_mapping() {
    let mut calls = 0_u64;
    for (tag, expected) in EXPECTED.iter().enumerate() {
        assert_eq!(call(tag as u64, 1, 0, 0), *expected);
        calls += 1;
    }
    assert_eq!(calls, 21);
    eprintln!("observed_outcome_native_calls={calls}");
}

#[test]
fn full_width_foreign_tags_versions_and_reserved_words_are_rejected() {
    let mut calls = 0_u64;
    for tag in 0_u64..=255 {
        for revision in [0, 1, 2, u64::MAX] {
            for (reserved0, reserved1) in [
                (0, 0),
                (1, 0),
                (0, 1),
                (u64::MAX, u64::MAX),
                (1_u64 << 63, 0),
                (0, 1_u64 << 32),
            ] {
                let expected = if tag <= 20 && revision == 1 && reserved0 == 0 && reserved1 == 0 {
                    EXPECTED[tag as usize]
                } else {
                    100
                };
                assert_eq!(call(tag, revision, reserved0, reserved1), expected);
                calls += 1;
            }
        }
    }
    for tag in [256, u64::from(u32::MAX), 1_u64 << 32, 1_u64 << 63, u64::MAX] {
        assert_eq!(call(tag, 1, 0, 0), 100);
        calls += 1;
    }
    assert_eq!(calls, 6149);
    eprintln!("observed_outcome_native_calls={calls}");
}
