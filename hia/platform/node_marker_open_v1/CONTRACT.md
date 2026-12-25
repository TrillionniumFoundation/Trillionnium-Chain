# Marker pathname open owner

This module owns the selected ordinary marker-open operation alongside
descriptor metadata observation. The source integration selects this owner in
validate_initialization_marker. Source admission, finite native validation and
the complete Node qualification are recorded separately. A published parent is
bound by the current publication controls.

## Retained operation

The intended call replaces exactly this selected marker operation:

    OpenOptions::new().read(true)
        .custom_flags(O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC).open(path)

On native Linux x86-64 the request uses openat 257, AT_FDCWD -100, flags
657408 (0xA0800) and mode 438 (0666). No create or truncate flag is present.
The mode argument is retained although this non-creating call does not use it.
Only EINTR is retried. Other kernel errors remain the same positive raw errno.

The reference is Rust 1.95.0:

- library/std/src/sys/fs/unix.rs, blob 7db474544f04abc75e2d66ec007ebe4799a491d3:
  OpenOptions default mode, flag composition and open_c/cvt_r.
- library/std/src/sys/pal/unix/mod.rs, blob 0fbf37fda7fbf00153e690b1e2cc1f4b9ffbf84f:
  cvt_r retries only an interrupted error.
- library/std/src/sys/helpers/small_c_string.rs, blob
  f54505a856e05cca952669988b47a88663607507: paths shorter than 384 bytes use the
  stack path and longer paths allocate. An interior NUL is InvalidInput,
  has no raw errno and displays "file name contained an unexpected NUL byte".

The Rust bridge uses the same path-length threshold with its 16-byte request
header. HIA performs the interior-NUL decision. An empty path remains a valid
request and is passed to the kernel. Path bytes need not be UTF-8.

The boundary preserves this ordinary kernel operation, not libc interposition,
pthread cancellation points, Error Debug representation, allocation details or
the behavior of an invalid unsafe pointer. The process must not concurrently
mutate the borrowed pathname storage or close a descriptor owned by the call.

## Pure private step

The private entry is the fixed Selfhost six-span ABI:
input pointer/length, output pointer/length, scratch pointer/length, returning
u32. The source export f0 is renamed trnm_node_marker_open_step_hia_v1.
The private result is not a packed u64 Direct ABI.

The input is little-endian:

| Offset | Width | Meaning |
| --- | --- | --- |
| 0 | u32 | NOP1 magic 827346766 |
| 4 | u32 | phase 0 or 1 |
| 8 | u64 | raw syscall result |
| 16 | remaining bytes | phase-0 pathname including terminal NUL |

Phase 0 has at least 17 bytes, raw result zero and a terminal NUL at the end.
Any preceding NUL is a valid public error decision rather than an open request.
A missing terminal NUL, invalid header or invalid phase is a private rejection.
Phase 1 is exactly 16 bytes. Its result is either a descriptor in 0..=i32::MAX
or one of the signed values -1..=-4095. Other values are invalid. Descriptor
zero is valid. Only -EINTR (-4) requests another open.

The output is eight little-endian u64 words:

| Word | Meaning |
| --- | --- |
| 0 | action: 0 complete, 1 open |
| 1 | public status |
| 2 | descriptor, only on successful completion |
| 3 | syscall number |
| 4 | dirfd |
| 5 | flags |
| 6 | mode |
| 7 | reserved, zero |

An open action is exactly
[1, 0, 0, 257, 18446744073709551516, 657408, 438, 0].
Completion zeroes words 3..7. Error completion also zeroes the descriptor.
Its status is the raw positive errno or 0x100000002 for an interior NUL.

f0 validates the complete input first, then checks output capacity, and only
then publishes 64 bytes. Invalid input returns u32::MAX. Valid input with a
short output returns u32::MAX-1. Both leave the entire output and scratch
unchanged. Scratch is unused. Each function has globally unique SSA definitions.

## Public transport and ownership

trnm_node_marker_open_hia_v1(request, length, descriptor_out) returns a full u64.
The caller supplies a live immutable input and one aligned writable u64 output.
The Rust bridge supplies guarded disjoint spans. Null input/output, an initial
phase other than zero or an input shorter than 17 bytes is a contract error.

The assembly contains one call site to the private step. It remembers the
original pathname, executes only a fully validated open action, records the
kernel result in a stack phase-1 frame and asks HIA to decide the next step.
A retry is accepted only if the actual previous result was -EINTR. The request
constants, reserved word and completion fields are independently checked.

The transport starts with no owned descriptor. Only its own successful openat
can assign its owned-descriptor slot. Before publication, HIA's successful
descriptor must equal both that slot and the actual recorded syscall result.
The transport then writes one u64 and transfers ownership once. It cannot
manufacture success from a caller-supplied phase-1 request or close a descriptor
taken from an output field.

If the step rejects or returns inconsistent fields after a successful open,
the transport closes its owned descriptor once, clears ownership and returns
0x100000001. It does not retry close on Linux. With no owned descriptor, it
does not close anything. Public error and contract returns leave the caller's
output word untouched.

Public status is zero, errno 1..4095, interior-NUL 0x100000002, or contract
failure 0x100000001. The Rust bridge checks full-width status, guard words,
error-output nonpublication and the successful i32 descriptor bound. Only then
does File::from_raw_fd construct the unique Rust owner. There is no Rust open
fallback, and a malformed ABI output is never treated as authority to close an
arbitrary external descriptor.

## Finite validation definitions

The candidate defines four separate Rust harnesses and one C witness. Every
Rust harness must run with --test-threads=1 and a new explicit
TRNM_MARKER_OPEN_TEST_ROOT outside the candidate and every product checkout.
The root must be short enough to construct absolute 383- and 384-byte pathnames.
The concrete future runner must bind these source and tool identities and keep
raw command streams and failures.

| Harness | Defined cases | Link inputs |
| --- | ---: | --- |
| pure step | 3 | freshly emitted HIA step only |
| filesystem comparison | 3 | same HIA step and transport |
| Rust public ABI mock | 1 | Rust mock only, no native object |
| transport ownership fault mock | 2 | transport plus Rust private-step mock, no HIA object |
| C witness | 1 executable | host C headers, no native archive |

The phase cases cover every errno 1..4095, descriptor boundaries, empty and
non-UTF-8 path bytes, short and long inputs, NUL rejection, invalid geometry,
all output capacities below 64, full output and scratch refusal atomicity.

The filesystem cases compare the configured std operation with native results:
contents, exact fcntl flags, offsets, read-only behavior, rename/unlink lifetime,
descriptor close, non-UTF-8 names, the 383/384 threshold, longer paths, missing
paths, interior-NUL kind/display/raw errno, directories, refused symlinks and
nonblocking FIFO open/read.

The public-ABI mock checks full-width statuses, output guards, unchanged error
output, NUL routing and the sole File ownership handoff using a real descriptor.
The private-step fault mock runs the real transport and real openat, injects
seven post-open faults, and verifies the actual opened descriptor is closed
while an unrelated live descriptor remains open. It also rejects forged
pre-open success and a non-EINTR retry without closing an external descriptor.
Mocks are control fixtures, not production fallback paths.

A future native run must verify complete HIA and transport text, the single
private call relocation, actual linked text and R-X mapping for each applicable
native harness. The contract and test definitions are inputs to those checks;
emitted artifacts, actual test results and Node qualification are recorded
separately.
