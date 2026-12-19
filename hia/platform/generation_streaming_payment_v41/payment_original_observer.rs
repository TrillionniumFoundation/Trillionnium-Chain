//! External caller of the frozen original public API; no copied State or Event.
use borsh::BorshDeserialize;
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::error::Error;
use std::fs;
use std::io::{self, BufRead};
use std::path::Path;
use trnm_service_settlement::native_budget::{
    NativeBudgetErrorV1, NativeBudgetResultV1, NativeFundingObservationV1, NativeFundingOwnerV1,
    NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, GenerationRecoveryCheckpointV3, NativeGenerationStoreV2,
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

struct Owner {
    query: Vec<u8>,
    observed: NativePaymentObservationV1,
    fail: bool,
    calls: Vec<u64>,
}

impl NativeFundingOwnerV1 for Owner {
    fn observe_funding(
        &mut self,
        _: NativeFundingSourceV1,
    ) -> NativeBudgetResultV1<NativeFundingObservationV1> {
        panic!("original payment must not query funding")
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
        if self.fail {
            Err(NativeBudgetErrorV1::Owner(
                "payment-observer-callback".to_owned(),
            ))
        } else {
            Ok(self.observed.clone())
        }
    }
}

fn seed(path: &Path, row: &Value, config: &ConfigurationV2) -> Result<(), Box<dyn Error>> {
    assert!(!path.exists(), "use a fresh original observation database");
    let mut connection = Connection::open(path)?;
    connection.execute_batch("CREATE TABLE native_generation_meta_v2(singleton INTEGER PRIMARY KEY CHECK(singleton=1),configuration BLOB NOT NULL,journal BLOB NOT NULL CHECK(length(journal)=32),sequence INTEGER NOT NULL,root BLOB NOT NULL CHECK(length(root)=32)) STRICT; CREATE TABLE native_generation_events_v2(sequence INTEGER PRIMARY KEY,payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 16384),root BLOB NOT NULL CHECK(length(root)=32)) STRICT;")?;
    connection.pragma_update(None, "application_id", 0x504e4732_i64)?;
    connection.pragma_update(None, "user_version", 2)?;
    let configuration = borsh::to_vec(config)?;
    let journal = h("journal");
    connection.execute(
        "INSERT INTO native_generation_meta_v2 VALUES(1,?1,?2,0,?3)",
        params![configuration, journal.as_slice(), [0u8; 32].as_slice()],
    )?;
    let tx = connection.transaction()?;
    let mut count = 0_u64;
    let mut root = [0_u8; 32];
    for payload in row["history"].as_array().expect("fixture history") {
        let payload = unhex(payload.as_str().expect("fixture event hex"));
        count += 1;
        let mut hash = Sha256::new();
        hash.update(b"pon-native-owner-w1-generation-budget-v2");
        hash.update(journal);
        hash.update(root);
        hash.update(count.to_le_bytes());
        hash.update((payload.len() as u64).to_le_bytes());
        hash.update(&payload);
        root = hash.finalize().into();
        tx.execute(
            "INSERT INTO native_generation_events_v2 VALUES(?1,?2,?3)",
            params![count, payload, root.as_slice()],
        )?;
    }
    tx.execute(
        "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2",
        params![count, root.as_slice()],
    )?;
    tx.commit()?;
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
        query: field(row, "query"),
        observed: NativePaymentObservationV1::try_from_slice(&field(row, "observed"))?,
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
        0 => store.record_payment(&mut owner, id),
        1 => {
            let expected = GenerationRecoveryCheckpointV3 {
                sequence: u64::from_le_bytes(fence[8..16].try_into()?),
                root: fence[16..].try_into()?,
            };
            store
                .with_recovery_fence_v3(expected, |original| {
                    original.record_payment(&mut owner, id)
                })
                .map(|_| ())
        }
        _ => panic!("noncanonical fixture recovery flag"),
    };
    let (status, kind, reason) = match outcome {
        Ok(()) => (0, "Success", String::new()),
        Err(NativeBudgetErrorV1::Invalid(reason)) => (1, "Invalid", reason.to_owned()),
        Err(NativeBudgetErrorV1::Owner(reason)) => (1, "Owner", reason),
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
              "callbacks":owner.calls, "metadata":metadata, "journal":journal}),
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
