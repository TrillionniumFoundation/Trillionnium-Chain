//! Complete raw/typed continuations using the existing actual Rust custodian.
//!
//! Composition appends this child beside the frozen automatic continuation.
//! The private parent CUSTODIAN is the same mutex for all three new operations.
use std::cell::Cell;
use std::ffi::c_void;
use std::marker::PhantomData;
use std::os::fd::{BorrowedFd, RawFd};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::{Mutex, MutexGuard, PoisonError};
use trnm_worker_task_state_boundary::private_owner::{Category, NativeStatus, TypedSubmission};

pub use super::{LockObservation, Owner};

unsafe extern "C" {
    fn trnm_worker_private_raw_prepare_v4(
        context: *mut c_void,
        path: *const u8,
        path_bytes: usize,
        line: *const u8,
        line_bytes: usize,
        token: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_private_typed_prepare_v4(
        context: *mut c_void,
        path: *const u8,
        path_bytes: usize,
        request: *const u8,
        request_bytes: usize,
        token: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_private_manual_acquire_v4(token: *mut c_void) -> u64;
    fn trnm_worker_private_typed_resume_v4(token: *mut c_void, lo: u64, hi: u64) -> u64;
    fn trnm_worker_private_manual_view_v4(token: *const c_void, view: *mut NativeView) -> u64;
    fn trnm_worker_private_manual_release_resources_v4(
        token: *mut c_void,
        release: *mut NativeRelease,
    ) -> u64;
    fn trnm_worker_private_manual_destroy_v4(token: *mut c_void, unmap_return: *mut i64) -> u64;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Role {
    Raw,
    Typed,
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
    pub reserved: u64,
}

#[derive(Clone, Copy, Debug)]
pub struct ReleaseObservation {
    pub during_unwind: bool,
    pub rust_lock_before_native_release: LockObservation,
    pub rust_lock_after_native_release: LockObservation,
    pub rust_lock_after_guard_drop: LockObservation,
    pub rust_poison_before_native_release: Option<bool>,
    pub rust_poison_after_native_release: Option<bool>,
    pub rust_poison_after_guard_drop: Option<bool>,
    pub native_status: u64,
    pub native: NativeRelease,
    pub destroy_status: u64,
    pub mapping_release_return: i64,
}

/// Owns the actual native frame. A raw line remains borrowed; typed framing is
/// owned. Both input lifetimes, any File and the real guard survive live loans.
pub struct Pending<'a> {
    token: NonNull<c_void>,
    owner: &'a Owner,
    role: Role,
    view: NativeView,
    _path: &'a Path,
    _line: Option<&'a str>,
    _request: Vec<u8>,
    release: Option<&'a Cell<Option<ReleaseObservation>>>,
    guard: Option<MutexGuard<'a, ()>>,
    poisoned_guard: Option<PoisonError<MutexGuard<'a, ()>>>,
    _thread_affine: PhantomData<Rc<()>>,
}

/// Sealed actual-owner loan; neither callers nor adapters can forge its fields.
pub struct BorrowedPendingFailure<'a> {
    pending: &'a Pending<'a>,
}

/// Retains a genuine failed-lock result and its actual guard during the Rust
/// poison error factory. This never constructs a fake native status or poison.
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
    /// HIA line admission and actual parent mkdir precede the Rust custodian.
    /// No copy of the raw line is made by this Rust boundary.
    pub fn prepare_raw<'a>(
        &'a self,
        path: &'a Path,
        line: &'a str,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
    ) -> Result<Pending<'a>, BoundaryError> {
        self.prepare_manual_owned(path, Some(line), Vec::new(), Role::Raw, release)
    }

    /// Both real HIA templates finish before AwaitClock. The path is not yet
    /// examined and the actual Rust custodian has not been initialized.
    pub fn prepare_typed<'a>(
        &'a self,
        path: &'a Path,
        submission: TypedSubmission<'_>,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
    ) -> Result<Pending<'a>, BoundaryError> {
        let fields = [
            submission.worker,
            submission.commit_hash,
            submission.result_hash,
            submission.salt,
        ];
        let extent = fields
            .iter()
            .try_fold(48usize, |n, field| n.checked_add(field.len()))
            .ok_or(BoundaryError::RequestLengthOverflow)?;
        let mut request = Vec::new();
        request
            .try_reserve_exact(extent)
            .map_err(BoundaryError::RequestAllocation)?;
        request.extend_from_slice(b"WPMREQ01");
        request.extend_from_slice(&submission.task_id.to_le_bytes());
        for field in fields {
            request.extend_from_slice(&(field.len() as u64).to_le_bytes());
        }
        for field in fields {
            request.extend_from_slice(field.as_bytes());
        }
        self.prepare_manual_owned(path, None, request, Role::Typed, release)
    }

    fn prepare_manual_owned<'a>(
        &'a self,
        path: &'a Path,
        line: Option<&'a str>,
        request: Vec<u8>,
        role: Role,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
    ) -> Result<Pending<'a>, BoundaryError> {
        let input = line.map(str::as_bytes).unwrap_or(&request);
        let raw_path = path.as_os_str().as_bytes();
        let mut token = std::ptr::null_mut();
        // SAFETY: actual singleton and valid disjoint inputs/output. Their
        // ownership/loans move into Pending before any subsequent operation.
        let status = unsafe {
            let entry = match role {
                Role::Raw => trnm_worker_private_raw_prepare_v4,
                Role::Typed => trnm_worker_private_typed_prepare_v4,
            };
            entry(
                super::trnm_worker_private_owner_context_v1(),
                raw_path.as_ptr(),
                raw_path.len(),
                input.as_ptr(),
                input.len(),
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
            role,
            view: NativeView { words: [0; 64] },
            _path: path,
            _line: line,
            _request: request,
            release,
            guard: None,
            poisoned_guard: None,
            _thread_affine: PhantomData,
        };
        pending.refresh()?;
        let expected = match role {
            Role::Raw => Phase::NeedsResources,
            Role::Typed => Phase::AwaitClock,
        };
        if pending.phase() != Phase::RequestError && pending.phase() != expected {
            return Err(BoundaryError::Protocol("invalid prepare phase"));
        }
        Ok(pending)
    }
}

