use std::{
    env,
    io::{self, Read, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, NativeGenerationStoreV2,
};

fn main() -> io::Result<()> {
    let mut args = env::args_os().skip(1);
    let file = args.next().unwrap();
    let hold = match args.next() {
        None => false,
        Some(flag) if flag == "--hold" && args.next().is_none() => true,
        Some(_) => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "unexpected flag",
            ));
        }
    };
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
    output.write_all(&point.root)?;
    if hold {
        output.flush()?;
        let mut release = [0];
        io::stdin().read_exact(&mut release)?;
        assert_eq!(release, [1]);
        assert_eq!(store.recovery_checkpoint_v3().unwrap(), point);
    }
    Ok(())
}
