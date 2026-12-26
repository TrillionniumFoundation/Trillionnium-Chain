//! TCQ2 or TCQ3 carries the original CRS1 physical manifest and its one chunk.
#![allow(dead_code, unused_imports)]
include!("previous.rs");
type Contract = CellRs46ShardContractV1;
const WIRE: &str = "wire.sqlite";
const OVERALL: u64 = 60;
const PER_CONNECTION: u64 = 5;

fn contract_path(job: usize, slot: usize) -> String {
    format!("{job}-{slot}.csp")
}
fn descriptor(binding: &Binding, operation: [u8; 32], job: usize, slot: usize) -> R<Contract> {
    assert!(!Path::new("stores").exists());
    let data = fs::read(Path::new("descriptors").join(contract_path(job, slot)))?;
    let c = Contract::decode_pinned(&data, binding, operation)?;
    assert_eq!(c.owner().slot as usize, slot);
    assert_eq!(c.owner().provider_store, provider_config(slot).store_id()?);
    Ok(c)
}

fn cached_wire(
    b: &Binding,
    operation: [u8; 32],
    job: usize,
    slot: usize,
    code: &Value,
) -> R<Vec<u8>> {
    let c = descriptor(b, operation, job, slot)?;
    assert_eq!(hex::encode(c.codeword().id()), code[0]);
    let cache = CellStoreV1::open_read_only(Path::new(WIRE))?;
    let m = c.manifest();
    assert_eq!(cache.manifest(m.id())?.as_ref(), Some(m));
    cache.verify_complete(m)?;
    let data = cache
        .chunk(m.chunks()[0].sha256)?
        .ok_or("wire chunk missing")?;
    let shard = CellRs46ShardV1::decode(&data)?;
    assert_eq!(hex::encode(shard.id()), code[1][slot]);
    assert_eq!(shard.index() as usize, slot);
    Ok(data)
}

fn quota(n: u64, inventory: bool, preload: bool) -> (u64, u64) {
    let frames = 1 + u64::from(inventory) + u64::from(!preload);
    let responses = n + if preload { 0 } else { 275 } + 9 * frames + u64::from(inventory);
    (frames, responses)
}

fn serve(
    args: &Value,
    rows: &[Value],
    slot: usize,
    inventory: bool,
    preload: bool,
    stage: &Path,
) -> R<Value> {
    let began = Instant::now();
    let dl = began + Duration::from_secs(OVERALL);
    let path = stage.join("out.sqlite");
    let store = CellStoreV1::open(&path, config())?;
    let mut source = Provider::open(&directory(slot), provider_config(slot))?;
    let mut published = Vec::new();
    let mut bytes = 0;
    for (kind, tag, jobs) in [("packed", "child", 0..7), ("parent", "parent", 7..8)] {
        let (f, _, _) = restore(&Path::new("meta").join(kind), &args[tag])?;
        for job in jobs {
            let (_, _, binding) = bind(&f, job)?;
            let op = decode(&rows[job]["ops"][slot])?;
            let c = source.descriptor(&binding, op, dl)?;
            let raw = source.read(&binding, op, dl, &mut || Ok(()))?;
            assert_eq!(hex::encode(raw.shard().id()), args["codes"][job][1][slot]);
            let wire = raw.shard().encode();
            Provider::cache_shard(&c, op, &wire, &store, dl)?;
            fs::write(stage.join(contract_path(job, slot)), c.encode())?;
            let n = wire.len() as u64;
            bytes += quota(n, inventory, preload).1;
            published.push(json!([
                job,
                hex::encode(c.operation()),
                hex::encode(c.manifest().id()),
                n
            ]));
        }
    }
    let staged = cache(&store)?;
    drop(store);
    drop(source);
    let frames = quota(0, inventory, preload).0;
    let listener = TcpListener::bind("127.0.0.1:0")?;
    let port = listener.local_addr()?.port();
    let limits = CellPersistentServeLimitsV2 {
        serving: CellServeLimitsV1 {
            request_timeout: Duration::from_secs(PER_CONNECTION),
            overall_timeout: dl.saturating_duration_since(Instant::now()),
            max_workers: 2,
            max_connections: 8,
            max_response_bytes: bytes,
        },
        max_requests: 8 * frames,
        max_requests_per_connection: frames,
    };
    let ready = || {
        println!("{}", json!({"slot":slot,"port":port}));
        io::stdout().flush()?;
        Ok(())
    };
    let start = began.elapsed().as_nanos();
    let stop = AtomicBool::new(false);
    let r = if inventory {
        serve_cells_persistent_rarest_first_with_ready(&listener, &path, &stop, limits, &ready)?
    } else {
        serve_cells_persistent_with_ready(&listener, &path, &stop, limits, &ready)?
    };
    bound(dl)?;
    let s = r.serving;
    Ok(
        json!({"slot":slot,"stage_ns":start,"ns":began.elapsed().as_nanos(),
          "cache":staged,"published":published,
          "owner":[r.request_attempts,s.accepted_connections,s.overloaded_connections,
                   s.completed_requests,s.peak_active_workers,s.sent_response_bytes]}),
    )
}

