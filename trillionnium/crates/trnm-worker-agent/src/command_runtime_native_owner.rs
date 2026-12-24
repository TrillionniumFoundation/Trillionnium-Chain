//! The retained native shared Once and descendant owner in the real collector.
//!
//! Rust owns the immutable image mappings and each completed native result.
//! The native images perform all process observations, ownership decisions,
//! retries and descriptor cleanup. No Rust fallback runs after selection.
#[cfg(not(debug_assertions))]
compile_error!(
    "native Worker owner currently requires the reviewed debug File/OwnedFd drop profile"
);
use anyhow::{Context, Result};
use rustix::process::Pid;
use sha2::{Digest, Sha256};
use std::{ffi::c_void, ptr::NonNull, sync::OnceLock, time::Instant};

const SHARED_BYTES: usize = 40960;
const SHARED_RX: usize = 36864;
const REAP_BYTES: usize = 193432;
const STATE_BYTES: usize = 1114112;
const RECORD: usize = 768;

unsafe extern "C" {
    static trnm_worker_subreaper_shared_image: [u8; SHARED_BYTES];
    static trnm_worker_descendant_reap_image: [u8; REAP_BYTES];
    fn mmap(
        address: *mut c_void,
        length: usize,
        prot: i32,
        flags: i32,
        fd: i32,
        offset: i64,
    ) -> *mut c_void;
    fn mprotect(address: *mut c_void, length: usize, prot: i32) -> i32;
    fn munmap(address: *mut c_void, length: usize) -> i32;
    fn clock_gettime(clock: i32, value: *mut Timespec) -> i32;
}

#[repr(C)]
struct Timespec {
    seconds: i64,
    nanoseconds: i64,
}

struct Image {
    address: NonNull<u8>,
    length: usize,
}
// SAFETY: after construction the executable bytes never change. The shared
// image's only writable page is its source-reviewed atomic Once state. Its
// native ABI supports concurrent calls; no API resets or unmaps a live image.
unsafe impl Send for Image {}
unsafe impl Sync for Image {}

impl Image {
    fn load(raw: &[u8], executable_bytes: usize, expected: &str) -> Result<Self> {
        anyhow::ensure!(
            format!("{:x}", Sha256::digest(raw)) == expected,
            "source-bound Worker owner image differs"
        );
        let length = raw.len().checked_add(4095).context("owner image length")? & !4095;
        anyhow::ensure!(
            executable_bytes <= length && executable_bytes.is_multiple_of(4096),
            "owner image protection split"
        );
        // SAFETY: anonymous private storage starts RW, never RWX. No borrowed
        // pointer or descriptor is supplied to mmap.
        let address = unsafe { mmap(std::ptr::null_mut(), length, 3, 0x22, -1, 0) };
        if address as isize == -1 {
            return Err(std::io::Error::last_os_error().into());
        }
        let address = NonNull::new(address.cast::<u8>()).context("owner image null mapping")?;
        // SAFETY: the new exclusive mapping is at least raw.len() bytes. The
        // archive bytes remain immutable and do not alias the destination.
        unsafe {
            std::ptr::copy_nonoverlapping(raw.as_ptr(), address.as_ptr(), raw.len());
        }
        // SAFETY: page-aligned range belongs to the new mapping. The remaining
        // shared state page remains RW and is never executable.
        if unsafe { mprotect(address.as_ptr().cast(), executable_bytes, 5) } != 0 {
            let error = std::io::Error::last_os_error();
            // SAFETY: no entry has been called and no shared owner exists.
            unsafe {
                munmap(address.as_ptr().cast(), length);
            }
            return Err(error.into());
        }
        Ok(Self { address, length })
    }
    fn at(&self, offset: usize) -> *const u8 {
        assert!(offset < self.length);
        // SAFETY: checked in-range address; calling is restricted to the exact
        // reviewed SysV entries below.
        unsafe { self.address.as_ptr().add(offset) }
    }
}
struct Images {
    shared: Image,
    reap: Image,
}
static IMAGES: OnceLock<std::result::Result<Images, String>> = OnceLock::new();
#[cfg(test)]
pub(super) static INSTALL_CALLS: std::sync::atomic::AtomicUsize =
    std::sync::atomic::AtomicUsize::new(0);

