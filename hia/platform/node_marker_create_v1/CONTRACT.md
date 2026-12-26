# Exclusive initialization-marker creation

This independent ordinary filesystem leaf is a source candidate after the
owner-lock leaf. Its actual published parent is null. It is not installed in
the current Node tree or the joint seventeen-member candidate. Source
definition, Core admission, finite native checks, static archive publication
and a future Node qualification are separate observations.

## Retained ordinary operation

The intended future caller replaces only the creation of the initialization
intent marker, preserving the surrounding initialization order:

    OpenOptions::new().write(true).create_new(true).mode(0o600)
        .custom_flags(O_NOFOLLOW | O_CLOEXEC).open(&marker)?

Writing the marker body, syncing it, syncing its directory and the init-intent
cut remain separate operations at their original call sites. Owner-policy and
other initialization branches are outside this leaf.

On Linux x86-64, the exact request is openat 257, AT_FDCWD -100,
flags 655553 (0xA00C1 = O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC)
and mode 384 (0600 before the existing process umask). It requests no truncation,
append or nonblocking behavior. Only EINTR is retried. Every other kernel error
is returned as its positive raw errno. A pre-existing regular file, directory,
symlink, dangling symlink or FIFO is never opened or replaced by this operation.

The retained language/library references are Rust 1.95.0:

- library/std/src/sys/fs/unix.rs, blob
  7db474544f04abc75e2d66ec007ebe4799a491d3: OpenOptions access/creation/custom
  flag composition and open_c/cvt_r.
- library/std/src/sys/pal/unix/mod.rs, blob
  0fbf37fda7fbf00153e690b1e2cc1f4b9ffbf84f: cvt_r retries Interrupted only.
- library/std/src/sys/helpers/small_c_string.rs, blob
  f54505a856e05cca952669988b47a88663607507: the 384-byte path threshold and
  the interior-NUL InvalidInput error.

The bridge uses a 16-byte header and a 400-byte stack request when the pathname
is shorter than 384 bytes. Longer pathnames use an exactly sized vector.
HIA, rather than Rust, decides whether path bytes contain an interior NUL.
The public NUL error has kind InvalidInput, no raw errno and the exact Display
text "file name contained an unexpected NUL byte". An empty pathname is a
well-formed request passed to the kernel. Path bytes need not be UTF-8.

This boundary preserves the stated ordinary kernel operation. It does not
claim equivalence for libc interposition, pthread cancellation, Error Debug
formatting, allocation details or invalid unsafe pointers. The caller must not
concurrently mutate request storage or close an FD owned by the call.

## Private pure step

The fixed Selfhost private entry uses six spans:
input pointer/length, output pointer/length and scratch pointer/length, returning
u32. Export f0 is renamed trnm_node_marker_create_step_hia_v1. The private
return is not the packed-u64 Direct ABI. Public transport retains a full u64.

The input uses little-endian fields:

| Offset | Width | Meaning |
| --- | --- | --- |
| 0 | u32 | NMC1, 826494286 (0x31434d4e) |
| 4 | u32 | phase 0 or 1 |
| 8 | u64 | raw syscall result |
| 16 | remaining bytes | phase-0 pathname including terminal NUL |

Phase 0 is at least 17 bytes, has raw result zero and ends in a NUL. An earlier
NUL yields the valid public NUL error without a syscall request. A missing
terminal NUL or malformed geometry is a private rejection. Phase 1 is exactly
16 bytes and accepts only FD values 0..=i32::MAX or signed results -1..=-4095.
Only -4 requests another attempt. FD zero is a valid successful result.

The output consists of eight u64 words:

| Word | Meaning |
| --- | --- |
| 0 | action: 0 complete, 1 openat |
| 1 | public status |
| 2 | FD, only on successful completion |
| 3 | syscall number |
| 4 | dirfd |
| 5 | flags |
| 6 | mode |
| 7 | reserved zero |

A create request is exactly
[1, 0, 0, 257, 18446744073709551516, 655553, 384, 0].
Completion clears words 3..7. Error completion also clears the FD word.
Public status is zero, raw errno 1..4095 or interior-NUL 0x100000002.

