//! Concurrent applications on three disjoint sources and four receiving databases.
include!("fixture.rs");
use std::sync::{Barrier, Mutex, OnceLock};

const MIB: u64 = 1 << 20;
const SOURCES: [&str; 3] = ["a.sqlite", "b.sqlite", "small.sqlite"];
const CLIENTS: [&str; 4] = ["r0.sqlite", "r1.sqlite", "r2.sqlite", "r3.sqlite"];

struct Public {
    layout: Layout,
    snap: CellReleaseSnapshotV1,
    plan: CellBep52ReleasePlanV2,
    metadata: Vec<u8>,
    content: [u8; 64],
    tensor: Vec<u8>,
    parent: Vec<u8>,
    maps: Vec<Vec<u8>>,
    roster: Vec<u8>,
    statement: Vec<u8>,
    model: CellLoaderContextV1,
    env: CellLoaderContextV1,
}
impl Public {
    fn publish(change: u8, store: &CellStoreV1, parent: &CellModelReleaseRootV1) -> Self {
        let layout = Layout {
            piece: MIB as u32,
            split: true,
            change,
        };
        let deadline = Instant::now() + Duration::from_secs(30);
        let s = layout.publish(store, Some(parent));
        let v = s.version();
        let model = owner(v.model().closure());
        let env = owner(v.environment());
        let expected = CellVersionLoaderContextV1 {
            commitment: v.commitment(),
            model: &model,
            environment: &env,
        };
        let bindings = v
            .manifests()
            .iter()
            .map(|m| {
                CellBep52StorageBindingV2::from_pinned_store(
                    m,
                    m.id(),
                    m.context(),
                    store,
                    CellReleaseLimitsV1 {
                        max_payload_bytes: m.size(),
                        max_chunks: m.chunks().len() as u64,
                        deadline,
                    },
                )
                .unwrap()
            })
            .collect();
        let plan = CellBep52ReleasePlanV2::new(v.clone(), &expected, bindings).unwrap();
        let origin = CellVersionContentV2::capture_cached(
            v,
            store,
            &expected,
            &mut scan(plan.payload_bytes(), plan.chunks(), deadline),
        )
        .unwrap();
        let signed = origin.commitment();
        let (roster, statement) = issue(signed);
        let maps = plan.bindings().iter().map(|b| b.mapping_bytes()).collect();
        assert!(Instant::now() < deadline);
        Self {
            layout,
            metadata: origin.encode(),
            content: signed,
            tensor: s.tensors().encode(),
            parent: parent.encode(),
            maps,
            snap: s,
            plan,
            roster,
            statement,
            model,
            env,
        }
    }
    fn receipts(&self) -> Value {
        let v = self.snap.version();
        json!({"root":hex::encode(v.model().id()),"content":hex::encode(self.content),
          "documents":[hex::encode(Sha256::digest(&self.roster)),hex::encode(Sha256::digest(&self.statement))],
          "sizes":[self.plan.payload_bytes(),self.plan.chunks(),v.encode().len(),self.metadata.len(),
          self.tensor.len(),self.snap.encode().len(),self.maps.iter().map(Vec::len).sum::<usize>(),
          self.roster.len(),self.statement.len(),self.parent.len()]})
    }
    fn origin(&self, index: usize) -> usize {
        if self.plan.bindings()[index].manifest().size() > MIB {
            self.layout.change as usize - 1
        } else {
            2
        }
    }
    fn context(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: self.snap.version().commitment(),
            model: &self.model,
            environment: &self.env,
        }
    }
    fn limits(&self, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
        CellBep52ReleaseLimitsV2 {
            deadline,
            request_timeout: Duration::from_secs(5),
            max_connections: 4,
            max_received_bytes: 18 << 20,
            max_sent_bytes: 18 << 20,
            max_messages: 2200,
            max_readback_bytes: self.plan.payload_bytes(),
            max_readback_chunks: self.plan.chunks(),
            max_readback_attempts: 1,
        }
    }
}

fn now(epoch: Instant) -> u64 {
    epoch.elapsed().as_nanos() as u64
}
fn usage(store: &CellStoreV1) -> Value {
    let u = store.cache_usage().unwrap();
    json!([u.logical_bytes, u.chunk_rows, u.manifest_rows])
}
fn space() -> u64 {
    fs::read_dir(".")
        .unwrap()
        .map(|e| e.unwrap().metadata().unwrap().len())
        .sum()
}

