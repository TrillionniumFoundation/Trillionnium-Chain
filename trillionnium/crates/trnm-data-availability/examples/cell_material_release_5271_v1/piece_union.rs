//! Opt-in finite partial-piece roster for the same complete material version.
use super::*;
use std::collections::BTreeSet;

#[path = "piece_union/source.rs"]
mod source;
#[cfg(test)]
#[path = "piece_union/tests.rs"]
mod tests;

pub(super) const PROFILE: &str = "smollm2-135m-base-lora-5271-complete-piece-union-v1";
const PLAN_SCHEMA: &str = "trnm-cell-complete-piece-union-plan-v1";
const READY_SCHEMA: &str = "trnm-cell-complete-piece-union-source-ready-v1";
const ENDPOINT_SCHEMA: &str = "trnm-cell-complete-piece-union-endpoints-v1";
const CONTROL_SHA: &str = "22ed5087acaabac3b5d14926e7c29bf748d06c953ca8edaca3a8705372eb0752";
pub(super) const MEMBERS: usize = 15;
pub(super) const SPLIT_MEMBER: usize = 1;
pub(super) const CONNECTIONS: u64 = 16;
const SPLIT_PIECES: u32 = 65;
const TOTAL_CHUNKS: u64 = 79;
const TOTAL_BYTES: u64 = 272_150_925;
const SOURCE_BYTES: [u64; 2] = [134_842_824, 137_308_101];
const SOURCE_CHUNKS: [u64; 2] = [33, 46];

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct MemberSelection {
    member: usize,
    pieces: Vec<u32>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SourceSpec {
    source_id: usize,
    bind_ip: String,
    members: Vec<MemberSelection>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct PiecePlan {
    schema: String,
    version: u32,
    run: String,
    control_sha256: String,
    receiver_ip: String,
    sources: [SourceSpec; 2],
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct MemberEndpoint {
    member: usize,
    manifest: String,
    pieces: Vec<u32>,
    address: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SourceReady {
    schema: String,
    version: u32,
    run: String,
    control_sha256: String,
    piece_plan_sha256: String,
    source_id: usize,
    source_operation: String,
    pid: u32,
    members: Vec<MemberEndpoint>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Endpoints {
    schema: String,
    version: u32,
    piece_plan_sha256: String,
    sources: [SourceReady; 2],
}

fn expected_members(source_id: usize) -> Result<Vec<MemberSelection>> {
    match source_id {
        0 => Ok(vec![MemberSelection {
            member: SPLIT_MEMBER,
            pieces: (0..SPLIT_PIECES).step_by(2).collect(),
        }]),
        1 => Ok((0..MEMBERS)
            .map(|member| MemberSelection {
                member,
                pieces: if member == SPLIT_MEMBER {
                    (1..SPLIT_PIECES).step_by(2).collect()
                } else {
                    vec![0]
                },
            })
            .collect()),
        _ => Err("finite piece-union source identity".into()),
    }
}

fn operation_id(plan: &PiecePlan, plan_pin: [u8; 32], source: Option<usize>) -> Result<[u8; 32]> {
    let mut role = b"complete-piece-union-v1\0".to_vec();
    role.push(match source {
        Some(0) => 0,
        Some(1) => 1,
        None => 2,
        _ => return Err("finite piece-union source identity".into()),
    });
    role.extend(plan_pin);
    operation(&plan.run, pin(&plan.control_sha256)?, &role)
}

fn validate_plan(plan: &PiecePlan, control_sha: [u8; 32], member_count: usize) -> Result<()> {
    ensure(
        plan.schema == PLAN_SCHEMA
            && plan.version == 1
            && plan.control_sha256 == CONTROL_SHA
            && plan.control_sha256 == hex::encode(control_sha)
            && member_count == MEMBERS,
        "exact complete-piece union context",
    )?;
    operation_id(plan, [0; 32], None)?;
    let receiver = private_ip(&plan.receiver_ip)?;
    ensure(
        receiver.is_private() && receiver.to_string() == plan.receiver_ip,
        "canonical private receiver IP",
    )?;
    let mut addresses = BTreeSet::from([receiver]);
    for (source_id, source) in plan.sources.iter().enumerate() {
        let bind = private_ip(&source.bind_ip)?;
        ensure(
            bind.is_private()
                && bind.to_string() == source.bind_ip
                && addresses.insert(bind)
                && source.source_id == source_id
                && source.members == expected_members(source_id)?,
            "exact complementary original-piece roster and three distinct configured private IPs",
        )?;
    }
    Ok(())
}

fn load_plan(
    args: &BTreeMap<String, String>,
    control: &plan::Control,
) -> Result<(PiecePlan, [u8; 32])> {
    let expected = pin(&args["--piece-plan-sha256"])?;
    let bytes = bytes_pinned(Path::new(&args["--piece-plan"]), expected, 65536)?;
    let value: PiecePlan = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes,
        "canonical piece plan bytes",
    )?;
    let transport = control.successor.plan.transport();
    validate_plan(&value, control.sha, transport.bindings().len())?;
    ensure(
        transport.payload_bytes() == TOTAL_BYTES && transport.chunks() == TOTAL_CHUNKS,
        "exact existing complete material shape",
    )?;
    let mut identities = BTreeSet::new();
    for (index, binding) in transport.bindings().iter().enumerate() {
        ensure(
            binding.manifest().chunks().len()
                == if index == SPLIT_MEMBER {
                    SPLIT_PIECES as usize
                } else {
                    1
                },
            "fixed original member piece counts",
        )?;
        for chunk in binding.manifest().chunks() {
            ensure(
                identities.insert(chunk.sha256),
                "distinct original physical chunk identities",
            )?;
        }
    }
    for source in &value.sources {
        let bytes: u64 = source
            .members
            .iter()
            .flat_map(|selection| {
                selection.pieces.iter().map(move |&piece| {
                    u64::from(
                        transport.bindings()[selection.member].manifest().chunks()[piece as usize]
                            .size,
                    )
                })
            })
            .sum();
        let chunks: u64 = source
            .members
            .iter()
            .map(|selection| selection.pieces.len() as u64)
            .sum();
        ensure(
            bytes == SOURCE_BYTES[source.source_id] && chunks == SOURCE_CHUNKS[source.source_id],
            "fixed source physical piece bytes and count",
        )?;
    }
    Ok((value, expected))
}

fn shard(args: &BTreeMap<String, String>) -> Result<usize> {
    match args["--shard"].as_str() {
        "0" => Ok(0),
        "1" => Ok(1),
        _ => Err("exact shard 0 or 1".into()),
    }
}

fn validate_endpoints(
    value: &Endpoints,
    plan: &PiecePlan,
    plan_pin: [u8; 32],
    manifests: &[String],
) -> Result<BTreeMap<usize, Vec<SocketAddr>>> {
    ensure(
        value.schema == ENDPOINT_SCHEMA
            && value.version == 1
            && value.piece_plan_sha256 == hex::encode(plan_pin)
            && manifests.len() == MEMBERS,
        "exact piece endpoint namespace and plan pin",
    )?;
    let mut addresses: BTreeMap<usize, Vec<SocketAddr>> = BTreeMap::new();
    let mut unique = BTreeSet::new();
    for (source_id, ready) in value.sources.iter().enumerate() {
        let source = &plan.sources[source_id];
        ensure(
            ready.schema == READY_SCHEMA
                && ready.version == 1
                && ready.run == plan.run
                && ready.control_sha256 == plan.control_sha256
                && ready.piece_plan_sha256 == hex::encode(plan_pin)
                && ready.source_id == source_id
                && ready.pid > 1
                && ready.source_operation
                    == hex::encode(operation_id(plan, plan_pin, Some(source_id))?)
                && ready.members.len() == source.members.len(),
            "exact independently pinned partial source-ready context",
        )?;
        for (row, selection) in ready.members.iter().zip(&source.members) {
            let address: SocketAddr = row.address.parse()?;
            ensure(
                row.member == selection.member
                    && row.pieces == selection.pieces
                    && manifests.get(row.member) == Some(&row.manifest)
                    && address.ip() == IpAddr::V4(private_ip(&source.bind_ip)?)
                    && address.port() != 0
                    && address.to_string() == row.address
                    && unique.insert(address),
                "exact source address, manifest and original-piece selection",
            )?;
            addresses.entry(row.member).or_default().push(address);
        }
    }
    ensure(
        addresses.len() == MEMBERS
            && unique.len() as u64 == CONNECTIONS
            && addresses
                .iter()
                .all(|(&index, peers)| peers.len() == if index == SPLIT_MEMBER { 2 } else { 1 }),
        "one exact two-peer member and fourteen single-peer members",
    )?;
    Ok(addresses)
}

pub(super) fn partition(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    source::partition(args, deadline)
}

pub(super) fn serve(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    source::serve(args, deadline)
}

pub(super) fn fetch(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let control = run::load(args)?;
    let (plan, plan_pin) = load_plan(args, &control)?;
    let bytes = bytes_pinned(
        Path::new(&args["--endpoints"]),
        pin(&args["--endpoints-sha256"])?,
        65536,
    )?;
    let value: Endpoints = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes,
        "canonical piece endpoint bytes",
    )?;
    let manifests: Vec<_> = control
        .successor
        .plan
        .transport()
        .bindings()
        .iter()
        .map(|binding| hex::encode(binding.manifest_id()))
        .collect();
    let addresses = validate_endpoints(&value, &plan, plan_pin, &manifests)?;
    let task = operation_id(&plan, plan_pin, None)?;
    let observation = json!({"schema":"trnm-cell-complete-piece-union-observation-v1","version":1,
        "piece_plan_sha256":hex::encode(plan_pin),"receiver_operation":hex::encode(task),
        "receiver_owner_count":1,"max_total_connections":CONNECTIONS,
        "configured_source_processes":2,"configured_hosts":3,"same_operator":true,
        "receiver_co_located_with_one_source":false,"filesystem_access_isolation_enforced":false,
        "piece_sharding_within_member":true,"split_member":SPLIT_MEMBER,"dht_used":false,
        "configured_receiver_ip":plan.receiver_ip,"configured_transport_scope":"private-lan-tcp",
        "sources":plan.sources.iter().map(|source| json!({"source_id":source.source_id,
            "configured_bind_ip":source.bind_ip,"assigned_members_and_original_pieces":source.members,
            "expected_payload_bytes":SOURCE_BYTES[source.source_id],"expected_physical_chunks":SOURCE_CHUNKS[source.source_id],
            "source_cpu_limit_seconds":30})).collect::<Vec<_>>(),"combined_source_cpu_limit_seconds":60});
    run::fetch_complete_piece_checked(
        &control,
        Path::new(&args["--root"]),
        &addresses,
        task,
        deadline,
        observation,
    )
}
