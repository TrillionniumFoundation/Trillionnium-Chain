//! Explicit TCV2 versus original parallel entry with the same native source.
//! Synthetic tensors, matched persistent source-budget arms and warm source
//! pages; this is not WAN/model qualification or service-wide admission proof.

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs,
    io::{self, Read, Write},
    net::{Shutdown, SocketAddr, TcpListener, TcpStream},
    sync::mpsc,
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

const PAYLOAD_BYTES: usize = 32 * 1024 * 1024;
const SEGMENT_BYTES: usize = 16 * 1024;
const QUEUE_SEGMENTS: usize = 64;
const RTT: Duration = Duration::from_millis(20);

#[path = "strong_parallel_throughput_observer/fixture.rs"]
mod fixture;
#[path = "strong_parallel_throughput_observer/sources.rs"]
mod sources;

type Worker<T> = thread::JoinHandle<Result<T, String>>;

fn bound(deadline: Instant) -> io::Result<()> {
    if Instant::now() >= deadline {
        return Err(io::Error::new(
            io::ErrorKind::TimedOut,
            "observer original deadline",
        ));
    }
    Ok(())
}

fn accept(listener: &TcpListener, deadline: Instant) -> io::Result<TcpStream> {
    loop {
        bound(deadline)?;
        match listener.accept() {
            Ok((stream, _)) => return Ok(stream),
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                thread::sleep(Duration::from_millis(1));
            }
            Err(error) => return Err(error),
        }
    }
}

fn retry(error: &io::Error) -> bool {
    matches!(
        error.kind(),
        io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut | io::ErrorKind::Interrupted
    )
}

fn join<T>(worker: Worker<T>) -> Result<T, String> {
    worker
        .join()
        .map_err(|_| "observer worker panicked".to_string())?
}

/// Reader and writer are separate: a delay is applied to each segment's
/// release timestamp, not serialized as a sleep after every transmitted block.
fn direction(mut source: TcpStream, mut sink: TcpStream, deadline: Instant) -> Worker<u64> {
    thread::spawn(move || {
        let result = (|| -> io::Result<u64> {
            source.set_read_timeout(Some(Duration::from_millis(25)))?;
            sink.set_write_timeout(Some(Duration::from_millis(25)))?;
            let (tx, rx) = mpsc::sync_channel::<(Instant, Vec<u8>)>(QUEUE_SEGMENTS);
            let reader = thread::spawn(move || -> Result<u64, String> {
                let result = (|| -> io::Result<u64> {
                    let mut total = 0;
                    loop {
                        bound(deadline)?;
                        let mut bytes = vec![0; SEGMENT_BYTES];
                        match source.read(&mut bytes) {
                            Ok(0) => return Ok(total),
                            Ok(count) => {
                                total += count as u64;
                                bytes.truncate(count);
                                let release_at = Instant::now() + RTT / 2;
                                tx.send((release_at, bytes)).map_err(|_| {
                                    io::Error::new(
                                        io::ErrorKind::BrokenPipe,
                                        "observer writer stopped",
                                    )
                                })?;
                            }
                            Err(error) if retry(&error) => continue,
                            Err(error) => return Err(error),
                        }
                    }
                })();
                result.map_err(|error| error.to_string())
            });
            let result = (|| -> io::Result<u64> {
                let mut written = 0;
                loop {
                    bound(deadline)?;
                    let (release_at, bytes) = match rx.recv_timeout(Duration::from_millis(25)) {
                        Ok(segment) => segment,
                        Err(mpsc::RecvTimeoutError::Timeout) => continue,
                        Err(mpsc::RecvTimeoutError::Disconnected) => break,
                    };
                    while Instant::now() < release_at {
                        bound(deadline)?;
                        thread::sleep(
                            release_at
                                .saturating_duration_since(Instant::now())
                                .min(Duration::from_millis(25)),
                        );
                    }
                    let mut offset = 0;
                    while offset < bytes.len() {
                        bound(deadline)?;
                        match sink.write(&bytes[offset..]) {
                            Ok(0) => {
                                return Err(io::Error::new(
                                    io::ErrorKind::WriteZero,
                                    "observer write stopped",
                                ))
                            }
                            Ok(count) => {
                                offset += count;
                                written += count as u64;
                            }
                            Err(error) if retry(&error) => continue,
                            Err(error) => return Err(error),
                        }
                    }
                }
                sink.shutdown(Shutdown::Write)?;
                Ok(written)
            })();
            drop(rx);
            let read = join(reader).map_err(io::Error::other)?;
            let written = result?;
            if read != written {
                return Err(io::Error::other("observer dropped stream bytes"));
            }
            Ok(written)
        })();
        result.map_err(|error| error.to_string())
    })
}

