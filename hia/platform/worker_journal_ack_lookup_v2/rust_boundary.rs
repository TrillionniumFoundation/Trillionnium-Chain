//! Owned views of the complete native Ack lookup operation.
//!
//! Factories alone create tokens. Each failure borrows its actual immutable
//! read; the safe API never reopens a path or constructs an error witness.
//! The lookup image has its own File cache and a single synchronous call gate.
//! This gate is released before returning a set, failure or membership result.
//! Explicit release retains ownership on refusal; Drop attempts release once.
//! Allocation, backtrace, unwind and cleanup-failure equivalence are unclaimed.

use std::ffi::c_void;
use std::fmt;
use std::marker::PhantomData;
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::Mutex;

const DIAGNOSTIC_MAGIC: u64 = u64::from_le_bytes(*b"WJTRER2\0");
const ACK_MAGIC: u64 = u64::from_le_bytes(*b"WJACKR01");
const CONTEXT_MAGIC: u64 = u64::from_le_bytes(*b"WJALD02\0");
const OWNER_MAGIC: u64 = u64::from_le_bytes(*b"TWJALK2\0");
const MAX_BYTES: u64 = 64 * 1024 * 1024;
const MAX_RECORDS: u64 = 100_000;
const RAW_ALLOCATION: u64 = MAX_BYTES + 8192;

