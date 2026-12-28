//! Narrow native endpoint for a separately identified real third-party client.
//! A local interoperability observation is not a production qualification.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs,
    io::{self, Write},
    net::{SocketAddr, TcpListener, TcpStream},
    path::Path,
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

#[path = "parallel_throughput_observer/fixture.rs"]
mod fixture;

// Three original chunks, including a non-power-of-two, short final leaf.
// The 252-byte tail preserves F32 tensor alignment in the complete fixture.
const PAYLOAD_BYTES: usize = 8 * 1024 * 1024 + 252;
const ORIGINAL_CHUNKS: usize = 3;
const OPERATION_SECONDS: u64 = 90;

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 48 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 32,
    }
}

fn emit(value: Value) -> Result<(), Box<dyn Error>> {
    println!("{}", serde_json::to_string(&value)?);
    io::stdout().flush()?;
    Ok(())
}

fn identity(fixture: &fixture::Fixture) -> Value {
    let binding = &fixture.binding;
    json!({
        "payload_bytes":binding.manifest().size(),
        "payload_sha256":digest_hex(binding.manifest().payload_sha256()),
        "manifest_id":digest_hex(binding.manifest_id()),
        "mapping_id":digest_hex(binding.mapping_id()),
        "full_v2_info_hash":digest_hex(binding.info_hash()),
        "pieces_root":digest_hex(binding.pieces_root()),
        "release_plan_commitment":hex::encode(fixture.plan.commitment()),
        "tensor_contract":digest_hex(fixture.tensor_contract),
        "original_chunk_bytes":binding.manifest().chunk_bytes(),
        "chunks":binding.manifest().chunks().iter().enumerate().map(|(index,chunk)|json!({
            "index":index,"bytes":chunk.size,"sha256":digest_hex(chunk.sha256)
        })).collect::<Vec<_>>(),
        "metainfo_sha256":hex::encode(Sha256::digest(binding.metainfo_bytes())),
        "manifest_encoding_sha256":hex::encode(Sha256::digest(binding.manifest().encode()))
    })
}

fn export(fixture: &fixture::Fixture, path: &Path) -> Result<(), Box<dyn Error>> {
    fs::create_dir(path)?;
    let payload = path.join("payload");
    fs::create_dir(&payload)?;
    fs::copy(
        fixture._directory.path().join("base.safetensors"),
        payload.join("cell.bin"),
    )?;
    fs::write(path.join("cell.torrent"), fixture.binding.metainfo_bytes())?;
    fs::write(path.join("cell.info"), fixture.binding.info_bytes())?;
    fs::write(path.join("cell.cbm2"), fixture.binding.mapping_bytes())?;
    fs::write(path.join("cell.tcm1"), fixture.binding.manifest().encode())?;
    fs::write(
        path.join("fixture.json"),
        serde_json::to_vec_pretty(&identity(fixture))?,
    )?;
    emit(json!({"event":"exported","identity":identity(fixture),
        "fixture_preparation_ns":fixture.fixture_preparation_ns,
        "scope":"valid complete synthetic version; one tensor member exported; no model efficacy"}))
}

fn check_export(fixture: &fixture::Fixture, path: &Path) -> Result<(), Box<dyn Error>> {
    let expected: Value = serde_json::from_slice(&fs::read(path.join("fixture.json"))?)?;
    if expected != identity(fixture)
        || fs::read(path.join("cell.torrent"))? != fixture.binding.metainfo_bytes()
        || fs::read(path.join("cell.info"))? != fixture.binding.info_bytes()
        || fs::read(path.join("cell.cbm2"))? != fixture.binding.mapping_bytes()
        || fs::read(path.join("cell.tcm1"))? != fixture.binding.manifest().encode()
    {
        return Err("independently exported original binding changed".into());
    }
    Ok(())
}

fn network(usage: &CellBep52PeerUsageV1) -> Value {
    json!({"connections":usage.connection_attempts,"received_bytes":usage.received_bytes,
        "sent_bytes":usage.sent_bytes,"received_messages":usage.received_messages,
        "sent_messages":usage.sent_messages,"refused_connections":usage.refused_connections,
        "completed_fetches":usage.completed_fetches})
}

fn accept(listener: &TcpListener, deadline: Instant) -> io::Result<TcpStream> {
    loop {
        if Instant::now() >= deadline {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "original interop deadline",
            ));
        }
        match listener.accept() {
            Ok((stream, _)) => return Ok(stream),
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                thread::sleep(Duration::from_millis(1))
            }
            Err(error) => return Err(error),
        }
    }
}