// Prefix of full MiB pieces, presence of final 16-byte piece, presence of small files.
type Retained = (usize, bool, bool);
fn keep(arm: &str, slot: usize, flip: bool) -> Retained {
    let idx = slot ^ if flip { 3 } else { 0 };
    let full = if idx % 2 == 0 { 0 } else { 16 };
    match arm {
        "cold" => (0, false, false),
        "even" => (8, true, false),
        "paired" => (full, true, false),
        "grouped" => (if idx < 2 { 0 } else { 16 }, true, false),
        "tail" => (full, full == 0, false),
        "warm" => (16, true, true),
        _ => unreachable!(),
    }
}
fn owned(keep: Retained, large: bool, j: usize) -> bool {
    if !large {
        keep.2
    } else if j == 16 {
        keep.1
    } else {
        j < keep.0
    }
}

fn distribute(public: &[Public; 2], raw: &CellStoreV1) -> Vec<Value> {
    let mut audits = vec![];
    for (id, key) in SOURCES.iter().enumerate() {
        let seed = db(key);
        for p in public {
            for (j, binding) in p.plan.bindings().iter().enumerate() {
                if p.origin(j) != id {
                    continue;
                }
                let m = binding.manifest();
                if seed.manifest(m.id()).unwrap().is_some() {
                    continue;
                }
                seed.put_manifest(m.id(), &m.encode()).unwrap();
                for chunk in m.chunks() {
                    if seed.chunk(chunk.sha256).unwrap().is_none() {
                        seed.put_chunk(chunk, &raw.chunk(chunk.sha256).unwrap().unwrap())
                            .unwrap();
                    }
                }
            }
        }
        // Confirm disjoint payload ownership for all files in either version.
        for p in public {
            for (j, binding) in p.plan.bindings().iter().enumerate() {
                let m = binding.manifest();
                assert_eq!(seed.manifest(m.id()).unwrap().is_some(), p.origin(j) == id);
                for (k, chunk) in m.chunks().iter().enumerate() {
                    // Both Base files share their last, 16-byte piece.
                    let has = p.origin(j) == id || (id < 2 && p.origin(j) < 2 && k == 16);
                    assert_eq!(seed.chunk(chunk.sha256).unwrap().is_some(), has);
                }
            }
        }
        audits.push(usage(&seed));
    }
    audits
}

fn prefill(slot: usize, p: &Public, raw: &CellStoreV1, ret: Retained) -> (Vec<bool>, Value) {
    let store = db(CLIENTS[slot]);
    let mut missing = vec![];
    let mut bytes = 0;
    for binding in p.plan.bindings() {
        let m = binding.manifest();
        let mut need = false;
        for (k, chunk) in m.chunks().iter().enumerate() {
            if owned(ret, m.size() > MIB, k) {
                let data = raw.chunk(chunk.sha256).unwrap().unwrap();
                bytes += data.len();
                store.put_chunk(chunk, &data).unwrap();
            } else {
                need = true
            }
        }
        missing.push(need);
    }
    (missing, json!([ret, bytes, usage(&store)]))
}

struct Shared {
    start: Barrier,
    clock: OnceLock<Instant>,
    serial: bool,
    lock: [Mutex<()>; 3],
}
impl Shared {
    fn launch(&self) -> Instant {
        self.start.wait();
        *self.clock.get_or_init(Instant::now)
    }
}

fn seed(
    p: &Public,
    j: usize,
    shared: &Shared,
    listener: TcpListener,
    deadline: Instant,
) -> ([u64; 5], Value) {
    let epoch = *shared.clock.get().unwrap();
    let id = p.origin(j);
    let socket = accept(listener, deadline);
    let arrived = now(epoch);
    let _permit = shared.serial.then(|| shared.lock[id].lock().unwrap());
    let admitted = now(epoch);
    let source = match CellStoreV1::open_read_only(Path::new(SOURCES[id])) {
        Ok(db) => db,
        Err(CellErrorV1::Sql(error)) => {
            let detail = error.sqlite_error().unwrap().extended_code;
            assert_eq!(detail & 255, 5); // SQLite busy, retain exact extended code
            return (
                [0; 5],
                json!([id, arrived, admitted, null, now(epoch), detail]),
            );
        }
        Err(e) => panic!("{e}"),
    };
    let expected = p.context();
    let pin = p.plan.commitment();
    let mut session = CellBep52ReleaseSessionV2::new(
        [51 + id as u8; 32],
        &p.plan,
        pin,
        &expected,
        p.limits(deadline),
    )
    .unwrap();
    let begin = now(epoch);
    session
        .serve_member(&source, j, pin, &expected, socket, [61 + id as u8; 20])
        .unwrap();
    let end = now(epoch);
    (
        counts(session.usage()),
        json!([id, arrived, admitted, begin, end]),
    )
}

