# Ordinary SQLite initialization schema intake — Node20

## Frozen input and scope

Prepared against Node19 store 402591 bytes /
9d565bd551efd70dcf3356050c7b7d4d78a3a1a988bcd08c177ca26f15b7ca22
and boundary library 3248 bytes /
3a01a0a3e9ed65cfb81aca4355dc562f6676d6b2868f3cfc1d4c6bfa7fd71d89.
The actual Node19 parent commit and publication receipt remain null.
This is a source definition, not installation or qualification.

The selected route is the existing ordinary_initialization_precheck:
Legacy or AuthenticatedV1, observation_only=false, existing_owner_only=false.
Default and all other routes retain the original Rust decisions.

## Original decision and ownership

Immediately after let current = schema(&probe)?, the original decision is:

```rust
if current.is_empty() {
    ensure(!existing_owner_only, "PQ_EXISTING_OWNER_INITIALIZED")?;
    ensure(intent, "INITIALIZATION_INTENT_REQUIRED")?;
} else {
    ensure(current == expected_schema, "SCHEMA")?;
    // Existing metadata observations and initialized=true remain here.
}
```

HIA owns the selected ordinary outcome:

| Current | Intent | Full equality | Outcome |
| --- | --- | --- | --- |
| Empty | false | Not evaluated | INITIALIZATION_INTENT_REQUIRED |
| Empty | true | Not evaluated | Continue with initialized=false |
| Nonempty | either | false | SCHEMA |
| Nonempty | either | true | Enter unchanged existing-metadata block |

An empty current map never becomes SCHEMA because expected is nonempty.
For nonempty maps, equality requires equal entry counts and equal full lengths
and every byte of every paired key/value. Original BTreeMap<String,String>
iteration supplies canonical sorted pairs. Rust does not precompute equality.

schema() stays byte-exact: SQLite query, String decoding, SQL whitespace
normalization, duplicate-key insertion and BTreeMap construction. Expected
in-memory DB, probe calls/errors, inode observations, metadata reads,
initialized assignment, connection lifetime/drop, transaction and cleanup
stay in their original order. Their errors precede the pure decision.

## Explicit continuation and fixed transport

The safe classify API borrows both maps, uses fixed stack buffers and their
iterators, and privately owns the latest HIA continuation. It exposes no
resume or clone API. Framing does not allocate or perform IO/normalization.

Input is exactly 384 bytes, little endian:

| Bytes | Meaning |
| --- | --- |
| 0..4 | NSV1 |
| 4 | Begin 0, Entry 1, Chunk 2 |
| 5 | Begin intent; otherwise zero |
| 6..8 | Zero |
| 8..16 | Begin current count; otherwise remaining entries |
| 16..24 | Begin expected count; otherwise key offset |
| 24..32 | Begin zero; otherwise value offset |
| 32..40 | Current key full byte length |
| 40..48 | Expected key full byte length |
| 48..56 | Current value full byte length |
| 56..64 | Expected value full byte length |
| 64..128 | Current key chunk |
| 128..192 | Expected key chunk |
| 192..256 | Current value chunk |
| 256..320 | Expected value chunk |
| 320..384 | Previous HIA continuation, copied verbatim |

Begin uses only intent and both counts; bytes 24..384 are zero.
Each Entry/Chunk data span contains min(64, full_length-offset) original bytes,
then zero padding. Counts, lengths and offsets retain the entire u64 value.
No bounded prefix stands for an unexamined suffix.

Continuation has eight u64 words: phase, remaining, key offset, value offset,
current key length, expected key length, current value length, expected value
length. Fresh=0 is all-zero. Entry=1 has nonzero remaining and zero offsets and
lengths. Chunk=2 retains nonzero remaining, full lengths and exact next offsets.
Done=3 has seven zero words.

Entry requires its matching Entry state. Chunk requires its matching Chunk
state, including remaining, offsets and four lengths. HIA refuses stale Entry,
repeated offsets, wrong stage/order, changed continuation lengths, and requests
against Done. All such checks are relative to the supplied current state.
A Chunk is reachable only after equal-length Entry/Chunk observations, so its
current/expected key lengths must match and its current/expected value lengths
must match. A self-consistent but unequal-length Chunk is malformed, even
with short output capacity. Unequal-length Entry remains a SCHEMA verdict.
Re-evaluating an identical complete valid (state,input) is an independent pure
evaluation with the same result; no global anti-replay property is claimed.
There are no hashes, secrets or cryptographic mechanisms in this protocol.

HIA advances offsets only over fully compared chunks, requests another chunk
while either field remains, and decrements remaining exactly once per entry.
Only completion of the last entry yields Existing. The bridge binds requests
to its private iterator position and the observed lengths, validates returned
progress against the bytes supplied, and requires both iterators and all four
retained field spans to be exhausted on Existing. These are transport checks;
they never compare the two maps' keys or values.

## Output and atomic refusal

Success writes exactly 72 bytes: one u64 action and the 64-byte next state.
Actions: NeedsInitialization=0, Existing=1, IntentRequired=2, SchemaMismatch=3,
NextEntry=4, NextChunk=5. Terminal actions carry Done; the two continuation
actions carry Entry or Chunk respectively.

Complete frame/state validation precedes capacity. Malformed returns
0xffffffff; capacity below 72 returns 0xfffffffe. Either refusal leaves all
output and scratch untouched. Success leaves output tail, input and scratch
unchanged. All writes are after validation/capacity with fixed in-bound spans.
No pointer or external resource survives the call.

The raw ABI requires each advertised nonempty span to be valid and all three
input/output/scratch ranges to be pairwise disjoint. Its atomicity and span
preservation guarantees apply under that memory precondition. The safe
bridge constructs those disjoint owned stack buffers. This definition does
not claim that the raw ABI detects overlapping or invalid pointer ranges.

Node maps typed terminal verdicts through the original ensure/error machinery.
Fallback preserves the existing_owner_only refusal before the intent refusal
and retains the exact original full BTreeMap equality check.

## Inverse and evidence boundary

The proposal records exact replacement regions and restores the whole Node19
store and library byte-for-byte. The original 17519-byte init_marker_tests,
both pathname loops, four earlier guards, marker intake/cleanup, all eight
parent archive members and every historical record remain untouched.

Existing initialization_marker_recovery_and_cold_reopen_preserve_state covers
Legacy/AuthenticatedV1 and the four original initialization cuts.
previous_ddl_is_refused_without_migration_or_database_mutation is a read-only
source oracle for SCHEMA; it is not added to the product execution roster.

Later standalone validation will compare the typed bridge with the frozen
decision on empty/nonempty maps, both intents, counts, keys/values, full
lengths, Unicode/NUL bytes, all 64-byte boundaries, late mismatches, full-width
raw lengths, malformed state/offset/padding, stale/reordered requests, short
capacity, and sentinels. This preparation executes no compiler, test, Node,
Cargo or native entry. Product qualification requires the real Node19 parent,
a new source-bound nine-member publication, and the original limited
43 commands / 6 actual Cargo ELFs / 8 CLI calls.
