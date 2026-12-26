fn usage(pool: &CellResidencyV1) -> Value {
    let u = pool.usage();
    json!([
        u.unique_payload_bytes,
        u.unique_chunks,
        u.chunk_references,
        u.resident_closures
    ])
}
fn load(
    pool: &mut CellResidencyV1,
    r: &Release,
    store: &CellStoreV1,
    end: Instant,
) -> CellResultV1<()> {
    pool.prepare_cached(
        store,
        r.snapshot.version().model().closure(),
        &r.model,
        end,
        &LIVE,
    )?;
    pool.prepare_cached(
        store,
        r.snapshot.version().environment(),
        &r.env,
        end,
        &LIVE,
    )
}
fn select(pool: &mut CellResidencyV1, r: &Release, end: Instant) -> CellLocalReleaseSelectionV1 {
    let prev = pool.local_selection();
    let ticket = pool
        .select_local_release_snapshot(
            prev,
            [48; 32],
            &r.snapshot,
            &r.expected(),
            TASK_LIMIT,
            end,
            &LIVE,
        )
        .unwrap();
    assert_eq!(ticket.snapshot(), r.snapshot_pin);
    assert_eq!(ticket.version(), r.version_pin);
    assert_eq!(ticket.environment_closure(), r.env.closure_id);
    assert_eq!(ticket.model_closure(), r.model.closure_id);
    ticket
}

// Only the experiment implements the task routing, two-layer math and local policy.
// M09 owns actual tensor parsing, reads, immutable version pairing and local selection.
fn config(file: &CellResidentFileV1) -> Value {
    let data: Vec<_> = file.chunks().flatten().copied().collect();
    serde_json::from_slice(&data).unwrap()
}
struct Linear<'a> {
    first: CellResidentTensorV1<'a>,
    old: CellResidentTensorV1<'a>,
    new: CellResidentTensorV1<'a>,
    divisor: f32,
}
impl<'a> Linear<'a> {
    fn load(view: &'a CellResidentReleaseSnapshotViewV1<'_, '_>, r: &Release) -> Self {
        let version = view.version();
        assert_eq!(version.commitment(), r.version_pin);
        assert_eq!(version.model_root(), r.snapshot.version().model().id());
        assert_eq!(version.model().closure_id(), r.model.closure_id);
        assert_eq!(version.environment().closure_id(), r.env.closure_id);
        let rules = config(view.composition());
        let env = config(&version.environment().files()[0]);
        assert_eq!(env["generation"], r.n);
        assert_eq!(env["dtype"], "F32");
        assert_eq!(rules["profile"], "dense-relu-v1");
        let get = |role: &str| {
            let index = u16::try_from(rules[role].as_u64().unwrap()).unwrap();
            let t = view.tensors().tensor(index, "weight").unwrap();
            assert_eq!(t.dtype(), CellTensorDTypeV1::F32);
            t
        };
        let x = Self {
            first: get("encoder"),
            old: get("old"),
            new: get("new"),
            divisor: env["divisor"].as_u64().unwrap() as f32,
        };
        assert_eq!(x.first.shape(), [4, 1024]);
        assert_eq!(x.old.shape(), [1, 4]);
        assert_eq!(x.new.shape(), [1, 4]);
        assert_eq!(x.divisor, 1024.);
        x
    }
    fn features(&self, a: i32, b: i32) -> [f32; 4] {
        let mut hidden = [0f32; 4];
        for j in 0..1024 {
            let v = (if j & 1 == 0 { a } else { -a })
                + (if j & 2 == 0 { b } else { -b })
                + (if j & 4 == 0 { 1 } else { -1 })
                + (if j & 8 == 0 { 2 } else { -2 });
            for (k, h) in hidden.iter_mut().enumerate() {
                *h += self.first.read_f32((k * 1024 + j) as u64).unwrap() * v as f32;
            }
        }
        hidden.map(|x| (x / self.divisor).max(0.0))
    }
    fn score(head: CellResidentTensorV1<'_>, hidden: &[f32; 4]) -> f32 {
        hidden
            .iter()
            .enumerate()
            .map(|(k, v)| head.read_f32(k as u64).unwrap() * v)
            .sum()
    }
    fn evaluate(&self) -> Results {
        let mut result = Results::default();
        let mut i = 0;
        for a in [-4, -3, 3, 4] {
            for b in [-4, -3, 3, 4] {
                let h = self.features(a, b);
                let old = Self::score(self.old, &h);
                let new = Self::score(self.new, &h);
                assert!(old.is_finite() && new.is_finite());
                result.hidden[i] = h;
                result.scores[i] = [old, new];
                result.correct[0] += usize::from((old > 0.) == (a > 0));
                result.correct[1] += usize::from((new > 0.) == (b > 0));
                i += 1;
            }
        }
        result
    }
    fn train(&self, rate: f32) -> Value {
        let mut gradient = [0f32; 4];
        let mut rows = Vec::new();
        for a in [-1, 1] {
            for b in [-1, 1] {
                let h = self.features(a, b);
                let score = Self::score(self.new, &h);
                let residual = score - b as f32;
                for i in 0..4 {
                    gradient[i] += residual * h[i] / 4.;
                }
                rows.push(json!([a, b, h, score, residual]));
            }
        }
        let original: [f32; 4] = std::array::from_fn(|i| self.new.read_f32(i as u64).unwrap());
        let update: [f32; 4] = std::array::from_fn(|i| original[i] - rate * gradient[i]);
        assert_ne!(original, update);
        json!({"initial":original,"gradient":gradient,"step":rate,"update":update,"training":rows})
    }
}

