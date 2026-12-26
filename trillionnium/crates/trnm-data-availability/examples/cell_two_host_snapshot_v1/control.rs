//! Bounded out-of-band test-controller metadata, pinned before any TCP work.
use super::*;
use serde::{Deserialize, Serialize};

pub(super) const CONTROL_MAX: u64 = 65_536;

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ContextWire {
    family: String,
    base: [u8; 32],
    parent: [u8; 32],
    tokenizer: [u8; 32],
    layout: [u8; 32],
    runtime: [u8; 32],
}

impl From<&CellContextV1> for ContextWire {
    fn from(value: &CellContextV1) -> Self {
        Self {
            family: value.family.clone(),
            base: value.base,
            parent: value.parent,
            tokenizer: value.tokenizer,
            layout: value.layout,
            runtime: value.runtime,
        }
    }
}

impl ContextWire {
    fn context(&self) -> CellContextV1 {
        CellContextV1 {
            family: self.family.clone(),
            base: self.base,
            parent: self.parent,
            tokenizer: self.tokenizer,
            layout: self.layout,
            runtime: self.runtime,
        }
    }
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct OwnerWire {
    closure: [u8; 32],
    context: ContextWire,
    generation: u64,
    loader_profile: [u8; 32],
    roles: Vec<u8>,
    max_payload_bytes: u64,
    max_chunks: u64,
}

impl OwnerWire {
    pub(super) fn from_owner(owner: &CellLoaderContextV1) -> Self {
        Self {
            closure: owner.closure_id,
            context: ContextWire::from(&owner.context),
            generation: owner.selected_generation,
            loader_profile: owner.loader_profile,
            roles: owner
                .required_roles
                .iter()
                .map(|role| match role {
                    CellFileRoleV1::Base => 0,
                    CellFileRoleV1::Configuration => 1,
                    CellFileRoleV1::Tokenizer => 2,
                    _ => unreachable!("the fixed ordinary fixture has only three data roles"),
                })
                .collect(),
            max_payload_bytes: owner.max_payload_bytes,
            max_chunks: owner.max_chunks,
        }
    }

