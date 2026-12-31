use super::*;
use rusqlite::types::Value;

const SPECS: [ReadSpec; 3] = [
    ReadSpec {
        namespace: "pon-native-pft-task-result-history-v1:",
        max_key_bytes: 108,
        max_value_bytes: 98_304,
        max_rows: 129,
        key_error: "PFT_RESULT_KEY",
        value_error: "PFT_RESULT_BYTES",
        capacity_error: "PFT_RESULT_RECORD_LIMIT",
    },
    ReadSpec {
        namespace: "pon-native-pft-task-result-history-v2:",
        max_key_bytes: 108,
        max_value_bytes: 98_304,
        max_rows: 130,
        key_error: "PFT_RESULT_V2_KEY",
        value_error: "PFT_RESULT_V2_BYTES",
        capacity_error: "PFT_RESULT_V2_RECORD_LIMIT",
    },
    ReadSpec {
        namespace: "pon-native-pft-task-target-intent-v1:",
        max_key_bytes: 107,
        max_value_bytes: 4_096,
        max_rows: 129,
        key_error: "PFT_TARGET_INTENT_KEY",
        value_error: "PFT_TARGET_INTENT_BYTES",
        capacity_error: "PFT_TARGET_INTENT_CAPACITY",
    },
];

const DDL: &str = "CREATE TABLE metadata(key TEXT PRIMARY KEY, value BLOB NOT NULL)";

fn database() -> Connection {
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch(DDL).unwrap();
    db
}

fn insert(db: &Connection, key: &str, value: &[u8]) {
    db.execute(
        "INSERT INTO metadata(key,value) VALUES(?1,?2)",
        params![key, value],
    )
    .unwrap();
}

fn fields(row: &rusqlite::Row<'_>) -> rusqlite::Result<CheckedRow> {
    Ok((
        row.get(0)?,
        row.get(1)?,
        row.get(2)?,
        row.get(3)?,
        row.get(4)?,
        row.get(5)?,
    ))
}

fn original_rows(db: &Connection, spec: ReadSpec) -> Vec<CheckedRow> {
    db.prepare("SELECT typeof(key),length(CAST(key AS BLOB)),substr(CAST(key AS BLOB),1,?1),typeof(value),length(value),substr(value,1,?2) FROM metadata WHERE CAST(key AS TEXT) GLOB ?3 ORDER BY key LIMIT ?4")
        .unwrap()
        .query_map(params![spec.max_key_bytes + 1, spec.max_value_bytes + 1, format!("{}*", spec.namespace), spec.max_rows + 1], fields)
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap()
}

fn error(db: &Connection, spec: ReadSpec, expected: &str) {
    let actual = read(db, spec).unwrap_err().to_string();
    assert!(
        actual.contains(expected),
        "expected {expected}, observed {actual}"
    );
}

#[test]
fn all_three_legal_row_shapes_preserve_original_bytes_order_and_boundaries() {
    for spec in SPECS {
        let db = database();
        insert(&db, "aaa:unrelated-before", &[7]);
        insert(&db, "zzz:unrelated-after", &[8]);
        insert(&db, spec.namespace.trim_end_matches(':'), &[9]);
        insert(
            &db,
            &format!("{};outside", spec.namespace.trim_end_matches(':')),
            &[10],
        );
        for suffix in ["z", "a", "middle"] {
            insert(
                &db,
                &format!("{}{suffix}", spec.namespace),
                suffix.as_bytes(),
            );
        }
        let boundary_key = format!(
            "{}{}",
            spec.namespace,
            "x".repeat(spec.max_key_bytes - spec.namespace.len())
        );
        insert(&db, &boundary_key, &vec![0xa5; spec.max_value_bytes]);
        for outside in [b"aaa:blob-before".as_slice(), b"zzz:blob-after".as_slice()] {
            db.execute("INSERT INTO metadata(key,value) VALUES(?1,X'')", [outside])
                .unwrap();
        }
        for key in [Value::Integer(17), Value::Real(2.5), Value::Null] {
            db.execute("INSERT INTO metadata(key,value) VALUES(?1,X'')", [key])
                .unwrap();
        }
        assert_eq!(read(&db, spec).unwrap(), original_rows(&db, spec));
        assert!(db.is_autocommit());
    }
}

