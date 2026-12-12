# Worker journal raw reading

This component implements the complete `read_locked` and `read_raw` bodies
from `trillionnium/crates/trnm-worker-agent/src/worker_journal.rs` for Linux
x86-64. It uses the original 64 MiB byte limit and 100000 nonblank record
limit. Its callable data owner can hold the full limit; the 65536-byte
ordinary transport chunk size never narrows the journal domain.

The runtime is a standalone native ELF emitted by real pinned HIA execution.
It contains the exact qualified `worker_journal_file` image at offset40960,
including its actual open, shared lock, named inode checks, file destruction
and one process-global Rust1.95-compatible statx availability byte. The
embedded image SHA is pinned in the authoring generator, contract and ABI.
There is no runtime Python, Rust, libc, host business proxy or fixture answer.
The file and syscall owner remains an explicit reviewed ISA boundary.
Journal validation is implemented by the genuine HIA program
`src/worker_agent/journal_stream_validate.hepta`. Every build freshly compiles
that source with the exact native compiler, retains its Core, wire and
relocation-free object, and embeds its29719-byte machine text at offset8192.
The I/O adapter calls that entry directly; it contains no local UTF-8 decoder,
terminal-LF validator or nonblank-record counter. The build then executes the
HIA image composer and compares every resulting byte with this composition.
The composer's private request is the eight-byte tag followed by the exact
freshly compiled validator text. Its HIA copy loop places this bound payload
into the reserved image span. Source/object/text pins and the retained request
bind this build input; the constructor does not authenticate arbitrary code
payloads supplied by a caller. No journal or business logic runs in the build
driver. This avoids expanding the validator into thousands of source literals
and keeps the pinned compiler and existing byte-buffer profiles unchanged.

## Original operation and refusal order

`read_locked` borrows an admitted file owner from the embedded image. A
second typed entry, `read_fd`, runs the same native core on any live borrowed
Unix file descriptor, preserving the original helper's complete `File`
domain, including pipes, directories, write-only handles and memfd. Neither
entry requires or invents regular-file admission for that borrowed operation.
It
obtains actual metadata and refuses a length above67108864 before seeking.
It then performs a real `lseek(fd,0,SEEK_SET)`, reads until EOF or67108865
bytes, and refuses actual data above the limit. Seek errors are not retried;
read EINTR is retried. No synthetic file contents or metadata substitute for
these kernel operations. The borrowed file's real offset is never restored,
including after read, byte-capacity, record-completeness or validation errors.

After bounded I/O finishes, genuine HIA processes the actual returned bytes in
spans of at most65536 bytes. It carries a private96-byte decoder/count
checkpoint and a32-byte result on the adapter's stack; callers cannot supply
or mutate this checkpoint. The final call alone determines semantic success.
The resulting bytes must be empty or end in LF, the entire byte slice must
be valid UTF-8, and at most100000 lines may be nonblank, in that order.
The HIA decoder preserves the original UTF-8 error's `valid_up_to` and
`error_len`; counting saturates at100001. It defers UTF-8 and count failures
while processing later chunks, so a missing terminal LF still wins over
invalid UTF-8 and invalid UTF-8 after the100001st row still wins over capacity.
The HIA byte-capacity check also precedes these final validation results.
Read/seek errors retain precedence because validation starts after I/O.

Rust `str::lines` splits LF and CRLF. Bare CR, U0085, U2028 and U2029 never
create extra records here. Blankness recognizes ASCII U0009..U000D and U0020,
plus U0085, U00A0, U1680, U2000..U200A, U2028, U2029, U202F, U205F and U3000.
NUL, U001C..U001F, U180E, U200B and UFEFF count as non-whitespace. JSON
parsing is not part of either original helper and is not added by this owner.

`read_raw` first calls the bound original-compatible `open_regular` owner
read-only without create. Only std::io NotFound from that complete operation
returns an independent empty result. Other failures remain failures. A real
shared lock uses the original one fixed500ms deadline. The named file is
checked against the open inode before and after `read_locked`. A final path
failure destroys the intermediate bytes before dropping the file. All file
destruction uses the exact embedded owner, including ignored close errors and
the original debug EBADF abort, before a successful result is published.

## Owned result and callable interface

