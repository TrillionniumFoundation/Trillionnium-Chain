//! Standalone development observation against the pinned native implementation.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs,
    io::{self, Read, Write},
    net::{Shutdown, SocketAddr, TcpListener, TcpStream},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;
mod fixture;
include!("helpers.rs");

type R<T> = Result<T, Box<dyn Error>>;
const SIZE: usize = 16 << 20;
const CLIENT: [u8; 20] = *b"-CV2001-read-peer001";

fn wire(u: &CellBep52PeerUsageV1) -> Value {
    json!([
        u.connection_attempts,
        u.received_bytes,
        u.sent_bytes,
        u.received_messages,
        u.sent_messages,
        u.refused_connections,
        u.completed_fetches
    ])
}
fn work(u: &CellBep52SourceWorkUsageV1) -> Value {
    json!([
        u.chunk_loads,
        u.reserved_read_bytes,
        u.reserved_chunk_hash_bytes,
        u.cpu_time_ns,
        u.cpu_scopes,
        u.cpu_clock_fault,
        u.refusal_latched
    ])
}
fn cache(store: &CellStoreV1) -> CellResultV1<Value> {
    let u = store.cache_usage()?;
    Ok(json!([u.logical_bytes, u.chunk_rows, u.manifest_rows]))
}

fn context(f: &fixture::Fixture) -> CellVersionLoaderContextV1<'_> {
    CellVersionLoaderContextV1 {
        commitment: f.plan.version().commitment(),
        model: &f.model,
        environment: &f.environment,
    }
}

fn populate(
    src: &CellStoreV1,
    dst: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    indices: &[u32],
) -> R<()> {
    let m = binding.manifest();
    dst.put_manifest(m.id(), &m.encode())?;
    for &index in indices {
        let c = &m.chunks()[index as usize];
        let data = src.chunk(c.sha256)?.ok_or("producer chunk absent")?;
        binding.verify_storage_chunk(index, &data)?;
        dst.put_chunk(c, &data)?;
    }
    for (i, c) in m.chunks().iter().enumerate() {
        assert_eq!(
            dst.chunk(c.sha256)?.is_some(),
            indices.contains(&(i as u32))
        );
    }
    Ok(())
}

fn release(f: &fixture::Fixture, deadline: Instant, divisor: u64) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: 2 / divisor,
        max_received_bytes: (64 << 20) / divisor,
        max_sent_bytes: (64 << 20) / divisor,
        max_messages: 10_000 / divisor,
        max_readback_bytes: f.plan.payload_bytes(),
        max_readback_chunks: f.plan.chunks(),
        max_readback_attempts: 1,
    }
}

fn serve(
    f: &fixture::Fixture,
    deadline: Instant,
    peer: usize,
    count: usize,
    striped: bool,
    indices: &[u32],
    origin: &CellStoreV1,
    listener: &TcpListener,
) -> R<Value> {
    let expected = context(f);
    let pin = f.plan.commitment();
    let limits = release(f, deadline, count as u64);
    let mut owner = CellBep52ReleaseSourceSessionV1::new(
        CellBep52ReleaseSessionV2::new([171 + peer as u8; 32], &f.plan, pin, &expected, limits)?,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 16 / count as u64,
            max_reserved_read_bytes: (128 << 20) / count as u64,
            max_reserved_chunk_hash_bytes: (514 << 20) / count as u64,
            max_cpu_time: Duration::from_secs(10 / count as u64),
        },
    )?;
    let store = cache(origin)?;
    let stream = accept(listener, deadline)?;
    let begin = Instant::now();
    let id = [51 + peer as u8; 20];
    let (result, w, c) = if striped {
        let mut partial = CellBep52ReleasePartialSourceSessionV1::new(owner);
        let r = partial.serve_member(
            origin,
            CellBep52PartialMemberV1 {
                member_index: f.member_index,
                storage_pieces: indices,
            },
            pin,
            &expected,
            stream,
            id,
        );
        (r, wire(partial.usage()), work(partial.source_usage()))
    } else {
        let r = owner.serve_member(origin, f.member_index, pin, &expected, stream, id);
        (r, wire(owner.usage()), work(owner.source_usage()))
    };
    Ok(
        json!({"error":result.err().map(|e|e.to_string()),"pieces":indices,"wire":w,"work":c,"cache":store,"service_ns":begin.elapsed().as_nanos()}),
    )
}

