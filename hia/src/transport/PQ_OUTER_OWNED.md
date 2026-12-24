# Selected PQ envelope to the genuine owned verifier

The differential composes the previously qualified
[PQ envelope](PQ_OUTER_ENVELOPE.md), the existing
[unverified TPQ1 preflight](PQ_OUTER_PREFLIGHT.md) and the installed-format
[HIA-owned public PQ verifier](../../platform/pq_auth/README.md). The test
does not install an owner or socket route. It has one Rust reference for
outer framing and a separate, actual locked Rust `PqNativeVerifier::verify`
reference for strict public-key and authenticated-frame observations.

The isolated original Rust issuer generates a temporary test key with the
existing zeroizing original signing API, as in release PQ qualification. No
private material crosses the subprocess boundary, enters HIA or is retained.
Only the public SPKI, its independently provisioned key ID and legitimate
signed TPQ1 frames are returned to the harness. The caller configures a
separate expectation context for each of the six profile/direction
selectors. These fixtures are not production identity or channel bindings.

On each successful outer result, the test supplies the same selected raw
signed frame and exact, admitted payload to the unchanged owned public
`verify_frame` call. It neither substitutes a detached preflight result nor
uses that result to authorize the call. The existing public API checks the
raw frame, independently supplied pins, exact signed statement and
Pure ML-DSA-65 signature. The additional separately running preflight is
a side observation on the same bytes only. Rejected envelopes are never
forwarded. The reference and native paths must agree on both authenticated
statement and signer key ID, or on the original error code and detail.

The two pinned emitters independently qualify the envelope and side
preflight. The owned verifier is built and executed by its unchanged
pinned self-host build path, not by a second direct owned-provider build.
The test covers all six outer selectors, an independently wrong pin,
caller-context mismatch, expiry before commitment, changed payload,
signature-size refusal, mathematical signature refusal and a subsequent
verification on the same owned public verifier. There are no TLS, transport
admission, Node replay or budget side effects, and no authorized application
request or response. No production networking or deployment is enabled.

With Rust 1.95, the pinned HIA compiler and a populated offline Cargo cache:

```sh
python3 -B -m unittest -v hia.tests.test_pq_outer_owned
```
