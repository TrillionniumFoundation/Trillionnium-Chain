//! Real original research schedule differential; not an authenticated block fixture.
use trnm_pon_node::research_work_schedule::{
    CheckedBranchSchedule, ClockEligibility, HistoryHeader, NativeWire, Policy, Profile,
    ProfileInputs,
};
use trnm_protocol::pon_wire::Header;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|v| format!("{v:02x}")).collect()
}
fn threshold(value: ClockEligibility) -> u64 {
    match value {
        ClockEligibility::Eligible => 0,
        ClockEligibility::DeferredUntil(n) => n,
    }
}
fn header(
    inputs: &ProfileInputs,
    s: &CheckedBranchSchedule,
    height: u64,
    timestamp: u64,
) -> Header {
    Header {
        network: inputs.network,
        parameters: inputs.parameters,
        parent: s.parent(),
        height,
        timestamp,
        target: s.required_target(),
        miner: [4; 32],
        transactions: [5; 32],
        state: [6; 32],
        receipts: [7; 32],
        work_task: [8; 32],
        nonce: 0,
    }
}
fn fixture(policy: Policy, genesis_time: u64, history: &[u64], skew: u64) {
    let inputs = ProfileInputs {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [3; 32],
        genesis_time,
        initial_target: [16; 32],
        pow_limit: [255; 32],
        legacy_interval: 16,
        spacing_seconds: 10,
        future_skew_seconds: skew,
        wire: NativeWire::Pnh1,
        policy,
    };
    let profile = Profile::new(inputs.clone()).unwrap();
    let mut rows = Vec::new();
    let mut parent = inputs.genesis;
    for (i, &timestamp) in history.iter().enumerate() {
        let s = CheckedBranchSchedule::from_parent_first(&profile, parent, &rows).unwrap();
        let h = header(&inputs, &s, i as u64 + 1, timestamp);
        s.check_historical_header(&h).unwrap();
        let mut block = [99; 32];
        block[..8].copy_from_slice(&(i as u64 + 1).to_le_bytes());
        rows.insert(0, HistoryHeader { block, header: h });
        parent = block;
    }
    let s = CheckedBranchSchedule::from_parent_first(&profile, parent, &rows).unwrap();
    let parent_time = history.last().copied().unwrap_or(genesis_time);
    let mut times = std::iter::once(genesis_time)
        .chain(history.iter().copied())
        .rev()
        .take(11)
        .collect::<Vec<_>>();
    times.sort_unstable();
    let median = times[times.len() / 2];
    let (tag, activation): (u64, u64) = match policy {
        Policy::FixedTarget => (0, 0),
        Policy::AnchoredAsert {
            activation_height, ..
        } => (1, activation_height),
    };
    let mut prefix = b"NWSH0001".to_vec();
    for hash in [
        inputs.network,
        inputs.parameters,
        s.parent(),
        s.required_target(),
    ] {
        prefix.extend(hash);
    }
    for n in [
        history.len() as u64,
        parent_time,
        median,
        s.max_ancestor_time(),
        skew,
        tag,
        activation,
    ] {
        prefix.extend(n.to_le_bytes());
    }
    let mut test_times = vec![
        0,
        median.saturating_sub(1),
        median,
        median.saturating_add(1),
        parent_time.saturating_sub(1),
        parent_time,
        parent_time.saturating_add(1),
        s.max_ancestor_time(),
        u64::MAX,
    ];
    test_times.sort_unstable();
    test_times.dedup();
    for t in test_times {
        for mask in 0..32 {
            let mut h = header(&inputs, &s, history.len() as u64 + 1, t);
            if mask & 1 != 0 {
                h.network[31] ^= 1;
            }
            if mask & 2 != 0 {
                h.parameters[16] ^= 1;
            }
            if mask & 4 != 0 {
                h.parent[8] ^= 1;
            }
            if mask & 8 != 0 {
                h.height = 4097;
            }
            if mask & 16 != 0 {
                h.target[24] ^= 1;
            }
            let mut frame = prefix.clone();
            for hash in [h.network, h.parameters, h.parent, h.target] {
                frame.extend(hash);
            }
            frame.extend(h.height.to_le_bytes());
            frame.extend(h.timestamp.to_le_bytes());
            assert_eq!(frame.len(), 336);
            match s.check_historical_header(&h) {
                Ok(historical) => {
                    let mut output = Vec::new();
                    output.extend(threshold(historical.clock_eligibility(0)).to_le_bytes());
                    output.extend(threshold(historical.branch_clock_eligibility(0)).to_le_bytes());
                    println!("{} 0 {}", hex(&frame), hex(&output));
                }
                Err(err) => {
                    let status = match err.to_string().as_str() {
                        "SCHEDULE_NAMESPACE" => 32,
                        "SCHEDULE_PARENT" => 33,
                        "SCHEDULE_HEIGHT" => 34,
                        "SCHEDULE_TARGET" => 35,
                        "SCHEDULE_TIME_NONDECREASING" => 36,
                        "SCHEDULE_TIME_MTP" => 37,
                        other => panic!("unexpected original error: {other}"),
                    };
                    println!("{} {status} -", hex(&frame));
                }
            }
        }
    }
}
fn main() {
    let fixed = Policy::FixedTarget;
    let asert = Policy::AnchoredAsert {
        activation_height: 4,
        half_life_seconds: 60,
    };
    for skew in [0, 3, u64::MAX] {
        fixture(fixed, 10, &[], skew);
        fixture(fixed, 10, &[11, 12], skew);
        fixture(fixed, 10, &(11..=23).collect::<Vec<_>>(), skew);
        fixture(fixed, u64::MAX - 3, &[u64::MAX - 2], skew);
        for prefix in [
            &[][..],
            &[100, 200][..],
            &[100, 200, 150][..],
            &[100, 200, 150, 151][..],
            &[100, 200, 150, 151, 152][..],
        ] {
            fixture(asert, 10, prefix, skew);
        }
    }
}
