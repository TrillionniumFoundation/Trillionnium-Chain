//! Actual SQLite projection equivalence; no work verification or acceptance shortcut.
use super::*;
use rusqlite::types::Value as SqlValue;

const QUERY: &str = "SELECT ?1 AS parent,?2 AS height,?3 AS chainwork,?4 AS state_root,
    ?5 AS prefix,?6 AS trace,?7 AS packet_length,?8 AS parent_height,
    ?9 AS parent_work,?10 AS parent_parent,?11 AS parent_root";
const TABLE_QUERY: &str = "SELECT parent,height,chainwork,state_root,prefix,trace,
    packet_length,parent_height,parent_work,parent_parent,parent_root FROM projection";

// Exact pre-change decoder, retained only in the test arm. Its owned vectors
// and existing fixed_blob helpers remain independent of InlineHeaderBlob.
struct OwnedProjection {
    parent: Option<Vec<u8>>,
    height: u64,
    work: Vec<u8>,
    root: Vec<u8>,
    prefix: Option<Vec<u8>>,
    trace: Option<Vec<u8>>,
    length: Option<usize>,
    parent_height: Option<u64>,
    parent_work: Option<Vec<u8>>,
    parent_parent: Option<Vec<u8>>,
    parent_root: Option<Vec<u8>>,
}
impl OwnedProjection {
    fn read(row: &rusqlite::Row<'_>) -> rusqlite::Result<Self> {
        Ok(Self {
            parent: optional_fixed_blob::<32>(row, 0)?,
            height: row.get(1)?,
            work: fixed_blob::<64>(row, 2)?,
            root: fixed_blob::<32>(row, 3)?,
            prefix: row.get(4)?,
            trace: row.get(5)?,
            length: row.get(6)?,
            parent_height: row.get(7)?,
            parent_work: optional_fixed_blob::<64>(row, 8)?,
            parent_parent: optional_fixed_blob::<32>(row, 9)?,
            parent_root: optional_fixed_blob::<32>(row, 10)?,
        })
    }

    fn fields(self) -> Result<ProjectionFields> {
        Ok(ProjectionFields {
            parent: self.parent.map(bytes32).transpose()?,
            height: self.height,
            work: bytes64(self.work)?,
            root: bytes32(self.root)?,
            prefix: self.prefix,
            trace: self.trace,
            length: self.length,
            parent_height: self.parent_height,
            parent_work: self.parent_work.map(bytes64).transpose()?,
            parent_parent: self.parent_parent.map(bytes32).transpose()?,
            parent_root: self.parent_root.map(bytes32).transpose()?,
        })
    }
}

// This compares decoded projection data, including nullable columns. Native
// header/parent validation still belongs to check_header_projection; it is
// exercised separately by the existing retained-header and ancestry tests.
#[derive(Debug, PartialEq, Eq)]
struct ProjectionFields {
    parent: Option<Hash>,
    height: u64,
    work: [u8; 64],
    root: Hash,
    prefix: Option<Vec<u8>>,
    trace: Option<Vec<u8>>,
    length: Option<usize>,
    parent_height: Option<u64>,
    parent_work: Option<[u8; 64]>,
    parent_parent: Option<Hash>,
    parent_root: Option<Hash>,
}

fn inline_fields(value: HeaderProjection) -> Result<ProjectionFields> {
    Ok(ProjectionFields {
        parent: value
            .parent
            .map(|v| v.into_exact("STORAGE_HASH"))
            .transpose()?,
        height: value.height,
        work: value.work.into_exact("STORAGE_WORK")?,
        root: value.root.into_exact("STORAGE_HASH")?,
        prefix: value.prefix,
        trace: value.trace,
        length: value.length,
        parent_height: value.parent_height,
        parent_work: value
            .parent_work
            .map(|v| v.into_exact("STORAGE_WORK"))
            .transpose()?,
        parent_parent: value
            .parent_parent
            .map(|v| v.into_exact("STORAGE_HASH"))
            .transpose()?,
        parent_root: value
            .parent_root
            .map(|v| v.into_exact("STORAGE_HASH"))
            .transpose()?,
    })
}