fn receive(p: &Public, slot: usize, shared: &Shared, missing: &[bool]) -> Value {
    let epoch = shared.launch();
    let started = now(epoch);
    let deadline = epoch + Duration::from_secs(30);
    let target = db(CLIENTS[slot]);
    let content = CellVersionContentV2::decode(&p.metadata).unwrap();
    let expected = CellReleaseSnapshotLoaderContextV1 {
        snapshot: p.snap.commitment(),
        composition_profile: p.snap.composition_profile(),
        version: p.context(),
    };
    content.pin_for_owner(&expected.version, p.content).unwrap();
    let v = content.version();
    v.model()
        .verify_parent_roots(&[CellModelReleaseRootV1::decode(&p.parent).unwrap()])
        .unwrap();
    let snap = CellReleaseSnapshotV1::new(
        v.clone(),
        CellTensorModelManifestV1::decode(&p.tensor).unwrap(),
        p.snap.composition_file(),
        p.snap.composition_profile(),
    )
    .unwrap();
    snap.verify_for_loader(&expected).unwrap();
    assert_eq!(snap.encode(), p.snap.encode());
    let mappings = v
        .manifests()
        .iter()
        .zip(&p.maps)
        .zip(p.plan.bindings())
        .map(|((m, wire), original)| {
            CellBep52StorageBindingV2::from_pinned_mapping(
                m,
                m.id(),
                m.context(),
                original.mapping_id(),
                wire,
            )
            .unwrap()
        })
        .collect();
    let plan = CellBep52ReleasePlanV2::new(v.clone(), &expected.version, mappings).unwrap();
    assert_eq!(plan, p.plan);
    let pin = p.plan.commitment();
    let mut reader = CellBep52ReleaseSessionV2::new(
        [11 + slot as u8; 32],
        &plan,
        pin,
        &expected.version,
        p.limits(deadline),
    )
    .unwrap();
    let ready = now(epoch);
    let mut rows = vec![];
    for (j, (m, need)) in plan.bindings().iter().zip(missing).enumerate() {
        let mark = now(epoch);
        let before = counts(reader.usage());
        let (r, (sv, trace)) = thread::scope(|scope| {
            let mut endpoints = vec![];
            let server = if *need {
                let listener = TcpListener::bind("127.0.0.1:0").unwrap();
                endpoints.push(listener.local_addr().unwrap());
                Some(scope.spawn(move || seed(p, j, shared, listener, deadline)))
            } else {
                None
            };
            let r = reader.fetch_member(
                &target,
                j,
                pin,
                &expected.version,
                &endpoints,
                [81 + slot as u8; 20],
            );
            (
                r,
                server
                    .map(|t| t.join().unwrap())
                    .unwrap_or(([0; 5], Value::Null)),
            )
        });
        if let Err(CellErrorV1::Invalid("BEP52 storage pinned chunks unavailable")) = &r {
            assert!(trace.as_array().unwrap().len() == 6 && sv == [0; 5]);
            let u = reader.usage();
            assert_eq!(u.refused_connections, 1);
            assert_eq!(u.completed_fetches, j as u64);
            assert_eq!(reader.readback_usage().attempts, 0);
            return json!({"slot":slot,"change":p.layout.change,"cache":usage(&target),
                "rows":rows,"failed":[j,mark,trace,u.refused_connections],"clock":[started,ready,now(epoch)],
                "client":[u.connection_attempts,u.received_bytes,u.sent_bytes,u.received_messages,u.sent_messages]});
        }
        let r = r.unwrap();
        let after = counts(reader.usage());
        let delta: [u64; 5] = std::array::from_fn(|i| after[i] - before[i]);
        assert_eq!(delta, [sv[0], sv[2], sv[1], sv[4], sv[3] - sv[0]]);
        assert_eq!(r.manifest_id, m.manifest_id());
        assert_eq!(r.mapping_id, m.mapping_id());
        assert_eq!(r.info_hash, m.info_hash());
        assert_eq!(r.supplying_peers.len(), usize::from(*need));
        rows.push(json!([
            hex::encode(r.payload_sha256),
            r.cached_chunks,
            r.downloaded_chunks,
            r.downloaded_bytes,
            sv,
            mark,
            trace,
            now(epoch)
        ]));
    }
    assert_eq!(reader.usage().completed_fetches as usize, 4);
    let fetched = now(epoch);
    let check = reader
        .verify_complete(&target, pin, &expected.version)
        .unwrap();
    assert_eq!(check.commitment, expected.version.commitment);
    let read = reader.readback_usage();
    let done = now(epoch);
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
            now: 120,
        },
        loader: p.context(),
        content: p.content,
    };
    let mut credit = scan(plan.payload_bytes(), plan.chunks(), deadline);
    let proof = auth
        .verify_cached_at_with_pins(&content, &store, &cp, &mut credit, &pins)
        .unwrap();
    assert_eq!(proof.content_at(&cp).unwrap().version(), snap.version());
    let u = credit.usage();
    let allowed = now(epoch);
    let logical = p.layout.inspect(&snap, &store, &expected, &plan, deadline);
    let finish = now(epoch);
    assert!(Instant::now() < deadline);
    json!({"slot":slot,"change":p.layout.change,"cache":usage(&store),"logical":logical,
        "clock":[started,ready,fetched,done,allowed,finish],"rows":rows,"client":counts(reader.usage()),
        "complete":[read.attempts,read.completed,read.reserved_bytes,read.reserved_chunks],
        "scan":[u.attempted_scans,u.reserved_payload_bytes,u.reserved_chunks]})
}

