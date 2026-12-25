# Follow-symlink pathname existence

This isolated leaf implements the boolean observation made by Rust 1.95
`Path::exists` for ordinary Node initialization on native Linux GNU x86-64.
HIA owns path-NUL validation, the statx availability protocol, fallback
selection, and the final existence boolean. The assembly executes the requested
syscall and publishes exactly one u64 result. Rust retains the original path
bytes and validates that result.

The source is prepared independently. No caller, export, registry, build script,
archive, current worktree or published parent is changed by this definition.
`actual_parent` remains null. Core admission, compilation and all finite or
product execution remain separate stages.

## Verified standard-library reference

The actual previously observed compiler is rustc 1.95.0, commit
`59807616e1fa2540724bfbac14d7976d7e4a3860`, host
`x86_64-unknown-linux-gnu`. Its original version output and source provenance
are retained with the external definition.

The following are exact primary-source blobs at that Rust commit:

| Source | Git blob |
| --- | --- |
| library/std/src/path.rs | bf27df7b0428169a4308ebf413e732f3479754fe |
| library/std/src/fs.rs | cf6f9594c0027af9755a4518b1460a7db92a36ff |
| library/std/src/sys/fs/mod.rs | 0c297c5766b82a21ab31def05ccbb877a02a243b |
| library/std/src/sys/fs/unix.rs | 7db474544f04abc75e2d66ec007ebe4799a491d3 |
| library/std/src/sys/helpers/mod.rs | a6236799caea60d824934691c3e0829a6cdb17cc |
| library/std/src/sys/helpers/small_c_string.rs | f54505a856e05cca952669988b47a88663607507 |

The reference chain is `Path::exists -> fs::metadata -> with_native_path ->
stat`, followed by `is_ok`. It is not the separately exposed
`Path::try_exists` / `fs::exists` route.

