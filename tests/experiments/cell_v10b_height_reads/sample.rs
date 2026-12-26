// Fresh height-indexed samples of the existing complete-plan consumer.
fn main() -> R<()> {
    let a = std::env::args().nth(1).unwrap();
    let mut n = chain("six")?;
    let mut j = open_budget(&n)?;
    let mut s = Session::new()?;
    let mut out = json!({"start":state(&mut n,&j,&s)?});
    let mut blocks = vec![];
    let mut reads = vec![];
    let mut micros = vec![];
    if a == "direct" {
        assert!(Path::new("seeds").is_dir());
        for h in 1..=20 {
            blocks.push(s.advance(&mut n, h)?);
        }
        out["tasks"] = json!(s.tasks);
        let src = store("scratch/seed.sqlite")?;
        s.f.seed(&src)?;
        out["original"] = s.prepare(&mut n, &mut j, 7, &src, false)?;
    } else {
        assert!(!Path::new("seeds").exists());
        let before = height(&mut n, &s.tasks[0])?;
        let mut p = Platform::open(7, s.dl)?;
        let target = inspect(&mut p, s.dl)?;
        assert_eq!(target[2][0], "verified");
        if a == "slot" {
            assert_eq!(before, 22);
            let c = &p.file.plan().chunks()[0].slots()[0];
            let stored = p.providers[0].read(c.binding(), c.operation(), s.dl, &mut || Ok(()))?;
            assert_eq!(stored.operation(), c.operation());
            assert_eq!(stored.provider_store(), p.providers[0].store_id());
            let payload = stored.shard().encode();
            assert_eq!(payload.len(), 96);
            out["requested"] = json!([
                7,
                before,
                hex::encode(p.file.commitment()),
                0,
                0,
                target,
                hex::encode(payload)
            ]);
        } else {
            let until: u64 = a.parse()?;
            let from = if until == 39 { before } else { before + 1 };
            assert!([39, 59, 79, 99].contains(&until));
            assert!((20..100).contains(&from) && from <= until);
            for h in from..=until {
                if h != before {
                    mine(&mut n, vec![], h)?;
                    blocks.push(json!([h, 0, balances(&n)?, hex::encode(n.active()?.0)]));
                }
                let started = Instant::now();
                reads.push(s.serve(&mut n, &mut p, h, false)?);
                micros.push(started.elapsed().as_micros() as u64);
            }
            out["first_slot"] = target;
            out["last_slot"] = inspect(&mut p, s.dl)?;
        }
    }
    s.save()?;
    out["end"] = state(&mut n, &j, &s)?;
    out["blocks"] = json!(blocks);
    out["reads"] = json!(reads);
    out["micros"] = json!(micros);
    println!("{out}");
    Ok(())
}
