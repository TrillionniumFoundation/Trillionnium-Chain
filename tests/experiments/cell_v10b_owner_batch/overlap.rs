//! Paired original and experimental V3 owners on identical temporary CAS inputs.
include!("foundation.rs");
include!("shared.rs");
include!("controls.rs");

fn no_peers() -> CellResultV1<CellBep52ReleaseParallelPeersV1<'static>> {
    Ok(CellBep52ReleaseParallelPeersV1 {
        endpoints: &[],
        local_peer_id: CLIENT,
        policy: CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(64)?)?,
    })
}
fn scan(v: &CellBep52ReleaseContentSessionV3<'_>) -> Value {
    let m = v.member_usage();
    json!([
        m.attempts,
        m.completed,
        m.reserved_scan_bytes,
        m.reserved_scan_chunks
    ])
}
fn eligible(list: &[SocketAddr]) -> CellResultV1<CellBep52ReleaseParallelPeersV1<'_>> {
    if list.is_empty() {
        no_peers()
    } else {
        locations(list)
    }
}
fn acquire(
    v: &mut CellBep52ReleaseContentSessionV3<'_>,
    plan: &CellBep52ReleaseContentPlanV3,
    expected: &CellVersionLoaderContextV1<'_>,
    dst: &CellStoreV1,
    how: &str,
    endpoints: &[Vec<SocketAddr>],
) -> R<Value> {
    let pin = plan.commitment();
    let mut reports = Vec::new();
    if how == "v3" {
        for (index, list) in endpoints.iter().enumerate() {
            let begin = Instant::now();
            let result = v.fetch_member_parallel(dst, index, pin, expected, eligible(list)?);
            let ns = begin.elapsed().as_nanos();
            reports.push(
                json!({"index":index,"ns":ns,"wire":wire(v.usage()),"scans":scan(v),
    "receipt":result.as_ref().ok().map(receipt),"error":result.err().map(|e|e.to_string())}),
            );
        }
    } else {
        #[cfg(not(owner_batch))]
        return Err("no V3 scheduler in upstream".into());
        #[cfg(owner_batch)]
        {
            let batches: &[(usize, usize, usize)] = match how {
                "one" => &[(0, 4, 1)],
                "tail" => &[(0, 1, 1), (1, 4, 3)],
                "all" => &[(0, 4, 4)],
                _ => return Err("unexpected scheduler".into()),
            };
            for &(lo, hi, max) in batches {
                let members = (lo..hi)
                    .map(|index| {
                        Ok(CellBep52ReleaseScheduledMemberV1 {
                            index,
                            peers: eligible(&endpoints[index])?,
                        })
                    })
                    .collect::<CellResultV1<Vec<_>>>()?;
                let schedule = CellBep52ReleaseMemberScheduleV1::new(max, 5, 8 << 20)?;
                let t = Instant::now();
                let result = v.fetch_members_scheduled(dst, pin, expected, &members, schedule);
                let elapsed = t.elapsed().as_nanos();
                match result {
                    Ok(report) => {
                        let rows:Vec<_>=report.members.iter().map(|r|json!({"index":r.index,"elapsed":r.elapsed.as_nanos(),"receipt":receipt(&r.report)})).collect();
                        reports.push(json!({"scans":scan(v),"wire":wire(v.usage()),"ns":elapsed,"peak":[report.peak_active_members,report.peak_reserved_peers,report.peak_active_peers,report.peak_staged_payload_bytes],"polls":report.idle_polls,"order":report.completion_order,"members":rows}));
                    }
                    Err(e) => {
                        reports.push(json!({"scans":scan(v),"wire":wire(v.usage()),"ns":elapsed,"error":e.to_string()}));
                        break;
                    }
                }
            }
        }
    }
    Ok(json!(reports))
}
fn trial(mode: &str, delay: u8) -> R<Value> {
    let fields = mode.split('-').collect::<Vec<_>>();
    let [kind, how, missing] = fields[..] else {
        return Err("case".into());
    };
    let mut masks = placement(if kind == "norules" { "paired" } else { kind })?;
    if kind == "norules" {
        masks[0][3].clear();
    }
    let absent = if missing == "live" {
        None
    } else {
        Some(missing.parse::<usize>()?)
    };
    assert!([0, 20].contains(&delay));
    assert!(absent.is_none());
    let start = Instant::now();
    let f = fixture::create(SIZE)?;
    assert_eq!(f.member_index, 0);
    let deadline = Instant::now() + Duration::from_secs(60);
    let expected = context(&f);
    let snap = comparison::snapshot(&f)?;
    let b = f.plan.payload_bytes();
    let n = f.plan.chunks();
    let original = CellStoreV1::open_read_only(&f.source_path)?;
    let mut capture = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: b,
            max_chunks: n,
            deadline,
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(f.plan.version(), &original, &expected, &mut capture)?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, f.plan.bindings().to_vec())?;
    let temp = tempfile::tempdir()?;
    let mut seeds = Vec::<Seed>::new();
    let mut layout = Vec::new();
    for (peer, mask) in masks.into_iter().enumerate() {
        let path = temp.path().join(format!("seed-{peer}.sqlite"));
        let store = CellStoreV1::open(&path, config())?;
        for (binding, pieces) in f.plan.bindings().iter().zip(&mask) {
            if !pieces.is_empty() {
                populate(&original, &store, binding, pieces)?;
            } else {
                assert!(store.manifest(binding.manifest_id())?.is_none());
                for c in binding.manifest().chunks() {
                    assert!(store.chunk(c.sha256)?.is_none());
                }
            }
        }
        layout.push(json!([mask, cache(&store)?]));
        if Some(peer) != absent {
            seeds.push((peer, path, mask));
        }
    }
    drop(original);
    fs::remove_dir_all(f._directory.path())?;
    assert!(!f._directory.path().exists());
    let ready = Instant::now();
    let clock = cpu_ns(false).ok_or("process CPU clock")?;
    let path = temp.path().join("receiver.sqlite");
    let dst = CellStoreV1::open(&path, config())?;
    let mut row = json!({"mode":mode,"delay":delay,"layout":layout,"initial":cache(&dst)?,"removed":true,
 "transport":hex::encode(f.plan.commitment()),"content":hex::encode(plan.commitment()),
 "setup_ns":ready.duration_since(start).as_nanos(),"fixture_ns":f.fixture_preparation_ns});
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        OP,
        &plan,
        plan.commitment(),
        &expected,
        allowance(&f, deadline),
    )?;
    row["experimental"] = json!(cfg!(owner_batch));
    let f = &f;
    let live = seeds.len();
    let mut assignment = vec![Vec::new(); live];
    for (k, (_, _, held)) in seeds.iter().enumerate() {
        if !held[0].is_empty() {
            assignment[k].push(0usize);
        }
    }
    for index in 1..4 {
        if let Some(k) = (0..live)
            .filter(|&k| !seeds[k].2[index].is_empty())
            .min_by_key(|&k| assignment[k].len())
        {
            assignment[k].push(index);
        }
    }
    thread::scope(|scope| -> R<()> {
        let mut endpoints = vec![Vec::new(); 4];
        let mut workers = Vec::new();
        let mut proxies = Vec::new();
        for ((peer, path, held), assigned) in seeds.into_iter().zip(assignment) {
            let mut jobs = Vec::new();
            for i in assigned {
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
                jobs.push((i, held[i].clone(), listener));
            }
            workers.push(scope.spawn(move || {
                supply(f, deadline, live, peer, &path, jobs).map_err(|e| e.to_string())
            }));
        }
        let fetch = Instant::now();
        let result = acquire(&mut owner, &plan, &expected, &dst, how, &endpoints);
        row["fetch_ns"] = json!(fetch.elapsed().as_nanos());
        row["attempts"] = result?;
        row["sources"] = json!(workers
            .into_iter()
            .map(|w| w.join().expect("source thread"))
            .collect::<Result<Vec<_>, _>>()?);
        row["proxies"] = json!(proxies
            .into_iter()
            .map(|w| join(w).map(|r| r.bytes))
            .collect::<Result<Vec<_>, _>>()?);
        row["transfer_ns"] = json!(ready.elapsed().as_nanos());
        Ok(())
    })?;
    drop(dst);
    let read = Instant::now();
    let dst = CellStoreV1::open_read_only(&path)?;
    assert_eq!((owner.operation_id(), owner.deadline()), (OP, deadline));
    let res = owner.verify_complete(&dst, plan.commitment(), &expected);
    if let Ok(t) = &res {
        assert_eq!(
            (t.operation_id(), t.plan_commitment()),
            (OP, plan.commitment())
        );
        assert!(t.verified_content().content() == plan.content());
    }
    let error = res.err().map(|e| e.to_string());
    let u = owner.readback_usage();
    let c = wire(owner.usage());
    row["read_ns"] = json!(read.elapsed().as_nanos());
    row["readback"] = json!([u.attempts, u.completed, u.reserved_bytes, u.reserved_chunks]);
    row["client"] = c;
    row["failure"] = json!(error);
    if error.is_none() {
        row["compute"] =
            comparison::compute(f, &snap, &dst, [178; 32], deadline, &AtomicBool::new(false))?;
    }
    row["complete_ns"] = json!(ready.elapsed().as_nanos());
    row["complete_cpu_ns"] = json!(cpu_ns(false).ok_or("process CPU clock")? - clock);
    row["final"] = cache(&dst)?;
    row["scans"] = scan(&owner);
    // Outside the timed interval, neither the fifth member call nor a second
    // full read is admitted under this exact original owner.
    let old = (
        owner.usage().clone(),
        owner.member_usage(),
        owner.readback_usage(),
    );
    let member_error = owner
        .fetch_member_parallel(&dst, 1, plan.commitment(), &expected, no_peers()?)
        .unwrap_err()
        .to_string();
    let read_error = owner
        .verify_complete(&dst, plan.commitment(), &expected)
        .err()
        .ok_or("read budget reused")?
        .to_string();
    assert_eq!(
        old,
        (
            owner.usage().clone(),
            owner.member_usage(),
            owner.readback_usage()
        )
    );
    row["exhaustion"] = json!([member_error, read_error]);
    if error.is_some() {
        // Separate, outside the timed request. Inspect which verified pieces persisted.
        let mut inventory = Vec::new();
        for binding in f.plan.bindings() {
            let mut pieces = Vec::new();
            for (j, c) in binding.manifest().chunks().iter().enumerate() {
                if let Some(bytes) = dst.chunk(c.sha256)? {
                    binding.verify_storage_chunk(j as u32, &bytes)?;
                    pieces.push(j);
                }
            }
            inventory.push(json!([
                dst.manifest(binding.manifest_id())?.is_some(),
                pieces
            ]));
        }
        row["remaining"] = json!(inventory);
    }
    bound(deadline)?;
    Ok(row)
}
fn main() -> R<()> {
    let args: Vec<_> = std::env::args().collect();
    if args[1] == "control" {
        println!("{}", control()?);
        return Ok(());
    }
    println!("{}", trial(&args[1], args[2].parse()?)?);
    Ok(())
}
