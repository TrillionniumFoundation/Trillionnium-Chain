use anyhow::Result;
use std::{fs::File, io::Read, path::Path};
const MAX_PROC_BYTES: u64 = 1024 * 1024;
        fn read_bounded(path: &Path) -> Result<Vec<u8>> {
            let mut bytes = Vec::new();
            File::open(path)?
                .take(MAX_PROC_BYTES + 1)
                .read_to_end(&mut bytes)?;
            anyhow::ensure!(
                bytes.len() as u64 <= MAX_PROC_BYTES,
                "worker proc input limit"
            );
            Ok(bytes)
        }

pub fn invoke(path: &Path) -> Result<Vec<u8>> { read_bounded(path) }
