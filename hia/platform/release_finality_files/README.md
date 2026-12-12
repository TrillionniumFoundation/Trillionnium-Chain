# Native file owner for Release Finality V2

This local, read-only entry accepts three real Unix paths, captures their bounded
bytes through owned descriptors, and invokes the exact frozen
[raw HIA verifier](../../src/consensus/RELEASE_FINALITY_BUNDLE_WIRE.md). The HIA
owner decides path admission, file type, byte limits, read progress, EOF,
metadata stability, close order, verification, and result publication. A small
C carrier transports those private requests to `openat`, `fstat`, `read`,
`close`, and the linked native leaf. It contains no JSON parser, typed-frame
construction, identity calculation, signature check, or external acceptance
callback.

The retained public Rust entry is
[`release_finality::verify_certificate`](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs),
which accepts three byte slices. The retained tree contains no release-finality
file-path API or CLI. This directory therefore defines a **new local file I/O
contract**, with an independently implemented test-only Rust file adapter that
calls the unchanged public verifier. It does not claim to have migrated an
original Rust file CLI.

## File contract and ownership

The input order is committee, independently trusted context, then bundle.
Paths are Unix byte strings, including non-UTF8 names, with 1–4095 bytes each
and no embedded NUL. All three paths are admitted before the first open.
Paths are captured in private HIA state and each is opened exactly once with
`O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK`.

Only regular files with a positive observed length at most the original
2,097,152-byte limit are admitted. Symlinks are refused by the no-follow open;
directories, FIFOs, and devices cannot enter the read loop. The same held
descriptor supplies initial metadata, every read, final metadata, and close.
No path is reopened to obtain the bytes used in verification.

HIA requests at most 65,536 bytes per read and advances by the actual returned
count. Positive short reads are accepted. An interrupted read can retry eight
times at the same position; a ninth interruption is a read refusal. Other read
errors, or EOF before the initially declared length, refuse the request. After
the declared bytes, one actual one-byte read must return EOF. A growing file
therefore cannot silently supply a permitted prefix.

The final `fstat` must preserve device, inode, link count, mode, ownership,
device number, size, block metadata, mtime, and ctime. Atime is intentionally
excluded because the read itself can update it. These are observations of the
held file, not a claim of an atomic snapshot against arbitrary concurrent
writers or proof of a fresh path binding after closure.

Each descriptor is closed before the next path is opened. A successful close
of all three files precedes verification. Close is attempted once; a numeric
descriptor is not retried after a Linux late close error. A preceding read or
metadata refusal remains the primary error if close also reports an error.
An otherwise successful read with a close error is refused and never invokes
the raw verifier. The carrier retains a mechanical cleanup guard for an
unexpected private ABI/protocol failure.

Completed calls and bytes are bounded. Regular-file syscalls can still block
inside the kernel; this synchronous local entry does not establish a hard I/O
deadline. Qualification executes it in bounded disposable child processes.

## Native composition and ABI

`owner.hepta` is a small continuation state machine. Its runtime loans are a
160-byte raw syscall result, a 64-byte command, and 16,384 bytes of private
state. The initial read-only input is the path frame below. No mutable native
loan exceeds the unchanged 1 MiB byte-ABI bound.

The mechanical carrier holds a separate raw byte owner large enough for all
three original 2 MiB documents. Each `read` writes only at the offset and count
requested by HIA. After closure, HIA writes the complete 32-byte `RLFW0001`
header, including the actual admitted lengths. The carrier copies those native
header bytes and lends the exact resulting immutable frame to the frozen raw
verifier. It neither invents that header nor projects any JSON fields.

The raw leaf is deliberately the same **Selfhost** private-input profile in
both variants, supporting up to 6,291,488 actual bytes. The file owner itself
is compiled independently with Selfhost and Direct. Direct's public 1 MiB
wrapper is not widened or used for the large raw loan. Both native call sites
read the complete `uint64_t` return value. A high-word byte-ABI refusal remains
visible and can never be truncated into status zero.

The public shared-library entry is:

```c
uint64_t trnm_release_finality_files_v1(
    const unsigned char *input, uint64_t length,
    unsigned char *output, uint64_t capacity);
```

The caller supplies valid live disjoint pointers. Both public extents are at
most 1 MiB. The high 32 result bits carry byte-ABI refusal: 1 extent, 2 null,
3 address overflow, 4 alias. Otherwise the low word carries the HIA result.
The actual output capacity is conveyed to private HIA state; HIA refuses
capacities below 120 before opening files.

The local path frame uses little-endian u64 lengths:

