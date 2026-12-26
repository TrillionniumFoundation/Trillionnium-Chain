//! Read-only inspection for the local target journal. Dispatch requires the
//! actual mutable Node/M12 owners through HeadTarget::execute, exercised by the
//! native tests. JSON observations are not imported as owner capabilities.
#[path = "support/hepta_cell_head_v1.rs"]
pub mod hepta_cell_head_v1;
#[path = "support/hepta_head_grading.rs"]
pub mod hepta_head_grading;
#[path = "support/hepta_head_target.rs"]
pub mod hepta_head_target;
use hepta_head_target::HeadTarget;
use std::{env, path::Path};
use trnm_service_settlement::native_budget::NativeBudgetConfigV1;
fn hash(raw: &str) -> Result<[u8; 32], Box<dyn std::error::Error>> {
    let mut out = [0; 32];
    hex::decode_to_slice(raw, &mut out)?;
    Ok(out)
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let a: Vec<_> = env::args().skip(1).collect();
    if a.len() != 8 || a[0] != "inspect" {
        return Err("usage: hepta_head_target inspect ROOT TARGET_ID NETWORK PARAMETERS GENESIS MAX_RECORDS OPERATION".into());
    }
    let cfg = NativeBudgetConfigV1 {
        network: hash(&a[3])?,
        parameters: hash(&a[4])?,
        genesis: hash(&a[5])?,
        max_records: a[6].parse()?,
    };
    let target = HeadTarget::open_existing(Path::new(&a[1]), cfg, hash(&a[2])?)?;
    println!(
        "{}",
        serde_json::to_string_pretty(&target.observe(hash(&a[7])?, None)?)?
    );
    Ok(())
}
