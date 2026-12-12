# Native Worker journal file and lock owner

This Linux x86-64 component implements the complete original open_regular,
try_lock, lock_for_io and check_named_file functions in
trillionnium/crates/trnm-worker-agent/src/worker_journal.rs. Its ordinary
executable and private callable entries perform actual kernel opens, metadata
reads, advisory locks, monotonic waits, name/inode checks and descriptor release.
The checked-in HIA emitter produces every runtime instruction through the
repository's pinned native HIA compiler. There is no runtime Rust, Python,
libc, supplied metadata or host policy callback.

The source has not qualified the complete Worker, journal content parsing,
parent-directory creation, append/replace durability or package retirement.
Those operations remain separate work. A native build is not a completed
original/native runtime qualification; the qualifier records actual results.

## Exact original helper behavior

OpenOptions always requests read access and never truncates. Writable and
create are independent booleans. Creation uses mode 0600 under the process's
actual umask; O_CLOEXEC, O_NOFOLLOW and O_NONBLOCK are retained. An embedded NUL
reports the original InvalidInput before the creation-options error.
Creating without writable access is the original InvalidInput without a raw
errno. Open retries EINTR; metadata operations do not.

An opened file must be regular, have exactly one hard link, belong to the
actual effective UID and have neither group nor other write permission.
A refused metadata or policy check performs the original File-drop cleanup. The copied
path accepts arbitrary Unix bytes, including non-UTF8, with no additional
character normalization or shortened kernel path limit.

Metadata mirrors Rust 1.95's Linux statx path. A shared relaxed availability byte
starts Unknown, becomes Present after successful statx, and preserves the
original EFAULT availability probe on first error. Unavailable selects the
original fstat/lstat fallback. Each successful statx supplies actual major/minor
device IDs, inode, mode, links, UID and size; native code performs Linux dev_t
conversion. A supported-statx error is never disguised as fallback success.
The final RW page holds only this process/module state. Fork inherits it.

Nonblocking flock admits shared or exclusive operation. Only EAGAIN returns
normal contention; EINTR and other rustix errors remain errors. Bounded
locking establishes one CLOCK_MONOTONIC deadline 500 ms after entry, makes its
first flock attempt before checking that deadline, then sleeps the original
1 ms after each unsuccessful still-in-time attempt. Retries never extend the
deadline; sleeping interrupted by EINTR consumes the actual remaining interval.
Scheduler delay and kernel blocking retain their original limitations.

Name checking obtains symlink metadata and then opened-file metadata before
checking named regularity and device/inode identity, preserving refusal order.
It does not replace actual observations with the open-time snapshot.

## Private callable contract

The C types are in worker_journal_file.h; exact offsets and the two load
segments are in abi.json. The owner retains its actual descriptor and an
independent copied path. It is not authority for other files.
Accessible pointers, exclusive owner access, correct image lifetime and no
external close of the owned fd are required. Concurrent independent owners are
allowed; they share only the original statx availability state.

A successful open publishes an owner pointer. Refusal leaves that output
unchanged. A successful try-lock publishes acquired 0 or 1; its errors leave
the acquired output untouched. Release attempts the original one-time close
then unmaps. A refused munmap leaves a releasable owner after that close attempt;
it no longer retains the descriptor and never attempts to close it again.
The original debug File-drop F_GETFD guard aborts on EBADF. Other close errors
are ignored, so an actual refused close can leave the kernel descriptor open
after release, matching the original File drop. Close is never retried.

The three counters are diagnostic modulo-u64 observations, not ownership or
success claims. Open-time metadata in snapshots is historical. A snapshot
cannot replace a new check_named operation or assert continued pathname
identity after return. As with the original helpers, cooperative advisory
locking does not prevent a hostile noncooperating same-UID writer.

Native owner allocation is an additional explicit boundary; Rust allocation,
panic and caught-unwind equivalence is not claimed. Unexpected monotonic-clock,
sleep, or failed-open cleanup-unmap failure terminates without success.
A direct Linux clock syscall supplies actual time; this component makes no
claim that seccomp sees the same vDSO-versus-syscall route as Rust Instant.

## Ordinary protocol

A request begins with four little-endian u64 values:
command, arg0, arg1 and path_length. Command 1 is open with writable/create
arguments, followed by exactly path_length raw bytes. Commands 2 and 3 are
try-lock and bounded lock with exclusive arg0. Commands 4, 5 and 6 are named
check, snapshot and release. Command 7 checks a separately supplied raw path
with arg0/arg1 zero and path_length bytes following the header; it retains the
original check_named_file ability to inspect the same File after rename. All
otherwise unused fields are zero. One owner
is live at a time. A failed open may be followed by another open.

