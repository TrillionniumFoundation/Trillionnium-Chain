//! Safe loans from the actual version 3 native ingress snapshot operation.
//!
//! Tokens are private and uniquely owned. A diagnostic loan is available only
//! from a real rejected read, and all native views borrow their live owner.
//! The synchronous operation retains no path after return. No caller buffer,
//! integer address, JSON parser, or alternate file read enters this boundary.
//! Explicit release preserves the owner on refusal. Drop attempts release
//! once; an OS refusal leaks that mapping and is not reported as success.

use std::ffi::c_void;
use std::fmt;
use std::marker::PhantomData;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::Mutex;

const MAX_RAW: u64 = 64 * 1024 * 1024;
const MAX_RECORDS: u64 = 100_000;
const MAX_VIEW: u64 = 160 + MAX_RAW + MAX_RECORDS * (40 + 2048 + 7);

// The embedded reader has one actual statx cache. Serialize all safe reads
// through this module; thread affinity of returned owners alone is not enough.
// The strong exported identity rejects independently included Rust owners in
// one linked artifact. It is deliberately not a caller-accessible Rust value.
// Foreign callers must obey the native component's exclusive-call contract;
// separately loaded dynamic Rust owners are outside this qualified boundary.
#[unsafe(export_name = "trnm_worker_journal_ingress_snapshot_rust_gate_v3")]
static READ_GATE: Mutex<()> = Mutex::new(());