fn images() -> Result<&'static Images> {
    match IMAGES.get_or_init(|| {
        let load = || -> Result<Images> {
            // SAFETY: the source-bound archive defines immutable objects with
            // precisely these lengths. The build helper checks the full bytes.
            let shared = unsafe { &trnm_worker_subreaper_shared_image };
            let reap = unsafe { &trnm_worker_descendant_reap_image };
            let shared = Image::load(shared, SHARED_RX, env!("TRNM_WORKER_SHARED_IMAGE_SHA256"))?;
            let reap = Image::load(
                reap,
                (REAP_BYTES + 4095) & !4095,
                env!("TRNM_WORKER_REAP_IMAGE_SHA256"),
            )?;
            Ok(Images { shared, reap })
        };
        load().map_err(|error| error.to_string())
    }) {
        Ok(images) => Ok(images),
        Err(error) => anyhow::bail!("worker native owner image: {error}"),
    }
}

#[derive(Clone, Copy)]
enum Owner {
    Shared,
    Reap,
}
struct State {
    address: NonNull<u8>,
    owner: Owner,
    image: &'static Image,
}
impl State {
    fn bytes(&self) -> &[u8] {
        // SAFETY: the successful native call exclusively returned this complete
        // allocation. It remains live until Drop and no native writer remains.
        unsafe { std::slice::from_raw_parts(self.address.as_ptr(), STATE_BYTES) }
    }
    fn record(&self, magic: &[u8; 8]) -> Result<&[u8]> {
        let value = &self.bytes()[RECORD..RECORD + 128];
        anyhow::ensure!(&value[..8] == magic, "worker native owner record identity");
        Ok(value)
    }
}
impl Drop for State {
    fn drop(&mut self) {
        match self.owner {
            Owner::Shared => {
                // SAFETY: this exact handle came from shared_install, has not
                // been released, and its single shared image remains alive.
                let release: unsafe extern "C" fn(*mut u8) -> i64 =
                    unsafe { std::mem::transmute(self.image.at(2024)) };
                // A refused unmap leaves the allocation live. As with an
                // allocator's deallocation, do not replace the operation's
                // semantic result, retry, or reuse this address. The otherwise
                // unreachable mapping then remains owned by the process until
                // exit; no second owner is constructed.
                let _status = unsafe { release(self.address.as_ptr()) };
            }
            Owner::Reap => {
                // SAFETY: same exclusive completed-state ownership. The exact
                // native release verifies no child descriptor/snapshot remains.
                let release: unsafe extern "C" fn(*mut u8) =
                    unsafe { std::mem::transmute(self.image.at(8624)) };
                unsafe {
                    release(self.address.as_ptr());
                }
            }
        }
    }
}
fn u32_at(raw: &[u8], offset: usize) -> u32 {
    u32::from_le_bytes(raw[offset..offset + 4].try_into().unwrap())
}
fn u64_at(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(raw[offset..offset + 8].try_into().unwrap())
}
fn typed_errno(value: u32) -> rustix::io::Errno {
    assert!((1..=4095).contains(&value), "native errno domain");
    rustix::io::Errno::from_raw_os_error(value as i32)
}
fn std_errno(value: u32) -> std::io::Error {
    assert!((1..=4095).contains(&value), "native errno domain");
    std::io::Error::from_raw_os_error(value as i32)
}
fn numeric_error(detail: u32) -> anyhow::Error {
    // ParseIntError carries exactly IntErrorKind; no token is retained by the
    // original type. Reconstruct that same public type using its public parser.
    let token = match detail {
        4 => "",
        5 => "x",
        6 => "4294967296",
        _ => panic!("native numeric kind"),
    };
    token.parse::<u32>().unwrap_err().into()
}
fn utf8_error(state: &[u8]) -> anyhow::Error {
    let length: usize = u64_at(state, 280).try_into().expect("proc bytes fit usize");
    assert!(length <= 1024 * 1024, "native proc byte bound");
    // The derived reaper copies a failing snapshot before releasing it. This
    // retains valid_up_to/error_len, including an incomplete trailing sequence.
    std::str::from_utf8(&state[4096..4096 + length])
        .unwrap_err()
        .into()
}
fn identity_error(kind: u32, detail: u32, state: &[u8]) -> anyhow::Error {
    match kind {
        1 => anyhow::anyhow!("worker proc unavailable"),
        2 => std_errno(detail).into(),
        3 => match detail {
            1 => utf8_error(state),
            2 => anyhow::anyhow!("worker proc stat shape"),
            3 => anyhow::anyhow!("worker proc pid"),
            4..=6 => numeric_error(detail),
            7 => anyhow::anyhow!("worker proc stat fields"),
            _ => panic!("native identity parse kind"),
        },
        4 => anyhow::anyhow!("worker proc input limit"),
        _ => panic!("native identity category"),
    }
}

