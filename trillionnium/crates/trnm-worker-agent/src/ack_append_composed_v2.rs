//! Safe ownership of an actual Ack-v2 append result.
//!
//! Numeric response decoding retains the original checked Ack contract with
//! the separately versioned result magics. Tokens cannot be constructed from
//! caller bytes or copied metadata. Native views borrow one immutable same-read
//! owner; no failed pathname is reopened and no synthetic diagnostic is used.
//! Explicit release retains ownership on refusal. Drop performs one attempt;
//! allocation, unwind, backtrace and cleanup-failure equivalence are unclaimed.

use std::ffi::c_void;
use std::fmt;
use std::marker::PhantomData;
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::Mutex;

const FIELDS_MAGIC: u64 = u64::from_le_bytes(*b"WJAFB01\0");
const RESULT_MAGIC: u64 = u64::from_le_bytes(*b"WJAAO02\0");
const CLOCK_MAGIC: u64 = u64::from_le_bytes(*b"WWCLKR01");
const APPEND_MAGIC: u64 = u64::from_le_bytes(*b"WJAPP02\0");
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
    fn trnm_worker_journal_append_ack_borrowed_v2(
        path: *const u8,
        path_bytes: u64,
        fields: *const u64,
        fields_bytes: u64,
        result: *mut u64,
        diagnostic_owner: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_journal_append_diagnostic_view_v2(
        owner: *mut c_void,
        view: *mut *const u8,
        bytes: *mut usize,
    ) -> u64;
    fn trnm_worker_journal_append_diagnostic_context_v2(
        owner: *mut c_void,
        context: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_append_diagnostic_release_v2(owner: *mut c_void) -> u64;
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

const CONTEXT_MAGIC: u64 = u64::from_le_bytes(*b"WJADX02\0");
const RAW_ALLOCATION: u64 = MAX_LOG_BYTES + 8192;

// Ack and every later safe wrapper around this append image must use this one
// exported gate. Duplicate inclusion fails to link instead of creating two
// unrelated locks for the native image's one File statx cache.
#[unsafe(export_name = "trnm_worker_journal_append_rust_gate_v2")]
static APPEND_GATE: Mutex<()> = Mutex::new(());

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BoundaryError {
    Released,
    Poisoned,
    Native(u64),
    Protocol(&'static str),
}

impl fmt::Display for BoundaryError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Released => f.write_str("append diagnostic has been released"),
            Self::Poisoned => f.write_str("native append gate is poisoned"),
            Self::Native(status) => write!(f, "native append boundary status {status:#x}"),
            Self::Protocol(reason) => f.write_str(reason),
        }
    }
}
impl std::error::Error for BoundaryError {}

fn require(value: bool, reason: &'static str) -> Result<(), BoundaryError> {
    if value {
        Ok(())
    } else {
        Err(BoundaryError::Protocol(reason))
    }
}
fn native(status: u64) -> Result<(), BoundaryError> {
    if status == 0 {
        Ok(())
    } else {
        Err(BoundaryError::Native(status))
    }
}

/// Copied observations alone never construct a failed-data loan or an owner.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct DiagnosticContext {
    words: [u64; 16],
}
impl DiagnosticContext {
    pub fn words(&self) -> &[u64; 16] {
        &self.words
    }
    pub fn raw_bytes(&self) -> u64 {
        self.words[2]
    }
    pub fn view_offset(&self) -> u64 {
        self.words[3]
    }
    pub fn view_bytes(&self) -> u64 {
        self.words[4]
    }
    pub fn read_calls(&self) -> u64 {
        self.words[5]
    }
    pub fn metadata_length(&self) -> u64 {
        self.words[6]
    }
    pub fn allocation_bytes(&self) -> u64 {
        self.words[7]
    }
}

#[derive(Debug)]
struct Diagnostic {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

impl Diagnostic {
    fn pointer(&self) -> Result<*mut c_void, BoundaryError> {
        self.token
            .map(NonNull::as_ptr)
            .ok_or(BoundaryError::Released)
    }

