// External RwLock coordinates a single native pool. The borrowed native readers
// remain live until both byte checks finish. There is no cloned weight buffer.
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
fn read(view: &CellResidentReleaseSnapshotViewV1<'_, '_>, r: &Release) -> Value {
    let version = view.version();
    assert_eq!(version.commitment(), r.version_pin);
    assert_eq!(version.model().closure_id(), r.model.closure_id);
    assert_eq!(version.environment().closure_id(), r.env.closure_id);
    let model = &version.model().files()[0];
    let rules = view.composition();
    let env = &version.environment().files()[0];
    assert_eq!(
        [model.path(), rules.path(), env.path()],
        ["base.safetensors", "rules.json", "runtime.bin"]
    );
    let mut all = Sha256::new();
    for file in [model, rules, env] {
        let mut one = Sha256::new();
        for part in file.chunks() {
            one.update(part);
            all.update(part);
        }
        assert_eq!(<[u8; 32]>::from(one.finalize()), file.payload_sha256());
    }
    let tensor = view.tensors().tensor(0, "weight").unwrap();
    assert_eq!(tensor.shape(), [8192]);
    assert_eq!(tensor.byte_length(), 32768);
    // Read every segment through the real typed loader. Check known scalar positions too.
    let mut raw = Sha256::new();
    for part in tensor.segments() {
        raw.update(part);
    }
    let mark = if r.n == 2 { 2.0f32 } else { -3.0f32 };
    assert_eq!(tensor.read_f32(0).unwrap(), 0.25);
    assert_eq!(tensor.read_f32(4095).unwrap(), 0.25);
    assert_eq!(tensor.read_f32(4096).unwrap(), mark);
    assert_eq!(tensor.read_f32(8191).unwrap(), mark);
    json!([
        r.n,
        hex::encode(all.finalize()),
        hex::encode(raw.finalize()),
        mark
    ])
}
fn selected_read(pool: &CellResidencyV1, r: &Release, end: Instant) -> Value {
    let expected = r.expected();
    let task = [72; 32];
    let t = pool.release_selection().unwrap();
    let reader = pool
        .admit_selected_local_release_snapshot(
            t,
            task,
            &r.snapshot,
            &expected,
            TASK_LIMIT,
            end,
            &LIVE,
        )
        .unwrap();
    reader
        .with_local(task, &expected, |view| read(&view, r))
        .unwrap()
}
fn limited(pair: &[Release; 2], store: &CellStoreV1, end: Instant) -> Vec<Value> {
    let [a, b] = pair;
    let mut cases = vec![];
    for (config, why) in [
        (
            CellResidencyConfigV1 {
                max_resident_bytes: UNION_BYTES - 1,
                ..CONFIG
            },
            "resident byte budget",
        ),
        (
            CellResidencyConfigV1 {
                max_chunk_references: 11,
                ..CONFIG
            },
            "resident reference budget",
        ),
        (
            CellResidencyConfigV1 {
                max_resident_closures: 3,
                ..CONFIG
            },
            "resident closure budget",
        ),
    ] {
        let mut pool = CellResidencyV1::new(config).unwrap();
        load(&mut pool, a, store, end).unwrap();
        let first = select(&mut pool, a, end);
        let initial = usage(&pool);
        pool.prepare_cached(
            store,
            b.snapshot.version().model().closure(),
            &b.model,
            end,
            &LIVE,
        )
        .unwrap();
        let staged = usage(&pool);
        let refusal = reason(pool.prepare_cached(
            store,
            b.snapshot.version().environment(),
            &b.env,
            end,
            &LIVE,
        ));
        assert_eq!(refusal, why);
        assert_eq!(usage(&pool), staged);
        assert_eq!(pool.release_selection(), Some(first));
        let kept = selected_read(&pool, a, end);
        pool.evict(b.model.closure_id).unwrap();
        assert_eq!(usage(&pool), initial);
        cases.push(json!({"reason":refusal,"staged":staged,"retained":kept,"after":usage(&pool)}));
    }
    cases
}
fn wave(pool: &RwLock<CellResidencyV1>, pair: &[Release; 2], mixed: bool, end: Instant) -> Value {
    thread::scope(|scope| {
        let (tx, rx) = mpsc::channel();
        let mut readers = vec![];
        let mut resume = vec![];
        for i in 0..4u8 {
            let send = tx.clone();
            let (go, wait) = mpsc::channel();
            resume.push(go);
            readers.push(scope.spawn(move || {
                let guard = pool.read().unwrap();
                let slot = usize::from(mixed && i >= 2);
                let r = &pair[slot];
                let expected = r.expected();
                let task = [80 + 4 * u8::from(mixed) + i; 32];
                let selected = guard.release_selection().unwrap();
                let current = !mixed || slot == 1;
                let handle = if current {
                    guard.admit_selected_local_release_snapshot(
                        selected,
                        task,
                        &r.snapshot,
                        &expected,
                        TASK_LIMIT,
                        end,
                        &LIVE,
                    )
                } else {
                    guard.admit_local_release_snapshot(
                        task,
                        &r.snapshot,
                        &expected,
                        TASK_LIMIT,
                        end,
                        &LIVE,
                    )
                }
                .unwrap();
                assert_eq!(handle.commitment(), r.snapshot_pin);
                let first = handle
                    .with_local(task, &expected, |view| read(&view, r))
                    .unwrap();
                send.send(i).unwrap();
                wait.recv_timeout(Duration::from_secs(5)).unwrap();
                let second = handle
                    .with_local(task, &expected, |view| read(&view, r))
                    .unwrap();
                assert_eq!(first, second);
                assert_eq!(guard.release_selection(), Some(selected));
                json!({"slot":i,"selected":current,"revision":selected.revision(),
                       "before":first,"after":second})
            }));
        }
        drop(tx);
        let mut ready = vec![];
        for _ in 0..4 {
            ready.push(rx.recv_timeout(Duration::from_secs(5)).unwrap());
        }
        ready.sort();
        assert_eq!(ready, [0, 1, 2, 3]);
        // All four handles are simultaneously live and have already read once.
        let blocked = matches!(pool.try_write(), Err(TryLockError::WouldBlock));
        assert!(blocked);
        for go in resume {
            go.send(()).unwrap();
        }
        let checks: Vec<_> = readers.into_iter().map(|t| t.join().unwrap()).collect();
        json!({"writer_blocked":blocked,"readers":checks})
    })
}
fn reopen(pair: &[Release; 2]) -> Value {
    let end = Instant::now() + Duration::from_secs(25);
    let [a, b] = pair;
    assert!(!Path::new("receiver").exists());
    let floor = CellVersionCatalogAnchorV3::decode(&fs::read("owner/floor").unwrap()).unwrap();
    let mut owner = CellVersionRetentionStoreV3::open(
        &std::env::current_dir().unwrap().join("retained"),
        retention_config(),
        floor,
    )
    .unwrap();
    let store = db("restored");
    let empty = cache(&store);
    let mut restored = vec![];
    for (i, r) in pair.iter().enumerate() {
        let duty = contract(r, 100 + 100 * i as u64);
        assert_eq!(owner.contract(duty.operation, end).unwrap(), duty);
        let result = owner.populate_cache(duty.operation, &store, end).unwrap();
        assert!(result.acknowledged && !result.retired);
        restored.push(r.authorize(&store, 122, end));
    }
    let bounds = limited(pair, &store, end);
    let mut local = CellResidencyV1::new(CONFIG).unwrap();
    assert!(local.local_selection().is_none());
    load(&mut local, a, &store, end).unwrap();
    let first = select(&mut local, a, end);
    let initial = usage(&local);
    load(&mut local, b, &store, end).unwrap();
    let union = usage(&local);
    let pool = RwLock::new(local);
    let old = wave(&pool, pair, false, end);
    let second;
    let stale;
    {
        let mut exclusive = pool.try_write().unwrap();
        assert_eq!(exclusive.release_selection(), Some(first));
        second = select(&mut exclusive, b, end);
        stale = reason(exclusive.admit_selected_local_release_snapshot(
            first,
            [94; 32],
            &a.snapshot,
            &a.expected(),
            TASK_LIMIT,
            end,
            &LIVE,
        ));
        assert_eq!(stale, "resident release selection mismatch");
    }
    let mixed = wave(&pool, pair, true, end);
    let mut local = pool.into_inner().unwrap();
    let mut pinned = vec![];
    for id in [b.model.closure_id, b.env.closure_id] {
        pinned.push(reason(local.evict(id)));
    }
    local.evict(a.model.closure_id).unwrap();
    local.evict(a.env.closure_id).unwrap();
    let remaining = usage(&local);
    let last = selected_read(&local, b, end);
    let old_duty = contract(a, 100);
    let mut gc = vec![inventory(&owner, 100, end)];
    owner.retire_version(old_duty.operation, 100, end).unwrap();
    gc.push(inventory(&owner, 100, end));
    for object in old_duty.objects {
        let result = owner
            .retire_object(object.operation, 100, None, end)
            .unwrap();
        assert!(result.retired);
    }
    gc.push(inventory(&owner, 100, end));
    let still = owner
        .verify_version(contract(b, 200).operation, end)
        .unwrap();
    assert!(still.acknowledged && still.version == b.version_pin);
    let fresh = db("survivor");
    owner.populate_cache(still.operation, &fresh, end).unwrap();
    let survivor = b.authorize(&fresh, 123, end);
    assert!(Instant::now() < end);
    json!({"empty":empty,"restored":cache(&store),"authorized":restored,"limits":bounds,
        "pool":[initial,union,remaining],"revisions":[first.revision(),second.revision()],
        "stale":stale,"pinned":pinned,"old":old,"mixed":mixed,"surviving_read":last,
        "gc":gc,"surviving_cas":cache(&fresh),"surviving_authorization":survivor})
}
