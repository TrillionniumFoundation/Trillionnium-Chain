// Included by a temporary module containing the existing multi-source probe.
use rustix::event::{poll, PollFd, PollFlags, Timespec};
use std::io::Write;
use std::net::TcpListener;

fn limits(deadline: Instant) -> CellBep52PeerLimitsV1 {
    CellBep52PeerLimitsV1 {
        deadline,
        request_timeout: Duration::from_secs(3),
        max_connections: 1,
        max_received_bytes: 1 << 20,
        max_sent_bytes: 1 << 20,
        max_messages: 256,
    }
}

// Uncontacted seeds get one control message on stdin after receiver exit.
fn supply() {
    let stdin = io::stdin();
    let mut line = String::new();
    stdin.read_line(&mut line).unwrap();
    let input: Value = serde_json::from_str(&line).unwrap();
    drop(line);
    let store = CellStoreV1::open(
        Path::new("cas.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 32 << 20,
            max_chunk_rows: 64,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let m = CellManifestV1::decode(&wire(&input["manifest"])).unwrap();
    let data = wire(&input["payload"]);
    store.put_manifest(m.id(), &m.encode()).unwrap();
    for (c, part) in m.chunks().iter().zip(data.chunks(16384)) {
        store.put_chunk(c, part).unwrap();
    }
    drop(data);
    drop(input);
    let binding = CellBep52BindingV1::from_pinned_manifest(&m, m.id(), m.context()).unwrap();
    let end = Instant::now() + Duration::from_secs(30);
    let seed = CellBep52SeedV1::prepare(&store, &binding, end).unwrap();
    let mut session = CellBep52PeerSessionV1::new(m.id(), limits(end)).unwrap();
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let u = store.cache_usage().unwrap();
    println!(
        "{}",
        json!({"id":hex::encode(m.id()),"magnet":binding.magnet().encode(),
      "port":listener.local_addr().unwrap().port(),
      "cas":{"logical":u.logical_bytes,"files":u.manifest_rows,"chunks":u.chunk_rows}})
    );
    io::stdout().flush().unwrap();
    let mut wait = [
        PollFd::new(&listener, PollFlags::IN),
        PollFd::new(&stdin, PollFlags::IN),
    ];
    assert!(
        poll(
            &mut wait,
            Some(&Timespec {
                tv_sec: 30,
                tv_nsec: 0
            })
        )
        .unwrap()
            > 0
    );
    let result = if wait[0].revents().contains(PollFlags::IN) {
        let (stream, peer) = listener.accept().unwrap();
        assert!(peer.ip().is_loopback());
        let id = m.id()[..20].try_into().unwrap();
        match seed.serve_connection(stream, id, &mut session) {
            Ok(()) => "closed".to_owned(),
            Err(e) => format!("{e:?}"),
        }
    } else {
        let mut stop = String::new();
        stdin.read_line(&mut stop).unwrap();
        assert_eq!(stop, "finished\n");
        "unused".to_owned()
    };
    let u = session.usage();
    println!(
        "{}",
        json!({"status":result,"ledger":{"tcp":u.connection_attempts,
        "udp":u.dht_query_attempts,"rx":u.received_bytes,"tx":u.sent_bytes,
        "rx_msg":u.received_messages,"tx_msg":u.sent_messages,"complete":u.completed_fetches}})
    );
}

fn observe(
    req: &Value,
    r: &Release,
    store: &CellStoreV1,
    i: usize,
    start: Instant,
    end: Instant,
) -> Value {
    let begin = elapsed(start);
    let spec = &req["owner"];
    let m = item(r, spec, i);
    let ctx = if i == 4 {
        &r.env.context
    } else {
        &r.model.context
    };
    let binding = CellBep52BindingV1::from_pinned_manifest(m, m.id(), ctx).unwrap();
    binding
        .verify_magnet(spec["magnets"][i].as_str().unwrap())
        .unwrap();
    let pin = r
        .content
        .pin_for_owner(&r.expected().version, r.content_pin)
        .unwrap();
    pin.verify_manifest(m).unwrap();
    let port = u16::try_from(req["ports"][i].as_u64().unwrap()).unwrap();
    let peers = if port == 0 {
        vec![]
    } else {
        vec![SocketAddr::V4(SocketAddrV4::new(Ipv4Addr::LOCALHOST, port))]
    };
    let mut session =
        CellBep52PeerSessionV1::new(bytes(&req["operations"][i]), limits(end)).unwrap();
    let request = elapsed(start);
    let result =
        fetch_cell_bep52_with_content(store, &binding, &pin, &peers, [77; 20], &mut session);
    let stop = elapsed(start);
    let u = session.usage();
    let mut log = json!({"i":i,"id":hex::encode(m.id()),"port":port,"window":[begin,request,stop],
        "tcp":[u.connection_attempts,u.dht_query_attempts,u.completed_fetches,u.received_bytes,
               u.sent_bytes,u.received_messages,u.sent_messages]});
    match result {
        Ok(report) => {
            assert!(
                session.refusals().is_empty() && u.refused_connections + u.refused_dht_queries == 0
            );
            assert_eq!(
                report.supplying_peers.into_iter().collect::<Vec<_>>(),
                peers
            );
            log["pieces"] = json!([
                report.cached_chunks,
                report.downloaded_chunks,
                report.downloaded_bytes
            ]);
        }
        Err(e) => {
            log["error"] = json!(format!("{e:?}"));
            log["reasons"] = json!(session.refusals().iter().map(|x| &x.1).collect::<Vec<_>>());
            log["refused"] = json!(u.refused_connections);
        }
    }
    log
}

fn concurrent(req: &Value) -> Value {
    let start = Instant::now();
    let cpu = cpu_ns();
    let end = start + Duration::from_secs(20);
    let r = Release::from(&req["owner"]);
    assert_eq!(r.n, 3);
    let parent = CellVersionManifestV1::decode(&wire(&req["parent"])).unwrap();
    assert_eq!(parent.commitment(), bytes(&req["parent_pin"]));
    parent.model().verify_parent_roots(&[]).unwrap();
    r.content
        .version()
        .model()
        .verify_parent_roots(std::slice::from_ref(parent.model()))
        .unwrap();
    let final_store = db("receiver");
    let before = cache(&final_store);
    let mut prefill = [0u64; 2];
    let mut merge = [0u64; 2];
    let mut stores = vec![final_store];
    let shared = req["mode"] == "shared";
    if shared {
        for _ in 1..5 {
            stores.push(db("receiver"));
        }
    } else {
        assert_eq!(req["mode"], "hybrid");
        fs::create_dir("member-2").unwrap();
        let stage = db("member-2");
        for c in item(&r, &req["owner"], 2).chunks() {
            if let Some(data) = stores[0].chunk(c.sha256).unwrap() {
                stage.put_chunk(c, &data).unwrap();
                prefill[0] += 1;
                prefill[1] += data.len() as u64;
            }
        }
        stores.push(stage);
    }
    let fetch_start = elapsed(start);
    let fetch_cpu = cpu_ns();
    let gate = Barrier::new(stores.len());
    let mut events = Vec::new();
    std::thread::scope(|threads| {
        let handles = stores
            .drain(..)
            .enumerate()
            .map(|(index, store)| {
                let barrier = &gate;
                let release = &r;
                threads.spawn(move || {
                    let jobs = if shared {
                        vec![index]
                    } else if index == 0 {
                        vec![0, 1, 3, 4]
                    } else {
                        vec![2]
                    };
                    barrier.wait();
                    let log = jobs
                        .into_iter()
                        .map(|i| observe(req, release, &store, i, start, end))
                        .collect::<Vec<_>>();
                    (store, log)
                })
            })
            .collect::<Vec<_>>();
        for worker in handles {
            let (store, mut log) = worker.join().unwrap();
            stores.push(store);
            events.append(&mut log);
        }
    });
    let fetch_done = elapsed(start);
    let fetch_end_cpu = cpu_ns();
    events.sort_by_key(|a| a["i"].as_u64().unwrap());
    let complete = events.iter().all(|e| e.get("error").is_none());
    let mut staged = vec![];
    let store = stores.remove(0);
    if !shared && complete {
        let stage = &stores[0];
        staged.push(cache(stage));
        let m = item(&r, &req["owner"], 2);
        assert_eq!(&stage.manifest(m.id()).unwrap().unwrap(), m);
        store.put_manifest(m.id(), &m.encode()).unwrap();
        for c in m.chunks() {
            if store.chunk(c.sha256).unwrap().is_none() {
                let data = stage.chunk(c.sha256).unwrap().unwrap();
                store.put_chunk(c, &data).unwrap();
                merge[0] += 1;
                merge[1] += data.len() as u64;
            }
        }
    }
    drop(stores);
    let merge_done = elapsed(start);
    let merge_cpu = cpu_ns();
    let scan = if complete {
        r.authorize(&store, 120, end)
    } else {
        Value::Null
    };
    let after = cache(&store);
    let decision = elapsed(start);
    let decision_cpu = cpu_ns();
    let tensors = if complete {
        typed(&r, &store, end)
    } else {
        Value::Null
    };
    assert!(Instant::now() < end);
    let finish = elapsed(start);
    let cpu_end = cpu_ns();
    json!({"state":[before,after],"sessions":events,"staged":staged,"prefill":prefill,"merge":merge,
        "cpv4":scan,"typed":tensors,"version":hex::encode(r.version_pin),"content":hex::encode(r.content_pin),
        "wall_ns":[fetch_start,fetch_done,merge_done,decision,finish],
        "cpu_ns":[fetch_cpu-cpu,fetch_end_cpu-cpu,merge_cpu-cpu,decision_cpu-cpu,cpu_end-cpu]})
}

fn inventory(req: &Value) -> Value {
    let spec = &req["owner"];
    let r = Release::from(spec);
    let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
    let mut members = vec![];
    for i in 0..5 {
        let m = item(&r, spec, i);
        let manifest = store.manifest(m.id()).unwrap().is_some();
        let mut mask = 0u64;
        for (j, c) in m.chunks().iter().enumerate() {
            if let Some(data) = store.chunk(c.sha256).unwrap() {
                assert_eq!(data.len(), c.size as usize);
                mask |= 1u64 << j;
            }
        }
        members.push(json!([manifest, mask]));
    }
    json!({"state":cache(&store),"present":members,"typed":null,"cpv4":null})
}

pub fn route() {
    match std::env::args().nth(1).as_deref() {
        Some("supply") => supply(),
        Some("candidate") => {
            let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
            let result = match req["mode"].as_str().unwrap() {
                "direct" | "parallel" => work(&req),
                "shared" | "hybrid" => concurrent(&req),
                _ => panic!("unknown mode"),
            };
            println!("{result}");
        }
        Some("inventory") => {
            let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
            println!("{}", inventory(&req));
        }
        _ => main(),
    }
}
