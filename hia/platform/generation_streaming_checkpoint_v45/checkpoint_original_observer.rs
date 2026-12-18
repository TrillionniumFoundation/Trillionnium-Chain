//! Actual frozen public checkpoint calls; no copied State, Event or hash policy.
use rusqlite::{params, params_from_iter, types::ValueRef, Connection, TransactionBehavior};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::error::Error;
use std::fs;
use std::io::{self, BufRead};
use std::path::Path;
use std::time::Duration;
use trnm_service_settlement::native_budget::{NativeBudgetErrorV1, NativeBudgetResultV1};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, GenerationRecoveryCheckpointV3, NativeGenerationStoreV2, NAMESPACE,
};

fn hex(raw: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut result = String::with_capacity(raw.len() * 2);
    for &byte in raw {
        result.push(DIGITS[(byte >> 4) as usize] as char);
        result.push(DIGITS[(byte & 15) as usize] as char);
    }
    result
}

fn unhex(value: &str) -> Vec<u8> {
    assert_eq!(value.len() % 2, 0);
    value
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let digit = |c: u8| match c {
                b'0'..=b'9' => c - b'0',
                b'a'..=b'f' => c - b'a' + 10,
                _ => panic!("noncanonical fixture hex"),
            };
            digit(pair[0]) * 16 + digit(pair[1])
        })
        .collect()
}

fn field(row: &Value, name: &str) -> Vec<u8> {
    unhex(row[name].as_str().expect("fixture byte field"))
}

fn payloads(row: &Value, name: &str) -> Vec<Vec<u8>> {
    row[name]
        .as_array()
        .expect("fixture event list")
        .iter()
        .map(|raw| unhex(raw.as_str().expect("fixture event hex")))
        .collect()
}

fn append_raw(path: &Path, events: &[Vec<u8>]) -> NativeBudgetResultV1<usize> {
    if events.is_empty() {
        return Ok(0);
    }
    let mut connection = Connection::open(path)?;
    connection.busy_timeout(Duration::from_secs(5))?;
    let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let (journal, mut count, previous): (Vec<u8>, u64, Vec<u8>) = tx.query_row(
        "SELECT journal,sequence,root FROM native_generation_meta_v2 WHERE singleton=1",
        [],
        |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
    )?;
    assert_eq!(journal.len(), 32);
    let mut root: [u8; 32] = previous.try_into().expect("persisted root length");
    for payload in events {
        count = count.checked_add(1).expect("fixture count overflow");
        let mut hash = Sha256::new();
        hash.update(NAMESPACE.as_bytes());
        hash.update(&journal);
        hash.update(root);
        hash.update(count.to_le_bytes());
        hash.update((payload.len() as u64).to_le_bytes());
        hash.update(payload);
        root = hash.finalize().into();
        assert_eq!(
            tx.execute(
                "INSERT INTO native_generation_events_v2 VALUES(?1,?2,?3)",
                params![count, payload, root.as_slice()]
            )?,
            1
        );
    }
    assert_eq!(
        tx.execute(
            "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2 WHERE singleton=1",
            params![count, root.as_slice()]
        )?,
        1
    );
    tx.commit()?;
    Ok(events.len())
}

fn seed(path: &Path, row: &Value, config: &ConfigurationV2) -> Result<(), Box<dyn Error>> {
    assert!(!path.exists(), "use a fresh original database");
    drop(NativeGenerationStoreV2::open(path, config.clone())?);
    let connection = Connection::open(path)?;
    let journal = field(row, "journal_identity");
    assert_eq!(journal.len(), 32);
    assert_eq!(
        connection.execute(
            "UPDATE native_generation_meta_v2 SET journal=?1 WHERE singleton=1 AND sequence=0",
            [journal]
        )?,
        1
    );
    drop(connection);
    append_raw(path, &payloads(row, "history"))?;
    Ok(())
}

fn sql_value(value: ValueRef<'_>) -> Value {
    match value {
        ValueRef::Null => json!({"null":true}),
        ValueRef::Integer(value) => json!({"integer":value}),
        ValueRef::Real(value) => json!({"real_bits":hex(&value.to_bits().to_le_bytes())}),
        ValueRef::Text(value) => json!({"text":std::str::from_utf8(value).expect("fixture UTF-8")}),
        ValueRef::Blob(value) => json!({"blob":hex(value)}),
    }
}

fn rows(connection: &Connection, sql: &str) -> Result<Vec<Vec<Value>>, rusqlite::Error> {
    let mut statement = connection.prepare(sql)?;
    let count = statement.column_count();
    let result = statement
        .query_map([], |row| {
            (0..count)
                .map(|index| row.get_ref(index).map(sql_value))
                .collect::<Result<Vec<_>, _>>()
        })?
        .collect::<Result<Vec<_>, _>>()?;
    Ok(result)
}

