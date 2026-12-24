//! Safe access to the source-bound shared private owner.
//!
//! This boundary prerequisite does not select the ordinary Worker. Native status
//! categories are retained; no anyhow/rustix/Serde type equivalence is claimed.
//! All handles use the image's one mutex, File image and statx cache.
//!
//! Automatic diagnostics are move-only native mappings. try_release preserves
//! ownership on failure. Drop attempts actual release and records a failed
//! release in failed_drop_releases(); that failure leaves the mapping retained.
//! Allocation, release failure, panic/poisoning and clock parity remain open.

use std::collections::TryReserveError;
use std::ffi::c_void;
use std::fmt;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};

const RAW_MAGIC: u64 = 0x3130_4d50_5257_4e54;
const TYPED_MAGIC: u64 = u64::from_le_bytes(*b"WPMSUB01");
const AUTO_MAGIC: u64 = u64::from_le_bytes(*b"WPAUTO02");
const OWNED_MAGIC: u64 = u64::from_le_bytes(*b"WADOWN02");
const MAX_HISTORY: u64 = 64 * 1024 * 1024;
const CANARY: u64 = 0xd9a7_b381_c5e2_4f60;
static FAILED_DROP_RELEASES: AtomicU64 = AtomicU64::new(0);

unsafe extern "C" {
    fn trnm_worker_private_owner_context_v1() -> *mut c_void;
    fn trnm_worker_private_manual_append_v1(
        owner: *mut c_void,
        path: *const u8,
        path_bytes: usize,
        line: *const u8,
        line_bytes: usize,
        result: *mut u64,
    ) -> u64;
    fn trnm_worker_private_manual_submission_v1(
        owner: *mut c_void,
        path: *const u8,
        path_bytes: u64,
        request: *const u8,
        request_bytes: u64,
        result: *mut u8,
    ) -> u64;
    fn trnm_worker_private_automatic_submission_v2(
        owner: *const c_void,
        path: *const u8,
        path_bytes: u64,
        request: *const u8,
        request_bytes: u64,
        result: *mut u8,
    ) -> u64;
    fn trnm_worker_private_automatic_diagnostic_release_v2(result: *mut u8) -> u64;
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Category {
    Success,
    StandardIo,
    RustixIo,
    Domain,
    Abi,
    Allocation,
    Clock,
    Composition,
}

/// Native categories remain distinct from original Rust error types.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct NativeStatus {
    pub category: Category,
    pub detail: u32,
}
impl NativeStatus {
    fn decode(raw: u64) -> Result<Self, BridgeError> {
        let category = match raw >> 32 {
            0 => Category::Success,
            1 => Category::StandardIo,
            2 => Category::RustixIo,
            3 => Category::Domain,
            4 => Category::Abi,
            5 => Category::Allocation,
            6 => Category::Clock,
            7 => Category::Composition,
            _ => return Err(BridgeError::InvalidResponse("unknown status category")),
        };
        let detail = raw as u32;
        if (category == Category::Success) != (detail == 0) {
            return Err(BridgeError::InvalidResponse("status/detail mismatch"));
        }
        Ok(Self { category, detail })
    }
    pub fn is_success(self) -> bool {
        self.category == Category::Success
    }
}

#[derive(Debug)]
pub enum BridgeError {
    RequestLengthOverflow,
    RequestAllocation(TryReserveError),
    InvalidResponse(&'static str),
}
impl fmt::Display for BridgeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::RequestLengthOverflow => f.write_str("private owner request length overflow"),
            Self::RequestAllocation(error) => {
                write!(f, "private owner request allocation: {error}")
            }
            Self::InvalidResponse(message) => write!(f, "private owner ABI: {message}"),
        }
    }
}
impl std::error::Error for BridgeError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::RequestAllocation(error) => Some(error),
            _ => None,
        }
    }
}

#[derive(Debug, Clone, Copy)]
pub struct TypedSubmission<'a> {
    pub task_id: u64,
    pub worker: &'a str,
    pub commit_hash: &'a str,
    pub result_hash: &'a str,
    pub salt: &'a str,
}
#[derive(Debug, Clone, Copy)]
pub struct AutomaticSubmission<'a> {
    pub task_id: u64,
    pub worker: &'a str,
    pub result_hash: &'a str,
    pub proposed_salt: &'a str,
}

