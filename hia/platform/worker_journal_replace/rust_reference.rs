//! Exact extracted original replace and required declarations; ordinary
//! framed transport supplies typed records and records the original result.
use anyhow::{anyhow, ensure, Result};
use serde::{Deserialize, Serialize};
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;

include_original_MessageIngressRecord!();
include_original_LlmProvenanceRecord!();
include_original_MAX_LOG_BYTES!();
include_original_MAX_LOG_RECORDS!();
include_original_parent!();
include_original_open_regular!();
include_original_try_lock!();
include_original_lock_for_io!();
include_original_check_named_file!();
include_original_read_locked!();
include_original_read_raw!();
include_original_encode!();
include_original_replace!();
include_original_lock_snapshot!();
include_original_atomic_write!();

struct Wire<'a> { bytes: &'a [u8], position: usize }
impl<'a> Wire<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8]> {
        let end = self.position.checked_add(length).ok_or_else(|| anyhow!("wire extent"))?;
        let value = self.bytes.get(self.position..end).ok_or_else(|| anyhow!("wire extent"))?;
        self.position = end;
        Ok(value)
    }
    fn u64(&mut self) -> Result<u64> { Ok(u64::from_le_bytes(self.take(8)?.try_into()?)) }
    fn u128(&mut self) -> Result<u128> { Ok(u128::from_le_bytes(self.take(16)?.try_into()?)) }
    fn i32(&mut self) -> Result<i32> { Ok(i32::from_le_bytes(self.take(4)?.try_into()?)) }
    fn string(&mut self) -> Result<String> {
        let size = usize::try_from(self.u64()?)?;
        Ok(std::str::from_utf8(self.take(size)?)?.to_owned())
    }
    fn option<T>(&mut self, read: fn(&mut Self) -> Result<T>) -> Result<Option<T>> {
        match self.take(1)?[0] {
            0 => Ok(None), 1 => Ok(Some(read(self)?)), _ => Err(anyhow!("wire option tag")),
        }
    }
    fn provenance(&mut self) -> Result<LlmProvenanceRecord> {
        Ok(LlmProvenanceRecord {
            provider: self.option(Self::string)?,
            model: self.option(Self::string)?,
            adapter: self.option(Self::string)?,
            agent_protocol: self.option(Self::string)?,
            compliance_profile: self.option(Self::string)?,
        })
    }
    fn record(&mut self) -> Result<MessageIngressRecord> {
        Ok(MessageIngressRecord {
            request_id: self.string()?, task_id: self.u64()?,
            channel: self.string()?, user_id: self.string()?, session_id: self.string()?,
            text: self.string()?, idempotency_key: self.string()?, status: self.string()?,
            created_at_unix_ms: self.u128()?, assigned_worker: self.option(Self::string)?,
            assigned_at_unix_ms: self.option(Self::u128)?, model_output: self.option(Self::string)?,
            provider_request_id: self.option(Self::string)?,
            provenance_schema_version: self.option(Self::string)?,
            llm_provenance: self.option(Self::provenance)?, result_hash: self.option(Self::string)?,
            verifier_status: self.option(Self::string)?, resolution_code: self.option(Self::string)?,
            commit_tx_hash: self.option(Self::string)?, reveal_tx_hash: self.option(Self::string)?,
            adapter_error: self.option(Self::string)?, reputation_delta: self.option(Self::i32)?,
        })
    }
}

fn error_code(error: &anyhow::Error, words: &mut [u64; 10]) -> u64 {
    if let Some(value) = error.downcast_ref::<std::str::Utf8Error>() {
        words[3] = value.valid_up_to() as u64;
        words[4] = value.error_len().map_or(0, |size| size as u64);
        return 6 << 32;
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
        "worker journal byte capacity" => 8,
        "incomplete worker journal record" => 9,
        "worker journal record capacity" => 10,
        "journal filename required" => 11,
        "ingress snapshot changed; reload before retry" => 15,
        _ => 255,
    }
}

fn main() -> Result<()> {
    if std::env::args_os().count() != 1 { std::process::exit(64); }
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    loop {
        let mut request = [0_u8; 32];
        match input.read(&mut request[..1]) {
            Ok(0) => break,
            Ok(1) => (),
            _ => std::process::exit(64),
        }
        if input.read_exact(&mut request[1..]).is_err() { std::process::exit(64); }
        let header: Vec<u64> = request.chunks_exact(8)
            .map(|part| u64::from_le_bytes(part.try_into().unwrap())).collect();
        if header[0] != 1 || header[3] != 0 { std::process::exit(64); }
        let mut path = Vec::new();
        let mut data = Vec::new();
        if header[1] > isize::MAX as u64 || header[2] > isize::MAX as u64
            || path.try_reserve_exact(header[1] as usize).is_err()
            || data.try_reserve_exact(header[2] as usize).is_err() { std::process::exit(71); }
        path.resize(header[1] as usize, 0);
        data.resize(header[2] as usize, 0);
        let mut expected = [0_u8; 32];
        if input.read_exact(&mut path).is_err() || input.read_exact(&mut data).is_err()
            || input.read_exact(&mut expected).is_err() { std::process::exit(64); }
        let mut wire = Wire { bytes: &data, position: 0 };
        ensure!(wire.take(8)? == b"WJINGE01", "wire magic");
        let count = wire.u64()?;
        let mut records = Vec::new();
        for _ in 0..count { records.push(wire.record()?); }
        ensure!(wire.position == wire.bytes.len(), "wire trailing bytes");
        let mut words = [0_u64; 10];
        words[0] = 0x0031_4c50_524a_5754;
        let status = match replace(Path::new(OsStr::from_bytes(&path)), &records, expected) {
            Ok(()) => 0,
            Err(error) => {
                eprintln!("original: {error:#}");
                error_code(&error, &mut words)
            }
        };
        output.write_all(&0x0031_4e50_4c52_4a57_u64.to_le_bytes())?;
        output.write_all(&status.to_le_bytes())?;
        for word in words { output.write_all(&word.to_le_bytes())?; }
        output.flush()?;
    }
    Ok(())
}
