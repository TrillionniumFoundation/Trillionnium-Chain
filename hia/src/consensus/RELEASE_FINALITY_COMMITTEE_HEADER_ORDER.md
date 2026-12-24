# Native ordered Release Finality V2 committee header

This component composes the exact [three-document loader](RELEASE_FINALITY_LOAD_ORDER.md)
and the [native shape and value helpers](RELEASE_FINALITY_VALUE_EXACT.md). It
accepts an immutable `RLFL0001` envelope with the original bundle, trusted
committee, and trusted context byte spans, in the same format as the load
stage. No host preparse, accepted-load token, supplied key verdict, or
classification is part of the invocation.

After all three original loads succeed, the HIA entry applies the first
committee checks of the retained `verify_certificate` in order:

1. Exact committee object field set (Shape = 25).
2. Exact schema string `trnm-release-committee-v2` (Committee = 17).
3. Decode genesis (Digest = 26).
4. Decode epoch, then fault bound, then quorum (Integer = 16). The minimum
   quorum is one; all three integers are strictly less than 2^63.

Load failures keep their original Size = 23 or Canonical = 24 ahead of
committee header errors. The owner copies the native length record into
private temporary storage and copies the committee span only after native
load success. The shape helper records the field offsets relative to that
exact owned span; the downstream hash and integer helpers must consume the
entire recorded field value. No separate parser normalizes any input.

On header success, output receives 56 bytes: genesis (32 bytes), epoch,
fault bound, and quorum (three u64 LE words). Caller output needs 56 bytes
and scratch needs 16,568 bytes. The original output remains entirely
unchanged on failure; success leaves the suffix untouched. Scratch beyond
16,568 bytes is untouched. Local transport/resource errors 1–5 are not
reported as retained Rust semantic codes.

Run the unmodified original Rust public verifier and isolated original
helper prefix against both HIA native emitters:

```bash
python -m unittest hia.tests.test_release_finality_committee_header_order -v
```

The corpus compares load/header precedence under combined errors and
successful header bytes. It verifies values and publication non-effects,
including a correct header with an invalid roster and a correct header with
a later invalid context. Actual large envelopes are separately tested
through the existing explicit Selfhost input extent; Direct retains its
1 MiB input-loan cap.

A successful header is **not** acceptance of a committee or certificate.
The original order proceeds to members array/length, then each member
digest, key and strict ordering, then quorum arithmetic, before context,
statement and cryptographic phases. That residual native composition, the
trusted sources, and the shipped Node integration remain separate gates.
