//! One ephemeral publisher, independent serving processes and separate consumers.
#![allow(dead_code)]
include!("application.rs");
use std::io::Write;
use std::time::{SystemTime, UNIX_EPOCH};

fn emit(x: Value) {
    println!("{x}");
    io::stdout().flush().unwrap();
}
fn go() {
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    assert_eq!(line, "go\n")
}
fn wall() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos() as u64
}
fn bytes(v: &Value) -> Vec<u8> {
    hex::decode(v.as_str().unwrap()).unwrap()
}
fn pin<const N: usize>(v: &Value) -> [u8; N] {
    bytes(v).try_into().unwrap()
}

fn publish(prefix: usize) -> Value {
    assert!(matches!(prefix, 0 | 8));
    assert!(fs::read_dir(".").unwrap().next().is_none());
    let start = Instant::now();
    fs::create_dir("publisher").unwrap();
    fs::create_dir("origin").unwrap();
    let db0 = db("publisher/raw.sqlite");
    let profile = Layout {
        piece: MIB as u32,
        split: true,
        change: 0,
    };
    let parent = profile.publish(&db0, None);
    let p = Public::publish(1, &db0, parent.version().model());
    let packet = json!({"metadata":hex::encode(&p.metadata),"content":hex::encode(p.content),
        "tensor":hex::encode(&p.tensor),"parent":hex::encode(&p.parent),
        "position":p.snap.composition_file(),"profile":hex::encode(p.snap.composition_profile()),
        "snapshot":hex::encode(p.snap.commitment()),"plan":hex::encode(p.plan.commitment()),
        "maps":p.maps.iter().map(hex::encode).collect::<Vec<_>>(),
        "map_ids":p.plan.bindings().iter().map(|b|hex::encode(b.mapping_id())).collect::<Vec<_>>(),
        "roster":hex::encode(&p.roster),"statement":hex::encode(&p.statement)});
    let raw = serde_json::to_vec(&packet).unwrap();
    fs::write("owner.json", &raw).unwrap();
    let published = now(start);
    let base = p.plan.bindings()[0].manifest();
    assert_eq!(base.size(), 16 * MIB + 16);
    let source = db("origin/base.sqlite");
    source.put_manifest(base.id(), &base.encode()).unwrap();
    for c in base.chunks() {
        source
            .put_chunk(c, &db0.chunk(c.sha256).unwrap().unwrap())
            .unwrap();
    }
    let store = usage(&source);
    drop(source);
    let seeded = now(start);
    let captures: Vec<_> = (0..4)
        .map(|slot| prefill(slot, &p, &db0, (prefix, false, true)).1)
        .collect();
    drop(db0);
    fs::remove_dir_all("publisher").unwrap();
    json!({"receipt":p.receipts(),"digest":hex::encode(Sha256::digest(&raw)),"packet":raw.len(),
           "initial":captures,"source":store,"ns":[published,seeded,now(start)]})
}

