//! Development-only selected complete-file byte observations.
//! This example does not install or execute a model and has no peer CLI.
#![forbid(unsafe_code)]

#[path = "cell_selected_files_v1/selection.rs"]
pub mod selection;

#[cfg(test)]
#[path = "cell_selected_files_v1/tests.rs"]
mod tests;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args().skip(1).collect::<Vec<_>>() != ["--describe"] {
        return Err(
            "use --describe; this profile exposes a local byte API, not a model or network CLI"
                .into(),
        );
    }
    println!(
        "{}",
        serde_json::json!({
            "schema": selection::NAMESPACE,
            "profile": "development-selected-complete-file-read-v1",
            "actual_payload_read_performed": false,
            "complete_version_observation": false,
            "typed_tensor_admission": false,
            "model_execution": false,
            "ordinary_owner_admission": false
        })
    );
    Ok(())
}
