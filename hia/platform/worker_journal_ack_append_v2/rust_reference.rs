#![allow(dead_code, unexpected_cfgs, unused_imports)]
use anyhow::{Error, Result};
use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::io::{self, Read, Write};
use std::os::unix::ffi::OsStringExt;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};
include_original_ack_type!();
include_original_ack_calls!();
include_observer_decode!();
mod worker_journal;
include_original_error_classifier!();
fn bad_protocol() -> ! {
    std::process::exit(64);
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut output = io::BufWriter::new(io::stdout().lock());
    loop {
        let mut header = [0u8; 32];
        match input.read_exact(&mut header[..1]) {
            Ok(()) => (),
            Err(error) if error.kind() == io::ErrorKind::UnexpectedEof => return Ok(()),
            Err(error) => return Err(error.into()),
        }
        input.read_exact(&mut header[1..])?;
        let w: Vec<u64> = header
            .chunks_exact(8)
            .map(|word| u64::from_le_bytes(word.try_into().unwrap()))
            .collect();
        if !(1..=2).contains(&w[0]) || w[3] != 0 {
            bad_protocol();
        }
        let length = w[1]
            .checked_add(w[2])
            .filter(|n| *n <= isize::MAX as u64)
            .unwrap_or_else(|| bad_protocol()) as usize;
        let mut bytes = vec![0u8; length];
        input.read_exact(&mut bytes)?;
        let split = usize::try_from(w[1])?;
        let path = PathBuf::from(OsString::from_vec(bytes[..split].to_vec()));
        let record = decode(&bytes[split..]).unwrap_or_else(|| bad_protocol());
        let lower = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis();
        // Complete retained original bodies; no second append or clock override.
        let result = append_ack(
            &path,
            record.task_id,
            &record.status,
            record.commit_tx_hash,
            record.reveal_tx_hash,
            record.reason_code,
            record.run_id,
        );
        let upper = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis();
        let mut detail = [0u64; 8];
        detail[0] = u64::from_le_bytes(*b"WJAPP01\0");
        let mut error_display = None;
        let mut error_debug = None;
        let mut error_chain = Vec::new();
        let mut utf8 = None;
        let mut json = None;
        let status = match result {
            Ok(()) => 0,
            Err(error) => {
                error_display = Some(error.to_string());
                error_debug = Some(format!("{error:?}"));
                error_chain = error.chain().map(ToString::to_string).collect();
                utf8 = error
                    .downcast_ref::<std::str::Utf8Error>()
                    .map(|value| (value.valid_up_to(), value.error_len(), value.to_string()));
                json = error.downcast_ref::<serde_json::Error>().map(|value| {
                    (
                        value.line(),
                        value.column(),
                        format!("{:?}", value.classify()),
                        value.to_string(),
                    )
                });
                classify(error, &mut detail)
            }
        };
        let observation = serde_json::json!({"status": status, "detail": detail,
            "lower_ms": lower, "upper_ms": upper, "error_display": error_display,
            "error_debug": error_debug, "error_chain": error_chain, "utf8": utf8, "json": json});
        serde_json::to_writer(&mut output, &observation)?;
        output.write_all(b"\n")?;
        output.flush()?;
    }
}
