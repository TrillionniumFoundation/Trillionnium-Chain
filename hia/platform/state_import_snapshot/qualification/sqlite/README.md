# Actual late SQLite return and cleanup qualification

The canonical Snapshot qualifier now requires six real cases: unchanged original
Rust and native HIA, each with a passive complete-row run, a COMMIT interruption,
and a COMMIT authorization rejection. A missing or failed case makes the scoped
Snapshot qualification fail. The strict late-SQLite requirement remains unchanged
and incomplete.

## What actually runs

The fixture observes real SQLite open, prepare, step, finalize and close calls.
It forwards the original parameters and output slots, preserves each real
integer return and errno, and keeps the complete raw SQL/event stream. The three
production provider objects and three Snapshot objects remain byte-identical.
Qualification images are separately linked around these objects and are
explicitly identified as observed images.

The original reference is rebuilt with its pinned Rust toolchain, locked Cargo
dependencies and unchanged Rust bodies. The observed original link reuses that
actual adapter compiler invocation and the same compiled dependencies. Only the
output path and explicit wrapper link arguments differ. The unobserved original
binary seeds the database, exports all six rows including the full 16 MiB value,
and repeats a cold export after every case.

The fixtures use SQLite's documented APIs on the owned live connection:

| Mode | Real action | Required actual return |
| --- | --- | --- |
| Passive | Observe without registering either fixture | COMMIT step 101, finalize 0, close 0 |
| COMMIT interruption | Register a progress callback immediately before COMMIT step; its first invocation returns nonzero; disable it after the real step | COMMIT step 9 and subsequent finalize 9 |
| COMMIT authorization rejection | Register an authorizer for the actual transaction COMMIT request; return SQLITE_DENY; disable after real prepare | COMMIT prepare 23 |

Neither callback calls back into or modifies its SQLite connection. Each wrapper
restores the original errno after logging and after removing the fixture.
The observer never dereferences a finalized statement or successfully closed
connection. It tracks only successful opens in these selected late cases; its
footer is not evidence for failed-open handles.

The native observer binds each post-seal provider call to an exact byte offset in
the real SQLite trace. It verifies the actual private seal/info replies, all six
checked rows, the complete hidden heap, the SQL continuation prefix, withheld
public metadata, later query refusal, actual row-heap erasure, and the provider's
real released-resource count. The rejected cases retain exactly the same hidden
candidate bytes as the passive run.

## SQLite return paths and original Rust destruction

[the reviewed close return contract](../../../../tests/snapshot_sqlite_close_return_contract.json) pins the full compiled
SQLite 3.54.1 amalgamation, source ID, actual dependency package/features,
rusqlite 0.41.1 sources, original Snapshot method, and provider ABI. The producer
captures complete reviewed function sections into close-source-proof.json and
rechecks their source identities after execution. The raw actual build receipts
bind these sections to the compiled provider and original Rust artifacts.

The reviewed sqlite3Close function has four return paths:

| Condition | sqlite3_close | sqlite3_close_v2 |
| --- | --- | --- |
| Null argument | OK | OK |
| Non-null live address with an inadmissible connection state | MISUSE | MISUSE |
| Outstanding statement or backup | BUSY, connection remains open | Continue into zombie destruction |
| Other admitted inputs | OK | OK |

The function invokes rollback and destruction after the preceding checks. Its
return path does not propagate lower VFS close return codes. The selected cases
use only valid, exclusively owned connections and record zero actual live
statements at close. No invalid handle, extra unfinished statement, backup,
incremental blob, virtual table or extension is introduced.

The real normal native path calls sqlite3_close; the error reset path calls
sqlite3_close_v2. The original Rust path calls sqlite3_close through owned
InnerConnection destruction. These distinct APIs and their transaction states
remain visible in the evidence.

The original Snapshot method computes and validates every row, then calls
transaction.commit() before returning its result. Its transaction uses the
default rollback-on-drop behavior. In the two failed original cases the trace
must show a real successful ROLLBACK before connection close. Rust statement
destructors finalize their statements; connection destruction flushes cached
statements before the owned inner connection closes. Destructor results are
ignored by Rust Drop; the explicit Connection::close API would expose its
result, but the unchanged Snapshot method uses scope destruction.

These premises explain the observed successful cleanup. They do not turn
CLOSE=0 into an observed CLOSE failure. An independent CLOSE failure and an
independent failure of post-scan SELECT finalization remain unobserved. The
original strict requirement is neither replaced nor weakened.

## Complete observed prefixes and remaining scope

The reader checks framing, call/return pairing, external statement/connection
ownership, actual transaction states, the error chain, cleanup ordering, and the
closed-handle footer. SQLite may make nested calls while preparing its schema
and may hold internal PRAGMA cursors during a step. Those real observations stay
in the raw evidence; an external ABI trace is not described as a complete graph
of SQLite's inlined/internal function calls. All selected late close operations
must still have zero real live statements.

Marked copies of the real interruption trace are used only as negative reader
inputs: removing FINALIZE, changing the step return, or claiming a CLOSE error
must be rejected. They are never accepted as execution evidence and do not close
the separate strict source-integrity control.

Build success and these partial late-boundary cases do not authorize full
Snapshot qualification, full Node activation, or Rust retirement. The unchanged
full RowStream gate continues to run independently.

## Retained first failures

The first canonical run completed all six real cases and the source-bound close
proof, then correctly failed its source-capture regression: the initially named
close-return-contract.json was absent from the existing global JSON capture.
The contract now lives with the C test fixture under hia/tests, is explicitly
captured by the observed build and canonical final fence, and is checked by the
existing test-fixture source roster. No source-capture rule was relaxed.


The initial source placement was rejected by the production source inventory;
the C fixture now lives under the existing test-source capture, with an explicit
qualification capture and final fence. The original stack-protection dependency
check rejected __stack_chk_fail; that exact compiler-emitted dependency was
admitted while preserving the compiler's stack protection.

An attempted hard-heap-limit fixture did not cause a prepare failure in either
lane. Its successful output and failed probe are retained and are not counted as
failure evidence. The authorizer fixture uses the distinct version-2 event ABI.

The first stricter trace reader incorrectly assumed an external wrapper sees
all internal SQLite allocations and every call is flat. Real nested schema
calls and temporary internal PRAGMA cursors disproved those assumptions. Its
failures are retained. The corrected reader keeps nested records, separately
tracks external owners, and requires the actual zero-cursor close observations.

Primary API descriptions:
[progress handler](https://www.sqlite.org/c3ref/progress_handler.html),
[authorizer](https://www.sqlite.org/c3ref/set_authorizer.html),
[finalize](https://www.sqlite.org/c3ref/finalize.html),
[close](https://www.sqlite.org/c3ref/close.html).
