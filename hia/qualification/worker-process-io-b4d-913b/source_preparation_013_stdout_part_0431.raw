use super::*;
use std::panic::{AssertUnwindSafe, catch_unwind};

#[derive(Clone, Copy)]
struct Scenario {
    policy: GrowthPolicy,
    events: usize,
    operations: u64,
    denied: u64,
    failed: bool,
    water: u64,
    receipt_too_large: bool,
    sequence_overflow: bool,
}

fn state(case: Scenario) -> Ledger {
    let mut l = Ledger::with_policy(case.policy);
    let slot = l.reserve_open("native.sqlite", true).unwrap();
    assert_eq!(slot, 0);
    l.bind(slot, Identity { dev: 7, ino: 41 }, 0, 0, true)
        .unwrap();
    let retained = l.lifecycle[0].clone();
    l.lifecycle.resize(case.events, retained);
    l.operations = case.operations;
    l.denied = case.denied;
    if case.failed {
        l.failed = Some("arbitrary original earlier failure — not a restricted reason enum".into());
        l.first_failure_code = Some(ffi::SQLITE_NOMEM);
    }
    let object = l.slots[0].as_mut().unwrap();
    object.receipt.high_water_bytes = case.water;
    if case.receipt_too_large {
        object.receipt.basename = "x".repeat(1024);
    }
    if case.sequence_overflow {
        l.next_event = u64::MAX;
    }
    l
}

fn snapshot(l: &Ledger) -> serde_json::Value {
    let slots: Vec<_> = l
        .slots
        .iter()
        .map(|s| {
            s.as_ref().map(|o| serde_json::json!({
        "receipt": o.receipt, "identity": o.identity.map(|x| (x.dev,x.ino)), "main":o.main
    }))
        })
        .collect();
    serde_json::json!({
        "policy": l.policy.vfs_version(), "slots":slots, "next_generation":l.next_generation,
        "next_temp":l.next_temp, "failed":l.failed, "first_failure_code":l.first_failure_code,
        "secondary_failures":l.secondary_failures,"secondary_failures_complete":l.secondary_failures_complete,
        "operations":l.operations,"denied":l.denied,"active_main_handles":l.active_main_handles,
        "lifecycle":l.lifecycle,"cleanup":l.cleanup,"lifecycle_bytes":l.lifecycle_bytes,
        "lifecycle_complete":l.lifecycle_complete,"next_event":l.next_event,
        "retained_logical_bytes_peak":l.retained_logical_bytes_peak,
        "retained_objects_peak":l.retained_objects_peak
    })
}

fn compare(case: Scenario, slot: usize, endpoint: u64) {
    let mut original = state(case);
    let mut selected = state(case);
    let a = catch_unwind(AssertUnwindSafe(|| original.reserve_growth(slot, endpoint)));
    let b = catch_unwind(AssertUnwindSafe(|| {
        selected.reserve_growth_native(slot, endpoint)
    }));
    match (a, b) {
        (Ok(x), Ok(y)) => assert_eq!(x, y, "slot {slot}, endpoint {endpoint}"),
        (Err(_), Err(_)) => {}
        _ => panic!("original and selected panic ordering differs"),
    }
    assert_eq!(
        snapshot(&original),
        snapshot(&selected),
        "slot {slot}, endpoint {endpoint}"
    );
}

#[test]
fn selected_growth_full_original_state_and_ordering() {
    let mut cases = 0;
    for policy in [GrowthPolicy::ExactV1, GrowthPolicy::Reserve64KiBV2] {
        for slot in [0, 1, usize::MAX] {
            for failed in [false, true] {
                for events in [0, 1016, 1017, 1024] {
                    for endpoint in [
                        0,
                        1,
                        65535,
                        65536,
                        65537,
                        FILE_BYTES,
                        FILE_BYTES + 1,
                        u64::MAX,
                    ] {
                        let water = [0, 1, 65535, 65536, 65537, u64::MAX][cases % 6];
                        let operations = [0, 1, u64::MAX - 1, u64::MAX][cases % 4];
                        let denied = [0, u64::MAX - 1, u64::MAX][cases % 3];
                        compare(
                            Scenario {
                                policy,
                                events,
                                operations,
                                denied,
                                failed,
                                water,
                                receipt_too_large: false,
                                sequence_overflow: false,
                            },
                            slot,
                            endpoint,
                        );
                        cases += 1;
                    }
                }
            }
        }
    }
    assert_eq!(cases, 384);
}

#[test]
fn selected_growth_preserves_real_receipt_post_update_failures() {
    for policy in [GrowthPolicy::ExactV1, GrowthPolicy::Reserve64KiBV2] {
        for (large, overflow) in [(true, false), (false, true), (true, true)] {
            compare(
                Scenario {
                    policy,
                    events: 1,
                    operations: u64::MAX,
                    denied: u64::MAX - 1,
                    failed: false,
                    water: 0,
                    receipt_too_large: large,
                    sequence_overflow: overflow,
                },
                0,
                1,
            );
        }
    }
}

#[test]
fn selected_growth_retains_v2_request_and_original_no_event_on_decrease() {
    let case = Scenario {
        policy: GrowthPolicy::Reserve64KiBV2,
        events: 1,
        operations: 5,
        denied: 2,
        failed: false,
        water: 0,
        receipt_too_large: false,
        sequence_overflow: false,
    };
    let mut original = state(case);
    let mut selected = state(case);
    for endpoint in [1, 65536, 65537, 65536, 0, FILE_BYTES, FILE_BYTES + 1, 0] {
        assert_eq!(
            original.reserve_growth(0, endpoint),
            selected.reserve_growth_native(0, endpoint)
        );
        assert_eq!(snapshot(&original), snapshot(&selected));
    }
}
