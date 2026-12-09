//! Qualification caller for complete unmodified original public release APIs.
//! Only typed transport admission and result observation live in this program.
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::io::{self, BufRead, Write};
use trnm_release_bundle::pq_release::{
    PqInitialRootKeyMaterialV1, PqReleaseAuthorityV1, PqReleaseErrorV1, PqReleaseRoleKeysV1,
    PqReleaseRoleV1, PqReleaseRootV1,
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
fn authority(result: Result<PqReleaseAuthorityV1, PqReleaseErrorV1>) -> Value {
    match result {
        Err(value) => error(value),
        Ok(owner) => json!({
            "root_digest":hex::encode(owner.root_digest()),
            "checkpoint":hex::encode(owner.checkpoint()),
            "generation":owner.root_generation(),
            "role_versions":ROLES.map(|role|owner.role_version(role)),
            "current_contents":ROLES.map(|role|owner.current_content(role).map(hex::encode))
        }),
    }
}
fn observe(row: &Value) -> Result<Value, String> {
    let candidate = root(&bytes(row, "root")?)?;
    let pin: [u8; 32] = bytes(row, "pin")?.try_into().map_err(|_| "pin width")?;
    let at = row["at"].as_u64().ok_or("missing time")?;
    let base = root(&bytes(row, "base")?)?;
    let base_pin: [u8; 32] = bytes(row, "base_pin")?.try_into().map_err(|_| "base pin")?;
    let base_at = row["base_at"].as_u64().ok_or("base time")?;
    let message = match candidate.signing_message() {
        Ok(value) => json!({"ok":hex::encode(value)}),
        Err(value) => error(value),
    };
    let digest = match candidate.digest() {
        Ok(value) => json!({"ok":hex::encode(value)}),
        Err(value) => error(value),
    };
    let prepared = match PqInitialRootKeyMaterialV1::prepare_pinned(candidate.clone(), pin, at) {
        Ok(material) => json!({"ok":true,"matches":material.matches_root(&candidate,pin)}),
        Err(value) => error(value),
    };
    let direct = PqReleaseAuthorityV1::bootstrap_pinned(candidate.clone(), pin, at);
    let material = PqInitialRootKeyMaterialV1::prepare_pinned(base, base_pin, base_at)
        .map_err(|value| format!("invalid baseline fixture: {value}"))?;
    let matches = material.matches_root(&candidate, pin);
    let shared =
        PqReleaseAuthorityV1::bootstrap_pinned_with_material(candidate.clone(), pin, at, &material);
    drop(material);
    drop(candidate);
    Ok(json!({
        "id":row["id"],"message":message,"digest":digest,"prepared":prepared,
        "direct":authority(direct),"matches_base":matches,"with_material":authority(shared)
    }))
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut output = stdout.lock();
    for line in stdin.lock().lines() {
        let row: Value = serde_json::from_str(&line?)?;
        serde_json::to_writer(&mut output, &observe(&row)?)?;
        writeln!(output)?;
        output.flush()?;
    }
    Ok(())
}
