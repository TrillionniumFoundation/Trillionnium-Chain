#![allow(dead_code, unused_imports, unexpected_cfgs)]
use anyhow::Error;
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::ffi::OsString;
use std::io::{self, Read, Write};
use std::os::unix::ffi::OsStringExt;
use std::path::PathBuf;

/* ORIGINAL_TYPES */
mod worker_journal;

/* Observational wire only, after unchanged read<T> has returned a value. */
fn string(out: &mut Vec<u8>, value: &str) {
    out.extend_from_slice(&(value.len() as u64).to_le_bytes());
    out.extend_from_slice(value.as_bytes());
}
fn option_string(out: &mut Vec<u8>, value: &Option<String>) {
    match value {
        None => out.push(0),
        Some(v) => { out.push(1); string(out, v); }
    }
}
fn ack_wire(value: AckRecord) -> Vec<u8> {
    let mut out = b"WJACKO01".to_vec();
    out.extend_from_slice(&value.ts_unix_ms.to_le_bytes());
    out.extend_from_slice(&value.task_id.to_le_bytes());
    out.push(1); string(&mut out, &value.status);
    option_string(&mut out, &value.commit_tx_hash);
    option_string(&mut out, &value.reveal_tx_hash);
    option_string(&mut out, &value.reason_code);
    option_string(&mut out, &value.run_id);
    out
}
fn ingress_wire(value: MessageIngressRecord) -> Vec<u8> {
    let mut out = b"WJINGE01".to_vec();
    out.extend_from_slice(&1u64.to_le_bytes());
    string(&mut out, &value.request_id);
    out.extend_from_slice(&value.task_id.to_le_bytes());
    string(&mut out, &value.channel);
    string(&mut out, &value.user_id);
    string(&mut out, &value.session_id);
    string(&mut out, &value.text);
    string(&mut out, &value.idempotency_key);
    string(&mut out, &value.status);
    out.extend_from_slice(&value.created_at_unix_ms.to_le_bytes());
    option_string(&mut out, &value.assigned_worker);
    match value.assigned_at_unix_ms {
        None => out.push(0),
        Some(v) => { out.push(1); out.extend_from_slice(&v.to_le_bytes()); }
    }
    option_string(&mut out, &value.model_output);
    option_string(&mut out, &value.provider_request_id);
    option_string(&mut out, &value.provenance_schema_version);
    match value.llm_provenance {
        None => out.push(0),
        Some(v) => {
            out.push(1);
            option_string(&mut out, &v.provider);
            option_string(&mut out, &v.model);
            option_string(&mut out, &v.adapter);
            option_string(&mut out, &v.agent_protocol);
            option_string(&mut out, &v.compliance_profile);
        }
    }
    option_string(&mut out, &value.result_hash);
    option_string(&mut out, &value.verifier_status);
    option_string(&mut out, &value.resolution_code);
    option_string(&mut out, &value.commit_tx_hash);
    option_string(&mut out, &value.reveal_tx_hash);
    option_string(&mut out, &value.adapter_error);
    match value.reputation_delta {
        None => out.push(0),
        Some(v) => { out.push(1); out.extend_from_slice(&v.to_le_bytes()); }
    }
    out
}
fn success<T>(values: Vec<T>, encode: impl Fn(T) -> Vec<u8>) -> Vec<u8> {
    let mut out = (values.len() as u64).to_le_bytes().to_vec();
    for value in values {
        let encoded = encode(value);
        out.extend_from_slice(&(encoded.len() as u64).to_le_bytes());
        out.extend_from_slice(&encoded);
    }
    out
}
fn failure(error: Error) -> (u64, Vec<u8>) {
    let chain: Vec<String> = error.chain().map(ToString::to_string).collect();
    let observed;
    let phase;
    if let Some(value) = error.downcast_ref::<serde_json::Error>() {
        phase = 2;
        observed = json!({
            "ok": false, "phase": phase, "error_chain": chain,
            "observation": {"ok": false, "message": value.to_string(),
                "line": value.line(), "column": value.column(),
                "category": format!("{:?}", value.classify())}
        });
    } else {
        phase = 1;
        let mut valid_up_to = 0u64;
        let mut error_len = 0u64;
        let status = if let Some(value) = error.downcast_ref::<std::str::Utf8Error>() {
            valid_up_to = value.valid_up_to() as u64;
            error_len = value.error_len().unwrap_or(0) as u64;
            6u64 << 32
        } else if let Some(value) = error.downcast_ref::<io::Error>() {
            if let Some(errno) = value.raw_os_error() {
                (1u64 << 32) | errno as u64
            } else if value.kind() == io::ErrorKind::InvalidInput {
                (3u64 << 32) | 6
            } else {
                panic!("unmapped original I/O error: {error:#}");
            }
        } else if let Some(value) = error.downcast_ref::<rustix::io::Errno>() {
            (2u64 << 32) | value.raw_os_error() as u64
        } else {
            let reason = match error.to_string().as_str() {
                "worker journal requires a regular file" => 1,
                "worker journal must be owned locally and not writable by other users" => 2,
                "worker journal path was replaced" => 3,
                "worker journal inode was replaced" => 4,
                "worker journal lock deadline" => 5,
                "worker journal byte capacity" => 8,
                "incomplete worker journal record" => 9,
                "worker journal record capacity" => 10,
                other => panic!("unmapped original semantic error: {other}"),
            };
            (3u64 << 32) | reason
        };
        observed = json!({"ok": false, "phase": phase, "status": status,
            "utf8_valid_up_to": valid_up_to, "utf8_error_len": error_len,
            "error_chain": chain});
    }
    (phase, serde_json::to_vec(&observed).unwrap())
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
                Ok(0) => return Ok(()),
                Ok(1) => break,
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                _ => bad_protocol(),
            }
        }
        if input.read_exact(&mut header[1..]).is_err() { bad_protocol(); }
        let words: Vec<u64> = header.chunks_exact(8)
            .map(|bytes| u64::from_le_bytes(bytes.try_into().unwrap())).collect();
        if !matches!(words[0], 1 | 2) || words[2] != 0 || words[3] != 0 { bad_protocol(); }
        if words[1] >= i64::MAX as u64 { resource_failure(); }
        let mut raw_path = Vec::new();
        if raw_path.try_reserve_exact(words[1] as usize).is_err() { resource_failure(); }
        raw_path.resize(words[1] as usize, 0);
        if input.read_exact(&mut raw_path).is_err() { bad_protocol(); }
        let path = PathBuf::from(OsString::from_vec(raw_path));
        let (phase, payload) = if words[0] == 1 {
            match worker_journal::read::<AckRecord>(&path) {
                Ok(values) => (0, success(values, ack_wire)),
                Err(error) => failure(error),
            }
        } else {
            match worker_journal::read::<MessageIngressRecord>(&path) {
                Ok(values) => (0, success(values, ingress_wire)),
                Err(error) => failure(error),
            }
        };
        for word in [u64::from_le_bytes(*b"WJTOR01\0"), words[0], phase, payload.len() as u64] {
            output.write_all(&word.to_le_bytes())?;
        }
        output.write_all(&payload)?;
        output.flush()?;
    }
}
