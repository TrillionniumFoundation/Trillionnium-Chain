//! External caller of the frozen original public API; no copied State or Event.
use borsh::BorshDeserialize;
use rusqlite::{params, Connection, TransactionBehavior};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::error::Error;
use std::fs;
use std::io::{self, BufRead};
use std::path::{Path, PathBuf};
use std::time::Duration;
use trnm_service_settlement::native_budget::{
    NativeBudgetErrorV1, NativeBudgetResultV1, NativeFundingObservationV1, NativeFundingOwnerV1,
    NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1,
};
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

fn h(label: &str) -> [u8; 32] {
    Sha256::digest(label.as_bytes()).into()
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
        count = count.checked_add(1).expect("fixture event count overflow");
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
struct Owner {
    path: PathBuf,
    query: Vec<u8>,
    observed: Vec<u8>,
    callback_append: Vec<Vec<u8>>,
    fail: bool,
    calls: Vec<u64>,
    callback_appended_events: usize,
}
impl NativeFundingOwnerV1 for Owner {
    fn observe_funding(
        &mut self,
        _: NativeFundingSourceV1,
    ) -> NativeBudgetResultV1<NativeFundingObservationV1> {
        panic!("original reobserve_payment must not query funding")
    }
    fn observe_payment(
        &mut self,
        query: &NativePaymentQueryV1,
    ) -> NativeBudgetResultV1<NativePaymentObservationV1> {
        self.calls.push(18);
        let mut raw = borsh::to_vec(&query.source)?;
        raw.extend_from_slice(&query.subject);
        raw.extend_from_slice(&query.beneficiary);
        raw.extend_from_slice(&query.operation);
        raw.extend_from_slice(&query.maximum_gross_units.to_le_bytes());
        assert_eq!(raw, self.query, "actual original owner query differs");
        // A separate real connection commits before callback success or failure.
        self.callback_appended_events += append_raw(&self.path, &self.callback_append)?;
        if self.fail {
            Err(NativeBudgetErrorV1::Owner(
                "reobserve-observer-callback".to_owned(),
            ))
        } else {
            Ok(NativePaymentObservationV1::try_from_slice(&self.observed)?)
        }
    }
}

fn seed(path: &Path, row: &Value, config: &ConfigurationV2) -> Result<(), Box<dyn Error>> {
    assert!(!path.exists(), "use a fresh original observation database");
    drop(NativeGenerationStoreV2::open(path, config.clone())?);
    let connection = Connection::open(path)?;
    assert_eq!(
        connection.execute(
            "UPDATE native_generation_meta_v2 SET journal=?1 WHERE singleton=1 AND sequence=0",
            [h("journal").as_slice()]
        )?,
        1
    );
    drop(connection);
    append_raw(path, &payloads(row, "history"))?;
    Ok(())
}

fn observe(path: &Path, row: &Value) -> Result<Value, Box<dyn Error>> {
    let config = ConfigurationV2 {
        network: h("network"),
        parameters: h("parameters"),
        genesis: h("genesis"),
        max_records: 4096,
    };
    seed(path, row, &config)?;
    let mut store = NativeGenerationStoreV2::open(path, config)?;
    let mut owner = Owner {
        path: path.to_path_buf(),
        callback_append: payloads(row, "callback_append"),
        callback_appended_events: 0,
        query: field(row, "query"),
        observed: field(row, "observed"),
        fail: row["callback_failure"]
            .as_bool()
            .expect("fixture callback flag"),
        calls: Vec::new(),
    };
    let id: [u8; 32] = field(row, "record").try_into().expect("record length");
    let fence = field(row, "fence");
    assert_eq!(fence.len(), 80);
    let flag = u64::from_le_bytes(fence[..8].try_into()?);
    let outcome = match flag {
        0 => store.reobserve_payment(&mut owner, id),
        1 => {
            let expected = GenerationRecoveryCheckpointV3 {
                sequence: u64::from_le_bytes(fence[8..16].try_into()?),
                root: fence[16..].try_into()?,
            };
            store
                .with_recovery_fence_v3(expected, |original| {
                    original.reobserve_payment(&mut owner, id)
                })
                .map(|(observed, _)| observed)
        }
        _ => panic!("noncanonical fixture recovery flag"),
    };
    let (status, kind, reason, packet) = match outcome {
        Ok(observed) => {
            let raw = borsh::to_vec(&observed)?;
            assert_eq!(raw.len(), 321);
            (0, "Success", String::new(), Some(hex(&raw)))
        }
        Err(NativeBudgetErrorV1::Invalid(reason)) => (1, "Invalid", reason.to_owned(), None),
        Err(NativeBudgetErrorV1::Owner(reason)) => (1, "Owner", reason, None),
        Err(error) => return Err(Box::new(error)),
    };
    drop(store);
    let connection = Connection::open(path)?;
    let metadata = connection.query_row(
        "SELECT singleton,configuration,journal,sequence,root FROM native_generation_meta_v2",
        [],
        |r| {
            Ok(
                json!({"singleton":r.get::<_,u64>(0)?, "configuration":hex(&r.get::<_,Vec<u8>>(1)?),
                  "journal":hex(&r.get::<_,Vec<u8>>(2)?), "sequence":r.get::<_,u64>(3)?,
                  "root":hex(&r.get::<_,Vec<u8>>(4)?)}),
            )
        },
    )?;
    let mut statement = connection.prepare(
        "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence",
    )?;
    let journal = statement
        .query_map([], |r| {
            Ok(
                json!({"sequence":r.get::<_,u64>(0)?, "payload":hex(&r.get::<_,Vec<u8>>(1)?),
                  "root":hex(&r.get::<_,Vec<u8>>(2)?)}),
            )
        })?
        .collect::<Result<Vec<_>, _>>()?;
    Ok(
        json!({"name":row["name"], "status":status, "kind":kind, "reason":reason,
              "callbacks":owner.calls, "packet":packet,
              "callback_appended_events":owner.callback_appended_events,
              "metadata":metadata, "journal":journal}),
    )
}

fn main() -> Result<(), Box<dyn Error>> {
    let output = std::env::args()
        .nth(1)
        .expect("fresh database output directory");
    let output = Path::new(&output);
    fs::create_dir(output)?;
    for (index, line) in io::stdin().lock().lines().enumerate() {
        let row: Value = serde_json::from_str(&line?)?;
        let result = observe(&output.join(format!("case-{index}.sqlite")), &row)?;
        println!("{result}");
    }
    Ok(())
}
