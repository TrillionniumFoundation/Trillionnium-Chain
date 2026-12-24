// Test entry appended to the exact retained journal loader. The disposable
// fixture files are opened read-only, never as a live Generation owner.
use std::{
    env,
    io::{self, Write},
    path::Path,
};

fn main() -> io::Result<()> {
    let config = ConfigurationV2 {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [3; 32],
        max_records: 16,
    };
    let mut args = env::args_os().skip(1);
    let mut out = io::stdout().lock();
    while let Some(path) = args.next() {
        let hex = args.next().unwrap();
        let hex = hex.to_str().unwrap();
        let mut journal = [0; 32];
        for (i, byte) in journal.iter_mut().enumerate() {
            *byte = u8::from_str_radix(&hex[i * 2..i * 2 + 2], 16).unwrap();
        }
        let connection = Connection::open_with_flags(
            Path::new(&path),
            rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
        )
        .unwrap();
        let tx = connection.unchecked_transaction().unwrap();
        let result = load(&tx, &config, journal, None);
        let status: u32 = match &result {
            Ok(_) => 0,
            Err(NativeBudgetErrorV1::Invalid("GENERATION_JOURNAL_IDENTITY")) => 1,
            Err(NativeBudgetErrorV1::Invalid("GENERATION_JOURNAL_ROOT_SIZE")) => 2,
            Err(NativeBudgetErrorV1::Invalid("GENERATION_STORE_CONFIGURATION")) => 3,
            Err(NativeBudgetErrorV1::Invalid("GENERATION_JOURNAL_HEAD")) => 4,
            Err(other) => panic!("unexpected Rust load refusal: {other:?}"),
        };
        tx.commit().unwrap();
        out.write_all(&status.to_le_bytes())?;
        if let Ok((_, sequence, root)) = result {
            out.write_all(&sequence.to_le_bytes())?;
            out.write_all(&root)?;
        }
    }
    Ok(())
}