impl<'a> Pending<'a> {
    fn refresh(&mut self) -> Result<(), BoundaryError> {
        // SAFETY: actual unique owner and disjoint view; no resource mutation.
        let status =
            unsafe { trnm_worker_private_manual_view_v4(self.token.as_ptr(), &mut self.view) };
        if status != 0 {
            return Err(BoundaryError::Native(status));
        }
        let w = &self.view.words;
        let expected_role = match self.role {
            Role::Raw => 1,
            Role::Typed => 2,
        };
        if w[0] != u64::from_le_bytes(*b"WPMCVW04")
            || w[1] != 4
            || !(1..=5).contains(&w[2])
            || w[6] != self.token.as_ptr() as u64
            || w[7] != 4096
            || w[8] != expected_role
            || w[9] > 1
            || w[10] > 1
            || w[12] != 1
            || w[13] != u64::from(self.guard.is_some())
            || w[14] != 0
            || w[15] != 0
            || w[5] > 1
            || (w[4] as i64) < -1
            || (w[4] as i64) > i64::from(i32::MAX)
            || w[16] != u64::from_le_bytes(*b"TNWRPM01")
            || w[17] != 1
            || w[18] > 20
            || w[30] != 0
            || w[31] != 0
        {
            return Err(BoundaryError::Protocol("invalid live manual view"));
        }
        let status = decode_status(w[3])?;
        if (matches!(w[2], 1 | 4) == status.is_success())
            || (matches!(w[2], 4 | 5) != self.guard.is_some())
            || (w[18] != 0 && (w[19] != w[3] >> 32 || w[20] != u64::from(status.detail)))
        {
            return Err(BoundaryError::Protocol("manual phase/resource mismatch"));
        }
        match self.role {
            Role::Raw if w[9] != 0 || w[10] != 0 || w[11] != 0 || w[2] == 3 => {
                return Err(BoundaryError::Protocol("raw operation sampled clock"));
            }
            Role::Typed
                if w[32] != u64::from_le_bytes(*b"WPMSUB01")
                    || w[33] != 1
                    || !(1..=7).contains(&w[34])
                    || w[35] != w[3]
                    || (w[34] >= 3) != (w[10] == 1)
                    || (w[34] >= 4) != (w[9] == 1)
                    || (w[2] == 3 && w[34] != 3)
                    || (w[18] != 0 && w[34] < 6) =>
            {
                return Err(BoundaryError::Protocol("typed ordering mismatch"));
            }
            _ => {}
        }
        Ok(())
    }

