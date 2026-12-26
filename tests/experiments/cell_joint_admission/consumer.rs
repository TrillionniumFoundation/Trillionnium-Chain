//! Bounded local experiment. Generated code reuses prior public development helpers.
#![allow(dead_code)]
include!("generated.rs");

// One separately budgeted TCQ3 session per half of the signed environment.
// Full-version retrieval and content checks are still mandatory afterwards.
fn environment(req: &Value, r: &Release) -> Value {
    assert_eq!(r.n, 1);
    let t = Instant::now();
    let ports = req["ports"].as_array().unwrap();
    let store = db("receiver");
    let before = cache(&store);
    let version = r.content.version();
    let parts = version.environment().files();
    assert_eq!(parts.len(), 2);
    for f in parts {
        let m = version
            .manifests()
            .iter()
            .find(|m| m.id() == f.manifest)
            .unwrap();
        assert_eq!(f.payload_bytes, 6746);
        store.put_manifest(m.id(), &m.encode()).unwrap();
    }
    let prepared = cache(&store);
    let pre = t.elapsed().as_nanos() as u64;
    let mut reports = vec![];
    for (f, p) in parts.iter().zip(ports) {
        let addr = SocketAddr::from((
            Ipv4Addr::LOCALHOST,
            u16::try_from(p.as_u64().unwrap()).unwrap(),
        ));
        let lim = CellPersistentPeerLimitsV2 {
            peer: CellPeerLimitsV1 {
                request_timeout: Duration::from_secs(3),
                overall_timeout: Duration::from_secs(10),
                max_cell_bytes: 7758,
                parallelism: 2,
                max_connections: 1,
                max_response_bytes: 8192,
            },
            max_requests: 8,
            max_requests_per_connection: 8,
        };
        let started = Instant::now();
        let (man, res) =
            fetch_cell_persistent_rarest_first(&store, f.manifest, &[addr], lim).unwrap();
        let got = res.fetch;
        assert_eq!(man.id(), f.manifest);
        assert_eq!(got.payload_sha256, f.payload_sha256);
        assert_eq!(got.supplying_peers, [addr].into_iter().collect());
        reports.push(
            json!({"port":addr.port(),"ns":started.elapsed().as_nanos() as u64,
            "transport":[got.connection_attempts,res.request_attempts,got.received_response_bytes,
            got.cached_chunks,got.downloaded_chunks,got.downloaded_bytes,got.rejected_responses]}),
        );
    }
    json!({"cache":[before,prepared,cache(&store)],"reports":reports,
           "ns":[pre,t.elapsed().as_nanos() as u64]})
}

// Independent full dot products on all rows. Resolve lower-index ties consistently.
struct Stats {
    n: usize,
    correct: usize,
    strict: usize,
    worst: i64,
    trace: Sha256,
}
impl Stats {
    fn new() -> Self {
        Self {
            n: 0,
            correct: 0,
            strict: 0,
            worst: i64::MAX,
            trace: Sha256::new(),
        }
    }
    fn row(&mut self, m: &IntegerModelV2, y: usize, x: &[i64]) {
        assert_eq!(x.len(), 257);
        assert_eq!(x[256], 8);
        assert!(y < 3 && x.iter().all(|v| (-8..=8).contains(v)));
        let w = m.coefficients();
        let dot = |p: usize| -> i64 {
            x.iter()
                .zip(&w[p * 257..(p + 1) * 257])
                .map(|(a, b)| a * i64::from(*b))
                .sum()
        };
        let route = (0..3)
            .rev()
            .filter(|i| m.active_experts() & (1u8 << i) != 0)
            .max_by_key(|i| dot(3 + i))
            .unwrap();
        assert_eq!(route, 1);
        let scores: [i64; 3] = std::array::from_fn(|j| dot(j) + dot(6 + 3 * route + j));
        let label = (0..3).rev().max_by_key(|i| scores[*i]).unwrap();
        let gap = scores[y] - (0..3).filter(|i| *i != y).map(|i| scores[i]).max().unwrap();
        self.n += 1;
        self.correct += usize::from(y == label);
        self.strict += usize::from(gap > 0);
        self.worst = self.worst.min(gap);
        self.trace.update([label as u8]);
        self.trace.update(gap.to_le_bytes());
    }
    fn finish(self) -> Value {
        json!([
            self.n,
            self.correct,
            self.strict,
            self.worst,
            hex::encode(self.trace.finalize())
        ])
    }
}

fn grades(m: &IntegerModelV2) -> Value {
    let mut h = Stats::new();
    for t in installed_policy().unwrap()["tasks"].as_array().unwrap() {
        let row: Vec<i64> = serde_json::from_value(t["features"].clone()).unwrap();
        h.row(m, t["label"].as_u64().unwrap() as usize, &row);
    }
    let mut g = Stats::new();
    let base: Vec<(usize, Vec<i64>)> =
        serde_json::from_str(include_str!("templates.json")).unwrap();
    assert_eq!(base.len(), 24);
    for (y, raw) in base {
        assert_eq!(raw.len(), 256);
        let mut x: Vec<_> = raw.iter().map(|a| (*a).clamp(-8, 8)).collect();
        x.push(8);
        for (j, v) in raw.iter().enumerate() {
            for delta in [-1, 1] {
                x[j] = (v + delta).clamp(-8, 8);
                g.row(m, y, &x);
            }
            x[j] = (*v).clamp(-8, 8);
        }
    }
    json!([h.finish(), g.finish()])
}

// Public offline qualification only. No owner state, grant or selected use.
fn review(req: &Value) -> Value {
    let pins: Value = serde_json::from_str(include_str!("pins.json")).unwrap();
    let family = bytes(&pins[0]["anchor"]["family"]);
    let mut reviews = json!({});
    for (name, text) in req["models"].as_object().unwrap() {
        let raw = wire(text);
        let m = IntegerModelV2::decode_evolution(&raw, family).unwrap();
        assert_eq!(m.encode(), raw);
        reviews[name] = json!({"digest":hex::encode(Sha256::digest(&raw)),
            "artifact":hex::encode(m.id()),"grade":grades(&m)});
    }
    reviews
}

// Called by the development controller only after current CPV4 verification.
// Local evidence before adoption is distinct from inference with a selection guard.
fn admit_panel(r: &Release, v: &CellVersionManifestV1, store: &CellStoreV1, end: Instant) -> Value {
    let limits = r.limits(end);
    let bound = CellResidencyConfigV1 {
        max_resident_bytes: limits.max_payload_bytes,
        max_resident_closures: 2,
        max_chunk_references: limits.max_chunks as usize,
    };
    let mut pool = CellResidencyV1::new(bound).unwrap();
    pool.prepare_cached(store, v.model().closure(), &r.model, end, &LIVE)
        .unwrap();
    pool.prepare_cached(store, v.environment(), &r.env, end, &LIVE)
        .unwrap();
    let ticket = pool
        .admit_local_version(
            bytes(&r.spec["anchor"]["tx"]),
            v,
            &r.expected(),
            bound,
            end,
            &LIVE,
        )
        .unwrap();
    let panel = ticket
        .with_local(ticket.task_id(), &r.expected(), |view| r.evaluate(view))
        .unwrap();
    assert_eq!(panel["grade"], r.spec["anchor"]["grade"]);
    assert_eq!(panel["correct"], json!([25, 18, 18]));
    for (i, count) in [(0usize, 25), (1, 12288)] {
        let a = &panel["grade"][i];
        assert_eq!(a[0], count);
        assert_eq!(a[2], count);
        assert!(a[3].as_i64().unwrap() > 0);
    }
    assert!(Instant::now() < end);
    panel
}
