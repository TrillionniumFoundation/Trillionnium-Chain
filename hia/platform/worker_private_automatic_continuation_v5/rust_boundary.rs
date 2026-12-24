//! Version 5 automatic Rust entry with actual PoisonError guard custody.
//!
//! Derived from the frozen complete v3 boundary by checked splices. The
//! same actual CUSTODIAN also serves the complete raw/typed v4 entries.
//! Native v3 resources/ABI and normal failure loans remain unchanged.
use std::cell::Cell;
use std::ffi::c_void;
use std::marker::PhantomData;
use std::os::fd::{BorrowedFd, RawFd};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::{Mutex, MutexGuard, PoisonError};
use trnm_worker_task_state_boundary::private_owner::{AutomaticSubmission, Category, NativeStatus};

pub use super::{LockObservation, Owner};

const MAX_HISTORY: u64 = 64 * 1024 * 1024;
const VIEW_MAGIC: u64 = u64::from_le_bytes(*b"WPACVW03");
const RESULT_MAGIC: u64 = u64::from_le_bytes(*b"WPAUTC03");

unsafe extern "C" {
    fn trnm_worker_private_automatic_prepare_v3(
        context: *mut c_void,
        path: *const u8,
        path_bytes: usize,
        request: *const u8,
        request_bytes: usize,
        token: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_private_automatic_acquire_v3(token: *mut c_void) -> u64;
    fn trnm_worker_private_automatic_resume_v3(token: *mut c_void, lo: u64, hi: u64) -> u64;
    fn trnm_worker_private_automatic_view_v3(token: *const c_void, view: *mut NativeView) -> u64;
    fn trnm_worker_private_automatic_release_v3(
        token: *mut c_void,
        release: *mut NativeRelease,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    RequestError,
    NeedsResources,
    AwaitClock,
    FailureHeld,
    SuccessHeld,
    PoisonedHeld,
    Consumed,
}

#[derive(Debug)]
pub enum BoundaryError {
    RequestLengthOverflow,
    RequestAllocation(std::collections::TryReserveError),
    Poisoned,
    Native(u64),
    Protocol(&'static str),
}

#[repr(C)]
struct NativeView {
    words: [u64; 64],
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default)]
pub struct NativeRelease {
    pub magic: u64,
    pub version: u64,
    pub previous_phase: u64,
    pub parent_close_return: i64,
    pub file_close_return: i64,
    pub fd_after_close: i64,
    pub context_before_close: u64,
    pub context_after_close: u64,
    pub context_after_release: u64,
    pub mapping_release_return: i64,
}

#[derive(Clone, Copy, Debug)]
pub struct ReleaseObservation {
    pub during_unwind: bool,
    pub rust_lock_before_native_release: LockObservation,
    pub rust_lock_after_native_release: LockObservation,
    pub rust_poison_before_native_release: Option<bool>,
    pub rust_poison_after_native_release: Option<bool>,
    pub native_status: u64,
    pub native: NativeRelease,
}

/// Owns the native frame and its live history/diagnostic/optional File. Inputs
/// and the one actual Rust guard stay alive until native cleanup has returned.
pub struct Pending<'a> {
    token: NonNull<c_void>,
    owner: &'a Owner,
    view: NativeView,
    _path: &'a Path,
    _request: Vec<u8>,
    release: Option<&'a Cell<Option<ReleaseObservation>>>,
    // Native Drop runs before this real guard's ordinary field destructor.
    guard: Option<MutexGuard<'a, ()>>,
    poisoned_guard: Option<PoisonError<MutexGuard<'a, ()>>>,
    _thread_affine: PhantomData<Rc<()>>,
}

/// This is a sealed loan from an actual live Pending, not a caller-built DTO.
/// Its reference inherits Pending's !Send/!Sync and blocks consuming the owner.
pub struct BorrowedPendingFailure<'a> {
    pending: &'a Pending<'a>,
}

/// A sealed loan retaining the actual failed-lock result and guard.
pub struct BorrowedPoisonedOwner<'a> {
    pending: &'a Pending<'a>,
}

