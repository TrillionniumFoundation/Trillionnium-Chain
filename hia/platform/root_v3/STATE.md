# Private RootState lifecycle and current-intent checks

The native RootV3 owner holds complete original RootState values in its private
arena. Bootstrap deep-copies the admitted roster, and snapshots and clones retain
the complete canonical state. Dropping an external roster or another state does
not alter the held policy. No interface imports a caller-supplied state or
verification outcome.

The original kernel takes explicit Unix seconds from its caller. This interface
retains that argument, exclusive expiry and time-floor behavior; it does not
claim trusted time or trusted current-root enrollment. Bootstrap requires a
nonzero scope and policy expiry strictly after now. The initial state has
generation 1, sequence 0, and empty nonce, revocation and intent collections.

| Operation | Request | Successful result |
| --- | --- | --- |
| 17 | a roster; argument Unix now; key scope64; data expiry u64LE | Fresh private state handle |
| 18 | a state; argument window offset; b window count | Complete state length; checkpoint64 and exact window |
| 19 | a state; other fields empty | Independent complete state clone |
| 20 | a state; other fields empty | State allocation erased and dropped |
| 21 | a state; argument Unix now; key operation64 | Complete currently valid retained intent |
| 22 | a state; b budget; argument Unix now; key original Normal approval message; data four signature records | Operation64 after atomic Normal apply |
| 23 | Same frame as 22, carrying original Revoke approval message | Operation64 after atomic Revoke apply |
| 24 | Same header, carrying Rotate/Recover/PolicyChange approval message; data four old approvals followed by six successor possessions | Operation64 after both real quorums and atomic policy replacement |

Snapshot windows admit up to 65,536 original state bytes, including empty windows
at the exact end. The carrier admits the complete 65,664-byte maximum response:
window 65,536, checkpoint 64, and response header 64. Its separate protected
arithmetic frame remains bounded to 65,536 bytes. Snapshots and cloning never
charge, replace or reset a verification budget.

## Original admission and transition ordering

The approval message is exactly the original length-framed approval domain plus
the complete canonical statement. Each signature record is signer64, signature
length u64LE and the full signature. Malformed private framing has status 64.
Proper approval framing reaches the original statement decoder semantics,
including truncated and oversized statement errors. Operation 22 admits only
Normal; operation 23 admits only Revoke; operation 24 admits Rotate, Recover and
PolicyChange. Other known action tags return private unsupported status 69.
The old approval and new possession groups are decoded independently, so an ID
may appear in both groups while duplicates within a group are refused.

After statement admission the same private budget is checked before envelope
shape, state context, explicit Unix time, nonce replay, operation capacity and
revoked-approver checks. Context binds scope, generation, exact next sequence and
the complete native checkpoint. Nonces are retained in canonical sorted order
with the original maximum of 128 operations.

Only after those checks does the existing verifier reserve four attempts and
perform real native verification of two ML-DSA-87 and two SLH-DSA-SHA2-256s
signatures against the state's own roster. Early contextual refusals do not
reserve work. Attempted crypto verification keeps the original attempts and
byte charges even when verification or a subsequent checkpoint refuses.

Normal retains the entire intent, generation, policy commitment, validity
interval and globally sorted verified approvers, keyed by the original complete
statement operation ID. All original intent fields and bounds are preserved.

Revoke carries one through six nonzero, distinct, strictly ascending key IDs.
Its original count, extent, context and key-order error ordering is preserved.
After the common checks, every target must be a current roster member, must not
already be revoked, and must fit the original 128-revocation bound. Revoked
approval signers are checked before target membership. The pre-transition
policy's real four-signature quorum approves the exact Revoke statement.

Rotate, Recover and PolicyChange decode the complete successor policy and its
canonical six-key roster before the apply checkpoint, matching the original
statement decoder. After the common checks, successor expiry must be after now,
no successor identity may be revoked, and generation must admit increment.
Recover alone may proceed after the previous policy has expired; it still checks
the statement interval, time floor, old quorum and live successor policy.

After the old four-signature quorum succeeds, the same budget reserves six more
attempts and verifies all six successor possessions. Each proof binds the full
statement, successor roster commitment, signer ID and suite name. The successor
roster is held in a private temporary allocation and is erased after the
operation. No new handle or external success input enters the transition.

