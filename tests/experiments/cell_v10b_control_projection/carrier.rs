//! The control packet is a local application payload on the native TCQ3 service.
#![allow(dead_code, unused_imports)]
include!("data_path.rs");

fn scope() -> String {
    std::env::var("DEV_PHASE").unwrap_or_else(|_| "all".into())
}

fn serve_control(stage: &Path) -> R<Value> {
    let began = Instant::now();
    let dl = began + Duration::from_secs(OVERALL);
    let store_path = stage.join("control-source.sqlite");
    let src = CellStoreV1::open(&store_path, config())?;
    let ctx = CellContextV1 {
        family: "bep52-parallel-observer-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let m = src.pack_file(&stage.join("packet"), ctx, 16384)?;
    src.verify_complete(&m)?;
    let n = m.size();
    assert!(n <= 65536);
    let pieces = m.chunks().len() as u64;
    let frames = pieces + 2;
    let bytes = n + m.encode().len() as u64 + 9 * frames + 1;
    let initial = cache(&src)?;
    drop(src);
    let listener = TcpListener::bind("127.0.0.1:0")?;
    let port = listener.local_addr()?.port();
    let ready = || {
        println!("{}", json!({"port":port,"pin":hex::encode(m.id())}));
        io::stdout().flush()?;
        Ok(())
    };
    let limits = CellPersistentServeLimitsV2 {
        serving: CellServeLimitsV1 {
            request_timeout: Duration::from_secs(PER_CONNECTION),
            overall_timeout: dl.saturating_duration_since(Instant::now()),
            max_workers: 1,
            max_connections: 1,
            max_response_bytes: bytes,
        },
        max_requests: frames,
        max_requests_per_connection: frames,
    };
    let r = serve_cells_persistent_rarest_first_with_ready(
        &listener,
        &store_path,
        &AtomicBool::new(false),
        limits,
        &ready,
    )?;
    let s = r.serving;
    bound(dl)?;
    Ok(
        json!({"ns":began.elapsed().as_nanos(),"cache":initial,"pin":hex::encode(m.id()),
              "manifest":m.encode().len(),"cells":[n,pieces],
              "owner":[r.request_attempts,s.accepted_connections,s.overloaded_connections,
                       s.completed_requests,s.peak_active_workers,s.sent_response_bytes]}),
    )
}

fn receive_control(peer: &Value, path: &Path) -> R<Value> {
    assert!(!Path::new("stores").exists());
    let began = Instant::now();
    let deadline = began + Duration::from_secs(OVERALL);
    let port = u16::try_from(peer["port"].as_u64().ok_or("port")?)?;
    assert_ne!(port, 0);
    let address = SocketAddr::from(([127, 0, 0, 1], port));
    let limits = CellPersistentPeerLimitsV2 {
        peer: CellPeerLimitsV1 {
            request_timeout: Duration::from_secs(PER_CONNECTION),
            overall_timeout: deadline.saturating_duration_since(Instant::now()),
            max_cell_bytes: 65536,
            parallelism: 1,
            max_connections: 1,
            max_response_bytes: 65974,
        },
        max_requests: 6,
        max_requests_per_connection: 6,
    };
    let pin = decode(&peer["pin"])?;
    let store = CellStoreV1::open(Path::new("control.sqlite"), config())?;
    let initial = cache(&store)?;
    let (m, r) = fetch_cell_persistent_rarest_first_to_file(&store, pin, &[address], limits, path)?;
    assert_eq!(m.id(), pin);
    let terminal = cache(&store)?;
    drop(store);
    let reopened = CellStoreV1::open_read_only(Path::new("control.sqlite"))?;
    reopened.verify_complete(&m)?;
    assert_eq!(terminal, cache(&reopened)?);
    let obs = r.fetch;
    assert_eq!(
        obs.supplying_peers.iter().copied().collect::<Vec<_>>(),
        vec![address]
    );
    assert_eq!(obs.manifest_id, pin);
    assert_eq!(obs.payload_sha256, m.payload_sha256());
    bound(deadline)?;
    Ok(
        json!({"ns":began.elapsed().as_nanos(),"pin":hex::encode(pin),"before":initial,"after":terminal,
        "ledger":[r.request_attempts,obs.connection_attempts,obs.cached_chunks,obs.downloaded_chunks,
                  obs.downloaded_bytes,obs.received_response_bytes,obs.rejected_responses]}),
    )
}

fn main() -> R<()> {
    let argv: Vec<String> = std::env::args().collect();
    let data = match argv[1].as_str() {
        "offer" => serve_control(Path::new(&argv[4]))?,
        "receive" => receive_control(&serde_json::from_str(&argv[4])?, Path::new(&argv[5]))?,
        "open" if scope() == "child" => {
            assert!(!Path::new("stores").exists());
            let args: Value = serde_json::from_slice(&fs::read("args.json")?)?;
            verify(
                Path::new("receiver/db.sqlite"),
                &args,
                "child",
                "packed",
                195,
            )?
        }
        _ => return data_action(),
    };
    println!("{data}");
    Ok(())
}
