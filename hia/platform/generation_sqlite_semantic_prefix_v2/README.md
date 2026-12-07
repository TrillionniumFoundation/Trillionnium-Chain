# Native generation semantics inside a held SQLite snapshot

This qualification-only owner extends the admitted and path-checked
reader with one native candidate computation after the ordered SQLite
statement reaches DONE and before the provider is asked to finalize it.
The read transaction and its statement have not yet been released.

The supported history is exactly the original three-event
Prepare → Intent → BindJob prefix. Native HIA copies the pinned
configuration and three authenticated Borsh event payloads from the
private snapshot into an owned reducer input. It replays them in order
without a host projection or host verdict. Failure withholds all
published bytes, clears the pending result and permanently seals the
failed continuation. The provider can then release the held transaction.
Success substitutes only the bound-record candidate, which the existing
owner publishes after physical COMMIT and successful CLOSE. An accepted
candidate is not a durable mutation, a payment, or a capability.

The provider request/response ABI and restrictions are those of
[the fenced read fixture](../generation_sqlite_snapshot_fenced_v2/README.md).
The private continuation is one MiB and HIA scratch needs at least 1,328
bytes. Rejection maps to status 100; output has the
[native prefix layout](../../src/service_settlement/GENERATION_NATIVE_PREFIX_V2.md).
This is not arbitrary-length replay, production Node integration, or
descriptor-pinned path inspection.
