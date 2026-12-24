# Native ordered Release Finality V2 bundle and statement prefix

The entry consumes the original immutable bundle, committee and context
bytes through the `RLFL0001` envelope. It composes exact native original
load order, full committee validation and
[trusted context binding](RELEASE_FINALITY_CONTEXT_ORDER.md) before looking
at the original bundle's semantic fields.

After those earlier phases the native module applies, in order:

1. Exact bundle shape (Shape=25), then equality of the canonical embedded
   context bytes with the exact canonical trusted context (Context=18).
   Full load admission makes canonical equality equivalent to raw equality.
2. Domain-separated SHA-256 of the exact trusted context bytes. Then exact
   statement shape, decoding its context digest, and comparison with the
   independently calculated ID (a valid wrong digest gives Statement=19).
3. Decode model, evaluation and availability digests; decode retention
   height with the trusted-context height as its minimum; decode state root;
   then accept exact JSON null or decode a next-committee digest. Reached
   invalid digest or integer keeps Digest=26 or Integer=16.
4. Calculate the statement value as SHA-256 of the original release domain
   prefix (including its NUL byte) and the exact canonical statement span.

Bytes are privately staged. Success publishes exactly 408 bytes; failure
publishes nothing and never changes caller output.

| Offset | Width | Value |
| --: | --: | --- |
| 0 | 168 | Existing trusted-context facts |
| 168 | 32 | Native trusted-context identity |
| 200 | 32 | Model digest |
| 232 | 32 | Evaluation digest |
| 264 | 32 | Availability digest |
| 296 | 8 | Retention height, u64 LE |
| 304 | 32 | State root digest |
| 336 | 8 | Next-committee presence, u64 LE (0 or 1) |
| 344 | 32 | Next-committee digest if present, all zero if absent |
| 376 | 32 | Native statement value identity |

The output suffix and scratch beyond 17,088 bytes are preserved. Any
resource or frame rejection is separate from the original semantic errors.
Actual larger envelopes use only the pre-existing private Selfhost extent;
Direct's public byte ABI remains subject to the 1 MiB bound.

```bash
python -m unittest hia.tests.test_release_finality_statement_order -v
```

The locked original public differential checks exact output and returned
prefix errors, including mixed errors, both representations of optional
next committee, both certificate fields left malformed after the prefix,
and large canonical input. The successful prefix is not a valid
certificate, trusted-source proof, model approval, or Node activation.
Availability and commit objects are present and canonically loaded but
their shape, votes and signatures are not decided here.