fn request(
    magic: &[u8; 8],
    task: u64,
    fields: &[&str],
    history: bool,
) -> Result<Vec<u8>, BridgeError> {
    let header = (2 + fields.len() + usize::from(history)) * 8;
    let total = fields
        .iter()
        .try_fold(header, |size, field| size.checked_add(field.len()))
        .ok_or(BridgeError::RequestLengthOverflow)?;
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(total)
        .map_err(BridgeError::RequestAllocation)?;
    bytes.extend_from_slice(magic);
    bytes.extend_from_slice(&task.to_le_bytes());
    for field in fields {
        bytes.extend_from_slice(&(field.len() as u64).to_le_bytes());
    }
    if history {
        bytes.extend_from_slice(&0_u64.to_le_bytes());
    }
    for field in fields {
        bytes.extend_from_slice(field.as_bytes());
    }
    Ok(bytes)
}

/// All instances denote the same native singleton; none owns a Rust mutex.
#[derive(Debug, Clone, Copy, Default)]
pub struct SharedOwner {
    _private: (),
}
impl SharedOwner {
    pub fn new() -> Self {
        Self::default()
    }
    fn context(self) -> Result<*mut c_void, BridgeError> {
        // SAFETY: the exact archive exports this getter. Its opaque static
        // allocation is never dereferenced or freed by Rust.
        let pointer = unsafe { trnm_worker_private_owner_context_v1() };
        if pointer.is_null() {
            Err(BridgeError::InvalidResponse("null shared context"))
        } else {
            Ok(pointer)
        }
    }

    pub fn append_raw(self, path: &Path, line: &str) -> Result<ManualOutcome, BridgeError> {
        let context = self.context()?;
        let path = path.as_os_str().as_bytes();
        let mut result = [0_u64; 18];
        result[16..].fill(CANARY);
        // SAFETY: the pinned ABI borrows a raw Unix path and UTF-8 line, with a
        // separate aligned 128-byte result. All spans remain live for the call;
        // native retains none. No caller supplies an address or output record.
        let returned = unsafe {
            trnm_worker_private_manual_append_v1(
                context,
                path.as_ptr(),
                path.len(),
                line.as_ptr(),
                line.len(),
                result.as_mut_ptr(),
            )
        };
        if result[16..] != [CANARY; 2] {
            return Err(BridgeError::InvalidResponse("raw result extent"));
        }
        let words: [u64; 16] = result[..16].try_into().expect("fixed raw extent");
        validate_manual(&words, returned)?;
        Ok(ManualOutcome {
            words,
            status: NativeStatus::decode(returned)?,
        })
    }

    pub fn append_typed(
        self,
        path: &Path,
        input: TypedSubmission<'_>,
    ) -> Result<TypedOutcome, BridgeError> {
        let request = request(
            b"WPMREQ01",
            input.task_id,
            &[
                input.worker,
                input.commit_hash,
                input.result_hash,
                input.salt,
            ],
            false,
        )?;
        let context = self.context()?;
        let path = path.as_os_str().as_bytes();
        let mut result = [0_u64; 34];
        result[32..].fill(CANARY);
        // SAFETY: the borrowed path, fresh complete request and aligned result
        // are disjoint and live for this synchronous pinned call.
        let returned = unsafe {
            trnm_worker_private_manual_submission_v1(
                context,
                path.as_ptr(),
                path.len() as u64,
                request.as_ptr(),
                request.len() as u64,
                result.as_mut_ptr().cast(),
            )
        };
        if result[32..] != [CANARY; 2]
            || result[0] != TYPED_MAGIC
            || result[1] != 1
            || result[3] != returned
            || !(1..=7).contains(&result[2])
        {
            return Err(BridgeError::InvalidResponse("typed result envelope"));
        }
        let words: [u64; 32] = result[..32].try_into().expect("fixed typed extent");
        let status = NativeStatus::decode(returned)?;
        if words[2] >= 6 {
            let manual = words[16..].try_into().expect("fixed nested raw extent");
            validate_manual(&manual, returned)?;
        }
        if status.is_success() && words[2] != 7 {
            return Err(BridgeError::InvalidResponse("typed success phase"));
        }
        Ok(TypedOutcome { words, status })
    }

