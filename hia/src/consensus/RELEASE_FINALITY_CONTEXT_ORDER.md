# Native ordered Release Finality V2 trusted-context binding

This HIA entry composes the exact [three loads](RELEASE_FINALITY_LOAD_ORDER.md),
[committee header](RELEASE_FINALITY_COMMITTEE_HEADER_ORDER.md) and
[committee roster](RELEASE_FINALITY_COMMITTEE_ROSTER_ORDER.md) before the
original trusted-context checks. It consumes the same `RLFL0001` envelope of
the original bundle, committee and context byte spans. It does not consume
host-projected values, boolean verdicts or asserted successful-load tokens.

The context phase preserves the retained public verifier's order:

1. Check the exact trusted-context field set; wrong shape returns Shape=25.
2. Calculate the committee identity as
   `SHA-256("TRNM-RELEASE-FINALITY-V2\0" || canonical_committee_bytes)`.
   The raw committee span already passed the exact canonical-load test and
   full committee validation. The hash uses those immutable original bytes.
3. Compare profile, decode and compare genesis, decode and compare epoch,
   then decode and compare committee identity. Mismatch returns Context=18
   before any later field is inspected. Reached invalid digest or number
   returns Digest=26 or Integer=16 respectively.
4. Decode height with minimum one, then parent and parent-model digests, in
   that order.

The output requires 168 bytes, and is published only on complete prefix
success. The first 64 bytes have the roster entry format (genesis, epoch,
fault bound, quorum, count). Next are the calculated committee identity
(32 bytes), height (u64 LE), parent digest (32 bytes) and parent-model digest
(32 bytes). Required scratch is 17,088 bytes; cryptographic workspaces for
roster and committee hashing are disjoint, internal and released within the
call. Success preserves the output suffix; failure leaves output unchanged.
Scratch beyond the declared extent is untouched. Host capacity, malformed
envelope and allocation codes are kept distinct from original Rust result
classes. A valid header/roster followed by a bad context cannot publish
partial output.

The retained Rust differential compares successful facts from the original
helpers and verifies every returned prefix error against the unchanged
public API on the same original spans. It covers mixed errors at each
short-circuit stage, multiple newly bound raw committee identities (up to
32 actual test keys), and successful prefix calls whose bundles later fail.
Wide cases exercise the explicit existing Selfhost extent only; the Direct
public byte ABI still has its original size bound.

```bash
python -m unittest hia.tests.test_release_finality_context_order -v
```

This is not acceptance of a finality certificate or assertion of trusted
provenance. Bundle shape and equality with the bound context, context ID,
statement/certificates, authentication and shipped Node integration are
later stages. The context passed here is an input nominated as trusted by
the caller, not newly trusted by the computation.