#[test]
fn exact_129_130_129_capacity_accepts_boundary_and_rejects_one_more() {
    for spec in SPECS {
        let db = database();
        for i in 0..spec.max_rows {
            insert(&db, &format!("{}item:{i:04}", spec.namespace), &[1]);
        }
        assert_eq!(read(&db, spec).unwrap().len(), spec.max_rows);
        insert(&db, &format!("{}overflow", spec.namespace), &[2]);
        error(&db, spec, spec.capacity_error);
        assert!(db.is_autocommit());
    }
}

#[test]
fn matching_blob_keys_reject_even_with_invalid_nul_or_oversized_suffixes() {
    for spec in SPECS {
        for suffix in [
            Vec::new(),
            b"normal".to_vec(),
            vec![0, b'x'],
            vec![0xff, 0x80],
            vec![b'x'; 65_536],
        ] {
            let db = database();
            let mut key = spec.namespace.as_bytes().to_vec();
            key.extend(suffix);
            db.execute("INSERT INTO metadata(key,value) VALUES(?1,X'00')", [key])
                .unwrap();
            error(&db, spec, spec.key_error);
            assert!(db.is_autocommit());
        }
    }
}

#[test]
fn matching_text_keys_reject_nul_nonascii_bad_utf8_and_byte_overflow() {
    for spec in SPECS {
        for suffix in [
            vec![0, b'x'],
            "é".as_bytes().to_vec(),
            vec![0xff],
            vec![0xc0, 0x80],
            vec![b'x'; 65_536],
        ] {
            let db = database();
            let mut key = spec.namespace.as_bytes().to_vec();
            key.extend(suffix);
            db.execute(
                "INSERT INTO metadata(key,value) VALUES(CAST(?1 AS TEXT),X'00')",
                [key],
            )
            .unwrap();
            error(&db, spec, spec.key_error);
        }
    }
}

#[test]
fn invalid_value_types_and_lengths_are_rejected_before_byte_projection() {
    for spec in SPECS {
        let cases = [
            Value::Integer(7),
            Value::Real(1.25),
            Value::Text("💧".repeat(spec.max_value_bytes + 1)),
            Value::Blob(vec![0x42; spec.max_value_bytes + 1]),
        ];
        for value in cases {
            let db = database();
            let key = format!("{}valid", spec.namespace);
            db.execute(
                "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                params![key, value],
            )
            .unwrap();
            let projection: CheckedRow = db
                .query_row(
                    &format!("SELECT {PROJECTION} FROM metadata WHERE key=?3"),
                    params![spec.max_key_bytes, spec.max_value_bytes, key],
                    fields,
                )
                .unwrap();
            assert!(projection.5.is_empty());
            if projection.3 != "blob" {
                assert_eq!(projection.4, 0);
            }
            error(&db, spec, spec.value_error);
        }
        let db = database();
        let key = format!("{}malformed-value", spec.namespace);
        let mut malformed = vec![0xc0];
        malformed.extend(std::iter::repeat_n(0x80, 262_144));
        malformed.push(b'Z');
        db.execute(
            "INSERT INTO metadata(key,value) VALUES(?1,CAST(?2 AS TEXT))",
            params![key, malformed],
        )
        .unwrap();
        let projection: CheckedRow = db
            .query_row(
                &format!("SELECT {PROJECTION} FROM metadata WHERE key=?3"),
                params![spec.max_key_bytes, spec.max_value_bytes, key],
                fields,
            )
            .unwrap();
        assert_eq!(projection.3, "text");
        assert_eq!(projection.4, 0);
        assert!(projection.5.is_empty());
        error(&db, spec, spec.value_error);
    }
}

fn wal_pair() -> (tempfile::TempDir, Connection, Connection) {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("namespace-snapshot.sqlite");
    let reader = Connection::open(&path).unwrap();
    reader.execute_batch("PRAGMA journal_mode=WAL").unwrap();
    reader.execute_batch(DDL).unwrap();
    let writer = Connection::open(path).unwrap();
    (directory, reader, writer)
}

#[test]
fn helper_owned_snapshot_survives_commit_between_blob_probe_and_text_read() {
    let (_directory, reader, writer) = wal_pair();
    let spec = SPECS[0];
    let key = format!("{}snapshot", spec.namespace);
    insert(&reader, &key, &[1]);
    let rows = read_with_boundary(&reader, spec, || {
        writer.execute("UPDATE metadata SET value=X'02' WHERE key=?1", [&key])?;
        Ok(())
    })
    .unwrap();
    assert_eq!(rows[0].5, vec![1]);
    assert!(reader.is_autocommit());
    assert_eq!(read(&reader, spec).unwrap()[0].5, vec![2]);
}

