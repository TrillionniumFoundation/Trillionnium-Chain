# Worker pidfd acquisition candidate

This component selects the two existing Linux Worker pidfd acquisitions: the
self descriptor used by the subreaper installation probe and a descriptor for
a previously classified descendant. It does not classify ownership, enumerate
processes, signal a process, wait or reap. All original caller ordering and
errors remain in the original collector.

## Native boundary

The source `step.hepta` is compiled by the pinned self-host HIA compiler into
the real callable `trnm_worker_pidfd_step_hia_v1`. The assembly transport
`trnm_worker_pidfd_open_once_v1` issues Linux x86-64 syscall 434 exactly once
with the HIA-selected PID bits and flags zero. The transport has no decision,
retry, allocation or fallback. The Rust bridge uses fixed stack arrays.

The HIA request is a 32-byte little-endian frame. Bytes 0..4 are WPF1;
4..8 are phase 0 (request) or 1 (completed syscall); 8..12 are nonzero PID
bits; 12..16 and 24..32 are reserved zero; 16..24 are a signed 64-bit
syscall return, zero for phase 0. The nonzero PID framing preserves the full
signed 32-bit representation; the ordinary API accepts the existing Rustix
Pid and does not introduce a new PID policy.

The 24-byte action contains three u64 words. Request is [1, PID bits, 0],
success is [0, descriptor, 0], and errno is [2, errno, 0].
Success descriptors are 0..2147483647 inclusive. Kernel errors -4095..-1
retain their exact positive errno. Other returned values, an unknown phase,
wrong magic or length, nonzero reserved bytes and a zero PID are rejected.
The entire input is validated before any action is written. Invalid input
returns 0xffffffff; a short action span returns 0xfffffffe. Neither failure
writes output or scratch. Success leaves output after byte 24 and all
scratch unchanged.

## Ownership and error behavior

Only an actual successful syscall creates exactly one Rust OwnedFd.
Descriptor zero is valid. No OwnedFd is constructed on error, no descriptor
is duplicated, and drop remains the original Rust close. Kernel CLOEXEC
semantics remain unchanged. The original Rustix errno type is returned,
including EINTR; this operation never retries. The original Child owner,
pidfd wait probe, descendant identity verification, ESRCH race checks,
cleanup budget and caller error labels remain unchanged.

## Selection and scope

The Cargo feature is worker-pidfd-candidate, explicitly selected by
TRNM_WORKER_PIDFD_PROFILE=selfhost on the original Linux x86-64 target.
An unselected build preserves the original Rustix call. The source-bound
static builder emits exactly two actual objects and three metadata files;
both code objects and actual selected whole-crate ELF text are checked.
The selected collector component also uses the already frozen Pipe and
Waitid integrations; their static source bindings are freshly generated
from this candidate source because the Cargo/build/caller inputs changed.

Tests use the real original Rustix acquisition as an oracle. They cover
live and exited children, FD flags/count/drop, descriptor zero, actual
syscall errno injection in isolated children, and ordinary collector
installation. These are component observations, not whole Worker 9/27/36
qualification, a published parent or a retired global gate.
Research targets are empty. All nine global gates remain open.
