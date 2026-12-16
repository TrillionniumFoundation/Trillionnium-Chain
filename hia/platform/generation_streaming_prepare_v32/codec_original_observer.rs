//! Qualification-only executable linked to the untouched original Rust crate.
//! It calls the public store's real loader; it neither mirrors the private Event
//! enum nor implements a second decoder. All database files belong to the test.
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{self, BufRead, Write};
use std::path::Path;
use trnm_service_settlement::native_budget::NativeBudgetErrorV1;
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2, NAMESPACE,
};

fn from_hex(raw: &str) -> Vec<u8> {
    assert_eq!(raw.len() % 2, 0);
    raw.as_bytes().chunks_exact(2).map(|pair| {
        let text = std::str::from_utf8(pair).expect("fixture hex must be ASCII");
        u8::from_str_radix(text, 16).expect("fixture hex must be canonical")
    }).collect()
}

fn hex(raw: &[u8]) -> String {
    raw.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let argument = std::env::args().nth(1).expect("fresh private database path");
    let path = Path::new(&argument);
    assert!(!path.exists(), "Never replace a pre-existing journal");
    let configuration = ConfigurationV2 {
        network: [1; 32], parameters: [2; 32], genesis: [3; 32], max_records: 4096,
    };
    let store = NativeGenerationStoreV2::open(path, configuration)?;
    let journal = store.journal_identity();
    let mut writer = Connection::open(path)?;
    // Restored/corrupt databases can violate CHECK constraints. The original
    // loader still has to produce its real codec error for a zero-byte event.
    // Only this test-owned writer connection bypasses those constraints.
    writer.pragma_update(None, "ignore_check_constraints", true)?;
    let input = io::stdin();
    let output = io::stdout();
    let mut output = io::BufWriter::new(output.lock());
    for line in input.lock().lines() {
        let value: Value = serde_json::from_str(&line?)?;
        let name = value["name"].as_str().expect("fixture name");
        let payload = from_hex(value["payload_hex"].as_str().expect("fixture payload"));
        assert!(payload.len() <= 16_384);
        let mut digest = Sha256::new();
        digest.update(NAMESPACE.as_bytes());
        digest.update(journal);
        digest.update([0_u8; 32]);
        digest.update(1_u64.to_le_bytes());
        digest.update((payload.len() as u64).to_le_bytes());
        digest.update(&payload);
        let root: [u8; 32] = digest.finalize().into();
        let transaction = writer.transaction()?;
        transaction.execute("DELETE FROM native_generation_events_v2", [])?;
        assert_eq!(transaction.execute(
            "INSERT INTO native_generation_events_v2(sequence,payload,root) VALUES(1,?1,?2)",
            params![&payload, root.as_slice()],
        )?, 1);
        assert_eq!(transaction.execute(
            "UPDATE native_generation_meta_v2 SET sequence=1,root=?1 WHERE singleton=1",
            [root.as_slice()],
        )?, 1);
        transaction.commit()?;
        // readback -> snapshot_with_head -> the genuine load -> private Event
        // Borsh decode. A structurally valid zero-valued Event can then fail
        // semantic validation; that is a distinct and expected observation.
        let observed = match store.readback([0; 32]) {
            Ok(_) => json!({"class": "Ok"}),
            Err(NativeBudgetErrorV1::Io(error)) => json!({
                "class": "Io", "kind": format!("{:?}", error.kind()),
                "message": error.to_string(), "debug": format!("{error:?}"),
                "raw_os_error": error.raw_os_error(),
                "inner_error": error.get_ref().is_some(),
            }),
            Err(NativeBudgetErrorV1::Invalid(reason)) => json!({"class": "Invalid", "reason": reason}),
            Err(NativeBudgetErrorV1::Store(error)) => json!({"class": "Store", "debug": format!("{error:?}")}),
            Err(NativeBudgetErrorV1::Owner(error)) => json!({"class": "Owner", "message": error}),
        };
        let row = json!({"name": name, "payload_sha256": hex(&Sha256::digest(&payload)),
                         "observed": observed});
        serde_json::to_writer(&mut output, &row)?;
        output.write_all(b"\n")?;
    }
    output.flush()?;
    Ok(())
}