#[test]
fn existing_deferred_snapshot_is_reused_and_never_committed_by_helper() {
    let (_directory, reader, writer) = wal_pair();
    let spec = SPECS[1];
    let key = format!("{}snapshot", spec.namespace);
    insert(&reader, &key, &[1]);
    let tx = Transaction::new_unchecked(&reader, TransactionBehavior::Deferred).unwrap();
    let rows = read_with_boundary(&reader, spec, || {
        writer.execute("UPDATE metadata SET value=X'02' WHERE key=?1", [&key])?;
        Ok(())
    })
    .unwrap();
    assert_eq!(rows[0].5, vec![1]);
    assert!(!reader.is_autocommit());
    assert_eq!(read(&reader, spec).unwrap()[0].5, vec![1]);
    tx.commit().unwrap();
    assert_eq!(read(&reader, spec).unwrap()[0].5, vec![2]);
}

#[test]
fn existing_immediate_write_and_error_paths_preserve_transaction_ownership() {
    let db = database();
    let spec = SPECS[2];
    let key = format!("{}snapshot", spec.namespace);
    insert(&db, &key, &[1]);
    let tx = Transaction::new_unchecked(&db, TransactionBehavior::Immediate).unwrap();
    db.execute("UPDATE metadata SET value=X'02' WHERE key=?1", [&key])
        .unwrap();
    assert_eq!(read(&db, spec).unwrap()[0].5, vec![2]);
    assert!(!db.is_autocommit());
    db.execute(
        "UPDATE metadata SET value='invalid-text' WHERE key=?1",
        [&key],
    )
    .unwrap();
    error(&db, spec, spec.value_error);
    assert!(!db.is_autocommit());
    tx.rollback().unwrap();
    assert_eq!(read(&db, spec).unwrap()[0].5, vec![1]);
}

#[test]
fn foreign_encoding_keeps_empty_history_and_rejects_matched_encoded_keys() {
    for encoding in ["UTF-16le", "UTF-16be"] {
        for spec in SPECS {
            let db = Connection::open_in_memory().unwrap();
            db.execute_batch(&format!("PRAGMA encoding='{encoding}';{DDL}"))
                .unwrap();
            let actual: String = db
                .query_row("PRAGMA encoding", [], |row| row.get(0))
                .unwrap();
            assert_eq!(actual, encoding);
            insert(&db, "unrelated", &[0]);
            assert!(read(&db, spec).unwrap().is_empty());
            insert(&db, &format!("{}valid-as-text", spec.namespace), &[1]);
            assert!(!original_rows(&db, spec).is_empty());
            error(&db, spec, spec.key_error);
        }
    }
}

#[test]
fn pinned_sqlite_uses_bounded_primary_key_ranges_without_temporary_sort_records() {
    let db = database();
    let spec = SPECS[0];
    let upper = format!("{};", spec.namespace.trim_end_matches(':'));
    let pattern = format!("{}*", spec.namespace);
    let text = text_sql();
    let text_params = params![
        spec.max_key_bytes,
        spec.max_value_bytes,
        spec.namespace,
        upper,
        pattern,
        spec.max_rows + 1
    ];
    let blob_params = params![spec.namespace, upper];
    let version: (String, String) = db
        .query_row("SELECT sqlite_version(),sqlite_source_id()", [], |row| {
            Ok((row.get(0)?, row.get(1)?))
        })
        .unwrap();
    println!("SQLite version={} source_id={}", version.0, version.1);
    for (label, sql, parameters) in [
        ("text", text.as_str(), text_params),
        ("blob", BLOB_PROBE, blob_params),
    ] {
        let plan = db
            .prepare(&format!("EXPLAIN QUERY PLAN {sql}"))
            .unwrap()
            .query_map(parameters, |row| row.get::<_, String>(3))
            .unwrap()
            .collect::<rusqlite::Result<Vec<_>>>()
            .unwrap();
        println!("{label} query_plan={plan:?}");
        let metadata_steps: Vec<_> = plan
            .iter()
            .filter(|line| line.contains("metadata"))
            .collect();
        assert_eq!(metadata_steps.len(), 1);
        assert!(metadata_steps[0].contains("SEARCH"));
        assert!(metadata_steps[0].contains("sqlite_autoindex_metadata_1"));
        assert!(metadata_steps[0].contains("key>?") && metadata_steps[0].contains("key<?"));
        assert!(!plan.iter().any(|line| line.contains("TEMP B-TREE")));
        let opcodes = db
            .prepare(&format!("EXPLAIN {sql}"))
            .unwrap()
            .query_map(parameters, |row| row.get::<_, String>(1))
            .unwrap()
            .collect::<rusqlite::Result<Vec<_>>>()
            .unwrap();
        assert!(!opcodes
            .iter()
            .any(|opcode| matches!(opcode.as_str(), "SorterOpen" | "OpenEphemeral")));
    }
}

