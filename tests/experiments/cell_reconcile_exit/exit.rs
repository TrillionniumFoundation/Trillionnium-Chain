// The launcher appends this observer to the neighboring seven-phase fixture.
// Keep the original creator and data checks. Only the driver name changes.
fn main() {
    use std::io::Write;
    let args: Vec<_> = env::args().collect();
    if args.len() == 2 {
        return clean_main();
    }
    assert_eq!(args.len(), 4);
    let seed: u8 = args[2].parse().unwrap();
    assert!(matches!(seed, 1 | 2));
    let cut: usize = args[3].parse().unwrap();
    let cfg = config(3);
    let a = make_contract(None, 1);
    let target = make_contract(None, seed);
    let pin = Path::new("last-anchor");
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read(pin).unwrap()).unwrap();
    assert_eq!(minimum.generation(), u64::from(seed) * 2 - 1);
    assert!(!Path::new("publisher-a").exists() && !Path::new("publisher-b").exists());
    let mut s =
        CellVersionRetentionStoreV3::open(&env::current_dir().unwrap().join("owner"), cfg, minimum)
            .unwrap();
    let before = s.inventory(20, deadline()).unwrap();
    let expected = minimum.generation() + 1;
    let active_before = before.anchor.generation() == expected;
    assert!(active_before || before.anchor == minimum);
    let prior = before.usage.clone();
    let n = u32::from(seed);
    assert_eq!(prior.protected_versions, n);
    assert_eq!(prior.active_versions, n - 1 + u32::from(active_before));
    assert_eq!(prior.pending_versions, u32::from(!active_before));
    assert_eq!(prior.occupied_bytes, (u64::from(seed) + 1) * 4096);
    assert_eq!(
        prior.initial_copy_bytes_committed,
        u64::from(seed) * 4080 + 128
    );
    assert_eq!(prior.repair_bytes_committed, 0);
    assert_eq!(prior.historical_versions, n);
    assert_eq!(prior.historical_objects, n + 1);
    let mut ticks = 0usize;
    if args[1] == "attempt" {
        assert!(!active_before);
        let r = s
            .reconcile_version(target.operation, deadline(), &mut || {
                ticks += 1;
                if ticks == cut {
                    println!("{}", json!({"cut":cut,"version":seed}));
                    std::io::stdout().flush().unwrap();
                    // Exit at the cooperative boundary. Rust stack destructors
                    // do not run. Never exit the process hosting another test.
                    std::process::exit(91);
                }
                Ok(())
            })
            .unwrap();
        assert_eq!(cut, 0);
        assert!(r.acknowledged);
        assert_eq!(r.anchor.generation(), expected);
        println!("{}", json!({"ticks":ticks,"version":seed}));
        return;
    }
    assert_eq!(args[1], "recover");
    let first = s
        .reconcile_version(target.operation, deadline(), &mut || Ok(()))
        .unwrap();
    assert!(first.acknowledged);
    assert_eq!(first.anchor.generation(), expected);
    let second = s
        .reconcile_version(target.operation, deadline(), &mut || Ok(()))
        .unwrap();
    assert_eq!(first, second);
    let after = s.inventory(20, deadline()).unwrap();
    assert_eq!(after.anchor, first.anchor);
    assert_eq!(after.usage.active_versions, n);
    assert_eq!(after.usage.protected_versions, n);
    assert_eq!(after.usage.pending_versions, 0);
    assert_eq!(after.usage.occupied_bytes, prior.occupied_bytes);
    assert_eq!(
        after.usage.initial_copy_bytes_committed,
        prior.initial_copy_bytes_committed
    );
    assert_eq!(after.usage.repair_bytes_committed, 0);
    assert_eq!(after.usage.historical_versions, n);
    assert_eq!(after.usage.historical_objects, n + 1);
    assert_eq!(after.usage.promised_unallocated_bytes, 0);
    if seed == 2 {
        read(&mut s, &a, 1, Path::new("after-a.sqlite"));
    }
    read(&mut s, &target, seed, Path::new("after-target.sqlite"));
    println!(
        "{}",
        json!({"version":seed,"cut":cut,"before":before.anchor.generation(),
        "after":after.anchor.generation(),"copies":after.usage.initial_copy_bytes_committed,
        "occupied":after.usage.occupied_bytes,"repairs":after.usage.repair_bytes_committed,
        "verified_versions":seed,"same_ack_on_retry":first==second})
    );
}
