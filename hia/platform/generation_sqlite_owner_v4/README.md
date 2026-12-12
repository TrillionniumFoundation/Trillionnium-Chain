# Generation SQLite owner v4 — original existing-connection policy

This profile adds native connection configuration to the frozen v3 held owner.
On the same actual SQLite handle, HIA sets the original five-second busy timeout,
sets and verifies `synchronous=FULL`, checks the original existing database schema,
and sets and verifies `journal_mode=WAL`. It then executes the unchanged v3
held-write transaction, complete transaction-local readback, actual COMMIT and
complete postcommit prefix/suffix replay.

The profile opens an **existing** original journal. It does not initialize an
empty or missing database, migrate the public operation `make`/Replay closures,
authorize recovery, retire Rust, or complete the persistent Node. Its record,
operation, raw-snapshot and compiler limits are unchanged.

## Exact relationship to the original open path

The reference is the pinned, unchanged
[`NativeGenerationStoreV2::open`](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
The original order is path inspection and parent creation, SQLite open,
`busy_timeout(5 seconds)`, `trusted_schema=OFF`, `synchronous=FULL`, application ID
and version checks, optional empty-database initialization, exact schema check,
WAL assignment, journal identity acquisition and full snapshot.

The new profile implements the existing-journal branch through the same native
path/open provider and the following sequence:

| Order | Native operation and required actual result |
| ---: | --- |
| 1 | Open the inspected existing path with read/write and no-follow flags; retain the actual provider-owned handle |
| 2 | Provider opcode 4 calls `sqlite3_busy_timeout(handle, 5000)`; require the exact successful scalar reply |
| 3 | Retained original native `PRAGMA trusted_schema=OFF` sequence |
| 4 | `PRAGMA synchronous=FULL`; require DONE and successful finalization |
| 5 | Read `synchronous` as INTEGER 2, `busy_timeout` as INTEGER 5000, and `trusted_schema` as INTEGER 0 |
| 6 | Validate original application ID, user version, both exact CREATE TABLE definitions, and exactly two non-internal schema objects; require INTEGER 1 |
| 7 | Execute `PRAGMA journal_mode=WAL`; require one TEXT row containing exactly `wal`, then DONE and successful finalization |
| 8 | Read `synchronous` again as INTEGER 2 after the mode change |
| 9 | Resume the frozen native `BEGIN IMMEDIATE` snapshot and the complete v3 owner |

Policy queries are fixed HIA literals. The schema predicate is independently
bound to the exact original Rust constants. The public caller supplies no SQL,
policy values, modes, timeout or acceptance callback. Every policy prepare must
consume the entire exact SQL string and return a nonzero statement handle. A
wrong type, wrong value, failed SQLite status, unexpected additional row or failed
finalization prevents entry into the owner write transaction.

The original empty-database branch remains separate. It opens with CREATE,
checks for a foreign nonempty schema under an immediate transaction, creates the
two exact tables, inserts the configuration and `randomblob(32)` journal identity,
sets application ID/version, validates the empty journal, and commits before WAL.
This profile uses no CREATE flag and performs none of those initialization writes.
Tests explicitly distinguish the original successful initialization from the
native profile's refusal of the same empty or missing fixture.

A successful WAL configuration can persist even when a later event is refused.
That connection effect also precedes operation admission in the original open
path. Nonpublication does not assert that the file's journal-mode bytes were
unchanged; tests separately check the retained journal metadata and raw Events.

## ABI and reused business code

The sole export is:

```c
uint64_t trnm_generation_sqlite_owner_v4(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
```

It intentionally retains the exact `GPO3` raw invocation envelope and result
layout documented by the
[frozen v3 owner](../generation_sqlite_owner_v3/README.md). The native coordinator
and append object are built directly from the frozen v3 sources. No replay body,
map implementation, canonical hash, transaction/readback rule or capacity is
copied or changed by this profile.

The snapshot wrapper has the same 1 MiB state, 1,328-byte scratch requirement,
held phase 24, retained database at offset 32, and 188-byte `GHS3RPT!` repeat
commands as the [held v3 leaf](../generation_sqlite_held_snapshot_v3/README.md).
Its additional private words are at offsets 3072, 3080 and 3088, outside the SQL
request region, expected-header region and raw snapshot beginning at 4096.
Initial policy phases are 60 through 65. They run once on that actual connection;
write/read rescans preserve the configured connection and do not reconfigure it.

The new C carrier is byte-bound to the frozen v3 carrier. The only admitted
changes are its public export name and permitting opcode 4 during snapshot action
1. It transports the exact HIA-authored timeout request and actual provider reply;
it does not choose the timeout or parse policy results. The observer is reused
unchanged from v3 and is absent from the plain artifact.

All v3 failure/nonpublication classifications remain in force. Connection-policy
failure occurs before the owner write transaction and returns 100, leaving the
caller output unchanged. The v3 write-COMMIT and postcommit uncertainty boundary
remains 106.

## Provenance and tests

`binding.py` checks the complete original source SHA, the exact retained held
entry body, the unchanged carrier except for its two specified mechanical
changes, and each HIA SQL literal against the original policy/schema. Original
v2 and held-v3 bindings remain mandatory as well.

`build.py` emits the original coordinator and append object plus the new native
snapshot wrapper under the stock compiler. All included components independently
pass Core. It captures actual provider objects, verifies the final provider and
witness machine bodies and direct SQLite call targets, exports only the profile
entry, and checks all captured sources and tools after linking. No compiler,
foreign-buffer, SQLite provider or source-integrity gate is relaxed.

The original comparison executable contains the **complete original generation
module unchanged**, its unchanged recovery module, and the verbatim shared path
checker. A small appended fixture reads that original connection's actual PRAGMA
values and invokes the original public `bind_job` or `cancel` methods. It does not
implement connection policy or replay itself.

Normal policy tests forward every actual provider response unchanged and compare
all typed values with that original executable. Explicit negative-reply tests
record both the actual reply and the single injected reply, and verify native
refusal before BEGIN. Those test-only replies are not part of the public owner
ABI or the plain linked artifact.

```bash
python3 -B -m unittest \
  hia.tests.test_settlement_generation_sqlite_owner_v4.GenerationSqliteOwnerV4Tests -v
```

The suite covers both stock backends, actual DELETE-to-WAL transition without
journal changes, every original Event lifecycle under the configured profile,
five-second write-lock timeout and release-before-timeout behavior against the
original public update, actual WAL-mode failure under a retained reader, foreign
schema refusal before WAL, empty/missing database differences, policy-response
refusal, exact source binding and final private-link substitution refusal.
Execution evidence must refer to the exact source and artifact that was tested;
this document alone does not qualify the profile.
