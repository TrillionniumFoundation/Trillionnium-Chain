//! V3 lifecycle probe. Contains no changes to the experimental owner.
include!("foundation.rs");
include!("shared.rs");
use std::path::Path;
use std::sync::{atomic::AtomicUsize, Arc};

fn allowance(f: &fixture::Fixture, deadline: Instant) -> CellBep52ReleaseContentLimitsV3 {
    CellBep52ReleaseContentLimitsV3 {
        release: budget(f, deadline),
        max_member_attempts: 4,
        max_member_scan_bytes: 2 * f.plan.payload_bytes(),
        max_member_scan_chunks: 2 * f.plan.chunks(),
    }
}
fn init(root: &Path) -> R<Value> {
    let f = fixture::create(SIZE)?;
    let source = CellStoreV1::open_read_only(&f.source_path)?;
    let deadline = Instant::now() + Duration::from_secs(60);
    let expected = context(&f);
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: f.plan.payload_bytes(),
            max_chunks: f.plan.chunks(),
            deadline,
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(f.plan.version(), &source, &expected, &mut scan)?;
    let snapshot = comparison::snapshot(&f)?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, f.plan.bindings().to_vec())?;
    fs::write(root.join("content"), plan.content().encode())?;
    fs::write(root.join("snapshot"), snapshot.encode())?;
    for (i, b) in f.plan.bindings().iter().enumerate() {
        fs::write(root.join(format!("map-{i}")), b.mapping_bytes())?;
    }
    fs::create_dir(root.join("seeds"))?;
    let mut stores = Vec::new();
    for (p, mask) in placement("independent")?.iter().enumerate() {
        let store = CellStoreV1::open(&root.join(format!("seeds/{p}.sqlite")), config())?;
        for (b, indices) in f.plan.bindings().iter().zip(mask) {
            if !indices.is_empty() {
                populate(&source, &store, b, indices)?;
            }
        }
        stores.push(cache(&store)?);
    }
    let empty = CellStoreV1::open(&root.join("receiver.sqlite"), config())?;
    let meta = ["content", "snapshot", "map-0", "map-1", "map-2", "map-3"]
        .map(|name| fs::metadata(root.join(name)).unwrap().len());
    Ok(
        json!({"pin":hex::encode(plan.commitment()),"snapshot":hex::encode(snapshot.commitment()),
 "stores":stores,"metadata_bytes":meta,"initial":cache(&empty)?}),
    )
}

fn load_context(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: 64 << 20,
        max_chunks: 32,
    }
}
fn decode<const N: usize>(s: &Value) -> R<[u8; N]> {
    let mut buf = [0; N];
    hex::decode_to_slice(s.as_str().ok_or("public input")?, &mut buf)?;
    Ok(buf)
}
fn restore(
    root: &Path,
    pins: &Value,
) -> R<(
    fixture::Fixture,
    CellBep52ReleaseContentPlanV3,
    CellReleaseSnapshotV1,
)> {
    let t = Instant::now();
    let content = CellVersionContentV2::decode(&fs::read(root.join("content"))?)?;
    let snap = CellReleaseSnapshotV1::decode_pinned(
        &fs::read(root.join("snapshot"))?,
        decode(&pins["snapshot"])?,
    )?;
    let version = snap.version();
    assert!(content.version() == version);
    let model = load_context(
        version.model().closure(),
        vec![
            CellFileRoleV1::Base,
            CellFileRoleV1::Configuration,
            CellFileRoleV1::Tokenizer,
        ],
    );
    let environment = load_context(version.environment(), vec![CellFileRoleV1::Configuration]);
    let expected = CellVersionLoaderContextV1 {
        commitment: decode(&pins["version"])?,
        model: &model,
        environment: &environment,
    };
    let mut bindings = Vec::new();
    for (i, m) in version.manifests().iter().enumerate() {
        let b = CellBep52StorageBindingV2::from_pinned_mapping(
            m,
            decode(&pins["members"][i][0])?,
            m.context(),
            decode(&pins["members"][i][1])?,
            &fs::read(root.join(format!("map-{i}")))?,
        )?;
        assert_eq!(b.info_hash(), decode(&pins["members"][i][2])?);
        bindings.push(b);
    }
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, bindings)?;
    assert_eq!(plan.commitment(), decode(&pins["v3"])?);
    let f = fixture::Fixture {
        _directory: tempfile::tempdir()?,
        source_path: root.join("receiver.sqlite"),
        binding: plan.transport().bindings()[0].clone(),
        plan: plan.transport().clone(),
        model,
        environment,
        member_index: 0,
        tensor_contract: snap.tensors().contract().id(),
        fixture_preparation_ns: t.elapsed().as_nanos(),
    };
    assert_eq!(f.member_index, 0);
    Ok((f, plan, snap))
}

fn inventory(store: &CellStoreV1, f: &fixture::Fixture) -> R<Value> {
    let mut files = Vec::new();
    for b in f.plan.bindings() {
        let mut present = Vec::new();
        for (i, c) in b.manifest().chunks().iter().enumerate() {
            if let Some(data) = store.chunk(c.sha256)? {
                b.verify_storage_chunk(i as u32, &data)?;
                present.push(i);
            }
        }
        files.push(json!([store.manifest(b.manifest_id())?.is_some(), present]));
    }
    Ok(json!({"cache":cache(store)?,"files":files}))
}

