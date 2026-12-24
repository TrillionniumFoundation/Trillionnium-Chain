//! Safe ownership for the complete version 2 native ingress replacement.
//!
//! The synchronous native operation owns encoding, snapshot locking, raw
//! reading, digest comparison and publication. Rust lends disjoint live inputs
//! and owns only its actual result. A UTF-8 failure retains the immutable bytes
//! from that same read; no journal path is retained or reopened by this module.
//! Native allocation, cleanup refusal, poisoning and panic equivalence remain
//! explicit boundaries. Foreign calls must obey the same exclusive-call rule.

use std::ffi::c_void;
use std::fmt;
use std::marker::PhantomData;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::Mutex;

const MAGIC: u64 = 0x0032_4c50_524a_5754;
const UTF8_STATUS: u64 = 6_u64 << 32;
const STALE_STATUS: u64 = (3_u64 << 32) | 15;
const MAX_RAW: u64 = 64 * 1024 * 1024;

// A second independent Rust inclusion must not silently operate the same
// native image with another gate. Returned immutable loans need no gate.
#[unsafe(export_name = "trnm_worker_journal_replace_rust_gate_v2")]
static REPLACE_GATE: Mutex<()> = Mutex::new(());

#[repr(C)]
struct NativeResult {
    words: [u64; 10],
}

