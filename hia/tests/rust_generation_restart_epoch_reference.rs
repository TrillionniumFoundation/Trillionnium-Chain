//! Exact original Rust store recovery surface, one process per existing DB.
use std::{
    env,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2,
};

fn main() -> io::Result<()> {
    let path = env::args_os().nth(1).unwrap();
    let path = Path::new(&path);
    assert!(path.is_absolute() && path.is_file());
    let store = NativeGenerationStoreV2::open(
        path,
        ConfigurationV2 {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            max_records: 16,
        },
    )
    .unwrap();
    let point = store.recovery_checkpoint_v3().unwrap();
    let mut out = io::stdout().lock();
    out.write_all(&store.journal_identity())?;
    out.write_all(&store.recovery_context_v3().unwrap())?;
    out.write_all(&point.sequence.to_be_bytes())?;
    out.write_all(&point.root)
}