    fn context(&self, failure: &Rejected) -> Result<DiagnosticContext, BoundaryError> {
        let token = self.pointer()?;
        let mut words = [0u64; 16];
        // SAFETY: token came only from the qualified synchronous native call,
        // remains uniquely owned here, and the stack output is separate.
        native(unsafe {
            trnm_worker_journal_append_diagnostic_context_v2(token, words.as_mut_ptr())
        })?;
        require(
            words[0] == CONTEXT_MAGIC
                && words[2] <= MAX_LOG_BYTES
                && words[3] <= words[2]
                && words[4] <= words[2] - words[3]
                && words[5] != 0
                && words[7] == RAW_ALLOCATION
                && words[8] == failure.status
                && words[9..] == failure.append_words[1..],
            "same-read append diagnostic context differs",
        )?;
        match failure.error {
            Error::Utf8 {
                valid_up_to,
                error_len,
            } => {
                require(
                    words[1] == 1
                        && words[3] == 0
                        && words[4] == words[2]
                        && (valid_up_to as u64) < words[2]
                        && error_len.is_none_or(|length| {
                            (1..=3).contains(&length)
                                && (valid_up_to as u64) + (length as u64) <= words[2]
                        }),
                    "same-read append UTF-8 ownership differs",
                )?;
            }
            Error::Json(error) => {
                require(
                    words[1] == 2 && words[4] != 0 && error.history,
                    "same-read append history JSON ownership differs",
                )?;
            }
            _ => {
                return Err(BoundaryError::Protocol(
                    "non-decoder error owns a diagnostic",
                ))
            }
        }
        Ok(DiagnosticContext { words })
    }

    fn bytes<'a>(&'a self, failure: &Rejected) -> Result<&'a [u8], BoundaryError> {
        let context = self.context(failure)?;
        let token = self.pointer()?;
        let mut view = std::ptr::null();
        let mut length = 0usize;
        // SAFETY: both outputs are exclusive stack slots; the token is live.
        native(unsafe {
            trnm_worker_journal_append_diagnostic_view_v2(token, &mut view, &mut length)
        })?;
        let expected = (token as usize).checked_add(4096).and_then(|base| {
            usize::try_from(context.view_offset())
                .ok()
                .and_then(|offset| base.checked_add(offset))
        });
        require(
            !view.is_null()
                && length as u64 == context.view_bytes()
                && length <= isize::MAX as usize
                && (view as usize).checked_add(length).is_some()
                && expected == Some(view as usize),
            "same-read append diagnostic view differs",
        )?;
        // SAFETY: the source-bound native accessor returns this exact immutable
        // span within the live raw allocation. The result borrows this owner.
        Ok(unsafe { std::slice::from_raw_parts(view, length) })
    }

    fn release(&mut self) -> Result<(), BoundaryError> {
        let token = self.pointer()?;
        // SAFETY: this is the one live token and &mut self excludes all loans.
        native(unsafe { trnm_worker_journal_append_diagnostic_release_v2(token) })?;
        self.token = None;
        Ok(())
    }
}
impl Drop for Diagnostic {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: no borrowed view outlives this unique owner. Drop attempts
            // release once. An OS refusal leaks the mapping; it is not success.
            let _ = unsafe { trnm_worker_journal_append_diagnostic_release_v2(token.as_ptr()) };
        }
    }
}

/// One complete native call. No heap allocation is added just to transport a
/// native rejection; the retained append observations and owner stay inline.
#[derive(Debug)]
pub enum AppendOutcome {
    Appended,
    Rejected(Rejected),
}

#[derive(Debug)]
pub struct Rejected {
    status: u64,
    error: Error,
    append_words: [u64; 8],
    diagnostic: Option<Diagnostic>,
}
impl Rejected {
    pub fn error(&self) -> Error {
        self.error
    }
    pub fn status(&self) -> u64 {
        self.status
    }
    pub fn utf8_failure(&self) -> Option<BorrowedUtf8Failure<'_>> {
        if matches!(self.error, Error::Utf8 { .. }) && self.diagnostic.is_some() {
            Some(BorrowedUtf8Failure { failure: self })
        } else {
            None
        }
    }
    pub fn json_failure(&self) -> Option<BorrowedJsonFailure<'_>> {
        if matches!(self.error, Error::Json(_)) && self.diagnostic.is_some() {
            Some(BorrowedJsonFailure { failure: self })
        } else {
            None
        }
    }
    /// A refusal keeps this exact token live. A successful release removes it;
    /// the copied status remains inspectable but cannot create another loan.
    pub fn release(&mut self) -> Result<(), BoundaryError> {
        let diagnostic = self.diagnostic.as_mut().ok_or(BoundaryError::Released)?;
        diagnostic.release()?;
        self.diagnostic = None;
        Ok(())
    }
    fn diagnostic(&self) -> Result<&Diagnostic, BoundaryError> {
        self.diagnostic.as_ref().ok_or(BoundaryError::Released)
    }
}

