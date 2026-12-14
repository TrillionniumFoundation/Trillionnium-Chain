//! Versioned resource custody prerequisite; this does not submit a record.
//!
//! The real Rust guard exists before native context/File acquisition. The
//! caller supplies the actual clock primitive once, in Rust. If it unwinds,
//! `Pending::drop` releases the File and native context, then the ordinary Rust
//! field destructor drops the still-held guard and poisons its mutex naturally.
//! The frozen v1/v2 entrypoints do not participate in this new Rust custodian.
use std::cell::Cell;
use std::ffi::{c_void, CStr};
use std::marker::PhantomData;
use std::os::fd::{BorrowedFd, RawFd};
use std::ptr::NonNull;
use std::rc::Rc;
use std::sync::{Mutex, MutexGuard, OnceLock, TryLockError};

unsafe extern "C" {
    fn trnm_worker_private_owner_context_v1() -> *mut c_void;
    fn trnm_worker_private_resource_acquire_v3(
        context: *mut c_void,
        path: *const u8,
        token: *mut *mut c_void,
    ) -> u64;
    fn trnm_worker_private_resource_release_v3(
        token: *mut c_void,
        observation: *mut NativeRelease,
    ) -> u64;
    fn trnm_worker_private_resource_fd_v3(token: *const c_void) -> i64;
    fn trnm_worker_private_resource_metadata_v3(token: *const c_void, out: *mut u8) -> u64;
    fn trnm_worker_private_resource_context_state_v3(context: *const c_void) -> u64;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AcquireError {
    Poisoned,
    Native(u64),
    InvalidProtocol,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LockObservation {
    Uninitialized,
    Available,
    Held,
    Poisoned,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default)]
pub struct NativeRelease {
    pub magic: u64,
    pub version: u64,
    pub file_close_return: i64,
    pub context_before_close: u64,
    pub context_after_close: u64,
    pub fd_after_close: i64,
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

/// One Rust custodian for every prerequisite role in this image.
/// Its constructor and fields are private, and there is no Clone/Default API.
pub struct Owner {
    lock: OnceLock<Mutex<()>>,
}

static CUSTODIAN: Owner = Owner {
    lock: OnceLock::new(),
};

impl Owner {
    pub fn global() -> &'static Self {
        &CUSTODIAN
    }

    pub fn mutex_identity(&self) -> Option<usize> {
        self.lock
            .get()
            .map(|lock| std::ptr::from_ref(lock) as usize)
    }

    pub fn is_poisoned(&self) -> Option<bool> {
        self.lock.get().map(Mutex::is_poisoned)
    }

    pub fn lock_observation(&self) -> LockObservation {
        let Some(lock) = self.lock.get() else {
            return LockObservation::Uninitialized;
        };
        match lock.try_lock() {
            Ok(_) => LockObservation::Available,
            Err(TryLockError::WouldBlock) => LockObservation::Held,
            Err(TryLockError::Poisoned(_)) => LockObservation::Poisoned,
        }
    }

    pub fn native_context_identity(&self) -> usize {
        // SAFETY: the one retained native image owns this static context for
        // the entire process; this function does not acquire it or a File.
        unsafe { trnm_worker_private_owner_context_v1() as usize }
    }

    pub fn native_context_state(&self) -> u64 {
        // SAFETY: the opaque context came from this exact image. The observer
        // only reads its aligned synchronization word; it never mutates it.
        unsafe {
            trnm_worker_private_resource_context_state_v3(trnm_worker_private_owner_context_v1())
        }
    }

    /// Acquire only resources. The parent exists; no line or history is read.
    pub fn raw<'a>(
        &'a self,
        path: &CStr,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
    ) -> Result<Pending<'a>, AcquireError> {
        let guard = self
            .lock
            .get_or_init(|| Mutex::new(()))
            .lock()
            .map_err(|_| AcquireError::Poisoned)?;
        let mut token = std::ptr::null_mut();
        // SAFETY: path is a live C string for this call. The output slot is
        // uniquely writable. The real Rust guard above remains live here.
        let status = unsafe {
            trnm_worker_private_resource_acquire_v3(
                trnm_worker_private_owner_context_v1(),
                path.as_ptr().cast(),
                &mut token,
            )
        };
        if status != 0 {
            return Err(AcquireError::Native(status));
        }
        let token = NonNull::new(token).ok_or(AcquireError::InvalidProtocol)?;
        Ok(Pending {
            token,
            owner: self,
            release,
            _guard: guard,
            _thread_affine: PhantomData,
        })
    }

    /// The clock is sampled once while the File and both guards remain held.
    /// No frozen native submission entry is called or recursively reacquired.
    pub fn automatic_clock<'a>(
        &'a self,
        path: &CStr,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
        original_clock: impl FnOnce() -> u128,
    ) -> Result<Sampled<'a>, AcquireError> {
        let pending = self.raw(path, release)?;
        let millis = original_clock();
        Ok(Sampled { millis, pending })
    }

    /// Typed-manual ordering: its single clock call precedes owner acquisition.
    pub fn typed_clock<'a>(
        &'a self,
        path: &CStr,
        release: Option<&'a Cell<Option<ReleaseObservation>>>,
        original_clock: impl FnOnce() -> u128,
    ) -> Result<Sampled<'a>, AcquireError> {
        let millis = original_clock();
        let pending = self.raw(path, release)?;
        Ok(Sampled { millis, pending })
    }
}

