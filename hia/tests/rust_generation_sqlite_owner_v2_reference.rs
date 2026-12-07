// Cold, actual original owner. This adapter implements no replay rules.
use std::{
    env,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2,
};

fn main() -> io::Result<()> {
    let mut args = env::args_os().skip(1);
    let file = args.next().unwrap();
    let max_records: u32 = args.next().unwrap().to_str().unwrap().parse().unwrap();
    let cfg = ConfigurationV2 {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [3; 32],
        max_records,
    };
    let mut output = io::stdout().lock();
    let store = match NativeGenerationStoreV2::open(Path::new(&file), cfg) {
        Ok(store) => store,
        Err(error) => {
            output.write_all(&[1])?;
            write!(output, "{error:?}")?;
            return Ok(());
        }
    };
    let point = store.recovery_checkpoint_v3().unwrap();
    output.write_all(&[0])?;
    output.write_all(&point.sequence.to_le_bytes())?;
    output.write_all(&point.root)?;
    for raw in args {
        let raw = raw.to_str().unwrap();
        assert_eq!(raw.len(), 64);
        let mut id = [0u8; 32];
        for (index, byte) in id.iter_mut().enumerate() {
            *byte = u8::from_str_radix(&raw[index * 2..index * 2 + 2], 16).unwrap();
        }
        let record = store.readback(id).unwrap();
        let flags = 1
            | (u8::from(record.dispatch_intent) << 1)
            | (u8::from(record.job.is_some()) << 2)
            | (u8::from(record.verified.is_some()) << 3)
            | (u8::from(record.failure.is_some()) << 4)
            | (u8::from(record.cancellation.is_some()) << 5)
            | (u8::from(record.settlement.is_some()) << 6)
            | (u8::from(record.historical_payment.is_some()) << 7);
        output.write_all(&id)?;
        output.write_all(&[flags])?;
    }
    Ok(())
}
