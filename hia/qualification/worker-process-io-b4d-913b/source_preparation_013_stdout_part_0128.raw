//! Actual original checked-schedule oracle; no history/PoW or production authority.
use trnm_pon_node::consensus;
use trnm_pon_node::research_work_schedule::{
    asert_target, Anchor, AsertInputs, CheckedBranchSchedule, HistoryHeader, NativeWire, Policy,
    Profile, ProfileInputs,
};
use trnm_protocol::pon_wire::{hash, Hash, Header};
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|v| format!("{v:02x}")).collect()
}
fn word(out: &mut [u8], offset: usize, x: u64) {
    out[offset..offset + 8].copy_from_slice(&x.to_le_bytes());
}
fn hash_at(out: &mut [u8], offset: usize, x: Hash) {
    out[offset..offset + 32].copy_from_slice(&x);
}
fn row(frame: &mut Vec<u8>, block: Hash, height: u64, timestamp: u64, target: Hash) {
    frame.extend(block);
    frame.extend(height.to_le_bytes());
    frame.extend(timestamp.to_le_bytes());
    frame.extend(target);
}
fn anchor_fields(out: &mut [u8], anchor: Anchor, tag: u64) {
    word(out, 0, tag);
    hash_at(out, 8, anchor.target());
    hash_at(out, 72, anchor.key().profile);
    hash_at(out, 104, anchor.key().block);
    word(out, 136, anchor.height());
    word(out, 144, anchor.parent_time());
}
fn args(out: &mut [u8], inputs: &ProfileInputs, first: u64, parent: u64, intervals: u64) {
    hash_at(out, 40, inputs.pow_limit);
    word(out, 144, first);
    word(out, 152, parent);
    word(out, 160, intervals);
    word(out, 168, inputs.spacing_seconds);
}
fn generate(profile: &Profile, parent: Hash, rows: &[HistoryHeader]) {
    let ctx = CheckedBranchSchedule::from_parent_first(profile, parent, rows).unwrap();
    let inputs = profile.inputs();
    let (policy, activation, half_life) = match inputs.policy {
        Policy::FixedTarget => (0, 0, 0),
        Policy::AnchoredAsert {
            activation_height,
            half_life_seconds,
        } => (1, activation_height, half_life_seconds),
    };
    let mut frame = b"NWTG0001".to_vec();
    for x in [
        0,
        policy,
        activation,
        inputs.legacy_interval,
        rows.len() as u64 + 1,
        inputs.spacing_seconds,
        half_life,
    ] {
        frame.extend(x.to_le_bytes());
    }
    frame.extend(ctx.profile_id());
    frame.extend(inputs.initial_target);
    frame.extend(inputs.pow_limit);
    row(
        &mut frame,
        inputs.genesis,
        0,
        inputs.genesis_time,
        inputs.initial_target,
    );
    for h in rows.iter().rev() {
        row(
            &mut frame,
            h.block,
            h.header.height,
            h.header.timestamp,
            h.header.target,
        );
    }
    let mut anchor = [0; 192];
    if let Some(a) = ctx.anchor() {
        anchor_fields(&mut anchor, a, 1);
    }
    println!("{} {}", hex(&frame), hex(&anchor));
    word(&mut frame, 8, 1);
    let mut route = [0; 192];
    let height = rows.len() as u64 + 1;
    let parent_time = rows
        .first()
        .map_or(inputs.genesis_time, |h| h.header.timestamp);
    let parent_target = rows
        .first()
        .map_or(inputs.initial_target, |h| h.header.target);
    let at = |index: u64| {
        if index == 0 {
            inputs.genesis_time
        } else {
            rows[rows.len() - index as usize].header.timestamp
        }
    };
    let target = match inputs.policy {
        Policy::FixedTarget => {
            word(&mut route, 0, 2);
            hash_at(&mut route, 8, inputs.initial_target);
            inputs.initial_target
        }
        Policy::AnchoredAsert {
            activation_height, ..
        } if height <= activation_height && height % inputs.legacy_interval != 0 => {
            word(&mut route, 0, 3);
            hash_at(&mut route, 8, parent_target);
            parent_target
        }
        Policy::AnchoredAsert {
            activation_height, ..
        } if height <= activation_height => {
            let index = height - inputs.legacy_interval;
            let first = at(index);
            word(&mut route, 0, 4);
            hash_at(&mut route, 8, parent_target);
            args(
                &mut route,
                inputs,
                first,
                parent_time,
                inputs.legacy_interval,
            );
            word(&mut route, 184, index);
            consensus::retarget(
                parent_target,
                first,
                parent_time,
                inputs.legacy_interval,
                inputs.spacing_seconds,
                inputs.pow_limit,
            )
            .unwrap()
        }
        Policy::AnchoredAsert {
            half_life_seconds, ..
        } => {
            let a = ctx.anchor().unwrap();
            let intervals = height - a.height();
            anchor_fields(&mut route, a, 5);
            args(&mut route, inputs, a.parent_time(), parent_time, intervals);
            word(&mut route, 176, half_life_seconds);
            asert_target(AsertInputs {
                anchor_target: a.target(),
                time_delta: i128::from(parent_time) - i128::from(a.parent_time()),
                intervals,
                spacing_seconds: inputs.spacing_seconds,
                half_life_seconds,
                pow_limit: inputs.pow_limit,
            })
            .unwrap()
        }
    };
    assert_eq!(
        target,
        ctx.required_target(),
        "original required() target and route disagree"
    );
    println!("{} {}", hex(&frame), hex(&route));
}
fn fixture(
    seed: u8,
    policy: Policy,
    interval: u64,
    spacing: u64,
    genesis_time: u64,
    initial_target: Hash,
    length: u64,
) {
    let inputs = ProfileInputs {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [seed; 32],
        genesis_time,
        initial_target,
        pow_limit: [255; 32],
        legacy_interval: interval,
        spacing_seconds: spacing,
        future_skew_seconds: 120,
        wire: if seed % 2 == 0 {
            NativeWire::Pnh1
        } else {
            NativeWire::Pgh2
        },
        policy,
    };
    let profile = Profile::new(inputs.clone()).unwrap();
    let mut rows = Vec::new();
    let mut parent = inputs.genesis;
    let mut now = genesis_time;
    for i in 0..=length {
        generate(&profile, parent, &rows);
        if i == length {
            break;
        }
        let ctx = CheckedBranchSchedule::from_parent_first(&profile, parent, &rows).unwrap();
        let previous = now;
        now = now.checked_add(1 + (i * 17 + seed as u64) % 25).unwrap();
        let mut header = Header {
            network: inputs.network,
            parameters: inputs.parameters,
            parent,
            height: i + 1,
            timestamp: now,
            target: ctx.required_target(),
            miner: [4; 32],
            transactions: [5; 32],
            state: [6; 32],
            receipts: [7; 32],
            work_task: [8; 32],
            nonce: seed as u64,
        };
        // Admit real valid legacy non-monotone prefixes only when the original
        // context accepts the candidate; otherwise retain monotone sample.
        if i % 5 == 3 && previous > genesis_time {
            let monotone = header.timestamp;
            header.timestamp = previous - 1;
            if ctx.check_historical_header(&header).is_err() {
                header.timestamp = monotone;
            }
        }
        ctx.check_historical_header(&header).unwrap();
        let block = hash(b"research-target-route-fixture", &[&header.encode()]);
        rows.insert(0, HistoryHeader { block, header });
        parent = block;
    }
}
fn horizon() {
    let inputs = ProfileInputs {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [55; 32],
        genesis_time: 1000,
        initial_target: [16; 32],
        pow_limit: [255; 32],
        legacy_interval: 16,
        spacing_seconds: 10,
        future_skew_seconds: 120,
        wire: NativeWire::Pnh1,
        policy: Policy::FixedTarget,
    };
    let p = Profile::new(inputs.clone()).unwrap();
    let mut rows = Vec::new();
    let mut parent = inputs.genesis;
    for height in 1..4096 {
        let header = Header {
            network: inputs.network,
            parameters: inputs.parameters,
            parent,
            height,
            timestamp: 1000 + height,
            target: inputs.initial_target,
            miner: [4; 32],
            transactions: [5; 32],
            state: [6; 32],
            receipts: [7; 32],
            work_task: [8; 32],
            nonce: height,
        };
        let block = hash(b"research-target-route-horizon", &[&header.encode()]);
        rows.push(HistoryHeader { block, header });
        parent = block;
    }
    rows.reverse();
    generate(&p, parent, &rows);
}