fn image(path: &Path) -> Result<Value, Box<dyn Error>> {
    let connection = Connection::open(path)?;
    Ok(json!({
        "application_id":connection.query_row("PRAGMA application_id", [], |r| r.get::<_,i64>(0))?,
        "user_version":connection.query_row("PRAGMA user_version", [], |r| r.get::<_,i64>(0))?,
        "schema":rows(&connection,"SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name,tbl_name")?,
        "metadata":rows(&connection,"SELECT * FROM native_generation_meta_v2 ORDER BY singleton")?,
        "journal":rows(&connection,"SELECT * FROM native_generation_events_v2 ORDER BY sequence")?
    }))
}

fn mutate(path: &Path, row: &Value) -> Result<(), Box<dyn Error>> {
    let connection = Connection::open(path)?;
    connection.execute_batch("PRAGMA ignore_check_constraints=ON")?;
    for mutation in row["mutations"].as_array().expect("fixture mutations") {
        let values: Vec<rusqlite::types::Value> = mutation["params"]
            .as_array()
            .expect("fixture parameters")
            .iter()
            .map(|value| {
                let object = value.as_object().expect("typed SQLite value");
                assert_eq!(object.len(), 1);
                if let Some(raw) = object.get("blob") {
                    rusqlite::types::Value::Blob(unhex(raw.as_str().expect("blob hex")))
                } else if let Some(raw) = object.get("integer") {
                    rusqlite::types::Value::Integer(raw.as_i64().expect("signed SQLite integer"))
                } else if let Some(raw) = object.get("text") {
                    rusqlite::types::Value::Text(raw.as_str().expect("SQLite text").to_owned())
                } else {
                    assert_eq!(object.get("null"), Some(&Value::Bool(true)));
                    rusqlite::types::Value::Null
                }
            })
            .collect();
        connection.execute(
            mutation["sql"].as_str().expect("fixture SQL"),
            params_from_iter(values),
        )?;
    }
    connection.execute_batch("PRAGMA ignore_check_constraints=OFF")?;
    Ok(())
}

fn point(value: GenerationRecoveryCheckpointV3) -> (Vec<u8>, Value) {
    let mut packet = value.sequence.to_le_bytes().to_vec();
    packet.extend_from_slice(&value.root);
    (
        packet,
        json!({"sequence":value.sequence,"root":hex(&value.root)}),
    )
}

fn observe(path: &Path, row: &Value) -> Result<Value, Box<dyn Error>> {
    let config: ConfigurationV2 = borsh::from_slice(&field(row, "configuration"))?;
    seed(path, row, &config)?;
    let mut store = NativeGenerationStoreV2::open(path, config)?;
    append_raw(path, &payloads(row, "append_before_read"))?;
    mutate(path, row)?;
    let before = image(path)?;
    let fence = field(row, "fence");
    assert_eq!(fence.len(), 80);
    let flag = u64::from_le_bytes(fence[..8].try_into()?);
    let mut fence_result = Value::Null;
    let outcome = match flag {
        0 => store.recovery_checkpoint_v3(),
        1 => {
            let expected = GenerationRecoveryCheckpointV3 {
                sequence: u64::from_le_bytes(fence[8..16].try_into()?),
                root: fence[16..].try_into()?,
            };
            store
                .with_recovery_fence_v3(expected, |original| original.recovery_checkpoint_v3())
                .map(|(value, committed)| {
                    fence_result = point(committed).1;
                    value
                })
        }
        _ => panic!("noncanonical recovery flag"),
    };
    let (status, kind, reason, packet, checkpoint) = match outcome {
        Ok(value) => {
            let (raw, value) = point(value);
            (0, "Success", String::new(), Some(hex(&raw)), value)
        }
        Err(NativeBudgetErrorV1::Invalid(reason)) => {
            (1, "Invalid", reason.to_owned(), None, Value::Null)
        }
        Err(error) => return Err(Box::new(error)),
    };
    drop(store);
    let after = image(path)?;
    assert_eq!(
        before, after,
        "original checkpoint changed persistent database values"
    );
    Ok(
        json!({"name":row["name"],"status":status,"kind":kind,"reason":reason,
        "packet":packet,"checkpoint":checkpoint,"fence_result":fence_result,"callbacks":[],
        "read_only_database_unchanged":true,"database":after}),
    )
}

fn main() -> Result<(), Box<dyn Error>> {
    let output = std::env::args().nth(1).expect("fresh output directory");
    let output = Path::new(&output);
    fs::create_dir(output)?;
    for (index, line) in io::stdin().lock().lines().enumerate() {
        let row: Value = serde_json::from_str(&line?)?;
        let result = observe(&output.join(format!("case-{index}.sqlite")), &row)?;
        println!("{result}");
    }
    Ok(())
}