f0 first validates the entire input, then checks output capacity, then publishes
exactly 64 bytes. Invalid input returns u32::MAX; valid input with less than
64 output bytes returns u32::MAX-1. Both leave output and scratch unchanged.
Scratch is unused. The original marker-open control-flow and instruction graph
are retained under symbol/SSA-helper renaming and the three request constants.

## Transport, FD ownership and pathname side effects

trnm_node_marker_create_hia_v1(request, length, descriptor_out) returns u64.
The caller supplies a live immutable request and one aligned writable u64.
The typed bridge keeps input alive and uses disjoint guarded output storage.

The initial phase must be zero; null pointers and lengths below 17 are rejected
before request-header access. The transport contains one private call site.
It remembers the original pathname, validates every operation word, performs
the requested syscall and records the actual raw result in a 16-byte phase-1
frame with header 0x0000000131434d4e. A retry is permitted only after an actual
-EINTR result. No caller-supplied phase-1 result can fabricate ownership.

Register r15 independently records the actual FD obtained by this transport's
own successful openat. A successful HIA completion must agree with r15 and
the actual recorded result. Only then is one u64 published, ownership cleared
from transport and the FD transferred to Rust.

A private-step rejection or inconsistent completion after a successful create
closes exactly that owned FD once, without retrying Linux close, then returns
contract status 0x100000001. It never takes an FD to close from an untrusted
HIA output field. With no owned FD it closes nothing. Errors and contract
failures leave the public output word unchanged.

**No failure path unlinks the created pathname.** A successful openat may have
already created an empty file; if a later contract check rejects, that file
remains present. Removing it would change the operation's side effects and
could race with another user of the pathname. There is no pathname rollback.

Rust checks full-width status, both guards, no publication on an error and the
full-width successful i32 FD bound. Only a valid success reaches the sole
File::from_raw_fd. There is no Rust open/create fallback and malformed ABI
output never authorizes closing an arbitrary external FD.

## Finite source definitions

The nine-file candidate defines four Rust harnesses and one C witness. Their
eventual execution is confined to a fresh explicit TRNM_MARKER_CREATE_TEST_ROOT
outside the candidate and all product checkouts. Every Rust selection runs with
--test-threads=1; no extra child process is defined. The finite controller uses
a private umask 077, so the mode-0600 comparison has a fixed process environment.
The path root must be short enough to construct 383- and 384-byte absolute paths.

| Harness | Cases | Link inputs |
| --- | ---: | --- |
| pure phase | 3 | freshly emitted HIA step |
| filesystem comparison | 3 | same fresh step and transport |
| public ABI mock | 1 | Rust mock only |
| transport fault mock | 2 | transport plus a Rust private-step mock, no HIA |
| C witness | 1 executable | actual host headers |

The phase cases retain all errno 1..4095, FD boundaries, geometry, NUL handling,
capacity 0..63, input/scratch immutability and output refusal atomicity. The
public ABI mock also checks every errno, full-width statuses/FDs, guards and
unique ownership transfer from a real descriptor.

The filesystem cases use separate fresh native/std paths, or deliberately
remove a successful test fixture before recreating the same pathname with std.
They compare mode, fcntl flags, initial offset, writable contents and offset
updates, read EBADF, descriptor close and unchanged FD counts. A repeated
creation has only its first success, with the inode and contents retained on
later failures. Non-UTF-8, 383/384-byte and longer paths, missing parents,
overlong components, empty paths and interior NUL are covered. Pre-existing
file, directory, both symlink forms and FIFO all remain unchanged after the
matching std/native error.

The post-open fault case uses seven fresh pathnames, one for each injected
private failure, and a distinct unrelated external file. It verifies the actual
owned FD is closed, the external FD remains live and each newly created empty
file remains present. The pre-open case rejects forged success and a retry
after genuine missing-parent ENOENT. An absent leaf is not used for that error
because an absent leaf is the successful creation case.

The C witness binds the syscall numbers, access/creation flags, mode argument,
errno and FD observations to actual Linux x86-64 headers. Native validation
must retain complete HIA/transport text, the single private-call relocation,
full linked text and exact R-X mappings. The public mock does not link HIA;
the transport mock links no HIA object and its single call must resolve to the
private Rust fault fixture.

Definitions and historical marker-open evidence are not a native PASS for this
new leaf. Core, emitted object hashes, native results, an actual published
parent and whole-Node qualification remain pending until their own real runs.