    pub fn automatic(
        self,
        path: &Path,
        input: AutomaticSubmission<'_>,
    ) -> Result<AutomaticOutcome, BridgeError> {
        let request = request(
            b"WARPQ001",
            input.task_id,
            &[input.worker, input.result_hash, input.proposed_salt],
            true,
        )?;
        let context = self.context()?;
        let path = path.as_os_str().as_bytes();
        let mut result = [0_u64; 42];
        result[40..].fill(CANARY);
        // SAFETY: the exact v2 ABI borrows independent live inputs and a
        // 320-byte result. Only an owned diagnostic mapping may escape; the
        // move-only result below retains its one release record.
        let returned = unsafe {
            trnm_worker_private_automatic_submission_v2(
                context,
                path.as_ptr(),
                path.len() as u64,
                request.as_ptr(),
                request.len() as u64,
                result.as_mut_ptr().cast(),
            )
        };
        let words: [u64; 40] = result[..40].try_into().expect("fixed automatic extent");
        if result[40..] != [CANARY; 2] || words[0] != AUTO_MAGIC || words[1] != 2 || words[39] != 0
        {
            return Err(BridgeError::InvalidResponse("automatic result envelope"));
        }
        let owned = ownership(&words)?;
        // Later validation errors drop this admitted ownership guard as well.
        let outcome = AutomaticOutcome { words, owned };
        if words[3] > u32::MAX as u64
            || words[4] > u32::MAX as u64
            || returned != ((words[3] << 32) | words[4])
        {
            return Err(BridgeError::InvalidResponse(
                "automatic return/status mismatch",
            ));
        }
        let status = NativeStatus::decode(returned)?;
        if words[15] > 2 || words[12..=14].iter().any(|value| *value > 1) {
            return Err(BridgeError::InvalidResponse(
                "automatic branch or completion flags",
            ));
        }
        if status.is_success() {
            let salt = outcome.salt().expect("successful salt extent");
            if !(1..=2).contains(&words[15]) || !salt.iter().all(u8::is_ascii_hexdigit) {
                return Err(BridgeError::InvalidResponse("automatic successful salt"));
            }
        } else if words[16..24].iter().any(|value| *value != 0) {
            return Err(BridgeError::InvalidResponse(
                "failed operation published a salt",
            ));
        }
        if let Some(diagnostic) = outcome.diagnostic() {
            diagnostic.validate()?;
        }
        Ok(outcome)
    }
}

fn validate_manual(words: &[u64; 16], returned: u64) -> Result<(), BridgeError> {
    if words[0] != RAW_MAGIC
        || words[1] != 1
        || words[3] > 5
        || words[4] > u32::MAX as u64
        || returned != ((words[3] << 32) | words[4])
        || words[14..] != [0; 2]
        || words[11..14].iter().any(|value| *value > 1)
    {
        return Err(BridgeError::InvalidResponse("raw result envelope"));
    }
    NativeStatus::decode(returned)?;
    Ok(())
}

#[derive(Debug, Clone, Copy)]
#[must_use = "an ABI-valid outcome may still report a native failure"]
pub struct ManualOutcome {
    words: [u64; 16],
    status: NativeStatus,
}
impl ManualOutcome {
    pub fn status(&self) -> NativeStatus {
        self.status
    }
    pub fn words(&self) -> &[u64; 16] {
        &self.words
    }
}
#[derive(Debug, Clone, Copy)]
#[must_use = "an ABI-valid outcome may still report a native failure"]
pub struct TypedOutcome {
    words: [u64; 32],
    status: NativeStatus,
}
impl TypedOutcome {
    pub fn status(&self) -> NativeStatus {
        self.status
    }
    pub fn words(&self) -> &[u64; 32] {
        &self.words
    }
}

fn ownership(words: &[u64; 40]) -> Result<bool, BridgeError> {
    if words[35..39] == [0; 4] {
        if words[3] == 3 && words[4] == 9 {
            return Err(BridgeError::InvalidResponse(
                "missing owned JSON diagnostic",
            ));
        }
        return Ok(false);
    }
    let address = words[35];
    let extent = words[36];
    let published = words[37];
    if words[3] != 3
        || words[4] != 9
        || words[38] != OWNED_MAGIC
        || address == 0
        || !address.is_multiple_of(4096)
        || extent < published
        || !(320..=MAX_HISTORY + 320).contains(&published)
        || extent > MAX_HISTORY + 320
        || address
            .checked_add(extent)
            .is_none_or(|end| end > isize::MAX as u64)
    {
        return Err(BridgeError::InvalidResponse("owned diagnostic envelope"));
    }
    Ok(true)
}

