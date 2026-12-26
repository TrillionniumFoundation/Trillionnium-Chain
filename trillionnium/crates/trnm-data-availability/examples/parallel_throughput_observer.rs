//! Bounded loopback TCP comparison with a timestamped, queued delay proxy.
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

const PAYLOAD_SIZES: [usize; 2] = [8 * 1024 * 1024, 32 * 1024 * 1024];
const SEGMENT_BYTES: usize = 16 * 1024;
const QUEUE_SEGMENTS: usize = 64;
const RTT: Duration = Duration::from_millis(20);

#[path = "parallel_throughput_observer/fixture.rs"]
mod fixture;
#[cfg(feature = "normal-phase-observer")]
#[path = "parallel_throughput_observer/phase.rs"]
mod phase;
#[path = "parallel_throughput_observer/scheduling.rs"]
mod scheduling;
#[path = "parallel_throughput_observer/selection.rs"]
mod selection;
#[path = "parallel_throughput_observer/sources.rs"]
mod sources;
#[path = "parallel_throughput_observer/waiting.rs"]
mod waiting;

type Worker<T> = thread::JoinHandle<Result<T, String>>;

struct DirectionReport {
    written: u64,
    #[cfg(feature = "normal-phase-observer")]
    phase: phase::DirectionStats,
}

struct ProxyReport {
    bytes: [u64; 2],
    #[cfg(feature = "normal-phase-observer")]
    phase: [phase::DirectionStats; 2],
}

#[derive(Clone, Copy)]
enum Matrix {
    Original,
    MatchedIo,
}

