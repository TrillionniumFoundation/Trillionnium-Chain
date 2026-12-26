# Ordinary initialization owner lock

This module owns the ordinary initialization owner.lock open and nonblocking
exclusive flock protocol on native Linux x86-64. The selected ordinary consumer dispatches to this leaf after its existing
namespace checks. The default and nonordinary paths retain their original Rust
open and flock operations. Source preparation and reference archive composition
do not establish a published parent or a qualified Node.

## Existing behavior and scope

The retained Node store source is
/home/qian-qi/chain-hia-913b-incoming-8089632-ordinary-20261222/trillionnium/crates/trnm-pon-node/src/store.rs,
403675 bytes, SHA256
57c3c0482db08af5af51e037131ef667ed697ad7f320c5c3f99a9254e8f6b5eb.
The ordinary_initialization_precheck condition is true only for the ordinary
Legacy or AuthenticatedV1 initialization path, with neither observation-only nor
existing-owner-only mode. The preceding namespace checks stay outside this leaf.

On that path, the original open requests create(true), truncate(false), read(true),
write(true), mode 0600, and O_NOFOLLOW | O_CLOEXEC. It then invokes
try_lock_exclusive once and converts every lock error to WRITER_BUSY. Open errors
retain their I/O conversion. The leaf is selected only for that true ordinary
branch. It supplies no replacement for existing-owner, owner-policy, or other
nonordinary logic and changes no namespace authorization or validation rule.

The actual retained fs2 0.4.3 inputs are:

- src/lib.rs: 16403 bytes,
  38e0f03bb81d76ac8d71b73b00fae648359aa7e1c1b9ba7159cb1b19eb12b987.
- src/unix.rs: 8144 bytes,
  67f0244c118cff918f01b6c164dfe604039ce9160a099ba6e4ff86dcf8ec0097.

Their root is
/home/qian-qi/chain-hia-913b-index-validation-cargo-home-r1/registry/src/index.crates.io-1949cf8c6b5b557f/fs2-0.4.3.
FileExt::try_lock_exclusive delegates to the Unix helper, which makes exactly one
libc::flock(fd, LOCK_EX | LOCK_NB), with no EINTR loop. For this Linux target the
kernel flock syscall succeeds with zero or returns a negative errno.

The retained Rust 1.95 source references are unix.rs blob
7db474544f04abc75e2d66ec007ebe4799a491d3, sys/pal/unix/mod.rs blob
0fbf37fda7fbf00153e690b1e2cc1f4b9ffbf84f, and small_c_string.rs blob
f54505a856e05cca952669988b47a88663607507. The tested marker-open predecessor
records those references in its retained CONTRACT.md.

Rust 1.95 OpenOptions/open_c supplies the retained open mode, uses open64, and
retries Interrupted via cvt_r. Path construction rejects interior NUL with
InvalidInput, no raw errno, and Display text
"file name contained an unexpected NUL byte". This leaf preserves those visible
path/open outcomes. It does not promise identical libc interposition, pthread
cancellation behavior, Debug representation, allocation strategy, or an identical
process-wide resource-allocation trace. The private transport calls Linux syscalls
directly. O_CREAT can create an empty lock file even when the subsequent flock
fails; that original filesystem side effect is preserved.

## Private HIA input and output

The Selfhost Core private entry is
trnm_node_owner_lock_step_hia_v1. It takes three pointer/length spans
(read-only input, mutable output, mutable scratch) and returns a private u32.
It is not the Direct packed ABI. Scratch remains untouched.

All words are little-endian. The 24-byte input header is:

| Offset | Width | Field |
|---|---:|---|
| 0 | 4 | Magic NOL1, 0x314c4f4e, decimal 827084622 |
| 4 | 4 | Phase |
| 8 | 8 | Full-width raw Linux syscall result |
| 16 | 8 | Full-width owned descriptor observation |

Phase 0 has at least 25 bytes, zero raw result and zero descriptor slot. Bytes
24 onward hold a pathname including its terminal NUL. Empty pathname is valid
protocol input and reaches the kernel. A missing final NUL is invalid protocol
geometry; any earlier NUL is the public NUL error without an open request.

Phase 1 has exactly 24 bytes and zero descriptor slot. Its raw result is an open
descriptor 0 through INT_MAX, or a negative errno -1 through -4095. Success requests
flock on that descriptor. Only -EINTR requests another open. Other negative errnos
complete as an I/O error.

