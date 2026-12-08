# Private cutover observation composition

This read-only leaf composes the existing attestation shape, signer hash
domain and agreement pin helpers in one native call. No host derives
the checked sum or signer hash for the call. The expected pin values are
caller inputs, not authority. An accepted result means only that the
untrusted observations and expected commitment agree with the original
value arithmetic; it does not verify a signature or issue an agreement.

The input starts with NCOJ0001, a little-endian u64 count, then projection
plan/root/genesis (32 bytes each), expected signed and required weights
(big-endian u64s), expected signer digest (32 bytes) and expected
agreement pin (32 bytes). The remaining bytes are exactly count 176-byte
records: 160 original attestation bytes (signer, plan, root, genesis,
signature digest), one little-endian u64 observation tag, and one
big-endian u64 weight. Tag 1 supplies a weight, tag 2 reports the
original callback refused (its weight bytes are ignored), and all other
tags are malformed. Neither tag is authenticated or causes a callback.

The private seam requires nonempty canonical signer order and at most
1024 rows. The public Rust verifier sorts the full set before visiting;
a descending private frame is therefore malformed and is not a
replacement for the public verifier. For canonical sequences, projection
and threshold shape checks precede visiting, then each attestation and
order is checked before its observation tag. A positive returned weight
is checked and added before proceeding to the next row. Insufficient
actual weight (106) precedes comparing any expected pin. A different
recomputed weight, signer digest, or agreement digest returns 107;
104 represents explicit observed callback refusal, 108 overflow, 100
shape refusal, 102 short scratch, 103 internal hash failure. Output
bytes are never written; scratch needs 1448 bytes and its tail is not
modified.

Tests execute the original compiled verifier with separately supplied
fixture callback results. They compare actual success values and refusal
precedence, both pinned native engines, 1024/1025 bounds, the original
sorting distinction, and substitution of pins and the same total
assigned to different signers. No signature, quorum, production or
installation gate is closed by this value comparison.