fn trial(mode: &str, delay: u8) -> R<Value> {
    let count = match mode {
        "window" | "parallel1" => 1,
        "parallel2" | "stripe2" => 2,
        _ => return Err("unsupported mode".into()),
    };
    let striped = mode == "stripe2";
    assert!([0, 20].contains(&delay));
    let start = Instant::now();
    let f = fixture::create(SIZE)?;
    let deadline = Instant::now() + Duration::from_secs(60);
    let expected = context(&f);
    let snap = comparison::snapshot(&f)?;
    let b = f.plan.payload_bytes();
    let n = f.plan.chunks();
    let source = CellStoreV1::open_read_only(&f.source_path)?;
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: b,
            max_chunks: n,
            deadline,
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(f.plan.version(), &source, &expected, &mut scan)?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, f.plan.bindings().to_vec())?;
    let pin = plan.commitment();
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("target.sqlite");
    let dst = CellStoreV1::open(&path, config())?;
    let mut bindings = Vec::new();
    for (i, bind) in f.plan.bindings().iter().enumerate() {
        if i != f.member_index {
            assert_eq!(bind.manifest().chunks().len(), 1);
            populate(&source, &dst, bind, &[0])?;
        }
        bindings.push(json!([
            hex::encode(bind.manifest_id()),
            hex::encode(bind.mapping_id()),
            hex::encode(bind.info_hash()),
            bind.manifest().size(),
            hex::encode(bind.manifest().payload_sha256()),
            bind.manifest().encode().len()
        ]));
    }
    let mut seeds = Vec::new();
    for peer in 0..count {
        let p = temp.path().join(format!("peer-{peer}.sqlite"));
        let store = CellStoreV1::open(&p, config())?;
        let indices: Vec<u32> = (0..4)
            .filter(|i| !striped || *i % 2 == peer as u32)
            .collect();
        populate(&source, &store, &f.binding, &indices)?;
        seeds.push((p, indices));
    }
    drop(source);
    // Remove only the complete fixture produced by this process.
    fs::remove_dir_all(f._directory.path())?;
    assert!(!f._directory.path().exists());
    let before = cache(&dst)?;
    let mut row = json!({"mode":mode,"delay":delay,"fixture_ns":f.fixture_preparation_ns,
 "identity":{"v2":hex::encode(f.plan.commitment()),"version":hex::encode(f.plan.version().commitment()),
 "tcv2":hex::encode(plan.content().commitment()),"v3":hex::encode(pin),"members":bindings,
 "info":hex::encode(f.binding.info_bytes()),"index":f.member_index},"initial":before,"removed":true});
    let ready = Instant::now();
    let ready_cpu = cpu_ns(false).ok_or("process CPU clock")?;
    let f = &f;
    thread::scope(|scope| -> R<()> {
        let mut endpoints = Vec::new();
        let mut workers = Vec::new();
        let mut proxies = Vec::new();
        for (peer, (p, indices)) in seeds.into_iter().enumerate() {
            let listener = TcpListener::bind("127.0.0.1:0")?;
            listener.set_nonblocking(true)?;
            let addr = listener.local_addr()?;
            if delay == 20 {
                let (ep, w) = proxy(addr, deadline, false)?;
                proxies.push(w);
                endpoints.push(ep);
            } else {
                endpoints.push(addr);
            }
            workers.push(scope.spawn(move || -> Result<Value, String> {
                let origin = CellStoreV1::open_read_only(&p).map_err(|e| e.to_string())?;
                serve(
                    f, deadline, peer, count, striped, &indices, &origin, &listener,
                )
                .map_err(|e| e.to_string())
            }));
        }
        let mut client = CellBep52PeerSessionV1::new([214; 32], limits(deadline))?;
        let window = CellBep52StorageRequestWindowV1::new(64)?;
        let tc = cpu_ns(false).ok_or("process CPU clock")?;
        let t = Instant::now();
        let outcome = if mode == "window" {
            fetch_cell_bep52_storage_windowed_v2(
                &dst,
                &f.binding,
                &endpoints,
                CLIENT,
                window,
                &mut client,
            )
            .map(|report| (report, Value::Null))
        } else {
            let policy = CellBep52StorageParallelismV1::new(count, window)?;
            fetch_cell_bep52_storage_parallel_v1(
                &dst,
                &f.binding,
                &endpoints,
                CLIENT,
                policy,
                &mut client,
            )
            .map(|r| {
                (
                    r.fetch,
                    json!([r.peak_active_peers, r.peak_staged_payload_bytes]),
                )
            })
        };
        let elapsed = t.elapsed().as_nanos();
        row["fetch_cpu_ns"] = json!(cpu_ns(false).ok_or("process CPU clock")? - tc);
        let sources = workers
            .into_iter()
            .map(|w| {
                w.join()
                    .expect("source thread")
                    .unwrap_or_else(|e| json!({"error":e}))
            })
            .collect::<Vec<_>>();
        let proxies = proxies
            .into_iter()
            .map(|w| {
                join(w)
                    .map(|r| json!(r.bytes))
                    .unwrap_or_else(|e| json!({"error":e}))
            })
            .collect::<Vec<_>>();
        let transfer_ns = ready.elapsed().as_nanos();
        row["fetch_ns"] = json!(elapsed);
        row["transfer_ns"] = json!(transfer_ns);
        row["client"] = wire(client.usage());
        row["sources"] = json!(sources);
        row["proxies"] = json!(proxies);
        match outcome {
            Ok((r, peak)) => {
                assert_eq!(r.manifest_id, f.binding.manifest_id());
                assert_eq!(r.mapping_id, f.binding.mapping_id());
                assert_eq!(r.info_hash, f.binding.info_hash());
                row["fetch"] = json!([
                    r.payload_bytes,
                    r.downloaded_bytes,
                    r.downloaded_chunks,
                    r.cached_chunks,
                    r.supplying_peers.len(),
                    hex::encode(r.payload_sha256)
                ]);
                row["peak"] = peak;
            }
            Err(e) => {
                row["error"] = json!(e.to_string());
            }
        }
        Ok(())
    })?;
    row["setup_ns"] = json!(ready.duration_since(start).as_nanos());
    drop(dst);
    if row.get("error").is_some() {
        return Ok(row);
    }
    let read = Instant::now();
    let dst = CellStoreV1::open_read_only(&path)?;
    let mut reader = CellBep52ReleaseContentSessionV3::new(
        [202; 32],
        &plan,
        pin,
        &expected,
        CellBep52ReleaseContentLimitsV3 {
            release: release(f, deadline, 1),
            max_member_attempts: 4,
            max_member_scan_bytes: 2 * b,
            max_member_scan_chunks: 2 * n,
        },
    )?;
    let observation = reader.verify_complete(&dst, pin, &expected)?;
    assert_eq!(observation.plan_commitment(), pin);
    assert!(observation.verified_content().content() == plan.content());
    let u = observation.readback_usage();
    let read_ns = read.elapsed().as_nanos();
    let computed =
        comparison::compute(f, &snap, &dst, [178; 32], deadline, &AtomicBool::new(false))?;
    let complete = ready.elapsed().as_nanos();
    row["complete_cpu_ns"] = json!(cpu_ns(false).ok_or("process CPU clock")? - ready_cpu);
    bound(deadline)?;
    row["read_ns"] = json!(read_ns);
    row["readback"] = json!([
        u.attempts,
        u.completed,
        u.reserved_bytes,
        u.reserved_chunks,
        reader.member_usage().attempts,
        reader.usage().connection_attempts
    ]);
    row["complete_ns"] = json!(complete);
    row["final"] = cache(&dst)?;
    row["compute"] = computed;
    Ok(row)
}
fn main() -> R<()> {
    let args: Vec<_> = std::env::args().collect();
    println!("{}", trial(&args[1], args[2].parse()?)?);
    Ok(())
}