[Path source](https://github.com/rust-lang/rust/blob/59807616e1fa2540724bfbac14d7976d7e4a3860/library/std/src/path.rs)
and [Unix source](https://github.com/rust-lang/rust/blob/59807616e1fa2540724bfbac14d7976d7e4a3860/library/std/src/sys/fs/unix.rs)
establish follow-symlink metadata with AT_FDCWD, flags
AT_STATX_SYNC_AS_STAT = 0 and mask STATX_BASIC_STATS | STATX_BTIME = 4095.
The fallback is stat64. In the existing Linux GNU x86-64 boundary, the
[glibc 2.39 stat64 source](https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/stat64.c)
(blob 4c8e175b7a6d262dff765f9eac312928604a9b36) calls fstatat with flags zero.
The [glibc fstatat source](https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/fstatat64.c)
(blob da496177c9a2ad1e149b01f54ebf1340440b101d) selects newfstatat for this
64-bit ABI. The new leaf's own kernel/libc C witnesses are still pending.

## Observable path and error semantics

A successful metadata query returns true regardless of file type, size, link
count, mode or timestamp. The final symbolic link is followed; an existing
target is true, a dangling link or resolution loop is false. Intermediate links
are resolved normally. A trailing slash retains its kernel pathname meaning.
No canonicalization, normalization, UTF-8 conversion or file-type policy occurs
inside this leaf.

Every final metadata error becomes false, including ENOENT, ENOTDIR, EACCES,
ELOOP, ENAMETOOLONG, EINTR and all other errno values. An initial statx failure
may still lead to a successful fallback, exactly as in the reference availability
protocol. No metadata syscall is retried for EINTR.

The raw Unix path bytes are passed intact. Embedded NUL is found by HIA and
becomes false without a syscall or cache update. The empty path reaches the
kernel and its metadata error becomes false. Lengths below 384 bytes use a
bounded stack buffer; lengths at or above 384 use checked allocation, with no
new pathname length limit. This matches the reference's stack/allocation split,
without claiming allocator implementation equivalence.

The Rust boundary is `exists(&Path) -> io::Result<bool>`:
normal filesystem success is `Ok(true)`; filesystem failure or embedded NUL is
`Ok(false)`. Only private ABI/extent defects produce `Err(InvalidData)`:
invalid full-width status, unwritten or non-boolean output, changed input,
out-of-span writes, or an invalid availability value. An arbitrary nonzero
native status is never silently converted to false. These internal contract
errors are not metadata errno. A future caller must propagate them explicitly;
that caller change is documented separately from this source-only leaf.

## Availability protocol and target limits

The leaf owns an AtomicU8 cache with Unknown 0, Present 1 and Unavailable 2.
Unavailable skips statx and requests newfstatat immediately. Initial Unknown
becomes Present after successful statx. On ordinary statx failure, the transport
samples the cache again. Present makes the metadata outcome false; otherwise
HIA requests the reference probe: statx(0, NULL, 0, 4095, NULL). Probe EFAULT
marks Present and completes false for the saved ordinary error. Any other
probe result marks Unavailable and requests newfstatat. Its final outcome
determines true or false.

This cache is independent of std's private cache and the descriptor and
no-follow pathname leaves. No claim is made that separate cache histories are
identical under changing seccomp rules or concurrent environment changes.
The contract covers the same per-call protocol with the stated observed cache
values. Libc interposition, thread-local libc errno side effects, other
architectures, other libc ABIs and process-wide cache equivalence are outside
this raw Linux syscall boundary. No descriptor is opened, closed or consumed.

## Private HIA frame

The Selfhost Core entry is `f0(readbuf, mutbuf, mutbuf) -> u32`. All integers
are little-endian. Input, output and scratch are live and disjoint.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 4 | NPE1 magic, 826626126 |
| 4 | 4 | Phase 0 initial / 1 statx / 2 probe / 3 newfstatat |
| 8 | 4 | Initial availability |
| 12 | 4 | Availability sampled after ordinary statx |
| 16 | 8 | Full raw syscall return |
| 24 | 8 | Saved positive ordinary statx errno |
| 32 | variable | Initial path plus final NUL, or 256 returned bytes |

Initial frames have at least 33 bytes, equal valid cache observations and zero
raw/saved values. Returned frames are exactly 288 bytes. Raw syscall returns
must be zero or a full-width negative errno in -1..-4095. Phase and saved-errno
relationships are validated before output capacity. Metadata bytes are never
read to decide existence: only syscall success matters.

The action is 64 bytes, eight u64 words:

| Word | Meaning |
| --- | --- |
| 0 | Action 0 complete / 1 statx / 2 probe / 3 newfstatat |
| 1 | Cache update: 0 preserve / 1 Present / 2 Unavailable |
| 2 | Syscall 0 complete / 332 statx or probe / 262 newfstatat |
| 3 | Saved ordinary errno only when requesting the probe; otherwise zero |
| 4 | Boolean 0/1 only for completion; zero for a requested syscall |
| 5 | Reserved zero |
| 6 | Next phase, equal to action |
| 7 | Reserved zero |

Malformed input returns u32::MAX. Valid input with fewer than 64 output bytes
returns u32::MAX - 1. Both preserve all output and scratch bytes. Success writes
only the first 64 bytes, preserving input, scratch and unused output.

## Native transport and return-slot ownership

The native public ABI accepts the immutable initial frame, an atomic cache
pointer and one caller-owned u64 output slot. The original pathname remains
live throughout the operation. Initial statx and fallback both use AT_FDCWD and
flags zero. AT_SYMLINK_NOFOLLOW is never requested. Kernel output uses a
256-byte statx buffer or the 144-byte x86-64 stat buffer inside fixed private
stack storage.

Only successful protocol completion writes the public slot, and writes exactly
0 or 1. The u64 status is zero on completion. Private contract failure is
0x100000001 and preserves the public slot. There is no public errno or NUL status:
HIA has already mapped those metadata outcomes to a written false. Rust checks
the full status width, guards, input immutability, cache range and boolean value.
The output starts unwritten, so a missing native write cannot masquerade as false.

## Caller inventory and future integration

The observed store.rs contains six production exists expressions. Five can be
reached in ordinary initialization: the root-directory check, the two
short-circuited database/marker checks before creating intent, the later intent
observation, and the existing-database check. The sixth expression is in the
observation-only recovery guard and remains unchanged. Test assertions remain
unchanged.

A separate external caller preview may replace only those five expressions
under the existing ordinary_initialization_precheck predicate and propagate
the checked bridge's internal error. It preserves short-circuit order and all
other source bytes through an exact inverse. This is a preview against the
observed source, not a future-parent binding or an installed caller. The final
parent may include later initialization layers and must be rebound before
integration. Plain/no-follow validation, descriptor validation and subsequent
open operations remain distinct checks; existence does not authorize them.

## Pending checks

The exact prepared roster is three HIA phase cases, three native filesystem
cases and one Rust decoder mock case, plus separate kernel and libc C layout
witnesses. It covers all final errno numbers, availability transitions, success
independent of metadata fields, NUL/geometry/refusal atomicity, follow/dangling/
loop links, special files, descriptor preservation, non-UTF-8 and long paths,
and invalid/unwritten/out-of-bounds public outputs.

Source definition and any source-format check do not constitute Core admission,
native execution, an archive publication or Node/Worker qualification. Those
stages, current-parent materialization, exact caller integration and final
44-command Node / 27-suite Worker validation remain pending.
