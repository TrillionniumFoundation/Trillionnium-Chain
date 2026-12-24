# Existing Worker process I/O on Linux AArch64

This explicit profile compiles the existing borrowed-pipe, waitid, pidfd-open,
and process-group-signal HIA programs through the pinned direct AArch64 backend.
It is not the x86-64 selfhost profile. The original HIA bytes, Rust production
bridges, collector, ownership checks, deadlines, aggregate 8 MiB output budget,
eight-read fairness limit, and error/cleanup ordering are unchanged.

## Selection and ownership

Each existing candidate Cargo feature retains its name. Setting its existing
TRNM_WORKER_*_PROFILE environment variable to `aarch64-direct` selects the
corresponding bridge on a native aarch64-unknown-linux-gnu host and target.
Mixed direct/selfhost selections are rejected. Feature-only or absent profiles
retain the existing Rust path. The original x86-64 builders and their locked
compiler sources remain separate.

The new static archive contains exactly four direct HIA objects and four
syscall-only assembly objects. Only f0 is renamed in each HIA object. Full
allocated bytes, relocation payloads, and all symbol semantics are verified;
the GNU SHF_INFO_LINK normalization of the relocation section is explicit.
Rust continues to own Vec, File/OwnedFd, Child, process identity and lifetime.
The assembly performs one requested syscall and returns the raw result.
There are no added opens, dup/close operations, retries, probes or signal policy.

The complete 128-byte, 8-aligned siginfo layout and si_pid at offset 16 are
checked against native target headers. Syscalls are read 63, fcntl 25, waitid
95 with null rusage, pidfd_open 434, and kill 129. The original signed group
target, zero-extended u32 arguments, errno interval and single-call semantics
are preserved.

## Build and evidence boundaries

`static_build.py emit` calls the separate direct-target compiler API using
explicit borrowed f0 export and saves original Core, compiler receipt, and
object. `finish` runs only on Linux AArch64, checks the target headers, compiles
the thin adapters, verifies the symbol adaptation, creates the deterministic
eight-member archive, and optionally installs its three source-bound metadata
files. Emission and static construction do not claim target execution.
Default Cargo requires these generated binding files to exist, while selected
profiles additionally validate every source, manifest and archive byte/mode
before emitting the existing cfg flags and static link directive.

The three process test modules only select the actual target syscall numbers
for seccomp error injection and the available native Python executable. Their
original assertions, original x86-64 constants, child ownership and collector
test bodies remain. Actual full-crate/default and selected execution, ordinary
binaries, all eight RX object bodies, and default symbol absence are recorded
separately by the component qualification. Standalone previous leaf receipts
remain historical evidence. No whole Worker 9/27/36 or whole-chain claim follows
from this profile. Research targets are empty.
