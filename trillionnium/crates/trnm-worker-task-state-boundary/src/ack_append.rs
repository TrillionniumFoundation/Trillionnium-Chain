//! Typed, synchronous entry to the complete source-bound native Ack append.
//!
//! The explicit Ack profile binds the static owner before selecting this API.
//! It owns only borrowed ABI storage; clock conversion, JSON and filesystem
//! effects stay in the complete native owner.

use std::fmt;

const FIELDS_MAGIC: u64 = u64::from_le_bytes(*b"WJAFB01\0");
const RESULT_MAGIC: u64 = u64::from_le_bytes(*b"WJAAO01\0");
const CLOCK_MAGIC: u64 = u64::from_le_bytes(*b"WWCLKR01");
const APPEND_MAGIC: u64 = u64::from_le_bytes(*b"WJAPP01\0");
const MAX_LOG_BYTES: u64 = 64 * 1024 * 1024;

/// Borrowed original typed fields. Optional presence is independent of length.
#[derive(Debug, Clone, Copy)]
pub struct Record<'a> {
    pub task_id: u64,
    pub status: &'a str,
    pub commit_tx_hash: Option<&'a str>,
    pub reveal_tx_hash: Option<&'a str>,
    pub reason_code: Option<&'a str>,
    pub run_id: Option<&'a str>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum JsonCategory {
    Syntax,
    Eof,
}

/// Complete ordinary Value-parser diagnostic; this is not serde_json::Error.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct JsonError {
    pub line: u64,
    pub column: u64,
    pub category: JsonCategory,
    pub reason: u32,
    pub history: bool,
}

impl JsonError {
    pub fn message(&self) -> &'static str {
        match self.reason {
            1 => "EOF while parsing a list",
            2 => "EOF while parsing an object",
            3 => "EOF while parsing a string",
            4 => "EOF while parsing a value",
            5 => "expected `:`",
            6 => "expected `,` or `]`",
            7 => "expected `,` or `}`",
            8 => "expected ident",
            9 => "expected value",
            10 => "expected `\"`",
            11 => "invalid escape",
            12 => "invalid number",
            13 => "number out of range",
            14 => "invalid unicode code point",
            15 => "control character (\\u0000-\\u001F) found while parsing a string",
            16 => "key must be a string",
            17 => "invalid value: expected key to be a number in quotes",
            18 => "float key must be finite (got NaN or +/-inf)",
            19 => "lone leading surrogate in hex escape",
            20 => "trailing comma",
            21 => "trailing characters",
            22 => "unexpected end of hex escape",
            23 => "recursion limit exceeded",
            _ => "invalid native Worker Ack JSON diagnostic",
        }
    }
}

impl fmt::Display for JsonError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} at line {} column {}",
            self.message(),
            self.line,
            self.column
        )
    }
}

impl std::error::Error for JsonError {}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    StandardIo(i32),
    WriteZero,
    RustixIo(i32),
    Journal(u32),
    Json(JsonError),
    Utf8 {
        valid_up_to: usize,
        error_len: Option<usize>,
    },
    ClockIo(i32),
    ClockInvalidTimestamp,
    Allocation(i32),
    InvalidResponse,
}

unsafe extern "C" {
    fn trnm_worker_journal_append_ack_borrowed_v1(
        path: *const u8,
        path_bytes: u64,
        fields: *const u64,
        fields_bytes: u64,
        result: *mut u64,
    ) -> u64;
}

fn decode(status: u64, out: &[u64; 20], input_bytes: Option<u64>) -> Result<(), Error> {
    let category = status >> 32;
    let reason = status as u32;
    if out[0] != RESULT_MAGIC || out[4] != CLOCK_MAGIC || out[3] >> 32 != 0 {
        return Err(Error::InvalidResponse);
    }
    if out[1] == 1 {
        if out[2..4] != [0; 2] || out[12..] != [0; 8] || out[6] != status {
            return Err(Error::InvalidResponse);
        }
        if category == 6 && out[5] == 1 && out[7..12] == [0; 5] {
            return Err(Error::ClockIo(reason as i32));
        }
        if category == 7
            && reason == 1
            && out[5] == 2
            && out[9..11] == [0; 2]
            && ((out[8] as i64) < 0 || out[8] >= 1_000_000_000)
        {
            return Err(Error::ClockInvalidTimestamp);
        }
        return Err(Error::InvalidResponse);
    }
    if out[5] != 3 || out[6] != 0 || out[10] > 499 || out[11] != 0 {
        // Maximum signed timespec seconds * 1000 fits in 73 bits.
        return Err(Error::InvalidResponse);
    }
    if out[1] == 2 {
        if out[2] != 0 || out[12..] != [0; 8] {
            return Err(Error::InvalidResponse);
        }
        return if category == 5 && out[3] == 0 {
            Err(Error::Allocation(reason as i32))
        } else {
            // Canonical Rust &str/Option/u64 fields cannot be private framing,
            // invalid UTF-8, invalid kind, or overflowed encoder input.
            Err(Error::InvalidResponse)
        };
    }
    let max_json = input_bytes
        .and_then(|n| n.checked_mul(6))
        .and_then(|n| n.checked_add(1024));
    if out[1] != 3 || out[3] != 0 || out[2] == 0 || max_json.is_none_or(|n| out[2] > n) {
        return Err(Error::InvalidResponse);
    }
    decode_append_diagnostic(status, &out[12..])
}