// Same public Debug representation as the pinned rustix WaitIdStatus, from the
// actual Linux siginfo bytes. No private Rust layout is manufactured.
struct WaitStatus<'a>(&'a [u8]);
impl std::fmt::Debug for WaitStatus<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let code = u32_at(self.0, 8);
        let status = u32_at(self.0, 24) as i32;
        let mut value = f.debug_struct("WaitIdStatus");
        value
            .field("stopped", &(code == 5))
            .field("exited", &(code == 1))
            .field("killed", &(code == 2))
            .field("trapped", &(code == 4))
            .field("dumped", &(code == 3))
            .field("continued", &(code == 6));
        if code == 5 {
            value.field("stopping_signal", &status);
        }
        if code == 4 {
            value.field("trapping_signal", &status);
        }
        if code == 1 {
            value.field("exit_status", &status);
        }
        if code == 2 || code == 3 {
            value.field("terminating_signal", &status);
        }
        value.finish()
    }
}
fn install_result(record: &[u8], state: &[u8]) -> Result<()> {
    if u32_at(record, 12) == 0 {
        anyhow::ensure!(u32_at(record, 16) == 8, "native shared success stage");
        return Ok(());
    }
    let detail = u32_at(record, 20);
    match u32_at(record, 16) {
        1 => {
            let saved: std::result::Result<(), String> =
                Err(typed_errno(u32_at(record, 28)).to_string());
            anyhow::bail!("worker subreaper install: {saved:?}")
        }
        2 | 6 => Err(typed_errno(detail).into()),
        3 => anyhow::bail!("worker subreaper was disabled"),
        4 => Err(identity_error(
            u32_at(record, 76),
            u32_at(record, 80),
            state,
        )),
        5 => Err(std_errno(detail).into()),
        7 => {
            let raw = u64_at(record, 112) as i64;
            if raw < 0 {
                let error = typed_errno((-raw).try_into().expect("wait errno"));
                let other: std::result::Result<Option<WaitStatus<'_>>, _> = Err(error);
                anyhow::bail!("worker pidfd wait availability: {other:?}");
            }
            assert_eq!(raw, 0);
            let information = &state[1088..1216];
            let status = (u32_at(information, 16) != 0).then_some(WaitStatus(information));
            let other: std::result::Result<_, rustix::io::Errno> = Ok(status);
            anyhow::bail!("worker pidfd wait availability: {other:?}")
        }
        _ => panic!("native shared failure stage"),
    }
}
fn shared_state() -> Result<State> {
    let images = images()?;
    // SAFETY: exact immutable SysV private entry, single process-wide image.
    let invoke: unsafe extern "C" fn() -> usize =
        unsafe { std::mem::transmute(images.shared.at(744)) };
    #[cfg(test)]
    INSTALL_CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let returned = unsafe { invoke() };
    if returned >= usize::MAX - 4094 {
        return Err(std_errno((0usize.wrapping_sub(returned)) as u32).into());
    }
    Ok(State {
        address: NonNull::new(returned as *mut u8).context("native shared null result")?,
        owner: Owner::Shared,
        image: &images.shared,
    })
}
fn install_observed() -> Result<[u8; 128]> {
    let state = shared_state()?;
    let record = state.record(b"WSHC0001")?;
    install_result(record, state.bytes())?;
    Ok(record.try_into().unwrap())
}
pub(super) fn install() -> Result<()> {
    install_observed().map(|_| ())
}

