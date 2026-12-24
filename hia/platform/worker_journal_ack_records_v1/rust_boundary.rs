//! Complete Ack records borrowed from the existing lookup image's typed owner.
//!
//! This module is appended as a child of the exact frozen lookup boundary.
//! It shares its one image gate and authentic failure-owner implementation.
//! Successful JSON parsing stays in the genuine HIA Ack decoder. These checks
//! admit its owned DTO wire; they are not another JSON parser or file reader.

use super::{native, rejection, require, BoundaryError, Diagnostic, Outcome, LOOKUP_GATE};
use std::ffi::c_void;
use std::marker::PhantomData;
use std::ptr::NonNull;
use std::rc::Rc;

const MAGIC: u64 = u64::from_le_bytes(*b"WJTRD01\0");
const ACK_MAGIC: u64 = u64::from_le_bytes(*b"WJACKR01");
const MAX_BYTES: u64 = 64 * 1024 * 1024;
const MAX_RECORDS: u64 = 100_000;

unsafe extern "C" {
    fn wjlk2_typed_read_ack_v2(
        path: *const u8,
        length: u64,
        owner: *mut *mut c_void,
        diagnostic: *mut u64,
        failure: *mut *mut c_void,
    ) -> u64;
    fn wjlk2_typed_read_view_v2(
        owner: *const c_void,
        bytes: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn wjlk2_typed_read_snapshot_v2(owner: *const c_void, words: *mut u64) -> u64;
    fn wjlk2_typed_read_release_v2(owner: *mut c_void) -> u64;
}

fn word(bytes: &[u8], index: usize) -> Result<u64, BoundaryError> {
    let at = index
        .checked_mul(8)
        .and_then(|start| start.checked_add(8).map(|end| (start, end)))
        .ok_or(BoundaryError::Protocol("Ack record word overflow"))?;
    let raw = bytes
        .get(at.0..at.1)
        .ok_or(BoundaryError::Protocol("Ack record word exceeds its view"))?;
    Ok(u64::from_le_bytes(raw.try_into().map_err(|_| {
        BoundaryError::Protocol("Ack record word width differs")
    })?))
}

/// Every text field borrows one immutable native owner. Present empty optional
/// strings remain Some(""); a missing/null option remains None.
#[derive(Clone, Copy, Debug)]
pub struct RecordView<'a> {
    pub ts_unix_ms: u128,
    pub task_id: u64,
    pub status: &'a str,
    pub commit_tx_hash: Option<&'a str>,
    pub reveal_tx_hash: Option<&'a str>,
    pub reason_code: Option<&'a str>,
    pub run_id: Option<&'a str>,
}

fn packet(bytes: &[u8]) -> Result<RecordView<'_>, BoundaryError> {
    require(bytes.len() >= 256, "Short native Ack DTO")?;
    let mut words = [0u64; 32];
    for (index, value) in words.iter_mut().enumerate() {
        *value = word(bytes, index)?;
    }
    require(
        words[0] == ACK_MAGIC
            && words[1] == bytes.len() as u64
            && words[2..10] == [0; 8]
            && words[10] == u64::MAX
            && words[11] == 0
            && words[15] & 1 == 1
            && words[15] < 32
            && words[26] == bytes.len() as u64 - 256
            && words[27..] == [0; 5],
        "Native Ack DTO header differs",
    )?;
    let arena = &bytes[256..];
    let mut fields = [None; 5];
    let mut spans = [(0u64, 0u64); 5];
    let mut span_count = 0usize;
    let mut total = 0u64;
    for (index, field) in fields.iter_mut().enumerate() {
        let start = words[16 + 2 * index];
        let length = words[17 + 2 * index];
        if words[15] & (1 << index) == 0 {
            require(start == 0 && length == 0, "Absent Ack option has bytes")?;
            continue;
        }
        require(
            start <= words[26] && length <= words[26] - start,
            "Native Ack string exceeds its arena",
        )?;
        let text = arena
            .get(start as usize..(start + length) as usize)
            .ok_or(BoundaryError::Protocol("Native Ack string view differs"))?;
        *field = Some(
            std::str::from_utf8(text)
                .map_err(|_| BoundaryError::Protocol("Native Ack DTO contains invalid UTF-8"))?,
        );
        spans[span_count] = (start, start + length);
        span_count += 1;
        total = total
            .checked_add(length)
            .ok_or(BoundaryError::Protocol("Ack arena length overflow"))?;
    }
    spans[..span_count].sort_unstable();
    require(
        total == words[26]
            && spans[..span_count]
                .windows(2)
                .all(|pair| pair[0].1 <= pair[1].0),
        "Native Ack arena ownership differs",
    )?;
    Ok(RecordView {
        ts_unix_ms: u128::from(words[12]) | (u128::from(words[13]) << 64),
        task_id: words[14],
        status: fields[0].ok_or(BoundaryError::Protocol("Ack status is absent"))?,
        commit_tx_hash: fields[1],
        reveal_tx_hash: fields[2],
        reason_code: fields[3],
        run_id: fields[4],
    })
}

/// A factory-created complete typed result. No API accepts a caller's pointer.
#[derive(Debug)]
pub struct Records {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

pub struct RecordsView<'a> {
    bytes: &'a [u8],
    count: usize,
}

impl<'a> RecordsView<'a> {
    pub fn len(&self) -> usize {
        self.count
    }

    pub fn is_empty(&self) -> bool {
        self.count == 0
    }

    pub fn encoded_bytes(&self) -> usize {
        self.bytes.len()
    }

