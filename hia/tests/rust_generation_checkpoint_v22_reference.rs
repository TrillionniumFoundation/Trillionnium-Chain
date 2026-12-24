//! Read-only oracle for the new physical checkpoint reader. No native result
//! or candidate library is an input; the original store validates the journal.
use std::{env, fs, path::Path};
use trnm_service_settlement::native_generation_budget_v2::{ConfigurationV2, NativeGenerationStoreV2};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    if args.len() != 3 {
        return Err("expected database and configuration paths".into());
    }
    let database = Path::new(&args[1]);
    if !database.is_file() || database.is_symlink() {
        return Err("existing ordinary fixture database required".into());
    }
    let cfg: ConfigurationV2 = borsh::from_slice(&fs::read(&args[2])?)?;
    let result = NativeGenerationStoreV2::open(database, cfg)
        .and_then(|store| store.recovery_checkpoint_v3());
    let observation = match result {
        Ok(point) => {
            let mut wire = point.sequence.to_be_bytes().to_vec();
            wire.extend(point.root);
            let hex: String = wire.iter().map(|byte| format!("{byte:02x}")).collect();
            serde_json::json!({"schema":"trnm.generation-checkpoint-original.v22",
                "status":"PASS", "checkpoint":hex})
        }
        Err(error) => serde_json::json!({"schema":"trnm.generation-checkpoint-original.v22",
            "status":"REFUSED", "error":format!("{error:?}")}),
    };
    println!("{observation}");
    Ok(())
}