unsafe extern "C" {
    fn trnm_worker_journal_ingress_snapshot_read_v3(
        path: *const u8,
        path_length: u64,
        snapshot: *mut *mut c_void,
        error: *mut NativeError,
        diagnostic: *mut *mut c_void,
        utf8: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_view_v3(
        owner: *const c_void,
        view: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_metadata_v3(
        owner: *const c_void,
        metadata: *mut SnapshotMetadata,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_record_v3(
        owner: *const c_void,
        index: u64,
        record: *mut NativeRecord,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_digest_v3(owner: *const c_void, digest: *mut u8)
        -> u64;
    fn trnm_worker_journal_ingress_snapshot_release_v3(owner: *mut c_void) -> u64;
    fn trnm_worker_journal_ingress_snapshot_utf8_view_v3(
        owner: *const c_void,
        view: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_utf8_context_v3(
        owner: *const c_void,
        context: *mut Utf8Context,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_utf8_release_v3(owner: *mut c_void) -> u64;
    fn trnm_worker_journal_ingress_snapshot_diagnostic_view_v3(
        owner: *const c_void,
        view: *mut *const u8,
        length: *mut u64,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_diagnostic_context_v3(
        owner: *const c_void,
        context: *mut DiagnosticContext,
    ) -> u64;
    fn trnm_worker_journal_ingress_snapshot_diagnostic_release_v3(owner: *mut c_void) -> u64;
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
            Self::Released => formatter.write_str("ingress owner has been released"),
            Self::Poisoned => formatter.write_str("ingress native read gate is poisoned"),
            Self::Native(status) => write!(formatter, "native ingress boundary status {status:#x}"),
            Self::Protocol(reason) => formatter.write_str(reason),
        }
    }
}
impl std::error::Error for BoundaryError {}

fn native(status: u64) -> Result<(), BoundaryError> {
    if status == 0 {
        Ok(())
    } else {
        Err(BoundaryError::Native(status))
    }
}

fn require(value: bool, reason: &'static str) -> Result<(), BoundaryError> {
    if value {
        Ok(())
    } else {
        Err(BoundaryError::Protocol(reason))
    }
}

fn pointer(token: Option<NonNull<c_void>>) -> Result<*mut c_void, BoundaryError> {
    token.map(NonNull::as_ptr).ok_or(BoundaryError::Released)
}

fn extent(pointer: *const u8, length: u64, maximum: u64) -> Result<usize, BoundaryError> {
    require(
        !pointer.is_null() && length <= maximum && length <= isize::MAX as u64,
        "native ingress view extent differs",
    )?;
    let length = usize::try_from(length)
        .map_err(|_| BoundaryError::Protocol("ingress view exceeds host size"))?;
    require(
        (pointer as usize).checked_add(length).is_some(),
        "native ingress view address overflow",
    )?;
    Ok(length)
}

/// Inert copied status data; its fields cannot construct a diagnostic loan.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct NativeError {
    words: [u64; 40],
}

impl NativeError {
    pub fn phase(&self) -> u64 {
        self.words[2]
    }
    pub fn physical_line(&self) -> u64 {
        self.words[3]
    }
    pub fn raw_offset(&self) -> u64 {
        self.words[4]
    }
    pub fn raw_length(&self) -> u64 {
        self.words[5]
    }
    pub fn utf8_diagnostic(&self) -> Option<(u64, Option<u64>)> {
        (self.phase() == 1 && (self.words[6] != 0 || self.words[7] != 0))
            .then_some((self.words[6], (self.words[7] != 0).then_some(self.words[7])))
    }
    pub fn decoder_words(&self) -> &[u64; 32] {
        self.words[8..].try_into().expect("fixed native error ABI")
    }
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct SnapshotMetadata {
    pub magic: u64,
    pub blob_bytes: u64,
    pub kind: u64,
    pub record_count: u64,
    pub raw_bytes: u64,
    pub physical_lines: u64,
    pub index_offset: u64,
    pub index_stride: u64,
    pub payload_offset: u64,
    pub decoder_header_bytes: u64,
    pub byte_limit: u64,
    pub record_limit: u64,
    pub read_only: u64,
    pub allocation_bytes: u64,
    pub read_calls: u64,
    pub metadata_length: u64,
    pub missing_path: u64,
    pub reserved: [u64; 3],
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct DiagnosticContext {
    pub physical_line: u64,
    pub raw_offset: u64,
    pub raw_length: u64,
    pub raw_bytes: u64,
}

/// Copied observations of the same failed reader allocation.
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

struct Utf8 {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

#[repr(C)]
struct NativeRecord {
    encoded: *const u8,
    encoded_length: u64,
    physical_line: u64,
    raw_offset: u64,
    raw_length: u64,
}

pub struct Record<'a> {
    pub encoded: &'a [u8],
    pub physical_line: u64,
    pub raw_offset: u64,
    pub raw_length: u64,
}

pub struct Snapshot {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

struct Diagnostic {
    token: Option<NonNull<c_void>>,
    _thread_affine: PhantomData<Rc<()>>,
}

// Keep the actual fixed native error inline. Boxing the rejection would add a
// new allocation/panic boundary just to transport an already completed read.
#[allow(clippy::large_enum_variant)]
pub enum ReadOutcome {
    Snapshot(Snapshot),
    Rejected(Rejected),
}

pub struct Rejected {
    status: u64,
    error: NativeError,
    diagnostic: Option<Diagnostic>,
    utf8: Option<Utf8>,
}

/// A sealed loan from one actual failing native decoder invocation.
pub struct BorrowedDiagnostic<'a> {
    diagnostic: &'a Diagnostic,
    failure: &'a Rejected,
}

/// A sealed loan from the actual original UTF-8 failure and its raw mmap.
pub struct BorrowedUtf8Failure<'a> {
    utf8: &'a Utf8,
    failure: &'a Rejected,
}

/// Execute one native read. The path loan ends on return; returned owners hold
/// only their immutable native outputs. A failure never invokes a fallback.
pub fn read(path: &Path) -> Result<ReadOutcome, BoundaryError> {
    let _guard = READ_GATE.lock().map_err(|_| BoundaryError::Poisoned)?;
    let bytes = path.as_os_str().as_bytes();
    let mut snapshot = std::ptr::null_mut();
    let mut diagnostic = std::ptr::null_mut();
    let mut utf8 = std::ptr::null_mut();
    let mut error = NativeError { words: [0; 40] };
    // SAFETY: path is a live byte span; all four writable outputs are distinct,
    // live stack values. Successful outputs enter unique owners immediately.
    let status = unsafe {
        trnm_worker_journal_ingress_snapshot_read_v3(
            bytes.as_ptr(),
            bytes.len() as u64,
            &mut snapshot,
            &mut error,
            &mut diagnostic,
            &mut utf8,
        )
    };
    let snapshot = NonNull::new(snapshot).map(|token| Snapshot {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    let diagnostic = NonNull::new(diagnostic).map(|token| Diagnostic {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    let utf8 = NonNull::new(utf8).map(|token| Utf8 {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    if status == 0 {
        require(
            diagnostic.is_none() && utf8.is_none(),
            "successful ingress read published a diagnostic",
        )?;
        require(
            error.words[..2] == [u64::from_le_bytes(*b"WJISER3\0"), 2]
                && error.words[2..].iter().all(|word| *word == 0),
            "successful ingress error output differs",
        )?;
        return snapshot
            .map(ReadOutcome::Snapshot)
            .ok_or(BoundaryError::Protocol(
                "successful ingress read lost its owner",
            ));
    }
    require(
        snapshot.is_none(),
        "rejected ingress read published a snapshot",
    )?;
    require(
        diagnostic.is_some() == (status >> 32 == 9) && utf8.is_some() == (status == 6u64 << 32),
        "rejected ingress diagnostic publication differs",
    )?;
    // Initial ABI admission may leave the error output untouched. Preserve
    // that actual status without inventing an original error representation.
    if diagnostic.is_some() {
        require(
            error.words[..3] == [u64::from_le_bytes(*b"WJISER3\0"), 2, 2]
                && error.words[6..8] == [0, 0]
                && error.words[13] == u64::from(status as u32),
            "typed ingress error output differs",
        )?;
    }
    if utf8.is_some() {
        require(
            error.words[..3] == [u64::from_le_bytes(*b"WJISER3\0"), 2, 1]
                && error.words[3..6] == [0; 3]
                && (1..=3).contains(&error.words[7])
                && error.words[8..].iter().all(|word| *word == 0),
            "original UTF-8 error output differs",
        )?;
    }
    Ok(ReadOutcome::Rejected(Rejected {
        status,
        error,
        diagnostic,
        utf8,
    }))
}

impl Snapshot {
    pub fn view(&self) -> Result<&[u8], BoundaryError> {
        let mut view = std::ptr::null();
        let mut length = 0;
        // SAFETY: self retains the actual immutable owner and both output
        // slots are live/disjoint. The loan cannot outlive this owner.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_view_v3(
                pointer(self.token)?,
                &mut view,
                &mut length,
            )
        })?;
        let length = extent(view, length, MAX_VIEW)?;
        require(length >= 160, "truncated native snapshot view")?;
        // SAFETY: the trusted native view describes its live read-only mapping.
        Ok(unsafe { std::slice::from_raw_parts(view, length) })
    }

    pub fn metadata(&self) -> Result<SnapshotMetadata, BoundaryError> {
        let mut value = SnapshotMetadata::default();
        // SAFETY: unique live output and borrowed immutable native owner.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_metadata_v3(pointer(self.token)?, &mut value)
        })?;
        require(
            value.magic == u64::from_le_bytes(*b"WJTRD01\0")
                && value.kind == 2
                && value.blob_bytes <= MAX_VIEW
                && value.record_count <= MAX_RECORDS
                && value.raw_bytes <= MAX_RAW
                && value.index_offset == 160
                && value.index_stride == 40
                && value.payload_offset == 160 + 40 * value.record_count
                && value.decoder_header_bytes == 256
                && value.byte_limit == MAX_RAW
                && value.record_limit == MAX_RECORDS
                && value.read_only == 1
                && value.missing_path <= 1
                && value.reserved == [0; 3],
            "native snapshot metadata differs",
        )?;
        Ok(value)
    }

    pub fn record(&self, index: u64) -> Result<Record<'_>, BoundaryError> {
        let mut record = NativeRecord {
            encoded: std::ptr::null(),
            encoded_length: 0,
            physical_line: 0,
            raw_offset: 0,
            raw_length: 0,
        };
        // SAFETY: immutable owner with a separate live output. Native checks
        // the record index before describing a range in its own live mapping.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_record_v3(pointer(self.token)?, index, &mut record)
        })?;
        let length = extent(record.encoded, record.encoded_length, MAX_RAW + 2048)?;
        let view = self.view()?;
        let start = record.encoded as usize;
        require(
            length >= 256
                && start >= view.as_ptr() as usize
                && start + length <= view.as_ptr() as usize + view.len(),
            "native ingress record is outside its snapshot",
        )?;
        // SAFETY: this validated range is within the actual immutable snapshot
        // mapping; the returned reference borrows self and blocks release.
        Ok(Record {
            encoded: unsafe { std::slice::from_raw_parts(record.encoded, length) },
            physical_line: record.physical_line,
            raw_offset: record.raw_offset,
            raw_length: record.raw_length,
        })
    }

    pub fn digest(&self) -> Result<[u8; 32], BoundaryError> {
        let mut digest = [0; 32];
        // SAFETY: the actual owner remains live and the full output is writable.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_digest_v3(
                pointer(self.token)?,
                digest.as_mut_ptr(),
            )
        })?;
        Ok(digest)
    }

    pub fn try_release(&mut self) -> Result<(), BoundaryError> {
        let token = pointer(self.token)?;
        // SAFETY: exclusive Rust access excludes every live view/record loan.
        // Native refusal preserves the token for explicit retry.
        native(unsafe { trnm_worker_journal_ingress_snapshot_release_v3(token) })?;
        self.token = None;
        Ok(())
    }
}