impl Matrix {
    fn modes(self) -> &'static [&'static str] {
        match self {
            Self::Original => &["legacy_w1", "window_w8", "window_w64", "parallel_2_w64"],
            Self::MatchedIo => &["window_w64", "parallel_1_w64", "parallel_2_w64"],
        }
    }

    fn schema(self) -> &'static str {
        match self {
            Self::Original => "trnm-bep52-parallel-throughput-owned-v2",
            Self::MatchedIo => "trnm-bep52-matched-io-throughput-owned-v2",
        }
    }

    fn source_connections(self, peer: usize) -> u64 {
        if peer == 0 {
            3 * self.modes().len() as u64
        } else {
            3
        }
    }

    fn operation_base(self) -> u8 {
        match self {
            Self::Original => 220,
            Self::MatchedIo => 228,
        }
    }
}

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
fn direction(
    mut source: TcpStream,
    mut sink: TcpStream,
    deadline: Instant,
    normal_phase: bool,
) -> Worker<DirectionReport> {
    #[cfg(not(feature = "normal-phase-observer"))]
    let _ = normal_phase;
    thread::spawn(move || {
        let result = (|| -> io::Result<DirectionReport> {
            #[cfg(feature = "normal-phase-observer")]
            let mut phase_stats = phase::DirectionStats::default();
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
                    #[cfg(feature = "normal-phase-observer")]
                    let (mut phase_attempt, mut phase_success) = (None, None);
                    while offset < bytes.len() {
                        bound(deadline)?;
                        #[cfg(feature = "normal-phase-observer")]
                        if normal_phase && phase_attempt.is_none() {
                            phase_attempt = Some(Instant::now());
                        }
                        match sink.write(&bytes[offset..]) {
                            Ok(0) => {
                                return Err(io::Error::new(
                                    io::ErrorKind::WriteZero,
                                    "observer write stopped",
                                ))
                            }
                            Ok(count) => {
                                #[cfg(feature = "normal-phase-observer")]
                                if normal_phase && phase_success.is_none() {
                                    phase_success = Some(Instant::now());
                                }
                                offset += count;
                                written += count as u64;
                            }
                            Err(error) if retry(&error) => continue,
                            Err(error) => return Err(error),
                        }
                    }
                    #[cfg(feature = "normal-phase-observer")]
                    if normal_phase {
                        phase_stats.record_segment(
                            release_at,
                            bytes.len(),
                            phase_attempt,
                            phase_success,
                        );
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
            Ok(DirectionReport {
                written,
                #[cfg(feature = "normal-phase-observer")]
                phase: phase_stats,
            })
        })();
        result.map_err(|error| error.to_string())
    })
}

fn proxy(
    source: SocketAddr,
    deadline: Instant,
    normal_phase: bool,
) -> io::Result<(SocketAddr, Worker<ProxyReport>)> {
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    let address = listener.local_addr()?;
    let worker = thread::spawn(move || {
        let result = (|| -> io::Result<ProxyReport> {
            let client = accept(&listener, deadline)?;
            let server = TcpStream::connect_timeout(&source, Duration::from_secs(5))?;
            client.set_nodelay(true)?;
            server.set_nodelay(true)?;
            let upstream = direction(
                client.try_clone()?,
                server.try_clone()?,
                deadline,
                normal_phase,
            );
            let downstream = direction(server, client, deadline, normal_phase);
            let up = join(upstream);
            let down = join(downstream);
            let up = up.map_err(io::Error::other)?;
            let down = down.map_err(io::Error::other)?;
            Ok(ProxyReport {
                bytes: [up.written, down.written],
                #[cfg(feature = "normal-phase-observer")]
                phase: [up.phase, down.phase],
            })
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

fn batch_observation(report: &CellBep52StorageReadyBatchFetchReportV1) -> Value {
    json!({
        "schema":"trnm-bep52-ready-batch-publication-v1",
        "successful_batches":report.successful_publication_batches,
        "published_chunks":report.published_chunks,
        "largest_batch":report.largest_publication_batch,
        "waiting_to_fill_batch":false,
        "additional_payload_copy":false,
        "per_chunk_nine_part_diagnostics":false
    })
}

struct ObserveOptions {
    experiment_start: Instant,
    normal_phase: bool,
    publication_trace: bool,
    ready_batch: bool,
    ready_batch_trace: bool,
    service_quantum: Option<CellBep52StorageServiceQuantumV1>,
    normal_batch_phase: bool,
    service_schedule: Option<CellBep52StorageServiceScheduleV1>,
    idle_wait_arm: Option<waiting::Arm>,
}

fn observe_with_options(
    fixture: &fixture::Fixture,
    sources: &[sources::SourcePeer],
    mode: &str,
    budget_on: bool,
    repeat: u32,
    deadline: Instant,
    options: ObserveOptions,
) -> Value {
    let ObserveOptions {
        experiment_start,
        normal_phase,
        publication_trace,
        ready_batch,
        ready_batch_trace,
        service_quantum,
        normal_batch_phase,
        service_schedule,
        idle_wait_arm,
    } = options;
    #[cfg(not(feature = "normal-phase-observer"))]
    let _ = (publication_trace, ready_batch_trace);
    let binding = &fixture.binding;
    let payload_bytes = binding.manifest().size();
    let mut row = json!({"mode":mode,"source_budget_on":budget_on,"repeat":repeat,
        "status":"RUNNING","payload_bytes":payload_bytes,
        "experiment_elapsed_before_ns":experiment_start.elapsed().as_nanos(),
        "original_deadline_remaining_before_ns":deadline.saturating_duration_since(Instant::now()).as_nanos()});
    if ready_batch {
        row["ready_batch_applicable"] = json!(mode.starts_with("parallel_"));
        // Failed calls have no successful aggregate report; null is not zero.
        row["ready_batch_publication"] = Value::Null;
    }
    if ready_batch_trace {
        row["ready_batch_trace_applicable"] = json!(mode.starts_with("parallel_"));
        row["ready_batch_trace"] = Value::Null;
    }
    if service_quantum.is_some() {
        row["service_quantum_applicable"] = json!(mode.starts_with("parallel_"));
        row["service_quantum"] = Value::Null;
    }
    if service_schedule.is_some() {
        row["service_schedule_applicable"] = json!(mode.starts_with("parallel_"));
        row["service_schedule"] = Value::Null;
    }
    if normal_batch_phase {
        row["normal_batch_phase_applicable"] = json!(mode.starts_with("parallel_"));
        row["normal_batch_phase"] = Value::Null;
    }
    let result = (|| -> Result<(), Box<dyn Error>> {
        let directory = tempfile::tempdir()?;
        let destination =
            CellStoreV1::open(&directory.path().join("destination.sqlite"), config())?;
        let count = if mode == "parallel_2_w64" { 2 } else { 1 };
        let accept_deadline = (Instant::now() + Duration::from_secs(60)).min(deadline);
        let mut endpoints = Vec::new();
        let mut receivers = Vec::new();
        let mut proxies = Vec::new();
        for source in &sources[..count] {
            let (endpoint, worker) = proxy(source.address, accept_deadline, normal_phase)?;
            endpoints.push(endpoint);
            proxies.push(worker);
            receivers.push(source.request(budget_on, accept_deadline)?);
        }
        let mut session = CellBep52PeerSessionV1::new([214; 32], limits(deadline))?;
        #[cfg(feature = "normal-phase-observer")]
        let diagnostics = if normal_phase {
            let operation_id = publication_trace.then(|| {
                format!(
                    "manifest:{}/mode:{mode}/metered:{}/repeat:{repeat}",
                    digest_hex(binding.manifest_id()),
                    u8::from(budget_on)
                )
            });
            Some(phase::FetchDiagnostics::begin(operation_id.as_deref())?)
        } else {
            None
        };
        #[cfg(feature = "normal-phase-observer")]
        let trace_diagnostics = if ready_batch_trace {
            Some(
                trnm_data_availability::ready_batch_observer::Collector::begin(&format!(
                    "manifest:{}/mode:{mode}/metered:{}/repeat:{repeat}",
                    digest_hex(binding.manifest_id()),
                    u8::from(budget_on)
                ))?,
            )
        } else {
            None
        };
        #[cfg(feature = "normal-phase-observer")]
        let batch_diagnostics = if normal_batch_phase && mode.starts_with("parallel_") {
            Some(phase::BatchFetchDiagnostics::begin()?)
        } else {
            None
        };
        #[cfg(unix)]
        let mut wait_controller = idle_wait_arm
            .filter(|_| mode.starts_with("parallel_"))
            .and_then(waiting::Arm::controller);
        let start_cpu = cpu_ns(false);
        let start_thread = cpu_ns(true);
        let start = Instant::now();
        let mut batch_publication = None;
        let mut service_observation = None;
        let mut scheduling_observation = None;
        let result = match mode {
            "legacy_w1" => fetch_cell_bep52_storage_v2(
                &destination,
                binding,
                &endpoints,
                *b"-CV2001-read-peer001",
                &mut session,
            )
            .map(|report| (report, 1, MAX_CHUNK_BYTES as usize)),
            "window_w8" | "window_w64" => {
                let window =
                    CellBep52StorageRequestWindowV1::new(if mode == "window_w8" { 8 } else { 64 })?;
                fetch_cell_bep52_storage_windowed_v2(
                    &destination,
                    binding,
                    &endpoints,
                    *b"-CV2001-read-peer001",
                    window,
                    &mut session,
                )
                .map(|report| (report, 1, MAX_CHUNK_BYTES as usize))
            }
            "parallel_1_w64" | "parallel_2_w64" => {
                let policy = CellBep52StorageParallelismV1::new(
                    count,
                    CellBep52StorageRequestWindowV1::new(64)?,
                )?;
                let fetched = if let Some(schedule) = service_schedule {
                    #[cfg(unix)]
                    let fetched = if let Some(wait) = wait_controller.as_mut() {
                        fetch_cell_bep52_storage_parallel_ready_wait_v1(
                            &destination,
                            binding,
                            &endpoints,
                            *b"-CV2001-read-peer001",
                            policy,
                            wait,
                            &mut session,
                        )
                    } else {
                        fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
                            &destination,
                            binding,
                            &endpoints,
                            *b"-CV2001-read-peer001",
                            policy,
                            schedule,
                            &mut session,
                        )
                    };
                    #[cfg(not(unix))]
                    let fetched = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
                        &destination,
                        binding,
                        &endpoints,
                        *b"-CV2001-read-peer001",
                        policy,
                        schedule,
                        &mut session,
                    );
                    fetched.map(|report| {
                        scheduling_observation = Some(scheduling::observation(&report.scheduling));
                        service_observation =
                            Some(scheduling::service(&report.ready_quantum.service));
                        batch_publication =
                            Some(batch_observation(&report.ready_quantum.ready_batch));
                        report.ready_quantum.ready_batch.parallel
                    })
                } else if let Some(quantum) = service_quantum {
                    fetch_cell_bep52_storage_parallel_ready_quantum_v1(
                        &destination, binding, &endpoints, *b"-CV2001-read-peer001",
                        policy, quantum, &mut session,
                    ).map(|report| {
                        service_observation = Some(json!({
                            "schema":"trnm-bep52-ready-quantum-service-v1",
                            "unit":"existing nonblocking ActivePeer::step calls, not frames",
                            "maximum_steps_per_peer_round":report.service.maximum_steps_per_peer_round,
                            "step_calls":report.service.step_calls,
                            "peer_service_rounds":report.service.peer_service_rounds,
                            "largest_peer_service_calls":report.service.largest_peer_service_calls,
                            "complete":report.service.complete(),
                            "includes_setup_or_control_window":false,
                            "wait_to_fill_batch":false
                        }));
                        batch_publication = Some(batch_observation(&report.ready_batch));
                        report.ready_batch.parallel
                    })
                } else if ready_batch {
                    fetch_cell_bep52_storage_parallel_ready_batch_v1(
                        &destination,
                        binding,
                        &endpoints,
                        *b"-CV2001-read-peer001",
                        policy,
                        &mut session,
                    )
                    .map(|report| {
                        batch_publication = Some(batch_observation(&report));
                        report.parallel
                    })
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
                fetched.map(|report| {
                    (
                        report.fetch,
                        report.peak_active_peers,
                        report.peak_staged_payload_bytes,
                    )
                })
            }
            _ => return Err("unknown fixed observer mode".into()),
        };
        row["client_fetch_wall_ns"] = json!(start.elapsed().as_nanos());
        row["client_fetch_thread_cpu_ns"] = json!(cpu_ns(true)
            .zip(start_thread)
            .map(|(end, start)| end.saturating_sub(start)));
        row["client_network"] = sources::network(session.usage());
        row["client_error"] = json!(result.as_ref().err().map(ToString::to_string));
        if let Some(publication) = batch_publication {
            row["ready_batch_publication"] = publication;
        }
        if let Some(service) = service_observation {
            row["service_quantum"] = service;
        }
        if let Some(scheduling) = scheduling_observation {
            row["service_schedule"] = scheduling;
        }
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
        let complete_ns = start.elapsed().as_nanos();
        row["complete_transfer_wall_ns"] = json!(complete_ns);
        row["complete_transfer_process_cpu_ns"] = json!(cpu_ns(false)
            .zip(start_cpu)
            .map(|(end, start)| end.saturating_sub(start)));
        if let Some(arm) = idle_wait_arm {
            #[cfg(unix)]
            let report = wait_controller.as_ref().map(|wait| wait.report().json());
            #[cfg(not(unix))]
            let report = None;
            // The caller-owned report survives fetch errors. Serialize only
            // after the original complete-transfer wall/CPU boundary.
            row["idle_wait_comparison"] = waiting::observation(
                arm,
                mode.starts_with("parallel_"),
                normal_batch_phase,
                report,
            );
        }
        #[cfg(feature = "normal-phase-observer")]
        if let Some(diagnostics) = diagnostics {
            row["normal_phase"] = diagnostics.finish(
                start,
                complete_ns,
                binding.manifest().chunks().len(),
                session.usage().received_bytes,
                session.usage().sent_bytes,
                &proxy_results,
            );
        }
        #[cfg(feature = "normal-phase-observer")]
        if let Some(diagnostics) = trace_diagnostics {
            row["ready_batch_trace"] = diagnostics.finish().json();
        }
        #[cfg(feature = "normal-phase-observer")]
        if let Some(diagnostics) = batch_diagnostics {
            row["normal_batch_phase"] = diagnostics.finish(
                binding.manifest().chunks().len(),
                &row["ready_batch_publication"],
                result.is_ok(),
                session.usage().received_bytes,
                session.usage().sent_bytes,
            );
        }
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
        let (report, active, staging) = result?;
        if idle_wait_arm.is_some() && row["idle_wait_comparison"]["complete_declared_scope"] != true
        {
            return Err("incomplete explicit idle-wait observation".into());
        }
        if service_schedule.is_some()
            && mode.starts_with("parallel_")
            && row["service_schedule"]["complete"] != true
        {
            return Err(
                "incomplete scheduling counters; successful fetch is not diagnostic completeness"
                    .into(),
            );
        }
        if service_quantum.is_some()
            && mode.starts_with("parallel_")
            && row["service_quantum"]["complete"] != true
        {
            return Err("incomplete service-quantum counters; successful fetch is not diagnostic completeness".into());
        }
        let receipts: Vec<_> = source_results.into_iter().collect::<Result<_, _>>()?;
        let pipes: Vec<_> = proxy_results.into_iter().collect::<Result<_, _>>()?;
        if receipts.iter().any(|receipt| receipt.error.is_some()) {
            return Err("source operation refused; cumulative charges retained".into());
        }
        let server_sent: u64 = receipts.iter().map(|receipt| receipt.sent_bytes).sum();
        let server_received: u64 = receipts.iter().map(|receipt| receipt.received_bytes).sum();
        let pipe_up: u64 = pipes.iter().map(|pair| pair.bytes[0]).sum();
        let pipe_down: u64 = pipes.iter().map(|pair| pair.bytes[1]).sum();
        if server_sent != session.usage().received_bytes
            || server_received != session.usage().sent_bytes
            || pipe_up != server_received
            || pipe_down != server_sent
        {
            return Err("actual source/proxy/client wire counts differ".into());
        }
        destination.verify_complete(binding.manifest())?;
        if report.downloaded_bytes != payload_bytes || session.usage().completed_fetches != 1 {
            return Err("complete payload/fetch mismatch".into());
        }
        row["verified_goodput_mib_s"] =
            json!((payload_bytes as f64 / 1_048_576.0) / (complete_ns as f64 / 1e9));
        row["supplying_peers"] = json!(report.supplying_peers.len());
        row["active_peers"] = json!(active);
        row["original_payload_staging_bound_or_observed_peak"] = json!(staging);
        row["complete_payload_verified"] = json!(true);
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

fn main() -> Result<(), Box<dyn Error>> {
    let arguments: Vec<_> = std::env::args().skip(1).collect();
    let invocation = selection::Invocation::parse(&arguments)?;
    let matrix = invocation.matrix;
    let normal_phase = invocation.normal_phase;
    let publication_trace = invocation.publication_trace;
    let planned_cases = invocation.cases();
    let mut failed = 0;
    #[cfg(feature = "normal-phase-observer")]
    let mut diagnostic_failed = 0;
    for payload_bytes in invocation.payload_sizes() {
        let fixture = fixture::create(payload_bytes)?;
        let start = Instant::now();
        let deadline = start + Duration::from_secs(500);
        let policies = [
            sources::Policy::new(&fixture, 0, matrix),
            sources::Policy::new(&fixture, 1, matrix),
        ];
        let mut preregistration = json!({
            "schema":invocation.schema(),
            "event":"preregistered_limits", "qualification":"HOLD_NO_GO", "production_activation":false,
            "payload_bytes":payload_bytes,"repetitions_per_arm_mode":3,
            "modes":matrix.modes(),
            "source_work_arms":["off","on"],"per_peer_limits":policies.map(sources::Policy::json),
            "aggregate_limits_per_arm":sources::Policy::aggregate(&policies),
            "original_deadline_after_experiment_start_ns":500_000_000_000_u64,
            "request_timeout_ns":5_000_000_000_u64,
            "source_owners":"one per logical peer and arm; kept across all connections/repeats; never cloned, replenished or recreated",
            "source_concurrency":"one synchronous connection per logical service; two services on same physical host; no independent fault-domain claim",
            "source_preparation":"inside serve_member after accepted connection; included in both arms' complete transfer time and actual source CPU",
            "payload_sha256":digest_hex(fixture.binding.manifest().payload_sha256()),
            "manifest_id":digest_hex(fixture.binding.manifest_id()),"mapping_id":digest_hex(fixture.binding.mapping_id()),
            "release_plan_commitment":hex::encode(fixture.plan.commitment()),
            "tensor_contract":digest_hex(fixture.tensor_contract),"complete_fixture_and_tensor_validated":true,
            "fixture_preparation_ns":fixture.fixture_preparation_ns,
            "source_sha256":{
                "observer":hex::encode(Sha256::digest(include_bytes!("parallel_throughput_observer.rs"))),
                "fixture":hex::encode(Sha256::digest(include_bytes!("parallel_throughput_observer/fixture.rs"))),
                "sources":hex::encode(Sha256::digest(include_bytes!("parallel_throughput_observer/sources.rs"))),
                "selection":hex::encode(Sha256::digest(include_bytes!("parallel_throughput_observer/selection.rs")))
            }
        });
        if matches!(matrix, Matrix::MatchedIo) {
            preregistration["comparison_scope"] = json!("window_w64 versus parallel_1_w64 compares I/O paths at one peer; parallel_1_w64 versus parallel_2_w64 compares peer count within the same nonblocking path, including complete-source preparation and setup costs");
            preregistration["parallel_setup"] = json!(if cfg!(unix) {
                "Unix nonblocking connect, handshake and metadata interleaved with the data phase"
            } else {
                "serial connect, handshake and metadata; no Unix setup-liveness qualification"
            });
        }
        if let Some(condition) = invocation.condition {
            preregistration["comparison_scope"] = json!("one predeclared normal condition; this invocation has no baseline/candidate or peer-count comparison");
            preregistration["modes"] = json!([condition.mode]);
            preregistration["source_work_arms"] =
                json!([if condition.budget_on { "on" } else { "off" }]);
            preregistration["planned_observations"] = json!(planned_cases.len());
            preregistration["selected_condition"] = json!({
                "schema":"trnm-bep52-single-condition-selection-v1",
                "payload_bytes":condition.payload_bytes,"mode":condition.mode,
                "source_budget_on":condition.budget_on,"repetitions":3,
                "parent_resource_profile":matrix.schema(),
                "original_numeric_caps_and_deadlines_unchanged":true,
                "skipped_conditions_not_executed_or_reported_as_pass":true,
                "full_matrix_qualification":false,
                "historical_full_matrix_failure_superseded":false,
                "scope":"new subset observation, not continuation of spent historical owners; no full-matrix or speedup qualification",
                "expected_connections_per_peer":[
                    {"off":invocation.expected_connections(0,false),"on":invocation.expected_connections(0,true)},
                    {"off":invocation.expected_connections(1,false),"on":invocation.expected_connections(1,true)}
                ]
            });
        }
        if invocation.ready_batch {
            preregistration["ready_batch"] = json!({
                "schema":"trnm-bep52-ready-batch-selection-v1",
                "applies_to_modes":["parallel_1_w64","parallel_2_w64"],
                "unchanged_control_mode":"window_w64",
                "parent_resource_profile":matrix.schema(),
                "policy":"publish only verified original buffers ready within one existing poll round; no wait to fill a batch",
                "maximum_batch_chunks":MAX_CELL_BEP52_PARALLEL_PEERS_V1,
                "payload_staging_bound":"unchanged maximum peers times original 4 MiB chunk; no payload copy",
                "store_transaction":"existing per-member validation, writer permit, checkpoint, FULL commit and postchecks",
                "error_semantics":"batch store error ends operation; earlier commits remain; commit/postcommit error does not imply no publication",
                "per_chunk_nine_part_diagnostics":false,
                "original_numeric_caps_and_deadlines_unchanged":true,
                "original_owner_lifetimes_unchanged":true
            });
        }
        if invocation.ready_batch_trace {
            preregistration["ready_batch_trace"] = json!({
                "schema":"trnm-ready-batch-cas-publication-trace-v1",
                "explicit_opt_in":true,"capacity":64,
                "scope":"current consumer thread batch CAS calls; control window retains an empty trace",
                "identity":"operation/process/thread/generation/batch ordinal plus session and manifest pins",
                "duration":"whole batch API call, including member validation, writer admission, commit and postchecks",
                "returned_err_does_not_prove_no_publication":true,
                "per_chunk_nine_part_diagnostics":false,"measurement_cost_subtracted":false,
                "overflow":"incomplete diagnostic; original operation result retained"
            });
        }
        if let Some(quantum) = invocation.service_quantum {
            preregistration["service_quantum"] = json!({
                "schema":"trnm-bep52-ready-quantum-selection-v1",
                "maximum_steps_per_peer_round":quantum.maximum(),
                "unit":"existing nonblocking ActivePeer::step calls, not frames",
                "fixed_choices":[1,64],
                "stops_on":["no progress","complete original chunk","original error"],
                "commit_boundary":"existing all-peer round end",
                "counts":"actual attempted data steps including errors; setup and control-window excluded",
                "counter_overflow":"null and incomplete, never valid zero",
                "fairness_scope":"at most peers times Q calls per round, not a wall-time bound",
                "old_api_and_ready_batch_api_quantum":1,
                "request_window_unchanged":true,
                "original_numeric_caps_and_deadlines_unchanged":true,
                "original_owner_lifetimes_unchanged":true
            });
        }
        if let Some(schedule) = invocation.service_schedule {
            preregistration["service_schedule"] = scheduling::preregistration(schedule);
            if matches!(schedule, CellBep52StorageServiceScheduleV1::RoundRobin(_)) {
                preregistration["service_quantum"]["stops_on"] = json!([
                    "complete sweep without network progress",
                    "complete original chunk",
                    "original error",
                    "per-peer quantum"
                ]);
            }
        }
        if let Some(arm) = invocation.idle_wait_arm {
            preregistration["idle_wait_comparison"] =
                waiting::preregistration(arm, invocation.normal_batch_phase);
        }
        #[cfg(feature = "normal-phase-observer")]
        if normal_phase {
            preregistration["normal_phase"] = phase::preregistration(publication_trace);
        }
        #[cfg(feature = "normal-phase-observer")]
        if invocation.normal_batch_phase {
            preregistration["normal_batch_phase"] = phase::batch_preregistration();
        }
        emit(preregistration)?;
        let mut peers = Vec::new();
        for peer in 0..2 {
            peers.push(sources::start(&fixture, peer, deadline, matrix)?);
        }
        for case in &planned_cases {
            let mode = case.mode;
            let budget_on = case.budget_on;
            let repeat = case.repeat;
            let row = observe_with_options(
                &fixture,
                &peers,
                mode,
                budget_on,
                repeat,
                deadline,
                ObserveOptions {
                    experiment_start: start,
                    normal_phase,
                    publication_trace,
                    ready_batch: invocation.ready_batch,
                    ready_batch_trace: invocation.ready_batch_trace,
                    service_quantum: invocation.service_quantum,
                    normal_batch_phase: invocation.normal_batch_phase,
                    service_schedule: invocation.service_schedule,
                    idle_wait_arm: invocation.idle_wait_arm,
                },
            );
            failed += usize::from(row["status"] != "PASS_LOCAL_OBSERVATION");
            #[cfg(feature = "normal-phase-observer")]
            if (normal_phase && row["normal_phase"]["complete_declared_scope"] != true)
                || (invocation.normal_batch_phase
                    && row["normal_batch_phase_applicable"] == true
                    && row["normal_batch_phase"]["complete_declared_scope"] != true)
            {
                diagnostic_failed += 1;
            }
            #[cfg(feature = "normal-phase-observer")]
            if invocation.ready_batch_trace && row["ready_batch_trace"]["complete"] != true {
                diagnostic_failed += 1;
            }
            emit(json!({
                "schema":invocation.schema(),"event":"observation",
                "qualification":"HOLD_NO_GO","production_activation":false,
                "network":"loopback TCP with bounded timestamped delay queues; all services/client/proxies on one host; not WAN",
                "proxy_one_way_delay_ns":(RTT/2).as_nanos(),"proxy_queue_segments":QUEUE_SEGMENTS,"proxy_segment_bytes":SEGMENT_BYTES,
                "proxy_policy":"independent reader/writer; earliest release timestamp; bounded backpressure; no configured bandwidth or loss",
                "source_pages":"warm/unspecified OS page cache; fresh destination SQLite per row",
                "timing_scope":"native fetch plus all source completion receipts and all proxy forwarding; includes source preparation, full original checks, CAS writes and native ordered full readback",
                "cpu_scope":"whole process over complete-transfer interval; client thread over native fetch; each source thread over accept/serve; budget CPU excludes caller accept/wait",
                "throughput_scope":"one valid synthetic tensor member, not full model loading or release activation; other version members validated in fixture setup",
                "physical_io_and_peak_rss_measured":false,
                "payload_sha256":digest_hex(fixture.binding.manifest().payload_sha256()),
                "manifest_id":digest_hex(fixture.binding.manifest_id()),"observation":row
            }))?;
        }
        let mut source_failure = false;
        for (peer, source) in peers.into_iter().enumerate() {
            let result = source.finish();
            if let Ok(final_state) = &result {
                source_failure |= final_state["budget_on_network"]["connections"]
                    != invocation.expected_connections(peer, true)
                    || final_state["budget_off_network"]["connections"]
                        != invocation.expected_connections(peer, false);
            } else {
                source_failure = true;
            }
            emit(json!({"schema":invocation.schema(),"event":"source_final",
                "payload_bytes":payload_bytes,"logical_source_peer":peer,
                "state":result.as_ref().ok(),"error":result.as_ref().err()}))?;
        }
        failed += usize::from(source_failure);
    }
    #[cfg(feature = "normal-phase-observer")]
    if diagnostic_failed != 0 {
        return Err(format!("{diagnostic_failed} incomplete phase observations and {failed} original observation/final-owner failures retained above").into());
    }
    if failed != 0 {
        return Err(
            format!("{failed} failed observations/final-owner checks retained above").into(),
        );
    }
    Ok(())
}

// Keep the existing independently qualified fresh-current controls unchanged.
#[cfg(test)]
fn observe(
    fixture: &fixture::Fixture,
    sources: &[sources::SourcePeer],
    mode: &str,
    budget_on: bool,
    repeat: u32,
    deadline: Instant,
    experiment_start: Instant,
) -> Value {
    observe_with_options(
        fixture,
        sources,
        mode,
        budget_on,
        repeat,
        deadline,
        ObserveOptions {
            experiment_start,
            normal_phase: false,
            publication_trace: false,
            ready_batch: false,
            ready_batch_trace: false,
            service_quantum: None,
            normal_batch_phase: false,
            service_schedule: None,
            idle_wait_arm: None,
        },
    )
}

#[cfg(test)]
#[path = "parallel_throughput_observer/fresh_current_tests.rs"]
mod fresh_current_tests;