fn load(digest: &str) -> Public {
    let raw = fs::read("owner.json").unwrap();
    assert_eq!(hex::encode(Sha256::digest(&raw)), digest);
    let v: Value = serde_json::from_slice(&raw).unwrap();
    let metadata = bytes(&v["metadata"]);
    let content = CellVersionContentV2::decode(&metadata).unwrap();
    let view = content.version();
    let tensor = bytes(&v["tensor"]);
    let parent = bytes(&v["parent"]);
    view.model()
        .verify_parent_roots(&[CellModelReleaseRootV1::decode(&parent).unwrap()])
        .unwrap();
    let snap = CellReleaseSnapshotV1::new(
        view.clone(),
        CellTensorModelManifestV1::decode(&tensor).unwrap(),
        u16::try_from(v["position"].as_u64().unwrap()).unwrap(),
        pin(&v["profile"]),
    )
    .unwrap();
    assert_eq!(snap.commitment(), pin(&v["snapshot"]));
    let model = owner(view.model().closure());
    let env = owner(view.environment());
    let context = CellVersionLoaderContextV1 {
        commitment: view.commitment(),
        model: &model,
        environment: &env,
    };
    content.pin_for_owner(&context, pin(&v["content"])).unwrap();
    let maps: Vec<_> = v["maps"].as_array().unwrap().iter().map(bytes).collect();
    let bindings = view
        .manifests()
        .iter()
        .enumerate()
        .map(|(j, m)| {
            CellBep52StorageBindingV2::from_pinned_mapping(
                m,
                m.id(),
                m.context(),
                pin(&v["map_ids"][j]),
                &maps[j],
            )
            .unwrap()
        })
        .collect();
    let plan = CellBep52ReleasePlanV2::new(view.clone(), &context, bindings).unwrap();
    assert_eq!(plan.commitment(), pin(&v["plan"]));
    Public {
        layout: Layout {
            piece: MIB as u32,
            split: true,
            change: 1,
        },
        model,
        env,
        metadata,
        tensor,
        parent,
        snap,
        plan,
        maps,
        content: pin(&v["content"]),
        roster: bytes(&v["roster"]),
        statement: bytes(&v["statement"]),
    }
}

fn source() -> Result<CellStoreV1, CellErrorV1> {
    CellStoreV1::open_read_only(Path::new("origin/base.sqlite"))
}

fn serve(p: &Public, slot: usize, mode: &str) -> Value {
    let epoch = Instant::now();
    let deadline = epoch + Duration::from_secs(30);
    let held = if mode == "pool" {
        Some(source().unwrap())
    } else {
        None
    };
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    emit(json!({"port":listener.local_addr().unwrap().port(),"prepared":now(epoch)}));
    let mut session = CellBep52ReleaseSessionV2::new(
        [51 + slot as u8; 32],
        &p.plan,
        p.plan.commitment(),
        &p.context(),
        p.limits(deadline),
    )
    .unwrap();
    let socket = accept(listener, deadline);
    emit(json!({"accepted":true}));
    go();
    let start = wall();
    let obs = Instant::now();
    let store = match held.map_or_else(source, Ok) {
        Ok(db) => db,
        Err(CellErrorV1::Sql(e)) => {
            let n = e.sqlite_error().unwrap().extended_code;
            assert_eq!(n & 255, 5);
            return json!({"busy":n,"clock":[start,null,wall()],"phase_ns":now(obs),"usage":counts(session.usage())});
        }
        Err(e) => panic!("{e}"),
    };
    let begin = wall();
    session
        .serve_member(
            &store,
            0,
            p.plan.commitment(),
            &p.context(),
            socket,
            [101 + slot as u8; 20],
        )
        .unwrap();
    let finish = wall();
    json!({"clock":[start,begin,finish],"phase_ns":now(obs),"usage":counts(session.usage()),"store":usage(&store)})
}

