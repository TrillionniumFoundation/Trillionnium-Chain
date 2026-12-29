//! Ordinary transport for the exact WSCO0001 shared native image.
//! Syscalls, parsing, Once state and business outcomes remain native-owned.
use anyhow::{anyhow, Error, Result};
use sha2::{Digest, Sha256};
use std::{
    ffi::{c_char, c_int, c_void, CStr},
    fmt, io,
    sync::OnceLock,
};

const IMAGE: &[u8; 40960] = include_bytes!(env!("TRNM_WORKER_SUBREAPER_IMAGE"));
const IMAGE_SHA256: &str = "e50758cddb89b92be9123ad4a1b31255f6befc583d571efda43695e449e49cea";
// Full-file qualification identity: 74e5624e4c170ab0583b76f7dd2ccbb84a97abdfbb3aeccd8b20780d2fcbfbfa.
// Runtime admission reads only loader-provided immutable mappings, so it adds
// no open/read/close operation before the original syscall fault boundary.
const LIBC_HEADER_BYTES: usize = 904;
const LIBC_HEADER_SHA256: &str = "fe27e705e9a99c1f73907f42584500fa74112a0f2c72fd1bf001cd1c34a42384";
const LIBC_RO_LOADS: &[(usize, usize, &str)] = &[
    (
        0,
        162296,
        "e386f4b993215223c4e75e26b0c9308563bcde7740d2d958655f1d1804841099",
    ),
    (
        163840,
        1669657,
        "3ad6522dc366f6ca7e3d52a54b6135add484d3fc316a9d7852026d8561647d85",
    ),
    (
        1835008,
        318448,
        "87f5f2d69cb5613e0d80c1dd38d3b1259d89447f0df687947e8c4f62bf28ab75",
    ),
];
const STATE: usize = 36864;
const PIDFD_CALLBACK: usize = 2496;
const MEMORY: usize = 1114112;
const MAGIC: &[u8; 8] = b"WSCO0001";

type Install = unsafe extern "C" fn() -> usize;
type Snapshot = unsafe extern "C" fn(usize, *mut u8) -> i64;
type Release = unsafe extern "C" fn(usize) -> i64;

#[repr(C)]
struct DlInfo {
    name: *const c_char,
    base: *mut c_void,
    symbol: *const c_char,
    address: *mut c_void,
}
unsafe extern "C" {
    fn mmap(
        address: *mut c_void,
        bytes: usize,
        prot: c_int,
        flags: c_int,
        descriptor: c_int,
        offset: i64,
    ) -> *mut c_void;
    fn mprotect(address: *mut c_void, bytes: usize, prot: c_int) -> c_int;
    fn munmap(address: *mut c_void, bytes: usize) -> c_int;
    fn dladdr(address: *const c_void, information: *mut DlInfo) -> c_int;
    fn opendir(path: *const c_char) -> *mut c_void;
    fn gnu_get_libc_version() -> *const c_char;
}

#[derive(Clone, Debug)]
struct LoadFailure(String);
impl fmt::Display for LoadFailure {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}
impl std::error::Error for LoadFailure {}

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn check_libc() -> std::result::Result<(), LoadFailure> {
    let mut info = DlInfo {
        name: std::ptr::null(),
        base: std::ptr::null_mut(),
        symbol: std::ptr::null(),
        address: std::ptr::null_mut(),
    };
    let symbol = opendir as *const () as *const c_void;
    // SAFETY: an actual process symbol and a live C-layout output record.
    if unsafe { dladdr(symbol, &mut info) } != 1 || info.base.is_null() {
        return Err(LoadFailure(
            "native subreaper cannot identify loaded libc".into(),
        ));
    }
    // SAFETY: dladdr returned the live loader-owned base. The fixed 904-byte
    // header is checked before any segment is read; all following extents are
    // the exact non-writable PT_LOAD ranges of that qualified ELF header.
    let header = unsafe { std::slice::from_raw_parts(info.base.cast::<u8>(), LIBC_HEADER_BYTES) };
    if digest(header) != LIBC_HEADER_SHA256 {
        return Err(LoadFailure(
            "unreviewed native subreaper libc ELF header".into(),
        ));
    }
    for &(offset, bytes, expected) in LIBC_RO_LOADS {
        // SAFETY: the verified full header specifies this readable live span.
        let raw = unsafe { std::slice::from_raw_parts(info.base.cast::<u8>().add(offset), bytes) };
        if digest(raw) != expected {
            return Err(LoadFailure(
                "unreviewed native subreaper loaded libc bytes".into(),
            ));
        }
    }
    let address = symbol as usize;
    let text = info.base as usize + 163840;
    if !(text..text + 1669657).contains(&address) {
        return Err(LoadFailure(
            "native subreaper directory symbol is outside qualified libc text".into(),
        ));
    }
    // SAFETY: the actual libc version entry returns a lifetime-valid C string.
    let version = unsafe { gnu_get_libc_version() };
    if version.is_null() || unsafe { CStr::from_ptr(version).to_bytes() } != b"2.43" {
        return Err(LoadFailure(
            "native subreaper libc version differs from qualified bytes".into(),
        ));
    }
    Ok(())
}

