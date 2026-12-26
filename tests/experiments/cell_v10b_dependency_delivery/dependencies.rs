//! Development-only observations under either a V2 or a V3 owner.
include!("foundation.rs");
type Mask = [Vec<u32>; 4];
type Seed = (usize, std::path::PathBuf, Mask);
type Job = (usize, Vec<u32>, TcpListener);
const OP: [u8; 32] = [202; 32];

fn placement(kind: &str) -> R<Vec<Mask>> {
    let (base, extras): (Vec<&[u32]>, Vec<&[usize]>) = match kind {
        "paired" | "stripe" => (vec![&[0, 2], &[1, 3]], vec![&[1, 3], &[2]]),
        "independent" => (
            vec![&[0, 2], &[1, 3], &[], &[], &[]],
            vec![&[], &[], &[1], &[2], &[3]],
        ),
        "basecopies" => (vec![&[0, 1, 2, 3]; 2], vec![&[1, 3], &[2]]),
        "copies" => (vec![&[0, 1, 2, 3]; 2], vec![&[1, 2, 3]; 2]),
        "double" => (
            vec![&[0, 1, 2], &[0, 1, 3], &[2, 3]],
            vec![&[1, 3], &[1, 2], &[2, 3]],
        ),
        "short" => (
            vec![&[0, 1, 2], &[0, 1, 3], &[2, 3]],
            vec![&[1, 3], &[1, 2], &[3]],
        ),
        _ => return Err("unknown placement".into()),
    };
    Ok(base
        .into_iter()
        .zip(extras)
        .map(|(b, e)| {
            let mut mask: Mask = Default::default();
            mask[0] = b.to_vec();
            for &i in e {
                mask[i].push(0);
            }
            mask
        })
        .collect())
}

fn budget(f: &fixture::Fixture, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
    let network = limits(deadline);
    CellBep52ReleaseLimitsV2 {
        max_connections: 6,
        request_timeout: network.request_timeout,
        max_received_bytes: network.max_received_bytes,
        max_sent_bytes: network.max_sent_bytes,
        max_messages: network.max_messages,
        ..release(f, deadline, 1)
    }
}
fn shares(
    f: &fixture::Fixture,
    deadline: Instant,
    live: usize,
    peer: usize,
) -> (CellBep52ReleaseLimitsV2, CellBep52SourceWorkLimitsV1, Value) {
    let (connections, mib, units, loads) = if live == 5 {
        [
            (2, 20, 3, 6),
            (1, 20, 3, 6),
            (1, 8, 2, 4),
            (1, 8, 1, 4),
            (1, 8, 1, 4),
        ][peer]
    } else {
        let d = live as u64;
        (6 / d, 64 / d, 10 / d, 24 / d)
    };
    let net = CellBep52ReleaseLimitsV2 {
        max_connections: connections,
        max_received_bytes: mib << 20,
        max_sent_bytes: mib << 20,
        max_messages: units * 1000,
        ..budget(f, deadline)
    };
    let cap = CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: loads,
        max_reserved_read_bytes: loads * (8 << 20),
        max_reserved_chunk_hash_bytes: loads * (32 << 20),
        max_cpu_time: Duration::from_secs(units),
    };
    (net, cap, json!([connections, mib, units, loads]))
}

fn supply(
    f: &fixture::Fixture,
    deadline: Instant,
    live: usize,
    peer: usize,
    path: &std::path::Path,
    jobs: Vec<Job>,
) -> R<Value> {
    let expected = context(f);
    let pin = f.plan.commitment();
    let origin = CellStoreV1::open_read_only(path)?;
    let (net, limits, share) = shares(f, deadline, live, peer);
    let seed = CellBep52ReleaseSourceSessionV1::new(
        CellBep52ReleaseSessionV2::new([171 + peer as u8; 32], &f.plan, pin, &expected, net)?,
        limits,
    )?;
    let mut owner = CellBep52ReleasePartialSourceSessionV1::new(seed);
    let mut calls = Vec::new();
    for (i, indices, listener) in jobs {
        let conn = accept(&listener, deadline)?;
        let t = Instant::now();
        let r = owner.serve_member(
            &origin,
            CellBep52PartialMemberV1 {
                member_index: i,
                storage_pieces: &indices,
            },
            pin,
            &expected,
            conn,
            [51 + peer as u8; 20],
        );
        calls.push(json!({"index":i,"held":indices,"wire":wire(owner.usage()),"work":work(owner.source_usage()),"ns":t.elapsed().as_nanos(),"error":r.err().map(|e|e.to_string())}));
    }
    Ok(json!({"peer":peer,"share":share,"calls":calls}))
}

