# M12 physical SQLite read observation

This finite HIA continuation opens one existing file under the pinned native
TaskKernel SQLite provider using READONLY and NOFOLLOW, disables trusted
schema for its connection, and begins a deferred read transaction. Its fixed
SELECT uses one bound SQLite INTEGER, not a path- or selector-generated SQL
statement. It checks the original application and user versions, exact original
table DDL and schema-object count, singleton, and the types and extents of the
observed columns before copying. HIA compares the actual journal identity to
the caller-held one. Only after SQLITE_DONE, statement finalization, COMMIT
and physical CLOSE does it publish anything. A refusal publishes nothing; the
retaining carrier resets its actual provider and discards its private buffers.

The input is a 32-byte expected identity, an unsigned little-endian 64-bit
selector (zero for metadata only, otherwise a positive SQLite INTEGER
sequence), and 1–512 bytes of the owned database path. The 32,768-byte opaque
continuation holds the database and statement capabilities and stages the
candidate observation. Status 198 provides only the next mechanical request
span: opcode, size and publication length are little-endian u64 words at 8,
16 and 24 respectively, and the request packet starts at 256. The carrier
returns each actual provider response unchanged. Status 0 exposes the exact
binary bytes at 4,096 and status 100 exposes none. The first 172 bytes are the
journal identity, 100-byte Borsh configuration, 8-byte stored count and
32-byte stored head. A selected row appends 8-byte sequence, 32-byte stored
root, 8-byte payload length and the exact payload (1–16,384 bytes). Integer
fields are little endian.

The scoped runner builds the pinned native provider from the exact locked
SQLite dependency and checks the linked provenance before loading sealed
artifacts. The original Rust store really commits and cold reopens the two
independent journals used by the test. Both HIA backends compare the observed
metadata and each of the six physical event rows, refuse a mismatched identity,
a missing selected row, foreign app/version, altered original DDL/count, and
malformed typed metadata without publication. The held-reader control rewinds
the disposable fixture coherently to its already retained second event, after
the native transaction obtains the row; the still-held reader obtains the
original complete observation and a separately opened reader sees the new
head. It does not use a live database or mutate production.

This is a read-only selected observation, not the original full replay: the
caller must validate the configuration limits, ordered event/root chain,
Borsh admission, projected record replay and expected-head binding in the
same authorized owner before trusting anything. It does not qualify the
original filesystem/sidecar path checks, transaction mutation, durable
write ownership, rollback-floor authority, or Node integration. The fixture
host has no production entry and chooses no candidate SQL or business policy.

```sh
python3 -B -m unittest hia.tests.test_settlement_generation_sqlite_observation_v2 -v
```
