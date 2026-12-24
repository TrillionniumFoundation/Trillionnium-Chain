// Exact original growth_cli::mandatory_capacity body is included verbatim
// by the harness. This test-only projected struct has only its two actually
// read fields, with original types. It is not a Node-custodied snapshot.
use crate::pon_executor::{growth as limits, Result, State};
use serde_json::{json, Value};
use std::{collections::BTreeSet, io::Write};

struct GrowthWorkingSnapshot {
    height: u64,
    working: State,
}
include!("hia_growth_capacity_original_body.rs");

fn owner(i: usize) -> String {
    format!("{i:064x}")
}
fn frame(snapshot: &GrowthWorkingSnapshot) -> Vec<u8> {
    // Original checked mandatory-owner set is the typed owner index source.
    // Native candidate does not validate, authorize or select monetary owners.
    let owners = limits::mandatory_owners(&snapshot.working).unwrap();
    let indexes = owners
        .iter()
        .enumerate()
        .map(|(i, o)| (o.as_str(), i as u8))
        .collect::<std::collections::BTreeMap<_, _>>();
    let mut rows = Vec::new();
    for (key, value) in &snapshot.working {
        let reward = key.starts_with("reward:");
        let escrow =
            (key.starts_with("task:") || key.starts_with("quota:") || key.starts_with("release:"))
                && value["remaining"].as_u64().unwrap() > 0;
        if !reward && !escrow {
            continue;
        }
        let index = indexes[value["owner"].as_str().unwrap()];
        let due = value[if reward { "maturity" } else { "deadline" }]
            .as_u64()
            .unwrap();
        rows.push((u8::from(reward), index, due));
    }
    let mut out = b"GMCRPT01".to_vec();
    for v in [snapshot.height, owners.len() as u64, rows.len() as u64] {
        out.extend(v.to_le_bytes());
    }
    for (kind, index, due) in rows {
        out.extend([kind, index]);
        out.extend(due.to_le_bytes());
    }
    out
}
fn report_bytes(report: &Value) -> Vec<u8> {
    assert_eq!(
        report["schema"],
        "native-growth-mandatory-owner-capacity-observation-v1"
    );
    assert_eq!(report["scope"], "all-future-monetary-owners");
    let mut out = Vec::new();
    for key in [
        "owner_limit",
        "owners",
        "escrow_owners",
        "reward_owners",
        "shared_owners",
        "unused_owner_slots_in_snapshot",
        "escrow_records",
        "reward_records",
        "next_height",
        "escrow_records_due_by_next_height",
        "reward_records_maturing_by_next_height",
    ] {
        out.extend(report[key].as_u64().unwrap().to_le_bytes());
    }
    for key in [
        "due_record_counts_are_not_execution_counts",
        "counts_zero_amount_reward_rows",
        "same_block_execution_may_release_owners",
        "snapshot_only",
        "admission_authority",
    ] {
        out.push(u8::from(report[key].as_bool().unwrap()));
    }
    assert_eq!(out.len(), 93);
    assert_eq!(&out[88..], &[1, 1, 1, 1, 0]);
    out
}
fn emit(file: &mut std::fs::File, snapshot: GrowthWorkingSnapshot) {
    let report = mandatory_capacity(&snapshot).unwrap();
    let input = frame(&snapshot);
    file.write_all(&(input.len() as u32).to_le_bytes()).unwrap();
    file.write_all(&input).unwrap();
    file.write_all(&report_bytes(&report)).unwrap();
}

#[test]
fn original_growth_capacity_report_reference() {
    let mut file =
        std::fs::File::create(std::env::var_os("TRNM_GROWTH_CAPACITY_CAPTURE").unwrap()).unwrap();
    file.write_all(b"GMREFV01").unwrap();
    for seed in 0..64usize {
        let height = match seed % 3 {
            0 => 0,
            1 => 100,
            _ => u64::MAX - 1,
        };
        let mut working = State::new();
        let count = seed % 33;
        for i in 0..count {
            let due = match (seed + i) % 3 {
                0 => height,
                1 => height + 1,
                _ => (height + 1).saturating_add(1),
            };
            if (seed + i) % 2 == 0 {
                working.insert(
                    format!("task:{i}"),
                    json!({"owner":owner(i),"remaining":1,"deadline":due}),
                );
            } else {
                working.insert(
                    format!("reward:{i}"),
                    json!({"owner":owner(i),"amount":0,"maturity":due}),
                );
            }
            if (seed + i) % 4 == 0 {
                working.insert(
                    format!("quota:{i}"),
                    json!({"owner":owner(i),"remaining":9,"deadline":due}),
                );
                working.insert(
                    format!("reward:extra:{i}"),
                    json!({"owner":owner(i),"amount":3,"maturity":due}),
                );
            }
            if (seed + i) % 5 == 0 {
                working.insert(
                    format!("release:{i}"),
                    json!({"owner":owner(i),"remaining":7,"deadline":due}),
                );
            }
        }
        // Original ignores these rows entirely; zero escrow is not an owner.
        working.insert(
            "task:zero".into(),
            json!({"owner":"not-a-monetary-owner","remaining":0}),
        );
        working.insert("unrelated:key".into(), json!(["synthetic", "ignored"]));
        emit(&mut file, GrowthWorkingSnapshot { height, working });
    }
    // Full bounded native row extent on synthetic typed working rows. This
    // is not a representation of an admitted/physically bounded Node snapshot.
    let mut working = State::new();
    for i in 0..65_536usize {
        if i % 2 == 0 {
            working.insert(
                format!("task:{i}"),
                json!({"owner":owner(i%32),"remaining":1,"deadline":i as u64}),
            );
        } else {
            working.insert(
                format!("reward:{i}"),
                json!({"owner":owner(i%32),"amount":0,"maturity":i as u64}),
            );
        }
    }
    emit(
        &mut file,
        GrowthWorkingSnapshot {
            height: 32_766,
            working,
        },
    );
    // Original refusals remain with the original typed state/owner guard.
    assert_eq!(
        mandatory_capacity(&GrowthWorkingSnapshot {
            height: u64::MAX,
            working: State::new()
        }),
        Err("HEIGHT")
    );
    let working = (0..33usize)
        .map(|i| {
            (
                format!("task:{i}"),
                json!({"owner":owner(i),"remaining":1,"deadline":0}),
            )
        })
        .collect();
    assert_eq!(
        mandatory_capacity(&GrowthWorkingSnapshot { height: 0, working }),
        Err("GROWTH_MANDATORY_CAPACITY")
    );
    for (key, value, expected) in [
        (
            "task:invalid",
            json!({"owner":"bad","remaining":1,"deadline":0}),
            "STATE",
        ),
        (
            "task:missing-deadline",
            json!({"owner":owner(0),"remaining":1}),
            "GROWTH_CAPACITY_OBSERVATION",
        ),
        (
            "reward:missing-maturity",
            json!({"owner":owner(0),"amount":0}),
            "GROWTH_CAPACITY_OBSERVATION",
        ),
    ] {
        let working = State::from([(key.into(), value)]);
        assert_eq!(
            mandatory_capacity(&GrowthWorkingSnapshot { height: 0, working }),
            Err(expected)
        );
    }
}
