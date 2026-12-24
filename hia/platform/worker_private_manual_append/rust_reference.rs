#![allow(dead_code)]
use anyhow::{ensure, Result};
use rustix::fs::{flock, openat, FlockOperation, Mode, OFlags, CWD};
use std::ffi::OsStr;
use std::fs::{self, File};
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::sync::{Mutex, OnceLock};

include_original_MAX_LOG_BYTES!();
include_original_LOCAL_OWNER!();
include_original_append_private_manual_submission!();

// Observation-only transport. The complete original function above is inserted
// byte-for-byte, including its shared static owner and every cleanup boundary.
fn classify(error: &anyhow::Error) -> u64 {
    if let Some(error) = error.downcast_ref::<std::io::Error>() {
        let detail = match error.raw_os_error() {
            Some(value) => value as u32 as u64,
            None => match error.kind() {
                std::io::ErrorKind::WriteZero => 65536,
                std::io::ErrorKind::UnexpectedEof => 65537,
                std::io::ErrorKind::InvalidInput
                    if error.to_string() == "file name contained an unexpected NUL byte" => 65538,
                _ => panic!("unclassified complete original std IO: {error:?}"),
            },
        };
        return (1u64 << 32) | detail;
    }
    if let Some(error) = error.downcast_ref::<rustix::io::Errno>() {
        return (2u64 << 32) | error.raw_os_error() as u32 as u64;
    }
    let message = error.to_string();
    let code = match message.as_str() {
        "manual submission requires one complete JSON line" => 1,
        "private manual submission journal required" => 2,
        "manual submission length overflow" => 3,
        "manual submission journal capacity" => 4,
        "incomplete manual submission log" => 5,
        "manual submission journal replaced during append" => 6,
        "submission owner lock poisoned" => 7,
        _ => panic!("unclassified complete original domain error: {error:?}"),
    };
    (3u64 << 32) | code
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_private_manual_call_v1(
    path: *const u8, path_bytes: usize, line: *const u8, line_bytes: usize,
    message: *mut u8, message_capacity: usize,
) -> u64 {
    let path = Path::new(OsStr::from_bytes(std::slice::from_raw_parts(path, path_bytes)));
    let line = std::str::from_utf8(std::slice::from_raw_parts(line, line_bytes));
    let (status, text) = match line {
        Err(_) => ((4u64 << 32) | 2, "invalid UTF-8 line".to_owned()),
        Ok(line) => match append_private_manual_submission(path, line) {
            Ok(()) => (0, String::new()),
            Err(error) => (classify(&error), error.to_string()),
        },
    };
    assert!(message_capacity >= 8 + text.len(), "observation output is too small");
    let output = std::slice::from_raw_parts_mut(message, message_capacity);
    output[..8].copy_from_slice(&(text.len() as u64).to_le_bytes());
    output[8..8 + text.len()].copy_from_slice(text.as_bytes());
    status
}