    fn owner(&self) -> Result<CellLoaderContextV1> {
        ensure(self.roles.len() <= 3, "controller role count")?;
        let roles = self
            .roles
            .iter()
            .map(|role| match role {
                0 => Ok(CellFileRoleV1::Base),
                1 => Ok(CellFileRoleV1::Configuration),
                2 => Ok(CellFileRoleV1::Tokenizer),
                _ => Err(failure("controller role")),
            })
            .collect::<Result<Vec<_>>>()?;
        ensure(
            self.max_payload_bytes <= LOCAL_BYTES && self.max_chunks <= LOCAL_CHUNKS,
            "controller finite local bounds",
        )?;
        Ok(CellLoaderContextV1 {
            closure_id: self.closure,
            context: self.context.context(),
            selected_generation: self.generation,
            loader_profile: self.loader_profile,
            required_roles: roles,
            max_payload_bytes: self.max_payload_bytes,
            max_chunks: self.max_chunks,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct MappingWire {
    pub manifest: [u8; 32],
    pub mapping: [u8; 32],
    pub bytes_hex: String,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Control {
    pub schema: String,
    pub snapshot_pin: String,
    pub version_pin: String,
    pub plan_pin: String,
    pub composition_profile: [u8; 32],
    pub model: OwnerWire,
    pub environment: OwnerWire,
    pub snapshot_hex: String,
    pub mappings: Vec<MappingWire>,
}

pub(super) struct Loaded {
    pub control_pin: [u8; 32],
    pub snapshot_pin: [u8; 64],
    pub version_pin: [u8; 64],
    pub plan_pin: [u8; 64],
    pub composition_profile: [u8; 32],
    pub model: CellLoaderContextV1,
    pub environment: CellLoaderContextV1,
    pub snapshot: CellReleaseSnapshotV1,
    pub plan: CellBep52ReleasePlanV2,
}

impl Loaded {
    pub fn expected(&self) -> CellReleaseSnapshotLoaderContextV1<'_> {
        CellReleaseSnapshotLoaderContextV1 {
            snapshot: self.snapshot_pin,
            composition_profile: self.composition_profile,
            version: CellVersionLoaderContextV1 {
                commitment: self.version_pin,
                model: &self.model,
                environment: &self.environment,
            },
        }
    }
}

pub(super) fn array<const N: usize>(text: &str) -> Result<[u8; N]> {
    ensure(text.len() == 2 * N, "fixed controller pin length")?;
    let bytes = hex::decode(text)?;
    ensure(hex::encode(&bytes) == text, "canonical lower-case pin")?;
    bytes
        .try_into()
        .map_err(|_| failure("controller pin shape"))
}

pub(super) fn read_pinned(path: &Path, expected: [u8; 32], maximum: u64) -> Result<Vec<u8>> {
    ensure(expected != [0; 32], "independent controller pin required")?;
    let mut bytes = Vec::new();
    File::open(path)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)?;
    ensure(bytes.len() as u64 <= maximum, "bounded control input")?;
    ensure(
        <[u8; 32]>::from(Sha256::digest(&bytes)) == expected,
        "controller bytes pin",
    )?;
    Ok(bytes)
}

pub(super) fn load(path: &Path, pin: [u8; 32]) -> Result<Loaded> {
    let bytes = read_pinned(path, pin, CONTROL_MAX)?;
    let control: Control = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&control)? == bytes,
        "canonical controller metadata",
    )?;
    ensure(
        control.schema == "trnm-twohost-dense-controller-v1",
        "controller profile",
    )?;
    ensure(control.mappings.len() == 4, "fixed four-member transport")?;
    let snapshot_pin = array(&control.snapshot_pin)?;
    let version_pin = array(&control.version_pin)?;
    let plan_pin = array(&control.plan_pin)?;
    let model = control.model.owner()?;
    let environment = control.environment.owner()?;
    let snapshot =
        CellReleaseSnapshotV1::decode_pinned(&hex::decode(&control.snapshot_hex)?, snapshot_pin)?;
    let expected = CellReleaseSnapshotLoaderContextV1 {
        snapshot: snapshot_pin,
        composition_profile: control.composition_profile,
        version: CellVersionLoaderContextV1 {
            commitment: version_pin,
            model: &model,
            environment: &environment,
        },
    };
    snapshot.verify_for_loader(&expected)?;
    ensure(
        snapshot.version().manifests().len() == 4,
        "complete controller membership",
    )?;
    let bindings = snapshot
        .version()
        .manifests()
        .iter()
        .zip(&control.mappings)
        .map(|(manifest, mapping)| {
            ensure(
                manifest.id() == mapping.manifest,
                "canonical mapping membership",
            )?;
            Ok(CellBep52StorageBindingV2::from_pinned_mapping(
                manifest,
                mapping.manifest,
                manifest.context(),
                mapping.mapping,
                &hex::decode(&mapping.bytes_hex)?,
            )?)
        })
        .collect::<Result<Vec<_>>>()?;
    let plan =
        CellBep52ReleasePlanV2::new(snapshot.version().clone(), &expected.version, bindings)?;
    ensure(
        plan.commitment() == plan_pin,
        "independent complete transport pin",
    )?;
    ensure(
        plan.payload_bytes() <= LOCAL_BYTES && plan.chunks() <= LOCAL_CHUNKS,
        "fixed bounded ordinary fixture",
    )?;
    Ok(Loaded {
        control_pin: pin,
        snapshot_pin,
        version_pin,
        plan_pin,
        composition_profile: control.composition_profile,
        model,
        environment,
        snapshot,
        plan,
    })
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Endpoints {
    pub schema: String,
    pub run_id: String,
    pub control_sha256: String,
    pub members: Vec<String>,
}

pub(super) fn endpoints(
    path: &Path,
    pin: [u8; 32],
    loaded: &Loaded,
    run_id: &str,
    source: Ipv4Addr,
) -> Result<Vec<SocketAddr>> {
    let bytes = read_pinned(path, pin, 4096)?;
    let value: Endpoints = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes,
        "canonical endpoint metadata",
    )?;
    ensure(
        value.schema == "trnm-twohost-dense-endpoints-v1"
            && value.run_id == run_id
            && value.control_sha256 == hex::encode(loaded.control_pin)
            && value.members.len() == loaded.plan.bindings().len(),
        "exact endpoint controller context",
    )?;
    let values = value
        .members
        .iter()
        .map(|text| text.parse::<SocketAddr>().map_err(Into::into))
        .collect::<Result<Vec<_>>>()?;
    ensure(
        values.iter().enumerate().all(|(index, address)| {
            address.ip() == IpAddr::V4(source)
                && address.port() != 0
                && !values[..index].contains(address)
        }),
        "exact source endpoints",
    )?;
    Ok(values)
}
