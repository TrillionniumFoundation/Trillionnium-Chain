//! Standalone synthetic sparse file carrier. Original V10b protocol and CAS remain unchanged.
include!("baseline.rs");
const LIMIT: usize = 16_384;
const PREFIX: usize = 4 + 64 + 64 + 4;
const PIECE: usize = 4 << 20;
fn carrier_context() -> CellContextV1 {
    CellContextV1 {
        family: "sparse-transfer-demo-v1".into(),
        base: [11; 32],
        parent: [12; 32],
        tokenizer: [13; 32],
        layout: [14; 32],
        runtime: [15; 32],
    }
}
fn endpoints(t: Instant) -> CellBep52PeerLimitsV1 {
    CellBep52PeerLimitsV1 {
        deadline: t,
        request_timeout: Duration::from_secs(5),
        max_connections: 1,
        max_received_bytes: 65536,
        max_sent_bytes: 65536,
        max_messages: 32,
    }
}
fn side_binding(pins: &Value) -> R<CellBep52StorageBindingV2> {
    let raw = fs::read("meta/manifest")?;
    let manifest = CellManifestV1::decode(&raw)?;
    let binding = CellBep52StorageBindingV2::from_pinned_mapping(
        &manifest,
        decode(&pins[0])?,
        &carrier_context(),
        decode(&pins[1])?,
        &fs::read("meta/mapping")?,
    )?;
    assert_eq!(binding.info_hash(), decode(&pins[2])?);
    assert_eq!(manifest.payload_sha256(), decode(&pins[3])?);
    assert!(manifest.size() <= LIMIT as u64 && manifest.chunks().len() == 1);
    Ok(binding)
}
fn versions(
    kind: &str,
    args: &Value,
) -> R<
    [(
        fixture::Fixture,
        CellBep52ReleaseContentPlanV3,
        CellReleaseSnapshotV1,
    ); 2],