fn fixture() -> [SqlValue; 11] {
    [
        SqlValue::Blob(vec![1; 32]),
        SqlValue::Integer(5),
        SqlValue::Blob(vec![2; 64]),
        SqlValue::Blob(vec![3; 32]),
        SqlValue::Blob(vec![4; 318]),
        SqlValue::Blob(vec![5; 32]),
        SqlValue::Integer(49_508),
        SqlValue::Integer(4),
        SqlValue::Blob(vec![6; 64]),
        SqlValue::Blob(vec![7; 32]),
        SqlValue::Blob(vec![8; 32]),
    ]
}

fn read_inline(db: &Connection, fields: &[SqlValue; 11]) -> Result<ProjectionFields> {
    inline_fields(db.query_row(
        QUERY,
        rusqlite::params_from_iter(fields),
        HeaderProjection::read,
    )?)
}

fn read_owned(db: &Connection, fields: &[SqlValue; 11]) -> Result<ProjectionFields> {
    db.query_row(
        QUERY,
        rusqlite::params_from_iter(fields),
        OwnedProjection::read,
    )?
    .fields()
}

fn outcome(
    value: Result<ProjectionFields>,
) -> std::result::Result<ProjectionFields, (String, crate::ErrorKind, bool)> {
    value.map_err(|error| (error.to_string(), error.kind(), error.requires_owner_stop()))
}

#[test]
fn inline_header_projection_preserves_sql_values_types_and_width_errors() {
    let db = Connection::open_in_memory().unwrap();
    assert_eq!(
        read_inline(&db, &fixture()).unwrap(),
        read_owned(&db, &fixture()).unwrap()
    );
    for column in [0, 2, 3, 8, 9, 10] {
        for (case, value) in [
            SqlValue::Null,
            SqlValue::Integer(1),
            SqlValue::Real(1.5),
            SqlValue::Text("wrong-type".into()),
        ]
        .into_iter()
        .chain(
            [0, 1, 31, 32, 33, 63, 64, 65, 4096, 4 * 1024 * 1024]
                .into_iter()
                .map(|length| SqlValue::Blob(vec![9; length])),
        )
        .enumerate()
        {
            let mut fields = fixture();
            fields[column] = value;
            assert_eq!(
                outcome(read_inline(&db, &fields)),
                outcome(read_owned(&db, &fields)),
                "column={column}, case={case}"
            );
        }
    }
}

#[test]
fn inline_header_projection_preserves_conversion_before_shape_error_order() {
    let db = Connection::open_in_memory().unwrap();
    let columns = [0, 2, 3, 8, 9, 10];
    let names = [
        "parent",
        "chainwork",
        "state_root",
        "parent_work",
        "parent_parent",
        "parent_root",
    ];
    for (first_index, &first) in columns.iter().enumerate() {
        for (later_index, &later) in columns.iter().enumerate().skip(first_index + 1) {
            let mut fields = fixture();
            // A later SQL type error must precede an earlier wrong BLOB width.
            fields[first] = SqlValue::Blob(vec![0; 65]);
            fields[later] = SqlValue::Text("later-type-error".into());
            let expected = outcome(read_owned(&db, &fields));
            assert!(expected
                .as_ref()
                .unwrap_err()
                .0
                .contains(names[later_index]));
            assert_eq!(outcome(read_inline(&db, &fields)), expected);

            // With two SQL type errors, the original earlier column still wins.
            fields[first] = SqlValue::Text("earlier-type-error".into());
            let expected = outcome(read_owned(&db, &fields));
            assert!(expected
                .as_ref()
                .unwrap_err()
                .0
                .contains(names[first_index]));
            assert_eq!(outcome(read_inline(&db, &fields)), expected);

            // Only after all SQL conversions succeed may width validation run.
            fields[first] = SqlValue::Blob(vec![0; 65]);
            fields[later] = SqlValue::Blob(vec![0; 65]);
            let expected = outcome(read_owned(&db, &fields));
            let code = if matches!(first, 2 | 8) {
                "STORAGE_WORK"
            } else {
                "STORAGE_HASH"
            };
            assert_eq!(expected.as_ref().unwrap_err().0, code);
            assert_eq!(outcome(read_inline(&db, &fields)), expected);
        }
    }
}

