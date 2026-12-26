fn allowance(f: &fixture::Fixture, deadline: Instant) -> CellBep52ReleaseContentLimitsV3 {
    CellBep52ReleaseContentLimitsV3 {
        release: budget(f, deadline),
        max_member_attempts: 4,
        max_member_scan_bytes: 2 * f.plan.payload_bytes(),
        max_member_scan_chunks: 2 * f.plan.chunks(),
    }
}
fn control() -> R<Value> {
    let f = fixture::create(SIZE)?;
    let deadline = Instant::now() + Duration::from_secs(60);
    let expected = context(&f);
    let store = CellStoreV1::open(&f.source_path, config())?;
    let mut input = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: f.plan.payload_bytes(),
            max_chunks: f.plan.chunks(),
            deadline,
        },
        1,
    )?;
    let content =
        CellVersionContentV2::capture_cached(f.plan.version(), &store, &expected, &mut input)?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, f.plan.bindings().to_vec())?;
    let pin = plan.commitment();
    let mut v =
        CellBep52ReleaseContentSessionV3::new(OP, &plan, pin, &expected, allowance(&f, deadline))?;
    let mut results = json!({"pin":hex::encode(pin),"experimental":cfg!(owner_batch)});
    let first = v.fetch_member_parallel(&store, 1, pin, &expected, no_peers()?)?;
    results["first"] = receipt(&first);
    results["prefix"] = scan(&v);
    #[cfg(owner_batch)]
    {
        // The fourth member would overrun the remaining allowance. Reject the set
        // as one request, even though the first members are cached and affordable.
        let everyone = (0..4)
            .map(|index| {
                Ok(CellBep52ReleaseScheduledMemberV1 {
                    index,
                    peers: no_peers()?,
                })
            })
            .collect::<CellResultV1<Vec<_>>>()?;
        let schedule = CellBep52ReleaseMemberScheduleV1::new(4, 5, 8 << 20)?;
        let saved = (v.usage().clone(), v.member_usage(), v.readback_usage());
        let denied = v
            .fetch_members_scheduled(&store, pin, &expected, &everyone, schedule)
            .unwrap_err()
            .to_string();
        let noop = v.fetch_members_scheduled(&store, pin, &expected, &[], schedule)?;
        assert!(noop.members.is_empty());
        assert_eq!(
            saved,
            (v.usage().clone(), v.member_usage(), v.readback_usage())
        );
        results["denied"] = json!(denied);
        results["preserved"] = scan(&v);
        let remaining = [everyone[0], everyone[2], everyone[3]];
        let report = v.fetch_members_scheduled(&store, pin, &expected, &remaining, schedule)?;
        results["remaining"] = json!(report
            .members
            .iter()
            .map(|m| receipt(&m.report))
            .collect::<Vec<_>>());
        results["depleted"] = json!(v
            .fetch_members_scheduled(&store, pin, &expected, &remaining[0..1], schedule)
            .unwrap_err()
            .to_string());
    }
    #[cfg(not(owner_batch))]
    {
        let mut remaining = Vec::new();
        for index in [0, 2, 3] {
            remaining.push(receipt(&v.fetch_member_parallel(
                &store,
                index,
                pin,
                &expected,
                no_peers()?,
            )?));
        }
        results["remaining"] = json!(remaining);
        results["depleted"] = json!(v
            .fetch_member_parallel(&store, 0, pin, &expected, no_peers()?)
            .unwrap_err()
            .to_string());
    }
    let complete = v.verify_complete(&store, pin, &expected)?;
    assert!(complete.verified_content().content() == plan.content());
    results["terminal"] = scan(&v);
    results["wire"] = wire(v.usage());
    let u = v.readback_usage();
    results["readback"] = json!([u.attempts, u.completed, u.reserved_bytes, u.reserved_chunks]);
    let mut cancelled = CellBep52ReleaseContentSessionV3::new(
        [203; 32],
        &plan,
        pin,
        &expected,
        allowance(&f, deadline),
    )?;
    cancelled
        .cancellation_handle()
        .store(true, Ordering::Release);
    #[cfg(owner_batch)]
    let reason = cancelled
        .fetch_members_scheduled(
            &store,
            pin,
            &expected,
            &[CellBep52ReleaseScheduledMemberV1 {
                index: 0,
                peers: no_peers()?,
            }],
            CellBep52ReleaseMemberScheduleV1::new(1, 1, 4 << 20)?,
        )
        .unwrap_err();
    #[cfg(not(owner_batch))]
    let reason = cancelled
        .fetch_member_parallel(&store, 0, pin, &expected, no_peers()?)
        .unwrap_err();
    results["cancelled"] = json!([
        reason.to_string(),
        scan(&cancelled),
        wire(cancelled.usage())
    ]);
    Ok(results)
}
