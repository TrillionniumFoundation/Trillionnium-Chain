# Native empty journal initialization (M12 qualification)

This private initializer covers the absent-file and physically empty SQLite
branches of the unchanged
[original store opening path](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
It expects an already existing parent directory. It neither creates parents
nor operates as the existing-journal update API.

Input is the exact 100-byte Borsh configuration and 1–512 NUL-free pathname
bytes. HIA validates the original record-limit field, checks the database and
all three sidecar paths via real lstat, and opens the actual SQLite owner
with READWRITE, CREATE and NOFOLLOW. These checks do not establish immunity
to a concurrent pathname replacement. Existing initialized journals and
unrelated SQLite schemas are rejected, not opened as new stores.

The native continuation configures the five-second busy timeout,
`trusted_schema=OFF` and `synchronous=FULL`. It requires zero application
and schema versions before `BEGIN IMMEDIATE`, then repeats that check and
requires the original zero noninternal schema object count under the write
transaction. HIA issues the two exact original STRICT tables, binds all
configuration and zero-root bytes into the exact original insert with
`randomblob(32)`, and verifies a real changes count of one. It sets the
original application ID and user version and obtains the actual typed
32-byte random journal identity only from the physically checked empty
journal. Checks bind both table definitions, zero event count, exact
configuration, zero head and exact singleton.

After a real SQLite COMMIT it rechecks the exact schema, singleton and
journal identity before configuring WAL. It requires the actual `wal` TEXT
reply, rechecks the fresh typed view on that connection, then closes
that SQLite connection, and then exposes the same 32-byte journal identity.
The disposable test independently reopens both native and Rust originals
with the unchanged locked Rust API. SQLite disk bytes and random identities
are not expected to be equal across independent initializations.

| Status | Result |
| --- | --- |
| 0 | Physical initialization, readback and CLOSE verified; 32-byte result is at offset 4096. |
| 100 | Refused before the write COMMIT was issued. SQLite may have opened or created an empty file. |
| 106 | The write COMMIT was already issued; a durable journal may exist although no result is published. Never use this status as permission to retry. |
| 198 | Continuation pending; transport the native provider request at offset 256. |

The private state must be exactly 8192 zero-initialized bytes. Transport
returns actual typed provider results, must retain one exclusive owner
across all operations, and releases any unclosed handles on refusal.
The state is private and not an output loan until status 0. This is a bounded
initializer, not the production persistent owner, public replay, recursive
parent creation, pathname race immunity, recovery authorization, or Node
activation.

```sh
python3 -B -m unittest hia.tests.test_settlement_generation_sqlite_initialize_v2 -v
```

The [same-path handoff test](../../tests/test_settlement_generation_sqlite_initialization_handoff.py)
keeps that newly initialized path for the existing-journal v4 first writer
and the atomic two-event native append. Only the empty database is copied
to a private original Rust control, so it preserves the fresh random
identity in both independent histories. That control produces the original
event frames and final recovery checkpoint, which are compared to the
native path after reopening; it does not write any native-path events.
The fixture measures separate entries and handles, not a linked production
or transaction-spanning owner.

The [held business-refusal test](../../tests/test_settlement_generation_sqlite_init_business_refusal.py)
takes the exact original typed BindJob event from those same-identity Rust
histories and presents it out of order on both the new empty native path
and that path after the valid Prepare. The original public Rust operation
reports an unknown record and a missing Intent respectively; native v4
returns its common replay refusal, not the detailed Rust error. A second
SQLite connection observes the real write lock at the final held scan,
while the untouched provider trace shows no append or COMMIT action.
After the refusal the lock is available and the original Rust cold
checkpoint is unchanged.
