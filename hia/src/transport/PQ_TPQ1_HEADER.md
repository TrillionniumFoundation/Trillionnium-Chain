# Nested TPQ1 header classification

[`pq_tpq1_header.hepta`](pq_tpq1_header.hepta) is a private, read-only
classification of the first three checks in the
[original TPQ1 Rust preflight](../../../trillionnium/crates/trnm-protocol/src/pq_frame.rs).
Its differential passes the signed-frame slice only after the distinct
[PQ outer-envelope](PQ_OUTER_ENVELOPE.md) result succeeds. It does not change
the original Node's parse or authentication order or add a production route.

The qualification entry is `f0(input:readbuf, output:mutbuf, scratch:mutbuf) -> u32`.
Input is one independently selected expected purpose byte, then exactly
3,487 bytes of signed TPQ1 frame. The original network peer-purpose selector
is 6. The borrowed spans must be live and disjoint. The entry does not write
to any span, including on success.

| Check order | Code | Meaning |
| ---: | ---: | --- |
| 1 | 110 | Incorrect input extent (including the private purpose byte) |
| 2 | 111 | Frame does not start with `TPQ1`, version 1, algorithm 0x65 |
| 3 | 112 | Frame purpose outside 1–6, different from independently expected purpose, or reserved byte is nonzero |
| 4 | 0 | The header classification passed |

The result says nothing about the remaining frame, even its signature-size
field. The original preflight continues to check caller-pinned context and
identity, nonzero/matching generation, sequence and expiry, freshness, payload
commitment and signature size. The actual verifier, transport admission and
durable attempt reservation remain with the original Node. In particular,
the Node verifies a signed frame before interpreting or checking the canonical
JSON request/response. This classifier must not cause those checks or any
authentication side effects to be reordered. It establishes no TLS or
cryptographic authority and cannot create an authenticated token.

The differential compiles the retained exact Rust constants and initial
guard statements up to the context check, ending the adapter there. It also
runs the already-qualified retained Rust outer decoder and magic selection.
Both pinned HIA emitters run the two native components sequentially on all
six profile/direction selectors, mixed outer/inner failures, valid boundaries,
wrong purpose and reserved bytes, frame shape, and buffer canaries. The
result is staged differential evidence, not a live protocol stack.

```sh
python3 -B -m unittest -v hia.tests.test_pq_outer_envelope hia.tests.test_pq_tpq1_header
```