> {
    let p = restore(Path::new("meta/parent"), &args["parent"])?;
    let q = restore(&Path::new("meta").join(kind), &args["pins"])?;
    q.0.plan
        .version()
        .model()
        .verify_parent_roots(&[p.0.plan.version().model().clone()])?;
    assert_eq!(q.0.binding.manifest().size(), p.0.binding.manifest().size());
    Ok([p, q])
}
fn seed_piece(
    store: &CellStoreV1,
    f: &fixture::Fixture,
    strong: &PinnedCellVersionContentV2<'_>,
    j: usize,
) -> R<Vec<u8>> {
    let m = f.binding.manifest();
    strong.verify_manifest(m)?;
    let raw = store
        .chunk(m.chunks()[j].sha256)?
        .ok_or("expected source piece")?;
    f.binding.verify_storage_chunk(j as u32, &raw)?;
    strong.verify_chunk(m.id(), j, &raw)?;
    Ok(raw)
}
fn pack(kind: &str, args: &Value) -> R<Value> {
    let start = Instant::now();
    let deadline = start + Duration::from_secs(60);
    let [(p, pp, _), (q, qp, _)] = versions(kind, args)?;
    let parent = pp
        .content()
        .pin_for_owner(&context(&p), decode(&args["parent"]["tcv2"])?)?;
    let child = qp
        .content()
        .pin_for_owner(&context(&q), decode(&args["pins"]["tcv2"])?)?;
    let mut raw = b"SRU1".to_vec();
    raw.extend(pp.commitment());
    raw.extend(qp.commitment());
    raw.extend([0u8; 4]);
    let mut touched = Vec::new();
    let mut differences = 0u32;
    for j in 0..4 {
        bound(deadline)?;
        let a = p.binding.manifest().chunks()[j].sha256;
        let b = q.binding.manifest().chunks()[j].sha256;
        if a == b {
            continue;
        }
        let db = |k: &str| {
            CellStoreV1::open_read_only(
                &Path::new("seeds").join(k).join(format!("{}.sqlite", j % 2)),
            )
        };
        let old = seed_piece(&db("parent")?, &p, &parent, j)?;
        let new = seed_piece(&db(kind)?, &q, &child, j)?;
        assert_eq!((old.len(), new.len()), (PIECE, PIECE));
        touched.push(j);
        for (w, (x, y)) in old.chunks_exact(4).zip(new.chunks_exact(4)).enumerate() {
            if x == y {
                continue;
            }
            let offset = j * PIECE + 4 * w;
            assert!(offset >= 4104);
            differences += 1;
            if raw.len() + 8 > LIMIT {
                return Ok(
                    json!({"decision":"dense","visited":touched,"observed_differences":differences,
      "bounded_bytes":raw.len(),"ns":start.elapsed().as_nanos()}),
                );
            }
            raw.extend((((offset - 4104) / 4) as u32).to_be_bytes());
            raw.extend(y);
        }
    }
    raw[PREFIX - 4..PREFIX].copy_from_slice(&differences.to_be_bytes());
    assert!(differences > 0);
    let input = tempfile::NamedTempFile::new()?;
    fs::write(input.path(), &raw)?;
    let store = CellStoreV1::open(Path::new("seeds/side.sqlite"), config())?;
    let manifest = store.pack_file(input.path(), carrier_context(), MAX_CHUNK_BYTES)?;
    let binding = CellBep52StorageBindingV2::from_pinned_store(
        &manifest,
        decode(&args["aux"][0])?,
        &carrier_context(),
        &store,
        CellReleaseLimitsV1 {
            max_payload_bytes: LIMIT as u64,
            max_chunks: 1,
            deadline,
        },
    )?;
    fs::write("meta/manifest", manifest.encode())?;
    fs::write("meta/mapping", binding.mapping_bytes())?;
    let checked = side_binding(&args["aux"])?;
    assert!(binding == checked);
    Ok(
        json!({"decision":"available","visited":touched,"observed_differences":differences,
 "bounded_bytes":raw.len(),"cache":cache(&store)?,"metadata":[manifest.encode().len(),binding.mapping_bytes().len()],
 "digest":hex::encode(manifest.payload_sha256()),"ns":start.elapsed().as_nanos()}),
    )
}
fn serve_side(args: &Value) -> R<Value> {
    let deadline = Instant::now() + Duration::from_secs(60);
    let b = side_binding(&args["aux"])?;
    let store = CellStoreV1::open_read_only(Path::new("seeds/side.sqlite"))?;
    let mut server = CellBep52StorageSourceSessionV1::new(
        &b,
        CellBep52PeerSessionV1::new([192; 32], endpoints(deadline))?,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 2,
            max_reserved_read_bytes: 16 << 20,
            max_reserved_chunk_hash_bytes: 32 << 20,
            max_cpu_time: Duration::from_secs(1),
        },
    )?;
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    println!("{}", listener.local_addr()?.port());
    io::stdout().flush()?;
    let stream = accept(&listener, deadline)?;
    let start = Instant::now();
    server.serve_connection(&store, stream, [191; 20])?;
    Ok(
        json!({"wire":wire(server.usage()),"work":work(server.source_usage()),"ns":start.elapsed().as_nanos()}),
    )
}
fn reconstruct(kind: &str, args: &Value, path: &Path) -> R<Value> {
    let begin = Instant::now();
    let until = begin + Duration::from_secs(60);
    let [(p, pp, _), (q, qp, _)] = versions(kind, args)?;
    let parent = pp
        .content()
        .pin_for_owner(&context(&p), decode(&args["parent"]["tcv2"])?)?;
    let child = qp
        .content()
        .pin_for_owner(&context(&q), decode(&args["pins"]["tcv2"])?)?;
    let dest = CellStoreV1::open(path, config())?;
    let before = cache(&dest)?;
    let m = q.binding.manifest();
    child.verify_manifest(m)?;
    let b = side_binding(&args["aux"])?;
    let interim = tempfile::tempdir()?;
    let side = CellStoreV1::open(&interim.path().join("side.sqlite"), config())?;
    let mut session = CellBep52PeerSessionV1::new([193; 32], endpoints(until))?;
    let socket = SocketAddr::from((
        [127, 0, 0, 1],
        u16::try_from(args["port"].as_u64().ok_or("port")?)?,
    ));
    let report = fetch_cell_bep52_storage_parallel_v1(
        &side,
        &b,
        &[socket],
        CLIENT,
        CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(64)?)?,
        &mut session,
    )?;
    let raw = side
        .chunk(b.manifest().chunks()[0].sha256)?
        .ok_or("temporary carrier")?;
    b.verify_storage_chunk(0, &raw)?;
    let split = begin.elapsed().as_nanos();
    let rebuild = Instant::now();
    assert_eq!(&raw[0..4], b"SRU1");
    assert_eq!(&raw[4..68], &pp.commitment());
    assert_eq!(&raw[68..132], &qp.commitment());
    let count = u32::from_be_bytes(raw[132..PREFIX].try_into()?) as usize;
    assert!(count <= ((LIMIT - PREFIX) / 8) && count > 0 && raw.len() == PREFIX + count * 8);
    let mut edits: [Vec<(usize, [u8; 4])>; 4] = Default::default();
    let mut last = None;
    for word in raw[PREFIX..].chunks_exact(8) {
        let index = u32::from_be_bytes(word[..4].try_into()?) as usize;
        assert!(index < (SIZE - 4104) / 4 && last.is_none_or(|x| index > x));
        let offset = 4104 + 4 * index;
        edits[offset / PIECE].push((offset % PIECE, word[4..].try_into()?));
        last = Some(index);
    }
    let mut replaced = Vec::new();
    for (j, group) in edits.iter().enumerate() {
        bound(until)?;
        if group.is_empty() {
            continue;
        }
        let mut piece = seed_piece(&dest, &p, &parent, j)?;
        for (offset, word) in group {
            piece[*offset..*offset + 4].copy_from_slice(word);
        }
        q.binding.verify_storage_chunk(j as u32, &piece)?;
        child.verify_chunk(m.id(), j, &piece)?;
        dest.put_chunk(&m.chunks()[j], &piece)?;
        replaced.push(j);
    }
    let rebuild_ns = rebuild.elapsed().as_nanos();
    let after = cache(&dest)?;
    bound(until)?;
    Ok(
        json!({"initial":before,"after":after,"side":cache(&side)?,"replaced":replaced,
 "wire":wire(session.usage()),"receipt":receipt(&report),"through_carrier_ns":split,
 "reconstruction_ns":rebuild_ns,"ns":begin.elapsed().as_nanos()}),
    )
}
fn present(kind: &str, args: &Value, path: &Path) -> R<Value> {
    let start = Instant::now();
    let [(p, pp, _), (_, _, _)] = versions(kind, args)?;
    let mut available = false;
    if path.is_file() {
        let view = CellStoreV1::open_read_only(path)?;
        let content = pp
            .content()
            .pin_for_owner(&context(&p), decode(&args["parent"]["tcv2"])?)?;
        if let Some(m) = view.manifest(p.binding.manifest_id())? {
            content.verify_manifest(&m)?;
            available = true;
        }
    }
    Ok(json!({"parent_manifest":available,"ns":start.elapsed().as_nanos()}))
}
fn main() -> R<()> {
    let argv = std::env::args().collect::<Vec<_>>();
    let kind = &argv[2];
    assert!(["parent", "packed", "spread", "dense"].contains(&kind.as_str()));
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
        "pack" => pack(kind, &args)?,
        "present" => present(kind, &args, path)?,
        "offer" => serve_side(&args)?,
        "rebuild" => reconstruct(kind, &args, path)?,
        _ => return Err("unknown operation".into()),
    };
    println!("{}", result);
    Ok(())
}
