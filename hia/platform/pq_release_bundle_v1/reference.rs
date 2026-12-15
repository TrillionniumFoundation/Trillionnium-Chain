//! Qualification caller for complete unmodified original public release APIs.
//! Only typed transport admission and result observation live in this program.
#![forbid(unsafe_code)]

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
    } else if row["kind"] == "accept" || row["kind"] == "bundle_accept" {
        Ok(PqReleaseEventV1::Release {
            metadata: metadata(&row["metadata"])?,
            signatures: signatures(&row["signatures"])?,
            observed_at: unsigned(row, "at")?,
        })
    } else {
        Err("unknown typed event".into())
    }
}

mod bundle_transport {
    use std::io;
    use trnm_release_bundle::{
        ArtifactEntryV0, BuildInputV0, BuilderProvenanceV0, Digest32V0, ExactSourceV0,
        ReleaseBundleV0, SbomPackageV0,
    };

    fn invalid(message: &str) -> io::Error {
        io::Error::new(io::ErrorKind::InvalidData, message)
    }

    fn span(raw: &[u8], start: usize, length: usize) -> io::Result<&[u8]> {
        let end = start
            .checked_add(length)
            .ok_or_else(|| invalid("fixture span overflows"))?;
        raw.get(start..end)
            .ok_or_else(|| invalid("fixture span exceeds its owner"))
    }

    fn u16_at(raw: &[u8], at: usize) -> io::Result<usize> {
        let bytes = span(raw, at, 2)?
            .try_into()
            .map_err(|_| invalid("fixture u16 width differs"))?;
        Ok(usize::from(u16::from_le_bytes(bytes)))
    }

    fn u64_at(raw: &[u8], at: usize) -> io::Result<u64> {
        let bytes = span(raw, at, 8)?
            .try_into()
            .map_err(|_| invalid("fixture u64 width differs"))?;
        Ok(u64::from_le_bytes(bytes))
    }

    fn count(raw: &[u8], at: usize) -> io::Result<usize> {
        usize::try_from(u64_at(raw, at)?)
            .map_err(|_| invalid("fixture count exceeds address width"))
    }

    fn end(start: usize, width: usize, rows: usize) -> io::Result<usize> {
        rows.checked_mul(width)
            .and_then(|bytes| start.checked_add(bytes))
            .ok_or_else(|| invalid("fixture roster extent overflows"))
    }

    fn field(raw: &[u8], length_at: usize, data_at: usize, capacity: usize) -> io::Result<Vec<u8>> {
        let length = u16_at(raw, length_at)?;
        if length > capacity {
            return Err(invalid("fixture text exceeds its physical slot"));
        }
        Ok(span(raw, data_at, length)?.to_vec())
    }

    fn digest(raw: &[u8], at: usize) -> io::Result<Digest32V0> {
        Ok(Digest32V0(
            span(raw, at, 32)?
                .try_into()
                .map_err(|_| invalid("fixture digest width differs"))?,
        ))
    }

    fn boolean(raw: &[u8], at: usize) -> io::Result<bool> {
        match span(raw, at, 1)?[0] {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(invalid("fixture Boolean is not typed")),
        }
    }

    type Required = Vec<(Vec<u8>, Vec<u8>)>;