#[derive(Default, Debug, PartialEq)]
struct Results {
    hidden: [[f32; 4]; 16],
    scores: [[f32; 2]; 16],
    correct: [usize; 2],
}
impl Results {
    fn json(&self) -> Value {
        json!({"hidden":self.hidden,"scores":self.scores,"correct":self.correct})
    }
}

fn admitted<'a>(
    pool: &'a CellResidencyV1,
    r: &'a Release,
    task: [u8; 32],
    end: Instant,
) -> CellResidentReleaseSnapshotV1<'a> {
    pool.admit_selected_local_release_snapshot(
        pool.release_selection().unwrap(),
        task,
        &r.snapshot,
        &r.expected(),
        TASK_LIMIT,
        end,
        &LIVE,
    )
    .unwrap()
}

fn evaluate(handle: &CellResidentReleaseSnapshotV1<'_>, r: &Release) -> Results {
    handle
        .with_local(handle.task_id(), &r.expected(), |view| {
            Linear::load(&view, r).evaluate()
        })
        .unwrap()
}

fn train(r: &Release, rate: f32) -> Value {
    assert_eq!(r.n, 2);
    assert!([2.0, 0.125].contains(&rate));
    let end = Instant::now() + Duration::from_secs(15);
    let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
    let auth = r.authorize(&store, 121, end);
    let mut pool = CellResidencyV1::new(CONFIG).unwrap();
    load(&mut pool, r, &store, end).unwrap();
    let selected = select(&mut pool, r, end);
    let ready = admitted(&pool, r, [60; 32], end);
    let before = evaluate(&ready, r);
    let step = ready
        .with_local(ready.task_id(), &r.expected(), |view| {
            Linear::load(&view, r).train(rate)
        })
        .unwrap();
    assert_eq!(evaluate(&ready, r), before);
    json!({"authorized":auth,"revision":selected.revision(),"before":before.json(),
        "training":step,"pool":usage(&pool)})
}

fn hot(pool: &CellResidencyV1, r: &Release, end: Instant, expected: &Results) -> Value {
    let handle = admitted(pool, r, [66; 32], end);
    handle
        .with_local(handle.task_id(), &r.expected(), |view| {
            let model = Linear::load(&view, r);
            assert_eq!(model.evaluate(), *expected);
            let start = Instant::now();
            for _ in 0..8 {
                assert_eq!(std::hint::black_box(model.evaluate()), *expected);
            }
            let elapsed = start.elapsed().as_nanos() as u64;
            assert!(Instant::now() < end);
            json!({"batches":8,"inputs":128,"outputs":256,"elapsed_ns":elapsed})
        })
        .unwrap()
}