| Offset | Bytes | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFP0001` |
| 8 | 8 | Committee path length `m` |
| 16 | 8 | Trusted context path length `c` |
| 24 | 8 | Bundle path length `b` |
| 32 | `m` | Committee path bytes |
| `32+m` | `c` | Trusted context path bytes |
| `32+m+c` | `b` | Bundle path bytes |

The frame must contain exactly `32+m+c+b` bytes. Its maximum is 12,317 bytes.
No success flag, precomputed identity, timestamp observation, raw document,
typed value, expected signer count, or descriptor number is supplied by the
public caller.

## Result and refusal

Only complete success copies the 120-byte verified result into caller memory:
committee identity, context identity, statement identity, commit view, and the
availability and commit signer counts. The output suffix is preserved. Every
refusal leaves the entire caller output unchanged. Internal raw bytes and
results are erased and their one private allocation is released on return.

| Low status | Meaning |
| ---: | --- |
| 0 | Complete file capture and raw verification succeeded |
| 1–5, 16–22 | Existing raw verifier's local or semantic refusal; 2 also covers insufficient public output, 4 initial private allocation failure |
| 32 | Invalid path frame or path bytes |
| 33 | Open failed |
| 34 | Initial or final metadata read failed |
| 35 | Nonregular file |
| 36 | Empty file or original 2 MiB length limit exceeded |
| 37 | Read failure, premature EOF, or exhausted interruption allowance |
| 38 | Otherwise successful file capture failed to close |
| 39 | Private carrier/owner contract refusal |
| 40 | Extra EOF byte or changed held-file metadata |

These file-layer classifications are new local statuses. The underlying raw
parser retains its documented local refusal classification; exact original
Rust raw-error ordering is not asserted.

## Build and executable

Use the repository's pinned HIA and Rust environment and an output directory
outside the checkout:

```bash
python3 -B -m hia.platform.release_finality_files.build \
  --backend selfhost --output /private/build/finality-files
```

The build emits `finality-files.so`, `finality-files`, and a source-bound
`build.json`. The binary accepts three positional paths in the same order:

```text
finality-files COMMITTEE_PATH TRUSTED_CONTEXT_PATH BUNDLE_PATH
```

Success exits 0 and writes one 128-byte stdout record: u64 status zero followed
by the verified 120 bytes. Refusal exits 1 and writes only its full u64 status.
The executable makes one bounded output write after the complete result exists.
For a pipe, this record fits `PIPE_BUF`. A failed/short output write is a
transport failure; stdout redirected to an ordinary file is not a durable
atomic file installation. The library's unchanged-output-on-refusal contract
does not depend on stdout.

The builder checks source stability, exact compiler identity, native import
and export sets, unchanged machine text after private symbol binding, and
final shared/executable correspondence. Final readback anchors the **entire
original `.text` section** at its private entry and verifies every byte and
foreign call relocation. Selfhost's exported wrapper symbol can cover only
78 bytes while private Core bodies follow without symbols; symbol size alone
is explicitly insufficient. Negative tests alter both a native instruction
and an internal call relocation and require the reader to refuse them.

## Qualification and remaining scope

```bash
python3 -B -m unittest -v hia.tests.test_release_finality_files
```

The suite opens real disposable files through the unchanged Rust public
verifier's transparent I/O adapter and through the native library/CLI. It
covers original and freshly signed maximum bundles, empty/truncated/oversize
files, exact 2 MiB and three-document maxima, missing paths, directories,
symlinks, FIFOs, device paths, non-UTF8 names, and late invalid signatures.

An explicitly separate observed build checks real short-read syscalls, real
EBADF after closing a disposable descriptor, actual truncation/growth/mtime
changes, and descriptor release after each outcome. EINTR and late close EIO
are labeled injected fixtures; the latter first performs the actual close.
A Direct-specific control uses an actual allocated oversized input to trigger
the real high-word ABI refusal and proves that the carrier preserves it.
Observed builds are not substituted for the ordinary delivery artifact.

File access does not authenticate the source of committee/context pins. The
receiving application must select those independently of the untrusted bundle.
This entry does not integrate a live Node, create a durable accepted-state
record, recover state after a restart, own votes/locks, establish model quality
or retention, grant installation permission, or authorize production activation.

## Compiler guard imports

The reviewed C carrier, observer and CLI retain explicit fortification level3
and stack protection. The existing carrier/import allowlists additionally
recognize only `__memcpy_chk` and `__stack_chk_fail`, as emitted by the actual
C compiler. The original filesystem operation roster, exact HIA object pins,
public exports, libc-only dependency, loader-tag refusals and native text
readback remain unchanged. This does not widen the genuine HIA object import
profile or turn the mechanical C carrier into a pure HIA implementation.
The qualification observer's bounded JSON trace formatting may import the
compiler's `__snprintf_chk`. That exact import is admitted only with
`observed=True`; ordinary owners and the separate HIA/C bridge ELF profiles
do not gain formatting imports. The actual original-file comparison and linked
readback require both ordinary and observed products for each backend.