fn selected_pidfd_callback() -> usize {
    #[cfg(any(
        all(feature = "worker-pidfd-candidate", worker_pidfd_hia),
        worker_subreaper_pidfd_probe
    ))]
    {
        super::ordinary_pidfd_open as *const () as usize
    }
    #[cfg(not(any(
        all(feature = "worker-pidfd-candidate", worker_pidfd_hia),
        worker_subreaper_pidfd_probe
    )))]
    {
        0
    }
}

#[derive(Debug)]
struct Mapping {
    _base: usize,
    _pidfd_callback: usize,
    install: Install,
    snapshot: Snapshot,
    release: Release,
}

impl Mapping {
    fn new() -> std::result::Result<Self, LoadFailure> {
        check_libc()?;
        if digest(IMAGE) != IMAGE_SHA256
            || IMAGE[STATE] != 3
            || IMAGE[STATE + 1..].iter().any(|byte| *byte != 0)
        {
            return Err(LoadFailure(
                "native subreaper complete image differs".into(),
            ));
        }
        // SAFETY: one anonymous private live span, initially RW and never RWX.
        let address = unsafe { mmap(std::ptr::null_mut(), IMAGE.len(), 3, 34, -1, 0) };
        if address as isize == -1 {
            return Err(LoadFailure(format!(
                "native subreaper image mapping: {}",
                io::Error::last_os_error()
            )));
        }
        // SAFETY: the exact source and private mapping are valid and disjoint.
        unsafe {
            std::ptr::copy_nonoverlapping(IMAGE.as_ptr(), address.cast::<u8>(), IMAGE.len());
        }
        let callback = selected_pidfd_callback();
        // SAFETY: the complete verified image has a zero, aligned 8-byte slot.
        // Only the fixed compiled ordinary adapter address can be selected.
        // This sole relocation is written before the entire prefix becomes RX.
        if IMAGE[PIDFD_CALLBACK..PIDFD_CALLBACK + 8] != [0; 8] {
            unsafe {
                munmap(address, IMAGE.len());
            }
            return Err(LoadFailure(
                "native pidfd callback slot is not canonical".into(),
            ));
        }
        unsafe {
            address
                .cast::<u8>()
                .add(PIDFD_CALLBACK)
                .cast::<usize>()
                .write(callback);
        }
        // SAFETY: page-aligned mapping; only its code prefix becomes RX.
        if unsafe { mprotect(address, STATE, 5) } != 0 {
            let error = io::Error::last_os_error();
            // SAFETY: this mapping has no caller and no published entry.
            unsafe {
                munmap(address, IMAGE.len());
            }
            return Err(LoadFailure(format!(
                "native subreaper RX protection: {error}"
            )));
        }
        let base = address as usize;
        // SAFETY: exact verified image, fixed checked System V entries and held lifetime.
        let (install, snapshot, release) = unsafe {
            (
                std::mem::transmute::<usize, Install>(base + 744),
                std::mem::transmute::<usize, Snapshot>(base + 1768),
                std::mem::transmute::<usize, Release>(base + 2024),
            )
        };
        Ok(Self {
            _base: base,
            _pidfd_callback: callback,
            install,
            snapshot,
            release,
        })
    }
}

