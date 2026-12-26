// Original funding must confirm before the first storage effect.
// Spare tasks may mature while original funding is being confirmed.
type Item = (Hash, Hash, Hash);
fn sample(node: &Node, entries: &[Item]) -> Value {
    let q: Vec<_> = entries.iter().map(|(_, t, b)| (*t, *b)).collect();
    observe(node, &q)
}
fn ready(seen: &Value, n: usize) -> bool {
    let items = seen["items"].as_array().unwrap();
    items.len() >= n && items[..n].iter().all(|v| v[4] == true)
}
fn block(node: &mut Node, entries: &mut Vec<Item>, size: usize) {
    let first = node.next_nonce(public(0)).unwrap();
    let mut packets = Vec::new();
    let mut ids = Vec::new();
    for j in 0..size {
        let amount = if entries.len() + j == 3 { 400 } else { 200 };
        let (source, bytes) = task_packet(node, first + j as u64, amount);
        let NativeFundingSourceV1::Task(id) = source else {
            panic!("task")
        };
        assert_eq!(bytes.len(), 239);
        ids.push((id, hash(b"tx-id", &[&bytes])));
        packets.push(bytes);
    }
    let parent = node.active().unwrap().0;
    let id = mine(node, parent, packets);
    assert_eq!(node.next_nonce(public(0)).unwrap(), first + size as u64);
    entries.extend(ids.into_iter().map(|(s, t)| (s, t, id)));
}
fn record(entries: &[Item]) -> Value {
    fs::write("funds.json", serde_json::to_vec(entries).unwrap()).unwrap();
    json!(entries
        .iter()
        .map(|(s, t, b)| [hex::encode(s), hex::encode(t), hex::encode(b)])
        .collect::<Vec<_>>())
}
fn prepare_all(node: &mut Node, width: usize, spare: usize) {
    let root = env::current_dir().unwrap();
    let dir = root.join("source");
    fs::create_dir(&dir).unwrap();
    let (cache, contract) = version_material(&dir);
    let owner = CellVersionRetentionStoreV3::create(&root.join("owner"), version_config()).unwrap();
    let mut entries = Vec::new();
    let mut seen = Vec::new();
    loop {
        assert!(node.active().unwrap().1 < 10);
        let size = width.min(4 + spare - entries.len());
        block(node, &mut entries, size);
        let now = sample(node, &entries);
        let ok = ready(&now, 4);
        seen.push(now);
        if ok {
            break;
        }
    }
    assert_eq!(entries.len(), 4 + spare);
    let ids: Vec<_> = entries[..4].iter().map(|f| f.0).collect();
    let mut k = 0;
    let req = funded_version(
        &mut |amount| {
            assert_eq!(amount, [200, 200, 200, 400][k]);
            k += 1;
            NativeFundingSourceV1::Task(ids[k - 1])
        },
        &owner,
        contract,
    );
    assert_eq!(k, 4);
    fs::write("tasks.json", serde_json::to_vec(&ids).unwrap()).unwrap();
    fs::write("prefix", req.expected_catalog.encode()).unwrap();
    fs::write("plan", req.contract.version.encode()).unwrap();
    fs::write(
        "contract",
        owner.contract_commitment(&req.contract).unwrap(),
    )
    .unwrap();
    for obj in &req.contract.objects {
        cache.verify_complete(&obj.manifest).unwrap();
    }
    println!(
        "{}",
        json!({"observations":seen,"transactions":record(&entries),"commitment":hex::encode(req.claim.subject)})
    );
}
fn main() {
    let mode = env::args().nth(1).unwrap();
    let w = env::args().nth(3).unwrap().parse::<usize>().unwrap();
    let p = env::args().nth(4).unwrap().parse::<usize>().unwrap();
    assert!((1..=4).contains(&w) && p <= 3 && terms() == (14, 16));
    let root = env::current_dir().unwrap();
    let mut node = open(&root.join("node"));
    if mode == "prepare" {
        return prepare_all(&mut node, w, p);
    }
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("prefix").unwrap()).unwrap();
    let mut owner =
        CellVersionRetentionStoreV3::open(&root.join("owner"), version_config(), minimum).unwrap();
    let mut budgets =
        NativeBudgetStoreV1::open(&root.join("journal.sqlite"), config(&node)).unwrap();
    let req = request(&owner, minimum);
    let mut entries: Vec<Item> = serde_json::from_slice(&fs::read("funds.json").unwrap()).unwrap();
    let first = sample(&node, &entries);
    assert!(ready(&first, 4));
    if mode == "offline" {
        assert!(!root.join("source").exists());
        let cache = CellStoreV1::open(&root.join("empty.sqlite"), cache_config()).unwrap();
        let data = outcome(&mut node, &mut budgets, &mut owner, &cache, &req);
        println!("{}", json!({"read":data,"observation":first}));
        return;
    }
    assert_eq!(mode, "recover");
    assert_eq!(entries.len(), 4 + p);
    let initial = state(&node, &budgets, &owner);
    let cache = CellStoreV1::open_read_only(&root.join("source/version-cache.sqlite")).unwrap();
    let mut missing = Vec::new();
    for (i, o) in req.contract.objects.iter().enumerate() {
        match owner.reconcile_member(req.contract.operation, o.operation, deadline()) {
            Ok(t) => assert!(t.acknowledged && !t.retired),
            Err(CellErrorV1::Invalid("chunk digest")) => {
                cache.verify_complete(&o.manifest).unwrap();
                missing.push(i);
            }
            Err(e) => panic!("unexpected member {e}"),
        }
    }
    let need = 4 + missing.len();
    let add = need.saturating_sub(entries.len());
    let room = 8u64.saturating_sub(node.active().unwrap().1) as usize;
    let admit = add <= room * w;
    let mut history = vec![first];
    let mut copied = Vec::new();
    if admit {
        while !ready(history.last().unwrap(), need) {
            assert!(node.active().unwrap().1 < 14);
            let size = w.min(need.saturating_sub(entries.len()));
            block(&mut node, &mut entries, size);
            history.push(sample(&node, &entries));
        }
        for (j, &i) in missing.iter().enumerate() {
            let task = NativeFundingSourceV1::Task(entries[4 + j].0);
            let plan = contract_for(&owner, &req, i, task);
            let r = node
                .repair_native_cell_version_member(
                    &mut budgets,
                    &mut owner,
                    &cache,
                    plan,
                    deadline(),
                )
                .unwrap();
            assert_eq!(r.replay, NativeBudgetReplayV1::New);
            assert!(r.target.acknowledged && !r.target.retired);
            copied.push(req.contract.objects[i].manifest.size());
        }
    }
    let read = outcome(&mut node, &mut budgets, &mut owner, &cache, &req);
    println!(
        "{}",
        json!({"initial":initial,"transactions":record(&entries),"observations":history,
            "admit":admit,"repair":copied,"dispatch":read})
    );
}
