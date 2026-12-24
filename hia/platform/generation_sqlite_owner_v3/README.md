# Generation SQLite owner v3 — held write transaction and complete readbacks

This scoped native owner retains one actual SQLite `BEGIN IMMEDIATE` transaction
from the first journal read through HIA replay, proposal acceptance, insertion,
metadata compare-and-set and a complete readback. It commits only after that
readback matches the exact native expected transcript. A second, ordinary read
transaction then verifies the committed prefix and replays the entire observed
journal, including any legal concurrent suffix, before closing and publishing.

The original stored namespace, table schemas, Borsh Events and SHA-256 domains are
unchanged. The separate `GPO3` invocation envelope identifies this new control
protocol. The frozen v2 two-transaction owner is unchanged.

## Original boundary and scope

The reference is the pinned original
[`NativeGenerationStoreV2::update`](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
Its relevant order is:

1. `BEGIN IMMEDIATE`, complete `load`, and `State::apply` of an append proposal.
2. Insert the exact event, compare-and-set the metadata head, and complete `load`
   with the expected head and complete State under that same transaction.
3. Commit, start a read transaction, complete `load` with that committed expected
   prefix, and commit the read transaction before returning.

The original `load` checks its expected State at the requested sequence; it does
not require that sequence to remain the latest head. Accordingly this owner
accepts a valid later suffix after write COMMIT, but must replay every suffix
Event. A matching stored head alone is never sufficient for either readback.

This implements the raw Event append portion of that boundary. It does not
implement the public `make` closure, `Update::Replay` idempotent operation results,
external owner observation or claim, recovery-floor authorization, or live Node
integration. It does not retire the original Rust owner. The original public
cold owner remains an independent validation oracle.

Connection setup is also a separate remaining boundary: the held leaf uses
read/write and no-follow open, native path checks and `trusted_schema=OFF`, but
this version does not explicitly migrate the original open routine's five-second
busy timeout, `synchronous=FULL`, or `journal_mode=WAL` assignment. The exact pinned
SQLite provider and its build qualification remain mandatory. Successful tests
here establish the stated transaction and readback behavior, not all connection
configuration, power-loss durability or a complete persistent Node.

## External ABI

The sole exported symbol is:

```c
uint64_t trnm_generation_sqlite_owner_v3(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
```

| Input offset | Width | Meaning |
| --- | ---: | --- |
| 0 | 4 | `GPO3` |
| 4 | 32 | Expected original journal identity |
| 36 | 100 | Exact original Borsh configuration |
| 136 | 4 | Raw Event length, little-endian |
| 140 | 4 | NUL-free database path length, little-endian |
| 144 | Event length | Exact original raw Event |
| following Event | Path length | Owned database path |

Event length is 1–16,384, path length is 1–512, and the exact total cannot exceed
17,040 bytes. Configuration retains the original record limit 1–4,096. No
sequence, root, decoded selector, projected State, handle or acceptance decision
is supplied by this external ABI.

Success writes exactly 40 bytes: this invocation's new sequence as little-endian
u64 followed by its original SHA-256 journal root. A legal later concurrent suffix
does not replace that result. Every nonzero result preserves the complete caller
output; successful calls also preserve its suffix. The external input is read
only and disjoint from the published output.

| Status | Meaning |
| ---: | --- |
| 0 | Both native readback checks completed, the physical connection closed, and the result was published |
| 100 | Framing, identity/configuration, physical precommit, or held transaction refusal |
| 101 | Original native replay or canonical append refusal |
| 102 | Bounded snapshot, proposed transcript or map capacity refusal |
| 104 | Allocation failure before committing |
| 105 | Full transaction-local readback differs from the native expected transcript |
| 106 | Write COMMIT or a subsequent step did not establish a publishable result; inspect actual cold recovery |
| 107 | Mechanical ABI, routing or extent inconsistency before the commit stage |

COMMIT uncertainty is not reported as a rollback. Actual tests distinguish a
failed COMMIT that rolled back during cleanup from a successful COMMIT followed
by termination or a rejected readback. Both preserve nonpublication; cold state
establishes what actually persisted.

## Private native protocol

`owner.hepta` owns a 65,536-byte coordinator state and exactly 1 MiB of workspace.
The original 1,328-byte hash workspace remains at its beginning. The expected raw
snapshot is retained at workspace offset 4,096; it is constructed only from the
actual first snapshot plus the same admitted proposal and canonical native hash.
This adds no host-supplied digest or projected acceptance boundary.

The mechanical carrier has separate private snapshot and append continuations,
never exposes them, and preserves one actual provider instance throughout:

| Coordinator phase/action | Native action | Required terminal |
| ---: | --- | --- |
| 1 | Held snapshot opens, executes `BEGIN IMMEDIATE`, validates the complete physical journal, and finalizes its SELECT | Snapshot 24 / opcode 0; same database handle retained, statement cleared |
| 2 | HIA folds every raw row and the proposal, derives the append, then executes INSERT and metadata CAS on that retained handle | Append 35 / opcode 0 after both changed-row counts equal 1 |
| 3 | Same-handle full scan inside the still-held write transaction | Snapshot 24; all raw header/rows exactly equal native expected transcript |
| 4 | Prepare and execute actual write COMMIT, then finalize its statement | Append 36 / opcode 0; handle retained for postcommit read |
| 5 | Start ordinary read transaction, scan and validate all raw rows, read COMMIT and close; then verify the entire committed prefix and native replay of every observed Event | Snapshot 23 / close opcode 3; database/statement handles cleared |
| 6 | Publish this invocation's native head | Exactly 40 bytes |

The two raw continuation loans are exactly 1 MiB for snapshot and 65,536 bytes
for append. The actual leaf return is transported in its reserved slot 248; no
8-byte prefix is added. The carrier reads all 64 return bits and refuses any
nonzero Direct byte-wrapper ABI status. It never truncates that status to u32.

The held snapshot leaf is
[`generation_sqlite_held_snapshot_v3`](../generation_sqlite_held_snapshot_v3/README.md).
The coordinator forms its private 188-byte `GHS3RPT!` commands from retained
actual identity/configuration and the canonical new head. Mode 0 rescans the
held write transaction. Mode 1 begins the later read transaction; its leaf-level
success is deliberately insufficient to establish committed-prefix acceptance.
The coordinator performs the complete prefix comparison and semantic replay.

`append.hepta` borrows the existing canonical proof, SQL request constructors and
actual-response decoder. Its private initial frame is the original 220-byte
append header, exact Event, then the actual retained database handle. It performs
no new open or BEGIN. It stops after CAS changes at phase 35. Only the native
coordinator's exact `GHC3COM!` command for that handle permits the existing COMMIT
request/step/finalize sequence; it stops at phase 36 without closing the handle.

The carrier performs private allocation, exact byte transport, provider calls,
upper-ABI checks and release. It does not parse Events or SQLite columns, compute
business state, generate SQL, compare roots, decide acceptance, or receive an
acceptance callback.

## Complete state and capacity

Replay uses the unchanged native v2 map/replay helpers. They reconstruct every
retained record, task association and operation key from actual raw rows. The
648-byte record index includes the exact statement, whole obligation, settlement
operation and replay flags; the complete payload remains in the exact journal.
Operation keys from both Intent and Settlement remain fenced after later terminal
events. No record or operation is silently dropped.

The original configuration and 12-events-per-record limits still apply. The
existing 4,096-operation projection limit remains explicit. A snapshot has at
most 1,044,480 published bytes; the initial snapshot **and the full proposed next
transcript** must fit that unchanged limit before any insertion. A later readback
that exceeds it cannot publish and is classified as postcommit uncertainty.
Neither compiler limits nor foreign-buffer capacities were increased.

The native precommit comparison includes original identity/configuration, new
head and every original plus proposed row's sequence, length, raw bytes and root.
Deterministic original replay has already accepted exactly those bytes. Postcommit
comparison retains all prefix row bytes while allowing a larger valid metadata
head; a fresh empty-map fold then checks every row through that actual later head.

## Build provenance and verification

`build.py` verifies the exact original dispatcher and canonical append bindings
from v2, and the exact held snapshot binding. Each included component independently
passes the stock Core verifier. Three stock HIA objects and the actual pinned
SQLite provider are linked privately into one ELF. Only the owner symbol is
exported. Instruction bytes survive private symbol binding unchanged.

The unchanged canonical provider reader verifies the provider's own artifact.
The retained strict private-link reader also verifies final provider/witness
machine bodies and every actual direct SQLite call target against the captured
pinned `sqlite.o`. It rejects mismatched instructions and retargeted calls before
loading. Source, tool and artifact bytes are fenced before and after the link.

Tests use real SQLite, both stock native backends, exact original `State::apply`,
an unchanged original SQLite `load` compiled from SHA-bound source ranges, and
the actual original public cold owner. The observer artifact only records actual
provider responses, pauses at selected physical boundaries, or kills its process;
it never changes a request or reply. The plain artifact contains no observer or
observer environment inputs. Test-only interleaving writers operate on private
disposable fixtures.

```bash
python3 -B -m unittest \
  hia.tests.test_settlement_generation_sqlite_owner_v3.GenerationSqliteOwnerV3Tests -v
```

The suite covers all eight Events and complete original histories, retained
multi-record/operation maps, actual capacity refusal, same-head old-row write
attempts blocked at both held boundaries, legal postcommit suffix acceptance,
rehashed illegal suffix rejection, old-prefix corruption, actual failed COMMIT,
SIGKILL before and after durable commit, cold retry, and private-link substitution
refusal. Qualification results must be bound to the exact source and artifact
that produced them; this document alone is not execution evidence.
