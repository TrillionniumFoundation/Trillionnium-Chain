#![allow(dead_code, unused_imports, unexpected_cfgs)]
use anyhow::{Error, Result};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::collections::HashSet;
use std::io::{self, Write};
use std::path::{Path, PathBuf};

/* ORIGINAL_TYPES */
mod worker_journal;
/* ORIGINAL_FUNCTIONS */
/* OBSERVATIONAL_FAILURE */

fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1);
    let path = PathBuf::from(args.next().expect("path"));
    let queries: Vec<u64> = args.map(|arg| arg.into_string().unwrap().parse().unwrap()).collect();
    let result = load_acked(&path);
    match result {
        Ok(set) => {
            // Sort only for deterministic observational transport. The unchanged
            // Rust HashSet operation above owns all business set semantics.
            let mut values: Vec<u64> = set.into_iter().collect();
            values.sort_unstable();
            let members = queries.iter().map(|q| is_task_acked(&path, *q)).collect::<Result<Vec<_>>>()?;
            serde_json::to_writer(io::stdout().lock(), &json!({"ok": true, "values": values, "members": members}))?;
        }
        Err(error) => {
            let (_, observed) = failure(error);
            io::stdout().lock().write_all(&observed)?;
        }
    }
    Ok(())
}