/// Owns a live File/flock/native context and the real Rust MutexGuard.
/// Neither the token nor this value can be cloned, forged, Send, or Sync.
pub struct Pending<'a> {
    token: NonNull<c_void>,
    owner: &'a Owner,
    release: Option<&'a Cell<Option<ReleaseObservation>>>,
    // Drop for Pending runs before field destructors; this real guard is not
    // explicitly released, replaced, or manually marked poisoned anywhere.
    _guard: MutexGuard<'a, ()>,
    _thread_affine: PhantomData<Rc<()>>,
}

pub struct Sampled<'a> {
    pub millis: u128,
    pub pending: Pending<'a>,
}

impl Pending<'_> {
    pub fn file(&self) -> BorrowedFd<'_> {
        // SAFETY: self uniquely owns the native token and cannot be dropped
        // while this returned borrow is subsequently used by safe Rust.
        let descriptor = unsafe { trnm_worker_private_resource_fd_v3(self.token.as_ptr()) };
        let descriptor = RawFd::try_from(descriptor).expect("native custody FD extent");
        assert!(descriptor >= 0, "native custody File is live");
        // SAFETY: the native token retains this descriptor until self drops.
        unsafe { BorrowedFd::borrow_raw(descriptor) }
    }

    pub fn normalized_metadata(&self) -> [u8; 144] {
        let mut bytes = [0; 144];
        // SAFETY: self keeps the token alive, and bytes is a disjoint writable
        // 144-byte destination. The snapshot is copied without new IO.
        let status = unsafe {
            trnm_worker_private_resource_metadata_v3(self.token.as_ptr(), bytes.as_mut_ptr())
        };
        assert_eq!(status, 0, "native custody metadata is live");
        bytes
    }
}

impl Drop for Pending<'_> {
    fn drop(&mut self) {
        let during_unwind = std::thread::panicking();
        let before = self.owner.lock_observation();
        let poison_before = self.owner.is_poisoned();
        let mut native = NativeRelease::default();
        // SAFETY: this is the unique owning destructor. File borrows cannot
        // outlive it; the real Rust guard is still a field of self. No Rust
        // callback or Rust unwind crosses this FFI call.
        let status =
            unsafe { trnm_worker_private_resource_release_v3(self.token.as_ptr(), &mut native) };
        if let Some(release) = self.release {
            release.set(Some(ReleaseObservation {
                during_unwind,
                rust_lock_before_native_release: before,
                rust_lock_after_native_release: self.owner.lock_observation(),
                rust_poison_before_native_release: poison_before,
                rust_poison_after_native_release: self.owner.is_poisoned(),
                native_status: status,
                native,
            }));
        }
        // Rust now drops _guard. During actual unwind, that destructor marks
        // this same mutex poisoned; there is deliberately no set/clear bit.
    }
}

#[path = "../../../../../hia/platform/worker_private_automatic_continuation_v3/rust_boundary.rs"]
pub mod automatic;

#[path = "../../../../../hia/platform/worker_private_manual_continuation_v4/rust_boundary.rs"]
pub mod manual;

#[path = "../../../../../hia/platform/worker_private_automatic_continuation_v5/rust_boundary.rs"]
pub mod automatic_v5;
