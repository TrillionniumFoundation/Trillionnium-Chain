use std::{
    env,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2,
};

fn main() -> io::Result<()> {
    let directory = env::args_os().nth(1).unwrap();
    let directory = Path::new(&directory);
    let mut out = io::stdout().lock();
    for (index, cap, style) in [(1, 1_u32, 0_u8), (2, 1, 0), (3, 256, 1), (4, 4096, 2)] {
        let path = directory.join(format!("generation-context-{index}.sqlite"));
        let configuration = ConfigurationV2 {
            network: std::array::from_fn(|i| (i as u8 ^ 0x45).wrapping_add(style)),
            parameters: std::array::from_fn(|i| (i as u8 ^ 0x83).wrapping_sub(style)),
            genesis: std::array::from_fn(|i| (i as u8 ^ 0x02).wrapping_mul(style + 1)),
            max_records: cap,
        };
        let encoded = borsh::to_vec(&configuration)?;
        assert_eq!(encoded.len(), 100);
        assert_eq!(encoded[..32], configuration.network);
        assert_eq!(encoded[32..64], configuration.parameters);
        assert_eq!(encoded[64..96], configuration.genesis);
        assert_eq!(encoded[96..], cap.to_le_bytes());

        let store = NativeGenerationStoreV2::open(&path, configuration.clone()).unwrap();
        let identity = store.journal_identity();
        let context = store.recovery_context_v3().unwrap();
        let point = store.recovery_checkpoint_v3().unwrap();
        assert_eq!(point.sequence, 1);
        drop(store);

        let reopened = NativeGenerationStoreV2::open(&path, configuration).unwrap();
        assert_eq!(reopened.journal_identity(), identity);
        assert_eq!(reopened.recovery_context_v3().unwrap(), context);
        assert_eq!(reopened.recovery_checkpoint_v3().unwrap(), point);
        out.write_all(&encoded)?;
        out.write_all(&identity)?;
        out.write_all(&context)?;
        out.write_all(&point.sequence.to_be_bytes())?;
        out.write_all(&point.root)?;
    }
    Ok(())
}