#[unsafe(export_name = "trnm_worker_journal_ack_lookup_rust_gate_v2")]
static LOOKUP_GATE: Mutex<()> = Mutex::new(());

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
            Self::Released => f.write_str("native Ack lookup owner has been released"),
            Self::Poisoned => f.write_str("native Ack lookup gate is poisoned"),
            Self::Native(status) => write!(f, "native Ack lookup boundary status {status:#x}"),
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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum JsonCategory {
    Syntax,
    Data,
    Eof,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct JsonError {
    pub line: u64,
    pub column: u64,
    pub category: JsonCategory,
    pub reason: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    StandardIo(i32),
    RustixIo(i32),
    Journal(u32),
    Utf8 {
        valid_up_to: usize,
        error_len: Option<usize>,
    },
    Json(JsonError),
    Native(u64),
}

unsafe extern "C" {
    fn trnm_worker_journal_ack_lookup_load_v2(
        path: *const u8,
        length: u64,
        owner: *mut *mut c_void,
        diagnostic: *mut u64,
        failure: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_journal_ack_lookup_view_v2(
        owner: *const c_void,
        wire: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ack_lookup_contains_v2(
        owner: *const c_void,
        task: u64,
        present: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ack_lookup_release_v2(owner: *mut c_void) -> u64;
    fn trnm_worker_journal_ack_lookup_is_task_acked_v2(
        path: *const u8,
        length: u64,
        task: u64,
        present: *mut u64,
        diagnostic: *mut u64,
        failure: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_journal_ack_lookup_diagnostic_view_v2(
        owner: *const c_void,
        bytes: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ack_lookup_diagnostic_context_v2(
        owner: *const c_void,
        context: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ack_lookup_diagnostic_release_v2(owner: *mut c_void) -> u64;
}

fn decode(status: u64, words: &[u64; 40]) -> Result<Option<Error>, BoundaryError> {
    require(
        words[0] == DIAGNOSTIC_MAGIC && words[1] == 1,
        "native Ack lookup diagnostic header differs",
    )?;
    let family = status >> 32;
    let reason = status as u32;
    if status == 0 {
        require(
            words[2..] == [0; 38],
            "successful lookup has a failure diagnostic",
        )?;
        return Ok(None);
    }
    if family == 9 {
        let category = match reason {
            1..=4 => JsonCategory::Eof,
            5..=19 => JsonCategory::Syntax,
            40..=46 => JsonCategory::Data,
            _ => return Err(BoundaryError::Protocol("unknown native Ack typed reason")),
        };
        let category_word = match category {
            JsonCategory::Syntax => 1,
            JsonCategory::Data => 2,
            JsonCategory::Eof => 3,
        };
        require(
            words[2] == 2
                && words[3] != 0
                && words[3] <= MAX_BYTES
                && words[4] <= MAX_BYTES
                && words[5] != 0
                && words[5] <= MAX_BYTES - words[4]
                && words[6..8] == [0; 2]
                && words[8] == ACK_MAGIC
                && words[9] == 256
                && words[10] != 0
                && words[10] <= MAX_BYTES
                && words[11] <= MAX_BYTES
                && words[12] == category_word
                && words[13] == u64::from(reason)
                && words[20..] == [0; 20],
            "native Ack typed diagnostic differs",
        )?;
        return Ok(Some(Error::Json(JsonError {
            line: words[10],
            column: words[11],
            category,
            reason,
        })));
    }
    if family == 6 && reason == 0 {
        require(
            words[2] == 1
                && words[3..6] == [0; 3]
                && words[6] < MAX_BYTES
                && words[7] <= 3
                && words[8..] == [0; 32],
            "native Ack UTF-8 diagnostic differs",
        )?;
        return Ok(Some(Error::Utf8 {
            valid_up_to: words[6] as usize,
            error_len: (words[7] != 0).then_some(words[7] as usize),
        }));
    }
    if matches!(family, 4 | 5) {
        require(
            matches!(words[2], 1 | 3),
            "native Ack resource failure phase differs",
        )?;
        return Ok(Some(Error::Native(status)));
    }
    require(
        words[2] == 1 && words[3..] == [0; 37],
        "native Ack reader failure diagnostic differs",
    )?;
    let error = match (family, reason) {
        (1, errno @ 1..=4095) => Error::StandardIo(errno as i32),
        (2, errno @ 1..=4095) => Error::RustixIo(errno as i32),
        (3, code @ (1..=6 | 8..=10)) => Error::Journal(code),
        _ => return Err(BoundaryError::Protocol("unknown native Ack reader status")),
    };
    Ok(Some(error))
}

/// Only a successful native factory can construct this independent set owner.
#[derive(Debug)]
pub struct AcceptedSet {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SetContext {
    pub input_records: u64,
    pub accepted_occurrences: u64,
    pub unique_ids: u64,
    pub raw_bytes: u64,
}

pub struct SetView<'a> {
    bytes: &'a [u8],
    context: SetContext,
}
impl SetView<'_> {
    pub fn context(&self) -> SetContext {
        self.context
    }
    pub fn ids(&self) -> impl ExactSizeIterator<Item = u64> + '_ {
        self.bytes[16..].chunks_exact(8).map(|bytes| {
            u64::from_le_bytes(bytes.try_into().expect("chunks_exact yields eight bytes"))
        })
    }
}

impl AcceptedSet {
    fn pointer(&self) -> Result<*mut c_void, BoundaryError> {
        self.token
            .map(NonNull::as_ptr)
            .ok_or(BoundaryError::Released)
    }
    pub fn view(&self) -> Result<SetView<'_>, BoundaryError> {
        let token = self.pointer()?;
        // SAFETY: the source-bound factory returns a page-aligned sealed set
        // with this fixed 64-byte header. No caller-supplied pointer is admitted.
        let header = unsafe { std::ptr::read(token.cast::<[u64; 8]>()) };
        require(
            header[0] == OWNER_MAGIC
                && header[3] <= MAX_RECORDS
                && header[5] <= header[4]
                && header[4] <= header[3]
                && header[6] <= MAX_BYTES
                && header[7] == 0,
            "native Ack accepted-set header differs",
        )?;
        let allocation = (80 + 8 * header[3] + 4095) & !4095;
        require(
            header[1] == allocation
                && header[2] == 16 + 8 * header[5]
                && header[2] <= allocation - 64,
            "native Ack set extent differs",
        )?;
        let mut bytes = std::ptr::null();
        let mut length = 0u64;
        // SAFETY: this exclusive pair of output slots and live owner are disjoint.
        native(unsafe { trnm_worker_journal_ack_lookup_view_v2(token, &mut bytes, &mut length) })?;
        require(
            (token as usize).checked_add(64) == Some(bytes as usize)
                && length == header[2]
                && length <= isize::MAX as u64
                && (bytes as usize).checked_add(length as usize).is_some(),
            "native Ack set view differs",
        )?;
        // SAFETY: extent and pointer refer to the immutable live factory mapping.
        let bytes = unsafe { std::slice::from_raw_parts(bytes, length as usize) };
        require(
            &bytes[..8] == b"WJACKS01"
                && u64::from_le_bytes(bytes[8..16].try_into().expect("checked set header"))
                    == header[5],
            "native Ack accepted wire differs",
        )?;
        let view = SetView {
            bytes,
            context: SetContext {
                input_records: header[3],
                accepted_occurrences: header[4],
                unique_ids: header[5],
                raw_bytes: header[6],
            },
        };
        let mut previous = None;
        for id in view.ids() {
            require(
                previous.is_none_or(|last| last < id),
                "native Ack set is not strictly sorted",
            )?;
            previous = Some(id);
        }
        Ok(view)
    }
    pub fn contains(&self, task: u64) -> Result<bool, BoundaryError> {
        let token = self.pointer()?;
        let mut present = u64::MAX;
        // SAFETY: the owner is live and immutable; this output is separate.
        native(unsafe { trnm_worker_journal_ack_lookup_contains_v2(token, task, &mut present) })?;
        require(present <= 1, "native Ack membership is not boolean")?;
        Ok(present == 1)
    }
    pub fn release(&mut self) -> Result<(), BoundaryError> {
        let token = self.pointer()?;
        // SAFETY: &mut self excludes views; refusal leaves the exact token live.
        native(unsafe { trnm_worker_journal_ack_lookup_release_v2(token) })?;
        self.token = None;
        Ok(())
    }
}
impl Drop for AcceptedSet {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: the one unique owner is no longer borrowed. One attempt.
            let _ = unsafe { trnm_worker_journal_ack_lookup_release_v2(token.as_ptr()) };
        }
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
    fn release(&mut self) -> Result<(), BoundaryError> {
        let token = self.pointer()?;
        // SAFETY: unique live raw owner; &mut self excludes borrowed views.
        native(unsafe { trnm_worker_journal_ack_lookup_diagnostic_release_v2(token) })?;
        self.token = None;
        Ok(())
    }
}
impl Drop for Diagnostic {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: no borrow outlives the unique owner. One release attempt.
            let _ = unsafe { trnm_worker_journal_ack_lookup_diagnostic_release_v2(token.as_ptr()) };
        }
    }
}

/// Scalar copies cannot construct a token or a failed-data loan.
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
}