enum Reader<'a> {
    V2(CellBep52ReleaseSessionV2<'a>),
    V3(CellBep52ReleaseContentSessionV3<'a>),
}

fn receipt(r: &CellBep52StorageParallelFetchReportV1) -> Value {
    let m = &r.fetch;
    json!({"manifest":hex::encode(m.manifest_id),"digest":hex::encode(m.payload_sha256),
 "pieces":[m.cached_chunks,m.downloaded_chunks,m.downloaded_bytes,m.supplying_peers.len()],
 "peak":[r.peak_active_peers,r.peak_staged_payload_bytes]})
}
fn locations(list: &[SocketAddr]) -> CellResultV1<CellBep52ReleaseParallelPeersV1<'_>> {
    Ok(CellBep52ReleaseParallelPeersV1 {
        endpoints: list,
        local_peer_id: CLIENT,
        policy: CellBep52StorageParallelismV1::new(
            list.len(),
            CellBep52StorageRequestWindowV1::new(64)?,
        )?,
    })
}
fn acquire(
    owner: &mut Reader<'_>,
    plan: &CellBep52ReleaseContentPlanV3,
    expected: &CellVersionLoaderContextV1<'_>,
    dst: &CellStoreV1,
    how: &str,
    endpoints: &[Vec<SocketAddr>],
) -> R<Value> {
    let mut reports = Vec::new();
    match owner {
        Reader::V3(v) => {
            for (index, list) in endpoints.iter().enumerate() {
                if list.is_empty() {
                    reports.push(json!({"index":index,"unserved":true}));
                    continue;
                }
                let begin = Instant::now();
                let result = v.fetch_member_parallel(
                    dst,
                    index,
                    plan.commitment(),
                    expected,
                    locations(list)?,
                );
                let ns = begin.elapsed().as_nanos();
                let m = v.member_usage();
                reports.push(json!({"index":index,"ns":ns,"wire":wire(v.usage()),"scans":[m.attempts,m.completed,m.reserved_scan_bytes,m.reserved_scan_chunks],
    "receipt":result.as_ref().ok().map(receipt),"error":result.err().map(|e|e.to_string())}));
            }
        }
        Reader::V2(v) => {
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
                            peers: locations(&endpoints[index])?,
                        })
                    })
                    .collect::<CellResultV1<Vec<_>>>()?;
                let schedule = CellBep52ReleaseMemberScheduleV1::new(max, 5, 8 << 20)?;
                let t = Instant::now();
                let result = v.fetch_members_scheduled(
                    dst,
                    plan.transport().commitment(),
                    expected,
                    &members,
                    schedule,
                )?;
                let elapsed = t.elapsed().as_nanos();
                let rows:Vec<_>=result.members.iter().map(|r|json!({"index":r.index,"elapsed":r.elapsed.as_nanos(),"receipt":receipt(&r.report)})).collect();
                reports.push(json!({"wire":wire(v.usage()),"ns":elapsed,"peak":[result.peak_active_members,result.peak_reserved_peers,result.peak_active_peers,result.peak_staged_payload_bytes],"polls":result.idle_polls,"order":result.completion_order,"members":rows}));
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
    let masks = placement(kind)?;
    let absent = if missing == "live" {
        None
    } else {
        Some(missing.parse::<usize>()?)
    };
    assert!([0, 20].contains(&delay));
    assert!(absent.is_none() || how == "v3");
    let start = Instant::now();
    let f = fixture::create(SIZE)?;
    assert_eq!(f.member_index, 0);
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
    let mut owner = if how == "v3" {
        Reader::V3(CellBep52ReleaseContentSessionV3::new(
            OP,
            &plan,
            plan.commitment(),
            &expected,
            CellBep52ReleaseContentLimitsV3 {
                release: budget(&f, deadline),
                max_member_attempts: 4,
                max_member_scan_bytes: 2 * b,
                max_member_scan_chunks: 2 * n,
            },
        )?)
    } else {
        Reader::V2(CellBep52ReleaseSessionV2::new(
            OP,
            &f.plan,
            f.plan.commitment(),
            &expected,
            budget(&f, deadline),
        )?)
    };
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
    let (error, u, c) = match &mut owner {
        Reader::V2(v) => {
            assert_eq!((v.operation_id(), v.deadline()), (OP, deadline));
            let done = v.verify_complete(&dst, f.plan.commitment(), &expected)?;
            assert_eq!(done.commitment, f.plan.version().commitment());
            assert_eq!((done.payload_bytes, done.chunks, done.manifests), (b, n, 4));
            (None, v.readback_usage().clone(), wire(v.usage()))
        }
        Reader::V3(v) => {
            assert_eq!((v.operation_id(), v.deadline()), (OP, deadline));
            let res = v.verify_complete(&dst, plan.commitment(), &expected);
            if let Ok(t) = &res {
                assert_eq!(
                    (t.operation_id(), t.plan_commitment()),
                    (OP, plan.commitment())
                );
                assert!(t.verified_content().content() == plan.content());
            }
            (
                res.err().map(|e| e.to_string()),
                v.readback_usage(),
                wire(v.usage()),
            )
        }
    };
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
    println!("{}", trial(&args[1], args[2].parse()?)?);
    Ok(())
}
