//! Observation only. Eight complete original functions and the exact derived
//! WorkerState declaration are inserted unchanged by the source-bound builder.
use anyhow::{anyhow, ensure, Result};
use serde::{Deserialize, Serialize};
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;

include_original_WorkerState!();
include_original_parent!();
include_original_open_regular!();
include_original_try_lock!();
include_original_lock_for_io!();
include_original_check_named_file!();
include_original_lock_snapshot!();
include_original_atomic_write!();
include_original_next_task_id!();

// Numeric transport diagnostics only. The complete original error is also
// available through the separate retained diagnostic observer. This adapter
// does not provide a second JSON parser or modify a business operation.
fn json_error(error: &serde_json::Error, words: &mut [u64; 10]) -> u64 {
    words[2] = error.line() as u64;
    words[3] = error.column() as u64;
    words[4] = match error.classify() {
        serde_json::error::Category::Syntax => 1,
        serde_json::error::Category::Data => 2,
        serde_json::error::Category::Eof => 3,
        serde_json::error::Category::Io => 4,
    };
    let full = error.to_string();
    let text = full.rsplit_once(" at line ").map_or(full.as_str(), |(message, _)| message);
    let code = match text {
        "EOF while parsing a list" => 1,
        "EOF while parsing an object" => 2,
        "EOF while parsing a string" => 3,
        "EOF while parsing a value" => 4,
        "expected `:`" => 5,
        "expected `,` or `]`" => 6,
        "expected `,` or `}`" => 7,
        "expected ident" => 8,
        "expected value" => 9,
        "invalid escape" => 10,
        "invalid number" => 11,
        "number out of range" => 12,
        "invalid unicode code point" => 13,
        "control character (\\u0000-\\u001F) found while parsing a string" => 14,
        "key must be a string" => 15,
        "lone leading surrogate in hex escape" => 16,
        "trailing comma" => 17,
        "trailing characters" => 18,
        "unexpected end of hex escape" => 19,
        "missing field `last_task_id`" => 40,
        "duplicate field `last_task_id`" => 41,
        "invalid length 0, expected struct WorkerState with 1 element" => 42,
        _ if text.starts_with("invalid type: ") && text.ends_with(", expected struct WorkerState") => 43,
        _ if text.starts_with("invalid type: ") && text.ends_with(", expected u64") => 44,
        _ if text.starts_with("invalid value: ") && text.ends_with(", expected u64") => 45,
        _ => 255,
    };
    words[5] = code;
    (9 << 32) | code
}

fn error_code(error: anyhow::Error, words: &mut [u64; 10]) -> u64 {
    if let Some(value) = error.downcast_ref::<serde_json::Error>() {
        return json_error(value, words);
    }
    if let Some(value) = error.downcast_ref::<std::io::Error>() {
        if let Some(errno) = value.raw_os_error() { return (1 << 32) | errno as u32 as u64; }
        if value.kind() == std::io::ErrorKind::InvalidInput
            && value.to_string() == "file name contained an unexpected NUL byte"
        { return (3 << 32) | 6; }
        if value.kind() == std::io::ErrorKind::WriteZero { return (3 << 32) | 12; }
    }
    if let Some(value) = error.downcast_ref::<rustix::io::Errno>() {
        return (2 << 32) | value.raw_os_error() as u32 as u64;
    }
    let text = error.to_string();
    if let Some(raw) = text.strip_prefix("snapshot entropy: OS Error: ") {
        if let Ok(errno) = raw.parse::<u32>() {
            if errno > 0 && errno <= i32::MAX as u32 { return (7 << 32) | u64::from(errno); }
        }
    }
    for (code, value) in [(65537_u64, getrandom::Error::ERRNO_NOT_POSITIVE),
                          (65538, getrandom::Error::UNEXPECTED)] {
        if text == format!("snapshot entropy: {value}") { return (8 << 32) | code; }
    }
    (3 << 32) | match text.as_str() {
        "worker journal requires a regular file" => 1,
        "worker journal must be owned locally and not writable by other users" => 2,
        "worker journal path was replaced" => 3,
        "worker journal inode was replaced" => 4,
        "worker journal lock deadline" => 5,
        "journal filename required" => 11,
        "worker task state byte capacity" => 13,
        "worker task identity exhausted" => 14,
        _ => 255,
    }
}

fn admitted(input: *const u8, length: u64, output: *mut u64) -> bool {
    let (input_start, output_start) = (input as usize, output as usize);
    if output.is_null() || length > isize::MAX as u64 { return false; }
    let Some(output_end) = output_start.checked_add(80) else { return false; };
    if length == 0 { return true; }
    if input.is_null() { return false; }
    let Some(input_end) = input_start.checked_add(length as usize) else { return false; };
    input_start >= output_end || output_start >= input_end
}

