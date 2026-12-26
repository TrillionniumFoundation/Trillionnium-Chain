// Additive example code. The module also includes the unchanged public direct experiment.
fn piece_supply() {
    let arg: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let started = Instant::now();
    let cpu = cpu_ns();
    let role = arg["role"].as_u64().unwrap() as usize;
    let position = [1, 2, 4].iter().position(|i| *i == role).unwrap();
    let manifests = arg["manifests"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| CellManifestV1::decode(&wire(v)).unwrap())
        .collect::<Vec<_>>();
    assert_eq!(manifests.len(), 3);
    let target = &manifests[position];
    let source = db(".");
    for m in &manifests {
        source.put_manifest(m.id(), &m.encode()).unwrap();
    }
    let mut expected = 0u64;
    for pair in arg["pieces"].as_array().unwrap() {
        let index = pair[0].as_u64().unwrap() as usize;
        assert_eq!(expected & (1u64 << index), 0);
        source
            .put_chunk(&target.chunks()[index], &wire(&pair[1]))
            .unwrap();
        expected |= 1u64 << index;
    }
    let budget = match (role, expected.count_ones()) {
        (4, 1) => 256,
        (1 | 2, 8) => 150000,
        (1 | 2, 16 | 33) => 300000,
        _ => panic!("unexpected assignment"),
    };
    drop(source);
    let path = Path::new("cas.sqlite");
    let state = {
        let checked = CellStoreV1::open_read_only(path).unwrap();
        for (k, m) in manifests.iter().enumerate() {
            assert_eq!(&checked.manifest(m.id()).unwrap().unwrap(), m);
            for (index, c) in m.chunks().iter().enumerate() {
                let present = checked.chunk(c.sha256).unwrap().is_some();
                assert_eq!(present, k == position && expected & (1u64 << index) != 0);
            }
        }
        cache(&checked)
    };
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let bounds = CellPersistentServeLimitsV2 {
        serving: CellServeLimitsV1 {
            request_timeout: Duration::from_secs(3),
            overall_timeout: Duration::from_secs(30),
            max_workers: 1,
            max_connections: 1,
            max_response_bytes: budget,
        },
        max_requests: 32,
        max_requests_per_connection: 32,
    };
    let ready = || {
        println!(
            "{}",
            json!({"port":listener.local_addr().unwrap().port(),"mask":expected,
            "role":role,"id":hex::encode(target.id()),"cache":state,"ceiling":budget,
            "prepare_ns":elapsed(started),"prepare_cpu_ns":cpu_ns()-cpu})
        );
        io::stdout().flush().unwrap();
        Ok(())
    };
    let receipt =
        serve_cells_persistent_rarest_first_with_ready(&listener, path, &LIVE, bounds, &ready)
            .unwrap();
    let u = receipt.serving;
    println!(
        "{}",
        json!({"connections":u.accepted_connections,"overloaded":u.overloaded_connections,
        "workers":u.peak_active_workers,"completed":u.completed_requests,
        "sent":u.sent_response_bytes,"attempted":receipt.request_attempts,
        "cpu_ns":cpu_ns()-cpu,"elapsed_ns":elapsed(started)})
    );
}

