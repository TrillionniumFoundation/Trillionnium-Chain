        ensure(
            max_records > 0 && max_records <= 256 && max_bytes > 0 && max_bytes <= 524288,
            "POOL_BATCH_LIMIT",
        )?;