#[derive(Debug)]
pub struct Rejected {
    status: u64,
    error: Error,
    line_span: [u64; 3],
    diagnostic: Option<Diagnostic>,
}
impl Rejected {
    pub fn status(&self) -> u64 {
        self.status
    }
    pub fn error(&self) -> Error {
        self.error
    }
    pub fn context(&self) -> Result<DiagnosticContext, BoundaryError> {
        let token = self
            .diagnostic
            .as_ref()
            .ok_or(BoundaryError::Released)?
            .pointer()?;
        let mut words = [0u64; 16];
        // SAFETY: token is from the actual factory; independent stack output.
        native(unsafe {
            trnm_worker_journal_ack_lookup_diagnostic_context_v2(token, words.as_mut_ptr())
        })?;
        require(
            words[0] == CONTEXT_MAGIC
                && words[2] <= MAX_BYTES
                && words[3] <= words[2]
                && words[4] <= words[2] - words[3]
                && words[5] != 0
                && words[7] == RAW_ALLOCATION
                && words[8] == self.status,
            "native Ack same-read context differs",
        )?;
        match self.error {
            Error::Utf8 {
                valid_up_to,
                error_len,
            } => {
                require(
                    words[1] == 1
                        && words[3] == 0
                        && words[4] == words[2]
                        && words[9..14] == [0; 5]
                        && words[14] == valid_up_to as u64
                        && words[15] == error_len.unwrap_or(0) as u64
                        && (valid_up_to as u64) < words[2]
                        && error_len
                            .is_none_or(|length| valid_up_to as u64 + length as u64 <= words[2]),
                    "native Ack same-read UTF-8 owner differs",
                )?;
            }
            Error::Json(error) => {
                let category = match error.category {
                    JsonCategory::Syntax => 1,
                    JsonCategory::Data => 2,
                    JsonCategory::Eof => 3,
                };
                require(
                    words[1] == 2
                        && words[4] != 0
                        && [words[9], words[3], words[4]] == self.line_span
                        && words[10] == error.line
                        && words[11] == error.column
                        && words[12] == category
                        && words[13] == u64::from(error.reason)
                        && words[14..] == [0; 2],
                    "native Ack same-read typed owner differs",
                )?;
            }
            _ => {
                return Err(BoundaryError::Protocol(
                    "non-decoder lookup failure owns raw bytes",
                ))
            }
        }
        Ok(DiagnosticContext { words })
    }
    pub fn bytes(&self) -> Result<&[u8], BoundaryError> {
        let context = self.context()?;
        let token = self
            .diagnostic
            .as_ref()
            .ok_or(BoundaryError::Released)?
            .pointer()?;
        let mut bytes = std::ptr::null();
        let mut length = 0u64;
        // SAFETY: live owner and two separate exclusive stack outputs.
        native(unsafe {
            trnm_worker_journal_ack_lookup_diagnostic_view_v2(token, &mut bytes, &mut length)
        })?;
        let expected = (token as usize)
            .checked_add(4096)
            .and_then(|start| start.checked_add(context.view_offset() as usize));
        require(
            expected == Some(bytes as usize)
                && !bytes.is_null()
                && length == context.view_bytes()
                && length <= isize::MAX as u64
                && (bytes as usize).checked_add(length as usize).is_some(),
            "native Ack same-read byte view differs",
        )?;
        // SAFETY: immutable span lies in this still-live raw allocation, and
        // the returned borrow prevents release for its complete lifetime.
        Ok(unsafe { std::slice::from_raw_parts(bytes, length as usize) })
    }
    pub fn release(&mut self) -> Result<(), BoundaryError> {
        self.diagnostic
            .as_mut()
            .ok_or(BoundaryError::Released)?
            .release()?;
        self.diagnostic = None;
        Ok(())
    }
}