fn decode_status(raw: u64) -> Result<NativeStatus, BoundaryError> {
    let category = match raw >> 32 {
        0 => Category::Success,
        1 => Category::StandardIo,
        2 => Category::RustixIo,
        3 => Category::Domain,
        4 => Category::Abi,
        5 => Category::Allocation,
        6 => Category::Clock,
        7 => Category::Composition,
        _ => return Err(BoundaryError::Protocol("unknown native category")),
    };
    let detail = raw as u32;
    if (category == Category::Success) != (detail == 0) {
        return Err(BoundaryError::Protocol("native status/detail mismatch"));
    }
    Ok(NativeStatus { category, detail })
}

impl Owner {
    /// Admission and parent creation happen before initializing/acquiring the
    /// Rust custodian. Request allocation is an explicit boundary difference.
    pub fn prepare_automatic_v5<'a>(
        &'a self,
        path: &'a Path,
        submission: AutomaticSubmission<'_>,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
    ) -> Result<Pending<'a>, BoundaryError> {
        let fields = [
            submission.worker,
            submission.result_hash,
            submission.proposed_salt,
        ];
        let extent = fields
            .iter()
            .try_fold(48usize, |n, field| n.checked_add(field.len()))
            .ok_or(BoundaryError::RequestLengthOverflow)?;
        let mut request = Vec::new();
        request
            .try_reserve_exact(extent)
            .map_err(BoundaryError::RequestAllocation)?;
        request.extend_from_slice(b"WARPQ001");
        request.extend_from_slice(&submission.task_id.to_le_bytes());
        for field in fields {
            request.extend_from_slice(&(field.len() as u64).to_le_bytes());
        }
        request.extend_from_slice(&0u64.to_le_bytes());
        for field in fields {
            request.extend_from_slice(field.as_bytes());
        }
        let raw_path = path.as_os_str().as_bytes();
        let mut token = std::ptr::null_mut();
        // SAFETY: all inputs and the unique output slot are valid/disjoint.
        // Request storage and path loans move into Pending before any return.
        let status = unsafe {
            trnm_worker_private_automatic_prepare_v3(
                super::trnm_worker_private_owner_context_v1(),
                raw_path.as_ptr(),
                raw_path.len(),
                request.as_ptr(),
                request.len(),
                &mut token,
            )
        };
        if status != 0 {
            return Err(BoundaryError::Native(status));
        }
        let token = NonNull::new(token).ok_or(BoundaryError::Protocol("missing native token"))?;
        let mut pending = Pending {
            token,
            owner: self,
            view: NativeView { words: [0; 64] },
            _path: path,
            _request: request,
            release,
            guard: None,
            poisoned_guard: None,
            _thread_affine: PhantomData,
        };
        pending.refresh()?;
        if !matches!(pending.phase(), Phase::RequestError | Phase::NeedsResources) {
            return Err(BoundaryError::Protocol("invalid prepare phase"));
        }
        Ok(pending)
    }
}

impl<'a> Pending<'a> {
    fn refresh(&mut self) -> Result<(), BoundaryError> {
        // SAFETY: self uniquely owns the frame. view is an independent writable
        // value; this call only describes retained native allocations.
        let status =
            unsafe { trnm_worker_private_automatic_view_v3(self.token.as_ptr(), &mut self.view) };
        if status != 0 {
            return Err(BoundaryError::Native(status));
        }
        let w = &self.view.words;
        if w[0] != VIEW_MAGIC
            || w[1] != 3
            || w[6] != self.token.as_ptr() as u64
            || w[7] != 4096
            || w[13] != 1
            || w[15] != 0
            || !(1..=5).contains(&w[2])
            || w[16] != RESULT_MAGIC
            || w[17] != 3
            || w[55] != 0
            || w[14] > 1
            || w[5] > 1
            || w[9] > MAX_HISTORY + 1
            || w[11] > MAX_HISTORY + 320
            || w[11] > w[12]
            || (w[8] == 0 && w[9] != 0)
            || (w[10] == 0 && w[11] != 0)
            || w[8].checked_add(w[9]).is_none()
            || w[10].checked_add(w[11]).is_none()
        {
            return Err(BoundaryError::Protocol("invalid live continuation view"));
        }
        let status = decode_status(w[3])?;
        if w[19] != w[3] >> 32
            || w[20] != u64::from(status.detail)
            || w[22] != w[9]
            || (matches!(w[2], 1 | 4) == status.is_success())
            || (matches!(w[2], 3..=5) && self.guard.is_none())
        {
            return Err(BoundaryError::Protocol(
                "continuation phase/resource mismatch",
            ));
        }
        Ok(())
    }