#[test]
fn foreign_encoding_probe_does_not_project_values_or_sort_keys() {
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch(&format!("PRAGMA encoding='UTF-16le';{DDL}"))
        .unwrap();
    let pattern = format!("{}*", SPECS[0].namespace);
    let plan = db
        .prepare(&format!("EXPLAIN QUERY PLAN {FOREIGN_ENCODING_PROBE}"))
        .unwrap()
        .query_map([&pattern], |row| row.get::<_, String>(3))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    println!("foreign_encoding query_plan={plan:?}");
    assert!(plan.iter().any(|line| line.contains("SCAN metadata")));
    assert!(!plan.iter().any(|line| line.contains("TEMP B-TREE")));
    let opcodes = db
        .prepare(&format!("EXPLAIN {FOREIGN_ENCODING_PROBE}"))
        .unwrap()
        .query_map([&pattern], |row| row.get::<_, String>(1))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    assert!(!opcodes
        .iter()
        .any(|opcode| matches!(opcode.as_str(), "SorterOpen" | "OpenEphemeral")));
}

#[test]
fn invalid_namespace_configuration_and_row_count_overflow_fail_closed() {
    let db = database();
    for namespace in ["", "missing-colon", "wild*:x:", "nul\0:"] {
        let spec = ReadSpec {
            namespace,
            ..SPECS[0]
        };
        error(&db, spec, "PFT_METADATA_NAMESPACE_CONFIG");
        assert!(db.is_autocommit());
    }
    let spec = ReadSpec {
        max_rows: usize::MAX,
        ..SPECS[0]
    };
    error(&db, spec, "PFT_METADATA_NAMESPACE_CONFIG");
    assert!(db.is_autocommit());
}

fn statement_work(statement: &rusqlite::Statement<'_>) -> [i32; 3] {
    use rusqlite::StatementStatus;
    [
        statement.get_status(StatementStatus::VmStep),
        statement.get_status(StatementStatus::FullscanStep),
        statement.get_status(StatementStatus::Sort),
    ]
}

fn rows_and_work(
    db: &Connection,
    sql: &str,
    parameters: &[&dyn rusqlite::ToSql],
) -> (Vec<CheckedRow>, [i32; 3]) {
    let mut statement = db.prepare(sql).unwrap();
    let rows = statement
        .query_map(parameters, fields)
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    let work = statement_work(&statement);
    (rows, work)
}