fn proxy(source: SocketAddr, deadline: Instant) -> io::Result<(SocketAddr, Worker<[u64; 2]>)> {
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    let address = listener.local_addr()?;
    let worker = thread::spawn(move || {
        let result = (|| -> io::Result<[u64; 2]> {
            let client = accept(&listener, deadline)?;
            let server = TcpStream::connect_timeout(&source, Duration::from_secs(5))?;
            client.set_nodelay(true)?;
            server.set_nodelay(true)?;
            let upstream = direction(client.try_clone()?, server.try_clone()?, deadline);
            let downstream = direction(server, client, deadline);
            let up = join(upstream);
            let down = join(downstream);
            Ok([
                up.map_err(io::Error::other)?,
                down.map_err(io::Error::other)?,
            ])
        })();
        result.map_err(|error| error.to_string())
    });
    Ok((address, worker))
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 48 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 32,
    }
}

fn limits(deadline: Instant) -> CellBep52PeerLimitsV1 {
    CellBep52PeerLimitsV1 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: 2,
        max_received_bytes: 64 << 20,
        max_sent_bytes: 64 << 20,
        max_messages: 10_000,
    }
}

#[cfg(unix)]
fn cpu_ns(thread_only: bool) -> Option<u128> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let clock = if thread_only {
        ClockId::ThreadCPUTime
    } else {
        ClockId::ProcessCPUTime
    };
    let time = clock_gettime_dynamic(DynamicClockId::Known(clock)).ok()?;
    Some(time.tv_sec as u128 * 1_000_000_000 + time.tv_nsec as u128)
}

#[cfg(not(unix))]
fn cpu_ns(_: bool) -> Option<u128> {
    None
}