    pub fn phase(&self) -> Phase {
        if self.poisoned_guard.is_some() {
            return Phase::PoisonedHeld;
        }
        match self.view.words[2] {
            1 => Phase::RequestError,
            2 => Phase::NeedsResources,
            3 => Phase::AwaitClock,
            4 => Phase::FailureHeld,
            5 => Phase::SuccessHeld,
            _ => Phase::Consumed,
        }
    }

    /// Consuming transition: a panic cannot leave a live token outside its
    /// unwind scope. The real guard precedes every native resource operation.
    pub fn acquire(mut self) -> Result<Self, BoundaryError> {
        if self.phase() != Phase::NeedsResources || self.guard.is_some() {
            return Err(BoundaryError::Protocol("acquire requires NeedsResources"));
        }
        match self.owner.lock.get_or_init(|| Mutex::new(())).lock() {
            Ok(guard) => self.guard = Some(guard),
            Err(poisoned) => {
                self.poisoned_guard = Some(poisoned);
                return Ok(self);
            }
        }
        // SAFETY: only this owner can mutate the token; its actual Rust guard
        // remains a live field before the native context/File is acquired.
        let status = unsafe { trnm_worker_private_automatic_acquire_v3(self.token.as_ptr()) };
        if status != 0 {
            return Err(BoundaryError::Native(status));
        }
        self.refresh()?;
        Ok(self)
    }

    /// Samples exactly once, in Rust, after actual replay/hash. The consumed
    /// Pending drops during a real unwind even when the caller catches it.
    pub fn sample_and_resume(
        mut self,
        original_clock: impl FnOnce() -> u128,
    ) -> Result<Self, BoundaryError> {
        if self.phase() != Phase::AwaitClock || self.guard.is_none() || self.view.words[14] != 0 {
            return Err(BoundaryError::Protocol("clock requires AwaitClock"));
        }
        let millis = original_clock();
        // SAFETY: the frame/File/context/guard have never been released; the
        // one successful Rust sample is transported losslessly as two words.
        let status = unsafe {
            trnm_worker_private_automatic_resume_v3(
                self.token.as_ptr(),
                millis as u64,
                (millis >> 64) as u64,
            )
        };
        if status != 0 {
            return Err(BoundaryError::Native(status));
        }
        self.refresh()?;
        Ok(self)
    }

    pub fn failure(&self) -> Option<BorrowedPendingFailure<'_>> {
        matches!(self.phase(), Phase::RequestError | Phase::FailureHeld)
            .then_some(BorrowedPendingFailure { pending: self })
    }

    pub fn poisoned_owner(&self) -> Option<BorrowedPoisonedOwner<'_>> {
        self.poisoned_guard
            .as_ref()
            .map(|_| BorrowedPoisonedOwner { pending: self })
    }

    pub fn file(&self) -> Option<BorrowedFd<'_>> {
        let descriptor = self.view.words[4] as i64;
        if descriptor < 0 {
            return None;
        }
        let descriptor = RawFd::try_from(descriptor).expect("validated native File descriptor");
        // SAFETY: Pending uniquely owns the frame and cannot be consumed while
        // this safe File borrow is subsequently used.
        Some(unsafe { BorrowedFd::borrow_raw(descriptor) })
    }

    pub fn result_words(&self) -> &[u64] {
        &self.view.words[16..56]
    }
    pub fn commitment_bytes(&self) -> [u8; 64] {
        let mut bytes = [0; 64];
        for (word, out) in self.view.words[56..64]
            .iter()
            .zip(bytes.chunks_exact_mut(8))
        {
            out.copy_from_slice(&word.to_le_bytes());
        }
        bytes
    }
    pub fn sampled_clock_calls(&self) -> u64 {
        self.view.words[14]
    }
    pub fn native_context_held(&self) -> bool {
        self.view.words[5] == 1
    }

    /// Construct the owned return value while the actual native resources and
    /// Rust guard are still held. This does not claim all allocator timing.
    pub fn owned_salt(&self) -> Result<String, BoundaryError> {
        if self.phase() != Phase::SuccessHeld {
            return Err(BoundaryError::Protocol("salt requires SuccessHeld"));
        }
        let mut bytes = [0; 64];
        for (word, out) in self.view.words[32..40]
            .iter()
            .zip(bytes.chunks_exact_mut(8))
        {
            out.copy_from_slice(&word.to_le_bytes());
        }
        let text = std::str::from_utf8(&bytes)
            .map_err(|_| BoundaryError::Protocol("native salt UTF-8"))?;
        Ok(text.to_owned())
    }
}