    pub(super) fn decode(raw: &[u8]) -> io::Result<(ReleaseBundleV0, Required)> {
        if span(raw, 1067, 8)? != b"RBFULL01" {
            return Err(invalid("full-count fixture namespace differs"));
        }
        let art_count = count(raw, 1075)?;
        let pkg_count = count(raw, 1083)?;
        let key_count = count(raw, 1091)?;
        let input_count = count(raw, 1099)?;
        let art_begin = 1107;
        let pkg_begin = end(art_begin, 877, art_count)?;
        let key_begin = end(pkg_begin, 1351, pkg_count)?;
        let fixed = end(key_begin, 772, key_count)?;
        let input_begin = end(fixed, 320, 1)?;
        let full_end = end(input_begin, 578, input_count)?;
        if full_end != raw.len() {
            return Err(invalid("full-count fixture extent differs"));
        }
        let exact_source = ExactSourceV0 {
            repository_digest: digest(raw, 106)?,
            commit_digest: digest(raw, 138)?,
            tree_digest: digest(raw, 170)?,
            cargo_lock_digest: digest(raw, 202)?,
            toolchain_digest: digest(raw, 234)?,
            production_closure_digest: digest(raw, 266)?,
            dirty: boolean(raw, 298)?,
        };
        let artifacts = raw[art_begin..pkg_begin]
            .chunks_exact(877)
            .map(|row| {
                Ok(ArtifactEntryV0 {
                    logical_name: field(row, 0, 109, 512)?,
                    media_type: field(row, 2, 621, 256)?,
                    size_bytes: u64_at(row, 4)?,
                    content_digest: digest(row, 13)?,
                    executable: boolean(row, 12)?,
                    platform_digest: digest(row, 45)?,
                    source_path_digest: digest(row, 77)?,
                })
            })
            .collect::<io::Result<Vec<_>>>()?;
        let sbom_packages = raw[pkg_begin..key_begin]
            .chunks_exact(1351)
            .map(|row| {
                Ok(SbomPackageV0 {
                    package_name: field(row, 0, 71, 512)?,
                    package_version: field(row, 2, 583, 256)?,
                    source_digest: digest(row, 7)?,
                    package_checksum: digest(row, 39)?,
                    license_expression: field(row, 4, 839, 512)?,
                    direct_production_dependency: boolean(row, 6)?,
                })
            })
            .collect::<io::Result<Vec<_>>>()?;
        let required = raw[key_begin..fixed]
            .chunks_exact(772)
            .map(|row| Ok((field(row, 0, 4, 512)?, field(row, 2, 516, 256)?)))
            .collect::<io::Result<Vec<_>>>()?;
        let build_inputs = raw[input_begin..full_end]
            .chunks_exact(578)
            .map(|row| {
                Ok(BuildInputV0 {
                    logical_name: field(row, 0, 66, 512)?,
                    source_digest: digest(row, 2)?,
                    content_digest: digest(row, 34)?,
                })
            })
            .collect::<io::Result<Vec<_>>>()?;
        let provenance = BuilderProvenanceV0 {
            builder_identity_digest: digest(raw, fixed)?,
            workflow_digest: digest(raw, fixed + 32)?,
            run_identity_digest: digest(raw, fixed + 64)?,
            isolated_environment_digest: digest(raw, fixed + 96)?,
            exact_source_digest: digest(raw, fixed + 128)?,
            artifact_set_digest: digest(raw, fixed + 160)?,
            sbom_digest: digest(raw, fixed + 192)?,
            provenance_digest: digest(raw, fixed + 224)?,
            build_inputs,
        };
        let previous = digest(raw, fixed + 256)?;
        Ok((
            ReleaseBundleV0 {
                bundle_name: field(raw, 0, 299, 512)?,
                release_version: field(raw, 2, 811, 256)?,
                protocol_digest: digest(raw, 10)?,
                exact_source,
                artifacts,
                sbom_packages,
                provenance,
                previous_bundle_digest: (previous != Digest32V0([0; 32])).then_some(previous),
                signer_identity_digest: digest(raw, 42)?,
                signature_digest: digest(raw, 74)?,
                bundle_digest: digest(raw, fixed + 288)?,
            },
            required,
        ))
    }
}

fn release_projection(value: &trnm_release_bundle::pq_release::VerifiedPqReleaseV1) -> [u8; 80] {
    let mut raw = [0_u8; 80];
    raw[0] = value.role() as u8;
    raw[8..16].copy_from_slice(&value.version().to_le_bytes());
    raw[16..48].copy_from_slice(&value.content());
    raw[48..80].copy_from_slice(&value.checkpoint());
    raw
}

fn pair_projection(
    bundle: &trnm_release_bundle::VerifiedReleaseBundleV0,
    release: &trnm_release_bundle::pq_release::VerifiedPqReleaseV1,
) -> [u8; 248] {
    let mut raw = [0_u8; 248];
    raw[0..32].copy_from_slice(&bundle.bundle_digest.0);
    raw[32..64].copy_from_slice(&bundle.exact_source_digest.0);
    raw[64..96].copy_from_slice(&bundle.artifact_set_digest.0);
    raw[96..128].copy_from_slice(&bundle.sbom_digest.0);
    raw[128..160].copy_from_slice(&bundle.provenance_digest.0);
    raw[160..164].copy_from_slice(&bundle.artifact_count.to_le_bytes());
    raw[164..168].copy_from_slice(&bundle.package_count.to_le_bytes());
    raw[168..248].copy_from_slice(&release_projection(release));
    raw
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
    if row["kind"] == "accept" || row["kind"] == "rotate" || row["kind"] == "bundle_accept" {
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
    } else if row["kind"] == "bundle_accept" {
        let candidate = metadata(&row["metadata"])?;
        let message = hex::encode(candidate.signing_message());
        let (bundle, required) = bundle_transport::decode(&bytes(row, "bundle_wire")?)
            .map_err(|value| value.to_string())?;
        let observed = match owner.accept_bundle(
            &bundle,
            &required,
            &candidate,
            &signatures(&row["signatures"])?,
            unsigned(row, "at")?,
        ) {
            Err(value) => error(value),
            Ok((verified_bundle, release)) => json!({
                "role": release.role() as u8,
                "version": release.version(),
                "content": hex::encode(release.content()),
                "checkpoint": hex::encode(release.checkpoint()),
                "projection": hex::encode(pair_projection(&verified_bundle, &release))
            }),
        };
        Ok(json!({"id":row["id"], "message":message, "result":observed, "state":snapshot(owner)}))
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
                "content":hex::encode(value.content()), "checkpoint":hex::encode(value.checkpoint()),
                "projection":hex::encode(release_projection(&value))}),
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
