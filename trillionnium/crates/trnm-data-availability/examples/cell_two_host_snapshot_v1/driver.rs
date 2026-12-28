//! Finite ordinary TCP/SQLite/CTS1 fixture, with no model adoption or benchmark.
//! Linux is required by the existing sealed-loader and source CPU interfaces.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    net::{IpAddr, Ipv4Addr, SocketAddr, TcpListener, TcpStream},
    path::Path,
    process::ExitCode,
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

#[path = "control.rs"]
mod control;
#[path = "fixture.rs"]
mod fixture;
#[path = "readback.rs"]
mod readback;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const LOCAL_BYTES: u64 = 1 << 20;
const LOCAL_CHUNKS: u64 = 16;
const OPERATION_TIME: Duration = Duration::from_secs(360);
const HELP: &str = "cell_two_host_snapshot_v1 prepare NEW_SOURCE_ROOT\n\
serve SOURCE_ROOT CONTROL_SHA256 NEW_ENDPOINTS_JSON RUN_ID BIND_IPV4 ALLOWED_PEER_IPV4\n\
fetch CONTROL_JSON CONTROL_SHA256 ENDPOINTS_JSON ENDPOINTS_SHA256 RUN_ID SOURCE_IPV4 NEW_DESTINATION_ROOT\n\
readback CONTROL_JSON CONTROL_SHA256 EXISTING_CACHE_SQLITE RUN_ID NEW_OUTPUT_ROOT\n\
Fixed four-member dense data fixture only; no model execution/adoption or performance claim.";

fn failure(message: &'static str) -> Box<dyn Error + Send + Sync> {
    io::Error::other(message).into()
}

fn ensure(value: bool, message: &'static str) -> Result<()> {
    if value {
        Ok(())
    } else {
        Err(failure(message))
    }
}

fn check(deadline: Instant, cancelled: &AtomicBool) -> Result<()> {
    ensure(
        !cancelled.load(Ordering::Acquire),
        "original operation cancelled",
    )?;
    ensure(Instant::now() < deadline, "original operation deadline")
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 64,
    }
}

fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    let parent = path
        .parent()
        .filter(|value| !value.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    File::open(parent)?.sync_all()?;
    Ok(())
}

fn emit(value: &Value) -> Result<()> {
    let mut output = io::stdout().lock();
    serde_json::to_writer(&mut output, value)?;
    output.write_all(b"\n")?;
    output.flush()?;
    Ok(())
}

fn run_id(value: &str) -> Result<()> {
    ensure(
        !value.is_empty()
            && value.len() <= 64
            && value
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_')),
        "bounded explicit run identity",
    )
}

fn address(value: &str) -> Result<Ipv4Addr> {
    let address: Ipv4Addr = value.parse()?;
    ensure(
        address.is_private() || address.is_loopback(),
        "explicit private or loopback interface",
    )?;
    Ok(address)
}

fn operation(id: &str, pin: [u8; 32], role: &[u8]) -> [u8; 32] {
    let mut hash = Sha256::new();
    hash.update(b"TRNM/twohost-fixed-fixture-operation/v1\0");
    hash.update((id.len() as u64).to_be_bytes());
    hash.update(id.as_bytes());
    hash.update(pin);
    hash.update(role);
    hash.finalize().into()
}

fn owner_limits(plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(10),
        max_connections: plan.bindings().len() as u64,
        max_received_bytes: 2 * plan.payload_bytes() + (1 << 20),
        max_sent_bytes: 2 * plan.payload_bytes() + (1 << 20),
        max_messages: 4096,
        max_readback_bytes: 2 * plan.payload_bytes(),
        max_readback_chunks: 2 * plan.chunks(),
        max_readback_attempts: 2,
    }
}

fn wire(usage: &CellBep52PeerUsageV1) -> Value {
    json!({"connections":usage.connection_attempts, "received_bytes":usage.received_bytes,
        "sent_bytes":usage.sent_bytes, "received_messages":usage.received_messages,
        "sent_messages":usage.sent_messages, "refused_connections":usage.refused_connections,
        "completed_fetches":usage.completed_fetches,
        "dht_query_attempts":usage.dht_query_attempts,
        "refused_dht_queries":usage.refused_dht_queries})
}

