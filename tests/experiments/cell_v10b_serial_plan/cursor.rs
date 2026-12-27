// The preview is a closed synthetic copy and never a live owner.
fn batch() -> R<()> {
    let dl = Instant::now() + Duration::from_secs(245);
    let mut n = chain("six")?;
    let j = open_budget(&n)?;
    let file = plan(8, dl)?;
    let mut c = catalog(8, false)?;
    let context = scope(&n, &j, &c, &file)?;
    let jobs = worklist(&c, &file, dl)?;
    let mut plan = vec![];
    for (i, job) in jobs.iter().enumerate() {
        let before = holdings(&c, dl)?;
        let result = perform(&mut n, &j, &mut c, job, dl)?;
        let after = holdings(&c, dl)?;
        assert_ne!(before, after);
        assert_eq!(scope(&n, &j, &c, &file)?, context);
        plan.push(
            json!({"index":i,"scope":context,"operation":job,"before":before,
                      "after":after,"return":result}),
        );
    }
    println!("{}", json!(plan));
    Ok(())
}

// Only the local operator supplies a trusted plan. This step does not
// perform any retirement. Recheck the starting duty list and context.
fn approve() -> R<()> {
    let dl = Instant::now() + Duration::from_secs(245);
    let items: Vec<Value> = serde_json::from_reader(std::io::stdin().lock())?;
    let n = chain("six")?;
    let j = open_budget(&n)?;
    let file = plan(8, dl)?;
    let c = catalog(8, false)?;
    let context = scope(&n, &j, &c, &file)?;
    let jobs = worklist(&c, &file, dl)?;
    assert_eq!(items.len(), jobs.len());
    let mut state = holdings(&c, dl)?;
    for (i, (x, job)) in items.iter().zip(&jobs).enumerate() {
        assert_eq!(x["index"], i);
        assert_eq!(x["operation"], *job);
        assert_eq!(x["scope"], context);
        assert_eq!(x["before"], state);
        assert_ne!(x["after"], state);
        assert_eq!(x["return"][0], job[2]);
        assert_eq!(state[0] != x["after"][0], i < 2);
        for role in ["intent", "matched", "done"] {
            assert!(!Path::new(&format!("{role}-{i}.json")).exists());
        }
        state = x["after"].clone();
    }
    assert_eq!(state[8], 0);
    let bytes = serde_json::to_vec(&items)?;
    durable("approved.json", &bytes, false)?;
    println!(
        "{}",
        json!([jobs.len(), bytes.len(), items[0]["before"], state, context])
    );
    Ok(())
}

// Require a contiguous sequence of completed rows followed by at most
// one partial row. All marker contents must match the sealed plan.
fn cursor() -> R<(Vec<Value>, usize, usize)> {
    let items: Vec<Value> = serde_json::from_slice(&fs::read("approved.json")?)?;
    assert_eq!(items.len(), 9);
    let mut next = 9;
    let mut progress = 0;
    for (i, item) in items.iter().enumerate() {
        assert_eq!(item["index"], i);
        let mut count = 0;
        for (slot, name) in ["intent", "matched", "done"].iter().enumerate() {
            let path = format!("{name}-{i}.json");
            if Path::new(&path).try_exists()? {
                assert_eq!(count, slot);
                assert_eq!(fs::read(&path)?, serde_json::to_vec(item)?);
                count += 1;
            }
        }
        if next < 9 {
            assert_eq!(count, 0);
        }
        if count < 3 && next == 9 {
            next = i;
            progress = count;
        }
    }
    Ok((items, next, progress))
}

// One invocation may publish, execute, reconcile, or confirm. The command
// accepts no operation index. An exact target readback precedes promotion.
fn advance_one() -> R<()> {
    let (items, i, state) = cursor()?;
    if i == 9 {
        return pin_main("confirm", 8);
    }
    let r = &items[i];
    match state {
        0 => {
            let c = catalog(8, false)?;
            assert_eq!(
                holdings(&c, Instant::now() + Duration::from_secs(30))?,
                r["before"]
            );
            drop(c);
            durable(&format!("intent-{i}.json"), &serde_json::to_vec(r)?, false)?;
            pin_main("reconcile", i)
        }
        1 => {
            let prior = fs::read("catalog-8.pin")?;
            let mark = hex::encode(&prior);
            assert!(r["before"][0] == mark || r["after"][0] == mark);
            let known = CellVersionCatalogAnchorV3::decode(&prior)?;
            let c = Catalog::open(Path::new("./catalog-8"), catalog_cfg(8), known)?;
            let held = holdings(&c, Instant::now() + Duration::from_secs(30))?;
            drop(c);
            if held == r["before"] {
                assert_eq!(r["before"][0], mark);
                pin_main("apply", i)
            } else {
                assert_eq!(held, r["after"]);
                pin_main("reconcile", i)
            }
        }
        2 => pin_main("confirm", i),
        _ => Err("cursor".into()),
    }
}

fn entry() -> R<()> {
    let active = Path::new("approved.json").try_exists()?;
    let shadow = Path::new("isolated-preview").try_exists()?;
    let request = std::env::args().nth(1).ok_or("stage")?;
    if shadow {
        assert!(!active);
        return match request.as_str() {
            "batch" => batch(),
            "one" => pin_main(
                "preview",
                std::env::args().nth(2).ok_or("control slot")?.parse()?,
            ),
            _ => Err("preview only".into()),
        };
    }
    assert_eq!(std::env::args().count(), 2);
    match request.as_str() {
        "recover" | "advance-closed" if !active => fixture_main(),
        "approve" if !active => approve(),
        "step" if active => advance_one(),
        "verify" if active => {
            assert_eq!(cursor()?.1, 9);
            fixture_main()
        }
        _ => Err("local workflow".into()),
    }
}

fn counters() -> R<[u64; 4]> {
    let raw = fs::read_to_string("/proc/self/io")?;
    let mut v = [0; 4];
    for (k, key) in ["rchar: ", "wchar: ", "syscr: ", "syscw: "]
        .iter()
        .enumerate()
    {
        v[k] = raw
            .lines()
            .find_map(|l| l.strip_prefix(*key))
            .ok_or("Linux process counters")?
            .trim()
            .parse()?;
    }
    Ok(v)
}
fn main() -> R<()> {
    let b = counters()?;
    entry()?;
    std::io::Write::flush(&mut std::io::stdout())?;
    let a = counters()?;
    let delta: [u64; 4] = std::array::from_fn(|i| a[i] - b[i]);
    eprintln!("{}", json!(delta));
    Ok(())
}