fn table_inline(db: &Connection) -> Result<ProjectionFields> {
    inline_fields(
        db.prepare_cached(TABLE_QUERY)?
            .query_row([], HeaderProjection::read)?,
    )
}

#[test]
fn inline_header_projection_reads_commits_rollback_and_cold_rows() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("projection.sqlite");
    let db = Connection::open(&path).unwrap();
    db.execute_batch(
        "CREATE TABLE projection(parent,height,chainwork,state_root,prefix,trace,
        packet_length,parent_height,parent_work,parent_parent,parent_root)",
    )
    .unwrap();
    db.execute(
        "INSERT INTO projection VALUES(?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11)",
        rusqlite::params_from_iter(fixture()),
    )
    .unwrap();
    let foreign = Connection::open(&path).unwrap();
    let original = table_inline(&db).unwrap();
    for capacity in [0, 1, 16] {
        db.set_prepared_statement_cache_capacity(capacity);
        assert_eq!(table_inline(&db).unwrap(), original);
        foreign
            .execute("UPDATE projection SET chainwork=?", [vec![11_u8; 64]])
            .unwrap();
        assert_eq!(table_inline(&db).unwrap().work, [11; 64]);
        foreign
            .execute("UPDATE projection SET parent=zeroblob(33)", [])
            .unwrap();
        assert_eq!(table_inline(&db).unwrap_err().to_string(), "STORAGE_HASH");
        foreign
            .execute(
                "UPDATE projection SET parent=?,chainwork=?",
                params![vec![1_u8; 32], vec![2_u8; 64]],
            )
            .unwrap();
        assert_eq!(table_inline(&db).unwrap(), original);
        db.execute_batch("SAVEPOINT changed; UPDATE projection SET parent_work='wrong-type'")
            .unwrap();
        assert!(table_inline(&db)
            .unwrap_err()
            .to_string()
            .contains("parent_work"));
        db.execute_batch("ROLLBACK TO changed; RELEASE changed")
            .unwrap();
        assert_eq!(table_inline(&db).unwrap(), original);
    }
    drop(foreign);
    drop(db);
    let reopened = Connection::open(&path).unwrap();
    assert_eq!(table_inline(&reopened).unwrap(), original);
}

#[test]
#[ignore = "explicit SQLite projection ABBA readback; not native admission, confirmation TPS or original Host acceptance"]
fn inline_header_projection_abba_sql_readback() {
    let db = Connection::open_in_memory().unwrap();
    let fields = fixture();
    assert_eq!(
        read_inline(&db, &fields).unwrap(),
        read_owned(&db, &fields).unwrap()
    );
    let calls = 50_000_u64;
    let mut statement = db.prepare(QUERY).unwrap();
    let mut rounds = Vec::new();
    for arm in ["owned", "inline", "inline", "owned"] {
        let started = std::time::Instant::now();
        for _ in 0..calls {
            if arm == "owned" {
                std::hint::black_box(
                    statement
                        .query_row(rusqlite::params_from_iter(&fields), OwnedProjection::read)
                        .unwrap(),
                );
            } else {
                std::hint::black_box(
                    statement
                        .query_row(rusqlite::params_from_iter(&fields), HeaderProjection::read)
                        .unwrap(),
                );
            }
        }
        rounds.push(serde_json::json!({"arm": arm, "calls": calls, "wall_ns": started.elapsed().as_nanos()}));
    }
    assert_eq!(db.total_changes(), 0);
    assert_eq!(
        read_inline(&db, &fields).unwrap(),
        read_owned(&db, &fields).unwrap()
    );
    println!(
        "{}",
        serde_json::json!({
            "schema": "native-header-projection-inline-abba-v1",
            "rounds": rounds,
            "scope": "actual SQLite SELECT and projection copy/drop only; same prepared statement and input, test-only old decoder; no header validation, native state, resource gate or network measurement",
            "database_changes": 0,
            "original_host_acceptance": false,
            "confirmed_transaction_tps": false,
            "independent_wan": false,
            "production_activation": false
        })
    );
}