fn accept(
    listener: &TcpListener,
    peer: Ipv4Addr,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<TcpStream> {
    loop {
        check(deadline, cancelled)?;
        match listener.accept() {
            Ok((stream, remote)) => {
                ensure(
                    remote.ip() == IpAddr::V4(peer),
                    "source expected receiver address",
                )?;
                check(deadline, cancelled)?;
                stream.set_nonblocking(false)?;
                return Ok(stream);
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                thread::sleep(
                    Duration::from_millis(5)
                        .min(deadline.saturating_duration_since(Instant::now())),
                );
            }
            Err(error) => return Err(error.into()),
        }
    }
}

struct Serve<'a> {
    root: &'a Path,
    pin: [u8; 32],
    endpoints: &'a Path,
    run: &'a str,
    bind: Ipv4Addr,
    peer: Ipv4Addr,
}

fn serve(args: Serve<'_>, deadline: Instant) -> Result<Value> {
    run_id(args.run)?;
    let loaded = control::load(&args.root.join("control.json"), args.pin)?;
    let expected = loaded.expected();
    let store = CellStoreV1::open_read_only(&args.root.join("source.sqlite"))?;
    let release = CellBep52ReleaseSessionV2::new(
        operation(args.run, args.pin, b"source"),
        &loaded.plan,
        loaded.plan_pin,
        &expected.version,
        owner_limits(&loaded.plan, deadline),
    )?;
    let mut owner = CellBep52ReleaseSourceSessionV1::new(
        release,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 4 * loaded.plan.chunks(),
            max_reserved_read_bytes: 8 * loaded.plan.chunks() * u64::from(MAX_CHUNK_BYTES),
            max_reserved_chunk_hash_bytes: 32 * loaded.plan.chunks() * u64::from(MAX_CHUNK_BYTES),
            max_cpu_time: Duration::from_secs(30),
        },
    )?;
    let cancelled = owner.cancellation_handle();
    let mut listeners = Vec::new();
    for _ in loaded.plan.bindings() {
        check(deadline, &cancelled)?;
        let listener = TcpListener::bind((args.bind, 0))?;
        listener.set_nonblocking(true)?;
        listeners.push(listener);
    }
    let endpoints = control::Endpoints {
        schema: "trnm-twohost-dense-endpoints-v1".into(),
        run_id: args.run.into(),
        control_sha256: hex::encode(args.pin),
        members: listeners
            .iter()
            .map(|listener| listener.local_addr().map(|address| address.to_string()))
            .collect::<io::Result<Vec<_>>>()?,
    };
    let bytes = serde_json::to_vec(&endpoints)?;
    write_new(args.endpoints, &bytes)?;
    emit(&json!({"event":"source_listening", "run_id":args.run,
        "control_sha256":hex::encode(args.pin), "endpoints_sha256":hex::encode(Sha256::digest(&bytes)),
        "bind_ip":args.bind.to_string(), "allowed_peer_ip":args.peer.to_string(),
        "members":endpoints.members, "performance_measurement":false}))?;
    for (index, listener) in listeners.into_iter().enumerate() {
        let stream = accept(&listener, args.peer, deadline, &cancelled)?;
        let remote = stream.peer_addr()?;
        owner.serve_member(
            &store,
            index,
            loaded.plan_pin,
            &expected.version,
            stream,
            *b"-CT1001-seed-peer001",
        )?;
        check(deadline, &cancelled)?;
        emit(&json!({"event":"source_member_complete", "run_id":args.run,
            "member":index, "remote":remote.to_string(), "wire":wire(owner.usage())}))?;
    }
    ensure(
        owner.deadline() == deadline,
        "source original deadline retained",
    )?;
    let work = owner.source_usage();
    Ok(
        json!({"event":"source_complete", "run_id":args.run, "members":loaded.plan.bindings().len(),
        "operation":hex::encode(owner.operation_id()), "wire":wire(owner.usage()),
        "source_work":{"chunk_loads":work.chunk_loads, "reserved_read_bytes":work.reserved_read_bytes,
            "reserved_chunk_hash_bytes":work.reserved_chunk_hash_bytes, "cpu_scopes":work.cpu_scopes,
            "refusal_latched":work.refusal_latched},
        "original_deadline_retained":true, "performance_measurement":false,
        "full_model_or_hepta_adoption":false}),
    )
}

