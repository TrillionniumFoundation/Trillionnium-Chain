        let mut raws = Vec::new();
        let mut ids = Vec::new();
        let mut bytes = 0;
        for group in groups.into_iter().filter(|g| g.status == PoolState::Queued) {
            let size: usize = group.rows.iter().map(|r| r.raw.len()).sum();
            if raws.len() + group.rows.len() > max_records || bytes + size > max_bytes {
                break;
            }
            bytes += size;
            ids.push(group.id);
            raws.extend(group.rows.into_iter().map(|r| r.raw));
        }
