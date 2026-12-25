# Recursive directory creation for ordinary Node initialization

This leaf owns the single ordinary selected create_dir_all call. HIA owns raw
Unix ancestor extents, the ascending/descending creation state machine, mkdir
errno decisions and the follow-symlink directory predicate used after EEXIST.
The assembly only executes HIA requests and transports the resulting bytes.
Rust owns a private request allocation, one atomic cache and error packaging;
it does not parse ancestors, precompute a directory verdict or call std::fs.

This is an isolated source definition. The source predecessor is the prepared
directory-permissions candidate. It is not a published Git parent. The actual
published parent, Core receipt, object identities, native results and archive
identity remain unbound. Current execution trees, prior candidates, original
Node tests and existing publications are unchanged.

## Fixed reference and supported boundary

The reference is Rust 1.95.0 (59807616e1fa2540724bfbac14d7976d7e4a3860),
native Linux GNU x86-64. The installed rust-src was read directly:

| Primary source | Complete bytes | SHA-256 |
| --- | ---: | --- |
| library/std/src/fs.rs | 123250 | bac06d50380e9bc8e7a95a89d209cd9aabe0970e4ec589e5d265ccc44a70f9c4 |
| library/std/src/path.rs | 134544 | 2c41294523392663a73fa3da08864427a05bdd8ff0fff0bd157c0236680593bf |
| library/std/src/sys/fs/unix.rs | 88655 | 77c6419ee048c348d9ed4bef226ce6ceb735d6077d0eb9f6bcac0ef46fa7b86d |
| library/std/src/sys/helpers/small_c_string.rs | 1937 | 6f8b59e7841fcd20e24809e2f182b7120e4c2edff2917877e6de2a5cf5436a73 |

These files are under the fixed toolchain's
lib/rustlib/src/rust directory. DirBuilder::create_dir_all, DirBuilder::mkdir,
Path::parent, Components::next_back/as_path and the stat/try_statx chain are the
operative sources. The std parent and ancestor iterator, rather than a generic
pathname normalization library, define the policy.

The metadata fallback is std's stat64 on this target. The previously reviewed
PathExists leaf records glibc 2.39 stat64 -> fstatat64 -> newfstatat for LP64
x86-64, at glibc blobs 4c8e175b7a6d262dff765f9eac312928604a9b36 and
da496177c9a2ad1e149b01f54ebf1340440b101d. This leaf prepares its own separate
kernel and libc C layout witnesses; a prepared witness is not an executed one.

## Operation and error order

1. An empty path or a path whose parent is None succeeds without any syscall.
2. Starting with the complete original pathname, attempt mkdir with mode 0777.
   The kernel applies the process umask. There is no preliminary metadata call.
3. On success, stop ascending. On ENOENT, record the uncreated ancestor and
   advance to its parent. On EEXIST, query follow-symlink metadata; a directory
   stops ascending. Every other mkdir error is returned immediately.
4. Retry the recorded uncreated paths in reverse order. A successful mkdir or
   EEXIST followed by directory metadata is accepted. Every other error,
   including ENOENT in this descending phase, is returned immediately.
5. Never remove an ancestor created before a subsequent failure.

The original Ancestors iterator is Copy. Its second take(uncreated_dirs) begins
at the original complete pathname, not at the iterator position reached by the
ascending for loop. HIA reproduces that sequence using the original path and
a depth counter.

mkdir uses cvt, not cvt_r: EINTR is returned and is not retried. statx,
availability probe and newfstatat likewise do not retry EINTR. A metadata error
while handling EEXIST does not replace the original mkdir errno: the public
result remains EEXIST, even when metadata failed with EACCES, EINTR or ELOOP.
There is no lstat or no-follow policy in this predicate. A symlink to a
directory may satisfy the EEXIST check; a file, dangling link or failed query
does not.

Embedded NUL is diagnosed by HIA before any filesystem request and is packaged
as InvalidInput with the original message "file name contained an unexpected
NUL byte". Other kernel errors preserve the full positive errno 1..4095 in
io::Error::from_raw_os_error. Private ABI defects are InvalidData, never success.

No claim is made that this leaf is an atomic filesystem transaction, a hostile
filesystem defense, a rollback mechanism or a substitute for subsequent
initialization validation. Existing filesystem races retain the original
mkdir/EEXIST behavior.

## Raw ancestor extents

Paths are Unix byte strings, including non-UTF-8. The initial mkdir sees the
entire unmodified raw pathname, including repeated/trailing separators.
Parent paths are exact prefixes of the same bytes. Parsing follows the locked
Components implementation:

- '/' is the only separator; backslash is an ordinary byte.
- A leading '/' is a root. A leading '.' is a CurDir only for '.' or './...'.
- Empty components and interior/trailing '.' components are skipped.
- '..' is retained as ParentDir; it is never lexically collapsed with a normal
  component. The kernel still resolves it during the actual syscall.
