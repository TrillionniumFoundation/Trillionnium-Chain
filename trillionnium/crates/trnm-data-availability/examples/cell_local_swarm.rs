//! Test-only BEP52 roles for scripts/cell_transition/replay_local_swarm.py.
//! Every TCP endpoint is IPv4 loopback and supplied by the isolated parent.
//! Do not supply external data or remote inputs to this test harness.
#[cfg(not(target_os = "linux"))]
fn main() {
    panic!("this isolated fixture requires Linux");
}

#[cfg(target_os = "linux")]
fn main() {
    local::run()
}

#[cfg(target_os = "linux")]
mod local {
    use serde_json::{json, Value};
    use std::{
        fs,
        io::{self, Write},
        net::{Ipv4Addr, SocketAddr, TcpListener},
        path::Path,
        sync::mpsc,
        thread,
        time::{Duration, Instant},
    };
    use trnm_data_availability::cell::*;

    const LOCAL: Ipv4Addr = Ipv4Addr::LOCALHOST;
    const SIZE: usize = 32_769;
    const SEEDS: [[u8; 4]; 2] = [[11, 12, 21, 22], [11, 84, 12, 22]];

    fn signal() -> String {
        let mut line = String::new();
        assert!(io::stdin().read_line(&mut line).unwrap() > 0);
        line.trim().to_owned()
    }
    fn send(v: Value) {
        println!("{v}");
        io::stdout().flush().unwrap();
    }
    fn small_db(file: &str) -> CellStoreV1 {
        CellStoreV1::open(
            Path::new(file),
            CellCacheConfigV4 {
                max_database_bytes: 64 << 20,
                max_logical_bytes: 32 << 20,
                max_chunk_rows: 128,
                max_manifest_rows: 64,
            },
        )
        .unwrap()
    }
    fn decode<const N: usize>(v: &Value) -> [u8; N] {
        hex::decode(v.as_str().unwrap())
            .unwrap()
            .try_into()
            .unwrap()
    }
    fn owner(cl: &CellReleaseClosureV1, role: CellFileRoleV1) -> CellLoaderContextV1 {
        CellLoaderContextV1 {
            closure_id: cl.id(),
            context: cl.release().context().clone(),
            selected_generation: cl.selected_generation(),
            loader_profile: cl.loader_profile(),
            required_roles: vec![role],
            max_payload_bytes: 2 * SIZE as u64,
            max_chunks: 6,
        }
    }
    struct Release {
        data: CellVersionContentV2,
        m: CellLoaderContextV1,
        e: CellLoaderContextV1,
        trusted: [u8; 64],
    }
    impl Release {
        fn read(spec: &Value) -> Self {
            let wire = hex::decode(spec["wire"].as_str().unwrap()).unwrap();
            let data = CellVersionContentV2::decode(&wire).unwrap();
            assert_eq!(data.encode(), wire);
            let m = owner(data.version().model().closure(), CellFileRoleV1::Base);
            let e = owner(data.version().environment(), CellFileRoleV1::Configuration);
            let r = Self {
                data,
                m,
                e,
                trusted: decode(&spec["pin"]),
            };
            r.data.pin_for_owner(&r.ctx(), r.trusted).unwrap();
            assert_eq!(r.data.version().manifests().len(), 4);
            r
        }
        fn ctx(&self) -> CellVersionLoaderContextV1<'_> {
            CellVersionLoaderContextV1 {
                model: &self.m,
                environment: &self.e,
                commitment: self.data.version().commitment(),
            }
        }
        fn plan(&self, spec: &Value) -> CellBep52ReleasePlanV2 {
            let v = self.data.version();
            let bindings = v
                .manifests()
                .iter()
                .enumerate()
                .map(|(i, m)| {
                    let entry = &spec["bindings"][i];
                    let mapping = hex::decode(entry["cbm2"].as_str().unwrap()).unwrap();
                    let b = CellBep52StorageBindingV2::from_pinned_mapping(
                        m,
                        m.id(),
                        m.context(),
                        decode(&entry["mapping"]),
                        &mapping,
                    )
                    .unwrap();
                    assert_eq!(hex::encode(b.info_hash()), entry["info_hash"]);
                    b
                })
                .collect();
            let plan = CellBep52ReleasePlanV2::new(v.clone(), &self.ctx(), bindings).unwrap();
            assert_eq!(hex::encode(plan.commitment()), spec["plan"]);
            plan
        }
    }
    fn reservation(deadline: Instant) -> CellBep52ReleaseLimitsV2 {
        CellBep52ReleaseLimitsV2 {
            deadline,
            request_timeout: Duration::from_secs(5),
            max_connections: 32,
            max_received_bytes: 2 << 20,
            max_sent_bytes: 2 << 20,
            max_messages: 4096,
            max_readback_bytes: 4 * SIZE as u64,
            max_readback_chunks: 12,
            max_readback_attempts: 1,
        }
    }
    fn omitted(seed: u8) -> usize {
        match seed {
            21 | 84 => 0,
            11 | 12 => 1,
            22 => 2,
            _ => unreachable!(),
        }
    }
    fn prepare(input: &Value, deadline: Instant) {
        let stores: Vec<_> = (0..3)
            .map(|i| small_db(&format!("peer{i}/local.sqlite")))
            .collect();
        let mut specs = vec![];
        // A and B share both environment files and the tokenizer.
        for (g, seeds) in SEEDS.iter().enumerate() {
            let mut spec = input["releases"][g].clone();
            let r = Release::read(&spec);
            let pinned = r.data.pin_for_owner(&r.ctx(), r.trusted).unwrap();
            let mut maps = vec![];
            let mut bindings = vec![];
            for (i, m) in r.data.version().manifests().iter().enumerate() {
                let seed = seeds[i];
                let bytes: Vec<_> = (0..SIZE)
                    .map(|j| seed.wrapping_add((j % 251) as u8))
                    .collect();
                let limits = CellReleaseLimitsV1 {
                    deadline,
                    max_payload_bytes: SIZE as u64,
                    max_chunks: 3,
                };
                let b = CellBep52StorageBindingV2::from_pinned_reader(
                    m,
                    m.id(),
                    m.context(),
                    &mut bytes.as_slice(),
                    limits,
                )
                .unwrap();
                maps.push(json!({"cbm2":hex::encode(b.mapping_bytes()),"mapping":hex::encode(b.mapping_id()),
                         "manifest":hex::encode(m.id()),"info_hash":hex::encode(b.info_hash())}));
                bindings.push(b);
                for (peer, store) in stores.iter().enumerate() {
                    if peer == omitted(seed) {
                        continue;
                    }
                    store.put_manifest(m.id(), &m.encode()).unwrap();
                    for (j, (chunk, part)) in m.chunks().iter().zip(bytes.chunks(16384)).enumerate()
                    {
                        pinned.verify_chunk(m.id(), j, part).unwrap();
                        store.put_chunk(chunk, part).unwrap();
                    }
                }
            }
            let p =
                CellBep52ReleasePlanV2::new(r.data.version().clone(), &r.ctx(), bindings).unwrap();
            spec["bindings"] = json!(maps);
            spec["plan"] = json!(hex::encode(p.commitment()));
            specs.push(spec);
        }
        send(json!({"releases":specs}));
    }
    fn totals(s: &CellBep52ReleaseSessionV2<'_>) -> Value {
        let u = s.usage();
        assert!(u.refused_connections == 0 && u.dht_query_attempts == 0);
        json!({"connections":u.connection_attempts,"rx":u.received_bytes,"tx":u.sent_bytes,
           "completed":u.completed_fetches,"dht":u.dht_query_attempts,"refusals":u.refused_connections})
    }
    fn serve(input: &Value, deadline: Instant) {
        let peer = input["peer"].as_u64().unwrap() as usize;
        assert!(peer < 3);
        let db = CellStoreV1::open_read_only(Path::new("local.sqlite")).unwrap();
        let specs = &input["releases"];
        let rr: Vec<_> = (0..2usize).map(|g| Release::read(&specs[g])).collect();
        let plans: Vec<_> = (0..2usize).map(|g| rr[g].plan(&specs[g])).collect();
        let mut owners: Vec<_> = plans
            .iter()
            .enumerate()
            .map(|(g, p)| {
                CellBep52ReleaseSessionV2::new(
                    [10 + (peer * 2 + g) as u8; 32],
                    p,
                    decode(&specs[g]["plan"]),
                    &rr[g].ctx(),
                    reservation(deadline),
                )
                .unwrap()
            })
            .collect();
        // Use a separate ephemeral endpoint per owned (version, member).
        let mut list = vec![];
        let mut slots = vec![];
        for (g, p) in plans.iter().enumerate() {
            let pinned = rr[g]
                .data
                .pin_for_owner(&rr[g].ctx(), rr[g].trusted)
                .unwrap();
            for (i, b) in p.bindings().iter().enumerate() {
                let m = b.manifest();
                let have = omitted(SEEDS[g][i]) != peer;
                for (j, chunk) in m.chunks().iter().enumerate() {
                    let data = db.chunk(chunk.sha256).unwrap();
                    assert_eq!(have, data.is_some());
                    if let Some(data) = data {
                        pinned.verify_chunk(m.id(), j, &data).unwrap();
                    }
                }
                if !have {
                    continue;
                }
                let listener = TcpListener::bind((LOCAL, 0)).unwrap();
                listener.set_nonblocking(true).unwrap();
                slots.push((g, i, listener.local_addr().unwrap().port()));
                list.push((g, i, listener));
            }
        }
        let stats = db.cache_usage().unwrap();
        send(
            json!({"peer":peer,"inventory":slots,"manifests":stats.manifest_rows,"chunks":stats.chunk_rows}),
        );
        let (tx, rx) = mpsc::channel();
        let stop = thread::spawn(move || tx.send(signal()).unwrap());
        let mut transactions = vec![];
        loop {
            assert!(Instant::now() < deadline);
            if let Ok(cmd) = rx.try_recv() {
                assert_eq!(cmd, "STOP");
                break;
            }
            for (g, i, listener) in &list {
                match listener.accept() {
                    Ok((stream, addr)) => {
                        assert_eq!(addr.ip(), LOCAL);
                        stream.set_nonblocking(false).unwrap();
                        owners[*g]
                            .serve_member(
                                &db,
                                *i,
                                decode(&specs[*g]["plan"]),
                                &rr[*g].ctx(),
                                stream,
                                [0x43 + peer as u8; 20],
                            )
                            .unwrap();
                        transactions.push((*g, *i));
                    }
                    Err(e) if e.kind() == io::ErrorKind::WouldBlock => {}
                    Err(e) => panic!("listener {e}"),
                }
            }
            thread::sleep(Duration::from_millis(1));
        }
        stop.join().unwrap();
        send(
            json!({"peer":peer,"served":transactions,"usage":owners.iter().map(totals).collect::<Vec<_>>()}),
        );
    }
    fn consume(input: &Value, deadline: Instant) {
        let spec = &input["spec"];
        let r = Release::read(spec);
        let p = r.plan(spec);
        let ctx = r.ctx();
        let pin = decode(&spec["plan"]);
        let db = if input["readonly"] == true {
            CellStoreV1::open_read_only(Path::new("local.sqlite")).unwrap()
        } else {
            small_db("local.sqlite")
        };
        let operation = input["ordinal"].as_u64().unwrap();
        assert!((1..=30).contains(&operation));
        let mut sess = CellBep52ReleaseSessionV2::new(
            [0x70 + operation as u8; 32],
            &p,
            pin,
            &ctx,
            reservation(deadline),
        )
        .unwrap();
        let mut parts = vec![];
        if input["readonly"] != true {
            for (i, b) in p.bindings().iter().enumerate() {
                let port = u16::try_from(input["ports"][i].as_u64().unwrap()).unwrap();
                let peers: Vec<SocketAddr> = if port == 0 {
                    vec![]
                } else {
                    vec![SocketAddr::from((LOCAL, port))]
                };
                let report = sess
                    .fetch_member(&db, i, pin, &ctx, &peers, [0x70 + operation as u8; 20])
                    .unwrap();
                assert_eq!(report.manifest_id, b.manifest_id());
                assert_eq!(
                    report.supplying_peers.iter().copied().collect::<Vec<_>>(),
                    peers
                );
                parts.push(json!({"member":i,"cached":report.cached_chunks,"downloaded":report.downloaded_chunks,
                              "bytes":report.downloaded_bytes,"suppliers":report.supplying_peers.len()}));
                if i == 0 && input["hold"] == true {
                    send(json!({"held_first":parts[0],"root":hex::encode(r.trusted)}));
                    assert_eq!(signal(), "RESUME");
                }
            }
        }
        let total = sess.verify_complete(&db, pin, &ctx).unwrap();
        assert_eq!(
            (total.manifests, total.chunks, total.payload_bytes),
            (4, 12, 4 * SIZE as u64)
        );
        let mut budget = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                max_payload_bytes: 4 * SIZE as u64,
                max_chunks: 12,
                deadline,
            },
            1,
        )
        .unwrap();
        let checked = r
            .data
            .verify_cached(&db, &ctx, r.trusted, &mut budget)
            .unwrap();
        let used = checked.usage();
        assert_eq!(
            (
                used.attempted_scans,
                used.reserved_chunks,
                used.reserved_payload_bytes
            ),
            (1, 12, 4 * SIZE as u64)
        );
        let stats = db.cache_usage().unwrap();
        if input["export"] == true {
            let path = Path::new("ready");
            fs::create_dir(path).unwrap();
            let view = r.data.pin_for_owner(&ctx, r.trusted).unwrap();
            for m in p.version().manifests() {
                for (i, c) in m.chunks().iter().enumerate() {
                    let data = db.chunk(c.sha256).unwrap().unwrap();
                    view.verify_chunk(m.id(), i, &data).unwrap();
                    fs::write(path.join(hex::encode(c.sha256)), data).unwrap();
                }
            }
        }
        send(
            json!({"members":parts,"usage":totals(&sess),"tcv2":hex::encode(checked.content().commitment()),
         "plan":hex::encode(p.commitment()),"total_bytes":total.payload_bytes,"total_chunks":total.chunks,
         "tcv2_scans":used.attempted_scans,"release_readbacks":sess.readback_usage().completed,
         "db_chunks":stats.chunk_rows,"db_manifests":stats.manifest_rows}),
        );
    }
    pub fn run() {
        use std::os::unix::fs::MetadataExt;
        let prior: u64 = fs::read_to_string("/fixture/netns")
            .expect("run the isolated test driver")
            .trim()
            .parse()
            .unwrap();
        assert_ne!(prior, fs::metadata("/proc/self/ns/net").unwrap().ino());
        let input: Value = serde_json::from_str(&signal()).unwrap();
        let deadline = Instant::now() + Duration::from_secs(55);
        match input["op"].as_str().unwrap() {
            "prepare" => prepare(&input, deadline),
            "serve" => serve(&input, deadline),
            "consume" => consume(&input, deadline),
            _ => panic!("role"),
        }
    }
}