unsafe extern "C" {
    fn trnm_worker_journal_replace_v2(
        path: *const u8,
        path_length: u64,
        typed_wire: *const u8,
        typed_wire_length: u64,
        expected_digest: *const u8,
        result: *mut NativeResult,
        utf8_owner: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_journal_replace_utf8_view_v2(
        owner: *const c_void,
        bytes: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_replace_utf8_context_v2(
        owner: *const c_void,
        context: *mut Utf8Context,
    ) -> u64;
    fn trnm_worker_journal_replace_utf8_release_v2(owner: *mut c_void) -> u64;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BoundaryError {
    Released,
    Poisoned,
    Native(u64),
    Protocol(&'static str),
}

impl fmt::Display for BoundaryError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Released => formatter.write_str("replacement UTF-8 owner has been released"),
            Self::Poisoned => formatter.write_str("native replacement gate is poisoned"),
            Self::Native(status) => {
                write!(formatter, "native replacement boundary status {status:#x}")
            }
            Self::Protocol(reason) => formatter.write_str(reason),
        }
    }
}

impl std::error::Error for BoundaryError {}

fn require(condition: bool, reason: &'static str) -> Result<(), BoundaryError> {
    if condition {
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

fn pointer(token: Option<NonNull<c_void>>) -> Result<*mut c_void, BoundaryError> {
    token.map(NonNull::as_ptr).ok_or(BoundaryError::Released)
}

fn disjoint(left: &[u8], right: &[u8]) -> bool {
    if left.is_empty() || right.is_empty() {
        return true;
    }
    let first = left.as_ptr() as usize;
    let second = right.as_ptr() as usize;
    match (
        first.checked_add(left.len()),
        second.checked_add(right.len()),
    ) {
        (Some(first_end), Some(second_end)) => first_end <= second || second_end <= first,
        _ => false,
    }
}

/// Copied diagnostics never confer ownership or permit constructing a loan.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Observation {
    words: [u64; 10],
}

impl Observation {
    pub fn encoded_bytes(&self) -> u64 {
        self.words[1]
    }

    pub fn current_bytes(&self) -> u64 {
        self.words[2]
    }

    pub fn stage(&self) -> u64 {
        self.words[5]
    }

    pub fn current_digest(&self) -> Option<[u8; 32]> {
        if self.stage() < 4 {
            return None;
        }
        let mut digest = [0; 32];
        for (bytes, word) in digest.chunks_exact_mut(8).zip(&self.words[6..]) {
            bytes.copy_from_slice(&word.to_le_bytes());
        }
        Some(digest)
    }
}

/// Same-read immutable metadata copied from the actual failed allocation.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Utf8Context {
    pub raw_bytes: u64,
    pub valid_up_to: u64,
    pub error_len: u64,
    pub read_calls: u64,
    pub metadata_length: u64,
    pub allocation_bytes: u64,
}

struct Utf8Owner {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

pub enum ReplaceOutcome {
    Saved(Observation),
    Rejected(Rejected),
}

pub struct Rejected {
    status: u64,
    observation: Observation,
    utf8: Option<Utf8Owner>,
}

/// Only a real failed replacement can issue this immutable borrowed view.
pub struct BorrowedUtf8Failure<'a> {
    owner: &'a Utf8Owner,
    failure: &'a Rejected,
}

/// Invoke exactly one native transaction over valid borrowed input spans.
/// Its private typed wire is validated by the native encoder before any I/O.
pub fn replace(
    path: &Path,
    typed_wire: &[u8],
    expected_digest: &[u8; 32],
) -> Result<ReplaceOutcome, BoundaryError> {
    let bytes = path.as_os_str().as_bytes();
    require(
        bytes.len() <= isize::MAX as usize && typed_wire.len() <= isize::MAX as usize,
        "replacement borrowed span exceeds the native extent",
    )?;
    require(
        disjoint(bytes, typed_wire)
            && disjoint(bytes, expected_digest)
            && disjoint(typed_wire, expected_digest),
        "replacement borrowed inputs overlap",
    )?;
    let _guard = REPLACE_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    let mut result = NativeResult { words: [0; 10] };
    let mut utf8 = std::ptr::null_mut();
    // SAFETY: admitted inputs are immutable, live and disjoint. Both output
    // slots are separate live stack values, and the process gate excludes a
    // concurrent safe call into this native image. No pointer is retained
    // except an authentic failed-read allocation transferred to our owner.
    let status = unsafe {
        trnm_worker_journal_replace_v2(
            bytes.as_ptr(),
            bytes.len() as u64,
            typed_wire.as_ptr(),
            typed_wire.len() as u64,
            expected_digest.as_ptr(),
            &mut result,
            &mut utf8,
        )
    };
    let utf8 = NonNull::new(utf8).map(|token| Utf8Owner {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    require(
        utf8.is_some() == (status == UTF8_STATUS),
        "replacement UTF-8 ownership publication differs",
    )?;
    let observation = Observation {
        words: result.words,
    };
    require(
        observation.words[0] == MAGIC
            && (1..=6).contains(&observation.stage())
            && observation.encoded_bytes() <= MAX_RAW
            && observation.current_bytes() <= MAX_RAW,
        "replacement result header or extent differs",
    )?;
    if observation.stage() < 4 {
        require(
            observation.words[6..] == [0; 4],
            "replacement published a digest before hashing",
        )?;
    }
    if status == 0 {
        require(
            observation.stage() == 6
                && observation.current_digest() == Some(*expected_digest)
                && observation.words[3..5] == [0; 2],
            "successful replacement completion differs",
        )?;
        return Ok(ReplaceOutcome::Saved(observation));
    }
    require(
        observation.stage() < 6,
        "failed replacement claims completion",
    )?;
    if status == STALE_STATUS {
        require(
            observation.stage() == 4
                && observation
                    .current_digest()
                    .is_some_and(|digest| digest != *expected_digest),
            "stale replacement diagnostic differs",
        )?;
    }
    if status == UTF8_STATUS {
        require(
            observation.stage() == 3 && (1..=3).contains(&observation.words[4]),
            "replacement UTF-8 diagnostic differs",
        )?;
    } else {
        require(
            observation.words[3..5] == [0; 2],
            "non-UTF-8 replacement published UTF-8 diagnostics",
        )?;
    }
    Ok(ReplaceOutcome::Rejected(Rejected {
        status,
        observation,
        utf8,
    }))
}

impl Rejected {
    pub fn status(&self) -> u64 {
        self.status
    }

    pub fn observation(&self) -> Observation {
        self.observation
    }

    pub fn utf8_failure(&self) -> Option<BorrowedUtf8Failure<'_>> {
        self.utf8.as_ref().map(|owner| BorrowedUtf8Failure {
            owner,
            failure: self,
        })
    }

    pub fn try_release(&mut self) -> Result<(), BoundaryError> {
        let owner = self.utf8.as_mut().ok_or(BoundaryError::Released)?;
        let token = pointer(owner.token)?;
        // SAFETY: exclusive owner access excludes every live failed-byte loan.
        // Refusal leaves the exact token live for an explicit later retry.
        native(unsafe { trnm_worker_journal_replace_utf8_release_v2(token) })?;
        owner.token = None;
        self.utf8 = None;
        Ok(())
    }
}

impl<'a> BorrowedUtf8Failure<'a> {
    pub fn context(&self) -> Result<Utf8Context, BoundaryError> {
        let mut context = Utf8Context::default();
        // SAFETY: this sealed loan retains the actual immutable failed owner.
        native(unsafe {
            trnm_worker_journal_replace_utf8_context_v2(pointer(self.owner.token)?, &mut context)
        })?;
        Ok(context)
    }

    pub fn bytes(&self) -> Result<&'a [u8], BoundaryError> {
        let mut bytes = std::ptr::null();
        let mut length = 0;
        // SAFETY: the actual owner is live; writable outputs are separate.
        native(unsafe {
            trnm_worker_journal_replace_utf8_view_v2(
                pointer(self.owner.token)?,
                &mut bytes,
                &mut length,
            )
        })?;
        require(
            !bytes.is_null() && (2..=MAX_RAW).contains(&length) && length <= isize::MAX as u64,
            "replacement failed-byte view extent differs",
        )?;
        let length = usize::try_from(length)
            .map_err(|_| BoundaryError::Protocol("replacement failed view exceeds host size"))?;
        require(
            (bytes as usize).checked_add(length).is_some(),
            "replacement failed-byte address overflows",
        )?;
        // SAFETY: the source-bound native owner supplies an immutable live
        // view. Its lifetime is tied to the owner, preventing concurrent release.
        Ok(unsafe { std::slice::from_raw_parts(bytes, length) })
    }

    /// Construct the real owned error from the same failed read. This adds
    /// standard-library validation work only on the original UTF-8 error path.
    pub fn original_error(&self) -> Result<std::str::Utf8Error, BoundaryError> {
        let bytes = self.bytes()?;
        let context = self.context()?;
        let observation = self.failure.observation;
        require(
            self.failure.status == UTF8_STATUS
                && observation.stage() == 3
                && bytes.len() as u64 == context.raw_bytes
                && observation.current_bytes() == context.raw_bytes
                && bytes.last() == Some(&b'\n')
                && context.read_calls > 0
                && context.metadata_length <= MAX_RAW
                && context.allocation_bytes >= context.raw_bytes + 4096
                && context.allocation_bytes % 4096 == 0
                && (1..=3).contains(&context.error_len)
                && context
                    .valid_up_to
                    .checked_add(context.error_len)
                    .is_some_and(|end| end < context.raw_bytes)
                && observation.words[3..5] == [context.valid_up_to, context.error_len],
            "replacement same-read UTF-8 context differs",
        )?;
        let error = std::str::from_utf8(bytes)
            .err()
            .ok_or(BoundaryError::Protocol(
                "replacement failed bytes are valid UTF-8",
            ))?;
        require(
            error.valid_up_to() as u64 == context.valid_up_to
                && error.error_len().map(|length| length as u64) == Some(context.error_len),
            "replacement original UTF-8 error differs from the native diagnostic",
        )?;
        Ok(error)
    }
}

impl Drop for Utf8Owner {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: all immutable loans ended before unique destruction.
            // One refused destructor release leaks this mapping; it never
            // fabricates a successful release or replaces a business error.
            let _ = unsafe { trnm_worker_journal_replace_utf8_release_v2(token.as_ptr()) };
        }
    }
}

const _: () = assert!(std::mem::size_of::<NativeResult>() == 80);
const _: () = assert!(std::mem::size_of::<Utf8Context>() == 48);
