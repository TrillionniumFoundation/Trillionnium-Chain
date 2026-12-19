# Private cutover attestation shape guard

This leaf reproduces only the pre-signature structural checks of the
original StateImport verifier for a single attestation. An eligible result
means the original would reach its external verification callback under
a valid nonempty outer call. It does not verify the attestation, supply
weights, decide a threshold, or grant authority.

The input is an eight-byte NCAS0001 marker, 96 bytes of projection
identity (plan, state root, genesis), and a complete 160-byte attestation
(signer, plan, state root, genesis, signature digest). Each field is a
32-byte byte string. Projection, signer, and signature identities must
be nonzero; the three repeated identities must match exactly. A wrong
extent or marker or a rejected value returns 100. Eligibility returns 0.
Neither output nor work is written. No durable state is accessed.

The independent differential calls the actual locked Rust verifier.
The test verifier counts calls and always returns a distinct refusal.
That error only identifies reaching the callback, never a successful
signature, verified weight, or agreement.