struct Fetch<'a> {
    control: &'a Path,
    pin: [u8; 32],
    endpoints: &'a Path,
    endpoints_pin: [u8; 32],
    run: &'a str,
    source: Ipv4Addr,
    output: &'a Path,
}

fn fetch(args: Fetch<'_>, deadline: Instant) -> Result<Value> {
    fetch_with_failure_recorder(args, deadline, emit)
}

fn fetch_with_failure_recorder(
    args: Fetch<'_>,
    deadline: Instant,
    mut record_failure: impl FnMut(&Value) -> Result<()>,
) -> Result<Value> {
    run_id(args.run)?;
    let loaded = control::load(args.control, args.pin)?;
    let endpoints = control::endpoints(
        args.endpoints,
        args.endpoints_pin,
        &loaded,
        args.run,
        args.source,
    )?;
    let expected = loaded.expected();
    let mut owner = CellBep52ReleaseSessionV2::new(
        operation(args.run, args.pin, b"receiver"),
        &loaded.plan,
        loaded.plan_pin,
        &expected.version,
        owner_limits(&loaded.plan, deadline),
    )?;
    let cancelled = owner.cancellation_handle();
    check(deadline, &cancelled)?;
    fs::create_dir(args.output)?;
    let cache = args.output.join("received.sqlite");
    let store = CellStoreV1::open(&cache, config())?;
    let initial = store.cache_usage()?;
    ensure(
        initial.chunk_rows == 0 && initial.manifest_rows == 0,
        "fresh empty receiver cache",
    )?;
    let mut downloaded = 0u64;
    let mut chunks = 0u64;
    let mut members = Vec::new();
    for (index, endpoint) in endpoints.iter().enumerate() {
        let report = match owner.fetch_member(
            &store,
            index,
            loaded.plan_pin,
            &expected.version,
            &[*endpoint],
            *b"-CT1001-read-peer001",
        ) {
            Ok(report) => report,
            Err(error) => {
                let diagnostic = json!({
                    "event":"receiver_member_failed", "run_id":args.run, "member":index,
                    "error":error.to_string(), "operation":hex::encode(owner.operation_id()),
                    "original_deadline_debug":format!("{deadline:?}"),
                    "owner_deadline_debug":format!("{:?}", owner.deadline()),
                    "original_deadline_retained":owner.deadline() == deadline,
                    "wire":wire(owner.usage()),
                    "refusals":owner.refusals().iter().map(|(peer, reason)|
                        json!({"peer":peer.to_string(), "error":reason})).collect::<Vec<_>>(),
                    "initial_chunk_rows":initial.chunk_rows, "initial_manifest_rows":initial.manifest_rows,
                    "completed_members":members.len(), "downloaded_bytes_so_far":downloaded,
                    "downloaded_chunks_so_far":chunks, "performance_measurement":false,
                    "full_model_or_hepta_adoption":false,
                });
                // Diagnostic output is best effort. A broken output sink must
                // not replace the original typed transport error or retry it.
                let _ = record_failure(&diagnostic);
                return Err(error.into());
            }
        };
        let declared = loaded.plan.bindings()[index].manifest();
        ensure(
            report.manifest_id == declared.id()
                && report.payload_sha256 == declared.payload_sha256()
                && report.cached_chunks == 0
                && report.downloaded_bytes == declared.size()
                && report.supplying_peers.len() == 1
                && report.supplying_peers.contains(endpoint),
            "complete member received from declared TCP source",
        )?;
        downloaded += report.downloaded_bytes;
        chunks += u64::try_from(report.downloaded_chunks)?;
        let member = json!({"member":index, "manifest":hex::encode(report.manifest_id),
            "downloaded_bytes":report.downloaded_bytes, "downloaded_chunks":report.downloaded_chunks,
            "cached_chunk_references":report.cached_chunks, "source":endpoint.to_string()});
        emit(&json!({"event":"receiver_member_complete", "run_id":args.run, "details":member}))?;
        members.push(member);
    }
    ensure(
        downloaded == loaded.plan.payload_bytes() && chunks == loaded.plan.chunks(),
        "all original payload chunks arrived through TCP",
    )?;
    owner.verify_complete(&store, loaded.plan_pin, &expected.version)?;
    drop(store);
    let reopened = CellStoreV1::open_read_only(&cache)?;
    let verified = owner.verify_complete(&reopened, loaded.plan_pin, &expected.version)?;
    ensure(
        owner.readback_usage().attempts == 2 && owner.readback_usage().completed == 2,
        "shared complete-readback reservation retained across reopen",
    )?;
    let local = readback::consume(
        &loaded,
        &reopened,
        &args.output.join("materialized"),
        owner.operation_id(),
        deadline,
        &cancelled,
    )?;
    check(deadline, &cancelled)?;
    ensure(
        owner.deadline() == deadline,
        "receiver original deadline retained",
    )?;
    Ok(
        json!({"event":"receiver_complete", "run_id":args.run, "control_sha256":hex::encode(args.pin),
        "operation":hex::encode(owner.operation_id()), "initial_chunk_rows":initial.chunk_rows,
        "downloaded_bytes":downloaded, "downloaded_chunks":chunks, "members":members,
        "reopened_verified_members":verified.manifests, "readback_attempts":owner.readback_usage().attempts,
        "readback_reserved_bytes":owner.readback_usage().reserved_bytes, "wire":wire(owner.usage()),
        "local_readback":local, "original_deadline_retained":true, "performance_measurement":false,
        "full_model_or_hepta_adoption":false}),
    )
}

