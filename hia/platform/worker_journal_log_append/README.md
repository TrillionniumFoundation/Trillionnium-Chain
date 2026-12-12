# Complete native Worker event and progress append

This private GNU/Linux x86-64 component implements the complete active
`main.rs::append_event` and `main.rs::append_progress` operations. Each receives
an already constructed record, serializes every field, then performs the complete
ordinary journal append transaction. The original functions and declarations
come from the unchanged 70,819-byte Worker `main.rs`, SHA256
`479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`.

The two entries in [worker_journal_log_append.h](worker_journal_log_append.h)
accept borrowed raw Unix path bytes and the existing complete
[WJLOGR01 record DTO](../worker_journal_log_encode/abi.md). The event entry
accepts WorkerEvent kind 1, and the progress entry accepts ProgressRecord kind 2.
The private API rejects SubmissionRecord kind 3. The original submission call
uses a different private append operation. Clock acquisition and the
clock-dependent Ack call are also outside this component.

## Actual composition and order

1. Validate the initial public ABI and require the selected record kind.
2. Allocate a checked conservative virtual output extent of six times the
   complete input size plus 1,024 bytes. Each string input byte needs at most
   six JSON bytes, and the fixed keys, punctuation, headers and scalar fields
   fit within the additional space. This allocation has no journal-sized cap.
3. Invoke the unchanged genuine HIA log encoder once. It admits the complete
   record, measures every byte, then emits the complete compact JSON. Its own
   output header supplies the actual serialized length; unused allocation
   capacity is never passed to append. Full u128 timestamps, u64 task IDs,
   signed i32 return codes, declaration order, UTF-8 and Serde escaping remain
   owned by the original genuine HIA serializer.
4. Invoke the unchanged ordinary native append owner with the complete JSON,
   excluding the encoder header. Its Value admission, parent creation, regular
   file checks, advisory lock, complete bounded history read and decoding,
   capacity admission, append, fsync, named-file recheck and parent fsync all
   retain their existing order.
5. Forward the complete append status and its 64-byte diagnostic unchanged,
   then release the temporary JSON allocation before returning.

The serializer and adapter impose no journal-sized early limit. The real journal
limits remain 64 MiB and 100,000 records in the existing append operation. A
serialized JSON record of 64 MiB minus one byte can fill an empty journal exactly
after its LF. A valid larger serialized record still creates the original parent
and empty file before a late byte-cap refusal. Invalid existing history, or the
record limit, can win before that late byte-cap check. Native allocation limits
are reported separately.

## Honest implementation boundary

The [adapter](adapter_linux_x64.S) is reviewed x86-64 ISA implementing private
allocation, calls, diagnostics and lifetime. Its [HIA constructor](emitter.hepta)
emits exactly the independently assembled object; that fact does not turn the
adapter's syscall semantics into genuine HIA business logic. JSON serialization
and the existing append Value admission execute separately compiled genuine HIA.
The linked runtime does not invoke Rust, Python, a hosted JSON parser, or a
business proxy.

[build.py](build.py) freshly builds both existing owners. The ordinary append
object remains the fixed 62,632-byte product with SHA256
`b6d60c3d6e13d9e2a65a5a5d28a7bd44369b08fad0e44e8481544996568ed540`.
The log serializer is the fixed 83,632-byte Selfhost object with SHA256
`3ea22b406b305cab620f492ecb02169519e2a68e07041a4a5a68070a9993e093`.
Its sole symbol is renamed with the existing scoped ELF checker. The build
verifies genuine HIA instruction bytes after linking, unchanged embedded reader
bytes and layout, exact exports, separate executable/writable mappings, the
non-executable stack, source closure, native tools and actual linker inputs.
The ordinary append primitive source and pin remain unchanged. The serializer's
shared HIA literal-run implementation and its exact composed-source, Core, wire
and object pins are rebound together in the encoder builder. This composition
continues to invoke that serializer once before entering the existing append
owner. Its checked `6 * input_bytes + 1024` allocation, complete JSON bytes,
late journal limits and filesystem side-effect order are unchanged. The full
original append qualification remains required after this dependency change.

## Private ABI and observations

The 96-byte result begins with `WJLAP01\0`, followed by phase, serialized JSON
length, encoder status, and the existing eight-word append diagnostic. Phase 1
means serialization or private admission; phase 2 means the append operation was
entered. Serialization refusal leaves the append diagnostic zero. Initial ABI
refusal leaves the caller's result unchanged. The header documents the numeric
categories and complete layout.

[observe.c](observe.c) is an ordinary qualification transport that only reads
live byte buffers, invokes one of the two private entries and returns the result.
It checks input preservation and result canaries on every call. It contains no
record decoder or JSON/filesystem policy. Its binary request has four u64 words:
`[kind, path_bytes, record_bytes, reserved=0]`, followed by the complete raw path
and record. A response contains `WJLPN01\0`, status, and the 96-byte result.
Each request is processed in full without a fixture-sized foreign-buffer cap.

The independent Rust observer compiles the complete unchanged original
WorkerEvent/ProgressRecord declarations, `append_event`, `append_progress`,
`append_json_line`, and the complete ordinary journal helper bodies. Its private
transport constructs the original types and invokes those functions. An
additional observation-only serialization after the operation exposes its exact
JSON length. The actual operation bodies are not replaced. Rust 1.95.0 and the
unchanged locked Serde graph are required by the existing original builder.

## Qualification

After the repository preflight, select the pinned HIA toolchain/compiler and
put the actual Rust/Cargo 1.95.0 binaries on PATH. Run:

```sh
bash scripts/project-preflight.sh
TRNM_JOURNAL_LOG_APPEND_EVIDENCE=/absolute/new/log-append-qualification \
  python3 -B -m unittest hia.tests.test_worker_journal_log_append -v
```

The output must be new. The six test methods share fresh native and original
builds. The qualification executes:

- 114 complete valid records plus two interleaved private refusals in one
  persistent process pair, covering numeric extremes, signed return codes,
  every string field, escapes, Unicode, physical arena permutations and seeded
  varied records. Later successful calls verify recovery after refusal.
- 42 complete private-admission refusals before any filesystem effect, including
  truncated frames, invalid UTF-8, wrong API kind and rejected SubmissionRecord.
- 35 complete original/native filesystem transaction pairs, including raw Unix
  paths, parent creation, malformed history, Unicode/CRLF handling, owned file
  object types, permission modes, and actual advisory-lock deadline/release.
- 17 real capacity and precedence pairs, including both record types at
  64 MiB minus one, 64 MiB and 64 MiB plus one serialized bytes; escaping-induced
  expansion; complete 64 MiB history; and 99,999, 100,000 and 100,001 records.
- Four separately compiled ordinary C11/C++17 clients at O0/O2, making 28
  actual public calls with live owned inputs and result canaries.
- Non-executing readback of complete captured source, request and response
  streams, and full before/after filesystem contents and metadata.

Every subprocess keeps its 60-second deadline. Original and native complete
response bytes are compared directly. Every regular file before and after each
operation is retained losslessly as XZ and compared byte for byte, together with
mode, ownership, link count and symlink target. Large owned live fixture copies
are removed only after complete capture; the full contents remain recoverable.
All raw process output, errors and failed attempts are retained. Original human
diagnostic strings are captured but are outside the numeric private ABI.

Native allocation strategy, Rust panic/unwind equivalence, arbitrary invalid
pointer access, every possible kernel fault/race, wall-clock metadata equality,
and production concurrency activation remain separate boundaries. This component
does not activate a complete native Worker, retire Rust, close the historical
loader hold, or certify the full-chain rewrite.
