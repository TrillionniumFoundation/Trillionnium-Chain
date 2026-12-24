# Exact Release Finality V2 load classifications

`release_finality_load_exact.hepta` implements the retained Rust reader's
**single-document `load` boundary**: raw size, complete JSON parsing,
last-key-wins canonical value, retained ASCII strings and keys, canonical
output size, and exact byte round trip. It returns the original `Size` (23)
or `Canonical` (24) classification. Success means only that these raw bytes
are an admissible canonical JSON document. It does not establish a committee,
context, statement, certificate, signature, pin source, or activation right.

The original is `trillionnium/crates/trnm-pon-node/src/release_finality.rs`.
Its `verify_certificate` loads **bundle, committee, then trusted context**
before any Shape or semantic check. The new leaf isolates one load; it does
not yet claim equivalence for that whole public verifier or its later errors.
The published raw and files interfaces are unchanged.

## Exact ordering and native reuse

The leaf checks the original 2,097,152-byte raw limit before parsing. It then
calls the existing `jv_parse` kernel on the whole immutable document. Invalid
syntax, invalid UTF-8/surrogates, nonfinite parsed numbers, and the locked
Serde recursion boundary are therefore handled before object normalization.
No discarded duplicate subtree can hide a parse error.

An already canonical, wholly ASCII input needs no allocation. Other valid
JSON passes through a native measurement over its parsed tokens. This reuses
`jv_string`, `jv_scalar`, `jv_key_order`, `jn_parse`, and `json_short_escape`.
The measurement does not define an alternative JSON grammar or float format.
It tracks every object independently and merges decoded-equal keys by their
last occurrence. Full decoded-key comparison resolves hash collisions. Only
the final retained values contribute to normalized length and the ASCII
requirement. Array values retain their original order.

The measurement does not need to reproduce canonical object sorting: ordering
cannot change the final encoded length or whether a retained value contains
non-ASCII text. The existing canonical flag supplies the exact-round-trip
condition. Final classification is:

1. Any retained non-ASCII string or object key: Canonical.
2. Otherwise, normalized encoded length above 2 MiB: Size.
3. Otherwise, bytes that differ from canonical encoding: Canonical.

The length check is never performed before the retained-ASCII result. For
example a large array of `-0` values expands and can return Size, but a later
retained Unicode value changes that result to Canonical. Conversely an earlier
Unicode value overwritten by a duplicate key cannot suppress Size. The keys
`"a"` and `"\u0061"` are compared by decoded characters.

## ABI and resource ownership

The leaf's ordinary entry is:

```text
f0(raw: readbuf, output: mutbuf, scratch: mutbuf) -> u32
```

Output must have at least 8 bytes and scratch at least 16,384 bytes. Only
success writes the raw document length as a little-endian u64 to output;
its suffix and every refused output remain unchanged. Scratch is workspace,
not a public verdict or accepted-state record.

The normalization arena is allocated and dropped inside HIA. Its capacity is
derived from actual bounded raw length. Each object member requires at least
five source bytes after accounting for delimiters, so `floor(n/5)+1` entries
are sufficient; duplicate keys reuse an entry. The open-address table has at
least twice that capacity. Each collision is checked against full decoded keys,
and probing has a finite table-size bound. The largest allocation is
35,232,256 bytes at the original 2 MiB input cap. The fast canonical ASCII
path allocates no normalization arena.

Local transport/resource refusals are separate from original classifications:
2 insufficient output, 3 insufficient scratch, 4 allocation failure, and 5 an
internal normalization contract failure. No such refusal is relabeled as an
original semantic error. Complete successful allocation and correct callers
are the normal differential profile, as with the existing native components.

## Full-size use without increasing the public loan bound

`release_finality_load_segments.hepta` is a distinct native adapter:

```text
f0(first: readbuf, second: mutbuf, third: mutbuf) -> u32
```

Every public input loan remains at most 1 MiB. HIA checks these bounds before
checked length addition, then applies the original aggregate 2 MiB limit.
A larger total returns Size. Otherwise HIA allocates one exact raw owner,
copies the three original byte sequences in order, allocates private scratch,
and calls `rle_load` on that owner. The caller supplies no typed JSON, identity, class, or acceptance
result. Empty segments and splits inside a UTF-8 sequence or JSON escape have
no special interpretation: the one concatenated raw document is parsed.

This adapter permits real 2 MiB and 2 MiB + 1 classification tests on both
Selfhost and Direct while preserving the public 1 MiB bound on each loan.
It uses the exact existing Selfhost three-loan entry profile. The second and
third loans are mutable at that ABI, but no input byte is changed: all copies
write into a new private owner. This adapter returns only the load status and
has no separate output payload. It does not change the existing worker or
compiler bounds. Allocation failure drops every acquired owner and leaves
all three public byte sequences unchanged.

## Qualification and remaining integration

`hia.tests.test_release_finality_load_exact` calls the unchanged original Rust
`load` through a transport-only adapter compiled with the exact original Node
dependency graph. Cases include real release bytes, canonical floats and
integers, ASCII escapes, duplicate/decoded-equal keys, retained and discarded
Unicode subtrees, the 127/128 nesting boundary, true 2 MiB limits, and inputs
whose normalization expands beyond the original limit. The segmented entry
also receives every byte split of representative UTF-8 and escaped strings.

The test process retains the original fixture worker's public limits. Its
development attempts exposed test-harness refusals (a timeout above
60 seconds, then a raw loan above the default 1 MiB fixture extent) and the
Selfhost three-loan entry requirement. These refusals were not counted as
native comparisons. The segmented HIA adapter uses the existing exact entry
profile without a C normalization path or altered public gate.

Whole-verifier error ordering still requires native composition of all three
loads and the later Shape, Digest, Integer, committee/context/statement,
certificate, vote, and signature checks in their original short-circuit order.
This leaf alone does not close that integration or any live Node authority.
