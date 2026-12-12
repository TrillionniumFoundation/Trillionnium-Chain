# Callable native worker journal append

This module implements the complete ordinary append transaction from
[worker_journal.rs](../../../trillionnium/crates/trnm-worker-agent/src/worker_journal.rs)
as a GNU/Linux x86-64 callable owner. The exported function is
`trnm_worker_journal_append_v1` in
[worker_journal_append.h](worker_journal_append.h).

New-line and history admission execute genuine HIA produced by the pinned
Selfhost compiler. The HIA policy calls the complete
[journal_value_validate](../../src/worker_agent/journal_value_validate.md)
implementation, including the locked serde_json 1.0.149 Value number, string,
duplicate-member and recursion behavior. It does not substitute IgnoredAny,
a field-only DTO parser or a syntax-only JSON recognizer.

The transaction's platform I/O orchestration remains explicit reviewed
x86-64 source in [adapter_linux_x64.S](adapter_linux_x64.S). An actual HIA
constructor emits its object, and the native build links it with the actual
HIA policy object. The constructor copies the exact private, hash-verified
qualified reader product into the object. That build payload is an input
to composition, not an independent runtime source-authentication facility.
Python is a hosted build and qualification driver. Neither the normal
executable nor the callable product invokes Python, Rust, a hosted JSON
parser or a business proxy at runtime.

The independent GNU assembler reference retains its raw object at
`native/reference/reference.o` and a separate raw/canonical pair plus
receipt under `native/reference/object-storage`. The reviewed
[ELF storage helper](../elf_object_storage.md) normalizes only zero-valued
file padding and section file offsets. Every section payload, symbol,
relocation and section alignment remains unchanged. This admits the
storage layouts produced by GNU as 2.42 and 2.46 while retaining the same
62,632-byte HIA-emitted append object; it does not change the constructor
source or its business instructions. Independent evidence readback checks
the actual raw reference, the complete receipt and the exact emitted
object again.

## Original operation order

Every stage returns before the following stage on error:

1. Scan the complete proposed UTF-8 line for any raw CR or LF.
2. Parse that entire line as the original default serde_json Value.
3. Derive the raw Unix parent path and create the parent directories.
4. Open the regular journal for writing, creating it if absent.
5. Acquire the original exclusive advisory lock with its 500 ms deadline.
6. Check that the named file still denotes the opened file.
7. Read the locked history with the original 64 MiB and 100,000-record
   reader bounds, terminal-LF rule and whole-input UTF-8 admission.
8. Decode every nonblank history line as a complete Value.
9. Require fewer than 100,000 history records, then apply checked
   history length plus new line length plus one LF against 64 MiB.
10. Seek to the descriptor's end, write all new-line bytes, then write the
    separate one-byte LF.
11. Sync the journal, repeat the named-file check, then open and sync the
    parent directory while the same journal descriptor and lock remain owned.
12. Release the private read result, descriptor owner and parent allocation.

This order has observable consequences. A valid JSON string exceeding
64 MiB can create the parent directories and an empty file before the late
size refusal. An invalid proposed line has no filesystem effects. An invalid
history record wins over the append count check at exactly 100,000 records.
The reader's own count refusal wins before decoding at 100,001 records.
A missing final LF wins over invalid history UTF-8.

History splitting matches Rust lines: one LF terminates a line, and only
one immediately preceding CR is removed. Unicode trim determines whether
a line is blank; nonblank lines are passed unchanged to the Value parser.
Thus a leading non-ASCII space in a nonblank line is still a JSON error.
JSON error line/column positions refer to that original line span.

Late I/O errors can leave a partial appended record. This module does not
introduce rollback behavior absent from the original.

## Shared file and reader ownership

The complete qualified
[reader image](../worker_journal_read/README.md) is embedded unchanged. Its
SHA256 is
`32030a2cd758efcce065662e94135f460c1c8ccfa7ac04f62fe371e29ffb95df`.

All open, lock, named-file check, read and release calls derive their entry
offsets from the current reader contract. They use the same embedded file
image and the same trailing writable statx cache. The build checks exact
embedded bytes and the RX/RW relative address after linking. It never
assumes the superseded reader file-image offset of 8192.

The directory creation helper instruction bodies are extracted verbatim
from the qualified lock adapter. Only its old object-layout padding
directives are removed. The lock source hash is checked before extraction.

The pure HIA streaming validator's continuation stays private to its reader.
No caller-supplied continuation state is accepted by the public append ABI.

## Public ABI and diagnostics

