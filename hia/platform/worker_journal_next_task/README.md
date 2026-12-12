# Native Worker task identity transaction

This owner implements the complete original `worker_journal::next_task_id`
function on GNU/Linux x86-64. It admits a raw Unix path, holds the original
snapshot-sidecar lock through the transaction, reads and parses the original
state, advances the identity through the existing HIA task-state owner and
publishes its exact pretty JSON plus LF through the complete HIA atomic writer.
The product contains no Rust/Python journal business implementation.

The file admission, actual locks, metadata checks, persistent entropy backend,
atomic rename and synchronization remain real operations. Parent directories
and sidecar files can be created before a later state refusal, as in Rust.
An invalid existing state never becomes the missing-state default. Only an
`ENOENT` error from the complete readonly `open_regular` call selects1000.
The state File is closed at the end of its match arm, before the increment and
atomic write; the sidecar guard stays alive until the write has finished.

## Exact state parsing

The original `WorkerState` declaration is deserialized directly. Objects and
the original one-element sequence representation are accepted. Duplicate known
fields are refused. Unknown values use `serde_json`1.0.149 `IgnoredAny`, whose
iterative grammar differs from a JSON `Value`: ignored strings do not validate
UTF8 or surrogate pairing, ignored numbers do not convert to finite binary64,
and ignored containers do not acquire the ordinary128-level recursion limit.
Top-level keys and typed strings remain strict. A strict string validates its
decoded UTF8 at the closing quote, preserving earlier escape/error precedence.

The default-feature number parser retains unsigned accumulation, signed
integer underflow, negative zero, long-mantissa truncation, decimal/exponent
overflow and the same binary64 powers of ten through the existing HIA
numeric helpers. Typed JSON errors
preserve category, source reason, byte-based line/column and unexpected numeric
bits. The C header documents this structured diagnostic ABI; it does not claim
byte-for-byte human error rendering or Rust panic/unwind equivalence.

The complete file helper still checks metadata length<=4096, reads at most4097
bytes from the newly opened descriptor without an added seek, then checks
actual length<=4096 before the named-inode check and deserialization. It does
not impose journal terminal-LF, whole-buffer UTF8 or record-count rules. The
separate borrowed-span parser has no fixture-derived input or depth cap.

## One actual metadata cache

The unmodified8192-byte lock-image head precedes the writer's unmodified8192-byte
file RX image and4096-byte writable state page. Their concatenation is the
complete qualified20480-byte lock image. Both lock and writer therefore use
one actual file image and statx cache. The linker layout and runtime mappings
are checked independently; no duplicate cache is substituted by a receipt.

JSON parsing now executes directly in
`hia/src/worker_agent/journal_state_parse.hepta`. The HIA source owns the
WorkerState visitor, iterative IgnoredAny stack, strict/ignored strings, UTF-8,
typed number conversion and error positions. The former 27,984-byte assembly
parser is replaced by a 1,727-byte span-admission/call/result ABI bridge.
The obsolete assembly power table is removed. The complete HIA parser object
is 206,736 bytes, with 206,155 instruction bytes and no imports or relocations.

The transaction/ABI bridge, complete writer, existing task advance and genuine
state parser are four separately produced objects from the pinned actual HIA
compiler. The transaction syscalls and span bridge remain a reviewed ISA
boundary; no JSON grammar is emitted as assembly literals. Only the unused
writer process entry and the two private HIA entry symbols are renamed on
private object copies; instruction, constant and relocation bytes remain
unchanged. Both final artifact forms bind the complete genuine parser text
byte-for-byte. Its 512-byte private context is call-local; caller scratch is
at least the input length and stores the iterative ignored-container frames. Final
linking admits the writer's existing explicit libc/system-loader primitives,
with eager binding, GNU RELRO and separate executable/writable pages.

## Scope and qualification

`worker_journal_next_task.h` defines the synchronous callable interface. Normal
request framing is four little-endian u64 values: command1 for next_task_id or
command2 for the diagnostic parser, span length,0,0, followed by the raw span.
Each64-byte reply contains `WJNORM01`, status and the first six result words.
The four auxiliary token-diagnostic words are callable-only observations.
Clean EOF exits0; malformed/input failures exit64; allocation/output failures
exit71. Standard-FD admission, SIGPIPE, buffering and last-LF output behavior
come from the unchanged qualified file image.

Native fixed buffers and private mappings are an explicit allocation strategy;
exact Rust allocator growth, read-buffer syscall partitioning, panic/unwind,
human diagnostic rendering and concurrent image destruction remain outside
this ABI's parity claim. Foreign callers must keep borrowed allocations and
the loaded image live. No illegal-memory-write fault probe is part of this
qualification. Whole-Worker retirement, whole-journal migration, production
activation and hosted-CI success remain independent gates.

The frozen writer dependency's independent dynamic-loader evidence gate remains
open. This composition does not complete that gate, the lock's global
integration, or whole-Worker retirement. Its ordinary HIA construction and
transaction observations are reported separately. No paused dynamic-ELF
mutation experiment is reused or retried here.

The separate C11/C++17 consumer task was stopped by automatic review before its
completion. Its evidence is NOT_EXECUTED and is not replaced by the ordinary
transaction observer. Complete independent qualification is therefore not
claimed by this work; completed ordinary observations retain their own scope.

## Reproducible ordinary observations

Run `python3 -B -m hia.platform.worker_journal_next_task.qualify --output FRESH`
from the source checkout with the existing fixed toolchain/compiler variables.
The ordinary roster contains29,546 parser inputs (1,164 retained raw cases and
28,382 deterministic boundary cases),1,211 complete file transactions per
backend, and43 ordinary process protocols per backend. The original functions
are extracted byte-for-byte and built using the unchanged Cargo.lock projection.
Every parser input is interpreted by the actual original derive; a host JSON
Value model does not decide acceptance.

Private permission, path, lock and concurrency cases include an actual mode0300
parent directory: rename can make the next state visible before opening the
parent directory fails with EACCES. A subsequent ordinary call after restoring
permissions advances from that visible state. This does not claim a successful
parent-directory synchronization or power-loss durability for the failed call.
Existing state errors may still leave the original persistent snapshot sidecar.

The retained-readback command is
`python3 -B -m hia.platform.worker_journal_next_task.qualify --validate EXISTING`.
Its successful ordinary status is deliberately
`ORDINARY_OBSERVATIONS_PASS_INDEPENDENT_GATES_OPEN`. Paused consumer and loader
evidence, complete independent qualification, whole-Worker retirement, and
production activation remain false/open regardless of those ordinary results.

The repository test entrypoint runs that same ordinary gate and keeps its
successful status distinct from complete independent qualification:

    HIA_WORKER_JOURNAL_NEXT_TASK_EVIDENCE=/private/fresh-evidence \
      python3 -B -m unittest hia.tests.test_worker_journal_next_task

The gate captures this test source alongside the implementation and observer
sources. Historical review holds remain exactly as recorded above; neither
this entrypoint nor a fresh ordinary pass executes those paused experiments.

The same test entrypoint also compares six independent borrowed-span boundary
inputs with the fresh original Rust library: ignored arrays at depth 10,000,
ignored objects at depth 3,000, four inputs larger than 1 MiB, ignored invalid
UTF-8, unbounded ignored exponents, and strict escape-error precedence. These
exercise the parser's original span contract without changing the separate
4096-byte state-file rule. Eight offline source/receipt controls require the
genuine-parser evidence reader to refuse unbound records; altered evidence
is never executed. Baseline sources and evidence must remain unchanged.
