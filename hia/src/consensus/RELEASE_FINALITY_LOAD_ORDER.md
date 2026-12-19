# Native ordered Release Finality V2 loads

`release_finality_load_order.hepta` composes the exact single-document
[load leaf](RELEASE_FINALITY_LOAD_EXACT.md) in the retained public verifier's
order: **bundle, committee, trusted context**. Every document is an original
immutable byte span. All three loads must succeed before this stage publishes
its 24-byte lengths record. This stage does not perform Shape or semantic
verification and its status zero is not certificate acceptance.

The original reader is
`trillionnium/crates/trnm-pon-node/src/release_finality.rs::verify_certificate`.
It performs these three loads before any committee Shape, schema, key, quorum,
context or certificate check. A later document's load error therefore takes
precedence over an earlier document's semantic error; an earlier document's
Canonical error takes precedence over a later document's Size error.

## Explicit raw transport

The entry has the existing `f0(readbuf, mutbuf, mutbuf) -> u32` profile. Its
read-only input is:

| Offset | Width | Value |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFL0001` |
| 8 | 8 | Actual bundle byte length `b`, u64 LE |
| 16 | 8 | Actual committee byte length `m`, u64 LE |
| 24 | 8 | Actual trusted context byte length `c`, u64 LE |
| 32 | `b` | Original bundle bytes |
| `32+b` | `m` | Original committee bytes |
| `32+b+m` | `c` | Original trusted context bytes |

The envelope must have the exact stated length, with no missing or trailing
byte. Its local transport bound is 6,291,491 bytes, enough for three documents
at the original 2 MiB + 1 boundary. Individual length words are first bounded
by the actual payload extent, making their subsequent checked additions safe.
These framing checks do not parse or classify any document.

A crucial distinction is that the owner does **not** apply all three original
2 MiB checks at envelope admission. It checks a document's original limit only
when that document reaches the head of the original load sequence. For example,
an invalid bundle followed by an oversized committee returns Canonical rather
than prematurely returning the committee's Size error.

Each reached, bounded, nonempty span is copied into one exact HIA-owned buffer
and passed to `rle_load`. The owner is dropped before proceeding to the next
span. Empty bytes return the original Canonical error; an oversized reached
span returns Size before allocating or parsing. A malformed span cannot borrow
a missing final byte from the adjacent document. There is no host JSON
projection, host error decision or caller-supplied successful-load token.

## Results and capacities

Output must be at least 24 bytes and scratch at least 16,384 bytes. After all
three loads succeed, output receives the three original lengths in bundle,
committee, context order. Its suffix is preserved. Any failure leaves the
entire output unchanged; scratch is explicitly working memory.

Original classes are Size=23 and Canonical=24. Local transport/resource codes
remain separate: 1 invalid frame/span, 2 short output, 3 short scratch,
4 allocation failure, and the load leaf's 5 internal normalization contract
failure. Neither local failures nor load success are relabeled as an original
committee/context/certificate verdict.

The Direct public byte-ABI retains its 1 MiB input-loan bound. Selfhost wide
qualification explicitly opts into the existing private input-extent profile
with maximum 6,291,491 bytes, without enlarging output or scratch loans.
Selfhost full-envelope results are reported separately from Direct's bounded
public-envelope comparisons. The underlying single-document segmented leaf
has separately exercised full 2 MiB documents on both native emitters.

## Differential qualification

Run:

```bash
python -m unittest hia.tests.test_release_finality_load_order -v
```

The transport-only Rust adapter calls the unchanged original `load` functions
in public order and independently calls the unchanged `verify_certificate` on
the same three raw slices. Every observed load error must also be the public
verifier's exact error. Cases where every load succeeds but public verification
rejects are retained explicitly: they demonstrate this stage's boundary.

The corpus combines independently malformed, noncanonical, canonical-wrong-
shape and valid documents, including multiple simultaneous errors. It covers
later load errors before earlier semantic failures, empty documents, attempted
cross-document tail borrowing, and perturbed adjacent span boundaries. Wide
Selfhost cases include actual 2 MiB documents, three simultaneous 2 MiB files,
2 MiB + 1 reached and unreached documents, and canonical-expansion Size errors
combined with other documents' Canonical errors.

This closes the original three-load ordering stage. Exact Shape, Integer,
Digest and the later semantic/cryptographic short-circuit order remain a
separate native composition task. Independently trusted pin provenance, live
Node integration, durable recovery and activation are unchanged boundaries.
