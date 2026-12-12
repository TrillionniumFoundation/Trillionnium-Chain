# Private canary receipt binding observation

The native kernel compares an exact `UPSIGR01` canary receipt frame with a
separate expected-policy snapshot. It checks all six original receipt
binding identities: attempt, observation body digest, context, frozen
parent, frozen plan, and owner signer. It requires both the freeze and
minimum observation heights to be at or before the issued height, which
must be at or before the consuming height and expiry. The expiry must fit
the original 63-bit nonnegative upper bound, so the full ordered range fits.

The input is exactly 512 bytes: the unmodified 288-byte signed frame,
eight-byte `UPPIN001` snapshot tag, three LE64 height fields (freeze,
minimum observation, consuming height), and six raw 32-byte digests
ordered as above. The private receipt representation fixes the canary phase
and schema. The caller must supply the correct independent snapshot,
including the locked owner key and actual observation-body digest. Nothing
here discovers or authenticates the source of those expected values.

On successful binding and valid conditions the kernel writes one byte.
Bits 0–3 correspond respectively to adoption observed, costs complete,
independence reviewed, and window fresh. Other admitted condition values
clear the corresponding bits; an unrecognized code is refused.
Status 100 means malformed magic or extent, 102 short output, 110
receipt/snapshot mismatch, 111 invalid receipt time, and 112 malformed
conditions or reserved bytes. A refusal changes no loan. Success changes
only the first output byte.

The qualification composes native canary body, signed-record hash and
handoff, actual strict Ed25519, then this native check on the same signed
receipt bytes. It compares the combined result with the original pinned
`_receipt` method. Examples include an unpinned but genuinely signing
key, valid signatures over wrong attempt/body/context/plan/parent, both
timing boundaries, unqualified conditions, and a bad signature whose
binding and condition fields still pass. The test joins observations, not
an authentication token or host-supplied signature verdict. In isolation
this kernel says nothing about signature validity. No live chain or
durable attempt, signer lookup, phase transition, or adoption is implemented.

    python3 -B -m unittest -v hia.tests.test_upgrade_canary_receipt_binding
