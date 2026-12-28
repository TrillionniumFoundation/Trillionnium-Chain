        let queued: Vec<_> = groups
            .iter()
            .filter(|g| g.status == PoolState::Queued)
            .collect();
        ensure(batch.groups.len() <= queued.len(), "POOL_BATCH_BINDING")?;
        let chosen = &queued[..batch.groups.len()];
        ensure(
            chosen.iter().map(|g| g.id).eq(batch.groups.iter().copied()),
            "POOL_BATCH_BINDING",
        )?;
        let raws: Vec<_> = chosen
            .iter()
            .flat_map(|g| g.rows.iter().map(|r| r.raw.clone()))
            .collect();
        ensure(raws == batch.transactions, "POOL_BATCH_BINDING")?;
