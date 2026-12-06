# Private RootState custody, Normal/Revoke apply and current-intent checks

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
Normal; operation 23 admits only Revoke. Other known action tags return private
unsupported status 69 rather than being silently reinterpreted.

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

A completed quorum constructs a separate unpublished candidate allocation.
Normal inserts the complete intent; Revoke merges full IDs into the sorted
revocation set and preserves prior intents. Both insert the nonce, update
sequence and time floor, and recompute SHA-512 over every canonical state byte.
A final real monotonic budget checkpoint precedes atomic replacement under the
same serial handle. Recoverable failure leaves the original state byte-identical
and erases the unpublished candidate without refunding crypto reservations.

The query first looks up the operation, then checks time floor, retained
interval and current policy expiry, then generation and policy commitment,
then revoked approvers. It returns the complete original intent only on success.
State errors use statuses 101 through 108; original crypto errors during apply
use 201 through 213.

Normal and Revoke preserve policy and generation. Rotate, Recover and
PolicyChange remain separate work. This private value kernel does not provide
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

Both suites retain the mandatory physical success and final-deadline controls.
Those controls require actual four protected arithmetic calls and twelve clock
observations. An actual final-syscall delay must refuse after real crypto,
preserve all prior state bytes and charges, return no operation ID and reclaim
the unpublished candidate.

Reports separately record semantic, physical-control and terminal source-fence
statuses. A denied required tracing operation fails the overall gate. A
successful semantic comparison does not imply the physical control executed.
All before/after inputs and actual process streams must be retained for a
current qualification claim; historical observations whose artifacts were lost
are not reusable evidence.