fn deadline_nanos(deadline: Instant) -> Result<u64> {
    let mut sampled = Timespec {
        seconds: 0,
        nanoseconds: 0,
    };
    // SAFETY: fixed Linux x86-64 timespec layout and writable complete storage.
    // This pair uses public APIs; it never inspects Instant's private layout.
    if unsafe { clock_gettime(1, &mut sampled) } != 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    let after = Instant::now();
    assert!(sampled.seconds >= 0 && (0..1_000_000_000).contains(&sampled.nanoseconds));
    let origin = (sampled.seconds as u128) * 1_000_000_000 + sampled.nanoseconds as u128;
    // The monotonic sample precedes Instant::now, so the conversion can only
    // shorten by the sampling interval, never extend the caller's deadline.
    let limit = origin + deadline.saturating_duration_since(after).as_nanos();
    limit
        .try_into()
        .context("worker native cleanup deadline range")
}
fn reap_result(record: &[u8], state: &[u8]) -> Result<()> {
    let detail = u32_at(record, 12);
    match u32_at(record, 8) {
        0 => Ok(()),
        1 => Err(std_errno(detail).into()),
        2 => Err(typed_errno(detail).into()),
        3 => Err(numeric_error(detail)),
        4 => Err(utf8_error(state)),
        5 => Err(anyhow::anyhow!(match detail {
            2 => "worker proc stat shape",
            3 => "worker proc pid",
            7 => "worker proc stat fields",
            16 => "worker leader identity missing",
            17 => "worker leader ownership changed",
            18 => "worker leader pin missing",
            19 => "worker leader identity changed",
            20 => "worker adopted child identity changed",
            21 => "worker child pid",
            _ => panic!("native ownership detail"),
        })),
        6 => anyhow::bail!("worker proc input limit"),
        7 => anyhow::bail!("worker descendant cleanup deadline"),
        8 => anyhow::bail!("worker task id"),
        9 => anyhow::bail!("worker task id shape"),
        10 => Err(i32::try_from(u32::MAX).unwrap_err().into()),
        _ => panic!("native reaper category"),
    }
}
fn reap_observed(group: Pid, deadline: Instant) -> Result<[u8; 128]> {
    let images = images()?;
    let deadline = deadline_nanos(deadline)?;
    // SAFETY: only the existing owned group and bounded deadline are supplied.
    // No caller-supplied proc bytes, children list, or snapshot enters the ABI.
    let invoke: unsafe extern "C" fn(u32, u64) -> *mut u8 =
        unsafe { std::mem::transmute(images.reap.at(8368)) };
    let pointer = unsafe { invoke(group.as_raw_nonzero().get() as u32, deadline) };
    let state = State {
        address: NonNull::new(pointer).context("native reap null result")?,
        owner: Owner::Reap,
        image: &images.reap,
    };
    let record = state.record(b"WDRP0001")?;
    reap_result(record, state.bytes())?;
    Ok(record.try_into().unwrap())
}
pub(super) fn reap(group: Pid, deadline: Instant) -> Result<()> {
    reap_observed(group, deadline).map(|_| ())
}

#[cfg(test)]
#[path = "../../../../hia/tests/rust_worker_native_owner_composition.rs"]
mod tests;
