# Complete typed worker journal reads

This Linux x86-64 owner provides the two concrete journal reads used by the
worker: AckRecord and MessageIngressRecord. It calls the qualified complete
raw reader, then the genuine HIA line planner, then the genuine HIA decoder
for each nonblank line in its original order. The public API returns an owned,
immutable vector with every decoded field, including full u128 timestamps,
present empty strings, optional values and nested ingress provenance.

## Source and execution boundaries

The raw reader image is pinned to SHA-256
32030a2cd758efcce065662e94135f460c1c8ccfa7ac04f62fe371e29ffb95df.
Its public entry locations come from its contract; the embedded file image is
not assumed to remain at an older layout offset. Read admission completes before
any typed parse: filesystem open and lock, named inode checks, bounded I/O,
64 MiB byte capacity, final LF, whole UTF-8 validation, then 100,000 nonblank
records. Missing paths retain the original empty-result behavior.

journal_lines_plan.hepta preserves Rust str::lines and Unicode trim behavior.
It removes the LF and at most the immediately preceding CR from each physical
line. Nonblank line bytes are passed unchanged through a declared six-scalar
subspan bridge. The Ack and ingress decoders are their exact independently
qualified Selfhost objects. Unknown JSON members retain Serde IgnoredAny
behavior, including deep ignored values and its differences from Value.

The source-owned constructor emits the native ownership and syscall adapter.
Genuine HIA implements planning and both full DTO decoders; allocation,
six-scalar calls, ordinary stream transport and owned lifetime glue are
explicit ISA. Build scripts and Rust observation code are build/test tools.
No Python, Rust, host JSON parser or hosted business callback handles native
runtime records. The native platform link retains its libc boundary.

Each component is rebuilt using the pinned native HIA compiler. A narrowly
verified f0 symbol rename preserves all other symbol, section and relocation
semantics. Linked instruction bytes are checked against the actual compiler
products. GNU assembler storage is normalized only by the reviewed
elf_object_storage helper; raw object, canonical object and receipt remain
available. The complete emitted ownership object stays pinned.

## Owned public API

worker_journal_typed_read.h declares read_ack, read_ingress, view, snapshot,
record and release. There is no caller-selected parser or function pointer.
Borrowed input and writable outputs must be live and disjoint. A successful
read publishes one separate mmap allocation protected read-only. The result
does not retain the caller's path buffer or the original file descriptor.
A refused read leaves out_owner unchanged. Initial ABI refusal changes no
output.

The view begins with 20 little-endian u64 words, totaling 160 bytes:

| Word | Meaning |
| --- | --- |
| 0 | WJTRD01 followed by a zero byte |
| 1 | Actual blob byte length |
| 2 | Kind: 1 Ack, 2 ingress |
| 3 | Record count |
| 4 | Raw journal byte length |
| 5 | Physical line count |
| 6 | Index offset, 160 |
| 7 | Index stride, 40 |
| 8 | Payload offset, 160 + 40 times count |
| 9 | Decoder header size, 256 |
| 10 | Reader byte limit, 67108864 |
| 11 | Reader record limit, 100000 |
| 12 | Read-only flag, 1 |
| 13 | Allocation byte length used by release |
| 14 | Reader read-call count |
| 15 | Reader metadata byte length |
| 16 | Missing-path flag |
| 17–19 | Reserved zero |

Each 40-byte index contains physical line number, raw byte offset, raw line
length, encoded packet offset and encoded packet length, all as u64. Packet
offsets are relative to the whole view. The first starts at payload_offset;
later packets begin at align8(previous packet end), with zero padding.
The final actual packet end is blob_bytes; an empty vector is 160 bytes.
Each encoded length is no greater than raw_length + 2048.

Ack packets retain their complete WJACKR01 header and UTF-8 arena. Ingress
packets retain their complete WJINGD01 header and WJINGE01 count-one wire.
The immutable view may exceed 64 MiB: the original reader limit applies to raw
journal bytes, not this in-memory representation. There is no early encoded
wire limit substituted for the later original encoder operation.

A record view borrows its full packet until exclusive release. Snapshot
copies contain only scalar observations. Successful release invalidates all
borrowed views. A refused munmap preserves the live owner for retry. Private
allocation failure uses the declared native resource category; equivalence of
allocator panic/unwind behavior is not claimed.

The raw reader allocation stays alive through the last successful typed
decode. The adapter labels that boundary explicitly so snapshot hashing can
be composed after successful decode in the original read_raw → decode →
Sha256(raw) order. This owner does not yet implement the snapshot hash.

## Errors

The 320-byte error consists of eight outer u64 words followed by the complete
256-byte genuine decoder diagnostic. The outer words are WJTRER1 with a
trailing zero, kind, phase, physical line, raw offset, raw length, UTF-8
valid_up_to, and UTF-8 error length; zero error length means None.

Phase 1 retains reader categories 1–6 and precise UTF-8 details. Phase 2 has
category 9 and the genuine decoder status in the low 32 bits. Its complete
inner diagnostic retains original JSON line, column, category, missing or
duplicate field, invalid sequence length and unexpected value details. The
first typed failure stops the operation and publishes no partial vector.
Physical coordinates are additional diagnostic metadata for that exact
original line. The original generic context remains invalid worker journal
record. Phase 3 identifies a private component or resource failure.

## Fresh qualification

Run the dedicated unittest module with the repository's pinned Rust 1.95 and
HIA toolchain environment. TRNM_JOURNAL_TYPED_READ_EVIDENCE selects a fresh
output directory; all raw streams and failed attempts are retained.

The original reference extracts eight complete, unchanged journal function
bodies, including read, decode, read_raw and their original filesystem helpers.
It inserts unchanged concrete DTO declarations from main.rs, checks the locked
Cargo feature graph and complete Serde package archives, and invokes the actual
original read<T>. Successful values are transported only after that operation
returns. Typed errors retain the complete original error chain and diagnostic.

Ordinary fixtures cover both types, Unicode/CRLF line metadata, all nested
option masks, output alignment, unknown-field behavior, full u128 values,
reader-before-typed error precedence, filesystem admission, shared lock
deadline, 100,000 records, exact 64 MiB, oversized raw input and an ingress
view larger than 64 MiB. A persistent process reads both types and failures
without losing framing. Separate C11 and C++17 consumers at O0 and O2 exercise
the public API with live owners, exact original-observed values, read-only
mappings, independent path lifetime, released file locks and immutable views
after the file changes.

The retained readback rechecks original/native observations, complete packets,
source intervals, constructor output, exact component objects, scoped symbol
renames, canonical storage and ordinary C/C++ receipts without executing a
native product. This qualification does not resolve earlier independently
scoped loader holds, activate production, retire Rust or claim a complete
native worker.
