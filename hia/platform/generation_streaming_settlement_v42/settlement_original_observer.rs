//! External caller of the frozen public API; no copied State or Event logic.
use borsh::BorshDeserialize;
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::error::Error;
use std::fs;
use std::io::{self, BufRead};
use std::path::Path;
use trnm_service_settlement::native_budget::{
    NativeBudgetAnchorV1, NativeBudgetErrorV1, NativeBudgetResultV1, NativeFundingObservationV1,
    NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ClockCheckpointV2, ConfigurationV2, DispatchDecisionV2, GenerationEvidenceV2,
    GenerationRecoveryCheckpointV3, GenerationStatementV2, IndependentFullVerdictV2,
    NativeGenerationOwnerV2, NativeGenerationStoreV2, ProviderJobV2, NAMESPACE,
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
    body: Vec<u8>,
    exact_wire: Vec<u8>,
    query: Vec<u8>,
    clock: Vec<u8>,
    anchor: Vec<u8>,
    source: Vec<u8>,
    row: Option<Value>,
    callback_failure: Option<u64>,
    calls: Vec<u64>,
    checked_wire_lengths: Vec<usize>,
}

impl Owner {
    fn callback_result(&self, action: u64) -> NativeBudgetResultV1<()> {
        if self.callback_failure == Some(action) {
            Err(NativeBudgetErrorV1::Owner(
                "settlement-observer-callback".to_owned(),
            ))
        } else {
            Ok(())
        }
    }
}

impl NativeFundingOwnerV1 for Owner {
    fn observe_funding(
        &mut self,
        source: NativeFundingSourceV1,
    ) -> NativeBudgetResultV1<NativeFundingObservationV1> {
        self.calls.push(17);
        let mut expected = vec![2];
        expected.extend_from_slice(&self.body[1..33]);
        assert_eq!(
            borsh::to_vec(&source)?,
            expected,
            "actual original funding request differs"
        );
        self.callback_result(17)?;
        Ok(NativeFundingObservationV1 {
            anchor: NativeBudgetAnchorV1::try_from_slice(&self.anchor)?,
            source: NativeFundingSourceV1::try_from_slice(&self.source)?,
            row: self.row.clone(),
        })
    }

    fn observe_payment(
        &mut self,
        _: &NativePaymentQueryV1,
    ) -> NativeBudgetResultV1<NativePaymentObservationV1> {
        panic!("original prepare_settlement must not query payment")
    }
}

impl NativeGenerationOwnerV2 for Owner {
    fn claim_generation_task(
        &mut self,
        _: &GenerationStatementV2,
        _: [u8; 32],
    ) -> NativeBudgetResultV1<()> {
        panic!("original prepare_settlement must not claim a task")
    }

    fn clock_checkpoint(&mut self) -> NativeBudgetResultV1<ClockCheckpointV2> {
        self.calls.push(16);
        self.callback_result(16)?;
        Ok(ClockCheckpointV2::try_from_slice(&self.clock)?)
    }

