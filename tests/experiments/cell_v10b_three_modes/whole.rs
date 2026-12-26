//! Complete cold union through one V3 member and readback owner.
include!("foundation.rs");

type Offer = (usize, Vec<u32>, TcpListener);
fn budget(f: &fixture::Fixture, deadline: Instant, count: usize) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        max_connections: 6 / count as u64,
        ..release(f, deadline, count as u64)
    }
}
fn source(
    f: &fixture::Fixture,
    deadline: Instant,
    peer: usize,
    count: usize,
    stripe: bool,
    path: &std::path::Path,
    offers: Vec<Offer>,
) -> R<Value> {
    let origin = CellStoreV1::open_read_only(path)?;
    let expected = context(f);
    let pin = f.plan.commitment();
    let mut seed = CellBep52ReleaseSourceSessionV1::new(
        CellBep52ReleaseSessionV2::new(
            [171 + peer as u8; 32],
            &f.plan,
            pin,
            &expected,
            budget(f, deadline, count),
        )?,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 24 / count as u64,
            max_reserved_read_bytes: (192 << 20) / count as u64,
            max_reserved_chunk_hash_bytes: (768 << 20) / count as u64,
            max_cpu_time: Duration::from_secs(10 / count as u64),
        },
    )?;
    let mut rows = Vec::new();
    let id = [51 + peer as u8; 20];
    if stripe {
        let mut partial = CellBep52ReleasePartialSourceSessionV1::new(seed);
        for (i, pieces, listener) in offers {
            let stream = accept(&listener, deadline)?;
            partial.serve_member(
                &origin,
                CellBep52PartialMemberV1 {
                    member_index: i,
                    storage_pieces: &pieces,
                },
                pin,
                &expected,
                stream,
                id,
            )?;
            rows.push(json!([
                i,
                pieces,
                wire(partial.usage()),
                work(partial.source_usage())
            ]));
        }
    } else {
        for (i, pieces, listener) in offers {
            let stream = accept(&listener, deadline)?;
            seed.serve_member(&origin, i, pin, &expected, stream, id)?;
            rows.push(json!([
                i,
                pieces,
                wire(seed.usage()),
                work(seed.source_usage())
            ]));
        }
    }
    Ok(json!([cache(&origin)?, rows]))
}
fn trial(mode: &str, delay: u8) -> R<Value> {
    let count = match mode {
        "parallel1" => 1,
        "parallel2" | "stripe2" => 2,
        _ => return Err("unsupported mode".into()),
    };
    assert!([0, 20].contains(&delay));
    let stripe = mode == "stripe2";
    let start = Instant::now();
    let f = fixture::create(SIZE)?;
    let deadline = Instant::now() + Duration::from_secs(60);
    let expected = context(&f);
    let snap = comparison::snapshot(&f)?;
    let b = f.plan.payload_bytes();
    let n = f.plan.chunks();
    let original = CellStoreV1::open_read_only(&f.source_path)?;
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: b,
            max_chunks: n,
            deadline,
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(f.plan.version(), &original, &expected, &mut scan)?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, f.plan.bindings().to_vec())?;
    let pin = plan.commitment();
    let temp = tempfile::tempdir()?;
    let mut seeds = Vec::new();
    assert_eq!(f.member_index, 0);
    for peer in 0..count {
        let path = temp.path().join(format!("peer-{peer}.sqlite"));
        let store = CellStoreV1::open(&path, config())?;
        let mut held = Vec::new();
        for (i, bind) in f.plan.bindings().iter().enumerate() {
            if i != 0 && (i - 1) % count != peer {
                continue;
            }
            let indices: Vec<u32> = (0..bind.manifest().chunks().len() as u32)
                .filter(|j| !stripe || i != 0 || *j % 2 == peer as u32)
                .collect();
            populate(&original, &store, bind, &indices)?;
            held.push((i, indices));
        }
        seeds.push((path, held));
    }
    drop(original);
    fs::remove_dir_all(f._directory.path())?;
    assert!(!f._directory.path().exists());
    let ready = Instant::now();
    let clock = cpu_ns(false).ok_or("process clock")?;
    let path = temp.path().join("receiver.sqlite");
    let dst = CellStoreV1::open(&path, config())?;
    let mut row = json!({"mode":mode,"delay":delay,"initial":cache(&dst)?,"removed":true,
 "v3":hex::encode(pin),"setup_ns":ready.duration_since(start).as_nanos(),"fixture_ns":f.fixture_preparation_ns});
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [202; 32],
        &plan,
        pin,
        &expected,
        CellBep52ReleaseContentLimitsV3 {
            release: budget(&f, deadline, 1),
            max_member_attempts: 4,
            max_member_scan_bytes: 2 * b,
            max_member_scan_chunks: 2 * n,
        },
    )?;
    let f = &f;
    thread::scope(|scope| -> R<()> {
        let mut endpoints = vec![Vec::new(); 4];
        let mut workers = Vec::new();
        let mut proxies = Vec::new();
        for (peer, (p, held)) in seeds.into_iter().enumerate() {
            let mut offers = Vec::new();
            for (i, indices) in held {
                let listener = TcpListener::bind("127.0.0.1:0")?;
                listener.set_nonblocking(true)?;
                let addr = listener.local_addr()?;
                if delay == 20 {
                    let (ep, w) = proxy(addr, deadline, false)?;
                    proxies.push(w);
                    endpoints[i].push(ep);
                } else {
                    endpoints[i].push(addr);
                }
                offers.push((i, indices, listener));
            }
            workers.push(scope.spawn(move || {
                source(f, deadline, peer, count, stripe, &p, offers).map_err(|e| e.to_string())
            }));
        }
        let mut members = Vec::new();
        let t = Instant::now();
        for (i, list) in endpoints.iter().enumerate() {
            let at = Instant::now();
            let policy = CellBep52StorageParallelismV1::new(
                list.len(),
                CellBep52StorageRequestWindowV1::new(64)?,
            )?;
            let result = owner.fetch_member_parallel(
                &dst,
                i,
                pin,
                &expected,
                CellBep52ReleaseParallelPeersV1 {
                    endpoints: list,
                    local_peer_id: CLIENT,
                    policy,
                },
            )?;
            let ns = at.elapsed().as_nanos();
            let r = result.fetch;
            let m = owner.member_usage();
            assert_eq!(owner.operation_id(), [202; 32]);
            assert_eq!(owner.deadline(), deadline);
            members.push(json!({"index":i,"payload":hex::encode(r.payload_sha256),"manifest":hex::encode(r.manifest_id),
    "fetch":[r.payload_bytes,r.cached_chunks,r.downloaded_bytes,r.downloaded_chunks,r.supplying_peers.len()],
    "peak":[result.peak_active_peers,result.peak_staged_payload_bytes],"ns":ns,
    "wire":wire(owner.usage()),"reservation":[m.attempts,m.completed,m.reserved_scan_bytes,m.reserved_scan_chunks]}));
        }
        row["fetch_ns"] = json!(t.elapsed().as_nanos());
        row["members"] = json!(members);
        let seeds = workers
            .into_iter()
            .map(|w| w.join().expect("source thread"))
            .collect::<Result<Vec<_>, _>>()?;
        let delays = proxies
            .into_iter()
            .map(|w| join(w).map(|r| r.bytes))
            .collect::<Result<Vec<_>, _>>()?;
        row["transfer_ns"] = json!(ready.elapsed().as_nanos());
        row["sources"] = json!(seeds);
        row["proxies"] = json!(delays);
        Ok(())
    })?;
    drop(dst);
    let read = Instant::now();
    let dst = CellStoreV1::open_read_only(&path)?;
    let result = owner.verify_complete(&dst, pin, &expected)?;
    assert_eq!(result.operation_id(), [202; 32]);
    assert_eq!(result.plan_commitment(), pin);
    assert!(result.verified_content().content() == plan.content());
    let u = result.readback_usage();
    row["read_ns"] = json!(read.elapsed().as_nanos());
    row["readback"] = json!([u.attempts, u.completed, u.reserved_bytes, u.reserved_chunks]);
    row["compute"] =
        comparison::compute(f, &snap, &dst, [178; 32], deadline, &AtomicBool::new(false))?;
    row["complete_ns"] = json!(ready.elapsed().as_nanos());
    row["complete_cpu_ns"] = json!(cpu_ns(false).ok_or("process clock")? - clock);
    row["final"] = cache(&dst)?;
    bound(deadline)?;
    Ok(row)
}
fn main() -> R<()> {
    let args: Vec<_> = std::env::args().collect();
    println!("{}", trial(&args[1], args[2].parse()?)?);
    Ok(())
}