// Exactly one image and private native Once for the lifetime of this process.
// A completed mapping and native Once are inherited by fork without PID resets.
static IMAGE_OWNER: OnceLock<std::result::Result<Mapping, LoadFailure>> = OnceLock::new();

fn image() -> Result<&'static Mapping> {
    IMAGE_OWNER
        .get_or_init(Mapping::new)
        .as_ref()
        .map_err(|error| Error::new(error.clone()))
}

#[derive(Debug)]
struct AbiViolation(&'static str);
impl fmt::Display for AbiViolation {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "native subreaper ABI integrity: {}", self.0)
    }
}
impl std::error::Error for AbiViolation {}

fn abi<T>(message: &'static str) -> Result<T> {
    Err(AbiViolation(message).into())
}

#[derive(Debug)]
struct OwnedResult {
    image: &'static Mapping,
    address: usize,
    owned: bool,
}
impl OwnedResult {
    fn new(image: &'static Mapping) -> Result<Self> {
        // SAFETY: held exact image; no caller-provided process identity or pointer.
        let address = unsafe { (image.install)() };
        if address >= usize::MAX - 4094 {
            return Err(io::Error::from_raw_os_error(-(address as isize) as i32).into());
        }
        if address == 0 || address & 4095 != 0 {
            return abi("native result alignment");
        }
        Ok(Self {
            image,
            address,
            owned: true,
        })
    }

    fn snapshot(&self) -> Result<[u8; 128]> {
        let mut raw = [0_u8; 128];
        // SAFETY: exclusive live result and a disjoint writable complete record.
        let status = unsafe { (self.image.snapshot)(self.address, raw.as_mut_ptr()) };
        if status != 0 {
            return abi("native snapshot refusal");
        }
        if &raw[..8] != MAGIC
            || u32_at(&raw, 8) != 1
            || u32_at(&raw, 12) > 1
            || !(1..=9).contains(&u32_at(&raw, 16))
            || !(1..=2).contains(&u32_at(&raw, 24))
            || u64_at(&raw, 32) == 0
            || u64_at(&raw, 40) != 1
        {
            return abi("native record shape");
        }
        Ok(raw)
    }

    fn bytes(&self, at: usize, length: usize) -> Result<&[u8]> {
        if at.checked_add(length).is_none_or(|end| end > MEMORY) {
            return abi("held result extent");
        }
        // SAFETY: exact native private allocation geometry, exclusive live ownership.
        // No syscall, path read or successful parse is performed by this transport.
        Ok(unsafe { std::slice::from_raw_parts((self.address + at) as *const u8, length) })
    }

    fn release(mut self) -> std::result::Result<(), ReleaseFailure> {
        // SAFETY: exact release entry consumes this exclusive mapping only on success.
        let status = unsafe { (self.image.release)(self.address) };
        if status == 0 {
            self.owned = false;
            return Ok(());
        }
        let error = (-4095..=-1)
            .contains(&status)
            .then(|| io::Error::from_raw_os_error(-status as i32));
        Err(ReleaseFailure {
            status,
            error,
            held: Some(self),
        })
    }
}

impl Drop for OwnedResult {
    fn drop(&mut self) {
        if self.owned {
            // SAFETY: failure never marks ownership released; a final best-effort
            // cleanup is permitted. Refusal is never reported as install success.
            if unsafe { (self.image.release)(self.address) } == 0 {
                self.owned = false;
            }
        }
    }
}

