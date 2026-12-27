// No application roster or operator override. All target states below come
// from the native owner on a separate stopped copy before the live operation.
fn durable(path: &str, raw: &[u8], replace: bool) -> R<()> {
    use std::io::Write;
    if !replace && Path::new(path).exists() {
        assert_eq!(fs::read(path)?, raw);
        return Ok(());
    }
    let scratch = format!("{path}.tmp");
    let mut f = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&scratch)?;
    f.write_all(raw)?;
    f.sync_all()?;
    drop(f);
    fs::rename(&scratch, path)?;
    fs::File::open(".")?.sync_all()?;
    assert_eq!(fs::read(path)?, raw);
    Ok(())
}

fn holdings(c: &Catalog, dl: Instant) -> R<Value> {
    let r = c.inventory(110, dl)?;
    let u = r.usage;
    Ok(json!([
        hex::encode(r.anchor.encode()),
        u.historical_versions,
        u.protected_versions,
        u.pending_versions,
        u.active_versions,
        u.expired_unretired_versions,
        u.metadata_bytes,
        u.historical_objects,
        u.occupied_bytes,
        u.promised_unallocated_bytes,
        u.retired_version_occupied_bytes,
        u.initial_copy_bytes_committed,
        u.repair_bytes_committed
    ]))
}

fn scope(n: &Node, j: &Journal, c: &Catalog, file: &Plan) -> R<Value> {
    let report = j.report()?;
    let point = snapshot(n)?;
    assert_eq!(point[0], 110);
    assert_eq!(report["sequence"], 837);
    assert_eq!(file.plan().catalog_store(), c.store_id());
    Ok(json!([
        hex::encode(n.settings().network()),
        hex::encode(n.settings().parameters()),
        hex::encode(n.settings().genesis()),
        point,
        report["sequence"],
        report["journal_root"],
        hex::encode(c.store_id()),
        hex::encode(file.commitment()),
        hex::encode(file.plan().retained_commitment())
    ]))
}

fn worklist(c: &Catalog, file: &Plan, dl: Instant) -> R<Vec<Value>> {
    let mut roots = vec![];
    let mut members = BTreeMap::new();
    for r in file.plan().roots() {
        let op = r.operation();
        let cc = c.contract(op, dl)?;
        assert_eq!(cc.version.commitment(), r.version());
        assert_eq!(c.contract_commitment(&cc)?, r.contract_commitment());
        assert_eq!((cc.retain_from_height, cc.retain_until_height), (98, 110));
        roots.push(json!([
            "root",
            hex::encode(op),
            hex::encode(op),
            hex::encode(cc.funding_operation),
            hex::encode(r.contract_commitment()),
            hex::encode(r.version())
        ]));
        for item in cc.objects {
            let row = json!([
                "member",
                hex::encode(op),
                hex::encode(item.operation),
                hex::encode(item.funding_operation),
                hex::encode(item.commitment(c.store_id())),
                hex::encode(r.version())
            ]);
            members.entry(item.operation).or_insert(row);
        }
    }
    assert_eq!((roots.len(), members.len()), (2, 7));
    roots.extend(members.into_values());
    Ok(roots)
}

fn perform(n: &mut Node, j: &Journal, c: &mut Catalog, job: &Value, dl: Instant) -> R<Value> {
    let root = decode(&job[1])?;
    let op = decode(&job[2])?;
    if job[0] == "root" {
        let r = n.retire_native_cell_version(j, c, root, dl)?;
        assert_eq!(r.operation, root);
        assert_eq!(job[4], hex::encode(r.contract_commitment));
        assert_eq!(job[5], hex::encode(r.version));
        assert_eq!((r.observed_at.block, r.observed_at.generation), n.active()?);
        assert_eq!(r.observed_at.height, 110);
        return Ok(json!([
            hex::encode(r.operation),
            r.observed_at.height,
            hex::encode(r.observed_at.block),
            r.observed_at.generation
        ]));
    }
    assert_eq!(job[0], "member");
    let r = n.retire_native_cell_version_member(j, c, root, op, None, dl)?;
    assert!(r.retired);
    assert_eq!(r.operation, op);
    assert_eq!(job[3], hex::encode(r.funding_operation));
    Ok(json!([
        hex::encode(op),
        r.reserved_bytes,
        r.initial_copy_bytes_committed,
        r.repair_bytes_committed
    ]))
}

