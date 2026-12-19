//! Qualification caller for complete unmodified original public release APIs.
//! Only typed transport admission and result observation live in this program.
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::io::{self, BufRead, Write};
use trnm_release_bundle::pq_release::{
    PqReleaseAuthorityV1, PqReleaseErrorV1, PqReleaseEventV1, PqReleaseMetadataV1,
    PqReleaseRoleKeysV1, PqReleaseRoleV1, PqReleaseRootV1, PqReleaseSignatureV1,
};
const ROLES: [PqReleaseRoleV1; 4] = [
    PqReleaseRoleV1::NodeSoftware,
    PqReleaseRoleV1::ProtocolConfiguration,
    PqReleaseRoleV1::CellManifest,
    PqReleaseRoleV1::CellActivation,
];
fn take<'a>(raw: &'a [u8], at: &mut usize, length: usize) -> Result<&'a [u8], String> {
    let end = at.checked_add(length).ok_or("transport overflow")?;
    let result = raw.get(*at..end).ok_or("truncated typed root")?;
    *at = end;
    Ok(result)
}
fn number(raw: &[u8], at: &mut usize) -> Result<u64, String> {
    Ok(u64::from_le_bytes(
        take(raw, at, 8)?.try_into().map_err(|_| "integer width")?,
    ))
}
fn role_keys(raw: &[u8], at: &mut usize) -> Result<PqReleaseRoleKeysV1, String> {
    let threshold = u16::from_le_bytes(
        take(raw, at, 2)?
            .try_into()
            .map_err(|_| "threshold width")?,
    );
    let count = number(raw, at)?;
    let mut keys = BTreeMap::new();
    let mut previous: Option<[u8; 32]> = None;
    for _ in 0..count {
        let id: [u8; 32] = take(raw, at, 32)?.try_into().map_err(|_| "key ID width")?;
        if previous.is_some_and(|value| value >= id) {
            return Err("noncanonical typed key map".into());
        }
        let size = usize::try_from(number(raw, at)?).map_err(|_| "SPKI extent")?;
        keys.insert(id, take(raw, at, size)?.to_vec());
        previous = Some(id);
    }
    Ok(PqReleaseRoleKeysV1 { threshold, keys })
}
fn root(raw: &[u8]) -> Result<PqReleaseRootV1, String> {
    let mut at = 0;
    if take(raw, &mut at, 8)? != b"RLPROOT1" {
        return Err("wrong typed transport".into());
    }
    let network_id = take(raw, &mut at, 32)?.try_into().map_err(|_| "network")?;
    let generation = number(raw, &mut at)?;
    let expires_at = number(raw, &mut at)?;
    let previous_root_digest = take(raw, &mut at, 32)?.try_into().map_err(|_| "previous")?;
    let offline_root = role_keys(raw, &mut at)?;
    let count = number(raw, &mut at)?;
    if count > 4 {
        return Err("typed role map".into());
    }
    let mut roles = BTreeMap::new();
    let mut previous = 0;
    for _ in 0..count {
        let tag = take(raw, &mut at, 1)?[0];
        if tag <= previous || tag > 4 {
            return Err("noncanonical typed roles".into());
        }
        roles.insert(ROLES[usize::from(tag - 1)], role_keys(raw, &mut at)?);
        previous = tag;
    }
    if at != raw.len() {
        return Err("trailing typed root data".into());
    }
    Ok(PqReleaseRootV1 {
        network_id,
        generation,
        expires_at,
        previous_root_digest,
        offline_root,
        roles,
    })
}
fn bytes(row: &Value, key: &str) -> Result<Vec<u8>, String> {
    hex::decode(row[key].as_str().ok_or("missing hex field")?).map_err(|error| error.to_string())
}
fn error(error: PqReleaseErrorV1) -> Value {
    json!({"error":format!("{error:?}"),"display":error.to_string()})
}
fn digest(row: &Value, key: &str) -> Result<[u8; 32], String> {
    bytes(row, key)?
        .try_into()
        .map_err(|_| "digest width".into())
}
fn role(value: &Value) -> Result<PqReleaseRoleV1, String> {
    let value = value.as_u64().ok_or("role number")?;
    if !(1..=4).contains(&value) {
        return Err("role value".into());
    }
    Ok(ROLES[usize::try_from(value - 1).map_err(|_| "role width")?])
}
fn unsigned(row: &Value, key: &str) -> Result<u64, String> {
    row[key]
        .as_u64()
        .ok_or_else(|| "missing unsigned field: ".to_string() + key)
}
fn metadata(row: &Value) -> Result<PqReleaseMetadataV1, String> {
    Ok(PqReleaseMetadataV1 {
        network_id: digest(row, "network")?,
        role: role(&row["role"])?,
        root_generation: unsigned(row, "generation")?,
        role_version: unsigned(row, "version")?,
        expires_at: unsigned(row, "expiry")?,
        expected_checkpoint: digest(row, "checkpoint")?,
        previous_content: if row["previous"].is_null() {
            None
        } else {
            Some(digest(row, "previous")?)
        },
        content: digest(row, "content")?,
        approved_content_rollback: row["rollback"].as_bool().ok_or("rollback Boolean")?,
    })
}
fn snapshot(owner: &PqReleaseAuthorityV1) -> Value {
    json!({
        "root_digest":hex::encode(owner.root_digest()),
        "checkpoint":hex::encode(owner.checkpoint()),
        "generation":owner.root_generation(),
        "versions":ROLES.map(|role| owner.role_version(role)),
        "current":ROLES.map(|role| owner.current_content(role).map(hex::encode))
    })
}
fn signatures(rows: &Value) -> Result<Vec<PqReleaseSignatureV1>, String> {
    rows.as_array()
        .ok_or("signature rows")?
        .iter()
        .map(|value| {
            Ok(PqReleaseSignatureV1 {
                key_id: digest(value, "key_id")?,
                signature: bytes(value, "signature")?,
            })
        })
        .collect()
}
fn event(row: &Value) -> Result<PqReleaseEventV1, String> {
    if row["kind"] == "rotate" {
        Ok(PqReleaseEventV1::RootRotation {
            root: root(&bytes(row, "root")?)?,
            old_signatures: signatures(&row["old_signatures"])?,
            new_signatures: signatures(&row["new_signatures"])?,
            observed_at: unsigned(row, "at")?,
        })
    } else if row["kind"] == "accept" {
        Ok(PqReleaseEventV1::Release {
            metadata: metadata(&row["metadata"])?,
            signatures: signatures(&row["signatures"])?,
            observed_at: unsigned(row, "at")?,
        })
    } else {
        Err("unknown typed event".into())
    }
}
fn observe(
    row: &Value,
    owner: &mut Option<PqReleaseAuthorityV1>,
    journal: &mut BTreeMap<String, Value>,
) -> Result<Value, String> {
    if row["kind"] == "reset" {
        let next = PqReleaseAuthorityV1::bootstrap_pinned(
            root(&bytes(row, "root")?)?,
            digest(row, "pin")?,
            unsigned(row, "at")?,
        )
        .map_err(|value| format!("invalid root fixture: {value}"))?;
        *owner = Some(next);
        return Ok(
            json!({"id":row["id"], "state":snapshot(owner.as_ref().ok_or("missing owner")?)}),
        );
    }
    if row["kind"] == "recover" {
        let mut events = row["events"]
            .as_array()
            .ok_or("event references")?
            .iter()
            .map(|id| {
                let id = id.as_str().ok_or("event name")?;
                event(journal.get(id).ok_or("missing typed event")?)
            })
            .collect::<Result<Vec<_>, String>>()?;
        if let Some(overrides) = row.get("overrides") {
            for change in overrides.as_array().ok_or("typed event changes")? {
                let index =
                    usize::try_from(unsigned(change, "index")?).map_err(|_| "event index")?;
                let at = unsigned(change, "at")?;
                match events.get_mut(index).ok_or("event index outside array")? {
                    PqReleaseEventV1::RootRotation { observed_at, .. }
                    | PqReleaseEventV1::Release { observed_at, .. } => *observed_at = at,
                }
            }
        }
        let recovered = PqReleaseAuthorityV1::recover_pinned(
            root(&bytes(row, "root")?)?,
            digest(row, "pin")?,
            unsigned(row, "at")?,
            &events,
            digest(row, "checkpoint")?,
        );
        let observed = match recovered {
            Err(value) => error(value),
            Ok(value) => {
                let result = json!({"state":snapshot(&value)});
                if row["install"].as_bool().ok_or("install Boolean")? {
                    *owner = Some(value);
                }
                result
            }
        };
        return Ok(json!({"id":row["id"], "result":observed,
                         "state":snapshot(owner.as_ref().ok_or("missing owner")?)}));
    }
    if row["kind"] == "accept" || row["kind"] == "rotate" {
        let id = row["id"].as_str().ok_or("event ID")?.to_owned();
        if journal.insert(id, row.clone()).is_some() {
            return Err("duplicate event ID".into());
        }
    }
    let owner = owner.as_mut().ok_or("operation without owner")?;
    if row["kind"] == "rotate" {
        let observed = match owner.rotate_root(
            root(&bytes(row, "root")?)?,
            &signatures(&row["old_signatures"])?,
            &signatures(&row["new_signatures"])?,
            unsigned(row, "at")?,
        ) {
            Ok(value) => json!({"checkpoint":hex::encode(value)}),
            Err(value) => error(value),
        };
        Ok(json!({"id":row["id"], "result":observed, "state":snapshot(owner)}))
    } else if row["kind"] == "accept" {
        let candidate = metadata(&row["metadata"])?;
        let message = hex::encode(candidate.signing_message());
        let observed = match owner.accept(
            &candidate,
            &signatures(&row["signatures"])?,
            unsigned(row, "at")?,
        ) {
            Err(value) => error(value),
            Ok(value) => json!({"role":value.role() as u8, "version":value.version(),
                "content":hex::encode(value.content()), "checkpoint":hex::encode(value.checkpoint())}),
        };
        Ok(json!({"id":row["id"], "message":message, "result":observed, "state":snapshot(owner)}))
    } else if row["kind"] == "check" {
        let observed = match owner.check_current(
            role(&row["role"])?,
            digest(row, "content")?,
            digest(row, "checkpoint")?,
            unsigned(row, "at")?,
        ) {
            Ok(()) => json!({"ok":true}),
            Err(value) => error(value),
        };
        Ok(json!({"id":row["id"], "result":observed, "state":snapshot(owner)}))
    } else {
        Err("unknown observation operation".into())
    }
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut output = stdout.lock();
    let mut owner = None;
    let mut journal = BTreeMap::new();
    for line in stdin.lock().lines() {
        let row: Value = serde_json::from_str(&line?)?;
        serde_json::to_writer(&mut output, &observe(&row, &mut owner, &mut journal)?)?;
        writeln!(output)?;
        output.flush()?;
    }
    Ok(())
}
