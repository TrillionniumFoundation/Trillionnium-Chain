//! Actual selected public M05 QoS versus test-only unchanged Rust owner.
use super::*;

#[derive(Debug, PartialEq, Eq)]
struct OwnerState {
    normal_capacity: usize,
    critical_capacity: usize,
    total_capacity: usize,
    normal: VecDeque<u64>,
    critical: VecDeque<u64>,
    normal_seen: HashSet<u64>,
    critical_seen: HashSet<u64>,
    global_seen: HashSet<u64>,
    streak: usize,
    burst: usize,
    dedicated: bool,
}
fn owner_state(gate: &LaneAdmissionGate) -> OwnerState {
    OwnerState {
        normal_capacity: gate.normal.capacity,
        critical_capacity: gate.critical.capacity,
        total_capacity: gate.total_capacity,
        normal: gate.normal.queue.clone(),
        critical: gate.critical.queue.clone(),
        normal_seen: gate.normal.seen.clone(),
        critical_seen: gate.critical.seen.clone(),
        global_seen: gate.seen_global.clone(),
        streak: gate.critical_served_streak,
        burst: gate.critical_burst_limit,
        dedicated: gate.normal_has_dedicated_capacity,
    }
}
fn assert_read_only_original_parity(gate: &LaneAdmissionGate) {
    let before = owner_state(gate);
    let original = gate.qos_snapshot_rust();
    assert_eq!(owner_state(gate), before);
    assert_eq!(gate.qos_snapshot(), original);
    assert_eq!(owner_state(gate), before);
}
#[test]
fn actual_selected_qos_matches_original_after_reachable_admission_and_pop_histories() {
    let mut seed = 0x513035u64;
    for total in 0..=8 {
        for reserve in 0..=10 {
            for variant in 0..8 {
                let mut gate = LaneAdmissionGate::new(total, reserve);
                assert_read_only_original_parity(&gate);
                for _ in 0..if variant == 0 { 0 } else { 36 } {
                    seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
                    let id = (seed >> 32) % 17;
                    match (seed >> 48) % 3 {
                        0 => {
                            let _ = gate.admit(id, IngressClass::Normal);
                        }
                        1 => {
                            let _ = gate.admit(id, IngressClass::Critical);
                        }
                        _ => {
                            let _ = gate.pop_ready();
                        }
                    }
                    assert_read_only_original_parity(&gate);
                }
            }
        }
    }
}
#[test]
fn actual_selected_qos_preserves_overfull_restored_queue_seen_and_fairness_skew() {
    for total in 0..=5 {
        for reserve in 0..=7 {
            for normal in 0..=total + 2 {
                for critical in 0..=total + 2 {
                    let mut gate = LaneAdmissionGate::new(total, reserve);
                    // Deliberate restored-state skew: queue lengths and stale
                    // duplicate/fairness metadata may disagree, capacities
                    // retain the only constructor's invariant.
                    gate.normal.queue.extend((0..normal).map(|id| id as u64));
                    gate.critical
                        .queue
                        .extend((0..critical).map(|id| 100 + id as u64));
                    gate.normal.seen.insert(900);
                    gate.critical.seen.insert(901);
                    gate.seen_global.insert(999);
                    gate.critical_served_streak = usize::MAX;
                    assert_read_only_original_parity(&gate);
                }
            }
        }
    }
}