impl<'a> BorrowedPendingFailure<'a> {
    pub fn status(&self) -> NativeStatus {
        decode_status(self.pending.view.words[3]).expect("validated live native status")
    }
    pub fn stage(&self) -> Phase {
        self.pending.phase()
    }
    pub fn operation_stage(&self) -> u64 {
        self.pending.view.words[18]
    }
    pub fn history_bytes_count(&self) -> u64 {
        self.pending.view.words[9]
    }
    pub fn actual_history_bytes(&self) -> Option<&'a [u8]> {
        let w = &self.pending.view.words;
        if w[8] == 0 {
            return None;
        }
        // SAFETY: refresh validates the complete extent; this sealed loan
        // keeps its actual producer and all native mappings alive/immutable.
        Some(unsafe { std::slice::from_raw_parts(w[8] as *const u8, w[9] as usize) })
    }
    pub fn actual_diagnostic(&self) -> Option<&'a [u8]> {
        let w = &self.pending.view.words;
        if w[10] == 0 {
            return None;
        }
        // SAFETY: same actual-owner loan as actual_history_bytes, bounded by
        // the owned diagnostic allocation from this same replay invocation.
        Some(unsafe { std::slice::from_raw_parts(w[10] as *const u8, w[11] as usize) })
    }
    pub fn utf8_diagnostic(&self) -> Option<(u64, u64)> {
        (self.status()
            == NativeStatus {
                category: Category::Domain,
                detail: 7,
            })
        .then_some((self.pending.view.words[48], self.pending.view.words[49]))
    }
}

impl BorrowedPoisonedOwner<'_> {
    pub fn operation_stage(&self) -> u64 {
        self.pending.view.words[18]
    }
    pub fn rust_lock_observation(&self) -> LockObservation {
        self.pending.owner.lock_observation()
    }
    pub fn owner_is_poisoned(&self) -> bool {
        self.pending.owner.is_poisoned() == Some(true)
    }
}

impl Drop for Pending<'_> {
    fn drop(&mut self) {
        let during_unwind = std::thread::panicking();
        let lock_before = self.owner.lock_observation();
        let poison_before = self.owner.is_poisoned();
        let mut native = NativeRelease::default();
        // SAFETY: unique, non-retrying owner destructor. Every live loan has
        // ended; guard remains a field until after this native cleanup call.
        let status =
            unsafe { trnm_worker_private_automatic_release_v3(self.token.as_ptr(), &mut native) };
        if let Some(release) = self.release {
            release.set(Some(ReleaseObservation {
                during_unwind,
                rust_lock_before_native_release: lock_before,
                rust_lock_after_native_release: self.owner.lock_observation(),
                rust_poison_before_native_release: poison_before,
                rust_poison_after_native_release: self.owner.is_poisoned(),
                native_status: status,
                native,
            }));
        }
        // Ordinary field destruction drops the actual guard or actual
        // PoisonError guard only after native cleanup. No poison is cleared.
    }
}
