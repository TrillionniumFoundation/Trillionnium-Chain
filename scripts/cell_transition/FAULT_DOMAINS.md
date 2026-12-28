# Conditional RS(6,4) capacity across a TCV2 release

The existing Rust [placement evaluator](../../trillionnium/crates/trnm-data-availability/src/cell/placement.rs)
checks typed provider events for one chunk. This offline companion uses the same
six erasure indices across every TCM1 chunk position of a pinned TCV2 release.
It adds per-domain encoded byte totals, a failing placement witness per deficient
chunk, and a separate exhaustive minimum-placement calculation.

## Reproduce from the repository root

```sh
python3 scripts/cell_transition/fault_domains.py
python3 -m unittest discover -s scripts/cell_transition -p 'test_fault_domains.py' -v
python3 -m unittest discover -s scripts/cell_transition -v
```

These commands require Python 3.10 or newer and the repository's existing
[TCV2 fixture](../../formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json).
No network, external packages or hardware acceleration are used.

## Inputs and outputs

Use the same owner-admitted wire and 64-byte pin as in [Window](README.md).
For a three-domain example, call `plan = plan_three(wire, pin, 2)` and then
`report = audit_release(wire, pin, plan, capacities, 2)`. The capacities
mapping gives each domain A, B, C its own byte allowance. Custom plans can
use 1 to 16 named domains. Each placement key is a pair of raw TCM1 ID and
zero-based chunk ordinal. Its value maps each domain name to a tuple of
distinct indices in 0 to 5. The same index may occur in different domains.
A missing key has zero available rows. Unknown keys or domains are refused.

For each chunk the evaluator checks every subset of 0 to f unavailable domains,
where 0 ≤ f ≤ 2 and f is smaller than the number of domains. This models the
failure-domain axis only. The native evaluator additionally supports whole
copies and mixed operator, administrator and failure-domain events.
The release is bounded at 65,536 chunk positions, following
[recoverability.rs](../../trillionnium/crates/trnm-data-availability/src/cell/recoverability.rs).

- `recoverable` requires at least four **different** surviving indices for
  every chunk under every declared loss. The test verifies all 15 four-row
  minors of the [native generator](../../trillionnium/crates/trnm-data-availability/src/cell/erasure.rs)
  over its specified field and the existing four-byte parity example.
- `plan_fits` also requires all six indices at baseline and enough space for
  all placements in every domain. A domain's budget covers its initial CRS1
  records. It excludes filesystem overhead, repair, rebalancing and renewal.
- `six_slot_shape` checks exactly one copy of each of the six indices per
  chunk. This says nothing about provider identity or production admission.
  Cross-domain replicas require a different physical binding from the current
  six-slot CRR2/CRG2 profile, as the [capacity contract](../../docs/development/specs/pon/CELL_STORAGE_CAPACITY_V2.md)
  explains.

The encoded CRS1 record occupies 81 + ceil(L/4) bytes for source length L.
The header binds both TCM1 ID and ordinal. Equal local payloads at different
positions therefore still incur separate record charges. The shared fixture
contains four members, each with chunks of 16,384, 16,384 and 1 byte.

| Allowed loss | A | B | C | Placements per chunk | Encoded bytes per domain | Total encoded bytes |
|---|---|---|---|---:|---:|---:|
| Any one domain | 0,1 | 2,3 | 4,5 | 6 | 67,488 | 202,464 |
| Any two domains | 0,1,2,3 | 0,1,4,5 | 2,3,4,5 | 12 | 134,976 | 404,928 |

The second layout matches the [Rust placement test](../../trillionnium/crates/trnm-data-availability/src/cell/placement/tests.rs).
The Python tests independently remove each of the 144 placements across the
12 fixture positions. Every such change leaves one chunk short of a fourth
distinct index under one specified pair of domain losses.

## Minimality and exhaustive check

Suppose P physical placements are spread across d domains and recovery
requires k distinct indices. Each placement survives in C(d−1, f) of the
C(d, f) possible losses of exactly f domains. Counting surviving copies gives

P · C(d−1, f) ≥ k · C(d, f), hence P ≥ ceil(dk / (d−f)).

This lower bound alone cannot certify distinct indices. For three domains and
k = 4, the table gives constructions attaining the bounds 6 and 12. For
f = 2 every domain must be sufficient alone. For f = 1 any two domains in
the first row jointly hold four distinct indices.

The independent enumeration visits all 2^18 labelled domain/index incidence
matrices. Requiring all six indices present initially, it counts 103,018
feasible one-loss layouts, including 90 at the minimum, and 9,367 feasible
two-loss layouts, including 2,640 at the minimum. These counts assume no
per-domain storage limit. Any smaller loss set leaves a superset of the
surviving indices for some size-f loss set, so checking exactly f losses is
sufficient for this independent count.

All conclusions assume correct, available shares within surviving domains.
The projection neither fetches nor reconstructs them. The native owner must
check actual CRS1 headers, shard values, codeword consistency, full payloads
and provider evidence. Independent operation, durability, latency, payment
and execution permission remain separate qualification requirements.