#[derive(Debug)]
pub struct ReleaseFailure {
    status: i64,
    error: Option<io::Error>,
    held: Option<OwnedResult>,
}
impl fmt::Display for ReleaseFailure {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match &self.error {
            Some(error) => write!(f, "native subreaper result release: {error}"),
            None => write!(
                f,
                "native subreaper result release: invalid ABI status {}",
                self.status
            ),
        }
    }
}
impl std::error::Error for ReleaseFailure {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        self.error
            .as_ref()
            .map(|error| error as &(dyn std::error::Error + 'static))
    }
}
impl Drop for ReleaseFailure {
    fn drop(&mut self) {
        // Dropping the explicitly failed operation retains its held mapping
        // until this owned cleanup attempt. Persistent kernel refusal can leak
        // the allocation until process exit; it is never labelled released.
        drop(self.held.take());
    }
}

fn u32_at(raw: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(raw[at..at + 4].try_into().unwrap())
}
fn i32_at(raw: &[u8], at: usize) -> i32 {
    i32::from_le_bytes(raw[at..at + 4].try_into().unwrap())
}
fn u64_at(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}
fn i64_at(raw: &[u8], at: usize) -> i64 {
    i64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}

enum Outcome {
    Return(Result<()>),
    DirectoryDropPanic(i32),
}

fn native_errno(value: u32) -> Result<rustix::io::Errno> {
    if !(1..=4095).contains(&value) {
        return abi("invalid syscall errno");
    }
    Ok(rustix::io::Errno::from_raw_os_error(value as i32))
}

fn proc_error(result: &OwnedResult, raw: &[u8; 128]) -> Result<Error> {
    let kind = u32_at(raw, 76);
    let detail = u32_at(raw, 80);
    let reader = result.bytes(256, 64)?;
    if &reader[..8] != b"WPIO0001" || u32_at(reader, 8) != kind || u32_at(reader, 12) != detail {
        return abi("held proc result differs");
    }
    match (kind, detail) {
        (1, 2) => Ok(anyhow!("worker proc unavailable")),
        (2, errno) if (1..=4095).contains(&errno) => {
            Ok(io::Error::from_raw_os_error(errno as i32).into())
        }
        (3, 1) => {
            let length = u64_at(reader, 24);
            if length > (1 << 20) {
                return abi("failed UTF-8 input extent");
            }
            let bytes = result.bytes(4096, length as usize)?;
            // Exact standard error metadata is recovered only after native
            // UTF-8 refusal, from that same captured input, without rereading it.
            match std::str::from_utf8(bytes) {
                Err(error) => Ok(error.into()),
                Ok(_) => abi("native UTF-8 refusal lacks original error"),
            }
        }
        (3, 2) => Ok(anyhow!("worker proc stat shape")),
        (3, 3) => Ok(anyhow!("worker proc pid")),
        (3, 4) => Ok("".parse::<u32>().unwrap_err().into()),
        (3, 5) => Ok("x".parse::<u32>().unwrap_err().into()),
        (3, 6) => Ok("4294967296".parse::<u32>().unwrap_err().into()),
        (3, 7) => Ok(anyhow!("worker proc stat fields")),
        (4, 100) if u64_at(reader, 24) == (1 << 20) + 1 => Ok(anyhow!("worker proc input limit")),
        _ => abi("unknown original proc failure"),
    }
}

// Error-message metadata only. This reproduces pinned rustix 1.1.6's public
// WaitIdStatus Debug fields from the very same retained kernel siginfo bytes.
// It never chooses success: every non-ECHILD wait result remains a refusal.
struct WaitDebug {
    code: i32,
    status: i32,
}
impl fmt::Debug for WaitDebug {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut s = f.debug_struct("WaitIdStatus");
        s.field("stopped", &(self.code == 5));
        s.field("exited", &(self.code == 1));
        s.field("killed", &(self.code == 2));
        s.field("trapped", &(self.code == 4));
        s.field("dumped", &(self.code == 3));
        s.field("continued", &(self.code == 6));
        if self.code == 5 {
            s.field("stopping_signal", &self.status);
        }
        if self.code == 4 {
            s.field("trapping_signal", &self.status);
        }
        if self.code == 1 {
            s.field("exit_status", &self.status);
        }
        if self.code == 2 || self.code == 3 {
            s.field("terminating_signal", &self.status);
        }
        s.finish()
    }
}