fn client(p: &Public, slot: usize, port: u16, generation: u8, offline: bool) -> Value {
    let target = db(CLIENTS[slot]);
    let before = usage(&target);
    let content = CellVersionContentV2::decode(&p.metadata).unwrap();
    let ctx = CellReleaseSnapshotLoaderContextV1 {
        snapshot: p.snap.commitment(),
        composition_profile: p.snap.composition_profile(),
        version: p.context(),
    };
    p.snap.verify_for_loader(&ctx).unwrap();
    let pin = p.plan.commitment();
    emit(json!({"ready":before}));
    go();
    let start = Instant::now();
    let deadline = start + Duration::from_secs(30);
    let mut reader = CellBep52ReleaseSessionV2::new(
        [11 + slot as u8 + 8 * generation; 32],
        &p.plan,
        pin,
        &ctx.version,
        p.limits(deadline),
    )
    .unwrap();
    let mut rows = vec![];
    for (j, b) in p.plan.bindings().iter().enumerate() {
        let mut endpoints = vec![];
        if !offline && j == 0 {
            endpoints.push(([127, 0, 0, 1], port).into())
        }
        let r = reader.fetch_member(
            &target,
            j,
            pin,
            &ctx.version,
            &endpoints,
            [81 + slot as u8; 20],
        );
        if let Err(CellErrorV1::Invalid("BEP52 storage pinned chunks unavailable")) = &r {
            let u = reader.usage();
            assert_eq!(
                (
                    j,
                    offline,
                    u.refused_connections,
                    u.completed_fetches,
                    reader.readback_usage().attempts
                ),
                (0, false, 1, 0, 0)
            );
            return json!({"status":"unavailable","cache":usage(&target),"ns":[now(start)],
                "usage":[u.connection_attempts,u.received_bytes,u.sent_bytes,u.received_messages,u.sent_messages],
                "refused":u.refused_connections});
        }
        let got = r.unwrap();
        assert_eq!(got.manifest_id, b.manifest_id());
        assert_eq!(got.mapping_id, b.mapping_id());
        assert_eq!(got.info_hash, b.info_hash());
        assert_eq!(got.supplying_peers.len(), endpoints.len());
        rows.push(json!([
            got.cached_chunks,
            got.downloaded_chunks,
            got.downloaded_bytes
        ]));
    }
    assert_eq!(reader.usage().completed_fetches, 4);
    let fetched = now(start);
    let check = reader.verify_complete(&target, pin, &ctx.version).unwrap();
    assert_eq!(check.commitment, ctx.version.commitment);
    let read = reader.readback_usage();
    let complete = now(start);
    drop(target);
    let store = CellStoreV1::open_read_only(Path::new(CLIENTS[slot])).unwrap();
    let pins = CellPqKeyPinsV2::decode(&p.roster).unwrap();
    let auth = CellPqContentAuthorizationV4::decode(&p.statement).unwrap();
    let cp = CellPqContentExpectationV4 {
        authority: CellPqReleaseExpectationV2 {
            network: NETWORK,
            parameters: PARAMS,
            key: pins.pins().next().unwrap(),
            sequence: 1,
            now: 120 + generation as u64,
        },
        loader: p.context(),
        content: p.content,
    };
    let mut credit = scan(p.plan.payload_bytes(), p.plan.chunks(), deadline);
    let proof = auth
        .verify_cached_at_with_pins(&content, &store, &cp, &mut credit, &pins)
        .unwrap();
    assert_eq!(proof.content_at(&cp).unwrap().version(), p.snap.version());
    let u = credit.usage();
    let authorized = now(start);
    let logical = p.layout.inspect(&p.snap, &store, &ctx, &p.plan, deadline);
    assert!(Instant::now() < deadline);
    json!({"status":"complete","cache":usage(&store),"logical":logical,"ns":[fetched,complete,authorized,now(start)],
        "usage":counts(reader.usage()),"rows":rows,
        "complete":[read.attempts,read.completed,read.reserved_bytes,read.reserved_chunks],
        "scan":[u.attempted_scans,u.reserved_payload_bytes,u.reserved_chunks]})
}

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let first = Instant::now();
    if args[0] == "publish" {
        emit(publish(args[1].parse().unwrap()));
        return;
    }
    if args[0] == "hold" {
        let db = source().unwrap();
        emit(usage(&db));
        go();
        emit(usage(&db));
        return;
    }
    let p = load(&args[1]);
    let setup = now(first);
    let slot = args[2].parse::<usize>().unwrap();
    let mut observed = match args[0].as_str() {
        "serve" => serve(&p, slot, &args[3]),
        "read" => client(
            &p,
            slot,
            args[3].parse().unwrap(),
            args[4].parse().unwrap(),
            args[4] == "2",
        ),
        _ => unreachable!(),
    };
    observed["owner_ns"] = json!(setup);
    emit(observed)
}