#[test]
fn native_row_work_stays_flat_for_fixed_rows_as_unrelated_text_state_grows() {
    // Statement counters are logical SQL work, not wall time, B-tree page I/O,
    // overflow-key bytes, or total helper transaction/PRAGMA overhead.
    for (index, spec) in SPECS.into_iter().enumerate() {
        let mut reference: Option<[[i32; 3]; 4]> = None;
        for unrelated in [0usize, 4_096, 65_536] {
            let db = database();
            let tx = Transaction::new_unchecked(&db, TransactionBehavior::Immediate).unwrap();
            {
                let mut insert_row = db
                    .prepare("INSERT INTO metadata(key,value) VALUES(?1,X'010203')")
                    .unwrap();
                for i in 0..unrelated {
                    let side = if i % 2 == 0 { "aaa" } else { "zzz" };
                    insert_row
                        .execute([format!("{side}:unrelated:{i:08}")])
                        .unwrap();
                }
            }
            for suffix in ["a", "b", "c"] {
                insert(&db, &format!("{}{suffix}", spec.namespace), &[1, 2, 3]);
            }
            tx.commit().unwrap();
            let snapshot = Transaction::new_unchecked(&db, TransactionBehavior::Deferred).unwrap();
            let upper = format!("{};", spec.namespace.trim_end_matches(':'));
            let pattern = format!("{}*", spec.namespace);
            let original_sql = if index == 2 {
                format!("SELECT typeof(key),length(CAST(key AS BLOB)),substr(CAST(key AS BLOB),1,?1),typeof(value),length(value),substr(value,1,?2) FROM metadata WHERE CAST(key AS TEXT) GLOB '{}*' ORDER BY key LIMIT ?3", spec.namespace)
            } else {
                format!("SELECT typeof(key),length(CAST(key AS BLOB)),substr(CAST(key AS BLOB),1,?3),typeof(value),length(value),substr(value,1,?1) FROM metadata WHERE CAST(key AS TEXT) GLOB '{}*' ORDER BY key LIMIT ?2", spec.namespace)
            };
            let (original_rows, original_work) = if index == 2 {
                rows_and_work(
                    &db,
                    &original_sql,
                    params![
                        spec.max_key_bytes + 1,
                        spec.max_value_bytes + 1,
                        spec.max_rows + 1
                    ],
                )
            } else {
                rows_and_work(
                    &db,
                    &original_sql,
                    params![
                        spec.max_value_bytes + 1,
                        spec.max_rows + 1,
                        spec.max_key_bytes + 1
                    ],
                )
            };
            let mut probe = db.prepare(BLOB_PROBE).unwrap();
            let found: bool = probe
                .query_row(params![spec.namespace, upper], |row| row.get(0))
                .unwrap();
            assert!(!found);
            let empty_probe_work = statement_work(&probe);
            drop(probe);
            let (text_rows, text_work) = rows_and_work(
                &db,
                &text_sql(),
                params![
                    spec.max_key_bytes,
                    spec.max_value_bytes,
                    spec.namespace,
                    upper,
                    pattern,
                    spec.max_rows + 1
                ],
            );
            assert_eq!(text_rows.len(), 3);
            assert_eq!(text_rows, original_rows);
            assert_eq!(read(&db, spec).unwrap(), text_rows);
            assert_eq!(empty_probe_work[1..], [0, 0]);
            assert_eq!(text_work[1..], [0, 0]);
            snapshot.commit().unwrap();

            let matching_blob = format!("{}invalid-key-type", spec.namespace).into_bytes();
            db.execute(
                "INSERT INTO metadata(key,value) VALUES(?1,X'00')",
                [matching_blob],
            )
            .unwrap();
            let mut probe = db.prepare(BLOB_PROBE).unwrap();
            let found: bool = probe
                .query_row(params![spec.namespace, upper], |row| row.get(0))
                .unwrap();
            assert!(found);
            let refusal_probe_work = statement_work(&probe);
            drop(probe);
            error(&db, spec, spec.key_error);
            assert_eq!(refusal_probe_work[1..], [0, 0]);
            if let Some([old, empty, text, refusal]) = reference {
                assert!(original_work[0] > old[0]);
                assert!(original_work[1] >= unrelated as i32);
                assert_eq!(empty_probe_work, empty);
                // A following out-of-range key adds one final IdxGE check;
                // at end-of-index, Next jumps directly to EOF instead.
                assert!((text[0]..=text[0] + 1).contains(&text_work[0]));
                assert_eq!(text_work[1..], text[1..]);
                assert_eq!(refusal_probe_work, refusal);
            } else {
                reference = Some([
                    original_work,
                    empty_probe_work,
                    text_work,
                    refusal_probe_work,
                ]);
            }
            println!(
                "C26_ROW_WORK {}",
                serde_json::json!({
                    "namespace": spec.namespace,
                    "unrelated_text_rows": unrelated,
                    "fixed_namespace_text_rows": text_rows.len(),
                    "unrelated_placement": "alternating before and after namespace",
                    "counter_order": ["vm_steps", "fullscan_steps", "sort_operations"],
                    "original_select": original_work,
                    "empty_blob_probe": empty_probe_work,
                    "text_range": text_work,
                    "valid_candidate_sql_vm_steps": empty_probe_work[0] + text_work[0],
                    "invalid_blob_refusal_probe": refusal_probe_work,
                    "production_latency_or_engine_byte_claim": false,
                })
            );
        }
    }
}