Completed required quorums construct a separate unpublished candidate allocation.
Normal inserts the complete intent; Revoke merges full IDs into the sorted
revocation set and preserves prior intents. A successor action replaces the
complete held policy and roster, increments generation, and preserves every
prior revocation and retained intent. All actions insert the nonce, update
sequence and time floor, and recompute SHA-512 over every canonical state byte.
A final real monotonic budget checkpoint precedes atomic replacement under the
same serial handle. Recoverable failure leaves the original state byte-identical
and erases the unpublished candidate without refunding crypto reservations.

The query first looks up the operation, then checks time floor, retained
interval and current policy expiry, then generation and policy commitment,
then revoked approvers. It returns the complete original intent only on success.
State errors use statuses 101 through 108; original crypto errors during apply
use 201 through 213.

Normal and Revoke preserve policy and generation. Successor actions change both
policy and generation; an earlier intent then fails its real context check.
This private value kernel does not provide
authenticated durable history, trusted enrollment/restoration, a production
service or release activation.

## Qualification

Run the existing bootstrap/custody comparison with:

    python3 -B -m hia.platform.root_v3.qualify_state --output /absolute/new/path

It uses inert public keys, full-width Unix times, canonical checkpoints/windows,
independent clones, stale handles, arena growth and terminal erasure. Its
complete original/native comparison remains independent of signature testing.

The Normal qualification is:

    python3 -B -m hia.platform.root_v3.qualify_normal --output /absolute/new/path

It prepares genuine keys and 512 original signatures for 128 successful Normal
transitions, all mixed two-of-three quorums, sorted insertion positions, complete
checkpoints, selected full states across snapshot windows, exclusive expiry,
parser/error ordering, charged crypto failures, clones and terminal reclamation.
The original Rust modules remain byte-identical; the test-only pipe adapter
calls their public methods and links the exact prepared static provider.

The Revoke qualification is:

    python3 -B -m hia.platform.root_v3.qualify_revoke --output /absolute/new/path

It includes a genuine maximum batch of six keys, one-key and opposite-suite
revocations, the final four-key sorted merge, and Normal transitions signed by
remaining unrevoked quorums. Full states, retained intent invalidation, refusal
ordering, charges and independent prior-state clones are compared to original
methods. Private signing keys are temporary and deleted.

The successor-policy qualification is:

    python3 -B -m hia.platform.root_v3.qualify_policy --output /absolute/new/path

It prepares 56 genuine signatures for two Rotate transitions, one PolicyChange,
one Recover after old-policy expiry, three Normal transitions and one Revoke.
Full original/native states retain prior revocations and intents; independent
clones keep their earlier policies. The same-key PolicyChange exercises overlap
between the two independent signature groups. Required refusal cases check
original decode order, early policy errors, old-versus-successor charged work,
actual bad signatures and byte-identical failure state.

Normal and Revoke retain mandatory physical success and final-deadline controls.
Those controls require actual four protected arithmetic calls and twelve clock
observations. An actual final-syscall delay must refuse after real crypto,
preserve all prior state bytes and charges, return no operation ID and reclaim
the unpublished candidate. The successor-policy controls require ten protected
arithmetic calls and twenty-five actual clock observations, including a real
delay at its final checkpoint. A focused positive lifecycle observation does
not run these controls and cannot qualify the complete gate.

## Maximum-state coverage

Normal intents have variable-length bundle and contract fields, each bounded
to 8,192 bytes. The largest canonical intent is 16,532 bytes. The Normal qualification
now requires 128 maximum intents, producing 2,181,251 complete canonical bytes
and 34 snapshot windows. The earlier one-maximum-plus-127-small corpus yielded
102,769 bytes; that earlier observation is not maximum-state qualification.
The maximum state must be constructed through actual signed transitions and
the entire result must be read from the owner. An independent private clone
must retain the same complete bytes after the original is dropped. A focused
positive maximum-state observation remains distinct from the complete gate.
No canonical-state import is available.

Reports separately record semantic, physical-control and terminal source-fence
statuses. A denied required tracing operation fails the overall gate. A
successful semantic comparison does not imply the physical control executed.
All before/after inputs and actual process streams must be retained for a
current qualification claim; historical observations whose artifacts were lost
are not reusable evidence.
