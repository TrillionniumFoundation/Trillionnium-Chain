//! Typed transport for the complete canonical Worker audit-export index.
//!
//! The caller supplies already-selected, already-converted export rows. HIA
//! performs all task-key formatting, grouping, lexical ordering and global
//! merging. Rust frames the entire snapshot and validates the returned WIX1
//! representation; it never sorts, merges chunks or retries in Rust.
//!
//! This intentionally does not replace the wider generic Rust index builder.
//! Its optional keys are the canonical values produced by the actual exporter.

use std::collections::BTreeMap;

const MAX_RECORDS: usize = 100_000;
const MAX_NATIVE_LENGTH: usize = 0xffff_fffd;
const MAP_COUNT: usize = 8;
const GUARD_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;
const INVALID: u32 = 0xffff_ffff;
const INSUFFICIENT: u32 = 0xffff_fffe;

#[derive(Debug, Clone, Copy)]
pub struct IndexRow<'a> {
    pub task_id: u64,
    pub status: &'a str,
    pub provider: Option<&'a str>,
    pub model: Option<&'a str>,
    pub agent_protocol: Option<&'a str>,
    pub compliance_profile: Option<&'a str>,
    pub provenance_fingerprint: Option<&'a str>,
}

impl<'a> IndexRow<'a> {
    fn fields(self) -> [&'a str; 6] {
        [
            self.status,
            self.provider.unwrap_or(""),
            self.model.unwrap_or(""),
            self.agent_protocol.unwrap_or(""),
            self.compliance_profile.unwrap_or(""),
            self.provenance_fingerprint.unwrap_or(""),
        ]
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum IndexError {
    InvalidInput,
    AllocationFailure,
    NativeRefusal,
    InvalidResponse,
}

pub type IndexGroups = BTreeMap<String, Vec<usize>>;

#[derive(Debug, PartialEq, Eq)]
pub struct IndexMaps {
    pub total_records: usize,
    pub by_task_id: IndexGroups,
    pub by_status: IndexGroups,
    pub by_status_phase: IndexGroups,
    pub by_provider: IndexGroups,
    pub by_model: IndexGroups,
    pub by_agent_protocol: IndexGroups,
    pub by_compliance_profile: IndexGroups,
    pub by_provenance_fingerprint: IndexGroups,
}

/// The exact native grouped wire is retained for later native serialization.
/// The application can move maps into its original typed AuditExportIndex,
/// perform its original query, then serialize this independently owned wire.
#[derive(Debug, PartialEq, Eq)]
pub struct GroupedIndex {
    pub maps: IndexMaps,
    pub wire: IndexWire,
}

#[derive(Debug, PartialEq, Eq)]
pub struct IndexWire {
    bytes: Vec<u8>,
}

unsafe extern "C" {
    fn trnm_worker_audit_index_group_wig2_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_audit_index_wire_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;

    fn trnm_worker_audit_index_wire_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn filled(length: usize, byte: u8) -> Result<Vec<u8>, IndexError> {
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(length)
        .map_err(|_| IndexError::AllocationFailure)?;
    bytes.resize(length, byte);
    Ok(bytes)
}

fn with_guard(length: usize) -> Result<usize, IndexError> {
    length
        .checked_add(GUARD_BYTES)
        .ok_or(IndexError::InvalidInput)
}

fn sizes(rows: &[IndexRow<'_>]) -> Result<(usize, usize, usize), IndexError> {
    if rows.len() > MAX_RECORDS {
        return Err(IndexError::InvalidInput);
    }
    let mut input = 8_usize;
    for row in rows {
        // Optional length zero represents absence. A present empty value is
        // not representable by WIG2 and must never be silently folded to None.
        let optional_fields = [
            row.provider,
            row.model,
            row.agent_protocol,
            row.compliance_profile,
            row.provenance_fingerprint,
        ];
        if optional_fields.contains(&Some("")) {
            return Err(IndexError::InvalidInput);
        }
        input = input.checked_add(14).ok_or(IndexError::InvalidInput)?;
        for field in row.fields() {
            // This is the representability limit of the u8 field length, not
            // a normalization or admission decision. HIA validates each
            // canonical field's smaller shape bound and the four statuses.
            let _ = u8::try_from(field.len()).map_err(|_| IndexError::InvalidInput)?;
            input = input
                .checked_add(field.len())
                .ok_or(IndexError::InvalidInput)?;
        }
    }
    if input > MAX_NATIVE_LENGTH {
        return Err(IndexError::InvalidInput);
    }
    let row_bytes = rows
        .len()
        .checked_mul(464)
        .ok_or(IndexError::InvalidInput)?;
    let output = row_bytes.checked_add(40).ok_or(IndexError::InvalidInput)?;
    let run_count = rows.len().div_ceil(64).max(1);
    let scratch = run_count
        .checked_mul(40)
        .and_then(|headers| headers.checked_add(row_bytes))
        .and_then(|bank| bank.checked_mul(2))
        .and_then(|banks| banks.checked_add(102_400))
        .ok_or(IndexError::InvalidInput)?;
    Ok((input, output, scratch))
}

fn input_matches(input: &[u8], rows: &[IndexRow<'_>]) -> bool {
    if input.len() < 8 || &input[..4] != b"WIG2" || input[4..8] != (rows.len() as u32).to_le_bytes()
    {
        return false;
    }
    let mut cursor = 8;
    for row in rows {
        if input[cursor..cursor + 8] != row.task_id.to_le_bytes() {
            return false;
        }
        cursor += 8;
        let fields = row.fields();
        for (offset, field) in fields.iter().enumerate() {
            if input[cursor + offset] != field.len() as u8 {
                return false;
            }
        }
        cursor += 6;
        for field in fields {
            if &input[cursor..cursor + field.len()] != field.as_bytes() {
                return false;
            }
            cursor += field.len();
        }
    }
    cursor == input.len()
}

/// Group the complete canonical export snapshot in one real native call.
///
/// The journal owner retains its original 64 MiB / 100,000-record limits.
/// There is no 64-row leaf limit or Direct fixture-buffer cap here. HIA owns
/// internal leaf scheduling, ordinal rebasing, equal-key coalescing and all
/// global ordering. The full-domain scratch bound is 93,027,440 bytes.
pub fn group(rows: &[IndexRow<'_>]) -> Result<GroupedIndex, IndexError> {
    let (input_length, output_length, scratch_length) = sizes(rows)?;
    let mut input = filled(with_guard(input_length)?, INPUT_GUARD)?;
    input[..4].copy_from_slice(b"WIG2");
    input[4..8].copy_from_slice(&(rows.len() as u32).to_le_bytes());
    let mut cursor = 8;
    for row in rows {
        input[cursor..cursor + 8].copy_from_slice(&row.task_id.to_le_bytes());
        cursor += 8;
        let fields = row.fields();
        for (offset, field) in fields.iter().enumerate() {
            input[cursor + offset] = field.len() as u8;
        }
        cursor += 6;
        for field in fields {
            input[cursor..cursor + field.len()].copy_from_slice(field.as_bytes());
            cursor += field.len();
        }
    }
    let mut output = filled(with_guard(output_length)?, OUTPUT_FILL)?;
    let mut scratch = filled(with_guard(scratch_length)?, SCRATCH_FILL)?;
    // SAFETY: the pinned Selfhost object has this six-argument borrowed-buffer
    // ABI and retains no pointers. All allocations are live and disjoint.
    // Only the admitted spans are passed. Source rows remain separate from the
    // native input, so all input bytes can be verified without another copy.
    let returned = unsafe {
        trnm_worker_audit_index_group_wig2_hia_v1(
            input.as_ptr(),
            input_length,
            output.as_mut_ptr(),
            output_length,
            scratch.as_mut_ptr(),
            scratch_length,
        )
    };
    if !input_matches(&input[..input_length], rows)
        || input[input_length..] != [INPUT_GUARD; GUARD_BYTES]
        || output[output_length..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch[scratch_length..] != [SCRATCH_FILL; GUARD_BYTES]
    {
        return Err(IndexError::InvalidResponse);
    }
    if matches!(returned, INVALID | INSUFFICIENT) {
        return if output.iter().all(|&byte| byte == OUTPUT_FILL) {
            Err(IndexError::NativeRefusal)
        } else {
            Err(IndexError::InvalidResponse)
        };
    }
    let written = returned as usize;
    if written < 40
        || written > output_length
        || output[written..].iter().any(|&byte| byte != OUTPUT_FILL)
    {
        return Err(IndexError::InvalidResponse);
    }
    // Native scratch is no longer needed while decoding the owned wire.
    drop(input);
    drop(scratch);
    output.truncate(written);
    let maps = decode_wire(&output, rows)?;
    Ok(GroupedIndex {
        maps,
        wire: IndexWire { bytes: output },
    })
}

struct Reader<'a> {
    bytes: &'a [u8],
    cursor: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8], IndexError> {
        let end = self
            .cursor
            .checked_add(length)
            .ok_or(IndexError::InvalidResponse)?;
        let value = self
            .bytes
            .get(self.cursor..end)
            .ok_or(IndexError::InvalidResponse)?;
        self.cursor = end;
        Ok(value)
    }

    fn u32(&mut self) -> Result<usize, IndexError> {
        let bytes: [u8; 4] = self
            .take(4)?
            .try_into()
            .map_err(|_| IndexError::InvalidResponse)?;
        Ok(u32::from_le_bytes(bytes) as usize)
    }
}

fn key_matches_row(map: usize, key: &str, row: IndexRow<'_>) -> bool {
    match map {
        0 => {
            !key.is_empty()
                && key.len() <= 20
                && (key.len() == 1 || !key.starts_with('0'))
                && key.bytes().all(|byte| byte.is_ascii_digit())
                && key.parse::<u64>().ok() == Some(row.task_id)
        }
        1 => key == row.status,
        // This is a refusal-only response-binding check. It cannot construct,
        // repair or return a replacement phase or group if native disagrees.
        2 => matches!(
            (key, row.status),
            ("terminal", "rejected")
                | (
                    "active",
                    "failed_adapter" | "failed_submission" | "reveal_submitted"
                )
        ),
        3 => row.provider == Some(key),
        4 => row.model == Some(key),
        5 => row.agent_protocol == Some(key),
        6 => row.compliance_profile == Some(key),
        7 => row.provenance_fingerprint == Some(key),
        _ => false,
    }
}

fn row_is_present(map: usize, row: IndexRow<'_>) -> bool {
    if map < 3 {
        return true;
    }
    !row.fields()[map - 2].is_empty()
}

fn decode_wire(bytes: &[u8], rows: &[IndexRow<'_>]) -> Result<IndexMaps, IndexError> {
    let mut reader = Reader { bytes, cursor: 0 };
    if reader.take(4)? != b"WIX1" || reader.u32()? != rows.len() {
        return Err(IndexError::InvalidResponse);
    }
    let mut maps: [IndexGroups; MAP_COUNT] = std::array::from_fn(|_| BTreeMap::new());
    let mut seen = filled(rows.len(), 0)?;
    for (map_number, map) in maps.iter_mut().enumerate() {
        seen.fill(0);
        let entries = reader.u32()?;
        if entries > rows.len() {
            return Err(IndexError::InvalidResponse);
        }
        for _ in 0..entries {
            let key_length = reader.u32()?;
            let ordinal_count = reader.u32()?;
            if key_length == 0 || ordinal_count == 0 || ordinal_count > rows.len() {
                return Err(IndexError::InvalidResponse);
            }
            let key = std::str::from_utf8(reader.take(key_length)?)
                .map_err(|_| IndexError::InvalidResponse)?;
            if map
                .last_key_value()
                .is_some_and(|(previous, _)| previous.as_bytes() >= key.as_bytes())
            {
                return Err(IndexError::InvalidResponse);
            }
            let mut ordinals = Vec::new();
            ordinals
                .try_reserve_exact(ordinal_count)
                .map_err(|_| IndexError::AllocationFailure)?;
            for _ in 0..ordinal_count {
                let ordinal = reader.u32()?;
                if ordinal >= rows.len()
                    || ordinals.last().is_some_and(|previous| *previous >= ordinal)
                    || seen[ordinal] != 0
                    || !key_matches_row(map_number, key, rows[ordinal])
                {
                    return Err(IndexError::InvalidResponse);
                }
                seen[ordinal] = 1;
                ordinals.push(ordinal);
            }
            // Every key has already passed the native-order check. Insertion
            // materializes the application's original map type; it cannot
            // repair an unsorted, repeated or incorrectly grouped response.
            if map.insert(key.to_owned(), ordinals).is_some() {
                return Err(IndexError::InvalidResponse);
            }
        }
        for (ordinal, row) in rows.iter().enumerate() {
            if (seen[ordinal] != 0) != row_is_present(map_number, *row) {
                return Err(IndexError::InvalidResponse);
            }
        }
    }
    if reader.cursor != bytes.len() {
        return Err(IndexError::InvalidResponse);
    }
    let [by_task_id, by_status, by_status_phase, by_provider, by_model, by_agent_protocol, by_compliance_profile, by_provenance_fingerprint] =
        maps;
    Ok(IndexMaps {
        total_records: rows.len(),
        by_task_id,
        by_status,
        by_status_phase,
        by_provider,
        by_model,
        by_agent_protocol,
        by_compliance_profile,
        by_provenance_fingerprint,
    })
}

impl IndexWire {
    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    /// Measure and emit the original pretty JSON after the original query.
    ///
    /// This uses the same native WIX1 bytes returned by grouping, never a frame
    /// reconstructed from decoded Rust maps. Both native passes preserve all
    /// input, output/scratch sentinels and unused suffixes. No Rust formatter
    /// is available as a fallback.
    pub fn serialize_pretty(&self) -> Result<String, IndexError> {
        let length = self.bytes.len();
        let mut input = filled(with_guard(length)?, INPUT_GUARD)?;
        input[..length].copy_from_slice(&self.bytes);
        let mut measure_output = [OUTPUT_FILL; GUARD_BYTES];
        let mut scratch = [SCRATCH_FILL; GUARD_BYTES];
        // SAFETY: these distinct live buffers match the pinned native ABI;
        // measure admits no writes to either mutable buffer.
        let measured = unsafe {
            trnm_worker_audit_index_wire_measure_hia_v1(
                input.as_ptr(),
                length,
                measure_output.as_mut_ptr(),
                measure_output.len(),
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        if input[..length] != self.bytes
            || input[length..] != [INPUT_GUARD; GUARD_BYTES]
            || measure_output != [OUTPUT_FILL; GUARD_BYTES]
            || scratch != [SCRATCH_FILL; GUARD_BYTES]
        {
            return Err(IndexError::InvalidResponse);
        }
        if matches!(measured, INVALID | INSUFFICIENT) {
            return Err(IndexError::NativeRefusal);
        }
        // Every input string byte needs at most six JSON bytes. The wire's
        // per-key/per-ordinal overhead also covers JSON indentation, decimal
        // ordinals and separators; 512 covers the fixed ten-field envelope.
        // This is a proven representation bound, not an input-size shortcut.
        let maximum = length
            .checked_mul(6)
            .and_then(|value| value.checked_add(512))
            .ok_or(IndexError::InvalidResponse)?;
        let measured_length = measured as usize;
        if measured_length < 236 || measured_length > maximum {
            return Err(IndexError::InvalidResponse);
        }
        let mut output = filled(with_guard(measured_length)?, OUTPUT_FILL)?;
        // SAFETY: the untouched owned input and exact measured output span are
        // live, disjoint buffers for the unchanged pinned WIX1 emitter.
        let emitted = unsafe {
            trnm_worker_audit_index_wire_hia_v1(
                input.as_ptr(),
                length,
                output.as_mut_ptr(),
                measured_length,
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        if input[..length] != self.bytes
            || input[length..] != [INPUT_GUARD; GUARD_BYTES]
            || scratch != [SCRATCH_FILL; GUARD_BYTES]
            || output[measured_length..] != [OUTPUT_FILL; GUARD_BYTES]
        {
            return Err(IndexError::InvalidResponse);
        }
        if matches!(emitted, INVALID | INSUFFICIENT) {
            return if output.iter().all(|&byte| byte == OUTPUT_FILL) {
                Err(IndexError::NativeRefusal)
            } else {
                Err(IndexError::InvalidResponse)
            };
        }
        if emitted != measured {
            return Err(IndexError::InvalidResponse);
        }
        output.truncate(measured_length);
        String::from_utf8(output).map_err(|_| IndexError::InvalidResponse)
    }
}

#[cfg(test)]
mod response_tests {
    use super::*;

    #[derive(Clone)]
    struct EntryLocation {
        start: usize,
        key: usize,
        key_length: usize,
        hits: usize,
        count: usize,
        end: usize,
    }

    fn locations(bytes: &[u8]) -> Vec<(usize, Vec<EntryLocation>)> {
        let mut reader = Reader { bytes, cursor: 8 };
        let mut maps = Vec::new();
        for _ in 0..8 {
            let header = reader.cursor;
            let count = reader.u32().unwrap();
            let mut entries = Vec::new();
            for _ in 0..count {
                let start = reader.cursor;
                let key_length = reader.u32().unwrap();
                let count = reader.u32().unwrap();
                let key = reader.cursor;
                reader.take(key_length).unwrap();
                let hits = reader.cursor;
                reader.take(count * 4).unwrap();
                entries.push(EntryLocation {
                    start,
                    key,
                    key_length,
                    hits,
                    count,
                    end: reader.cursor,
                });
            }
            maps.push((header, entries));
        }
        assert_eq!(reader.cursor, bytes.len());
        maps
    }

    #[test]
    fn native_wire_decoder_refuses_semantic_or_structural_mutation() {
        let rows = [
            IndexRow {
                task_id: 10,
                status: "rejected",
                provider: Some("A"),
                model: None,
                agent_protocol: None,
                compliance_profile: None,
                provenance_fingerprint: None,
            },
            IndexRow {
                task_id: 2,
                status: "failed_adapter",
                provider: Some("B"),
                model: None,
                agent_protocol: None,
                compliance_profile: None,
                provenance_fingerprint: None,
            },
            IndexRow {
                task_id: 3,
                status: "reveal_submitted",
                provider: None,
                model: None,
                agent_protocol: None,
                compliance_profile: None,
                provenance_fingerprint: None,
            },
        ];
        // The baseline comes from the actual linked native group entry.
        // Mutants are passed only to the Rust decoder, never to a fake entry.
        let native = group(&rows).unwrap();
        let bytes = native.wire.as_bytes();
        let positions = locations(bytes);
        let mut mutations = Vec::new();
        let mut wrong_count = bytes.to_vec();
        wrong_count[4..8].copy_from_slice(&4_u32.to_le_bytes());
        mutations.push(wrong_count);
        let mut trailing = bytes.to_vec();
        trailing.push(0);
        mutations.push(trailing);
        mutations.push(bytes[..bytes.len() - 1].to_vec());
        let task = &positions[0].1[0];
        assert_eq!(&bytes[task.key..task.key + task.key_length], b"10");
        let mut wrong_task = bytes.to_vec();
        wrong_task[task.key + 1] = b'1';
        mutations.push(wrong_task);
        let provider = &positions[3].1[0];
        let mut invalid_utf8 = bytes.to_vec();
        invalid_utf8[provider.key] = 0xff;
        mutations.push(invalid_utf8);
        let active = &positions[2].1[0];
        assert_eq!(
            &bytes[active.key..active.key + active.key_length],
            b"active"
        );
        assert_eq!(active.count, 2);
        let mut wrong_phase = bytes.to_vec();
        wrong_phase[active.key + active.key_length - 1] = b'X';
        mutations.push(wrong_phase);
        let mut descending = bytes.to_vec();
        descending[active.hits..active.hits + 4].copy_from_slice(&2_u32.to_le_bytes());
        descending[active.hits + 4..active.hits + 8].copy_from_slice(&1_u32.to_le_bytes());
        mutations.push(descending);
        let mut repeated = bytes.to_vec();
        repeated[active.hits + 4..active.hits + 8].copy_from_slice(&1_u32.to_le_bytes());
        mutations.push(repeated);
        let absent = &positions[3].1[1];
        let mut missing_coverage = bytes.to_vec();
        missing_coverage[positions[3].0..positions[3].0 + 4].copy_from_slice(&1_u32.to_le_bytes());
        missing_coverage.drain(absent.start..absent.end);
        mutations.push(missing_coverage);
        for (number, mutant) in mutations.iter().enumerate() {
            assert_eq!(
                decode_wire(mutant, &rows),
                Err(IndexError::InvalidResponse),
                "accepted response mutation {number}"
            );
        }
        // Keep each key bound to its source row while reversing native key
        // order, so this independently exercises strict-order refusal.
        let mut reversed = bytes.to_vec();
        reversed[positions[3].1[0].key] = b'B';
        reversed[positions[3].1[1].key] = b'A';
        let mut changed_rows = rows;
        changed_rows[0].provider = Some("B");
        changed_rows[1].provider = Some("A");
        assert_eq!(
            decode_wire(&reversed, &changed_rows),
            Err(IndexError::InvalidResponse)
        );
    }
}
