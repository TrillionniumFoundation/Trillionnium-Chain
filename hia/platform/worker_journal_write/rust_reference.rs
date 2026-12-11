//! Transport adapter. The three complete helper declarations are inserted unchanged.
use anyhow::{anyhow, ensure, Result};
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;

include_original_parent!();
include_original_check_named_file!();
include_original_atomic_write!();

fn error_code(error: anyhow::Error) -> u64 {
    if let Some(value) = error.downcast_ref::<std::io::Error>() {
        if let Some(errno) = value.raw_os_error() {
            return (1 << 32) | errno as u32 as u64;
        }
        if value.kind() == std::io::ErrorKind::InvalidInput
            && value.to_string() == "file name contained an unexpected NUL byte"
        { return (3 << 32) | 6; }
        if value.kind() == std::io::ErrorKind::WriteZero { return (3 << 32) | 12; }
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
        "worker journal path was replaced" => 3,
        "worker journal inode was replaced" => 4,
        "journal filename required" => 11,
        _ => 255,
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_atomic_write_v1(
    path: *const u8, path_length: u64, bytes: *const u8, bytes_length: u64,
) -> u64 {
    if path_length > isize::MAX as u64 || bytes_length > isize::MAX as u64
        || (path.is_null() && path_length != 0) || (bytes.is_null() && bytes_length != 0)
    { return 4 << 32; }
    let path_raw = if path_length == 0 { &[] } else {
        std::slice::from_raw_parts(path, path_length as usize)
    };
    let data = if bytes_length == 0 { &[] } else {
        std::slice::from_raw_parts(bytes, bytes_length as usize)
    };
    match atomic_write(Path::new(OsStr::from_bytes(path_raw)), data) {
        Ok(()) => 0,
        Err(error) => error_code(error),
    }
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
        if words[0] != 1 || words[3] != 0 { exit = 64; break; }
        let mut path = Vec::new();
        if path.try_reserve_exact(words[1] as usize).is_err() { exit = 71; break; }
        path.resize(words[1] as usize, 0);
        if input.read_exact(&mut path).is_err() { exit = 64; break; }
        let mut bytes = Vec::new();
        if bytes.try_reserve_exact(words[2] as usize).is_err() { exit = 71; break; }
        bytes.resize(words[2] as usize, 0);
        if input.read_exact(&mut bytes).is_err() { exit = 64; break; }
        let status = unsafe { trnm_original_journal_atomic_write_v1(
            path.as_ptr(), words[1], bytes.as_ptr(), words[2]) };
        let mut response = [0_u8; 32];
        response[..8].copy_from_slice(b"WJWRITE1");
        response[8..16].copy_from_slice(&status.to_le_bytes());
        if output.write_all(&response).and_then(|()| output.flush()).is_err() {
            exit = 71; break;
        }
    }
    std::process::exit(exit);
}