- The last real component is removed and then trailing empty/dot components
  are trimmed, preserving a leading './' where the original parent does.
- A root component alone has no parent; a leading CurDir alone has an empty
  parent.

There is no path canonicalization or UTF-8 conversion. HIA recomputes an nth
ancestor from the original bytes instead of using std's temporary Vec<&Path>.
This keeps path decisions out of Rust. The candidate does not promise std's
allocation strategy or asymptotic cost: repeated parsing can be quadratic in
ancestor depth. All arithmetic is checked by validated extent relationships;
depth and pending are bounded by the raw path length before any ancestor loop.

## Follow-symlink statx protocol

The private AtomicU8 cache has Unknown 0, Present 1 and Unavailable 2. It is
independent of std's private cache and of the other HIA metadata leaves.

After mkdir returns EEXIST, the assembly observes the cache. Unavailable
requests newfstatat immediately. Otherwise HIA requests statx with AT_FDCWD,
flags 0 (AT_STATX_SYNC_AS_STAT) and mask 4095 (BASIC_STATS | BTIME). Success
uses stx_mode; initial Unknown becomes Present. On ordinary statx failure,
the cache is observed again. Present completes with the saved EEXIST.
Otherwise HIA requests statx(0, NULL, 0, 4095, NULL). Probe EFAULT marks Present
and returns EEXIST; any other probe result marks Unavailable and requests
newfstatat with flags zero. Fallback success uses st_mode. The directory
predicate is (mode & 0170000) == 0040000; all other outcomes return the saved
EEXIST.

The kernel statx buffer is 256 bytes and its mode is a 16-bit value at byte 28.
The LP64 newfstatat buffer is 144 bytes and its mode is a 32-bit value at byte
24. Both occupy a zeroed, private 256-byte transport area. Header validation
rejects mode bits outside the applicable width and nonzero mode on errors.

Private cache histories need not coincide with std's process-wide cache under
dynamic seccomp changes or concurrent environment changes. The contract states
the per-call algorithm given the observed cache values. Libc interposition,
thread-local libc errno side effects, other architectures/ABIs and global
cache equivalence are outside this raw syscall boundary.

## Private HIA frame and continuation

The entry is f0(readbuf, mutbuf, mutbuf) -> u32. All numbers are little-endian.
The minimum frame is 97 bytes: a 96-byte header, raw pathname and final NUL.

| Offset | Width | Meaning |
| --- | ---: | --- |
| 0 | 4 | NDA1 magic, 826360910 |
| 4 | 4 | Phase: 0 begin, 1 mkdir, 2 statx, 3 probe, 4 newfstatat |
| 8 | 8 | Direction: 0 ascending, 1 descending |
| 16 | 8 | Depth in the original ancestor sequence |
| 24 | 8 | Number of original paths recorded after ascending ENOENT |
| 32 | 8 | Availability observed for this metadata query |
| 40 | 8 | Latest availability observation |
| 48 | 8 | Full raw syscall result, zero or -1..-4095 |
| 56 | 8 | Returned mode, zero on error/non-metadata phases |
| 64 | 8 | Saved mkdir errno: 17 for metadata phases, zero otherwise |
| 72 | 8 | Saved failed statx errno for phase 3 only |
| 80 | 16 | Reserved zero |
| 96 | variable | Complete original raw path plus final NUL |

Initial direction/depth/pending/raw/mode/errors are zero and cache observations
match. Returned frames reject embedded NUL. Ascending depth equals pending;
descending depth is strictly less than positive pending. The current ancestor
must be nonempty and have a parent. statx/probe cannot have an initial
Unavailable cache; probe cannot follow a Present latest observation and must
carry a saved errno in 1..4095. All padding, phase, geometry, widths and raw
return checks precede output capacity and all output writes.

This is a pure continuation function, not an authenticated session or global
replay tracker. Replaying the same valid state and observation gives the same
action. There is no public Rust resume/clone interface; the transport owns
the private state during one call.

The action is 128 bytes, sixteen u64 words:

| Word | Meaning |
| --- | --- |
| 0 | 0 complete / 1 mkdir / 2 statx / 3 probe / 4 newfstatat |
| 1 | Public status on completion; zero for requests |
| 2..4 | Next direction, depth, pending |
| 5 | Prefix byte extent, excluding the temporary NUL |
| 6 | Saved mkdir errno (17 for metadata, otherwise zero) |
| 7 | Saved statx errno only for a probe request |
| 8 | Cache update: 0 preserve / 1 Present / 2 Unavailable |
| 9 | Syscall number: 83 / 332 / 262; zero for completion |
| 10 | mkdir mode 511; zero otherwise |
| 11 | statx/probe mask 4095; zero otherwise |
| 12 | Next phase, equal to word 0 |
| 13..15 | Reserved zero |