fn piece_receive(req: &Value) -> Value {
    let start = Instant::now();
    let cpu = cpu_ns();
    let deadline = start + Duration::from_secs(20);
    let spec = &req["owner"];
    let r = Release::from(spec);
    assert_eq!(r.n, 3);
    let parent = CellVersionManifestV1::decode(&wire(&req["parent"])).unwrap();
    assert_eq!(parent.commitment(), bytes(&req["parent_pin"]));
    parent.model().verify_parent_roots(&[]).unwrap();
    r.content
        .version()
        .model()
        .verify_parent_roots(std::slice::from_ref(parent.model()))
        .unwrap();
    let store = db("receiver");
    let before = cache(&store);
    let content = r
        .content
        .pin_for_owner(&r.expected().version, r.content_pin)
        .unwrap();
    for i in 0..5 {
        let m = item(&r, spec, i);
        content.verify_manifest(m).unwrap();
        let ctx = if i == 4 {
            &r.env.context
        } else {
            &r.model.context
        };
        let binding = CellBep52BindingV1::from_pinned_manifest(m, m.id(), ctx).unwrap();
        binding
            .verify_magnet(spec["magnets"][i].as_str().unwrap())
            .unwrap();
        assert_eq!(&store.put_manifest(m.id(), &m.encode()).unwrap(), m);
    }
    let prepared = cache(&store);
    let peers = req["providers"]
        .as_array()
        .unwrap()
        .iter()
        .map(|value| {
            let port = u16::try_from(value.as_u64().unwrap()).unwrap();
            assert!(port > 0);
            SocketAddr::V4(SocketAddrV4::new(Ipv4Addr::LOCALHOST, port))
        })
        .collect::<Vec<_>>();
    assert!([3, 5].contains(&peers.len()));
    let options = CellReleaseFetchOptionsV2 {
        limits: CellReleaseFetchLimitsV1 {
            peer: CellPeerLimitsV1 {
                request_timeout: Duration::from_secs(3),
                overall_timeout: Duration::from_secs(10),
                max_cell_bytes: 524376,
                parallelism: 2,
                max_connections: 5,
                max_response_bytes: 1 << 20,
            },
            release: CellReleaseLimitsV1 {
                deadline,
                max_payload_bytes: RELEASE_BYTES,
                max_chunks: 101,
            },
        },
        transport: CellFetchTransportV2::PersistentRarestFirstV3 {
            max_requests: 64,
            max_requests_per_connection: 32,
        },
    };
    let prep = elapsed(start);
    let prep_cpu = cpu_ns() - cpu;
    let result = fetch_complete_version(
        &store,
        r.content.version(),
        &r.expected().version,
        &peers,
        options,
        Some(&LIVE),
    );
    let fetched = elapsed(start);
    let fetched_cpu = cpu_ns() - cpu;
    let observed = match result {
        Ok(o) => o,
        Err(e) => {
            let u = e.transport();
            return json!({"failure":e.to_string(),"tcp":u.connection_attempts,"requests":u.request_attempts,
                          "rx":u.received_response_bytes,"cpv4":null,"typed":null});
        }
    };
    assert!(!observed.cache_only());
    assert_eq!(observed.supplying_peers(), &peers.iter().copied().collect());
    let u = observed.transport();
    let transport = json!({"tcp":u.connection_attempts,"requests":u.request_attempts,
        "rx":u.received_response_bytes,"suppliers":observed.supplying_peers().iter().map(|p|p.port()).collect::<Vec<_>>(),
        "cached":observed.cached_chunks(),"chunks":observed.downloaded_chunks(),
        "payload":observed.downloaded_bytes(),"rejected":observed.rejected_responses()});
    // No permitted TCP peer here. Re-read the newly assembled bytes under the owner's
    // complete TCV2 expectations before admitting the release to the CPV4 and CTS1 path.
    assert_eq!(req["ports"], json!([0, 0, 0, 0, 0]));
    let strong = (0..5)
        .map(|i| one(req, &r, &store, i, start, deadline))
        .collect::<Vec<_>>();
    let checked = elapsed(start);
    let checked_cpu = cpu_ns() - cpu;
    let scan = r.authorize(&store, 120, deadline);
    let after = cache(&store);
    let decision = elapsed(start);
    let decision_cpu = cpu_ns() - cpu;
    let tensors = typed(&r, &store, deadline);
    let finish = elapsed(start);
    let done_cpu = cpu_ns() - cpu;
    assert!(Instant::now() < deadline);
    json!({"state":[before,prepared,after],"transport":transport,"strong":strong,
      "version":hex::encode(r.version_pin),"content":hex::encode(r.content_pin),
      "cpv4":scan,"typed":tensors,"wall_ns":[prep,fetched,checked,decision,finish],
      "cpu_ns":[prep_cpu,fetched_cpu,checked_cpu,decision_cpu,done_cpu]})
}

pub fn piece_route() {
    match std::env::args().nth(1).as_deref() {
        Some("piece-source") => piece_supply(),
        Some("piece-receiver") => {
            let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
            println!("{}", piece_receive(&req));
        }
        _ => route(),
    }
}