Phase 2 has exactly 24 bytes and a descriptor slot in 0 through INT_MAX. Raw zero
completes successfully with that descriptor. Every negative errno -1 through -4095,
including EINTR, completes as the Busy domain. No flock retry exists. Positive
flock results and out-of-range negative results are invalid protocol input.

The private result is zero, UINT32_MAX for malformed input, or UINT32_MAX-1 for
an otherwise valid input with output capacity below 64. Full input validation
precedes the capacity check. Rejections leave all output bytes unchanged; no
input or scratch byte is ever written. Successful publication writes exactly
eight u64 words and leaves any output tail unchanged.

| Word | Complete | Open request | Flock request |
|---:|---|---|---|
| 0 action | 0 | 1 | 2 |
| 1 status | public status | 0 | 0 |
| 2 fd | successful owned fd; otherwise 0 | 0 | owned fd |
| 3 syscall | 0 | 257 (openat) | 73 (flock) |
| 4 argument 0 | 0 | full-width -100 (AT_FDCWD) | owned fd |
| 5 argument 1 | 0 | 655426 (O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC) | 6 (LOCK_EX | LOCK_NB) |
| 6 argument 2 | 0 | 384 (0600) | 0 |
| 7 reserved | 0 | 0 | 0 |

The creation mode is still filtered by the process umask. Existing lock files are
not truncated, chmodded, replaced, or unlinked.

## Transport ownership and state

The public symbol is trnm_node_owner_lock_hia_v1(request, length, descriptor_out)
and returns a full-width u64. Initial input must be phase 0. The public caller
provides live, disjoint request and one-u64 output storage for the entire call.
The assembly has one PLT32 call site to the HIA private entry and three syscall
sites: openat, flock, and a shared failure-close site.

r15 tracks only the descriptor actually returned by this transport's successful
open syscall. An independent stack word records initial, open-observed, or
flock-observed state, outside both private spans. Private action fields never
create ownership. Before issuing flock, transport checks the observed descriptor,
all action fields, and the independent open-observed state. The next state is
flock-observed, which forbids a second flock or an open retry.

The transport zero-extends neither private/public status nor descriptors as a
substitute for validation: private success is tested as u32; the public status
and fd are full u64. Every action field, phase result, and reserved word must
match its permitted state. A successful public completion requires an actual
open, an actual zero-returning flock, and equality of both requested/returned fd
with r15. It writes one u64 once and relinquishes r15.

On Busy or a private refusal/inconsistent action after open, the transport calls
close exactly once on its own r15, clears ownership, and ignores close's result.
Linux close is not retried after EINTR. It never closes an unverified private
output fd or an external descriptor. No explicit LOCK_UN is used. Closing the
last descriptor for the open file description releases the flock; Rust File
clones retain the same lock until the final clone closes. Failures publish no fd.

Public statuses are:

| Status | Typed result |
|---|---|
| 0 | One newly acquired File |
| 1 through 4095 | OwnerLockError::Io preserving the open errno |
| 0x100000001 | OwnerLockError::Io with InvalidData |
| 0x100000002 | OwnerLockError::Io with the original unexpected-NUL error |
| 0x100000003 | OwnerLockError::Busy |

The Rust bridge checks both output guards and the complete status. Errors require
the fd word to remain unwritten. Success checks the full fd fits i32 before the
sole File::from_raw_fd construction. No failure or malformed output is converted
into a descriptor to close. The bridge uses a stack request for pathname lengths
below 384 and a Vec otherwise; HIA owns NUL scanning. It has no Rust open/flock
fallback.

The ordinary Node helper preserves its error split by matching OwnerLockError::Io
into the original I/O conversion and OwnerLockError::Busy into
Error::from("WRITER_BUSY"). Node.owner remains File, declared after db, so the
database closes before the owner descriptor. The integration does not change
that field order or any preceding namespace, owner-mode, or policy check.

## Defined finite validation

The module defines these finite checks; their execution receipts are separate
from production archive emission and whole-Node qualification:

- Three pure HIA cases: exact open/NUL requests; all open/flock errnos and fd
  boundaries; ownership/phase/geometry rejection and capacity-before-write rules.
- Three active filesystem cases: creation mode/flags/nontruncation and open
  failures; contention/release/clone retention with repeated failure fd counts;
  pathname encodings/383/384/long paths plus actual CLOEXEC inheritance.
