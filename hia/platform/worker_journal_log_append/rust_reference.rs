#![allow(dead_code, unexpected_cfgs, unused_imports)]
use anyhow::{Error, Result};
use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::io::{self, Read, Write};
use std::os::unix::ffi::OsStringExt;
use std::path::{Path, PathBuf};

include_original_worker_types!();
include_original_append_calls!();
mod worker_journal;
include_original_error_classifier!();

enum Record { Event(WorkerEvent), Progress(ProgressRecord) }
fn record(raw: &[u8], kind: u64) -> Option<Record> {
    if raw.len() < 256 || &raw[..8] != b"WJLOGR01" { return None; }
    let w: Vec<u64> = raw[..256].chunks_exact(8)
        .map(|x| u64::from_le_bytes(x.try_into().unwrap())).collect();
    if w[1] != raw.len() as u64 || w[2] != kind || w[28] != (raw.len()-256) as u64
        || (7..12).chain(29..32).any(|i| w[i] != 0) { return None; }
    let count = match kind { 1 => 4, 2 => 3, _ => return None };
    if w[15] != (1u64 << count)-1 || w[5] != 0 || w[6] != 0 { return None; }
    if (kind == 1 && (w[3] > u32::MAX as u64 || w[4] > u32::MAX as u64))
        || (kind == 2 && (w[3] != 0 || w[4] != 0)) { return None; }
    let arena = &raw[256..];
    let mut total = 0u64;
    let mut values: [String; 4] = std::array::from_fn(|_| String::new());
    for i in 0..6 {
        let start = w[16+2*i]; let size = w[17+2*i];
        if i >= count { if start != 0 || size != 0 { return None; } continue; }
        if start > arena.len() as u64 || size > arena.len() as u64-start { return None; }
        total = total.checked_add(size)?;
        if total > arena.len() as u64 { return None; }
        values[i] = std::str::from_utf8(&arena[start as usize..(start+size) as usize]).ok()?.to_owned();
    }
    if total != arena.len() as u64 { return None; }
    for i in 0..6 {
        for j in i+1..6 {
            let a=w[16+2*i]; let an=w[17+2*i]; let b=w[16+2*j]; let bn=w[17+2*j];
            if an != 0 && bn != 0 && a < b+bn && b < a+an { return None; }
        }
    }
    let ts_unix_ms = (w[12] as u128) | ((w[13] as u128)<<64);
    let task_id = w[14];
    Some(if kind == 1 {
        Record::Event(WorkerEvent { ts_unix_ms, run_id: std::mem::take(&mut values[0]),
            event_type: std::mem::take(&mut values[1]), task_id, status: std::mem::take(&mut values[2]),
            reason_code: std::mem::take(&mut values[3]), commit_rc: w[3] as u32 as i32,
            reveal_rc: w[4] as u32 as i32 })
    } else {
        Record::Progress(ProgressRecord { ts_unix_ms, run_id: std::mem::take(&mut values[0]),
            task_id, state: std::mem::take(&mut values[1]), note: std::mem::take(&mut values[2]) })
    })
}
fn bad_protocol() -> ! { std::process::exit(64); }
fn resource_failure() -> ! { std::process::exit(71); }
fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args_os().count() != 1 { bad_protocol(); }
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut output = io::BufWriter::new(io::stdout().lock());
    loop {
        let mut header = [0u8; 32];
        loop {
            match input.read(&mut header[..1]) {
                Ok(0) => return Ok(()), Ok(1) => break,
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                _ => bad_protocol(),
            }
        }
        if input.read_exact(&mut header[1..]).is_err() { bad_protocol(); }
        let w: Vec<u64> = header.chunks_exact(8)
            .map(|x| u64::from_le_bytes(x.try_into().unwrap())).collect();
        if !matches!(w[0], 1|2) || w[3] != 0 { bad_protocol(); }
        if w[1] > i64::MAX as u64 || w[2] > i64::MAX as u64 { resource_failure(); }
        let length = w[1].checked_add(w[2]).filter(|n| *n < i64::MAX as u64)
            .unwrap_or_else(|| resource_failure()) as usize;
        let mut bytes = Vec::new();
        if bytes.try_reserve_exact(length).is_err() { resource_failure(); }
        bytes.resize(length, 0);
        if input.read_exact(&mut bytes).is_err() { bad_protocol(); }
        let path_length = w[1] as usize;
        let path = PathBuf::from(OsString::from_vec(bytes[..path_length].to_vec()));
        let mut result = [0u64; 12];
        result[0] = u64::from_le_bytes(*b"WJLAP01\0");
        result[1] = 1;
        let mut status = (10u64 << 32) | 102;
        match record(&bytes[path_length..], w[0]) {
            None => result[3] = 102,
            Some(value) => {
                // These are the complete unchanged active original functions.
                // Observational serialization occurs after their result, solely
                // to expose the exact size in the private comparison response.
                let (outcome, size) = match value {
                    Record::Event(event) => {
                        let outcome = append_event(&path, &event);
                        (outcome, serde_json::to_string(&event)?.len())
                    },
                    Record::Progress(progress) => {
                        let outcome = append_progress(&path, &progress);
                        (outcome, serde_json::to_string(&progress)?.len())
                    },
                };
                result[1] = 2; result[2] = size as u64;
                let mut detail = [0u64; 8];
                detail[0] = u64::from_le_bytes(*b"WJAPP01\0");
                status = match outcome { Ok(()) => 0, Err(error) => classify(error, &mut detail) };
                result[4..].copy_from_slice(&detail);
            },
        }
        for word in [u64::from_le_bytes(*b"WJLPN01\0"), status].iter().chain(result.iter()) {
            output.write_all(&word.to_le_bytes())?;
        }
        output.flush()?;
    }
}
