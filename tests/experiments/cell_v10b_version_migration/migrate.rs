//! Synthetic cross-process version transitions using the unmodified V10b V3 owner.
include!("foundation.rs");
include!("shared.rs");
include!("restore.rs");
use std::path::Path;

fn value_for(index: u64, kind: &str) -> u64 {
    match kind {
        "packed" if (100..104).contains(&index) => index + 1,
        "spread" if index % (1 << 20) == 200 => index + 1,
        "dense" => index + 512,
        _ => index,
    }
}
fn layout(f: &fixture::Fixture) -> R<Vec<(usize, Vec<u32>)>> {
    let mut layout = vec![(f.member_index, vec![0, 2]), (f.member_index, vec![1, 3])];
    for size in [34, 27, 59] {
        let i = f
            .plan
            .bindings()
            .iter()
            .position(|b| b.manifest().size() == size)
            .ok_or("fixture role")?;
        layout.push((i, vec![0]));
    }
    Ok(layout)
}
fn init(root: &Path, kind: &str, pins: &Value, base: &Value) -> R<Value> {
    let parent = if kind == "parent" {
        None
    } else {
        Some(decode(&base["model"])?)
    };
    let f = fixture::create(SIZE, kind, parent)?;
    let store = CellStoreV1::open_read_only(&f.source_path)?;
    let expected = context(&f);
    let dl = Instant::now() + Duration::from_secs(60);
    let mut session = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: f.plan.payload_bytes(),
            max_chunks: f.plan.chunks(),
            deadline: dl,
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(f.plan.version(), &store, &expected, &mut session)?;
    let snapshot = comparison::snapshot(&f)?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, f.plan.bindings().to_vec())?;
    assert_eq!(plan.commitment(), decode(&pins["v3"])?);
    assert_eq!(snapshot.commitment(), decode(&pins["snapshot"])?);
    assert_eq!(f.plan.version().model().id(), decode(&pins["model"])?);
    fs::create_dir(root)?;
    fs::write(root.join("content"), plan.content().encode())?;
    fs::write(root.join("snapshot"), snapshot.encode())?;
    for (i, b) in f.plan.bindings().iter().enumerate() {
        fs::write(root.join(format!("map-{i}")), b.mapping_bytes())?;
    }
    let mut sources = Vec::new();
    let seeds = Path::new("seeds").join(kind);
    fs::create_dir(&seeds)?;
    for (p, (i, parts)) in layout(&f)?.into_iter().enumerate() {
        let view = CellStoreV1::open(&seeds.join(format!("{p}.sqlite")), config())?;
        populate(&store, &view, &f.plan.bindings()[i], &parts)?;
        sources.push(json!([i, parts, cache(&view)?]));
    }
    let sizes = ["content", "snapshot", "map-0", "map-1", "map-2", "map-3"]
        .map(|name| fs::metadata(root.join(name)).unwrap().len());
    Ok(
        json!({"pin":hex::encode(plan.commitment()),"sources":sources,"metadata":sizes,"full":cache(&store)?}),
    )
}
fn provider(root: &Path, kind: &str, pins: &Value, peer: usize) -> R<Value> {
    let deadline = Instant::now() + Duration::from_secs(60);
    let (f, plan, _) = restore(root, pins)?;
    let path = Path::new("seeds").join(kind).join(format!("{peer}.sqlite"));
    let (index, parts) = layout(&f)?[peer].clone();
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    println!("{}", listener.local_addr()?.port());
    io::stdout().flush()?;
    let source = supply(&f, deadline, 5, peer, &path, vec![(index, parts, listener)])?;
    Ok(json!({"pin":hex::encode(plan.commitment()),"service":source}))
}
fn consume(root: &Path, kind: &str, pins: &Value, path: &Path, ports: &Value, op: u8) -> R<Value> {
    let now = Instant::now();
    let deadline = now + Duration::from_secs(60);
    let (f, plan, snap) = restore(root, pins)?;
    let expected = context(&f);
    let pin = plan.commitment();
    let mut session = CellBep52ReleaseContentSessionV3::new(
        [op; 32],
        &plan,
        pin,
        &expected,
        allowance(&f, deadline),
    )?;
    let mut addresses = vec![Vec::new(); 4];
    for (p, (i, _)) in layout(&f)?.iter().enumerate() {
        if let Some(n) = ports[p].as_u64() {
            let port = u16::try_from(n)?;
            assert!(port != 0);
            addresses[*i].push(SocketAddr::from(([127, 0, 0, 1], port)));
        }
    }
    let dst = CellStoreV1::open(path, config())?;
    let initial = inventory(&dst, &f)?;
    let mut entries = Vec::new();
    for (index, list) in addresses.iter().enumerate() {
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
        let result = session.fetch_member_parallel(&dst, index, pin, &expected, peers)?;
        entries.push(json!([receipt(&result), ledger(&session)]));
    }
    let fetch_ns = now.elapsed().as_nanos();
    drop(dst);
    let dst = CellStoreV1::open_read_only(path)?;
    let done = session.verify_complete(&dst, pin, &expected)?;
    assert_eq!(done.operation_id(), [op; 32]);
    assert_eq!(done.plan_commitment(), pin);
    assert!(done.verified_content().content() == plan.content());
    let cancellation = session.cancellation_handle();
    let typed = comparison::compute(&f, &snap, &dst, [179; 32], deadline, &cancellation, kind)?;
    let ns = now.elapsed().as_nanos();
    let post = inventory(&dst, &f)?;
    bound(deadline)?;
    Ok(
        json!({"pin":hex::encode(pin),"operation":op,"initial":initial,"members":entries,
 "post":post,"final":ledger(&session),"typed":typed,"fetch_ns":fetch_ns,"ns":ns}),
    )
}
fn lineage(path: &Path, kind: &str, args: &Value) -> R<Value> {
    let began = Instant::now();
    let deadline = began + Duration::from_secs(60);
    let (p, pp, _) = restore(Path::new("meta/parent"), &args["parent"])?;
    let (q, qp, _) = restore(&Path::new("meta").join(kind), &args["child"])?;
    p.plan.version().model().verify_parent_roots(&[])?;
    q.plan
        .version()
        .model()
        .verify_parent_roots(&[p.plan.version().model().clone()])?;
    let mut nodes = vec![pp.content().clone(), qp.content().clone()];
    nodes.sort_by_key(CellVersionContentV2::commitment);
    let index = nodes
        .iter()
        .position(|x| x.commitment() == qp.content().commitment())
        .ok_or("root")?;
    let graph = CellVersionContentClosureV3::new(vec![index as u16], nodes)?;
    let decoded = CellVersionContentClosureV3::decode(&graph.encode())?;
    assert!(decoded == graph);
    let proof = &args["proof"];
    let chosen = [decode(&proof["root"])?];
    let pin = CellContentLineagePinV3 {
        commitment: decode(&proof["commitment"])?,
        roots: &chosen,
    };
    let mut selected = [&p, &q];
    selected.sort_by_key(|f| f.plan.version().commitment());
    let views = selected.map(context);
    let entries = selected
        .iter()
        .map(|f| CellRetainedVersionEntryV1 {
            version: f.plan.version().clone(),
            retain_from_height: 20,
            retain_until_height: 100,
        })
        .collect();
    let retained = CellRetainedVersionSetV1::new(7, entries)?;
    let owner = CellRetainedSetOwnerV1 {
        commitment: decode(&proof["retained"])?,
        epoch: 7,
        current_height: 30,
        required_until_height: 90,
        versions: &views,
    };
    let store = CellStoreV1::open_read_only(path)?;
    let bytes = 2 * p.plan.payload_bytes();
    let chunks = 2 * p.plan.chunks();
    let mut budget = CellRetainedReadBudgetV1::new(deadline, 1, 8, bytes, chunks);
    let archive = match retained.verify_cached(&store, &owner, &mut budget) {
        Ok(r) => {
            assert_eq!(r.commitment(), owner.commitment);
            json!([r.manifests(), r.payload_bytes(), r.chunks()])
        }
        Err(e) => json!(e.to_string()),
    };
    let a = budget.usage();
    let mut credit = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: bytes,
            max_chunks: chunks,
            deadline,
        },
        2,
    )?;
    let proof_result =
        match retained.verify_content_lineage_cached(&decoded, &store, &owner, &pin, &mut credit) {
            Ok(r) => {
                assert_eq!(r.retained_commitment(), owner.commitment);
                assert_eq!(r.content().commitment(), pin.commitment);
                json!(true)
            }
            Err(e) => json!(e.to_string()),
        };
    let b = credit.usage();
    bound(deadline)?;
    Ok(
        json!({"archive":archive,"archive_charge":[a.attempts_committed,a.manifests_committed,a.payload_bytes_committed,a.chunks_committed],
 "lineage":proof_result,"content_charge":[b.attempted_scans,b.reserved_payload_bytes,b.reserved_chunks],
 "size":graph.encode().len(),"pin":hex::encode(graph.commitment()),"retained":hex::encode(retained.commitment()),
 "cas":cache(&store)?,"elapsed_ns":began.elapsed().as_nanos()}),
    )
}
fn main() -> R<()> {
    let argv = std::env::args().collect::<Vec<_>>();
    let kind = &argv[2];
    assert!(["parent", "identity", "packed", "spread", "dense"].contains(&kind.as_str()));
    let root = Path::new("meta").join(kind);
    let args: Value = serde_json::from_str(&argv[3])?;
    let pins = &args["pins"];
    let path = Path::new("receiver.sqlite");
    let result = match argv[1].as_str() {
        "init" => init(&root, kind, pins, &args["parent"])?,
        "provider" => provider(&root, kind, pins, args["peer"].as_u64().unwrap() as usize)?,
        "get" => consume(
            &root,
            kind,
            pins,
            path,
            &args["ports"],
            args["op"].as_u64().unwrap() as u8,
        )?,
        "lineage" => lineage(path, kind, &args)?,
        _ => return Err("unknown operation".into()),
    };
    println!("{}", result);
    Ok(())
}