- One ignored filesystem child case, launched exactly once by the third active
  case using the same private test executable with an exact test selector. The
  child checks that no descriptor names the parent's held owner-file identity;
  numeric slot reuse by runtime startup is permitted. The child is not a product
  executable, recursive test discovery, or a second ordinary Node run.
- One Rust public ABI mock case: full-width error classes, Busy versus Io,
  NUL encoding, guard/refusal behavior, and unique File ownership.
- Three transport-only fault-mock cases: post-open cleanup, post-flock cleanup and
  repeated-flock refusal, and fabricated pre-open ownership/non-EINTR retry
  refusal. They link only the real transport and a private-step mock, never HIA.
- One C ABI witness source with separate glibc and Linux UAPI variants. Kernel
  headers precede common libc headers so their constants are not hidden by
  __GLIBC__. Constants are obtained from actual headers, not defined by the test.
  Both variants check open/flock/close syscall numbers, flags, descriptor width,
  permission bits, and relevant errno values. Only the glibc variant checks
  native open64's O_LARGEFILE == 0; the UAPI flag definition is not falsely
  equated with that glibc choice.

All test scratch requires an explicit fresh absolute
TRNM_OWNER_LOCK_TEST_ROOT outside the source root. Native filesystem tests use
ordinary local files. There is no Cargo, Node, Worker, whole-repository test, or
research target in this leaf's finite definition. The finite controller binds
the complete source/tool/header identities and before/after intervals, fixed test
selectors and the one self-exec child, complete linked HIA and transport text,
unique private-call relocation, and executable read/execute-only segment
properties. The source contract alone is not Core admission, native qualification,
publication, or an actual parent/consumer proof.

## Seventeen-member integration definition

The production builder is hia/platform/node_owner_lock_v1/static_build.py.
It first invokes the exact fifteen-member pathname-metadata predecessor builder,
15821 bytes, SHA256
d52829d9c415e3f33d088443fea4aefe09c43aade92ad1217e4bfe42e7703817.
It freshly emits that entire predecessor, then freshly emits this HIA step and
assembles this transport using the same captured source root and toolchain.
A reference archive assembled from already tested objects supplies expected
constants only; it is never a production builder input.

The first fifteen object names, order, bytes, symbols, and relocation inventories
remain unchanged. The appended objects are node_owner_lock_step.o and
node_owner_lock_transport.o. The complete archive has thirteen public symbols,
six private HIA step symbols, and six single-call transport relocations. The new
public entry is trnm_node_owner_lock_hia_v1. Its one R_X86_64_PLT32 relocation at
text offset 131, addend -4, targets trnm_node_owner_lock_step_hia_v1.
The complete HIA text is 13811 bytes; the transport text is 1111 bytes. The
independent directory-sync archive is unchanged and is not part of these
seventeen initialization members.

The reference archive identity is 164812 bytes, SHA256
0fa92c004a09ecfab932d7c42996cc69359395fb0e268d63117f7f8ad72202f7.
Its canonical lowercase hex plus newline is 329625 bytes, SHA256
722f4b643a803cc86ff20cff9abab4ba7820ec6a733da9cd3b1367efc798a161.
Every production member and complete text is checked before deterministic ar
composition; the complete archive and encoding must match these identities.
The manifest retains the full prior_fifteen_manifest and all source, support,
tool, compiler, and caller captures. Its actual_published_parent stays null;
only a later, explicit publication transaction can bind a real parent.

The source integration inserts initialization_owner(lock, existing_owner_only,
ordinary). Under hia-node-init-io-native, an ordinary call invokes acquire(lock)
and preserves the typed Io/Busy split. All other calls execute the retained
OpenOptions chain and single try_lock_exclusive. The call passes the original
ordinary_initialization_precheck value unchanged. That value already excludes
existing-owner-only and observation-only modes, so the selected leaf always uses
the original create(true) behavior. The previous store and boundary library are
recovered byte for byte by the explicit integration inverse, recorded outside
the product sources with their complete original identities.

The reference seventeen-member composition and source integration are neither
fresh full-source emission nor Cargo, Node, Worker, or production qualification.
The bounded owner-lock result retains its exact active tests, one audited
self-exec child, two real header variants, input/tool intervals, and original
format-control failure. No historical receipt is rewritten by this integration.