/// A sealed view of the exact complete raw bytes rejected by the native reader.
pub struct BorrowedUtf8Failure<'a> {
    failure: &'a Rejected,
}
impl BorrowedUtf8Failure<'_> {
    pub fn context(&self) -> Result<DiagnosticContext, BoundaryError> {
        self.failure.diagnostic()?.context(self.failure)
    }
    pub fn bytes(&self) -> Result<&[u8], BoundaryError> {
        self.failure.diagnostic()?.bytes(self.failure)
    }
    pub fn diagnostic(&self) -> (usize, Option<usize>) {
        match self.failure.error {
            Error::Utf8 {
                valid_up_to,
                error_len,
            } => (valid_up_to, error_len),
            _ => unreachable!("a sealed UTF-8 loan requires an actual UTF-8 rejection"),
        }
    }
}

/// A sealed view of the exact failing str::lines span, without trimming.
pub struct BorrowedJsonFailure<'a> {
    failure: &'a Rejected,
}
impl BorrowedJsonFailure<'_> {
    pub fn context(&self) -> Result<DiagnosticContext, BoundaryError> {
        self.failure.diagnostic()?.context(self.failure)
    }
    pub fn bytes(&self) -> Result<&[u8], BoundaryError> {
        self.failure.diagnostic()?.bytes(self.failure)
    }
    pub fn diagnostic(&self) -> JsonError {
        match self.failure.error {
            Error::Json(error) => error,
            _ => unreachable!("a sealed JSON loan requires an actual JSON rejection"),
        }
    }
}

/// Execute exactly one native Ack. The native call acquires time before its
/// buffer allocation, serialization and filesystem effects. No path or input
/// is retained. A decoder rejection alone returns the actual failed raw owner.
pub fn append(path: &[u8], record: Record<'_>) -> Result<AppendOutcome, BoundaryError> {
    let _guard = APPEND_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    let strings = [
        Some(record.status),
        record.commit_tx_hash,
        record.reveal_tx_hash,
        record.reason_code,
        record.run_id,
    ];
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
    let mut token = std::ptr::null_mut();
    // SAFETY: source-bound v2 six-argument ABI; path/fields remain live and
    // immutable. Output and token slots are distinct exclusive stack storage.
    // The one exported gate serializes this image's shared File cache.
    let status = unsafe {
        trnm_worker_journal_append_ack_borrowed_v2(
            path.as_ptr(),
            path.len() as u64,
            fields.as_ptr(),
            144,
            output.as_mut_ptr(),
            &mut token,
        )
    };
    // Take unique ownership before any response validation can fail.
    let diagnostic = NonNull::new(token).map(|token| Diagnostic {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    // The bound is deliberately evaluated after the actual native clock call.
    let input_bytes = strings.iter().try_fold(256u64, |length, value| {
        length.checked_add(value.map_or(0, str::len) as u64)
    });
    match decode(status, &output, input_bytes) {
        Ok(()) => {
            require(
                diagnostic.is_none(),
                "successful append returned a failure owner",
            )?;
            Ok(AppendOutcome::Appended)
        }
        Err(error) => {
            require(
                error != Error::InvalidResponse,
                "invalid native Ack v2 response",
            )?;
            let owns_failure = matches!(error, Error::Utf8 { .. } | Error::Json(_));
            require(
                diagnostic.is_some() == owns_failure,
                "native Ack failure ownership differs from its status",
            )?;
            let mut append_words = [0u64; 8];
            append_words.copy_from_slice(&output[12..]);
            let failure = Rejected {
                status,
                error,
                append_words,
                diagnostic,
            };
            if let Some(owner) = failure.diagnostic.as_ref() {
                owner.context(&failure)?;
            }
            Ok(AppendOutcome::Rejected(failure))
        }
    }
}

#[path = "../../../../hia/platform/worker_journal_log_append_v2/rust_boundary.rs"]
pub mod log_append;