A complete action zeroes words 2..7 and 9..15. Status zero means success;
1..4095 means errno; 0x100000002 means the embedded-NUL result.
Malformed input returns u32::MAX. Valid input with less than 128 output bytes
returns u32::MAX-1. Neither refusal changes any input/output/scratch byte.
Success writes only the first 128 output bytes. A dry decision pass validates
the full frame before the capacity check; the write pass follows the same
decision path with identical immutable input.

Live, disjoint input/output/scratch spans are a raw ABI precondition. The HIA
entry does not detect arbitrary pointer overlap. The checked Rust bridge
provides the required owned/disjoint memory.

## Public transport and Rust ownership

Public ABI:
trnm_node_directory_create_all_hia_v1(request: *mut u8, bytes: usize,
availability: *mut u8) -> u64.

The request is an exclusive writable copy. It remains the complete raw path
between every private HIA call. For a syscall on an ancestor prefix, the
transport saves that one boundary byte, temporarily writes NUL, executes the
syscall, and restores the byte before any next decision or return. It also
saves the 96-byte initial header and restores it on every returning path.
Requests for the availability probe do not modify pathname bytes.

The transport has one private HIA call site and one syscall instruction. It
checks action/full field widths, capacities, reserved words, exact syscall
arguments and extents before a syscall. It does not independently calculate
ancestors or decide an errno policy. A malformed/unwritten action or nonzero
private status produces 0x100000001. The HIA object's complete text remains
the authority for canonical actions; the transport does not claim to detect
every semantically forged but structurally canonical HIA result.

No file descriptor is opened or owned. Atomic cache byte loads/stores use
relaxed x86 atomic access, with no non-atomic Rust access. Rust checks all
request/header/path/terminator/guard bytes and the full 64-bit status before
returning. Both stack and heap storage originate from mutable pointers.
Paths shorter than 384 bytes use the fixed stack allocation; larger paths
use a checked Vec allocation, without an added pathname length limit.

A private error after a completed mkdir retains that filesystem effect.
No transport or bridge error path rolls back created directories.

## Caller and exact inverse

The source-only caller preview replaces only the original
fs::create_dir_all(path)? statement inside the existing missing-root branch.
Under the selected feature, ordinary_initialization_precheck chooses the
new bridge; other routes retain the original std call. Without the feature,
the original std call remains. The predicate, exists short-circuit, preceding
existing-owner refusal, following chmod(0700), metadata checks and later
SQLite/marker operations remain byte-for-byte in place.

The library change adds one module under the same feature/node_init_io_hia
gate. Complete store/library identities and single edit ranges are recorded
in consumer_inverse.json; consumer_original.py reconstructs the entire
prepared permission predecessor. The source-bound inverse is not permission
to install that historical whole file over a future parent.

Future integration must inherit the actual PathExists21 and permission layer,
preserve all five exists replacements and every other real-parent byte, and
apply only this create_dir_all statement delta plus the module declaration.
The actual published parent and qualified source map remain null. A later
version must bind the real complete parent, exact offset, unaffected
prefix/suffix and whole-file inverse before any installation.

## Targeted validation definition and limits

Exactly ten Rust tests are prepared: four pure HIA state tests, three actual
filesystem comparisons, one checked Rust mock case and two assembly/mock
cases. Two distinct kernel/libc C witnesses check the real target layouts.

The pure oracle uses the original std control flow and Path ancestors with
controlled mkdir/directory outcomes. It covers raw '.', './', repeated and
trailing slash, '..', non-UTF-8, NUL, all mkdir errno values 1..4095, ascending
and descending distinctions, metadata EACCES/EINTR, Unknown/Present/Unavailable
and EFAULT/non-EFAULT probe observations, full mode widths, malformed state,
short capacities and complete refusal atomicity.

The filesystem cases compare actual std and native effects under an explicit
fresh root, including symlink-following, loops/dangling links/files, stack/heap
path lengths, partial ancestor creation, 0777/umask, preservation of existing
directory modes and concurrent creator races. No permission-error assumption
depends on whether the runner has elevated privileges.

The assembly mock only tests transport shape/restoration/effect persistence,
and the Rust mock only tests status and memory boundaries. Neither mock enters
the production object. Pure injected errno/probe observations do not claim
real kernel EINTR or seccomp/probe injection. A C witness establishes layout
and constants, not a statx availability environment.

Core admission, actual HIA and assembler emission, full object/text/relocation
inspection, the ten exact Rust cases and two witnesses require separate
execution receipts. This source preparation alone passes none of them.
The original 44-command Node / 6 ELF / 8 CLI / five original cases per profile
and complete Worker product scope remain future qualifications; no targeted
case substitutes for them.