`worker_journal_read.h` describes the complete private SysV ABI. `abi.json`
contains fixed image-relative function offsets and the composed file entries.
The entire53248-byte image is mapped with49152 bytes RX and4096 bytes RW;
no RWX mapping or dynamic loader is required. The result is a separate
anonymous mapping, protected read-only before publication. Its first128
bytes are the snapshot header; data begins at offset4096. Each result owns
its bytes independently of caller path buffers and the source descriptor.

All three read entries require an output owner pointer and a two-word UTF-8
error detail pointer. The owner output is unchanged on refusal. Error detail
is written only for category6 UTF-8 errors and otherwise remains unchanged.
The categories1..5 retain `worker_journal_file` meanings. Original semantic
reasons8,9 and10 mean byte capacity, incomplete terminal record and record
capacity. Category6 has low32 zero and carries the exact byte offset and
optional error length in the detail output; length0 means `None`.

`view` exposes immutable bytes and length. `copy_chunk` safely copies any
bounded requested span without imposing a journal-wide test harness limit.
`snapshot` exposes byte length, row count, actual read-call count, bytes read,
initial actual metadata length, missing-path observation, limits and the
historical source FD. That integer is never retained file authority.
`release` makes one real munmap call; an error preserves the mapped result
for retry. Successful release invalidates every result view.

All pointer spans must be live and accessible. Writable outputs must not
overlap inputs, each other, private file owners or immutable result mappings.
Caller mutation of a file owner is exclusive. Result views can be shared
until the owner obtains exclusive access for release. Arbitrary invalid
pointers and concurrent release are outside this private ABI's domain.

## Ordinary executable protocol

The process takes no arguments. Each request is four little-endian u64 words
`(operation,arg1,arg2,arg3)`; path operations append `arg3` raw path bytes.
The process retains at most one file owner and one result owner. Every
completed operation emits192 bytes: eight u64 words `(WJREAD01,status,
utf8_valid_up_to,utf8_error_len,have_file,have_result,payload_bytes,auxiliary)`
followed by the128-byte result snapshot, or zero snapshot if no result exists.
UTF-8 detail starts at U64_MAX unless that operation reports a UTF-8 error.
Only a successful chunk operation appends payload bytes after this response.

| Operation | Arguments | Required state and effect |
| --- | --- | --- |
|1 read_raw|`0,0,path_length` then path|No result; perform the complete original read_raw.|
|2 file_open|`writable,create,path_length` then path|No file; call the exact embedded open. Both booleans0/1.|
|3 read_locked|`0,0,0`|File present, no result; borrow and read it.|
|4 copy_chunk|`offset,capacity,0`|Result present; capacity<=65536, append actual copied bytes.|
|5 result_release|`0,0,0`|Result present; unmap it.|
|6 file_release|`0,0,0`|File present; drop it through the embedded owner.|
|7 file_seek|`absolute_offset,0,0`|File present; perform real SEEK_SET; auxiliary is resulting offset.|
|8 file_lock|`exclusive,0,0`|File present; boolean0/1, original bounded lock.|
|9 file_check_named|`0,0,0`|File present; exact embedded named inode check.|
|10 snapshot|`0,0,0`|Result present; report its immutable header.|

Unknown operations, invalid frame booleans, nonzero reserved arguments,
impossible state, input I/O errors or incomplete frames exit64. Output I/O
and allocation/capacity failures exit71.
Clean EOF releases any retained result and file, then exits0. File seek is a
transport operation exposing actual descriptor state for integration; it is
not an added step in `read_locked` or `read_raw`.
The ordinary entry calls the exact embedded file image's standard-FD
sanitization and SIGPIPE initialization. Closed0/1/2 become `/dev/null`
handles before any owned file can take those numbers. Input uses the same
embedded8192-byte buffered reader; the first logical byte does not retry
EINTR, while remaining header and path `read_exact` calls do. StdinRaw EBADF
is EOF and StdoutRaw EBADF is accepted discarded output. Every normal exit
releases retained result and file owners before leaving the process.
Each192-byte response header and each following chunk is a separate
LineWriter `write_all` plus flush transaction, using the embedded file image's
same bound last-LF prefix/suffix writer. This preserves partial output when
a one-shot kernel EBADF discards one span and a later write succeeds.
Ordinary executable startup installs SIGPIPE ignore, matching Rust: writing
to a readerless stdout pipe reports an EPIPE transport failure and exits71.
Failure to install that policy aborts. Callable entries do not change their
caller's signal policy. Private cleanup abort resets and unblocks SIGABRT
before sending the actual process signal.

