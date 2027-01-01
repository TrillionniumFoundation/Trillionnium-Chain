//! Differential checks call the complete original method and selected HIA.
use super::*;
use std::time::Duration;
use trnm_sqlite_io_boundary::grouped_shard_reservation::Limits;

fn compare(
    used: CellRs46RepairUsageV1,
    limits: Limits,
    chunks: usize,
    wire: u64,
    source: u64,
) -> std::result::Result<CellRs46RepairUsageV1, String> {
    let mut verification = NativeCellRetainedShardVerificationBudgetV1::new(
        Instant::now() + Duration::from_secs(30),
        limits.attempts,
        limits.input_bytes,
        limits.reconstruction_bytes,
    );
    verification.committed = used;
    let inner_before = verification.codec_usage();
    let expected =
        storage_reservation(&verification, chunks, wire, source).map_err(|error| error.to_string());
    assert_eq!(verification.usage(), used);
    assert_eq!(verification.codec_usage(), inner_before);
    let actual = selected_storage_reservation(&verification, chunks, wire, source)
        .map_err(|error| error.to_string());
    assert_eq!(verification.usage(), used);
    assert_eq!(verification.codec_usage(), inner_before);
    assert_eq!(
        actual, expected,
        "chunks={chunks}, wire={wire}, source={source}, used={used:?}, limits={limits:?}"
    );
    actual
}

fn maximum() -> Limits {
    Limits {
        attempts: u32::MAX,
        input_bytes: u64::MAX,
        reconstruction_bytes: u64::MAX,
    }
}

#[test]
fn ordinary_reservation_exact_limits_and_prior_cache() {
    let used = CellRs46RepairUsageV1 {
        attempts_committed: 7,
        input_bytes_committed: 11,
        reconstruction_bytes_committed: 13,
        cache_bytes_committed: u64::MAX,
    };
    let expected = CellRs46RepairUsageV1 {
        attempts_committed: 13,
        input_bytes_committed: 31,
        reconstruction_bytes_committed: 47,
        cache_bytes_committed: u64::MAX,
    };
    let limits = Limits {
        attempts: 13,
        input_bytes: 31,
        reconstruction_bytes: 47,
    };
    assert_eq!(compare(used, limits, 3, 10, 7), Ok(expected));
    assert_eq!(compare(used, maximum(), 0, 0, 0), Ok(used));
    let zero = CellRs46RepairUsageV1::default();
    let near_max = compare(zero, maximum(), (u32::MAX / 2) as usize, u64::MAX / 2, 0)
        .expect("maximum representable doubled charges");
    assert_eq!(near_max.attempts_committed, u32::MAX - 1);
    assert_eq!(near_max.input_bytes_committed, u64::MAX - 1);
    assert_eq!(near_max.reconstruction_bytes_committed, u64::MAX - 1);
}

#[test]
fn ordinary_reservation_all_original_overflow_edges() {
    let zero = CellRs46RepairUsageV1::default();
    for chunks in [usize::MAX, u32::MAX as usize + 1, u32::MAX as usize / 2 + 1] {
        assert_eq!(
            compare(zero, maximum(), chunks, 0, 0).unwrap_err(),
            "NATIVE_CELL_GROUPED_SIZE"
        );
    }
    let cases = [
        (
            CellRs46RepairUsageV1 {
                attempts_committed: u32::MAX,
                ..zero
            },
            1,
            0,
            0,
        ),
        (zero, 0, u64::MAX / 2 + 1, 0),
        (
            CellRs46RepairUsageV1 {
                input_bytes_committed: u64::MAX,
                ..zero
            },
            0,
            1,
            0,
        ),
        (zero, 0, 1, u64::MAX),
        (zero, 0, 1, u64::MAX / 2),
        (
            CellRs46RepairUsageV1 {
                reconstruction_bytes_committed: u64::MAX,
                ..zero
            },
            0,
            0,
            1,
        ),
    ];
    for (used, chunks, wire, source) in cases {
        assert_eq!(
            compare(used, maximum(), chunks, wire, source).unwrap_err(),
            "NATIVE_CELL_GROUPED_SIZE"
        );
    }
    // The original computes every field before checking limits: a late size
    // error must keep precedence over an already-exceeded attempt allowance.
    let limits = Limits {
        attempts: 0,
        ..maximum()
    };
    assert_eq!(
        compare(zero, limits, 1, 1, u64::MAX).unwrap_err(),
        "NATIVE_CELL_GROUPED_SIZE"
    );
}

#[test]
fn ordinary_reservation_each_limit_refuses_without_consuming() {
    let zero = CellRs46RepairUsageV1::default();
    for limits in [
        Limits {
            attempts: 1,
            ..maximum()
        },
        Limits {
            input_bytes: 1,
            ..maximum()
        },
        Limits {
            reconstruction_bytes: 3,
            ..maximum()
        },
    ] {
        assert_eq!(
            compare(zero, limits, 1, 1, 1).unwrap_err(),
            "NATIVE_CELL_GROUPED_VERIFICATION_RESERVATION"
        );
    }
    let used = CellRs46RepairUsageV1 {
        attempts_committed: 1,
        cache_bytes_committed: 99,
        ..zero
    };
    assert_eq!(
        compare(
            used,
            Limits {
                attempts: 0,
                ..maximum()
            },
            0,
            0,
            0
        )
        .unwrap_err(),
        "NATIVE_CELL_GROUPED_VERIFICATION_RESERVATION"
    );
}

#[test]
fn ordinary_reservation_boundary_cross_product_matches_complete_original() {
    let zero = CellRs46RepairUsageV1::default();
    let prior = [
        zero,
        CellRs46RepairUsageV1 {
            attempts_committed: 5,
            input_bytes_committed: 9,
            reconstruction_bytes_committed: 17,
            cache_bytes_committed: 123,
        },
        CellRs46RepairUsageV1 {
            attempts_committed: u32::MAX - 1,
            input_bytes_committed: u64::MAX - 1,
            reconstruction_bytes_committed: u64::MAX - 1,
            cache_bytes_committed: u64::MAX,
        },
    ];
    let limits = [
        maximum(),
        Limits {
            attempts: 8,
            input_bytes: 32,
            reconstruction_bytes: 64,
        },
    ];
    for used in prior {
        for limit in limits {
            for chunks in [0, 1, 4, (u32::MAX / 2) as usize, u32::MAX as usize] {
                for wire in [0, 1, 8, u64::MAX / 2, u64::MAX] {
                    for source in [0, 1, 16, u64::MAX / 2, u64::MAX] {
                        let _ = compare(used, limit, chunks, wire, source);
                    }
                }
            }
        }
    }
}
