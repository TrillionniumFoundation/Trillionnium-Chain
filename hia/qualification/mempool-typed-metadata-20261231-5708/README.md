# M05 typed metadata native comparison

The new HIA component evaluates the original typed metadata and exact duplicate
decisions. The original canonical/signature adapters and queue remain their
actual owners. The native input is an immutable observation; it does not
authenticate a transaction or replace the queue.

## Executed comparison

On ROG with Rust 1.95.0 and the pinned HIA compiler, the complete unmodified
default M05 crate and its public-API observer were compared against freshly
emitted Direct and Selfhost machines. All four tests passed in 2.876 seconds.
The 982 original public-API cases and 338 private ABI/integrity cases per backend
made 1,320 actual calls to each machine, 2,640 calls in all. Every duplicate
comparison first admitted a real queued record, observed the original hooks,
submitted the candidate and verified the original queue remained unchanged.

The corpus covers all 21 original adapter rejection variants, canonical/signer callback counts and first-error
ordering, digest/signer identity, body limits, nonce/resource rules, every fee
bit and the complete unsigned 128-bit fee. Separate malformed-frame controls
verify output/scratch preservation and exact successful output extents.

- [Exact validation identities](validation.json)
- [Raw stdout](validation.stdout.raw)
- [Raw stderr](validation.stderr.raw)
- [ABI and ordinary caller design](../../src/mempool/TYPED_METADATA_V1.md)

## Remaining owner integration

Ordinary Cargo selection is still false. A real owner must call the native digest,
queued-identity and body-policy phases between the original lazy adapter calls;
eagerly collecting the frame would change observable mutable-view behavior.
The full default/QoS/durable/typed combinations and their current source bindings
must pass before package integration can be accepted. No original package is
retired and no production or whole-chain qualification is granted here.
