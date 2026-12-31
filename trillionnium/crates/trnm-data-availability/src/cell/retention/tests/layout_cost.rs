//! Exact local catalog checks and a retained native cost observation. The
//! fixture measures metadata validation only, without network or model use.

use super::*;
use crate::cell::CellChunkV1;

fn identity(namespace: u8, index: u32) -> CellDigestV1 {
    let mut value = [namespace; 32];
    value[28..].copy_from_slice(&index.to_be_bytes());
    value
}

fn catalog(count: u32) -> (Connection, CellRetentionConfigV1) {
    assert!(count.is_power_of_two() && count <= MAX_RECORDS);
    let connection = Connection::open_in_memory().unwrap();
    connection
        .execute_batch(&format!("{META_SQL};{OBLIGATIONS_SQL};{REPAIRS_SQL};BEGIN"))
        .unwrap();
    let config = CellRetentionConfigV1 {
        store_id: [71; 32],
        capacity_bytes: u64::from(count) * ALIGNMENT,
        maximum_obligations: count,
    };
    connection
        .execute(
            "INSERT INTO metadata VALUES (1,?1,?2,?3)",
            params![config.store_id.as_slice(), config.capacity_bytes, count],
        )
        .unwrap();
    for position in 0..count {
        let index = count - position - 1;
        let size = u64::from(index % 3 + 1);
        let digest: CellDigestV1 = Sha256::digest(vec![17; size as usize]).into();
        let manifest = CellManifestV1::new(
            CellContextV1 {
                family: "retention-layout-native-v1".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: [5; 32],
            },
            size,
            digest,
            16_384,
            vec![CellChunkV1 {
                size: size as u32,
                sha256: digest,
            }],
        )
        .unwrap();
        let row = Row {
            contract: CellRetentionContractV1 {
                operation: identity(1, index),
                funding_operation: identity(2, index),
                manifest,
                retain_from_height: 0,
                retain_until_height: 10,
                maximum_repair_bytes: size * 2,
                successor: None,
            },
            offset: u64::from(position) * ALIGNMENT,
            reserved: ALIGNMENT,
            status: if index.is_multiple_of(3) { 2 } else { 1 },
            initial_bytes: size,
            repair_bytes: size,
        };
        connection
            .execute(
                "INSERT INTO obligations VALUES (?1,?2,?3,0,10,?4,NULL,NULL,?5,?6,?7,?8,?9,?10)",
                params![
                    row.contract.operation.as_slice(),
                    row.contract.funding_operation.as_slice(),
                    row.contract.manifest.encode(),
                    row.contract.maximum_repair_bytes,
                    row.offset,
                    row.reserved,
                    row.status,
                    row.initial_bytes,
                    row.repair_bytes,
                    row_checksum(&row)
                ],
            )
            .unwrap();
    }
    for index in 0..count {
        // The distinct repair order differs from both operation and extent
        // order. 37 is coprime to each power-of-two fixture size.
        let original = (index * 37) % count;
        let operation = identity(3, index);
        let obligation = identity(1, original);
        let amount = u64::from(original % 3 + 1);
        connection
            .execute(
                "INSERT INTO repairs VALUES (?1,?2,?3,1,?4)",
                params![
                    operation.as_slice(),
                    obligation.as_slice(),
                    amount,
                    repair_checksum(operation, obligation, amount, true)
                ],
            )
            .unwrap();
    }
    connection.execute_batch("COMMIT").unwrap();
    (connection, config)
}

#[test]
fn retention_layout_repair_join_preserves_extent_order_and_retired_history() {
    let (connection, config) = catalog(32);
    let rows =
        CellRetentionStoreV1::audit_layout_from(&connection, &config, &mut || Ok(())).unwrap();
    assert_eq!(rows.len(), 32);
    for (position, row) in rows.iter().enumerate() {
        assert_eq!(row.offset, position as u64 * ALIGNMENT);
        assert_eq!(row.contract.operation, identity(1, 31 - position as u32));
        assert_eq!(row.repair_bytes, row.contract.manifest.size());
    }
    assert!(rows.iter().any(|row| row.status == 2));
    let mut calls = 0;
    let cancelled = CellRetentionStoreV1::audit_layout_from(&connection, &config, &mut || {
        calls += 1;
        if calls == 40 {
            Err(CellErrorV1::Invalid("layout owner cancelled"))
        } else {
            Ok(())
        }
    });
    assert!(matches!(
        cancelled,
        Err(CellErrorV1::Invalid("layout owner cancelled"))
    ));
    assert_eq!(calls, 40);
}

