//! Ordinary Worker ownership conversion for the version 3 native ingress read.
//!
//! The native owner performs the actual file read, complete JSON decoding, and
//! raw-byte digest. This module copies its validated typed fields into the
//! unchanged Worker DTOs. It never opens the journal, reparses its JSON, or
//! computes a substitute digest. Saving remains with the existing CAS owner.
//!
//! Genuine original UTF-8 and Serde errors are constructed while their actual
//! native failure is borrowed, then survive its checked release. Native
//! allocation, protection, release, and panic/unwind equivalence is not claimed.

use super::{rust_boundary, serde_error, utf8_error};
use crate::{IngressSnapshot, LlmProvenanceRecord, MessageIngressRecord};
use anyhow::{anyhow, Result};
use std::path::Path;

const DECODER_HEADER_BYTES: usize = 256;

fn invalid() -> anyhow::Error {
    anyhow!("invalid native Worker ingress snapshot output")
}

struct Wire<'a> {
    bytes: &'a [u8],
    cursor: usize,
}

impl<'a> Wire<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8]> {
        let end = self.cursor.checked_add(count).ok_or_else(invalid)?;
        let value = self.bytes.get(self.cursor..end).ok_or_else(invalid)?;
        self.cursor = end;
        Ok(value)
    }

    fn u64(&mut self) -> Result<u64> {
        Ok(u64::from_le_bytes(
            self.take(8)?.try_into().map_err(|_| invalid())?,
        ))
    }

    fn u128(&mut self) -> Result<u128> {
        Ok(u128::from_le_bytes(
            self.take(16)?.try_into().map_err(|_| invalid())?,
        ))
    }

    fn i32(&mut self) -> Result<i32> {
        Ok(i32::from_le_bytes(
            self.take(4)?.try_into().map_err(|_| invalid())?,
        ))
    }

    fn string(&mut self) -> Result<String> {
        let count = usize::try_from(self.u64()?).map_err(|_| invalid())?;
        Ok(std::str::from_utf8(self.take(count)?)
            .map_err(|_| invalid())?
            .to_owned())
    }

    fn option<T>(&mut self, read: impl FnOnce(&mut Self) -> Result<T>) -> Result<Option<T>> {
        match self.take(1)?[0] {
            0 => Ok(None),
            1 => Ok(Some(read(self)?)),
            _ => Err(invalid()),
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
            request_id: self.string()?,
            task_id: self.u64()?,
            channel: self.string()?,
            user_id: self.string()?,
            session_id: self.string()?,
            text: self.string()?,
            idempotency_key: self.string()?,
            status: self.string()?,
            created_at_unix_ms: self.u128()?,
            assigned_worker: self.option(Self::string)?,
            assigned_at_unix_ms: self.option(Self::u128)?,
            model_output: self.option(Self::string)?,
            provider_request_id: self.option(Self::string)?,
            provenance_schema_version: self.option(Self::string)?,
            llm_provenance: self.option(Self::provenance)?,
            result_hash: self.option(Self::string)?,
            verifier_status: self.option(Self::string)?,
            resolution_code: self.option(Self::string)?,
            commit_tx_hash: self.option(Self::string)?,
            reveal_tx_hash: self.option(Self::string)?,
            adapter_error: self.option(Self::string)?,
            reputation_delta: self.option(Self::i32)?,
        })
    }
}

fn record(encoded: &[u8]) -> Result<MessageIngressRecord> {
    let header = encoded.get(..DECODER_HEADER_BYTES).ok_or_else(invalid)?;
    let mut words = [0_u64; 32];
    for (word, bytes) in words.iter_mut().zip(header.chunks_exact(8)) {
        *word = u64::from_le_bytes(bytes.try_into().map_err(|_| invalid())?);
    }
    let payload = &encoded[DECODER_HEADER_BYTES..];
    if words[0] != u64::from_le_bytes(*b"WJINGD01")
        || words[1] != encoded.len() as u64
        || words[2..10].iter().any(|word| *word != 0)
        || words[10] != u64::MAX
        || words[11] != 0
        || words[12] != DECODER_HEADER_BYTES as u64
        || words[13] != payload.len() as u64
        || words[14] != 1
        || words[15..].iter().any(|word| *word != 0)
    {
        return Err(invalid());
    }
    let mut wire = Wire {
        bytes: payload,
        cursor: 0,
    };
    if wire.take(8)? != b"WJINGE01" || wire.u64()? != 1 {
        return Err(invalid());
    }
    let result = wire.record()?;
    if wire.cursor != payload.len() {
        return Err(invalid());
    }
    Ok(result)
}