    pub fn role(&self) -> Role {
        self.role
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

    /// The typed clock is called exactly once before parent creation or Rust
    /// locking. A real panic drops this owner while the custodian is untouched.
    pub fn sample_and_prepare(
        mut self,
        original_clock: impl FnOnce() -> u128,
    ) -> Result<Self, BoundaryError> {
        if self.role != Role::Typed
            || self.phase() != Phase::AwaitClock
            || self.guard.is_some()
            || self.view.words[9] != 0
        {
            return Err(BoundaryError::Protocol("typed clock requires AwaitClock"));
        }
        let millis = original_clock();
        // SAFETY: unique live frame and lossless actual Rust u128 sample.
        let status = unsafe {
            trnm_worker_private_typed_resume_v4(
                self.token.as_ptr(),
                millis as u64,
                (millis >> 64) as u64,
            )
        };
        if status != 0 {
            return Err(BoundaryError::Native(status));
        }
        self.refresh()?;
        if !matches!(self.phase(), Phase::RequestError | Phase::NeedsResources) {
            return Err(BoundaryError::Protocol("invalid typed resumed phase"));
        }
        Ok(self)
    }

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
        // SAFETY: this actual Rust guard precedes native context and File.
        let status = unsafe { trnm_worker_private_manual_acquire_v4(self.token.as_ptr()) };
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
        // SAFETY: a used loan prevents consuming Pending and closing its File.
        Some(unsafe { BorrowedFd::borrow_raw(descriptor) })
    }
    pub fn native_context_held(&self) -> bool {
        self.view.words[5] == 1
    }
    pub fn sampled_clock_calls(&self) -> u64 {
        self.view.words[9]
    }
    pub fn templates_completed(&self) -> bool {
        self.view.words[10] == 1
    }
    pub fn raw_result_words(&self) -> &[u64] {
        &self.view.words[16..32]
    }
    pub fn typed_result_words(&self) -> Option<&[u64]> {
        (self.role == Role::Typed).then_some(&self.view.words[32..64])
    }
}

impl BorrowedPendingFailure<'_> {
    pub fn role(&self) -> Role {
        self.pending.role()
    }
    pub fn status(&self) -> NativeStatus {
        decode_status(self.pending.view.words[3]).expect("validated native status")
    }
    pub fn stage(&self) -> Phase {
        self.pending.phase()
    }
    pub fn operation_stage(&self) -> u64 {
        self.pending.view.words[18]
    }
    pub fn typed_stage(&self) -> Option<u64> {
        (self.pending.role() == Role::Typed).then_some(self.pending.view.words[34])
    }
}

impl BorrowedPoisonedOwner<'_> {
    pub fn role(&self) -> Role {
        self.pending.role()
    }
    pub fn operation_stage(&self) -> u64 {
        self.pending.view.words[18]
    }
    pub fn typed_stage(&self) -> Option<u64> {
        (self.pending.role() == Role::Typed).then_some(self.pending.view.words[34])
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
        // SAFETY: unique owner, all loans ended. Valid release consumes native
        // resource rights once, retaining only outer typed mappings/frame.
        let native_status = unsafe {
            trnm_worker_private_manual_release_resources_v4(self.token.as_ptr(), &mut native)
        };
        let lock_after_native = self.owner.lock_observation();
        let poison_after_native = self.owner.is_poisoned();
        // This is the actual MutexGuard destructor, including natural poison
        // during unwind, after native File/context release and before typed
        // outer values are destroyed. No simulated poison flag exists.
        drop(self.guard.take());
        drop(self.poisoned_guard.take());
        let lock_after_guard = self.owner.lock_observation();
        let poison_after_guard = self.owner.is_poisoned();
        let mut mapping_release_return = i64::MIN;
        // SAFETY: the inactive, uniquely owned frame remains live, and its
        // borrowed typed allocations cannot be observed after this point.
        let destroy_status = unsafe {
            trnm_worker_private_manual_destroy_v4(self.token.as_ptr(), &mut mapping_release_return)
        };
        if let Some(release) = self.release {
            release.set(Some(ReleaseObservation {
                during_unwind,
                rust_lock_before_native_release: lock_before,
                rust_lock_after_native_release: lock_after_native,
                rust_lock_after_guard_drop: lock_after_guard,
                rust_poison_before_native_release: poison_before,
                rust_poison_after_native_release: poison_after_native,
                rust_poison_after_guard_drop: poison_after_guard,
                native_status,
                native,
                destroy_status,
                mapping_release_return,
            }));
        }
    }
}