fn local_readback(
    control_path: &Path,
    pin: [u8; 32],
    cache: &Path,
    run: &str,
    output: &Path,
    deadline: Instant,
) -> Result<Value> {
    run_id(run)?;
    let loaded = control::load(control_path, pin)?;
    let store = CellStoreV1::open_read_only(cache)?;
    let cancelled = AtomicBool::new(false);
    check(deadline, &cancelled)?;
    loaded.snapshot.version().verify_cached(
        &store,
        &loaded.expected().version,
        CellReleaseLimitsV1 {
            max_payload_bytes: LOCAL_BYTES,
            max_chunks: LOCAL_CHUNKS,
            deadline,
        },
    )?;
    let local = readback::consume(
        &loaded,
        &store,
        output,
        operation(run, pin, b"offline"),
        deadline,
        &cancelled,
    )?;
    Ok(
        json!({"event":"offline_readback_complete", "run_id":run, "control_sha256":hex::encode(pin),
        "separate_local_operation":true, "network_capability_used":false,
        "local_readback":local, "performance_measurement":false, "full_model_or_hepta_adoption":false}),
    )
}

fn dispatch(args: &[String]) -> Result<Value> {
    let deadline = Instant::now() + OPERATION_TIME;
    match args
        .iter()
        .map(String::as_str)
        .collect::<Vec<_>>()
        .as_slice()
    {
        ["prepare", root] => fixture::prepare(Path::new(root)),
        ["serve", root, pin, endpoints, run, bind, peer] => serve(
            Serve {
                root: Path::new(root),
                pin: control::array(pin)?,
                endpoints: Path::new(endpoints),
                run,
                bind: address(bind)?,
                peer: address(peer)?,
            },
            deadline,
        ),
        ["fetch", control, pin, endpoints, endpoint_pin, run, source, output] => fetch(
            Fetch {
                control: Path::new(control),
                pin: control::array(pin)?,
                endpoints: Path::new(endpoints),
                endpoints_pin: control::array(endpoint_pin)?,
                run,
                source: address(source)?,
                output: Path::new(output),
            },
            deadline,
        ),
        ["readback", control, pin, cache, run, output] => local_readback(
            Path::new(control),
            control::array(pin)?,
            Path::new(cache),
            run,
            Path::new(output),
            deadline,
        ),
        _ => Err(failure("exact command shape required; use --help")),
    }
}

pub(super) fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args == ["--help"] {
        println!("{HELP}");
        return ExitCode::SUCCESS;
    }
    match dispatch(&args).and_then(|value| emit(&value)) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!(
                "{}",
                json!({"event":"operation_failed", "error":error.to_string(),
                "partial_files_retained":true, "performance_measurement":false,
                "full_model_or_hepta_adoption":false})
            );
            ExitCode::FAILURE
        }
    }
}