/// The actual native rejection and its ownership stay inline.
#[derive(Debug)]
pub enum Outcome<T> {
    Returned(T),
    Rejected(Rejected),
}

fn rejection(
    status: u64,
    words: &[u64; 40],
    diagnostic: Option<Diagnostic>,
) -> Result<Option<Rejected>, BoundaryError> {
    let error = decode(status, words)?;
    match error {
        None => {
            require(
                diagnostic.is_none(),
                "successful lookup returned a failure owner",
            )?;
            Ok(None)
        }
        Some(error) => {
            require(
                diagnostic.is_some() == matches!(error, Error::Utf8 { .. } | Error::Json(_)),
                "native lookup failure ownership differs from status",
            )?;
            let failure = Rejected {
                status,
                error,
                line_span: [words[3], words[4], words[5]],
                diagnostic,
            };
            if failure.diagnostic.is_some() {
                failure.context()?;
            }
            Ok(Some(failure))
        }
    }
}

/// Decode the whole journal before returning its native accepted projection.
pub fn load(path: &[u8]) -> Result<Outcome<AcceptedSet>, BoundaryError> {
    let _guard = LOOKUP_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    let mut words = [0u64; 40];
    let mut set_token = std::ptr::null_mut();
    let mut failure_token = std::ptr::null_mut();
    // SAFETY: unchanged input, three separate outputs, and one per-image gate.
    let status = unsafe {
        trnm_worker_journal_ack_lookup_load_v2(
            path.as_ptr(),
            path.len() as u64,
            &mut set_token,
            words.as_mut_ptr(),
            &mut failure_token,
        )
    };
    // Take both unique owners before any fallible response validation.
    let set = NonNull::new(set_token).map(|token| AcceptedSet {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    let diagnostic = NonNull::new(failure_token).map(|token| Diagnostic {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    match rejection(status, &words, diagnostic)? {
        Some(failure) => {
            require(set.is_none(), "failed lookup published an accepted set")?;
            Ok(Outcome::Rejected(failure))
        }
        None => {
            let set = set.ok_or(BoundaryError::Protocol(
                "successful lookup has no accepted set",
            ))?;
            set.view()?;
            Ok(Outcome::Returned(set))
        }
    }
}

/// Always performs a complete new native read; never consults an old set.
pub fn is_task_acked(path: &[u8], task: u64) -> Result<Outcome<bool>, BoundaryError> {
    let _guard = LOOKUP_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    let mut words = [0u64; 40];
    let mut present = u64::MAX;
    let mut failure_token = std::ptr::null_mut();
    // SAFETY: inputs remain live, outputs are disjoint, native cache serialized.
    let status = unsafe {
        trnm_worker_journal_ack_lookup_is_task_acked_v2(
            path.as_ptr(),
            path.len() as u64,
            task,
            &mut present,
            words.as_mut_ptr(),
            &mut failure_token,
        )
    };
    let diagnostic = NonNull::new(failure_token).map(|token| Diagnostic {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    match rejection(status, &words, diagnostic)? {
        Some(failure) => {
            require(
                present == u64::MAX,
                "failed lookup published a membership result",
            )?;
            Ok(Outcome::Rejected(failure))
        }
        None => {
            require(present <= 1, "native Ack direct result is not boolean")?;
            Ok(Outcome::Returned(present == 1))
        }
    }
}
