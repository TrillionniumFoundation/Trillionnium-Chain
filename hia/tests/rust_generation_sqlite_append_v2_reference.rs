use std::{
    env,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2,
};

fn main() -> io::Result<()> {
    let file = env::args_os().nth(1).unwrap();
    let cfg = ConfigurationV2 {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [3; 32],
        max_records: 16,
    };
    let store = NativeGenerationStoreV2::open(Path::new(&file), cfg).unwrap();
    let point = store.recovery_checkpoint_v3().unwrap();
    let mut output = io::stdout().lock();
    output.write_all(&point.sequence.to_be_bytes())?;
    output.write_all(&point.root)
}