fn negative_delta() {
    let inputs = ProfileInputs {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [77; 32],
        genesis_time: 1000,
        initial_target: [16; 32],
        pow_limit: [255; 32],
        legacy_interval: 16,
        spacing_seconds: 10,
        future_skew_seconds: 120,
        wire: NativeWire::Pgh2,
        policy: Policy::AnchoredAsert {
            activation_height: 3,
            half_life_seconds: 100,
        },
    };
    let p = Profile::new(inputs.clone()).unwrap();
    let mut rows = Vec::new();
    let mut parent = inputs.genesis;
    for (i, timestamp) in [1100, 1200, 1150].into_iter().enumerate() {
        let ctx = CheckedBranchSchedule::from_parent_first(&p, parent, &rows).unwrap();
        let header = Header {
            network: inputs.network,
            parameters: inputs.parameters,
            parent,
            height: i as u64 + 1,
            timestamp,
            target: ctx.required_target(),
            miner: [4; 32],
            transactions: [5; 32],
            state: [6; 32],
            receipts: [7; 32],
            work_task: [8; 32],
            nonce: 77,
        };
        ctx.check_historical_header(&header).unwrap();
        let block = hash(b"research-target-route-negative-delta", &[&header.encode()]);
        rows.insert(0, HistoryHeader { block, header });
        parent = block;
    }
    let ctx = CheckedBranchSchedule::from_parent_first(&p, parent, &rows).unwrap();
    assert_eq!(ctx.anchor().unwrap().parent_time(), 1200);
    assert_eq!(rows[0].header.timestamp, 1150);
    generate(&p, parent, &rows);
}

fn main() {
    let mut one = [0; 32];
    one[31] = 1;
    for seed in 10..18 {
        let policy = if seed <= 11 {
            Policy::FixedTarget
        } else {
            Policy::AnchoredAsert {
                activation_height: [1, 4, 16, 17, 31, 32][(seed - 12) as usize],
                half_life_seconds: 10 + (seed as u64) * 3,
            }
        };
        fixture(seed, policy, 16 + (seed % 3) as u64, 10, 1000, [16; 32], 70);
    }
    fixture(
        22,
        Policy::AnchoredAsert {
            activation_height: 33,
            half_life_seconds: 100,
        },
        16,
        1,
        u64::MAX - 10000,
        one,
        70,
    );
    fixture(
        23,
        Policy::AnchoredAsert {
            activation_height: 33,
            half_life_seconds: 100,
        },
        16,
        1,
        u64::MAX - 10000,
        [255; 32],
        70,
    );
    horizon();
    negative_delta();
}
