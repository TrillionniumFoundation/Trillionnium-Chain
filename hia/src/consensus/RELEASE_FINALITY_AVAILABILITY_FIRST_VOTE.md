# Native first availability vote and strict signature

The `RLFL0001` ABI uses the exact original bundle, committee, and context
bytes. This native invocation extends the existing
[availability header phase](RELEASE_FINALITY_AVAILABILITY_HEADER_ORDER.md)
with the original first availability vote checks. It consumes no caller
assertions about successful prior phases, trusted identities, signer
membership or a signature verdict.

Once the availability certificate header and structural vote count pass,
the native owner opens only the first vote's semantics:

1. Check exact vote shape. Adapt the original nested body through the same
   availability body ordering as the enclosing body: shape, view integer,
   phase, context digest, statement digest, and zero view.
2. Compare the exact canonical nested and enclosing body values. Confirm
   the raw signer string against the already admitted, strictly ordered
   original committee roster. Body equality and membership failures are
   Vote=21. A first signer has no preceding signer to compare.
3. Decode the actual lowercase signature; validate the compressed public
   and `R` points, reject weak points and out-of-range scalar, and check the
   existing native strict Ed25519 equation. The SHA-512 challenge uses the
   actual encoded `R` and public key and **exact original canonical nested
   body** after the retained release domain, including its NUL byte. It does
   not synthesize a replacement JSON transcript. Failure is Signature=22.

A prefix failure does not publish. Success appends the exact 32 signer
bytes to the 424-byte header facts, for total output of 456 bytes. It
preserves the output suffix and uses the unchanged 17,088-byte caller
scratch extent. Private cryptographic memory is separate and released
inside the invocation. Wider comparisons use only the prior Selfhost
private input profile, not a changed permit or native compiler limit.

```bash
python -m unittest hia.tests.test_release_finality_availability_first_vote -v
```

The unchanged Rust public verifier and an original-helper prefix adapter
supply independent observations. They include real signatures on the
retained fixture, another actual member and its valid first-position
signature, malformed signature and member errors, and precedence cases in
which a bad first signature precedes a malformed later vote or a good first
signature is followed by a bad vote/order/commit. The initial canonical
load and structural header count still cover all original input syntax.
No later vote's body, signer order, or signature is validated by this stage.
A successful first vote is not a certificate verdict, a claim about the
origin of trust pins, or production Node activation.
