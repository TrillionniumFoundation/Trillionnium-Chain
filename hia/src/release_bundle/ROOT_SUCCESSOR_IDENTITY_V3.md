# Original RootStatement V3 operation identity

The private native entry decodes one exact custom original
`RootStatementV3` for all five original actions: Normal, Rotate, Revoke,
Recover, and PolicyChange. The existing source filename is retained.
The stock `f0` entry delegates to the same named `root_statement_identity`
body so other native components can include the admitted parser directly.
Successor actions check the canonical full successor policy and embedded
roster from the same immutable statement bytes, reusing the bounded roster,
derived key identity and ordering helpers of the bootstrap value entry.
Normal admits the original `ReleaseIntentV3` encoding for Install, Launch,
and FinalUse, including complete bundle and contract bytes through their
original 8,192-byte limits, nonzero digest and attempt, and the original
artifact size field from one byte through 64 MiB. Revoke admits one through six nonzero,
strictly increasing 64-byte key identities in unsigned byte order.

The original typed statement context and complete exhaustion are checked.
Nested Normal intent and successor-policy decoding precede enclosing
context checks. Revoke count and exhaustion precede context, while the
typed context precedes nonzero-key and key-order checks, matching the
original `decode` followed by `encode` order. The entry publishes
the original 64-byte `operation_id()` only on success, computed with the
original Operation domain and big-endian length binding; no supplied hash
or copied intermediate bytes from the caller are used.

Input is the exact original statement. Output and scratch are disjoint
64-byte and 132,256-byte spans. Status 0 is success; 1 Codec; 2 Policy; 3
Capacity; 4..8 original classified roster errors; 9 Context; 10 Intent;
102 private buffer extent; 103 private computation failure. The former
out-of-profile result 104 for Normal and Revoke is replaced by their actual
typed decoding and identity computation. Unknown action tags return Codec.

The differential executes the unchanged, source-pinned Rust public decoder
and `operation_id()` for 98 complete observations, including all original
successor cases. Direct and Selfhost native results are compared for all
five actions, full original part limits, every revoke count, byte-order and
equal-prefix cases, malformed nested extents, empty intent fields, zero
identities, truncations, trailing bytes, and overlapping error conditions.
Private short-buffer and over-extent cases additionally check no publication
and scratch/output canaries. These are finite value-level controls.

The node does not use or trust this entry. This computes
an inert value only, and does not evaluate a successor against a current
policy, match an intent to actual artifact bytes, authorize or sign anything,
verify signatures, revoke a key, mutate state, or
implement recovery, reconfiguration or deployment.