fn decode(result: &OwnedResult, raw: &[u8; 128]) -> Result<Outcome> {
    let stage = u32_at(raw, 16);
    let detail = u32_at(raw, 20);
    let cache = u32_at(raw, 24);
    let initial = u32_at(raw, 28);
    let panic_marker = u32_at(raw, 84);
    if (cache == 1 && initial != 0)
        || (cache == 2 && !(1..=4095).contains(&initial))
        || panic_marker != u32::from(stage == 9)
    {
        return abi("cache or panic marker differs");
    }
    if stage == 8 {
        if u32_at(raw, 12) != 0
            || detail != 0
            || cache != 1
            || u32_at(raw, 76) != 0
            || i64_at(raw, 112) != -10
        {
            return abi("native success shape");
        }
        return Ok(Outcome::Return(Ok(())));
    }
    if u32_at(raw, 12) != 1 {
        return abi("native failed stage shape");
    }
    let error = match stage {
        1 => {
            if cache != 2 || detail != initial {
                return abi("cached SET failure differs");
            }
            let cached: std::result::Result<(), String> = Err(native_errno(detail)?.to_string());
            anyhow!("worker subreaper install: {cached:?}")
        }
        2 => Error::new(native_errno(detail)?),
        3 if detail == 0 => anyhow!("worker subreaper was disabled"),
        4 => proc_error(result, raw)?,
        5 => {
            native_errno(detail)?;
            Error::new(io::Error::from_raw_os_error(detail as i32))
        }
        6 => Error::new(native_errno(detail)?),
        7 => {
            let status = i64_at(raw, 112);
            if status < 0 {
                if status == -10 || -status != i64::from(detail) {
                    return abi("wait errno differs");
                }
                let other: std::result::Result<Option<WaitDebug>, rustix::io::Errno> =
                    Err(native_errno(detail)?);
                anyhow!("worker pidfd wait availability: {other:?}")
            } else {
                if detail != 0 {
                    return abi("unexpected successful wait detail");
                }
                let info = result.bytes(1088, 128)?;
                let value = if i32_at(info, 16) == 0 {
                    None
                } else {
                    Some(WaitDebug {
                        code: i32_at(info, 8),
                        status: i32_at(info, 24),
                    })
                };
                let other: std::result::Result<Option<WaitDebug>, rustix::io::Errno> = Ok(value);
                anyhow!("worker pidfd wait availability: {other:?}")
            }
        }
        9 => {
            native_errno(detail)?;
            if detail == 4
                || i64_at(raw, 96) != -i64::from(detail)
                || i64_at(raw, 104) != -4096
                || i64_at(raw, 112) != -4096
                || cache != 1
            {
                return abi("directory-drop panic state differs");
            }
            return Ok(Outcome::DirectoryDropPanic(detail as i32));
        }
        _ => return abi("unclassified native stage"),
    };
    Ok(Outcome::Return(Err(error)))
}

#[cfg(any(test, worker_subreaper_probe))]
#[derive(Clone, Copy)]
pub struct Probe {
    pub raw: [u8; 128],
    pub handle: usize,
    pub image_base: usize,
    pub pidfd_callback: usize,
    pub released: bool,
}
#[cfg(any(test, worker_subreaper_probe))]
std::thread_local! {
    static LAST: std::cell::Cell<Option<Probe>> = const { std::cell::Cell::new(None) };
}

pub fn install() -> Result<()> {
    let image = image()?;
    let result = OwnedResult::new(image)?;
    let raw = result.snapshot()?;
    #[cfg(any(test, worker_subreaper_probe))]
    LAST.with(|slot| {
        slot.set(Some(Probe {
            raw,
            handle: result.address,
            image_base: image._base,
            pidfd_callback: image._pidfd_callback,
            released: false,
        }))
    });
    let outcome = decode(&result, &raw);
    result.release().map_err(Error::new)?;
    #[cfg(any(test, worker_subreaper_probe))]
    LAST.with(|slot| {
        if let Some(mut probe) = slot.get() {
            probe.released = true;
            slot.set(Some(probe));
        }
    });
    match outcome? {
        Outcome::Return(result) => result,
        Outcome::DirectoryDropPanic(errno) => {
            panic!(
                "unexpected error during closedir: {:?}",
                io::Error::from_raw_os_error(errno)
            );
        }
    }
}

#[cfg(any(test, worker_subreaper_probe))]
pub fn probe_take() -> Option<Probe> {
    LAST.with(|slot| slot.take())
}

#[cfg(any(test, worker_subreaper_probe))]
pub fn probe_mapping() -> Result<usize> {
    image().map(|image| image._base)
}