impl Rejected {
    pub fn status(&self) -> u64 {
        self.status
    }
    pub fn error(&self) -> NativeError {
        self.error
    }
    pub fn diagnostic(&self) -> Option<BorrowedDiagnostic<'_>> {
        self.diagnostic
            .as_ref()
            .map(|diagnostic| BorrowedDiagnostic {
                diagnostic,
                failure: self,
            })
    }
    pub fn utf8_failure(&self) -> Option<BorrowedUtf8Failure<'_>> {
        self.utf8.as_ref().map(|utf8| BorrowedUtf8Failure {
            utf8,
            failure: self,
        })
    }
    pub fn try_release(&mut self) -> Result<(), BoundaryError> {
        if let Some(diagnostic) = self.diagnostic.as_mut() {
            let token = pointer(diagnostic.token)?;
            // SAFETY: exclusive access excludes a live JSON diagnostic loan;
            // failed munmap preserves the actual owner for explicit retry.
            native(unsafe { trnm_worker_journal_ingress_snapshot_diagnostic_release_v3(token) })?;
            diagnostic.token = None;
            self.diagnostic = None;
        } else if let Some(utf8) = self.utf8.as_mut() {
            let token = pointer(utf8.token)?;
            // SAFETY: exclusive access excludes every actual raw-byte loan.
            // A failed release leaves the original mapping live for retry.
            native(unsafe { trnm_worker_journal_ingress_snapshot_utf8_release_v3(token) })?;
            utf8.token = None;
            self.utf8 = None;
        } else {
            return Err(BoundaryError::Released);
        }
        Ok(())
    }
}

