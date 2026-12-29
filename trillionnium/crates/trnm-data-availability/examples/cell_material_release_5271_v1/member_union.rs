//! Explicit whole-member shards over the existing complete-release APIs.
use super::*;
use std::collections::BTreeSet;

#[path = "member_union/source.rs"]
mod source;
#[cfg(test)]
#[path = "member_union/tests.rs"]
mod tests;

pub(super) fn partition(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    source::partition(args, deadline)
}
pub(super) fn serve(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    source::serve(args, deadline)
}
pub(super) const PROFILE: &str = "smollm2-135m-base-lora-5271-complete-member-union-v1";
const PLAN_SCHEMA: &str = "trnm-cell-complete-member-union-plan-v1";
const READY_SCHEMA: &str = "trnm-cell-complete-member-union-source-ready-v1";
const ENDPOINT_SCHEMA: &str = "trnm-cell-complete-member-union-endpoints-v1";
const MEMBERS: usize = 15;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SourceSpec {
    source_id: usize,
    bind_ip: String,
    members: Vec<usize>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct UnionPlan {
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
    address: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SourceReady {
    schema: String,
    version: u32,
    run: String,
    control_sha256: String,
    union_plan_sha256: String,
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
    union_plan_sha256: String,
    sources: [SourceReady; 2],
}

fn operation_id(plan: &UnionPlan, plan_pin: [u8; 32], source: Option<usize>) -> Result<[u8; 32]> {
    let mut role = b"complete-member-union-v1\0".to_vec();
    role.push(match source {
        Some(0) => 0,
        Some(1) => 1,
        None => 2,
        _ => return Err("finite member-union source identity".into()),
    });
    role.extend(plan_pin);
    operation(&plan.run, pin(&plan.control_sha256)?, &role)
}

fn validate_plan(plan: &UnionPlan, control_sha: [u8; 32], member_count: usize) -> Result<()> {
    ensure(
        plan.schema == PLAN_SCHEMA
            && plan.version == 1
            && plan.control_sha256 == hex::encode(control_sha)
            && member_count == MEMBERS,
        "exact complete-member union context",
    )?;
    // Also checks the existing bounded run identifier before any cache I/O.
    operation_id(plan, [0; 32], None)?;
    let receiver = private_ip(&plan.receiver_ip)?;
    ensure(
        receiver.to_string() == plan.receiver_ip,
        "canonical receiver IP",
    )?;
    let mut seen = BTreeSet::new();
    let mut addresses = BTreeSet::new();
    for (source_id, source) in plan.sources.iter().enumerate() {
        let bind = private_ip(&source.bind_ip)?;
        ensure(
            source.source_id == source_id
                && bind.to_string() == source.bind_ip
                && addresses.insert(bind)
                && !source.members.is_empty()
                && source.members.len() < member_count
                && source.members.windows(2).all(|pair| pair[0] < pair[1]),
            "two nonempty canonical source rosters and distinct configured IPs",
        )?;
        for &member in &source.members {
            ensure(
                member < member_count && seen.insert(member),
                "disjoint bounded member assignment",
            )?;
        }
    }
    ensure(seen.len() == member_count, "exact complete member union")?;
    ensure(
        addresses.contains(&receiver),
        "receiver co-located with one configured source",
    )
}

fn load_plan(
    args: &BTreeMap<String, String>,
    control: &plan::Control,
) -> Result<(UnionPlan, [u8; 32])> {
    let expected = pin(&args["--union-plan-sha256"])?;
    let bytes = bytes_pinned(Path::new(&args["--union-plan"]), expected, 65536)?;
    let value: UnionPlan = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes,
        "canonical union plan bytes",
    )?;
    validate_plan(
        &value,
        control.sha,
        control.successor.plan.transport().bindings().len(),
    )?;
    // This finite profile requires physically disjoint chunks as well as
    // disjoint members. Refuse cross-member deduplication instead of pretending
    // that shared chunk rows have two disjoint physical owners.
    let mut chunks = BTreeSet::new();
    for binding in control.successor.plan.transport().bindings() {
        for chunk in binding.manifest().chunks() {
            ensure(
                chunks.insert(chunk.sha256),
                "union profile requires distinct member chunk identities",
            )?;
        }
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
    plan: &UnionPlan,
    plan_pin: [u8; 32],
    manifests: &[String],
) -> Result<BTreeMap<usize, SocketAddr>> {
    ensure(
        value.schema == ENDPOINT_SCHEMA
            && value.version == 1
            && value.union_plan_sha256 == hex::encode(plan_pin)
            && manifests.len() == MEMBERS,
        "exact union endpoint namespace and plan pin",
    )?;
    let mut addresses = BTreeMap::new();
    let mut unique = BTreeSet::new();
    for (source_id, ready) in value.sources.iter().enumerate() {
        let source = &plan.sources[source_id];
        ensure(
            ready.schema == READY_SCHEMA
                && ready.version == 1
                && ready.run == plan.run
                && ready.control_sha256 == plan.control_sha256
                && ready.union_plan_sha256 == hex::encode(plan_pin)
                && ready.source_id == source_id
                && ready.pid > 1
                && ready.source_operation
                    == hex::encode(operation_id(plan, plan_pin, Some(source_id))?)
                && ready
                    .members
                    .iter()
                    .map(|row| row.member)
                    .eq(source.members.iter().copied()),
            "exact independently pinned source-ready context and member roster",
        )?;
        for row in &ready.members {
            let address: SocketAddr = row.address.parse()?;
            ensure(
                address.ip() == IpAddr::V4(private_ip(&source.bind_ip)?)
                    && address.port() != 0
                    && address.to_string() == row.address
                    && unique.insert(address)
                    && manifests.get(row.member) == Some(&row.manifest)
                    && addresses.insert(row.member, address).is_none(),
                "exact source address, member and manifest binding",
            )?;
        }
    }
    ensure(
        addresses.len() == MEMBERS,
        "every complete member has exactly one selected endpoint",
    )?;
    Ok(addresses)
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
        "canonical union endpoint bytes",
    )?;
    let manifests: Vec<String> = control
        .successor
        .plan
        .transport()
        .bindings()
        .iter()
        .map(|binding| hex::encode(binding.manifest_id()))
        .collect();
    let addresses = validate_endpoints(&value, &plan, plan_pin, &manifests)?;
    // No new owner is constructed per member or per source. All original
    // connection, wire, member-scan and readback limits remain unchanged.
    let task = operation_id(&plan, plan_pin, None)?;
    let sources: Vec<Value> = plan.sources.iter().map(|source| json!({
        "source_id":source.source_id,"configured_bind_ip":source.bind_ip,
        "assigned_members":source.members,
        "configured_transport_scope":if source.bind_ip==plan.receiver_ip {"local-tcp"} else {"private-lan-tcp"},
        "expected_payload_bytes":source.members.iter().map(|&index|
            control.successor.plan.transport().bindings()[index].manifest().size()).sum::<u64>()
    })).collect();
    run::fetch_complete_checked(
        &control,
        Path::new(&args["--root"]),
        &addresses,
        task,
        deadline,
        Some(
            json!({"schema":"trnm-cell-complete-member-union-observation-v1","version":1,
            "union_plan_sha256":hex::encode(plan_pin),"receiver_operation":hex::encode(task),
            "sources":sources,"receiver_owner_count":1,"max_total_connections":MEMBERS,
            "configured_source_processes":2,"configured_hosts":2,"same_operator":true,
            "receiver_co_located_with_one_source":true,"filesystem_access_isolation_enforced":false,
            "piece_sharding_within_member":false,"dht_used":false}),
        ),
    )
}
