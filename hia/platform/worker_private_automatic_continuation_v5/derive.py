"""Exact Rust splices retaining the genuine failed-lock guard; native v3 stays frozen."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN_SHA256 = "dd90beaa9028ae4790d0896d88287fc3520f8c6d6bb110d985def27d69690d7e"


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Automatic v5 Rust derivation is not unique: " + repr(old))
    return source.replace(old, new, 1)


def boundary():
    path = HERE.parent / "worker_private_automatic_continuation_v3/rust_boundary.rs"
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != FROZEN_SHA256:
        raise ValueError("Frozen automatic Rust boundary changed")
    source = raw.decode()
    source = once(source,
        "//! Real automatic continuation inside the frozen resource custodian module.\n//!\n"
        "//! `compose.parent_source` appends this child to the unchanged custody source.\n"
        "//! Thus its guard is the existing private CUSTODIAN, not a second mutex.\n",
        "//! Version 5 automatic Rust entry with actual PoisonError guard custody.\n//!\n"
        "//! Derived from the frozen complete v3 boundary by checked splices. The\n"
        "//! same actual CUSTODIAN also serves the complete raw/typed v4 entries.\n"
        "//! Native v3 resources/ABI and normal failure loans remain unchanged.\n")
    source = once(source, "use std::sync::{Mutex, MutexGuard};\n",
                  "use std::sync::{Mutex, MutexGuard, PoisonError};\n")
    source = once(source, "    SuccessHeld,\n    Consumed,\n",
                  "    SuccessHeld,\n    PoisonedHeld,\n    Consumed,\n")
    source = once(source, "    guard: Option<MutexGuard<'a, ()>>,\n",
                  "    guard: Option<MutexGuard<'a, ()>>,\n"
                  "    poisoned_guard: Option<PoisonError<MutexGuard<'a, ()>>>,\n")
    source = once(source,
        "pub struct BorrowedPendingFailure<'a> {\n    pending: &'a Pending<'a>,\n}\n",
        "pub struct BorrowedPendingFailure<'a> {\n    pending: &'a Pending<'a>,\n}\n\n"
        "/// A sealed loan retaining the actual failed-lock result and guard.\n"
        "pub struct BorrowedPoisonedOwner<'a> {\n    pending: &'a Pending<'a>,\n}\n")
    source = once(source, "    pub fn prepare_automatic<'a>(\n", "    pub fn prepare_automatic_v5<'a>(\n")
    source = once(source, "            guard: None,\n",
                  "            guard: None,\n            poisoned_guard: None,\n")
    source = once(source, "    pub fn phase(&self) -> Phase {\n",
        "    pub fn phase(&self) -> Phase {\n"
        "        if self.poisoned_guard.is_some() {\n            return Phase::PoisonedHeld;\n        }\n")
    source = once(source,
        "        self.guard = Some(\n            self.owner\n                .lock\n"
        "                .get_or_init(|| Mutex::new(()))\n                .lock()\n"
        "                .map_err(|_| BoundaryError::Poisoned)?,\n        );\n",
        "        match self.owner.lock.get_or_init(|| Mutex::new(())).lock() {\n"
        "            Ok(guard) => self.guard = Some(guard),\n"
        "            Err(poisoned) => {\n                self.poisoned_guard = Some(poisoned);\n"
        "                return Ok(self);\n            }\n        }\n")
    source = once(source,
        "    pub fn file(&self) -> Option<BorrowedFd<'_>> {\n",
        "    pub fn poisoned_owner(&self) -> Option<BorrowedPoisonedOwner<'_>> {\n"
        "        self.poisoned_guard\n            .as_ref()\n"
        "            .map(|_| BorrowedPoisonedOwner { pending: self })\n    }\n\n"
        "    pub fn file(&self) -> Option<BorrowedFd<'_>> {\n")
    source = once(source, "impl Drop for Pending<'_> {\n",
        "impl BorrowedPoisonedOwner<'_> {\n"
        "    pub fn operation_stage(&self) -> u64 {\n        self.pending.view.words[18]\n    }\n"
        "    pub fn rust_lock_observation(&self) -> LockObservation {\n        self.pending.owner.lock_observation()\n    }\n"
        "    pub fn owner_is_poisoned(&self) -> bool {\n        self.pending.owner.is_poisoned() == Some(true)\n    }\n"
        "}\n\nimpl Drop for Pending<'_> {\n")
    source = once(source,
        "        // Ordinary field destruction now drops the real guard and naturally\n"
        "        // poisons the same custodian during an actual Rust unwind.\n",
        "        // Ordinary field destruction drops the actual guard or actual\n"
        "        // PoisonError guard only after native cleanup. No poison is cleared.\n")
    return source.encode()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = HERE / "rust_boundary.rs"
    expected = boundary()
    if args.check:
        if path.read_bytes() != expected:
            raise ValueError("Automatic v5 Rust source differs from its exact derivation")
    else:
        with path.open("xb") as stream:
            stream.write(expected)