unsafe fn raw_span<'a>(input: *const u8, length: u64) -> &'a [u8] {
    if length == 0 { &[] } else { std::slice::from_raw_parts(input, length as usize) }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_next_task_id_v1(
    path: *const u8, length: u64, output: *mut u64,
) -> u64 {
    if !admitted(path, length, output) { return 4 << 32; }
    let mut words = [0_u64; 10];
    words[0] = u64::from_le_bytes(*b"WJNEXT1\0");
    let status = match next_task_id(Path::new(OsStr::from_bytes(raw_span(path, length)))) {
        Ok(value) => { words[1] = value; 0 }
        Err(error) => error_code(error, &mut words),
    };
    std::ptr::copy_nonoverlapping(words.as_ptr(), output, words.len());
    status
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_worker_state_parse_v1(
    bytes: *const u8, length: u64, output: *mut u64, scratch: *mut u8, capacity: u64,
) -> u64 {
    if !admitted(bytes, length, output) || capacity < length
        || (length != 0 && scratch.is_null()) { return 4 << 32; }
    if length != 0 {
        let Some(end) = (scratch as usize).checked_add(length as usize) else { return 4 << 32; };
        let start = scratch as usize;
        let input = bytes as usize;
        let result = output as usize;
        if !(start >= input + length as usize || input >= end)
            || !(start >= result + 80 || result >= end) { return 4 << 32; }
    }
    let mut words = [0_u64; 10];
    words[0] = u64::from_le_bytes(*b"WJSTATE1");
    let status = match serde_json::from_slice::<WorkerState>(raw_span(bytes, length)) {
        Ok(value) => { words[1] = value.last_task_id; 0 }
        Err(error) => json_error(&error, &mut words),
    };
    std::ptr::copy_nonoverlapping(words.as_ptr(), output, words.len());
    status
}

// A separate observation entry retains the real original diagnostic text.
// This does not replace any original operation or participate in the product.
#[no_mangle]
pub unsafe extern "C" fn trnm_original_worker_state_diagnostic_v1(
    bytes: *const u8, length: u64, output: *mut u8, capacity: u64,
) -> u64 {
    if length > isize::MAX as u64 || (bytes.is_null() && length != 0) {
        return u64::MAX;
    }
    let value = match serde_json::from_slice::<WorkerState>(raw_span(bytes, length)) {
        Ok(state) => serde_json::json!({"ok": true, "last_task_id": state.last_task_id}),
        Err(error) => serde_json::json!({"ok": false, "category": format!("{:?}", error.classify()),
            "line": error.line(), "column": error.column(), "message": error.to_string()}),
    };
    let encoded = serde_json::to_vec(&value).expect("inert diagnostic serialization");
    if capacity >= encoded.len() as u64 && !output.is_null() {
        std::ptr::copy_nonoverlapping(encoded.as_ptr(), output, encoded.len());
    }
    encoded.len() as u64
}

#[allow(dead_code)]
fn main() {
    if std::env::args_os().count() != 1 { std::process::exit(64); }
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut exit = 0;
    loop {
        let mut request = [0_u8; 32];
        match input.read(&mut request[..1]) {
            Ok(0) => break,
            Ok(1) => (),
            _ => { exit = 64; break; }
        }
        if input.read_exact(&mut request[1..]).is_err() { exit = 64; break; }
        let words: Vec<u64> = request.chunks_exact(8)
            .map(|part| u64::from_le_bytes(part.try_into().unwrap())).collect();
        if !(1..=2).contains(&words[0]) || words[2] != 0 || words[3] != 0 { exit = 64; break; }
        let mut bytes = Vec::new();
        if bytes.try_reserve_exact(words[1] as usize).is_err() { exit = 71; break; }
        bytes.resize(words[1] as usize, 0);
        if input.read_exact(&mut bytes).is_err() { exit = 64; break; }
        let mut result = [0_u64; 10];
        let status = if words[0] == 1 {
            unsafe { trnm_original_journal_next_task_id_v1(bytes.as_ptr(), words[1], result.as_mut_ptr()) }
        } else {
            let mut scratch = Vec::new();
            if scratch.try_reserve_exact(bytes.len()).is_err() { exit = 71; break; }
            scratch.resize(bytes.len(), 0);
            unsafe { trnm_original_worker_state_parse_v1(bytes.as_ptr(), words[1], result.as_mut_ptr(),
                                                        scratch.as_mut_ptr(), words[1]) }
        };
        // Six source-observable result words. Native-only token diagnostics are
        // confined to the callable interface and checked separately.
        let mut response = Vec::from(*b"WJNORM01");
        response.extend(status.to_le_bytes());
        for word in &result[..6] { response.extend(word.to_le_bytes()); }
        if output.write_all(&response).and_then(|()| output.flush()).is_err() { exit = 71; break; }
    }
    std::process::exit(exit);
}
