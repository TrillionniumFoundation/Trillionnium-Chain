#![allow(dead_code, unexpected_cfgs)]
use anyhow::Error;
use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::io::{self, Read, Write};
use std::os::unix::ffi::OsStringExt;
use std::path::PathBuf;

// WORKER_STATE_DECLARATION
mod worker_journal;

const NORMAL_MAGIC: u64 = 0x0031304e50414a57;
const RESULT_MAGIC: u64 = 0x0031305050414a57;
fn json_reason(error: &serde_json::Error) -> u64 {
    let text = error.to_string();
    let message = text.rsplit_once(" at line ").expect("original JSON position").0;
    let messages = [
        "EOF while parsing a list", "EOF while parsing an object",
        "EOF while parsing a string", "EOF while parsing a value",
        "expected `:`", "expected `,` or `]`", "expected `,` or `}`",
        "expected ident", "expected value", "expected `\"`", "invalid escape",
        "invalid number", "number out of range", "invalid unicode code point",
        "control character (\\u0000-\\u001F) found while parsing a string",
        "key must be a string", "invalid value: expected key to be a number in quotes",
        "float key must be finite (got NaN or +/-inf)",
        "lone leading surrogate in hex escape", "trailing comma",
        "trailing characters", "unexpected end of hex escape",
        "recursion limit exceeded",
    ];
    messages.iter().position(|candidate| *candidate == message)
        .map(|index| index as u64 + 1).unwrap_or_else(|| panic!("unmapped JSON: {text}"))
}
fn classify(error: Error, out: &mut [u64; 8]) -> u64 {
    let text = format!("{error:#}");
    let status;
    if let Some(value) = error.downcast_ref::<serde_json::Error>() {
        let reason = json_reason(value);
        out[1] = value.line() as u64;
        out[2] = value.column() as u64;
        out[3] = match value.classify() {
            serde_json::error::Category::Syntax => 1,
            serde_json::error::Category::Data => 2,
            serde_json::error::Category::Eof => 3,
            serde_json::error::Category::Io => 4,
        };
        out[4] = reason;
        out[5] = if error.chain().any(|cause| cause.to_string() == "invalid worker journal record") { 2 } else { 1 };
        status = (9u64 << 32) | reason;
    } else if let Some(value) = error.downcast_ref::<std::str::Utf8Error>() {
        out[6] = value.valid_up_to() as u64;
        out[7] = value.error_len().unwrap_or(0) as u64;
        status = 6u64 << 32;
    } else if let Some(value) = error.downcast_ref::<io::Error>() {
        status = if let Some(errno) = value.raw_os_error() {
            (1u64 << 32) | errno as u64
        } else if value.kind() == io::ErrorKind::WriteZero {
            (1u64 << 32) | 0x10000
        } else if value.kind() == io::ErrorKind::InvalidInput {
            (3u64 << 32) | 6
        } else {
            panic!("unmapped original std::io error: {text}");
        };
    } else if let Some(value) = error.downcast_ref::<rustix::io::Errno>() {
        status = (2u64 << 32) | value.raw_os_error() as u64;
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
            "one complete JSON record is required" => 11,
            "worker journal length overflow" => 12,
            other => panic!("unmapped original semantic error: {other}"),
        };
        status = (3u64 << 32) | reason;
    }
    eprintln!("{}", serde_json::json!({"original_error": text, "status": status, "detail": out}));
    status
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
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                _ => bad_protocol(),
            }
        }
        if input.read_exact(&mut header[1..]).is_err() { bad_protocol(); }
        let words: Vec<u64> = header.chunks_exact(8)
            .map(|raw| u64::from_le_bytes(raw.try_into().unwrap())).collect();
        if words[0] != 1 || words[3] != 0 { bad_protocol(); }
        if words[1] > i64::MAX as u64 || words[2] > i64::MAX as u64 { resource_failure(); }
        let length = words[1].checked_add(words[2]).filter(|n| *n < i64::MAX as u64)
            .unwrap_or_else(|| resource_failure()) as usize;
        let mut bytes = Vec::new();
        if bytes.try_reserve_exact(length).is_err() { resource_failure(); }
        bytes.resize(length, 0);
        if input.read_exact(&mut bytes).is_err() { bad_protocol(); }
        let path_length = words[1] as usize;
        let path = PathBuf::from(OsString::from_vec(bytes[..path_length].to_vec()));
        let line = std::str::from_utf8(&bytes[path_length..]).unwrap_or_else(|_| bad_protocol());
        let mut result = [0u64; 8];
        result[0] = RESULT_MAGIC;
        let status = match worker_journal::append(&path, line) {
            Ok(()) => 0,
            Err(error) => classify(error, &mut result),
        };
        for word in [NORMAL_MAGIC, status].iter().chain(result.iter()) {
            output.write_all(&word.to_le_bytes())?;
        }
        output.flush()?;
    }
}