fn serve(fixture: &fixture::Fixture, endpoint_file: &Path) -> Result<(), Box<dyn Error>> {
    let store = CellStoreV1::open_read_only(&fixture.source_path)?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let expected = CellVersionLoaderContextV1 {
        commitment: fixture.plan.version().commitment(),
        model: &fixture.model,
        environment: &fixture.environment,
    };
    let reservation = CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: 1,
        max_received_bytes: 2 << 20,
        max_sent_bytes: 16 << 20,
        max_messages: 4096,
        max_readback_bytes: fixture.plan.payload_bytes(),
        max_readback_chunks: fixture.plan.chunks(),
        max_readback_attempts: 1,
    };
    let mut source = CellBep52ReleaseSourceSessionV1::new(
        CellBep52ReleaseSessionV2::new(
            [231; 32],
            &fixture.plan,
            fixture.plan.commitment(),
            &expected,
            reservation,
        )?,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 16,
            max_reserved_read_bytes: 128 << 20,
            max_reserved_chunk_hash_bytes: 513 << 20,
            max_cpu_time: Duration::from_secs(2),
        },
    )?;
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    let endpoint = listener.local_addr()?;
    let ready = json!({"event":"ready","endpoint":endpoint.to_string(),"identity":identity(fixture),
        "original_deadline_seconds":OPERATION_SECONDS,"request_timeout_seconds":5,
        "max_connections":1,"max_received_bytes":2<<20,"max_sent_bytes":16<<20,
        "max_messages":4096,"max_chunk_loads":16,"max_reserved_read_bytes":128<<20,
        "max_reserved_chunk_hash_bytes":513<<20,"max_thread_cpu_ns":2_000_000_000_u64});
    let pending_endpoint = endpoint_file.with_extension("pending");
    fs::write(&pending_endpoint, serde_json::to_vec(&ready)?)?;
    fs::rename(pending_endpoint, endpoint_file)?;
    emit(ready)?;
    let started = Instant::now();
    let result = accept(&listener, deadline)
        .map_err(CellErrorV1::from)
        .and_then(|stream| {
            source.serve_member(
                &store,
                fixture.member_index,
                fixture.plan.commitment(),
                &expected,
                stream,
                *b"-CV2001-seed-peer001",
            )
        });
    let usage = source.source_usage();
    emit(
        json!({"event":"source_finished","status":if result.is_ok(){"PASS_NATIVE_SERVE"}else{"FAILED_OBSERVATION"},
        "error":result.as_ref().err().map(ToString::to_string),"wall_ns":started.elapsed().as_nanos(),
        "network":network(source.usage()),"source_work":{"chunk_loads":usage.chunk_loads,
        "reserved_read_bytes":usage.reserved_read_bytes,"reserved_chunk_hash_bytes":usage.reserved_chunk_hash_bytes,
        "cpu_time_ns":usage.cpu_time_ns,"cpu_scopes":usage.cpu_scopes,
        "cpu_clock_fault":usage.cpu_clock_fault,"refusal_latched":usage.refusal_latched},
        "qualification":"HOLD_NO_GO","production_activation":false}),
    )?;
    result?;
    Ok(())
}

fn fetch(
    fixture: &fixture::Fixture,
    endpoint: SocketAddr,
    destination: &Path,
) -> Result<(), Box<dyn Error>> {
    fs::create_dir(destination)?;
    let store = CellStoreV1::open(&destination.join("cache.sqlite"), config())?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let mut owner = CellBep52PeerSessionV1::new(
        [232; 32],
        CellBep52PeerLimitsV1 {
            deadline,
            request_timeout: Duration::from_secs(5),
            max_connections: 1,
            max_received_bytes: 16 << 20,
            max_sent_bytes: 2 << 20,
            max_messages: 4096,
        },
    )?;
    let started = Instant::now();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &store,
        &fixture.binding,
        &[endpoint],
        *b"-CV2001-read-peer001",
        CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(64)?)?,
        &mut owner,
    );
    let wall = started.elapsed().as_nanos();
    let cached: usize = fixture
        .binding
        .manifest()
        .chunks()
        .iter()
        .map(|chunk| {
            store
                .chunk(chunk.sha256)
                .map(|bytes| usize::from(bytes.is_some()))
        })
        .collect::<CellResultV1<Vec<_>>>()?
        .iter()
        .sum();
    emit(
        json!({"event":"fetch_returned","error":result.as_ref().err().map(ToString::to_string),
        "wall_ns":wall,"network":network(owner.usage()),"verified_cached_objects_after":cached,
        "report":result.as_ref().ok().map(|r|json!({"payload_bytes":r.fetch.payload_bytes,
        "downloaded_bytes":r.fetch.downloaded_bytes,"downloaded_chunks":r.fetch.downloaded_chunks,
        "cached_chunks_at_entry":r.fetch.cached_chunks,"supplying_peers":r.fetch.supplying_peers.len(),
        "peak_active_peers":r.peak_active_peers,"peak_staged_payload_bytes":r.peak_staged_payload_bytes}))}),
    )?;
    let report = result?;
    if report.fetch.downloaded_bytes != PAYLOAD_BYTES as u64
        || report.fetch.downloaded_chunks != ORIGINAL_CHUNKS
        || report.fetch.cached_chunks != 0
        || owner.usage().completed_fetches != 1
    {
        return Err("actual native cold payload accounting mismatch".into());
    }
    store.verify_complete(fixture.binding.manifest())?;
    store.materialize(fixture.binding.manifest(), &destination.join("cell.bin"))?;
    emit(
        json!({"event":"native_complete","status":"PASS_NATIVE_FETCH","identity":identity(fixture),
        "actual_downloaded_bytes":report.fetch.downloaded_bytes,"actual_downloaded_chunks":report.fetch.downloaded_chunks,
        "full_payload_verified":true,"qualification":"HOLD_NO_GO","production_activation":false}),
    )
}

fn main() -> Result<(), Box<dyn Error>> {
    let arguments: Vec<_> = std::env::args().collect();
    let mode = arguments.get(1).ok_or("expected export, serve, or fetch")?;
    let location = Path::new(arguments.get(2).ok_or("expected export directory")?);
    let fixture = fixture::create(PAYLOAD_BYTES)?;
    match mode.as_str() {
        "export" => export(&fixture, location),
        "serve" => {
            check_export(&fixture, location)?;
            serve(
                &fixture,
                Path::new(arguments.get(3).ok_or("expected endpoint file")?),
            )
        }
        "fetch" => {
            check_export(&fixture, location)?;
            fetch(
                &fixture,
                arguments.get(3).ok_or("expected peer endpoint")?.parse()?,
                Path::new(arguments.get(4).ok_or("expected fresh destination")?),
            )
        }
        _ => Err("unrecognized fixed interop mode".into()),
    }
}
