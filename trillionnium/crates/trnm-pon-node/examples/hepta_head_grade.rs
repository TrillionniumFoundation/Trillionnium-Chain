//! Explicit native panel prediction / grader entry. No live owner is opened.
use std::{env, fs::File, io::Read};
#[path = "support/hepta_cell_head_v1.rs"]
#[allow(
    dead_code,
    unused_imports,
    reason = "This example uses a subset of the shared numerical family; the full owned-target example and its tests exercise these routes."
)]
mod hepta_cell_head_v1;
#[path = "support/hepta_head_grading.rs"]
#[allow(
    dead_code,
    unused_imports,
    reason = "This example uses a subset of the shared numerical family; the full owned-target example and its tests exercise these routes."
)]
mod hepta_head_grading;
use hepta_head_grading::{evaluate_panel, grade_with_retained_labels};

fn read(path: &str) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut raw = Vec::new();
    File::open(path)?
        .take(hepta_cell_head_v1::MAX_BYTES as u64 + 1)
        .read_to_end(&mut raw)?;
    if raw.len() > hepta_cell_head_v1::MAX_BYTES {
        return Err("input exceeds byte limit".into());
    }
    Ok(raw)
}
fn pin(value: &str) -> Result<[u8; 32], Box<dyn std::error::Error>> {
    let mut output = [0; 32];
    hex::decode_to_slice(value, &mut output)?;
    Ok(output)
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let a: Vec<_> = env::args().skip(1).collect();
    if !((a.len() == 6 && a[0] == "predict") || (a.len() == 10 && a[0] == "grade")) {
        return Err("usage: hepta_head_grade predict|grade WORKER_REQUEST SHA256 PAIR_CONTRACT PARENT CANDIDATE [GRADER_PLAN SHA256 KNOWN_INPUTS SHA256]".into());
    }
    // Prediction is computed before the grader opens either label-side input.
    let prediction = evaluate_panel(
        &read(&a[1])?,
        pin(&a[2])?,
        &read(&a[3])?,
        &read(&a[4])?,
        &read(&a[5])?,
    )?;
    if a[0] == "predict" {
        println!("{}", serde_json::to_string_pretty(&prediction)?);
    } else {
        let observation = grade_with_retained_labels(
            &prediction,
            &read(&a[6])?,
            pin(&a[7])?,
            &read(&a[8])?,
            pin(&a[9])?,
        )?;
        println!("{}", serde_json::to_string_pretty(&observation)?);
    }
    Ok(())
}
