//! Explicit offline numerical replay. No Node, owner or payment is opened.
use std::{env, fs::File, io::Read};
#[path = "support/hepta_cell_head_v1.rs"]
#[allow(
    dead_code,
    unused_imports,
    reason = "This example uses a subset of the shared numerical family; the full owned-target example and its tests exercise these routes."
)]
mod hepta_cell_head_v1;
use hepta_cell_head_v1::{replay_pair, MAX_BYTES};

fn read(path: &str) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut raw = Vec::new();
    File::open(path)?
        .take(MAX_BYTES as u64 + 1)
        .read_to_end(&mut raw)?;
    if raw.len() > MAX_BYTES {
        return Err("input exceeds byte limit".into());
    }
    Ok(raw)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().skip(1).collect();
    if args.len() != 4 {
        return Err(
            "usage: hepta_cell_head_replay CONTRACT CONTRACT_SHA256 PARENT CANDIDATE".into(),
        );
    }
    let mut expected = [0; 32];
    hex::decode_to_slice(&args[1], &mut expected)?;
    let report = replay_pair(
        &read(&args[0])?,
        expected,
        &read(&args[2])?,
        &read(&args[3])?,
    )?;
    println!("{}", serde_json::to_string_pretty(&report)?);
    Ok(())
}
