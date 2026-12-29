//! Three original metadata files supplement a separately pinned model release.
//! No model activation, new protocol, publisher authentication or training claim.
#[path = "cell_original_metadata_5271_v1/driver.rs"]
mod driver;

fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    driver::main()
}
