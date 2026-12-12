# Native canary owner-receipt body identity

The original formal policy signs a record whose `body` field commits to a
canonical canary observation. The private HIA kernel emits those canonical
JSON bytes and their exact receipt body digest from typed observation fields.
The kernel does not take the digest, a JSON template, or a signature as input.

Its 176-byte `UPBODY01` input contains the eight-byte tag; five LE64 fields
(observed height, signed gain numerator, positive gain denominator, safety
failure count, use count); and four raw 32-byte digests (candidate, consumer
control, operation, canary window). These are the observation's fields only.
An integer must fit the original domain, and gain must be reduced. It does
not consume a height or decide whether it is in the current canary window.

It emits compact ASCII JSON in the original lexicographic key order:
`candidate`, `consumer_control`, `height`, `net_gain`, `operation`,
`safety_failures`, `uses`, `window`. Digests are lowercase hexadecimal,
integers are minimal decimal, and the gain is a JSON array of two integers.
The longest conservatively allocated body is 427 bytes. Native SHA-256
consumes `TRNM-PON1\0 || LE16(26) || continuous-upgrade-body-v1 || LE32(len) ||
canonical_bytes`. The caller supplies at least 132,256 scratch bytes and
467 output bytes. Success outputs `LE64(len) || digest || canonical_bytes`
without modifying output suffix or input. Status 100 means bad frame, 102
insufficient capacity, and 106 numeric domain or unreduced gain; all leave
both mutable loans unchanged. Unexpected SHA failure returns 109 without
publishing output. Scratch is private and may change after validation.

Both backends compare exact bytes and digest with genuine signed owner-receipt
fixtures from the pinned original policy. Varying an observation field while
retaining the old signed record changes the committed digest. The fixtures
use an inert key; no live operation or actual receipt acceptance is inferred.
The original record schema, signed message, signature verification, record
context and freshness, and durable attempt/adoption remain separate gates.

    python3 -B -m unittest -v hia.tests.test_upgrade_canary_body