Each result is exactly 160 bytes: ASCII WJFILE01, status, acquired
(UINT64_MAX except a successful try-lock), owner-present 0/1, then the
sixteen-word 128-byte snapshot defined in the C header. An absent owner's
snapshot is zero. EOF releases any live owner. Invalid command, framing,
ordering, input I/O failure or partial input exits64; output/resource failure
exits71. Path capacity overflow is an allocation refusal and exits71.
Earlier complete responses remain observable.
Every normal exit releases a live owner before exiting. Ordinary executable
startup first sanitizes standard descriptors exactly as Rust1.95 on Linux:
poll0/1/2 with EINTR retry, fcntl fallback on EINVAL/EAGAIN/ENOMEM, open a
missing descriptor on `/dev/null` O_RDWR, then dup that first descriptor for
later missing descriptors. Open/dup do not add CLOEXEC or retry EINTR. This
prevents a subsequently opened journal from taking a missing standard FD.
The ordinary startup then ignores SIGPIPE, matching the original Rust
executable: a readerless stdout pipe becomes an actual EPIPE transport error
and exits71 instead of terminating by signal13. Failed signal installation
aborts, matching Rust's startup assertion. Callable entry points never change
the caller's process-wide signal policy.

Input uses the original8192-byte BufReader behavior: only an empty buffer and
a request of at least8192 bytes bypass the buffer. The first logical header
byte is a single `read` and does not retry EINTR; the remaining31 header bytes
and path use `read_exact`, which does retry EINTR. As in Rust StdinRaw, EBADF
is EOF; as in StdoutRaw, EBADF writing output is accepted discarded output.
Output preserves each original LineWriter `write_all` plus flush transaction:
the complete prefix through the last LF is written before its remaining
suffix. A one-shot EBADF can therefore discard that prefix while the real
suffix write still succeeds, matching the unchanged Rust executable.
The bound ordinary startup and buffered I/O functions in `abi.json` are
internal composition entries, distinct from the public owner callables.

## Build and qualification

After repository preflight, set the exact pinned HIA toolchain and compiler
environment and choose a fresh external output directory:

    python3 -B -m hia.platform.worker_journal_file.build --output /private/new-proof

To run the complete component qualification in a fresh directory, with the
repository-pinned Rust 1.95 compiler and the exact locked offline dependencies:

    python3 -B -m hia.platform.worker_journal_file.qualify --output /private/new-qualification

The test entry point is `python3 -B -m unittest -v
hia.tests.test_worker_journal_file`. `HIA_WORKER_JOURNAL_FILE_EVIDENCE` selects a
fresh absolute evidence base; the test writes its `qualification` subdirectory.
The process must be unprivileged so mode and ownership refusals are real.

The qualifier executes 63 original/native callable scenarios, 35 ordinary
executable controls, and independent C11 and C++17 consumers. These include
raw Unix paths, both creation flags, copied input ownership, regular-file and
metadata policy, actual shared/exclusive contention and conversion, the fixed
500 ms deadline, delayed lock release, renamed files, metadata error priority,
statx availability and fallback, syscall errno refusals, descriptor cleanup,
mapping release, and eight concurrent independent owners. Seccomp controls
return actual kernel errors only in disposable observer processes; they do not
supply successful metadata, locks or operation outcomes to native code.
The ordinary controls also cover closed standard descriptors, directory input,
oversized path capacities, readerless pipes, `/dev/full`, and one-shot stdin
EINTR/EBADF and stdout EBADF, including binary responses split at their last LF.

The original adapter extracts all four complete declarations byte-for-byte.
Its extra metadata snapshot is an observation after successful original open,
and its original internal retry loop is left uninstrumented. Native arena size,
descriptor number, inode allocation and internal retry counts are excluded
where they are not shared semantic results; real metadata and resource lifetime
are checked separately. Whole Worker tests and package retirement are not
implied by this component differential.

`--read-only` reopens existing qualification output and checks the complete
source closure, original compiler and locked dependencies, actual native
compiler/object/linker records, raw observer commands and results, both C
consumers, and all 23 retained negative controls. The negative controls include
correlated compiler-input/output resealing, omitted preflight manifests and
linker arguments, falsely matching original/native outcomes, and false package
retirement. The reader reruns the refusal checks on retained mutated records;
a count or PASS summary alone cannot satisfy it.

The builder regenerates and compares the checked-in HIA, executes its actual
native emitter, independently reconstructs every machine byte, checks all
callable offsets and retains complete compiler/object/linker/call evidence.
Its RX 8192-byte and RW 4096-byte segments have no RWX or dynamic loader.
The separate qualifier must execute complete unchanged original helpers,
ordinary native protocol, actual callable consumers, kernel refusals and
source/evidence-integrity controls. Parent directories and fixtures are owned
test data; no deployed journal or key is used.
