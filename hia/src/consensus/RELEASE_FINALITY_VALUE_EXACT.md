# Exact Release Finality V2 value helpers

`release_finality_value_exact.hepta` supplies native equivalents of the retained
reader's `shape`, `number` and `hash` helpers, with the original **Shape=25,
Integer=16 and Digest=26** classifications. Its standalone entry first calls
the exact native `load` leaf on the original JSON bytes. Load failures keep
their original Size=23 or Canonical=24 priority over the requested value helper.

The original functions are in
`trillionnium/crates/trnm-pon-node/src/release_finality.rs`. The source and exact
Node dependency graph are copied unchanged into the differential executable;
the added Rust code only transports raw input, invokes those functions, and
observes successful values.

This is a value-access layer. A correct committee object shape does not imply
valid member keys or quorum; a decoded hash does not authenticate its source.
Neither this entry nor any shape success accepts a finality certificate.

## Raw input and operations

The public entry uses the existing three-loan signature:

```text
f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32
```

The input consists of ASCII `RLFJ0001`, an operation u64 LE at offset 8, a
minimum u64 LE at offset 16, and the complete original JSON value bytes from
offset 24. There is no expected classification or caller-provided accepted
value. The actual JSON payload retains the original 2 MiB limit.

| Operation | Original helper | Exact fields or value |
| ---: | --- | --- |
| 0 | Committee shape | `schema genesis epoch members fault_bound quorum` |
| 1 | Context shape | `profile genesis epoch committee height parent parent_model` |
| 2 | Bundle shape | `context statement availability commit` |
| 3 | Statement shape | `context model evaluation availability retention_height state_root next_committee` |
| 4 | Certificate/vote body shape | `context view phase value` |
| 5 | Certificate shape | `body votes` |
| 6 | Vote shape | `body signer signature` |
| 7 | Number | Actual unsigned integer, at least the supplied minimum and strictly below 2^63 |
| 8 | Hash | Actual JSON string containing exactly 64 lowercase hexadecimal digits |

The minimum applies only to operation 7; the other helpers do not use it.
Canonical floating numbers such as `1.0` remain floats and return Integer,
even when their mathematical value is integral. Wrong JSON types retain the
original helper's error. Escaped or noncanonical spelling first reaches the
original load classification rather than being normalized by the host.

## Native composition and successful values

The source reuses `rle_load`, `jv_parse`, and the retained finality helpers
`rfsj_literal`, `rfsj_number`, `rfsj_hash`, `rfsj_hex` and `rfsj_nibble`.
It introduces no alternate JSON or floating-point grammar. Known field names
are matched in canonical sorted order after complete load admission. Each
actual child value span is obtained by the native JSON kernel; no value is
reconstructed from the enclosing object.

Shape checks only the original object field set. Field values can have wrong
semantic types while the shape itself succeeds. On success, shape output is
an LE u64 field count followed by an LE u64 start and length for each field's
**actual JSON value**, ordered by field name. Offsets are relative to the raw
JSON payload, not to the 24-byte transport header. At most seven fields use
120 bytes. Number output is the original u64 in 8 bytes; hash output is the
original 32 decoded bytes.

Caller output must have at least 120 bytes and scratch at least 16,640 bytes.
The first 16,384 scratch bytes belong to the load/parser kernels. Result facts
are staged from offset 16,384 and copied to output only after complete success.
No refused call changes any output byte; the suffix beyond the successful
value is preserved. The input remains unchanged, and scratch beyond 16,640
bytes remains unchanged.

The payload owner is acquired and dropped within HIA. Local codes are kept
separate: 1 invalid transport, 2 insufficient output, 3 insufficient workspace,
4 allocation failure, and the load leaf's 5 internal normalization-contract
failure. None is presented as an original semantic classification.

The reusable `rjp_shape`, `rjp_number` and `rjp_hash` functions operate on a raw
value already admitted by native load and stage their result in the same
private workspace region. A composing owner must establish that precondition
itself; the standalone entry does so directly. No public accepted-load flag or
host verdict is an input to these functions.

## Qualification and remaining integration

```bash
python -m unittest hia.tests.test_release_finality_value_exact -v
```

The corpus checks all seven field sets, missing/extra/renamed keys, correct
shape with semantically incorrect values, actual retained finality objects,
non-object shapes, integer bounds and caller minima, canonical floats, every
position of malformed hash strings, Unicode/escapes, and load-before-helper
priority. Successful field spans and decoded values are compared byte-for-byte
with observations produced through the unchanged original functions.

Wide original 2 MiB and 2 MiB + 1 cases use the explicit existing Selfhost
private-input profile. Direct's public loan remains at most 1 MiB. These
profiles are recorded separately; the public compiler and worker bounds are
unchanged.

This completes the isolated original value helpers. Full verification still
requires their placement in the original committee, context, statement,
certificate and per-vote short-circuit order, with native cryptographic checks
between the appropriate fields. The already implemented three-load prefix
must precede those semantic checks. Whole-public-error equivalence, pin-source
authority, live Node integration and production activation are not claimed by
this component.