impl<'a> BorrowedDiagnostic<'a> {
    pub fn status(&self) -> u64 {
        self.failure.status
    }
    pub fn error(&self) -> NativeError {
        self.failure.error
    }
    pub fn context(&self) -> Result<DiagnosticContext, BoundaryError> {
        let mut context = DiagnosticContext::default();
        // SAFETY: sealed loan retains this actual diagnostic's native mapping.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_diagnostic_context_v3(
                pointer(self.diagnostic.token)?,
                &mut context,
            )
        })?;
        Ok(context)
    }
    pub fn bytes(&self) -> Result<&'a [u8], BoundaryError> {
        let mut view = std::ptr::null();
        let mut length = 0;
        // SAFETY: private live token and disjoint outputs; the owner remains
        // borrowed for the lifetime of the returned immutable byte slice.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_diagnostic_view_v3(
                pointer(self.diagnostic.token)?,
                &mut view,
                &mut length,
            )
        })?;
        let length = extent(view, length, MAX_RAW + 288)?;
        require(length >= 288, "truncated native ingress diagnostic")?;
        // SAFETY: the actual native owner published this immutable allocation.
        Ok(unsafe { std::slice::from_raw_parts(view, length) })
    }
}

impl<'a> BorrowedUtf8Failure<'a> {
    pub fn status(&self) -> u64 {
        self.failure.status
    }
    pub fn error(&self) -> NativeError {
        self.failure.error
    }
    pub fn context(&self) -> Result<Utf8Context, BoundaryError> {
        let mut context = Utf8Context::default();
        // SAFETY: this sealed loan keeps the actual failed reader mmap live.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_utf8_context_v3(
                pointer(self.utf8.token)?,
                &mut context,
            )
        })?;
        Ok(context)
    }
    pub fn bytes(&self) -> Result<&'a [u8], BoundaryError> {
        let mut view = std::ptr::null();
        let mut length = 0;
        // SAFETY: actual private owner with disjoint writable output slots.
        // It retains the immutable bytes from its one completed native read.
        native(unsafe {
            trnm_worker_journal_ingress_snapshot_utf8_view_v3(
                pointer(self.utf8.token)?,
                &mut view,
                &mut length,
            )
        })?;
        let length = extent(view, length, MAX_RAW)?;
        require(length >= 2, "complete failed UTF-8 history is too short")?;
        // SAFETY: the trusted same-read owner published this immutable span;
        // the returned slice borrows the live owner and prevents its release.
        Ok(unsafe { std::slice::from_raw_parts(view, length) })
    }
}

impl Drop for Utf8 {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: all actual byte loans ended before owner destruction.
            let _ = unsafe { trnm_worker_journal_ingress_snapshot_utf8_release_v3(token.as_ptr()) };
        }
    }
}

impl Drop for Snapshot {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: all loans ended before unique owner destruction.
            let _ = unsafe { trnm_worker_journal_ingress_snapshot_release_v3(token.as_ptr()) };
        }
    }
}

impl Drop for Diagnostic {
    fn drop(&mut self) {
        if let Some(token) = self.token.take() {
            // SAFETY: all sealed loans ended before unique owner destruction.
            let _ = unsafe {
                trnm_worker_journal_ingress_snapshot_diagnostic_release_v3(token.as_ptr())
            };
        }
    }
}

const _: () = assert!(std::mem::size_of::<NativeError>() == 320);
const _: () = assert!(std::mem::size_of::<SnapshotMetadata>() == 160);
const _: () = assert!(std::mem::size_of::<NativeRecord>() == 40);
const _: () = assert!(std::mem::size_of::<DiagnosticContext>() == 32);

const _: () = assert!(std::mem::size_of::<Utf8Context>() == 48);