/// No Clone, Copy, or raw constructor: the native mapping has one release owner.
#[must_use = "inspect the outcome and release any owned diagnostic"]
pub struct AutomaticOutcome {
    words: [u64; 40],
    owned: bool,
}
impl fmt::Debug for AutomaticOutcome {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AutomaticOutcome")
            .field("status", &self.status())
            .field("stage", &self.words[2])
            .field("owned_bytes", &self.words[37])
            .finish()
    }
}
impl AutomaticOutcome {
    pub fn status(&self) -> NativeStatus {
        NativeStatus::decode((self.words[3] << 32) | self.words[4])
            .expect("admitted automatic status")
    }
    pub fn words(&self) -> &[u64; 40] {
        &self.words
    }
    pub fn salt(&self) -> Option<[u8; 64]> {
        if self.words[3] != 0 {
            return None;
        }
        let mut bytes = [0_u8; 64];
        for (out, word) in bytes.chunks_exact_mut(8).zip(&self.words[16..24]) {
            out.copy_from_slice(&word.to_le_bytes());
        }
        Some(bytes)
    }
    pub fn diagnostic(&self) -> Option<Diagnostic<'_>> {
        if !self.owned {
            return None;
        }
        // SAFETY: only the exact native v2 call can construct this private
        // record. Its admitted bounded mmap remains immutable until release.
        // The borrow is tied to self; release/Drop require exclusive ownership.
        let bytes = unsafe {
            std::slice::from_raw_parts(self.words[35] as *const u8, self.words[37] as usize)
        };
        Some(Diagnostic { bytes })
    }
    pub fn try_release(&mut self) -> Result<(), ReleaseError> {
        let before = self.words;
        // SAFETY: this unique live record came from the same linked image.
        // Exclusive access excludes all safe diagnostic borrows during unmap.
        let returned = unsafe {
            trnm_worker_private_automatic_diagnostic_release_v2(self.words.as_mut_ptr().cast())
        };
        if returned == 0 {
            self.owned = false;
            if self.words[..35] != before[..35]
                || self.words[39] != before[39]
                || self.words[35..39] != [0; 4]
            {
                return Err(ReleaseError::InvalidResponse);
            }
            Ok(())
        } else {
            if self.words != before {
                self.owned = false;
                return Err(ReleaseError::InvalidResponse);
            }
            match NativeStatus::decode(returned) {
                Ok(status) if matches!(status.category, Category::StandardIo | Category::Abi) => {
                    Err(ReleaseError::Native(status))
                }
                _ => Err(ReleaseError::InvalidResponse),
            }
        }
    }
}
impl Drop for AutomaticOutcome {
    fn drop(&mut self) {
        if self.owned && self.try_release().is_err() {
            FAILED_DROP_RELEASES.fetch_add(1, Ordering::Relaxed);
        }
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ReleaseError {
    Native(NativeStatus),
    InvalidResponse,
}
impl fmt::Display for ReleaseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "private owner diagnostic release: {self:?}")
    }
}
impl std::error::Error for ReleaseError {}
pub fn failed_drop_releases() -> u64 {
    FAILED_DROP_RELEASES.load(Ordering::Relaxed)
}

#[derive(Debug, Clone, Copy)]
pub struct Diagnostic<'a> {
    bytes: &'a [u8],
}
impl<'a> Diagnostic<'a> {
    fn word(self, index: usize) -> u64 {
        u64::from_le_bytes(
            self.bytes[index * 8..index * 8 + 8]
                .try_into()
                .expect("admitted diagnostic extent"),
        )
    }
    fn validate(self) -> Result<(), BridgeError> {
        if &self.bytes[..8] != b"WARDS002"
            || self.word(1) != self.bytes.len() as u64
            || self.word(2) == 0
            || self.word(5) > MAX_HISTORY
            || self
                .word(3)
                .checked_add(self.word(4))
                .is_none_or(|end| end > self.word(5))
            || self.word(6).checked_add(320) != Some(self.bytes.len() as u64)
            || &self.bytes[64..72] != b"WJSUBD01"
            || self.word(9) != 256
            || (self.has_decoded_string() && self.word(15) != self.word(6))
            || (!self.has_decoded_string() && self.word(6) != 0)
        {
            return Err(BridgeError::InvalidResponse(
                "owned replay diagnostic contents",
            ));
        }
        std::str::from_utf8(&self.bytes[320..])
            .map_err(|_| BridgeError::InvalidResponse("decoded diagnostic string is not UTF-8"))?;
        Ok(())
    }
    pub fn bytes(self) -> &'a [u8] {
        self.bytes
    }
    pub fn physical_row(self) -> u64 {
        self.word(2)
    }
    pub fn row_offset(self) -> u64 {
        self.word(3)
    }
    pub fn row_bytes(self) -> u64 {
        self.word(4)
    }
    pub fn history_bytes(self) -> u64 {
        self.word(5)
    }
    pub fn active_field(self) -> u64 {
        self.word(7)
    }
    pub fn decoder_bytes(self) -> &'a [u8; 256] {
        self.bytes[64..320]
            .try_into()
            .expect("admitted decoder extent")
    }
    fn has_decoded_string(self) -> bool {
        // WJSUBD01 code/kind words at byte offsets 40/48 of the decoder body.
        // A zero byte count can still represent an unexpected empty string.
        self.word(13) >= 43 && self.word(14) == 6
    }
    pub fn decoded_string(self) -> Option<&'a str> {
        self.has_decoded_string()
            .then(|| std::str::from_utf8(&self.bytes[320..]).expect("admitted decoded UTF-8"))
    }
}

#[cfg(test)]
#[path = "private_owner_tests.rs"]
mod tests;