## Explicit equivalence boundaries

The original Rust1.95 `Read::take(...).read_to_end(Vec::new())` uses its
allocator, a32-byte initial probe, adaptive vector growth and adaptive read
buffer sizes. This owner maps67117056 bytes once after the successful seek
and reads chunks of at most65536 bytes, always respecting the original
67108865-byte `take` ceiling and retrying EINTR. Missing-path empty results
use8192 bytes. The full successful result mapping becomes read-only with
mprotect. The chunked HIA validator never raises an existing HIA harness cap.

Allocation failure and mprotect failure return category5 with native errno.
Private internal cleanup failures abort rather than publish leaked or stale
ownership. Rust allocation failure/unwind behavior, exact allocation sizes,
per-syscall buffer sizes, adversarial schedules that depend on those sizes,
and seccomp rules that distinguish added allocation/protection operations
are not claimed equivalent. The actual kernel file state, visible data,
declared semantic ordering and offset effects remain independently testable.
The file owner's existing clock/vDSO and allocation boundaries also apply.

This component does not retire Rust, activate production, complete journal
append/encode/replace/atomic-write, validate JSON records, establish the
whole Worker service budget or close the full rewrite gate. Those claims
require their own original operation and resource evidence.

## Qualification and retained evidence

Run from the repository root with the pinned HIA toolchain/native compiler
and the locked Rust 1.95 toolchain available to an unprivileged Linux x86-64
user:

```sh
python3 -B -m unittest hia.tests.test_worker_journal_read
```

Set `HIA_WORKER_JOURNAL_READ_EVIDENCE` to a fresh evidence directory to retain
the complete run. The test constructs `qualification/` beneath that directory.
For independent later readback, use:

```sh
python3 -B -m hia.platform.worker_journal_read.qualify \
  --output /absolute/evidence/qualification --read-only
```

The qualification compares 84 disposable original/native callable scenarios
covering the complete 64 MiB byte limit and 100000 nonblank record limit,
UTF-8 error spans, Unicode whitespace, ordering of competing failures,
borrowed descriptor kinds, fixed shared-lock deadline, named inode changes,
real growth/shrinkage between metadata and read, and one-shot kernel errno
controls. Successful reads retain every actual byte and bounded copy span.
Native result mapping permissions, actual unmap and descriptor lifetime
are checked independently from semantic return codes.

The actual syscall controller keeps successful syscalls as kernel CONTINUE
operations; it never supplies successful read bytes or metadata. Its retained
request and response bytes are reread independently. A child used to probe
immutable result write protection must not inherit an active notification
filter: controlled scenarios explicitly omit that separate fork probe while
retaining mapping and unmap checks. Other successful scenarios execute the
write probe and retain its actual SIGSEGV result. This distinction prevents
a test-harness deadlock without weakening the compared read operation.

Fifteen complete ordinary-process streams and separately compiled C11 and
C++17 consumers exercise the public ABI, raw Unix paths, independent result
ownership, result retention after unlink, borrowed descriptor preservation,
bounded chunks and actual release. Thirty-one deliberately damaged retained
evidence variants must be rejected. The reader pins the independently
reviewed source-derived compiler core, wire and native object, then verifies
the real sealed compiler invocation, object relink, original helper/dependency
construction, full source closure and every observation. Negative controls
share immutable evidence through hardlinks and atomically detach any changed
file; the baseline evidence inventory must remain unchanged.

The readback separately pins the genuine validator's source, canonical Core,
compiler wire, native object and extracted instructions. A second retained
sealed-compiler invocation must reproduce that object byte for byte.
Its sole export is `f0` at offset0, with no imports, relocations, runtime
allocator or host callback. The reader checks that those exact instructions
occupy the callable owner image. Six additional negative controls refuse
omitted or altered validator source, Core, object, text and producer streams,
including coordinated changes to receipt hashes.

The pinned HIA compiler compiles both the semantic validator and the image
emitter. UTF-8 decoding, Unicode nonblank counting, cumulative byte bounds and
final LF/error precedence are genuine HIA runtime computations. The file,
metadata, locking, allocation, result lifetime and syscall adapter remain the
explicit reviewed ISA boundary. HIA Core checks do not prove arbitrary
emitted I/O instructions, complete Worker integration or package retirement.
