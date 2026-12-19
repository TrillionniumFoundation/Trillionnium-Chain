"""Checked extension of frozen v2 Rust loans; all v2 source stays unchanged."""
from pathlib import Path
import hashlib
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "worker_journal_ingress_snapshot_v2/rust_boundary.rs"
BASE_SHA256 = "7f91444c598b5b9287dd35c4ab63c0662c290f07ee85d32535209c2e1ce395aa"


def derive():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen v2 Rust owner changed")
    source = raw.decode().replace("_v2", "_v3").replace("version 2", "version 3")
    source = source.replace("WJISER2\\0", "WJISER3\\0")

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Missing or ambiguous v3 Rust anchor: " + old[:80])
        source = source.replace(old, new)

    replace("        diagnostic: *mut *mut c_void,\n", "        diagnostic: *mut *mut c_void,\n        utf8: *mut *mut c_void,\n")
    replace("    fn trnm_worker_journal_ingress_snapshot_release_v3(owner: *mut c_void) -> u64;\n", """    fn trnm_worker_journal_ingress_snapshot_release_v3(owner: *mut c_void) -> u64;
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
""")
    replace("#[repr(C)]\nstruct NativeRecord {", """/// Copied observations of the same failed reader allocation.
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
struct NativeRecord {""")
    replace("    diagnostic: Option<Diagnostic>,\n", "    diagnostic: Option<Diagnostic>,\n    utf8: Option<Utf8>,\n")
    replace("/// Execute the native operation once. No original path or raw data is retained\n/// by this Rust wrapper, and a failure never falls back to another operation.\n", """/// A sealed loan from the actual original UTF-8 failure and its raw mmap.
pub struct BorrowedUtf8Failure<'a> {
    utf8: &'a Utf8,
    failure: &'a Rejected,
}

/// Execute one native read. The path loan ends on return; returned owners hold
/// only their immutable native outputs. A failure never invokes a fallback.
""")
    replace("    let mut diagnostic = std::ptr::null_mut();\n", "    let mut diagnostic = std::ptr::null_mut();\n    let mut utf8 = std::ptr::null_mut();\n")
    replace("all three writable outputs", "all four writable outputs")
    replace("            &mut diagnostic,\n", "            &mut diagnostic,\n            &mut utf8,\n")
    replace("    if status == 0 {\n        require(\n            diagnostic.is_none(),\n", """    let utf8 = NonNull::new(utf8).map(|token| Utf8 {
        token: Some(token),
        _thread_affine: PhantomData,
    });
    if status == 0 {
        require(
            diagnostic.is_none() && utf8.is_none(),
""")
    replace("        diagnostic.is_some() == (status >> 32 == 9),\n", "        diagnostic.is_some() == (status >> 32 == 9)\n            && utf8.is_some() == (status == 6u64 << 32),\n")
    replace("    Ok(ReadOutcome::Rejected(Rejected {\n", """    if utf8.is_some() {
        require(
            error.words[..3] == [u64::from_le_bytes(*b"WJISER3\\0"), 2, 1]
                && error.words[3..6] == [0; 3]
                && (1..=3).contains(&error.words[7])
                && error.words[8..].iter().all(|word| *word == 0),
            "original UTF-8 error output differs",
        )?;
    }
    Ok(ReadOutcome::Rejected(Rejected {
""")
    replace("        error,\n        diagnostic,\n", "        error,\n        diagnostic,\n        utf8,\n")
    replace("""    pub fn try_release(&mut self) -> Result<(), BoundaryError> {
        let diagnostic = self.diagnostic.as_mut().ok_or(BoundaryError::Released)?;
        let token = pointer(diagnostic.token)?;
        // SAFETY: exclusive access excludes a BorrowedDiagnostic loan. Failed
        // munmap leaves this actual token live and available for another call.
        native(unsafe { trnm_worker_journal_ingress_snapshot_diagnostic_release_v3(token) })?;
        diagnostic.token = None;
        self.diagnostic = None;
        Ok(())
    }
""", """    pub fn utf8_failure(&self) -> Option<BorrowedUtf8Failure<'_>> {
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
""")
    replace("impl Drop for Snapshot {", """impl<'a> BorrowedUtf8Failure<'a> {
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

impl Drop for Snapshot {""")
    source += "\nconst _: () = assert!(std::mem::size_of::<Utf8Context>() == 48);\n"
    return source.encode()


def generate():
    compiler = Path(shutil.which("rustc")).resolve(strict=True)
    version = subprocess.check_output([compiler, "--version"], timeout=15)
    if not version.startswith(b"rustc 1.95.0 "):
        raise ValueError("Pinned Rust formatter family required for checked source authoring")
    completed = subprocess.run([compiler.parent / "rustfmt", "--edition=2021", "--emit=stdout",
                                "--config", "skip_children=true"], input=derive(),
                               capture_output=True, timeout=30)
    if completed.returncode or completed.stderr:
        raise ValueError("Checked v3 Rust boundary formatting failed: " + completed.stderr.decode(errors="replace"))
    return completed.stdout


if __name__ == "__main__":
    (HERE / "rust_boundary.rs").write_bytes(generate())
