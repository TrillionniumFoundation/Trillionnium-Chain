// Appended to the SHA-bound complete original generation module, unchanged.
// This adapter reads the original connection's actual policy and can invoke
// the original public bind_job/cancel methods for lock-wait comparison.
use std::{
    env, fs,
    io::{self, Write},
};

fn main() -> io::Result<()> {
    let mut args = env::args_os().skip(1);
    let file = args.next().unwrap();
    let event_file = args.next();
    let cfg = ConfigurationV2 {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [3; 32],
        max_records: 16,
    };
    let result = (|| -> Result<Vec<u8>> {
        let mut store = NativeGenerationStoreV2::open(Path::new(&file), cfg)?;
        if let Some(event_file) = event_file {
            match Event::try_from_slice(&fs::read(event_file)?)? {
                Event::BindJob { id, job } => store.bind_job(id, job)?,
                Event::Cancel { id, reason } => store.cancel(id, reason)?,
                _ => panic!("fixture only invokes the original bind_job or cancel interface"),
            }
        }
        let mut output = Vec::new();
        for name in ["busy_timeout", "synchronous", "trusted_schema"] {
            let value: u64 = store
                .connection
                .pragma_query_value(None, name, |row| row.get(0))?;
            output.extend(value.to_le_bytes());
        }
        let mode: String = store
            .connection
            .pragma_query_value(None, "journal_mode", |row| row.get(0))?;
        output.extend((mode.len() as u32).to_le_bytes());
        output.extend(mode.as_bytes());
        output.extend(store.journal_identity());
        let (_, count, root) = store.snapshot_with_head()?;
        output.extend(count.to_le_bytes());
        output.extend(root);
        Ok(output)
    })();
    let mut output = io::stdout().lock();
    match result {
        Ok(value) => {
            output.write_all(&[0])?;
            output.write_all(&value)?;
        }
        Err(error) => {
            output.write_all(&[1])?;
            write!(output, "{error:?}")?;
        }
    }
    Ok(())
}
