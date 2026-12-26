fn content_byte(index: u8, mask: u8) -> u8 {
    assert!(index < 3 && mask < 8);
    17 + index + 40 * ((mask >> index) & 1)
}
fn advance(node: &mut Node, to: u64) {
    while node.active().unwrap().1 < to {
        let tip = node.active().unwrap().0;
        mine(node, tip, vec![]);
    }
    assert_eq!(node.active().unwrap().1, to);
}
fn view(node: &Node, budgets: &NativeBudgetStoreV1, owner: &CellVersionRetentionStoreV3) -> Value {
    let h = node.active().unwrap().1;
    let stats = owner.inventory(h, deadline()).unwrap().usage;
    let mut v = state(node, budgets, owner);
    v["service"] = json!(owner.service_set(h, h + 1, deadline()).is_ok());
    v["expired"] = json!(stats.expired_unretired_versions);
    v["versions"] = json!(stats.historical_versions);
    v["objects"] = json!(stats.historical_objects);
    v["retired_bytes"] = json!(stats.retired_version_occupied_bytes);
    v
}

fn update(
    node: &mut Node,
    budgets: &mut NativeBudgetStoreV1,
    owner: &mut CellVersionRetentionStoreV3,
    first: &NativeCellVersionRetentionRequestV3,
    mask: u8,
) -> Value {
    let stage = tempfile::tempdir().unwrap();
    let (publisher, mut next) = next_material(stage.path(), mask);
    assert_ne!(
        first.contract.version.commitment(),
        next.version.commitment()
    );
    next.operation = [171; 32];
    next.funding_operation = [172; 32];
    next.retain_until_height = 16;
    next.repair_deadline_height = 15;
    let delta = CellStoreV1::open(
        &env::current_dir().unwrap().join("delta.sqlite"),
        cache_config(),
    )
    .unwrap();
    let mut shared = Vec::new();
    let mut rows = Vec::new();
    for (i, o) in next.objects.iter_mut().enumerate() {
        let id = o.manifest.id();
        let old = first
            .members
            .iter()
            .find(|v| v.contract.manifest.id() == id);
        let present = old.is_some();
        rows.push(json!([
            o.manifest.size(),
            hex::encode(id),
            hex::encode(o.manifest.payload_sha256()),
            present
        ]));
        if let Some(prev) = old {
            assert_eq!(o.manifest, prev.contract.manifest);
            *o = prev.contract.clone();
        } else {
            o.operation = [131 + i as u8; 32];
            o.funding_operation = [141 + i as u8; 32];
            let file = match o.manifest.size() {
                200 => "runtime.bin",
                217 => "base.bin",
                234 => "tokenizer.json",
                _ => unreachable!(),
            };
            let m = delta
                .pack_file(
                    &stage.path().join(file),
                    o.manifest.context().clone(),
                    16384,
                )
                .unwrap();
            assert_eq!(m, o.manifest);
        }
        shared.push(old.cloned());
    }
    drop(publisher);
    stage.close().unwrap();
    assert!(!Path::new("source").exists());
    for (o, s) in next.objects.iter().zip(&shared) {
        assert_eq!(delta.verify_complete(&o.manifest).is_ok(), s.is_none());
    }
    let mut position = 0;
    let mut current = funded_version(
        &mut |amount| {
            let prior = shared.get(position).and_then(Option::as_ref);
            position += 1;
            if let Some(old) = prior {
                assert_eq!(amount, old.policy.monetary_cap);
                old.policy.source
            } else {
                fund(node, amount)
            }
        },
        owner,
        next,
    );
    assert_eq!(position, 4);
    current.policy.budget = [173; 32];
    current.claim.budget = [173; 32];
    for (i, (m, member)) in current.members.iter_mut().zip(&shared).enumerate() {
        if let Some(prev) = member {
            *m = prev.clone();
        } else {
            m.policy.budget = [151 + i as u8; 32];
            m.claim.budget = m.policy.budget;
        }
    }
    let new = node
        .retain_native_cell_version(budgets, owner, &delta, current.clone(), deadline())
        .unwrap();
    assert_eq!(new.replay, NativeBudgetReplayV1::New);
    assert_eq!(new.effect, current.claim.subject);
    let member_results: Vec<_> = new
        .members
        .iter()
        .map(|m| format!("{:?}", m.replay))
        .collect();
    let charged = view(node, budgets, owner);
    let empty = CellStoreV1::open(
        &env::current_dir().unwrap().join("empty.sqlite"),
        cache_config(),
    )
    .unwrap();
    let again = node
        .retain_native_cell_version(budgets, owner, &empty, current.clone(), deadline())
        .unwrap();
    assert_eq!(again.replay, NativeBudgetReplayV1::Done);
    assert_eq!(new.target_receipt, again.target_receipt);
    let old = node
        .retain_native_cell_version(budgets, owner, &empty, first.clone(), deadline())
        .unwrap();
    assert_eq!(old.replay, NativeBudgetReplayV1::Done);
    read_complete(owner, &first.contract, 0);
    read_complete(owner, &current.contract, mask);
    assert_eq!(charged, view(node, budgets, owner));
    json!({"members":rows,"status":member_results,"after":charged,
           "old_receipt":hex::encode(old.target_receipt),"new_receipt":hex::encode(again.target_receipt),
           "root":hex::encode(current.claim.subject),"read":1302})
}
fn main() {
    let action = env::args().nth(1).unwrap();
    let mask = env::args().nth(3).unwrap().parse::<u8>().unwrap();
    let root = env::current_dir().unwrap();
    assert!(!root.join("source").exists());
    let mut node = open(&root.join("node"));
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("prefix").unwrap()).unwrap();
    let mut owner =
        CellVersionRetentionStoreV3::open(&root.join("owner"), version_config(), minimum).unwrap();
    let mut budgets =
        NativeBudgetStoreV1::open(&root.join("journal.sqlite"), config(&node)).unwrap();
    let first = request(&owner, minimum);
    let mut result = json!({"before":view(&node,&budgets,&owner)});
    if action == "update" {
        result["details"] = update(&mut node, &mut budgets, &mut owner, &first, mask);
        println!("{result}");
        return;
    }
    assert!(!root.join("delta.sqlite").exists());
    let old = first.contract.operation;
    let new = [171; 32];
    let second = owner.contract(new, deadline()).unwrap();
    let charged = budgets.report().unwrap();
    match action.as_str() {
        "old_expiry" => {
            read_complete(&mut owner, &first.contract, 0);
            read_complete(&mut owner, &second, mask);
            advance(&mut node, 12);
            result["due"] = view(&node, &budgets, &owner);
            node.retire_native_cell_version(&budgets, &mut owner, old, deadline())
                .unwrap();
            read_complete(&mut owner, &second, mask);
            result["read"] = json!(1953);
        }
        "objects_due" => {
            advance(&mut node, 16);
            result["due"] = view(&node, &budgets, &owner);
            let mut retired = Vec::new();
            let mut protected = Vec::new();
            for o in &first.contract.objects {
                let a = node.retire_native_cell_version_member(
                    &budgets,
                    &mut owner,
                    old,
                    o.operation,
                    None,
                    deadline(),
                );
                if second.objects.iter().any(|v| v.operation == o.operation) {
                    let why = a.unwrap_err().to_string();
                    assert!(why.contains("object reachable from protected duty"));
                    protected.push(o.manifest.size());
                } else {
                    assert!(a.unwrap().retired);
                    retired.push(o.manifest.size());
                }
            }
            result["retired"] = json!(retired);
            result["protected"] = json!(protected);
            read_complete(&mut owner, &second, mask);
            result["read"] = json!(651);
        }
        "final" => {
            node.retire_native_cell_version(&budgets, &mut owner, new, deadline())
                .unwrap();
            result["unlinked"] = view(&node, &budgets, &owner);
            for o in &second.objects {
                let a = node
                    .retire_native_cell_version_member(
                        &budgets,
                        &mut owner,
                        new,
                        o.operation,
                        None,
                        deadline(),
                    )
                    .unwrap();
                assert!(a.retired);
            }
        }
        "closed" => {}
        _ => panic!("action"),
    }
    assert_eq!(charged, budgets.report().unwrap());
    result["after"] = view(&node, &budgets, &owner);
    println!("{result}");
}