    fn verify_full_generation(
        &mut self,
        _: &GenerationStatementV2,
        _: &ProviderJobV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> NativeBudgetResultV1<IndependentFullVerdictV2> {
        panic!("original prepare_settlement must not verify generation")
    }

    fn check_settlement_wire(
        &mut self,
        statement: &GenerationStatementV2,
        exact_wire: &[u8],
    ) -> NativeBudgetResultV1<NativePaymentQueryV1> {
        self.calls.push(18);
        assert_eq!(
            borsh::to_vec(statement)?,
            self.body,
            "actual original settlement statement differs"
        );
        assert_eq!(
            exact_wire, self.exact_wire,
            "actual original owner did not receive the complete exact wire"
        );
        self.checked_wire_lengths.push(exact_wire.len());
        self.callback_result(18)?;
        assert_eq!(self.query.len(), 137, "fixture typed query length");
        Ok(NativePaymentQueryV1 {
            source: NativeFundingSourceV1::try_from_slice(&self.query[..33])?,
            subject: self.query[33..65].try_into().expect("subject length"),
            beneficiary: self.query[65..97].try_into().expect("beneficiary length"),
            operation: self.query[97..129].try_into().expect("operation length"),
            maximum_gross_units: u64::from_le_bytes(
                self.query[129..137].try_into().expect("amount length"),
            ),
        })
    }
}

fn seed(path: &Path, row: &Value, config: &ConfigurationV2) -> Result<(), Box<dyn Error>> {
    assert!(!path.exists(), "use a fresh original observation database");
    // The genuine public opener owns schema creation and validates the empty store.
    drop(NativeGenerationStoreV2::open(path, config.clone())?);
    let mut connection = Connection::open(path)?;
    let tx = connection.transaction()?;
    let journal = h("journal");
    let mut count = 0_u64;
    let mut root = [0_u8; 32];
    for payload in row["history"].as_array().expect("fixture history") {
        let payload = unhex(payload.as_str().expect("fixture event hex"));
        count += 1;
        let mut hash = Sha256::new();
        hash.update(NAMESPACE.as_bytes());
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
    assert_eq!(
        tx.execute(
            "UPDATE native_generation_meta_v2 SET journal=?1,sequence=?2,root=?3 WHERE singleton=1",
            params![journal.as_slice(), count, root.as_slice()],
        )?,
        1
    );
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
    let exact_wire = field(row, "exact_wire");
    let callback_failure = match &row["callback_failure"] {
        Value::Null => None,
        value => Some(value.as_u64().expect("fixture callback action")),
    };
    assert!(callback_failure.is_none_or(|action| (16..=18).contains(&action)));
    let mut owner = Owner {
        body: field(row, "body"),
        exact_wire: exact_wire.clone(),
        query: field(row, "query"),
        clock: field(row, "clock"),
        anchor: field(row, "anchor"),
        source: field(row, "source"),
        row: row.get("row").cloned().filter(|value| !value.is_null()),
        callback_failure,
        calls: Vec::new(),
        checked_wire_lengths: Vec::new(),
    };
    let id: [u8; 32] = field(row, "record").try_into().expect("record length");
    let fence = field(row, "fence");
    assert_eq!(fence.len(), 80);
    let flag = u64::from_le_bytes(fence[..8].try_into()?);
    assert_eq!(row["stale_fence"].as_bool(), Some(flag == 1));
    let outcome = match flag {
        0 => store.prepare_settlement(&mut owner, id, exact_wire),
        1 => {
            let expected = GenerationRecoveryCheckpointV3 {
                sequence: u64::from_le_bytes(fence[8..16].try_into()?),
                root: fence[16..].try_into()?,
            };
            store
                .with_recovery_fence_v3(expected, |original| {
                    original.prepare_settlement(&mut owner, id, exact_wire)
                })
                .map(|(decision, _)| decision)
        }
        _ => panic!("noncanonical fixture recovery flag"),
    };
    let (status, kind, reason, decision) = match outcome {
        Ok(result) => (
            0,
            "Success",
            String::new(),
            Some(match result {
                DispatchDecisionV2::New => 0_u64,
                DispatchDecisionV2::Pending => 1,
                DispatchDecisionV2::Done => 2,
            }),
        ),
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
    let packet = decision.map(|value| {
        let mut raw = id.to_vec();
        raw.extend_from_slice(
            &metadata["sequence"]
                .as_u64()
                .expect("persisted sequence")
                .to_le_bytes(),
        );
        raw.extend_from_slice(&unhex(metadata["root"].as_str().expect("persisted root")));
        raw.extend_from_slice(&value.to_le_bytes());
        hex(&raw)
    });
    Ok(
        json!({"name":row["name"], "status":status, "kind":kind, "reason":reason,
              "decision":decision, "packet":packet, "callbacks":owner.calls,
              "checked_wire_lengths":owner.checked_wire_lengths,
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
