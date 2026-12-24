# Native canary receipt signing transcript

This private HIA kernel constructs the exact canonical canary receipt record
and hashes its signing message from typed record fields. Only the canary
phase and the original `pon-continuous-upgrade-owner-receipt-v1` schema are
implemented. It consumes neither caller-supplied JSON nor a signing digest.

The exact 224-byte `UPRECR01` frame is an eight-byte magic, then receipt
height and expiration (LE64, each bounded to 0–2^63−1), four one-byte
condition codes in order adoption, cost, independence, window, four zero
reserved bytes, and six raw 32-byte digests: attempt, observation body,
context, parent, frozen plan, and signer. The condition vocabulary matches
the original: 1 reviewed, 2 fresh, 3 complete, 4 observed,
5 not-applicable, 6 unknown, 7 revoked, and 8 conflict. All values can be
serialized, including nonqualifying combinations; the original owner
rather than this serializer judges qualification. The kernel does not
compare heights, pin the signer, or decide whether an attempt is current.

The sorted nested conditions, fixed phase and schema, lowercase hexadecimal,
and minimal decimal representations produce the original exact canonical
bytes. The signing digest is
`SHA256("TRNM-PON1\0" || LE16(32) || "continuous-upgrade-owner-sign-v1" ||
LE32(record_length) || canonical_record)`. Output requires 747 bytes and
consists of `LE64(record_length) || signing_digest || canonical_record`.
The kernel writes only this output prefix. Scratch requires 132,256 bytes,
and capacity failures (102), malformed frame (100), and invalid domain
(106) leave both mutable loans unchanged. An unexpected SHA failure (109)
publishes no output. The input always remains unchanged.

For the strict verifier handoff, change the magic to `UPSIGR01` and append
the original raw 64-byte signature (exact extent 288). Output then
requires only 128 bytes and contains the same signer encoded in the
canonical record, the supplied signature, and the native-derived signing
digest, in that order. The two magic/length combinations are not
interchangeable. Extra output bytes remain unchanged in either mode.
The `UPRCPT01` mode serializes and commits the entire receipt for
[canary event values](UPGRADE_CANARY_EVENT_VALUE.md).

The same exact native canary body commitment feeds the corresponding
native record kernel in both standard backends. The actual formal owner
fixture signs and verifies all eight records. The tests change each
typed record field individually (including a newly computed native body
digest); both native signing transcripts match the corresponding original
bytes, and the unchanged original signature refuses each altered
transcript. The strict Ed25519 qualification forwards the actual native
handoff unchanged to the original native verifier, with no host digest
or host verdict. It compares acceptance against the formal strict
verifier, including valid signatures with unknown conditions or
unpinned signing keys, a changed canary body, wrong attempt/key,
altered signature, out-of-range scalar, and weak/noncanonical points.
The original policy rejects an unpinned signer or unknown condition
even when strict verification succeeds. This is a private value
qualification, not an external signer/attempt pin, phase transition,
durable authority, or adoption decision.

    python3 -B -m unittest -v hia.tests.test_upgrade_canary_signing_record hia.tests.test_upgrade_canary_signature_value