fn main() {
    let epoch = Instant::now();
    let args: Vec<_> = std::env::args().skip(1).collect();
    assert_eq!(args.len(), 3);
    let arm = &args[0];
    let mode = &args[1];
    let flip = args[2].parse::<bool>().unwrap();
    assert!(matches!(mode.as_str(), "serial" | "unprimed" | "primed"));
    assert!(fs::read_dir(".").unwrap().next().is_none());
    fs::create_dir("publisher").unwrap();
    let publisher = db("publisher/build.sqlite");
    let parent = Layout {
        piece: MIB as u32,
        split: true,
        change: 0,
    }
    .publish(&publisher, None);
    let public = [1, 2].map(|i| Public::publish(i, &publisher, parent.version().model()));
    let receipt = public.each_ref().map(|p| p.receipts());
    let published = now(epoch);
    let stores = distribute(&public, &publisher);
    let placed = now(epoch);
    let mut staged = vec![];
    let mut tasks = vec![];
    for slot in 0..4 {
        let (needed, row) = prefill(slot, &public[slot / 2], &publisher, keep(arm, slot, flip));
        staged.push(row);
        tasks.push(needed)
    }
    drop(publisher);
    fs::remove_dir_all("publisher").unwrap();
    assert!(fs::read_dir(".").unwrap().all(|e| !e
        .unwrap()
        .file_name()
        .to_str()
        .unwrap()
        .starts_with("publisher")));
    let prefill = now(epoch);
    let guards = if mode == "primed" {
        Some(SOURCES.map(|name| CellStoreV1::open_read_only(Path::new(name)).unwrap()))
    } else {
        None
    };
    let prepared = now(epoch);
    let before = space();
    let shared = Shared {
        start: Barrier::new(4),
        clock: OnceLock::new(),
        serial: mode == "serial",
        lock: std::array::from_fn(|_| Mutex::new(())),
    };
    let clients = thread::scope(|scope| {
        let s = &shared;
        let handles: Vec<_> = tasks
            .iter()
            .enumerate()
            .map(|(k, t)| {
                let p = &public[k / 2];
                scope.spawn(move || receive(p, k, s, t))
            })
            .collect();
        handles
            .into_iter()
            .map(|h| h.join().unwrap())
            .collect::<Vec<_>>()
    });
    drop(guards);
    let stop = now(epoch);
    let launch = shared.clock.get().unwrap().duration_since(epoch).as_nanos() as u64;
    println!(
        "{}",
        json!({"arm":arm,"mode":mode,"flip":flip,"versions":receipt,"stores":stores,"staged":staged,
        "setup":[published,placed,prefill,prepared,launch,stop],"files":[before,space()],"clients":clients})
    );
}
