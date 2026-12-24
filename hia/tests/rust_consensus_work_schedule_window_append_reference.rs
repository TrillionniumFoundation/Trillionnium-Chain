//! Actual original checked-history and real PNH1/PGH2 incremental append oracle.
use std::path::Path;
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::research_work_schedule::{
    CheckedBranchSchedule, HistoryHeader, IncrementalWorkSchedule, NativeWire, Policy, Profile,
    ProfileInputs,
};
use trnm_pon_node::{development_public, Node, Settings};
use trnm_protocol::pon_wire::{hash, Hash, Header};
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|v| format!("{v:02x}")).collect()
}
fn candidate(
    profile: &Profile,
    context: &CheckedBranchSchedule,
    height: u64,
    timestamp: u64,
) -> Header {
    let inputs = profile.inputs();
    Header {
        network: inputs.network,
        parameters: inputs.parameters,
        parent: context.parent(),
        height,
        timestamp,
        target: context.required_target(),
        miner: [4; 32],
        transactions: [5; 32],
        state: [6; 32],
        receipts: [7; 32],
        work_task: [8; 32],
        nonce: 0,
    }
}
fn frame_and_expected(
    before: &[u64],
    old_max: u64,
    accepted: u64,
    actual: &CheckedBranchSchedule,
) -> (Vec<u8>, Vec<u8>, u64) {
    let prior = &before[before.len().saturating_sub(11)..];
    assert!(!prior.is_empty() && prior.iter().all(|t| *t <= old_max));
    let mut frame = b"NWSW0001".to_vec();
    for value in [prior.len() as u64, old_max, accepted] {
        frame.extend(value.to_le_bytes());
    }
    for value in prior {
        frame.extend(value.to_le_bytes());
    }
    frame.resize(120, 0);
    let mut after = prior.to_vec();
    after.push(accepted);
    if after.len() > 11 {
        after.remove(0);
    }
    let mut sorted = after.clone();
    sorted.sort_unstable();
    let median = sorted[sorted.len() / 2];
    let maximum = old_max.max(accepted);
    assert_eq!(actual.max_ancestor_time(), maximum);
    let mut expected = Vec::new();
    for value in [after.len() as u64, median, maximum] {
        expected.extend(value.to_le_bytes());
    }
    for value in after {
        expected.extend(value.to_le_bytes());
    }
    expected.resize(112, 0);
    (frame, expected, median)
}
fn synthetic(seed: u8, genesis_time: u64, mode: u8, n: u64) {
    let inputs = ProfileInputs {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [seed; 32],
        genesis_time,
        initial_target: [16; 32],
        pow_limit: [255; 32],
        legacy_interval: 16,
        spacing_seconds: 10,
        future_skew_seconds: 120,
        wire: if seed % 2 == 0 {
            NativeWire::Pnh1
        } else {
            NativeWire::Pgh2
        },
        policy: Policy::AnchoredAsert {
            activation_height: 4095,
            half_life_seconds: 100,
        },
    };
    let profile = Profile::new(inputs.clone()).unwrap();
    let mut rows = Vec::new();
    let mut parent = inputs.genesis;
    let mut times = vec![genesis_time];
    for height in 1..=n {
        let before = CheckedBranchSchedule::from_parent_first(&profile, parent, &rows).unwrap();
        let mut recent = times.iter().rev().take(11).copied().collect::<Vec<_>>();
        recent.sort_unstable();
        let current_median = recent[recent.len() / 2];
        let proposed = match mode {
            0 => genesis_time + height * 10,
            1 => {
                if height == 16 {
                    genesis_time + 900_000
                } else {
                    genesis_time + height * 10
                }
            }
            2 => {
                if height % 5 == 2 {
                    genesis_time + height * 20
                } else {
                    genesis_time + height * 6
                }
            }
            _ => current_median + 1 + (height % 3),
        };
        let mut accepted = proposed;
        let mut header = candidate(&profile, &before, height, accepted);
        if before.check_historical_header(&header).is_err() {
            accepted = current_median + 1;
            header = candidate(&profile, &before, height, accepted);
        }
        before.check_historical_header(&header).unwrap();
        let block = hash(b"research-window-append-synthetic", &[&header.encode()]);
        rows.insert(0, HistoryHeader { block, header });
        parent = block;
        let after = CheckedBranchSchedule::from_parent_first(&profile, parent, &rows).unwrap();
        assert_eq!(after.parent(), parent);
        let (frame, expected, median) =
            frame_and_expected(&times, before.max_ancestor_time(), accepted, &after);
        // Original actual private median is observed at both strict threshold
        // boundaries while legacy activation allows candidate < current parent.
        let bad = candidate(&profile, &after, height + 1, median);
        assert_eq!(
            after.check_historical_header(&bad).unwrap_err().to_string(),
            "SCHEDULE_TIME_MTP"
        );
        if let Some(higher) = median.checked_add(1) {
            after
                .check_historical_header(&candidate(&profile, &after, height + 1, higher))
                .unwrap();
        }
        println!("S {} {}", hex(&frame), hex(&expected));
        times.push(accepted);
    }
}
fn real_packets(root: &Path, growth: bool) {
    const GENESIS: u64 = 1_750_000_000;
    let settings = if growth {
        Settings::development_with_profiles(
            Some(GENESIS),
            "native-public-evaluation-dev-v1",
            continuity_v1::PROFILE,
        )
        .unwrap()
        .with_permanent_account_growth_v2("work-schedule-window-append-research-tests")
        .unwrap()
    } else {
        Settings::development(Some(GENESIS)).unwrap()
    };
    let profile = Profile::for_node(&settings, Policy::FixedTarget).unwrap();
    let mut prefix = IncrementalWorkSchedule::new(&profile);
    let path = root.join(if growth { "pgh2" } else { "pnh1" });
    std::fs::create_dir(&path).unwrap();
    let mut node = if growth {
        Node::open_with_permanent_account_growth_v2(&path, settings).unwrap()
    } else {
        Node::open_with_authenticated_state(&path, settings, 1).unwrap()
    };
    let mut times = vec![GENESIS];
    let mut rows = Vec::new();
    for height in 1..=13 {
        let timestamp = GENESIS + height * 10;
        let old_max = prefix.max_ancestor_time();
        let miner = development_public(height).unwrap();
        let (block, header): (Hash, Header) = if growth {
            let packet = node
                .make_growth_consensus_maintenance(prefix.tip(), vec![], miner, timestamp, 4096)
                .unwrap();
            let id = packet.id().unwrap();
            let header = packet.header.ledger.clone();
            prefix.append_pgh2_packet(&packet, &mut || Ok(())).unwrap();
            assert_eq!(node.admit_growth(&packet, GENESIS + 10000).unwrap(), id);
            (id, header)
        } else {
            let packet = node
                .make(prefix.tip(), vec![], miner, timestamp, 4096)
                .unwrap();
            let id = packet.id().unwrap();
            let header = packet.header.clone();
            prefix.append_pnh1_packet(&packet, &mut || Ok(())).unwrap();
            assert_eq!(node.admit(&packet, GENESIS + 10000).unwrap(), id);
            (id, header)
        };
        assert_eq!(prefix.tip(), block);
        assert_eq!(prefix.height(), height);
        rows.insert(0, HistoryHeader { block, header });
        let reconstructed =
            CheckedBranchSchedule::from_parent_first(&profile, block, &rows).unwrap();
        assert_eq!(prefix.next_context().unwrap(), reconstructed);
        assert_eq!(reconstructed.parent(), block);
        assert_eq!(
            prefix.max_ancestor_time(),
            reconstructed.max_ancestor_time()
        );
        let (frame, expected, _) = frame_and_expected(&times, old_max, timestamp, &reconstructed);
        println!(
            "{} {} {}",
            if growth { "G" } else { "P" },
            hex(&frame),
            hex(&expected)
        );
        times.push(timestamp);
    }
}
fn main() {
    for seed in 10..18 {
        synthetic(seed, 1000, seed % 4, 70);
    }
    synthetic(28, u64::MAX - 1_000_000, 1, 70);
    let root = std::env::args_os().nth(1).expect("private fixture root");
    let root = Path::new(&root);
    real_packets(root, false);
    real_packets(root, true);
}