fn observe(
    fixture: &fixture::Fixture,
    content: &PinnedCellVersionContentV2<'_>,
    sources: &[sources::SourcePeer],
    mode: &str,
    repeat: u32,
    deadline: Instant,
    experiment_start: Instant,
) -> Value {
    let binding = &fixture.binding;
    let payload_bytes = binding.manifest().size();
    let strong = mode.starts_with("strong_");
    let count = if mode.ends_with("2_w64") { 2 } else { 1 };
    let mut row = json!({"mode":mode,"source_budget_on":true,"repeat":repeat,
        "status":"RUNNING","payload_bytes":payload_bytes,"expected_peers":count,
        "entry":"original_parallel_v1","strong_content_requested":strong,
        "experiment_elapsed_before_ns":experiment_start.elapsed().as_nanos(),
        "original_deadline_remaining_before_ns":deadline.saturating_duration_since(Instant::now()).as_nanos()});
    if strong {
        row["entry"] = json!("explicit_parallel_with_content_v2");
    }
    let result = (|| -> Result<(), Box<dyn Error>> {
        if !matches!(
            mode,
            "parallel_1_w64" | "strong_parallel_1_w64" | "parallel_2_w64" | "strong_parallel_2_w64"
        ) {
            return Err("unknown preregistered strong-matched mode".into());
        }
        let directory = tempfile::tempdir()?;
        let destination =
            CellStoreV1::open(&directory.path().join("destination.sqlite"), config())?;
        let accept_deadline = (Instant::now() + Duration::from_secs(60)).min(deadline);
        let mut endpoints = Vec::new();
        let mut receivers = Vec::new();
        let mut proxies = Vec::new();
        for source in &sources[..count] {
            let (endpoint, worker) = proxy(source.address, accept_deadline)?;
            endpoints.push(endpoint);
            proxies.push(worker);
            receivers.push(source.request(true, accept_deadline)?);
        }
        let mut session = CellBep52PeerSessionV1::new([240; 32], limits(deadline))?;
        let policy =
            CellBep52StorageParallelismV1::new(count, CellBep52StorageRequestWindowV1::new(64)?)?;
        let start_cpu = cpu_ns(false);
        let start_thread = cpu_ns(true);
        let start = Instant::now();
        let result = if strong {
            fetch_cell_bep52_storage_parallel_with_content_v2(
                &destination,
                binding,
                content,
                &endpoints,
                *b"-CV2001-read-peer001",
                policy,
                &mut session,
            )
        } else {
            fetch_cell_bep52_storage_parallel_v1(
                &destination,
                binding,
                &endpoints,
                *b"-CV2001-read-peer001",
                policy,
                &mut session,
            )
        };
        row["client_fetch_wall_ns"] = json!(start.elapsed().as_nanos());
        row["client_fetch_thread_cpu_ns"] = json!(cpu_ns(true)
            .zip(start_thread)
            .map(|(end, start)| end.saturating_sub(start)));
        row["client_network"] = sources::network(session.usage());
        row["client_error"] = json!(result.as_ref().err().map(ToString::to_string));
        let proxy_results: Vec<_> = proxies.into_iter().map(join).collect();
        let source_results: Vec<_> = receivers
            .into_iter()
            .map(|receiver| {
                receiver.recv_timeout(
                    accept_deadline
                        .saturating_duration_since(Instant::now())
                        .max(Duration::from_millis(1)),
                )
            })
            .collect();
        let transfer_ns = start.elapsed().as_nanos();
        row["complete_transfer_wall_ns"] = json!(transfer_ns);
        row["complete_transfer_process_cpu_ns"] = json!(cpu_ns(false)
            .zip(start_cpu)
            .map(|(end, start)| end.saturating_sub(start)));
        row["sources"] = json!(source_results
            .iter()
            .filter_map(|value| value.as_ref().ok())
            .map(|receipt| receipt.details.clone())
            .collect::<Vec<_>>());
        row["source_receipt_errors"] = json!(source_results
            .iter()
            .filter_map(|value| value.as_ref().err())
            .map(ToString::to_string)
            .collect::<Vec<_>>());
        row["proxy_errors"] = json!(proxy_results
            .iter()
            .filter_map(|value| value.as_ref().err())
            .collect::<Vec<_>>());
        let report = result?;
        let receipts: Vec<_> = source_results.into_iter().collect::<Result<_, _>>()?;
        let pipes: Vec<_> = proxy_results.into_iter().collect::<Result<_, _>>()?;
        if receipts.iter().any(|receipt| receipt.error.is_some()) {
            return Err("source operation refused; cumulative charges retained".into());
        }
        let server_sent: u64 = receipts.iter().map(|receipt| receipt.sent_bytes).sum();
        let server_received: u64 = receipts.iter().map(|receipt| receipt.received_bytes).sum();
        let pipe_up: u64 = pipes.iter().map(|pair| pair[0]).sum();
        let pipe_down: u64 = pipes.iter().map(|pair| pair[1]).sum();
        row["proxy_wire_bytes"] = json!(pipes);
        if server_sent != session.usage().received_bytes
            || server_received != session.usage().sent_bytes
            || pipe_up != server_received
            || pipe_down != server_sent
        {
            return Err("actual source/proxy/client wire counts differ".into());
        }
        let validation_cpu = cpu_ns(false);
        let validation_start = Instant::now();
        destination.verify_complete(binding.manifest())?;
        row["independent_validation_wall_ns"] = json!(validation_start.elapsed().as_nanos());
        row["independent_validation_process_cpu_ns"] = json!(cpu_ns(false)
            .zip(validation_cpu)
            .map(|(end, start)| end.saturating_sub(start)));
        let fully_validated_ns = start.elapsed().as_nanos();
        row["fully_validated_wall_ns"] = json!(fully_validated_ns);
        row["fully_validated_process_cpu_ns"] = json!(cpu_ns(false)
            .zip(start_cpu)
            .map(|(end, start)| end.saturating_sub(start)));
        if report.fetch.downloaded_bytes != payload_bytes
            || report.fetch.downloaded_chunks != binding.manifest().chunks().len()
            || report.fetch.cached_chunks != 0
            || session.usage().completed_fetches != 1
        {
            return Err("fresh complete payload/fetch mismatch".into());
        }
        if report.fetch.supplying_peers.len() != count || report.peak_active_peers != count {
            return Err("actual supplier/active count did not match declared mode".into());
        }
        if report.peak_staged_payload_bytes > policy.maximum_staged_payload_bytes() {
            return Err("original payload staging bound exceeded".into());
        }
        let mib = payload_bytes as f64 / 1_048_576.0;
        row["transfer_goodput_mib_s"] = json!(mib / (transfer_ns as f64 / 1e9));
        row["fully_validated_goodput_mib_s"] = json!(mib / (fully_validated_ns as f64 / 1e9));
        row["supplying_peers"] = json!(report.fetch.supplying_peers.len());
        row["active_peers"] = json!(report.peak_active_peers);
        row["original_payload_staging_bound"] = json!(policy.maximum_staged_payload_bytes());
        row["observed_peak_staged_payload_bytes"] = json!(report.peak_staged_payload_bytes);
        row["cached_chunks_at_entry"] = json!(report.fetch.cached_chunks);
        row["downloaded_chunks"] = json!(report.fetch.downloaded_chunks);
        row["downloaded_bytes"] = json!(report.fetch.downloaded_bytes);
        row["completed_fetches"] = json!(session.usage().completed_fetches);
        row["complete_payload_verified"] = json!(true);
        row["strong_content_verified_by_native_entry"] = json!(strong);
        row["wire_counts_agree_at_client_proxy_source"] = json!(true);
        Ok(())
    })();
    match result {
        Ok(()) => row["status"] = json!("PASS_LOCAL_OBSERVATION"),
        Err(error) => {
            row["status"] = json!("FAILED_OBSERVATION");
            row["error"] = json!(error.to_string());
        }
    }
    row
}

