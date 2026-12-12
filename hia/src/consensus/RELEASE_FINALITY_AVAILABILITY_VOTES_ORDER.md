# Native complete availability certificate, in original vote order

The private `RLFL0001` entry still reads the original bundle, committee,
and expected context bytes. It carries the complete unchanged prefix
through availability certificate body and vote count. It then verifies
**all** supplied availability votes in wire order. It cannot accept early
when the minimum quorum is reached.

A vote's semantics are checked only when all preceding votes have passed. The original
order within that vote is shape, ordered body semantics, canonical
nested/enclosing body equality, admitted signer membership, strictly
increasing signer order, then strict Ed25519 verification. Signer order
compares decoded bytes; exact membership first establishes both strings
are canonical lowercase, fixed-width hexadecimal, for which byte order
and lexical order coincide. The preceding signer comes only from a
successfully authenticated vote and remains private to the invocation.
The signature transcript is the exact canonical nested body with the
original release domain and NUL, not a reconstructed object.

Success atomically publishes the 424-byte availability header result,
followed by the 32-byte final authenticated signer. The 456-byte total
preserves the output suffix. Errors do not publish. Caller scratch remains
17,088 bytes; temporary allocation for each signature is distinct and
released before advancing. The original byte-load and structural count
still inspect the whole input's syntax first.

```bash
python -m unittest hia.tests.test_release_finality_availability_votes_order -v
```

The pinned Direct and Selfhost artifacts are compared with both the original
Rust availability helper and the retained public Rust verifier. Cases
include the four real retained votes, exactly the retained three-vote
quorum, signatures and other failures beyond quorum, order before signature
within a vote, and an invalid signature before any later vote's rejection.
The original Rust crypto and canonical helpers also generate a true
32-member signed fixture, with exact quorum, maximum roster, over-limit,
and final-signature/order controls. Only Selfhost runs the wider private
input cases used by earlier prefix stages.

This entry never validates commit phase or claims finality, production
activation, or the source of the provided trusted context and committee.
The previously qualified first-vote artifact and result semantics remain
separate and unchanged.