/// Copy complete DTOs and the digest from one live, immutable native snapshot.
/// The returned value owns all strings and retains no native or path loan.
pub(crate) fn from_snapshot(snapshot: &rust_boundary::Snapshot) -> Result<IngressSnapshot> {
    let metadata = snapshot.metadata()?;
    let count = usize::try_from(metadata.record_count).map_err(|_| invalid())?;
    let digest = snapshot.digest()?;
    let mut records = Vec::with_capacity(count);
    let mut previous_line = 0;
    let mut previous_end = 0;
    for index in 0..metadata.record_count {
        let source = snapshot.record(index)?;
        let end = source
            .raw_offset
            .checked_add(source.raw_length)
            .ok_or_else(invalid)?;
        let maximum_encoded = source.raw_length.checked_add(2048).ok_or_else(invalid)?;
        if source.physical_line <= previous_line
            || source.physical_line > metadata.physical_lines
            || source.raw_length == 0
            || end >= metadata.raw_bytes
            || (index != 0 && source.raw_offset <= previous_end)
            || source.encoded.len() as u64 > maximum_encoded
        {
            return Err(invalid());
        }
        records.push(record(source.encoded)?);
        previous_line = source.physical_line;
        previous_end = end;
    }
    Ok(IngressSnapshot { records, digest })
}

fn original_failure(failure: &rust_boundary::Rejected) -> Result<anyhow::Error> {
    let status = failure.status();
    let code = status as u32;
    Ok(match status >> 32 {
        1 => std::io::Error::from_raw_os_error(code as i32).into(),
        2 => rustix::io::Errno::from_raw_os_error(code as i32).into(),
        3 => match code {
            1 => anyhow!("worker journal requires a regular file"),
            2 => anyhow!("worker journal must be owned locally and not writable by other users"),
            3 => anyhow!("worker journal path was replaced"),
            4 => anyhow!("worker journal inode was replaced"),
            5 => anyhow!("worker journal lock deadline"),
            6 => {
                // The original pinned std implementation returns its fixed
                // NUL_ERR before calling the filesystem. Recover that exact
                // public error representation without using a journal path.
                std::fs::metadata("\0")
                    .expect_err("the fixed NUL diagnostic cannot name a file")
                    .into()
            }
            8 => anyhow!("worker journal byte capacity"),
            9 => anyhow!("incomplete worker journal record"),
            10 => anyhow!("worker journal record capacity"),
            _ => return Err(rust_boundary::BoundaryError::Native(status).into()),
        },
        5 => anyhow!(
            "native Worker ingress allocation failed: {}",
            std::io::Error::from_raw_os_error(code as i32)
        ),
        6 if code == 0 => {
            let loan = failure.utf8_failure().ok_or_else(invalid)?;
            utf8_error::original_journal_error(&loan)?
        }
        9 => {
            let loan = failure.diagnostic().ok_or_else(invalid)?;
            serde_error::original_journal_error(&loan)?
        }
        _ => return Err(rust_boundary::BoundaryError::Native(status).into()),
    })
}

fn after_release<T>(
    result: Result<T>,
    released: std::result::Result<(), rust_boundary::BoundaryError>,
) -> Result<T> {
    match (result, released) {
        (result, Ok(())) => result,
        (Ok(_), Err(release)) => {
            Err(anyhow::Error::new(release).context("native Worker ingress release refused"))
        }
        (Err(error), Err(release)) => {
            // This unqualified cleanup-failure case keeps the original
            // concrete error in the source chain and reports the refusal.
            Err(error.context(format!("native Worker ingress release refused: {release}")))
        }
    }
}

/// Select the actual native read once. Every failure stays a failure; neither
/// the original journal reader nor another source path is used as a fallback.
pub(crate) fn load(path: &Path) -> Result<IngressSnapshot> {
    match rust_boundary::read(path)? {
        rust_boundary::ReadOutcome::Snapshot(mut snapshot) => {
            let result = from_snapshot(&snapshot);
            after_release(result, snapshot.try_release())
        }
        rust_boundary::ReadOutcome::Rejected(mut failure) => {
            let owns_failure = failure.diagnostic().is_some() || failure.utf8_failure().is_some();
            let error = match original_failure(&failure) {
                Ok(error) | Err(error) => error,
            };
            if owns_failure {
                after_release(Err(error), failure.try_release())
            } else {
                Err(error)
            }
        }
    }
}