fn emit(value: Value) -> Result<(), Box<dyn Error>> {
    println!("{}", serde_json::to_string(&value)?);
    io::stdout().flush()?;
    Ok(())
}

fn matrix() -> Vec<(u32, &'static str)> {
    let mut result = Vec::new();
    for repeat in 0..3_u32 {
        for shift in 0..2_u32 {
            let two = !(repeat + shift).is_multiple_of(2);
            let pair = if two {
                ["parallel_2_w64", "strong_parallel_2_w64"]
            } else {
                ["parallel_1_w64", "strong_parallel_1_w64"]
            };
            for arm in 0..2_u32 {
                result.push((repeat, pair[((arm + repeat + u32::from(two)) % 2) as usize]));
            }
        }
    }
    result
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.as_slice() != ["--strong-content-matched-v1"] {
        return Err("requires explicit --strong-content-matched-v1 experimental profile".into());
    }
    let fixture = fixture::create(PAYLOAD_BYTES)?;
    let store = CellStoreV1::open_read_only(&fixture.source_path)?;
    let expected = CellVersionLoaderContextV1 {
        commitment: fixture.plan.version().commitment(),
        model: &fixture.model,
        environment: &fixture.environment,
    };
    let capture_start = Instant::now();
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: 64 << 20,
            max_chunks: 32,
            deadline: capture_start + Duration::from_secs(30),
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(fixture.plan.version(), &store, &expected, &mut scan)?;
    let content_capture_ns = capture_start.elapsed().as_nanos();
    let content_commitment = content.commitment();
    let pinned = content.pin_for_owner(&expected, content_commitment)?;
    pinned.verify_manifest(fixture.binding.manifest())?;
    let tuples = matrix();
    let policies = [
        sources::Policy::new(&fixture, 0),
        sources::Policy::new(&fixture, 1),
    ];
    let start = Instant::now();
    let deadline = start + Duration::from_secs(500);
    emit(json!({
        "schema":"trnm-bep52-strong-matched-v1","event":"preregistered_limits",
        "qualification":"HOLD_NO_GO","production_activation":false,
        "payload_bytes":PAYLOAD_BYTES,"expected_observations":12,"repetitions_per_mode":3,
        "frozen_order":tuples,"source_work_arms":["on"],
        "per_peer_limits":policies.map(sources::Policy::json),
        "aggregate_limits":sources::Policy::aggregate(&policies),
        "original_deadline_after_experiment_start_ns":500_000_000_000_u64,
        "request_timeout_ns":5_000_000_000_u64,"expected_connections":[12,6],
        "owner_lifetime":"one persistent budget-on owner per peer across every row; no restart/refund/replenishment; unused legacy off owners remain at zero",
        "fixture_preparation_ns":fixture.fixture_preparation_ns,
        "strong_fixture_capture_ns":content_capture_ns,
        "strong_fixture_scan_attempts":scan.usage().attempted_scans,
        "strong_fixture_reserved_payload_bytes":scan.usage().reserved_payload_bytes,
        "strong_fixture_reserved_chunks":scan.usage().reserved_chunks,
        "content_commitment_sha512":hex::encode(content_commitment),
        "member_payload_sha512":hex::encode(pinned.payload_sha512(fixture.binding.manifest_id())?),
        "payload_sha256":digest_hex(fixture.binding.manifest().payload_sha256()),
        "manifest_id":digest_hex(fixture.binding.manifest_id()),
        "mapping_id":digest_hex(fixture.binding.mapping_id()),
        "release_plan_commitment":hex::encode(fixture.plan.commitment()),
        "tensor_contract":digest_hex(fixture.tensor_contract),"complete_fixture_and_tensor_validated":true,
        "source_sha256":{
            "observer":hex::encode(Sha256::digest(include_bytes!("strong_parallel_throughput_observer.rs"))),
            "fixture":hex::encode(Sha256::digest(include_bytes!("strong_parallel_throughput_observer/fixture.rs"))),
            "sources":hex::encode(Sha256::digest(include_bytes!("strong_parallel_throughput_observer/sources.rs")))
        }
    }))?;
    let mut peers = Vec::new();
    for peer in 0..2 {
        peers.push(sources::start(&fixture, peer, deadline)?);
    }
    let mut failed = 0;
    for (sequence, (repeat, mode)) in tuples.into_iter().enumerate() {
        let row = observe(&fixture, &pinned, &peers, mode, repeat, deadline, start);
        failed += usize::from(row["status"] != "PASS_LOCAL_OBSERVATION");
        emit(json!({
            "schema":"trnm-bep52-strong-matched-v1","event":"observation",
            "qualification":"HOLD_NO_GO","production_activation":false,"sequence":sequence,
            "network":"same-host loopback TCP, bounded timestamped queues, not WAN or independent failure domains",
            "proxy_one_way_delay_ns":(RTT/2).as_nanos(),"proxy_queue_segments":QUEUE_SEGMENTS,"proxy_segment_bytes":SEGMENT_BYTES,
            "proxy_policy":"independent reader/writer; earliest release timestamp; no configured bandwidth or loss",
            "source_pages":"warm/unspecified OS page cache; fresh destination SQLite per row",
            "timing_scope":"transfer includes native API full ordered check, source completion and proxy drain; fully_validated additionally includes independent SHA256 destination readback",
            "cpu_scope":"whole process; client thread in fetch; source threads in accept/serve; source budget excludes caller accept/wait",
            "overhead_scope":"whole strong API including redundant original SHA256 and SHA512 checks, not isolated SHA512 throughput",
            "throughput_scope":"one valid synthetic member, not full model load; complete fixture and content capture excluded and separately reported",
            "physical_io_and_peak_rss_measured":false,
            "content_commitment_sha512":hex::encode(content_commitment),
            "payload_sha256":digest_hex(fixture.binding.manifest().payload_sha256()),
            "manifest_id":digest_hex(fixture.binding.manifest_id()),"observation":row
        }))?;
    }
    for (peer, source) in peers.into_iter().enumerate() {
        let result = source.finish();
        let expected_connections = if peer == 0 { 12 } else { 6 };
        if let Ok(state) = &result {
            failed += usize::from(
                state["budget_on_network"]["connections"] != expected_connections
                    || state["budget_off_network"]["connections"] != 0,
            );
        } else {
            failed += 1;
        }
        emit(
            json!({"schema":"trnm-bep52-strong-matched-v1","event":"source_final",
            "qualification":"HOLD_NO_GO","production_activation":false,
            "payload_bytes":PAYLOAD_BYTES,"logical_source_peer":peer,
            "state":result.as_ref().ok(),"error":result.as_ref().err()}),
        )?;
    }
    if failed != 0 {
        return Err(format!("{failed} failed observations/final-owner checks retained").into());
    }
    Ok(())
}
