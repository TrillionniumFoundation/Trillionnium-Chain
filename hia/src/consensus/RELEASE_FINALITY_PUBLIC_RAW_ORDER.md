# Native verifier for both original raw finality certificate phases

The private `RLFL0001` ABI begins with the original canonical bundle,
trusted committee and expected context byte strings, not pre-admitted
projections or host verdicts. It checks the same raw-byte admission,
committee, context and statement prefix as its earlier separate artifacts.
One internal certificate owner validates availability, then validates
commit only after the last availability vote succeeds. Both use the same
admitted committee and original statement/context identities.

Each certificate checks its enclosing body and structural quorum/count
before processing votes. The mode is selected inside the invocation:
availability checks for zero view only after the phase and both digest
bindings; commit parses a view of at least one before checking its
phase and digest bindings. The vote owner's order is shape, nested
body semantics, exact canonical body equality, membership, strictly
increasing signer, then native strict Ed25519 of the original canonical
nested body with its original release domain. Each vote must succeed
before its successor's semantics are opened. The signer comparison
resets between certificates, and the original availability signer count
is preserved independently of the commit count.

A successful call atomically writes the same 402-byte local public
projection as [the retained Node probe](RELEASE_FINALITY_PUBLIC_RESULT.md):
statement value identity (32 bytes), commit view and both signer counts
(24), then the two subject projections (346). The suffix is unchanged.
Semantic refusals return the retained error class and leave the output
unchanged. The caller still provides 17,088 bytes of scratch; crypto
scratch is privately allocated and released by the verifier.

```bash
python -m unittest hia.tests.test_release_finality_public_raw_order -v
```

The pinned Direct and Selfhost machines are compared with actual calls to
the unchanged retained Rust public verifier, not a reimplementation of
its logic. Coverage includes retained signed votes, two original-Rust
generated sets with 32 strict signatures per phase, a non-null next
committee, the highest permitted signed commit view, differing signer
counts, no acceptance after quorum with a malformed last vote, and
cross-phase failure precedence. Wider private Selfhost comparisons
preserve the existing tests and profile; they do not change compiler
limits or the public input protocol.

This does not install the verifier into the production Node or establish
the provenance of the caller's trusted pin inputs. The certificate facts
do not grant model quality, long-term retention, Hepta final use or
production activation. Earlier availability-only artifacts are unchanged.
