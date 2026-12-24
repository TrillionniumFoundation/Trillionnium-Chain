use std::{
    env,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2,
};

fn main() {
    let directory = env::args_os().nth(1).unwrap();
    let directory = Path::new(&directory);
    let mut out = io::stdout().lock();
    for (i, cap) in [(1, 1), (2, 1), (3, 4096)] {
        let path = directory.join(format!("generation-{i}.sqlite"));
        let configuration = || ConfigurationV2 {
            network: [0x45; 32],
            parameters: [0x83; 32],
            genesis: [0x02; 32],
            max_records: cap,
        };
        let store = NativeGenerationStoreV2::open(&path, configuration()).unwrap();
        let context = store.recovery_context_v3().unwrap();
        let point = store.recovery_checkpoint_v3().unwrap();
        assert_eq!(point.sequence, 1);
        drop(store);
        let reopened = NativeGenerationStoreV2::open(&path, configuration()).unwrap();
        assert_eq!(reopened.recovery_context_v3().unwrap(), context);
        assert_eq!(reopened.recovery_checkpoint_v3().unwrap(), point);
        out.write_all(&context).unwrap();
        out.write_all(&point.sequence.to_be_bytes()).unwrap();
        out.write_all(&point.root).unwrap();
    }
}