/// The unchanged ordinary append result shared by the complete Ack and Log
/// owners. Outer phases are checked by each caller; no clock response is
/// synthesized for an owner whose original API never reads the clock.
pub(crate) fn decode_append_diagnostic(status: u64, out: &[u64]) -> Result<(), Error> {
    if out.len() != 8 || out[0] != APPEND_MAGIC {
        return Err(Error::InvalidResponse);
    }
    let category = status >> 32;
    let reason = status as u32;
    if category == 9 {
        let expected_category = if (1..=4).contains(&reason) { 3 } else { 1 };
        if !(1..=23).contains(&reason)
            || out[3] != expected_category
            || out[4] != u64::from(reason)
            || out[5] != 2
            || out[6..] != [0; 2]
            || out[1] == 0
            || out[1] > MAX_LOG_BYTES
            || out[2] > MAX_LOG_BYTES
        {
            return Err(Error::InvalidResponse);
        }
        return Err(Error::Json(JsonError {
            line: out[1],
            column: out[2],
            category: if expected_category == 3 {
                JsonCategory::Eof
            } else {
                JsonCategory::Syntax
            },
            reason,
            history: true,
        }));
    }
    if category == 6 && reason == 0 {
        if out[1..6] != [0; 5] || out[6] > MAX_LOG_BYTES || out[7] > 3 {
            return Err(Error::InvalidResponse);
        }
        return Err(Error::Utf8 {
            valid_up_to: out[6] as usize,
            error_len: if out[7] == 0 {
                None
            } else {
                Some(out[7] as usize)
            },
        });
    }
    if out[1..] != [0; 7] {
        return Err(Error::InvalidResponse);
    }
    match (category, reason) {
        (0, 0) => Ok(()),
        (1, 0x10000) => Err(Error::WriteZero),
        (1, errno) => Err(Error::StandardIo(errno as i32)),
        (2, errno) => Err(Error::RustixIo(errno as i32)),
        (3, code @ (1..=6 | 8..=10 | 12)) => Err(Error::Journal(code)),
        (5, errno) => Err(Error::Allocation(errno as i32)),
        _ => Err(Error::InvalidResponse),
    }
}

/// Execute exactly one native append. No path, clock, JSON or I/O fallback.
pub fn append(path: &[u8], record: Record<'_>) -> Result<(), Error> {
    let strings = [
        Some(record.status),
        record.commit_tx_hash,
        record.reveal_tx_hash,
        record.reason_code,
        record.run_id,
    ];
    // Stack-only borrowed metadata. In particular, no DTO allocation or
    // aggregate-size check may precede the original first real clock call.
    let mut fields = [0u64; 18];
    fields[0] = FIELDS_MAGIC;
    fields[1] = 144;
    fields[2] = record.task_id;
    for (index, value) in strings.iter().enumerate() {
        if let Some(text) = value {
            fields[3 + index * 3] = 1;
            fields[4 + index * 3] = text.as_ptr() as usize as u64;
            fields[5 + index * 3] = text.len() as u64;
        }
    }
    let mut output = [0u64; 20];
    // SAFETY: the source-bound archive supplies this five-argument SysV ABI.
    // The frame and result are distinct live stack arrays; all path and UTF-8
    // spans remain valid through the synchronous call. Inputs may overlap one
    // another, but cannot overlap this exclusively borrowed result storage.
    // Native code retains no borrow and allocates the DTO after its clock call.
    // No arbitrary pointer, descriptor or already-serialized record is public.
    let status = unsafe {
        trnm_worker_journal_append_ack_borrowed_v1(
            path.as_ptr(),
            path.len() as u64,
            fields.as_ptr(),
            144,
            output.as_mut_ptr(),
        )
    };
    // This bound validates successful encoder output. It deliberately runs
    // after native returned so even an extent failure preserves clock order.
    let input_bytes = strings.iter().try_fold(256u64, |length, value| {
        length.checked_add(value.map_or(0, str::len) as u64)
    });
    decode(status, &output, input_bytes)
}
