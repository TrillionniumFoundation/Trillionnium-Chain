//! Explicit read-only development comparison of the qualified GMCRPT01
//! projection. The ordinary CLI status and all owner/settlement paths remain
//! unchanged; no selected result grants admission or financial authority.
use super::{limits, GrowthWorkingSnapshot, Node};
use crate::{Error, Result};
use serde_json::{json, Value};
use std::collections::BTreeMap;

const SCHEMA: &str = "native-growth-mandatory-owner-capacity-observation-v1";
const NUMERIC: [&str; 11] = [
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
];
const FLAGS: [&str; 5] = [
    "due_record_counts_are_not_execution_counts",
    "counts_zero_amount_reward_rows",
    "same_block_execution_may_release_owners",
    "snapshot_only",
    "admission_authority",
];
const TRUTH: [u8; 5] = [1, 1, 1, 1, 0];
const MAX_FRAME_ROWS: usize = 65_536;

fn refusal() -> Error {
    Error::from("GROWTH_DEVELOPMENT_CAPACITY_REPORT_MISMATCH")
}

fn capacity_from_bytes(bytes: &[u8; 93]) -> Result<Value> {
    if bytes[88..] != TRUTH {
        return Err(refusal());
    }
    let mut report = json!({"schema": SCHEMA, "scope": "all-future-monetary-owners"});
    for (key, word) in NUMERIC.iter().zip(bytes[..88].chunks_exact(8)) {
        report[*key] = json!(u64::from_le_bytes(word.try_into().map_err(|_| refusal())?));
    }
    for (key, flag) in FLAGS.iter().zip(TRUTH) {
        report[*key] = json!(flag != 0);
    }
    Ok(report)
}

fn original_capacity_bytes(report: &Value) -> Result<[u8; 93]> {
    let mut bytes = [0u8; 93];
    for (key, word) in NUMERIC.iter().zip(bytes[..88].chunks_exact_mut(8)) {
        word.copy_from_slice(&report[*key].as_u64().ok_or_else(refusal)?.to_le_bytes());
    }
    bytes[88..].copy_from_slice(&TRUTH);
    if capacity_from_bytes(&bytes)? != *report {
        return Err(refusal());
    }
    Ok(bytes)
}

fn candidate_frame(snapshot: &GrowthWorkingSnapshot) -> Result<Vec<u8>> {
    // The existing Rust mandatory-owner check remains prior and authoritative.
    // Native receives only canonical owner indexes, kind and due height.
    let owners = limits::mandatory_owners(&snapshot.working)?;
    let owner_count = owners.len();
    let indexes = owners
        .iter()
        .enumerate()
        .map(|(i, owner)| (owner.as_str(), i))
        .collect::<BTreeMap<_, _>>();
    let mut frame = b"GMCRPT01".to_vec();
    frame.extend(snapshot.height.to_le_bytes());
    frame.extend(
        u64::try_from(owner_count)
            .map_err(|_| refusal())?
            .to_le_bytes(),
    );
    frame.extend(0u64.to_le_bytes());
    let mut count = 0usize;
    for (key, value) in &snapshot.working {
        let reward = key.starts_with("reward:");
        let escrow =
            (key.starts_with("task:") || key.starts_with("quota:") || key.starts_with("release:"))
                && value["remaining"].as_u64().ok_or_else(refusal)? > 0;
        if !reward && !escrow {
            continue;
        }
        if count == MAX_FRAME_ROWS {
            return Err(Error::from("GROWTH_DEVELOPMENT_CAPACITY_FRAME_LIMIT"));
        }
        let owner = value["owner"].as_str().ok_or_else(refusal)?;
        let index = indexes.get(owner).copied().ok_or_else(refusal)?;
        let due = value[if reward { "maturity" } else { "deadline" }]
            .as_u64()
            .ok_or_else(refusal)?;
        frame.extend([
            u8::from(reward),
            u8::try_from(index).map_err(|_| refusal())?,
        ]);
        frame.extend(due.to_le_bytes());
        count += 1;
    }
    frame[24..32].copy_from_slice(&(count as u64).to_le_bytes());
    Ok(frame)
}

fn outer_status(snapshot: &GrowthWorkingSnapshot, capacity: &Value) -> Value {
    json!({"schema":"native-growth-current-observation-v2","block":hex::encode(snapshot.block),
        "height":snapshot.height,"generation":snapshot.generation,"state_root":hex::encode(snapshot.commitment.id),
        "network":hex::encode(snapshot.commitment.network),"parameters":hex::encode(snapshot.commitment.parameters),
        "genesis":hex::encode(snapshot.commitment.genesis),"working_root":hex::encode(snapshot.commitment.working_root),
        "permanent_account_root":hex::encode(snapshot.commitment.permanent_account_root),
        "permanent_accounts":snapshot.commitment.permanent_account_count,"working_keys":snapshot.working.len(),
        "commitment":snapshot.commitment,"mandatory_owner_capacity":capacity})
}

impl Node {
    /// Compare a development-only candidate against an original ordinary status
    /// from the same already guarded immutable snapshot. The supplied report is
    /// an observation, never proof of funding or permission. This does not open,
    /// recover, alter or select a store, and it does not alter ordinary CLI status.
    /// A failed selected callback, absent original report or difference refuses;
    /// there is no fallback to claim qualification.
    pub fn development_growth_capacity_status_with(
        &self,
        original_status: &Value,
        candidate: impl FnOnce(&[u8]) -> Result<[u8; 93]>,
    ) -> Result<Value> {
        let snapshot = self.growth_current_working()?;
        let capacity = original_status
            .get("mandatory_owner_capacity")
            .ok_or_else(refusal)?;
        let original = original_capacity_bytes(capacity)?;
        if outer_status(&snapshot, capacity) != *original_status {
            return Err(refusal());
        }
        let frame = candidate_frame(&snapshot)?;
        let owner_count = u64::from_le_bytes(frame[16..24].try_into().map_err(|_| refusal())?);
        let next_height = snapshot.height.checked_add(1).ok_or("HEIGHT")?;
        let owner_limit = u64::try_from(limits::MAX_MANDATORY_OWNERS).map_err(|_| refusal())?;
        if capacity["owners"].as_u64() != Some(owner_count)
            || capacity["owner_limit"].as_u64() != Some(owner_limit)
            || capacity["unused_owner_slots_in_snapshot"].as_u64()
                != owner_limit.checked_sub(owner_count)
            || capacity["next_height"].as_u64() != Some(next_height)
        {
            return Err(refusal());
        }
        let selected = candidate(&frame)?;
        if selected != original {
            return Err(refusal());
        }
        let selected_status = outer_status(&snapshot, &capacity_from_bytes(&selected)?);
        if serde_json::to_vec(&selected_status)? != serde_json::to_vec(original_status)? {
            return Err(refusal());
        }
        Ok(selected_status)
    }
}