fn ledger(v: &CellBep52ReleaseContentSessionV3<'_>) -> Value {
    let m = v.member_usage();
    let u = v.readback_usage();
    json!({"wire":wire(v.usage()),"scans":[m.attempts,m.completed,m.reserved_scan_bytes,m.reserved_scan_chunks],
 "readback":[u.attempts,u.completed,u.reserved_bytes,u.reserved_chunks]})
}
fn paused(
    listener: TcpListener,
    deadline: Instant,
    peer: usize,
    gate: Arc<AtomicUsize>,
    needed: usize,
    cancel: Arc<AtomicBool>,
    watch: Option<&fixture::Fixture>,
) -> R<Value> {
    // The application has not handed the accepted connection to an M09 source.
    // Observe only the complete incoming handshake. Never send a synthetic reply.
    let mut stream = accept(&listener, deadline)?;
    stream.set_read_timeout(Some(Duration::from_millis(100)))?;
    let mut h = [0u8; 68];
    loop {
        bound(deadline)?;
        match stream.peek(&mut h) {
            Ok(68) => break,
            Ok(0) => return Err("premature application close".into()),
            Ok(_) => thread::yield_now(),
            Err(e) if retry(&e) => continue,
            Err(e) => return Err(e.into()),
        }
    }
    let reached = gate.fetch_add(1, Ordering::AcqRel) + 1;
    let mut witnessed = Vec::new();
    if reached == needed {
        if let Some(f) = watch {
            let store = CellStoreV1::open_read_only(&f.source_path)?;
            let until = Instant::now() + Duration::from_secs(3);
            for j in [0usize, 2] {
                let key = f.binding.manifest().chunks()[j].sha256;
                loop {
                    bound(until)?;
                    if let Some(bytes) = store.chunk(key)? {
                        f.binding.verify_storage_chunk(j as u32, &bytes)?;
                        witnessed.push(j);
                        break;
                    }
                    thread::sleep(Duration::from_millis(1));
                }
            }
        }
        cancel.store(true, Ordering::Release);
    }
    // Count the exact bytes already sent, up to orderly close by the receiver.
    let mut got = Vec::new();
    loop {
        bound(deadline)?;
        let mut buf = [0u8; 128];
        match stream.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => got.extend_from_slice(&buf[..n]),
            Err(e) if retry(&e) => continue,
            Err(e) => return Err(e.into()),
        }
    }
    assert_eq!(got.as_slice(), h.as_slice());
    Ok(
        json!({"gate":peer,"witnessed":witnessed,"ordinal":reached,"signalled":reached==needed,"rx":got.len(),
 "handshake":hex::encode(Sha256::digest(h))}),
    )
}
fn run(root: &Path, pins: &Value, point: &str, phase: &str) -> R<Value> {
    let t = Instant::now();
    let (f, plan, snapshot) = restore(root, pins)?;
    let deadline = t + Duration::from_secs(60);
    let expected = context(&f);
    let operation = match phase {
        "cancel" => OP,
        "missing" => [203; 32],
        "itemized" => [206; 32],
        "resume" => [204; 32],
        "offline" => [205; 32],
        _ => return Err("phase".into()),
    };
    let mut v = CellBep52ReleaseContentSessionV3::new(
        operation,
        &plan,
        plan.commitment(),
        &expected,
        allowance(&f, deadline),
    )?;
    let pin = plan.commitment();
    let check = phase == "offline";
    let store = if check {
        assert!(!root.join("seeds").exists());
        CellStoreV1::open_read_only(&f.source_path)?
    } else {
        CellStoreV1::open(&f.source_path, config())?
    };
    let mut row = json!({"phase":phase,"point":point,"op":operation[0],"pin":hex::encode(pin),"fixture_ns":f.fixture_preparation_ns,
 "initial":inventory(&store,&f)?,"seeds_available":root.join("seeds").exists()});
    let (send, stop): (&[usize], &[usize]) = match point {
        "partial" => (&[0], &[1, 2]),
        "runtime" => (&[2], &[0, 1, 3]),
        "base" => (&[0, 1], &[2, 3]),
        "both" => (&[0, 1, 2], &[3, 4]),
        _ => return Err("point".into()),
    };
    let cancelled = v.cancellation_handle();
    let gate = Arc::new(AtomicUsize::new(0));
    let limits =
        CellBep52ReleaseMemberScheduleV1::new(if phase == "cancel" { 2 } else { 4 }, 5, 8 << 20)?;
    let mut lists = vec![Vec::new(); 4];
    let masks = placement("independent")?;
    if !check {
        let f = &f;
        thread::scope(|scope| -> R<()> {
            let mut idle = Vec::new();
            let mut workers = Vec::new();
            for (peer, mask) in masks.iter().enumerate() {
                let index = peer.saturating_sub(1);
                if phase == "missing"
                    || phase == "itemized"
                    || (phase == "resume" && send.contains(&peer))
                {
                    continue;
                }
                let listener = TcpListener::bind("127.0.0.1:0")?;
                listener.set_nonblocking(true)?;
                lists[index].push(listener.local_addr()?);
                if phase == "cancel" && stop.contains(&peer) {
                    let gate = gate.clone();
                    let trigger = cancelled.clone();
                    let watch = (point == "partial").then_some(f);
                    workers.push(scope.spawn(move || {
                        paused(listener, deadline, peer, gate, stop.len(), trigger, watch)
                            .map_err(|e| e.to_string())
                    }));
                } else if phase == "cancel" && !send.contains(&peer) {
                    idle.push((peer, listener));
                } else {
                    let path = root.join(format!("seeds/{peer}.sqlite"));
                    let offer = vec![(index, mask[index].clone(), listener)];
                    workers.push(scope.spawn(move || {
                        supply(f, deadline, 5, peer, &path, offer).map_err(|e| e.to_string())
                    }));
                }
            }
            let members = lists
                .iter()
                .enumerate()
                .map(|(index, list)| {
                    let peers = if list.is_empty() {
                        CellBep52ReleaseParallelPeersV1 {
                            endpoints: &[],
                            local_peer_id: CLIENT,
                            policy: CellBep52StorageParallelismV1::new(
                                1,
                                CellBep52StorageRequestWindowV1::new(64)?,
                            )?,
                        }
                    } else {
                        locations(list)?
                    };
                    Ok(CellBep52ReleaseScheduledMemberV1 { index, peers })
                })
                .collect::<CellResultV1<Vec<_>>>()?;
            let start = Instant::now();
            if phase == "itemized" {
                let mut checks = Vec::new();
                for m in &members {
                    let attempt = v.fetch_member_parallel(&store, m.index, pin, &expected, m.peers);
                    let result = match attempt {
                        Ok(report) => json!({"receipt":receipt(&report)}),
                        Err(e) => json!({"error":e.to_string()}),
                    };
                    checks.push(json!({"i":m.index,"result":result,"usage":ledger(&v)}));
                }
                row["items"] = json!(checks);
                row["fetch_ns"] = json!(start.elapsed().as_nanos());
                row["after_fetch"] = ledger(&v);
            } else {
                let result = v.fetch_members_scheduled(&store, pin, &expected, &members, limits);
                row["fetch_ns"] = json!(start.elapsed().as_nanos());
                row["after_fetch"] = ledger(&v);
                if phase == "cancel" {
                    assert!(cancelled.load(Ordering::Acquire));
                    assert_eq!(gate.load(Ordering::Acquire), stop.len());
                }
                match result {
                    Ok(report) => {
                        let entries = report
                            .members
                            .iter()
                            .map(|m| receipt(&m.report))
                            .collect::<Vec<_>>();
                        row["report"] = json!({"members":entries,"order":report.completion_order,
       "peak":[report.peak_active_members,report.peak_reserved_peers,report.peak_active_peers,report.peak_staged_payload_bytes]});
                    }
                    Err(e) => {
                        row["fetch_error"] = json!(e.to_string());
                    }
                }
            }
            row["sources"] = json!(workers
                .into_iter()
                .map(|w| w.join().expect("source exit"))
                .collect::<Result<Vec<_>, _>>()?);
            for (_, listener) in &idle {
                assert!(matches!(listener.accept(),Err(e) if e.kind()==io::ErrorKind::WouldBlock));
            }
            row["idle"] = json!(idle.iter().map(|p| p.0).collect::<Vec<_>>());
            let retained = ledger(&v);
            row["retry"] = json!(v
                .fetch_members_scheduled(&store, pin, &expected, &members[..1], limits)
                .unwrap_err()
                .to_string());
            assert_eq!(retained, ledger(&v));
            Ok(())
        })?;
    }
    let result = v.verify_complete(&store, pin, &expected);
    match result {
        Ok(done) => {
            assert_eq!(done.operation_id(), operation);
            assert_eq!(done.plan_commitment(), pin);
            assert!(done.verified_content().content() == plan.content());
            row["compute"] =
                comparison::compute(&f, &snapshot, &store, [178; 32], deadline, &cancelled)?;
        }
        Err(e) => row["read_error"] = json!(e.to_string()),
    }
    row["final"] = ledger(&v);
    row["retry_read"] = json!(v
        .verify_complete(&store, pin, &expected)
        .err()
        .ok_or("unexpected additional scan")?
        .to_string());
    assert_eq!(row["final"], ledger(&v));
    assert_eq!((v.operation_id(), v.deadline()), (operation, deadline));
    row["elapsed_ns"] = json!(t.elapsed().as_nanos());
    row["post"] = inventory(&store, &f)?;
    bound(deadline)?;
    Ok(row)
}
fn main() -> R<()> {
    let args: Vec<_> = std::env::args().collect();
    let root = Path::new(".");
    let pins: Value = serde_json::from_str(&args[3])?;
    let value = if args[1] == "init" {
        init(root)?
    } else {
        run(root, &pins, &args[2], &args[1])?
    };
    println!("{}", value);
    Ok(())
}
