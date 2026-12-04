# Private RootState bootstrap and custody

Operations 17 through 20 extend the existing RootV3 process with an original
`RootStateV3::bootstrap` object, complete canonical snapshot windows, independent
clones, and explicit destruction. Each state deep-copies the admitted roster;
dropping the caller's roster or another state never changes its bytes. The same
private allocator, serial handle table and terminal erasure own these objects.

The original kernel takes an explicit Unix `now` argument. This interface retains
that argument and the exact exclusive policy-expiry condition. It creates a
state only for a nonzero scope and a policy expiring strictly after `now`.
Policy and checkpoint domains, complete roster bytes, big-endian integers,
initial generation 1, sequence 0 and three empty retained collections are exact.
The checkpoint is computed by native streaming SHA-512 over the complete private
8,323-byte state. Clone copies all private bytes into a distinct allocation.

This general-purpose kernel does not choose a trusted enrollment or current
root. It has no writer/anchor keys, production service, filesystem, restore,
release activation or external effect. State application remains a separate
implementation step; this interface does not accept imported state projections.

| Operation | Request | Successful result |
| --- | --- | --- |
| 17 | `a` roster; `arg` now; key scope64; data expiry u64LE | Fresh state handle |
| 18 | `a` state; `arg` window offset; `b` window bytes | Full state length and checkpoint64 followed by exact window |
| 19 | `a` state; all other fields empty | Independent fresh state clone |
| 20 | `a` state; all other fields empty | State dropped and private allocation erased |

Snapshot windows are at most 65,536 bytes. The full canonical state is retained;
the window bound is only this private observation transport. Empty windows are
valid through the exact end. Malformed spans, stale handles, wrong object kinds,
unused fields and expired policies publish no result. Snapshot and cloning never
charge or replace any existing verification budget. State policy refusal has
status 102; original cryptographic operations keep their existing statuses.

`python3 -B -m hia.platform.root_v3.qualify_state --output /absolute/new/path`
builds the exact native ELF and a comparator containing the complete unchanged
original RootState and RootV3 modules. It exercises synthetic public SPKIs only,
full-width times, error precedence, complete canonical bytes and windows, dropped
handles, clones surviving roster/state destruction, growth beyond the initial
private arena, and full close. The independent reader compares every actual
framed request and all response business fields and payload bytes. It separately
records both raw output identities and their byte equality: native allocator
block counts are real observations, while the Rust fixture reports zero. Each
published native block count must match its raw response, and the native terminal
response must have zero objects and zero allocated blocks. No private signing
keys are created.
