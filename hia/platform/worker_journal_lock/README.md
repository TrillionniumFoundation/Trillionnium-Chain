# Native Worker journal path locks

This component implements the complete retained `try_lock_path` and
`lock_snapshot` declarations in
`trillionnium/crates/trnm-worker-agent/src/worker_journal.rs`. The boundary
includes the original `parent` helper, Rust1.95 path components and directory
creation, actual file opening, flock acquisition, named-inode validation and
descriptor lifetime. It embeds the exact qualified Worker journal file image
without editing that component. Source construction and development observations
do not by themselves certify a complete runtime gate.

## Complete operation order

`try_lock_path` first creates the selected parent directory tree. It opens the
original raw path through `open_regular(path,true,true)`, attempts one exclusive
nonblocking flock and returns no owner on contention. Only a granted lock is
followed by `check_named_file`. All failed or busy local files drop before the
call returns. A busy result does not wait or inspect a concurrently changed
name.

`lock_snapshot` first requires `Path::file_name`. It creates the exact raw
sidecar name `.` plus basename plus `.snapshot.lock`, joined onto the original
nonempty parent or `.`. It then creates that parent tree, opens the sidecar
through `open_regular(path,true,true)`, waits within the original one fixed
500ms deadline, and validates the sidecar's name and inode before publishing
the owner. It neither opens nor changes the destination snapshot.

Both functions preserve existing lock bytes and retain the lock path. Neither
unlinks or truncates a lock file. Releasing their returned File uses the
qualified one close attempt, debug EBADF guard and ignored other close errors.
It adds no explicit flock Unlock: `main.rs::TaskExecutionLock::drop` is a
separate outer boundary and is not implemented by these two helpers.

## Exact directory creation

The fixed Rust1.95 `std::fs::DirBuilder::create_dir_all` is iterative. Empty or
root paths succeed without a syscall. The first pass attempts mkdir from the
requested directory toward its ancestors, counts ENOENT results, and stops on
creation or on EEXIST followed by an actual directory observation. It then
creates only those counted original ancestors in reverse order. A second-pass
error does not restart traversal.

The directory mode is 0777 under the real process umask. Existing directory
permissions are not changed. Only EEXIST calls `Path::is_dir`; this follows
symlinks, turns every metadata error into false, and leaves the original
EEXIST as the operation's error. Other mkdir errors return immediately.
Neither mkdir nor following metadata adds an EINTR retry. Completed directory
creation is not rolled back. There is no parent-directory fsync, ownership
restriction or added rejection of symlink directories.

Directory metadata implements the pinned `try_statx` algorithm using the
**same state byte** as the embedded file image at composite offset16384.
It preserves the original relaxed initial load, error-time reload, EFAULT
availability probe and stores. On an unavailable statx path, it executes
`newfstatat(AT_FDCWD,path,buffer,0)`, so the fallback also follows symlinks.
The file owner's existing nofollow fallback is never used with a new flags
domain. No second cache is introduced.

Paths remain arbitrary Unix bytes. Parent traversal and filename selection
use Rust component semantics, including its handling of repeated separators,
trailing slash/dot, leading relative dot and internal `..`. No UTF-8
conversion, canonicalization or implicit filesystem path cap is introduced.
NUL rejection occurs at the corresponding mkdir/open conversion boundary;
filename refusal and earlier directory errors keep their original priority.
The copied filename parser's exact source is retained in
`authoring/path_parts_source.json`. Its prior 2,717-case original Rust
observation is provenance, not a replacement for this component's complete
original/native validation.

## Callable and ordinary interfaces

`worker_journal_lock.h` defines the private SysV ABI. A successful constructor
publishes an opaque embedded-file owner. Busy try-lock returns acquired0 and
leaves the owner slot untouched. Errors leave caller output slots untouched.
The 96-byte observation queries real descriptor metadata and never supplies
lock or inode authority. The image must remain loaded while an owner lives.

The ordinary executable accepts no arguments. Requests are four little-endian
u64 values `(command,0,0,path_length)`, followed by raw path bytes for commands1
and2. Command1 tries the raw lock path, command2 acquires the snapshot sidecar,
command3 observes the live owner, and command4 releases it. Only one owner may
be live. Responses contain `WJLOCK01`, status, acquired, owner-present, then
twelve observation words, for exactly128 bytes. Acquired is UINT64_MAX outside
command1. Absent-owner observation bytes are zero.

Clean EOF releases an owner and exits0. Malformed/truncated or input-I/O
requests exit64; transport allocation/output errors exit71. Ordinary startup,
standard-FD sanitization, SIGPIPE policy and buffered stdio reuse the exact
qualified file image. Callable operations do not change those host policies.

## Scope and source evidence

The original whole journal source SHA-256 is
`7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08`.
Qualification inserts the complete three declarations and four file helpers
without modifying their operation bodies, and builds against the original
locked Rust libraries.

The reviewed Rust1.95 sources are `std/src/fs.rs` (SHA-256
`bac06d50380e9bc8e7a95a89d209cd9aabe0970e4ec589e5d265ccc44a70f9c4`),
`std/src/path.rs`
(`2c41294523392663a73fa3da08864427a05bdd8ff0fff0bd157c0236680593bf`)
and `std/src/sys/fs/unix.rs`
(`77c6419ee048c348d9ed4bef226ce6ceb735d6077d0eb9f6bcac0ef46fa7b86d`).
The source-bound build retains the exact embedded file image, native compiler,
real HIA emitter input/output, assembled refusal reference and linker receipts.
The assembled reference never substitutes for an HIA-produced image.

The qualification gate runs 66 complete original/native callable scenarios,
31 ordinary-process controls, and strict C11 and C++17 header consumers.
The callable observations retain actual directory/file bytes, process umask,
descriptor flags, real FD metadata, persistent inodes, lock contention,
deadline timing, descriptor closure and positive mapping observations.
Ordinary controls cover lifecycle/framing refusal, capacity overflow,
closed standard descriptors, readerless output and actual input/output errors.
No syscall fault injection or illegal memory-write probe is used here.

The independent reader requires the complete current source roster, all seven
original declarations, five pinned Rust standard-library source files,
exact locked dependencies and actual compiler/linker commands. Its 24 retained
negative controls also reseal correlated fabricated results and producer
streams, so matching caller-authored summary hashes alone cannot pass.
The pinned standard-library source is retained for semantic review; it is not
claimed to have been recompiled as part of this gate. Statx unavailability,
injected EINTR and mapping-allocation failures are not dynamically exercised
by these ordinary-kernel scenarios.

Native temporary path/ancestor storage uses anonymous mappings. Exact Rust
allocator growth, panic/unwind diagnostics and injected mapping-cleanup
failure parity are not claimed. This component does not implement read,
append, encoding, atomic replacement, next_task_id, TaskExecutionLock or a
whole Worker process. It does not retire Rust or activate production behavior.

Run `bash scripts/project-preflight.sh` before source changes or construction.
Use the repository-pinned toolchain and a fresh Python cache prefix:

    python3 -B -m hia.platform.worker_journal_lock.build --output /private/fresh-build

For the complete actual gate and independent retained readback:

    python3 -B -m hia.platform.worker_journal_lock.qualify --output /private/fresh-qualification
    python3 -B -m hia.platform.worker_journal_lock.qualify --output /private/fresh-qualification --readback-only