fn fetch_wires(
    args: &Value,
    rows: &[Value],
    inventory: bool,
    preload: bool,
    endpoints: &Value,
    selection: u8,
) -> R<Value> {
    assert!(!Path::new("stores").exists());
    let now = Instant::now();
    let dl = now + Duration::from_secs(OVERALL);
    let store = CellStoreV1::open(Path::new(WIRE), config())?;
    let before = cache(&store)?;
    let mut reports = Vec::new();
    for (kind, tag, jobs) in [("packed", "child", 0..7), ("parent", "parent", 7..8)] {
        let (f, _, _) = restore(&Path::new("meta").join(kind), &args[tag])?;
        for job in jobs {
            let (_, _, b) = bind(&f, job)?;
            for slot in 0..6 {
                if (selection & (1 << slot)) == 0 {
                    continue;
                }
                let op = decode(&rows[job]["ops"][slot])?;
                let c = descriptor(&b, op, job, slot)?;
                assert_eq!(hex::encode(c.codeword().id()), args["codes"][job][0]);
                let m = c.manifest();
                let mut peers = Vec::new();
                if let Some(n) = endpoints[slot].as_u64() {
                    let port = u16::try_from(n)?;
                    assert_ne!(port, 0);
                    peers.push(SocketAddr::from(([127, 0, 0, 1], port)));
                }
                let begin = Instant::now();
                let known = store.manifest(m.id())?.is_some();
                if preload && !known {
                    store.put_manifest(m.id(), &m.encode())?;
                }
                let (count, bytes) = quota(m.size(), inventory, preload);
                let limits = CellPersistentPeerLimitsV2 {
                    peer: CellPeerLimitsV1 {
                        request_timeout: Duration::from_secs(PER_CONNECTION),
                        overall_timeout: dl.saturating_duration_since(Instant::now()),
                        max_cell_bytes: 4177,
                        parallelism: 1,
                        max_connections: 1,
                        max_response_bytes: if peers.is_empty() { 0 } else { bytes },
                    },
                    max_requests: count,
                    max_requests_per_connection: count,
                };
                let (actual, r) = if inventory {
                    fetch_cell_persistent_rarest_first(&store, m.id(), &peers, limits)?
                } else {
                    fetch_cell_persistent(&store, m.id(), &peers, limits)?
                };
                assert_eq!(&actual, m);
                let obs = &r.fetch;
                assert_eq!(obs.manifest_id, m.id());
                assert_eq!(obs.payload_sha256, m.payload_sha256());
                assert_eq!(obs.payload_bytes, m.size());
                assert_eq!(
                    obs.supplying_peers.iter().copied().collect::<Vec<_>>(),
                    peers
                );
                let wire = cached_wire(&b, op, job, slot, &args["codes"][job])?;
                assert_eq!(wire.len() as u64, obs.payload_bytes);
                reports.push(json!([
                    job,
                    slot,
                    known,
                    r.request_attempts,
                    obs.connection_attempts,
                    obs.cached_chunks,
                    obs.downloaded_chunks,
                    obs.downloaded_bytes,
                    obs.received_response_bytes,
                    obs.rejected_responses,
                    begin.elapsed().as_nanos()
                ]));
            }
        }
    }
    bound(dl)?;
    Ok(
        json!({"before":before,"after":cache(&store)?,"reports":reports,"ns":now.elapsed().as_nanos()}),
    )
}

fn main() -> R<()> {
    let argv: Vec<String> = std::env::args().collect();
    let action = argv[1].as_str();
    if !matches!(action, "serve" | "fetch") {
        if matches!(action, "load" | "open") {
            assert!(!Path::new("stores").exists());
        }
        return local_action();
    }
    let args: Value = serde_json::from_slice(&fs::read("args.json")?)?;
    let rows: Vec<Value> = serde_json::from_slice(&fs::read("catalog.json")?)?;
    let rare = match argv[4].as_str() {
        "TCQ2" => false,
        "TCQ3" => true,
        _ => return Err("profile".into()),
    };
    let pre: bool = argv[5].parse()?;
    let data = if action == "serve" {
        serve(
            &args,
            &rows,
            argv[2].parse()?,
            rare,
            pre,
            Path::new(&argv[6]),
        )?
    } else {
        fetch_wires(
            &args,
            &rows,
            rare,
            pre,
            &serde_json::from_str(&argv[6])?,
            argv[2].parse()?,
        )?
    };
    println!("{data}");
    Ok(())
}