#[test]
fn retention_layout_repair_join_retains_orphan_amount_and_conservation_rejection() {
    for mutation in ["orphan", "amount", "conservation"] {
        let (connection, config) = catalog(32);
        if mutation == "conservation" {
            let mut row = CellRetentionStoreV1::row_from(&connection, &config, identity(1, 0))
                .unwrap()
                .unwrap();
            row.repair_bytes = 0;
            connection
                .execute(
                    "UPDATE obligations SET repair_bytes=0,checksum=?2 WHERE operation=?1",
                    params![row.contract.operation.as_slice(), row_checksum(&row)],
                )
                .unwrap();
        } else {
            let operation = identity(3, 0);
            let obligation = identity(1, if mutation == "orphan" { 99 } else { 0 });
            let amount = if mutation == "amount" { 2 } else { 1 };
            connection
                .execute(
                    "UPDATE repairs SET obligation=?2,amount=?3,checksum=?4 WHERE operation=?1",
                    params![
                        operation.as_slice(),
                        obligation.as_slice(),
                        amount,
                        repair_checksum(operation, obligation, amount, true)
                    ],
                )
                .unwrap();
        }
        let result = CellRetentionStoreV1::audit_layout_from(&connection, &config, &mut || Ok(()));
        let expected = match mutation {
            "orphan" => "retention orphaned repair",
            "amount" => "retention repair amount",
            _ => "retention repair conservation",
        };
        assert!(matches!(result, Err(CellErrorV1::Invalid(reason)) if reason == expected));
    }
}

#[test]
fn retention_layout_repair_join_bounds_actual_rows_after_count_checkpoint() {
    let (connection, config) = catalog(32);
    let mut extra = CellRetentionStoreV1::row_from(&connection, &config, identity(1, 0))
        .unwrap()
        .unwrap();
    extra.contract.operation = identity(1, 99);
    extra.contract.funding_operation = identity(2, 99);
    extra.status = 2;
    extra.repair_bytes = 0;
    let mut calls = 0;
    let result = CellRetentionStoreV1::audit_layout_from(&connection, &config, &mut || {
        calls += 1;
        if calls == 2 {
            connection.execute(
                "INSERT INTO obligations SELECT ?1,?2,manifest,retain_from,retain_until,repair_limit,successor_store,successor_operation,position,reserved,2,initial_bytes,0,?3 FROM obligations WHERE operation=?4",
                params![extra.contract.operation.as_slice(), extra.contract.funding_operation.as_slice(), row_checksum(&extra), identity(1, 0).as_slice()],
            ).unwrap();
        }
        Ok(())
    });
    assert!(matches!(
        result,
        Err(CellErrorV1::Invalid("retention record capacity"))
    ));
    let stored: u64 = connection
        .query_row("SELECT count(*) FROM obligations", [], |row| row.get(0))
        .unwrap();
    assert_eq!(stored, 33); // This read-only audit cannot erase an external write.
}

#[test]
#[ignore = "native metadata cost observation; run explicitly with --ignored --nocapture"]
fn retention_layout_repair_join_native_cost_observation() {
    for count in [64, 256, 1024, 4096] {
        let (connection, config) = catalog(count);
        let mut observations = Vec::new();
        for _ in 0..7 {
            let mut checkpoints = 0;
            let start = Instant::now();
            let rows = CellRetentionStoreV1::audit_layout_from(&connection, &config, &mut || {
                checkpoints += 1;
                Ok(())
            })
            .unwrap();
            let elapsed = start.elapsed().as_nanos();
            assert_eq!(rows.len(), count as usize);
            assert_eq!(checkpoints, 3 * count + 4);
            observations.push(elapsed);
        }
        println!(
            "{}",
            serde_json::json!({"schema":"retention-layout-cost-observation-v1","obligations":count,"repairs":count,"wall_ns":observations,"checkpoints_per_audit":3*count+4,"scope":"in-memory SQLite metadata validation; no payload, WAN, activation or independent operator qualification"})
        );
    }
}