fn pin_main(stage: &str, i: usize) -> R<()> {
    let dl = Instant::now() + Duration::from_secs(245);
    let mut n = chain("six")?;
    let j = open_budget(&n)?;
    let file = plan(8, dl)?;
    let name = "catalog-8.pin";
    let current = fs::read(name)?;
    let saved = hex::encode(&current);
    let intent_path = format!("intent-{i}.json");
    let record_path = format!("done-{i}.json");
    let peek = stage == "preview";
    let intent: Value = if peek {
        Value::Null
    } else {
        serde_json::from_slice(&fs::read(&intent_path)?)?
    };
    let mut c = if stage == "reconcile" {
        // The native open operation checks ancestry from a minimum. Before
        // any action, require exact equality with one of the two prior pins
        // and reopen at that exact value. No other generation is authorized.
        let path = Path::new("./catalog-8");
        assert!(intent["before"][0] == saved || intent["after"][0] == saved);
        let known = CellVersionCatalogAnchorV3::decode(&current)?;
        let v = Catalog::open(path, catalog_cfg(8), known)?;
        let a = v.anchor(dl)?;
        let actual = hex::encode(a.encode());
        assert!(actual == saved || (saved == intent["before"][0] && actual == intent["after"][0]));
        drop(v);
        let target = if actual == saved {
            current.clone()
        } else {
            hex::decode(intent["after"][0].as_str().ok_or("target")?)?
        };
        let exact = CellVersionCatalogAnchorV3::decode(&target)?;
        let x = Catalog::open(path, catalog_cfg(8), exact)?;
        assert_eq!(x.anchor(dl)?, exact);
        x
    } else {
        catalog(8, false)?
    };
    let context = scope(&n, &j, &c, &file)?;
    let jobs = worklist(&c, &file, dl)?;
    let job = jobs.get(i).ok_or("operation")?;
    let before = holdings(&c, dl)?;
    if peek {
        assert_eq!(before[0], saved);
        let result = perform(&mut n, &j, &mut c, job, dl)?;
        let after = holdings(&c, dl)?;
        assert_ne!(before, after);
        assert_eq!(scope(&n, &j, &c, &file)?, context);
        println!(
            "{}",
            json!({"index":i,"scope":context,"operation":job,"before":before,
                  "after":after,"return":result})
        );
        return Ok(());
    }
    assert_eq!(intent["index"], i);
    assert_eq!(intent["operation"], *job);
    assert_eq!(intent["scope"], context);
    if i > 0 {
        let prior: Value = serde_json::from_slice(&fs::read(format!("done-{}.json", i - 1))?)?;
        assert_eq!(prior["index"], i - 1);
        assert_eq!(prior["operation"], jobs[i - 1]);
        assert_eq!(prior["scope"], context);
        assert_eq!(prior["after"], intent["before"]);
    }
    let mut called = false;
    let mut changed = false;
    let status = match stage {
        "apply" => {
            assert_eq!(before, intent["before"]);
            assert_eq!(saved, intent["before"][0]);
            assert_eq!(perform(&mut n, &j, &mut c, job, dl)?, intent["return"]);
            called = true;
            assert_eq!(holdings(&c, dl)?, intent["after"]);
            "owner-completed"
        }
        "reconcile" if before == intent["before"] => {
            assert_eq!(saved, intent["before"][0]);
            "await-owner"
        }
        "reconcile" => {
            assert_eq!(before, intent["after"]);
            // Member changes have no separate CVA3 event. Require the exact
            // named object's native retirement readback, even for equal sizes.
            if job[0] == "member" {
                assert_eq!(perform(&mut n, &j, &mut c, job, dl)?, intent["return"]);
                assert_eq!(holdings(&c, dl)?, before);
                called = true;
            }
            if saved != before[0] {
                assert_eq!(saved, intent["before"][0]);
                assert_eq!(job[0], "root");
                let pin = hex::decode(intent["after"][0].as_str().ok_or("target")?)?;
                drop(c);
                durable(name, &pin, true)?;
                changed = true;
                c = catalog(8, false)?;
            }
            assert_eq!(holdings(&c, dl)?, intent["after"]);
            "matched"
        }
        "confirm" => {
            assert_eq!(saved, intent["after"][0]);
            assert_eq!(before, intent["after"]);
            let receipt: Value = serde_json::from_slice(&fs::read(format!("matched-{i}.json"))?)?;
            assert_eq!(receipt, intent);
            durable(&record_path, &serde_json::to_vec(&intent)?, false)?;
            "checkpointed"
        }
        _ => return Err("stage".into()),
    };
    assert_eq!(scope(&n, &j, &c, &file)?, context);
    if status == "matched" {
        durable(
            &format!("matched-{i}.json"),
            &serde_json::to_vec(&intent)?,
            false,
        )?;
    }
    println!(
        "{}",
        json!([
            status,
            saved,
            hex::encode(fs::read(name)?),
            before,
            holdings(&c, dl)?,
            called,
            changed,
            context[5]
        ])
    );
    Ok(())
}

fn main() -> R<()> {
    let stage = std::env::args().nth(1).ok_or("stage")?;
    match stage.as_str() {
        "recover" | "advance-closed" | "verify" => fixture_main(),
        _ => pin_main(&stage, std::env::args().nth(2).ok_or("slot")?.parse()?),
    }
}