fn compare(pair: &[Release; 2], store: &CellStoreV1, now: u64, end: Instant) -> Value {
    let [base, candidate] = pair;
    let mut pool = CellResidencyV1::new(CONFIG).unwrap();
    assert!(pool.local_selection().is_none());
    let authorizations = [
        base.authorize(store, now, end),
        candidate.authorize(store, now, end),
    ];
    load(&mut pool, base, store, end).unwrap();
    let prior = select(&mut pool, base, end);
    let single = usage(&pool);
    load(&mut pool, candidate, store, end).unwrap();
    let union = usage(&pool);
    let (before, proposed, held) = {
        let pinned = admitted(&pool, base, [61; 32], end);
        let before = evaluate(&pinned, base);
        let proposed = pool
            .admit_local_release_snapshot(
                [62; 32],
                &candidate.snapshot,
                &candidate.expected(),
                TASK_LIMIT,
                end,
                &LIVE,
            )
            .unwrap();
        let trial = evaluate(&proposed, candidate);
        let held = evaluate(&pinned, base);
        assert_eq!(held, before);
        assert_eq!(pool.release_selection(), Some(prior));
        (before, trial, held)
    };
    let old_fixed = before
        .scores
        .iter()
        .zip(&proposed.scores)
        .all(|(a, b)| a[0] == b[0]);
    let improve = old_fixed && proposed.correct[1] > before.correct[1];
    let (current, other) = if improve {
        select(&mut pool, candidate, end);
        (candidate, base)
    } else {
        (base, candidate)
    };
    let ticket = pool.release_selection().unwrap();
    assert_eq!(ticket.snapshot(), current.snapshot_pin);
    let active = evaluate(&admitted(&pool, current, [63; 32], end), current);
    assert_eq!(&active, if improve { &proposed } else { &before });
    pool.evict(other.model.closure_id).unwrap();
    pool.evict(other.env.closure_id).unwrap();
    let final_usage = usage(&pool);
    let perf = hot(&pool, current, end, &active);
    json!({"authorization":authorizations,"pool":[single,union,final_usage],
        "before":before.json(),"proposed":proposed.json(),"held":held.json(),"selected":active.json(),
        "changed":improve,"generation":current.n,"snapshot":hex::encode(ticket.snapshot()),
        "revision":ticket.revision(),"hot":perf})
}
fn reopen(pair: &[Release; 2]) -> Value {
    let end = Instant::now() + Duration::from_secs(25);
    assert!(!Path::new("receiver").exists() && !Path::new("cold").exists());
    let floor = CellVersionCatalogAnchorV3::decode(&fs::read("owner/floor").unwrap()).unwrap();
    let mut physical = CellVersionRetentionStoreV3::open(
        &std::env::current_dir().unwrap().join("retained"),
        retention_config(),
        floor,
    )
    .unwrap();
    let store = db("restored");
    let empty = cache(&store);
    for (i, release) in pair.iter().enumerate() {
        let duty = contract(release, 100 + i as u64 * 100);
        assert_eq!(physical.contract(duty.operation, end).unwrap(), duty);
        let ack = physical
            .populate_cache(duty.operation, &store, end)
            .unwrap();
        assert!(ack.acknowledged && !ack.retired);
        assert_eq!(ack.version, release.version_pin);
    }
    let evaluation = compare(pair, &store, 126, end);
    json!({"empty":empty,"after":cache(&store),"inventory":inventory(&physical,20,end),
           "evaluation":evaluation})
}
fn main() {
    let input: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let mut releases: Vec<_> = input["owners"]
        .as_array()
        .unwrap()
        .iter()
        .map(Release::from)
        .collect();
    let action = std::env::args().nth(1).unwrap();
    let result = match action.as_str() {
        "issue" => {
            assert_eq!(releases.len(), 1);
            releases[0].issue();
            json!({"issued":releases[0].n})
        }
        "transfer" => transfer(&releases[0], &input["owners"][0], &input),
        "train" => train(&releases[0], input["rate"].as_f64().unwrap() as f32),
        "cold" => {
            let r = releases.remove(0);
            let end = Instant::now() + Duration::from_secs(15);
            let store = CellStoreV1::open_read_only(Path::new("cold/cas.sqlite")).unwrap();
            let auth = r.authorize(&store, 123, end);
            let mut pool = CellResidencyV1::new(CONFIG).unwrap();
            load(&mut pool, &r, &store, end).unwrap();
            select(&mut pool, &r, end);
            let observed = evaluate(&admitted(&pool, &r, [64; 32], end), &r);
            json!({"authorized":auth,"result":observed.json(),"pool":usage(&pool)})
        }
        _ => {
            let pair: [Release; 2] = releases.try_into().ok().unwrap();
            assert_eq!(pair[0].n, 2);
            let parent = pair[0].snapshot.version().model();
            parent.verify_parent_roots(&[]).unwrap();
            pair[1]
                .snapshot
                .version()
                .model()
                .verify_parent_roots(std::slice::from_ref(parent))
                .unwrap();
            match action.as_str() {
                "compare" => {
                    let store =
                        CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
                    compare(&pair, &store, 124, Instant::now() + Duration::from_secs(20))
                }
                "retain" => retain(&pair),
                "reopen" => reopen(&pair),
                _ => panic!("unknown action"),
            }
        }
    };
    println!("{}", result);
}
