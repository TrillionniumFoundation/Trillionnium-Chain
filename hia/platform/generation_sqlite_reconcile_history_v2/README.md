# Read-only proof of an exact journal checkpoint in retained history (M12)

After an ambiguous append, a newer head is not proof that a proposed event
was absent. This private native continuation accepts the same 172-byte checked
journal/configuration/sequence/root pin and pathname as the
[head-only probe](../generation_sqlite_reconcile_append_v2/), but uses one fresh
physical read-only SQLite transaction to examine the entire bounded history.
It requires a 1 MiB private zeroed state and at least 1328 bytes of scratch.
It promises only a classification, never a data loan or write permission.

| Result | Meaning |
| --- | --- |
| 0 | The exact expected positive sequence and root is the current head of the coherent read snapshot. |
| 1 | The exact sequence/root pair is not present in the coherent read snapshot. This does not distinguish absent, replaced or rewound history and is not retry permission. |
| 2 | The exact pair is an earlier validated position in the coherent read snapshot, which has a different, later head. |
| 100 | Invalid input, wrong journal/configuration, invalid physical history, or read/close refusal. |
| 102 | Existing bounded-snapshot capacity refusal; no conclusion. |
| 198 | Native continuation pending: convey the HIA-issued request to the same SQLite owner. |

It pins journal identity and byte-exact configuration, verifies existing schema
and metadata, physically scans all rows from the zero root, and recomputes
each event hash before recording any match or advancing the cursor. The
retained match is local to the read transaction. Both historical and
current classifications require a coherent count and last root, SQLITE_DONE,
statement finalization, a read COMMIT and physical CLOSE. An earlier matching
root cannot mask a later malformed payload or a lost CLOSE reply.
The existing full-rows snapshot and hashing helpers are reused unchanged.
This is a structural/hash history check, not Borsh/business replay,
an authenticated rollback floor, an append retry rule, or production activation.

The disposable compare feeds exact events from two original locked Rust
histories into a physical two-event HIA SQLite append, suppresses its success
after the independent writer-side read CLOSE, and verifies the same pathname
with both the original Rust cold owner and this native reader. The test also
runs a real WAL rewind once the native reader has pinned its snapshot,
then observes the coherent changed view in a fresh invocation. A changed
later payload, wrong pin and shortened physical CLOSE response are refusal
controls. The fixture carrier cannot choose a status or return a public loan.

```sh
python3 -B -m unittest hia.tests.test_settlement_generation_sqlite_reconcile_history_v2 -v
```
