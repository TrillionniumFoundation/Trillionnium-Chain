# Differential: raw PQ envelope to complete unverified TPQ1 preflight

This qualification joins the native [outer envelope](PQ_OUTER_ENVELOPE.md)
and the existing [streaming HIA TPQ1 preflight](../crypto/pq_frame.hepta).
It does not install a network receive path or change the original Node's
admission, reservation, verification, or JSON parse order. The test never
loads or creates a signing key and does not interpret a structurally accepted
signature as mathematically valid.

The harness gives the outer decoder the caller-selected profile and raw
envelope. On structural success it uses the admitted payload extent and fixed
frame coordinates to forward precisely the inner signed frame and payload.
The purpose, network, owner context, signer key ID, generation, sequence,
expiry and current time are independently supplied fixture expectations,
not reconstructed from the packet. Rejected outer envelopes are not forwarded.
This is a qualification composition; it does not map Rust or HIA user
configuration into a production trust decision.

The existing `TRNMPQF1` private HIA interface checks the frame at begin
(operation 4), consumes the exact payload bytes through SHA-384 updates
(operation 2), and reads the resulting commitment before checking the
signature-size field at finalization (operation 3). Success returns a
copy of the signed frame plus the two output lengths. It does not return
language-level borrows. The exact retained Rust entry
`trnm_protocol::pq_frame::preflight_unverified` is linked as an actual
offline, locked workspace library. The Rust fixture measures and reports
both returned borrowed offsets and contents; the HIA test compares both
ranges and the copied frame byte-for-byte. Offset 0 is the 176-byte unsigned
statement and offset 178 is the 3,309-byte unverified signature; the two
length bytes at offsets 176–177 belong to neither Rust span.

The differential uses both pinned machine-code emitters for all six
profile/direction selectors, separately configured context and identity,
generation/sequence/expiry, exact-expiry acceptance, mismatched payload,
signature-size errors, and mixed failures proving refusal precedence.
It exercises empty and multi-chunk payloads, checks input and output canaries,
and checks terminal scratch clearing. The test does not claim maximum
payload-bound qualification, TCP/TLS, signature verification, or production
request/response dispatch. The previously qualified outer size boundary
remains separate.

Run with the pinned HIA native compiler and Rust 1.95 on `PATH`, and a
populated offline Cargo dependency cache:

```sh
python3 -B -m unittest -v hia.tests.test_pq_outer_preflight
```
