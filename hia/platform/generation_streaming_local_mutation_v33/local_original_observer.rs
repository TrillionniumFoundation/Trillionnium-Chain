//! Qualification-only observer linked to the untouched original Rust crate.
//! Each operation calls one public method. The fixture writer supplies journal
//! bytes; it never implements the private State, Event decoder, or decision.
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
use std::path::Path;
use trnm_service_settlement::native_budget::NativeBudgetErrorV1;
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, FailureKindV2, FailureV2, GenerationRecoveryCheckpointV3,
    GenerationResourcesV2, NativeGenerationStoreV2, ProviderJobV2, NAMESPACE,
};

type ObservedResult<T> = Result<T, NativeBudgetErrorV1>;

fn from_hex(raw: &str) -> Vec<u8> {
    assert_eq!(raw.len() % 2, 0);
    raw.as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let text = std::str::from_utf8(pair).expect("fixture hex must be ASCII");
            u8::from_str_radix(text, 16).expect("fixture hex must be canonical")
        })
        .collect()
}

fn hex(raw: &[u8]) -> String {
    raw.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn hash(label: &str) -> [u8; 32] {
    Sha256::digest(label.as_bytes()).into()
}

fn hash_field(value: &Value, field: &str) -> [u8; 32] {
    from_hex(value[field].as_str().expect("fixture hash string"))
        .try_into()
        .expect("fixture hash has exactly 32 bytes")
}

fn checkpoint(point: GenerationRecoveryCheckpointV3) -> Value {
    json!({"sequence": point.sequence, "root_hex": hex(&point.root)})
}

fn physical(connection: &Connection) -> rusqlite::Result<Value> {
    let (configuration, journal, sequence, root): (Vec<u8>, Vec<u8>, u64, Vec<u8>) =
        connection.query_row(
            "SELECT configuration,journal,sequence,root FROM native_generation_meta_v2 WHERE singleton=1",
            [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
        )?;
    let mut statement = connection.prepare(
        "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence",
    )?;
    let rows = statement
        .query_map([], |row| {
            let sequence: u64 = row.get(0)?;
            let payload: Vec<u8> = row.get(1)?;
            let root: Vec<u8> = row.get(2)?;
            Ok(json!({"sequence": sequence, "payload_hex": hex(&payload), "root_hex": hex(&root)}))
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    Ok(json!({
        "configuration_hex": hex(&configuration), "journal_hex": hex(&journal),
        "sequence": sequence, "root_hex": hex(&root), "rows": rows,
    }))
}

fn replace_history(writer: &mut Connection, value: &Value) -> rusqlite::Result<()> {
    let transaction = writer.transaction()?;
    transaction.execute("DELETE FROM native_generation_events_v2", [])?;
    let mut sequence = 0_u64;
    let mut root = [0_u8; 32];
    for item in value["history_hex"].as_array().expect("fixture history") {
        let payload = from_hex(item.as_str().expect("fixture event hex"));
        assert!((1..=16_384).contains(&payload.len()));
        sequence += 1;
        let mut digest = Sha256::new();
        digest.update(NAMESPACE.as_bytes());
        digest.update(hash("journal"));
        digest.update(root);
        digest.update(sequence.to_le_bytes());
        digest.update((payload.len() as u64).to_le_bytes());
        digest.update(&payload);
        root = digest.finalize().into();
        assert_eq!(
            transaction.execute(
                "INSERT INTO native_generation_events_v2(sequence,payload,root) VALUES(?1,?2,?3)",
                params![sequence, &payload, root.as_slice()],
            )?,
            1
        );
    }
    assert_eq!(
        transaction.execute(
            "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2 WHERE singleton=1",
            params![sequence, root.as_slice()],
        )?,
        1
    );
    transaction.commit()
}

fn invoke(store: &mut NativeGenerationStoreV2, value: &Value) -> ObservedResult<()> {
    let record = hash_field(value, "record_hex");
    let argument = &value["argument"];
    match value["method"].as_str().expect("fixture public method") {
        "bind_job" => store.bind_job(
            record,
            ProviderJobV2 {
                provider_namespace: hash_field(argument, "provider_namespace"),
                operation: hash_field(argument, "operation"),
                request_digest: hash_field(argument, "request_digest"),
                // This is the complete original String, including inputs that
                // are larger than the bounded native transport prefix.
                job_id: argument["job_id"].as_str().expect("fixture job").to_owned(),
            },
        ),
        "fail" => {
            let kind = match argument["kind"].as_u64().expect("fixture FailureKind") {
                0 => FailureKindV2::InvalidProof,
                1 => FailureKindV2::Failed,
                2 => FailureKindV2::Unknown,
                3 => FailureKindV2::ResourceOverrun,
                _ => panic!("fixture FailureKind is outside the original enum"),
            };
            let consumed = argument["consumed"].as_array().map(|values| {
                assert_eq!(values.len(), 4);
                GenerationResourcesV2 {
                    cpu_ns: values[0].as_u64().expect("fixture cpu"),
                    gpu_ns: values[1].as_u64().expect("fixture gpu"),
                    memory_peak_upper_bound_bytes: values[2].as_u64().expect("fixture memory"),
                    receipt_bytes: values[3].as_u64().expect("fixture receipt"),
                }
            });
            store.fail(
                record,
                FailureV2 {
                    kind,
                    evidence_digest: hash_field(argument, "evidence_digest"),
                    consumed,
                },
            )
        }
        "cancel" => store.cancel(record, hash_field(argument, "reason")),
        _ => panic!("fixture requested an unqualified public method"),
    }
}

fn observed(result: ObservedResult<()>) -> Value {
    match result {
        Ok(()) => json!({"class": "Ok"}),
        Err(NativeBudgetErrorV1::Invalid(reason)) => {
            json!({"class": "Invalid", "reason": reason})
        }
        Err(NativeBudgetErrorV1::Store(error)) => {
            json!({"class": "Store", "debug": format!("{error:?}")})
        }
        Err(NativeBudgetErrorV1::Io(error)) => json!({
            "class": "Io", "kind": format!("{:?}", error.kind()),
            "message": error.to_string(), "debug": format!("{error:?}"),
            "raw_os_error": error.raw_os_error(), "inner_error": error.get_ref().is_some(),
        }),
        Err(NativeBudgetErrorV1::Owner(error)) => {
            json!({"class": "Owner", "message": error})
        }
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let argument = std::env::args().nth(1).expect("fresh private database path");
    let path = Path::new(&argument);
    assert!(!path.exists(), "Never replace a pre-existing journal");
    let configuration = ConfigurationV2 {
        network: hash("network"),
        parameters: hash("parameters"),
        genesis: hash("genesis"),
        max_records: 4096,
    };
    // Preserve the real public open policy. Only the empty test-owned database
    // is then assigned the fixed identity used by the independent HIA fixture.
    drop(NativeGenerationStoreV2::open(path, configuration.clone())?);
    let mut writer = Connection::open(path)?;
    assert_eq!(
        writer.execute(
            "UPDATE native_generation_meta_v2 SET journal=?1 WHERE singleton=1 AND sequence=0",
            [hash("journal").as_slice()],
        )?,
        1
    );
    let mut store = NativeGenerationStoreV2::open(path, configuration)?;
    assert_eq!(store.journal_identity(), hash("journal"));
    let input = io::stdin();
    let output = io::stdout();
    let mut output = io::BufWriter::new(output.lock());
    for line in input.lock().lines() {
        let line = line?;
        let value: Value = serde_json::from_str(&line)?;
        replace_history(&mut writer, &value)?;
        let before = physical(&writer)?;
        let mut expected = None;
        let mut committed = None;
        let result = match value["fence_mode"].as_str() {
            None => invoke(&mut store, &value),
            Some(mode @ ("current" | "wrong-root")) => {
                let mut point = store.recovery_checkpoint_v3()?;
                if mode == "wrong-root" {
                    point.root[0] ^= 1;
                }
                expected = Some(checkpoint(point));
                store
                    .with_recovery_fence_v3(point, |store| invoke(store, &value))
                    .map(|((), point)| {
                        committed = Some(checkpoint(point));
                    })
            }
            Some(_) => panic!("fixture fence mode is not admitted"),
        };
        let result = observed(result);
        let after = physical(&writer)?;
        let row = json!({
            "name": value["name"], "input_sha256": hex(&Sha256::digest(line.as_bytes())),
            "observed": result, "before": before, "after": after,
            "expected": expected, "committed": committed,
        });
        serde_json::to_writer(&mut output, &row)?;
        output.write_all(b"\n")?;
        output.flush()?;
    }
    Ok(())
}