    pub fn record(&self, index: usize) -> Result<RecordView<'a>, BoundaryError> {
        require(
            index < self.count,
            "Native Ack record index is out of range",
        )?;
        let base = 20 + 5 * index;
        let start = word(self.bytes, base + 3)?;
        let length = word(self.bytes, base + 4)?;
        require(
            start <= self.bytes.len() as u64 && length <= self.bytes.len() as u64 - start,
            "Native Ack record extent differs",
        )?;
        packet(&self.bytes[start as usize..(start + length) as usize])
    }
}

impl Records {
    fn pointer(&self) -> Result<*mut c_void, BoundaryError> {
        self.token
            .map(NonNull::as_ptr)
            .ok_or(BoundaryError::Released)
    }

    pub fn view(&self) -> Result<RecordsView<'_>, BoundaryError> {
        let token = self.pointer()?;
        let mut words = [0u64; 20];
        // SAFETY: factory-owned token and a disjoint 160-byte scalar output.
        native(unsafe { wjlk2_typed_read_snapshot_v2(token, words.as_mut_ptr()) })?;
        require(
            words[0] == MAGIC
                && words[2] == 1
                && words[3] <= MAX_RECORDS
                && words[4] <= MAX_BYTES
                && words[5] <= words[4]
                && words[6..8] == [160, 40]
                && words[8] == 160 + 40 * words[3]
                && words[9..13] == [256, MAX_BYTES, MAX_RECORDS, 1]
                && words[16] <= 1
                && words[17..] == [0; 3],
            "Native Ack complete-vector header differs",
        )?;
        let needed = if words[3] == 0 {
            160
        } else {
            160 + 2095 * words[3] + words[4]
        };
        let allocation = (needed + 4095) & !4095;
        require(
            words[13] == allocation
                && words[8] <= words[1]
                && words[1] <= allocation
                && words[1] <= isize::MAX as u64,
            "Native Ack complete-vector allocation differs",
        )?;
        let mut bytes = std::ptr::null();
        let mut length = 0u64;
        // SAFETY: the live immutable owner and the two writable slots are disjoint.
        native(unsafe { wjlk2_typed_read_view_v2(token, &mut bytes, &mut length) })?;
        require(
            bytes.cast::<c_void>() == token.cast_const()
                && length == words[1]
                && (bytes as usize).checked_add(length as usize).is_some(),
            "Native Ack complete-vector view differs",
        )?;
        // SAFETY: the source-bound factory owns the checked mapped extent. The
        // returned borrow prevents release for every derived record and string.
        let bytes = unsafe { std::slice::from_raw_parts(bytes, length as usize) };
        for (index, expected) in words.iter().enumerate() {
            require(
                word(bytes, index)? == *expected,
                "Native Ack snapshot differs",
            )?;
        }
        let mut cursor = words[8];
        let mut previous_line = 0u64;
        let mut previous_end = 0u64;
        for index in 0..words[3] as usize {
            let base = 20 + 5 * index;
            let line = word(bytes, base)?;
            let offset = word(bytes, base + 1)?;
            let raw_length = word(bytes, base + 2)?;
            let start = word(bytes, base + 3)?;
            let size = word(bytes, base + 4)?;
            require(
                previous_line < line
                    && line <= words[5]
                    && previous_end <= offset
                    && offset <= words[4]
                    && raw_length <= words[4] - offset
                    && start == ((cursor + 7) & !7)
                    && start <= length
                    && (256..=raw_length + 2048).contains(&size)
                    && size <= length - start,
                "Native Ack complete-vector record ordering differs",
            )?;
            require(
                bytes[cursor as usize..start as usize]
                    .iter()
                    .all(|byte| *byte == 0),
                "Native Ack record alignment padding differs",
            )?;
            packet(&bytes[start as usize..(start + size) as usize])?;
            cursor = start + size;
            previous_line = line;
            previous_end = offset + raw_length;
        }
        require(cursor == length, "Native Ack vector has trailing bytes")?;
        Ok(RecordsView {
            bytes,
            count: words[3] as usize,
        })
    }

    pub fn release(&mut self) -> Result<(), BoundaryError> {
        let token = self.pointer()?;
        // SAFETY: &mut self excludes all borrowed views. Refusal keeps the token.
        native(unsafe { wjlk2_typed_read_release_v2(token) })?;
        self.token = None;
        Ok(())
    }
}

impl Drop for Records {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: the unique factory owner is unborrowed. One release attempt.
            let _ = unsafe { wjlk2_typed_read_release_v2(token.as_ptr()) };
        }
    }
}

/// Decode every original record before publishing the complete immutable vector.
pub fn load(path: &[u8]) -> Result<Outcome<Records>, BoundaryError> {
    let _guard = LOOKUP_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    let mut words = [0u64; 40];
    let mut token = std::ptr::null_mut();
    let mut failure_token = std::ptr::null_mut();
    // SAFETY: all borrowed inputs and writable outputs are live and disjoint;
    // the same per-image gate serializes records, accepted sets and membership.
    let status = unsafe {
        wjlk2_typed_read_ack_v2(
            path.as_ptr(),
            path.len() as u64,
            &mut token,
            words.as_mut_ptr(),
            &mut failure_token,
        )
    };
    // Adopt both possible unique owners before any fallible response validation.
    let records = NonNull::new(token).map(|token| Records {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    let diagnostic = NonNull::new(failure_token).map(|token| Diagnostic {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    match rejection(status, &words, diagnostic)? {
        Some(failure) => {
            require(
                records.is_none(),
                "Failed Ack read published complete records",
            )?;
            Ok(Outcome::Rejected(failure))
        }
        None => {
            let records = records.ok_or(BoundaryError::Protocol(
                "Successful complete Ack read has no owner",
            ))?;
            records.view()?;
            Ok(Outcome::Returned(records))
        }
    }
}