The ABI takes a borrowed raw Unix path, borrowed proposed UTF-8 line and a
64-byte result structure. All spans denote live, disjoint caller-owned
allocations for their full declared lengths. The line domain matches Rust
`&str`; raw path bytes need not be UTF-8. The line extent has no artificial
early 64 MiB or NativeModule fixture bound. Keep the product loaded during
a call.

The returned u64 is zero on success. Its high 32 bits identify an error
category; low 32 bits retain the category's reason.

| Category | Meaning |
| --- | --- |
| 1 | std::io OS errno; `0x10000` denotes WriteZero |
| 2 | Original rustix errno |
| 3 | Original semantic refusal |
| 4 | Initial ABI or private composition invariant refusal |
| 5 | Native allocation boundary |
| 6 | Reader Utf8Error with byte-span detail |
| 9 | JSON error reason 1 through 23 |

Semantic reasons 1 through 7 retain the file owner's meanings. Append
uses 8 for the byte cap, 9 for an incomplete history record, 10 for the
record cap, 11 for CR/LF in the proposed line, and 12 for checked length
overflow. JSON reason identifiers follow the Value validator's documented
mapping. JSON phase 1 identifies the proposed line; phase 2 identifies
history decoding. Categories 1 Syntax and 3 Eof, exact byte-based line and
column, and the reason are retained. Human-readable anyhow context and
serde_json Display strings are outside this numeric ABI.

The output starts with `WJAPP01\0` and is initialized after initial ABI
admission. A refusal before that admission leaves it unchanged. JSON and
UTF-8 detail fields are otherwise zero. The header and
[abi.json](abi.json) specify the field order.

The ordinary executable takes repeated requests with a 32-byte little-endian
header `[command=1, path_length, line_length, reserved=0]`, then the path and
line bytes. Each complete call returns 80 bytes:
`[WJAPN01\0, status, result's eight u64 words]`.
Clean EOF exits zero. An incomplete or unsupported request exits 64.
A transport length/allocation refusal exits 71. The transport performs no
JSON business parsing.

## Build and qualify

Run project-preflight before edits or builds. Set the pinned HIA toolchain
and native compiler environment as required by the repository, and put
Rust/Cargo 1.95.0 on PATH. From the repository root:

```sh
bash scripts/project-preflight.sh
python3 -m hia.platform.worker_journal_append.build --output /absolute/new/append-build
TRNM_JOURNAL_APPEND_EVIDENCE=/absolute/new/append-qualification \
  python3 -m unittest hia.tests.test_worker_journal_append -v
python3 -m hia.platform.worker_journal_append.verification \
  --evidence /absolute/existing/append-qualification --current
```

The output directory must be new. Failures remain in their own output
directories. The five test methods share one fresh native build and one
fresh exact-original build. They execute:

- 60 original/native transaction pairs, including real 64 MiB histories,
  proposed lines above 64 MiB, finite-number errors in duplicate members,
  Unicode/CRLF history, record-cap error ordering, owned filesystem
  object types and actual advisory-lock deadline/release behavior.
- 38 ordinary protocol pairs and one persistent six-request process pair.
- Four compiled C11/C++17 consumer processes, at O0 and O2, making 20 actual
  direct ABI calls against the trusted native product and live owned buffers.
- A non-executing readback of captured source, actual inputs, outputs,
  linked products, original declarations, dependency metadata and actual
  retained filesystem effects.

The original reference compiles the complete unchanged parent, open, lock,
named-file check, read_locked, generic decode and append bodies. It uses the
retained worker Cargo lock and feature graph, including default serde_json
1.0.149 without arbitrary_precision or float_roundtrip. It never imports
a substitute append implementation.

Each actual child has a 60-second timeout. Large inputs are sent in full to
the actual ordinary executable and public ABI, without changing the shared
NativeModule allocation limit. Retained raw requests are losslessly
compressed; actual stdout/stderr, before/after metadata/content hashes,
source bytes and build products remain available.

Readback does not execute or dynamically load an arbitrary image. The four
public consumer executions use only the products freshly built in the
same qualification. They do not replay any earlier paused loader
experiment. Historical loader and independent-consumer holds in the
earlier journal-owner handoff keep their original status and reason.

## Qualification boundaries

A successful ordinary run qualifies this callable append owner for the
declared domain and observed original/native operations. Source hashes and
layout checks do not prove instruction semantics by themselves. Native
allocation behavior, Rust panic/unwind equivalence, arbitrary invalid
pointer access, every possible kernel fault/race and diagnostic string
rendering remain separate boundaries. The suite does not claim production
activation, a complete native worker or closure of the full-chain rewrite.
Generic replace and typed record serialization are separate integration
edges.
