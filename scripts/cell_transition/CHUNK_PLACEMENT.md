# Whole-chunk placement across three local stores

This offline calculator uses two already approved versions and three
fixed, labelled stores. The caller may request two copies of each distinct
complete payload chunk, with each store holding strictly less than either
complete release. The placement is computed once for the union, including
all repeated positions across both versions. No data is moved.

Use Python 3.10 or later in this directory.

```python
from chunk_placement import allocate
p = allocate([3, 2, 2, 1], [0, 1, 2], [0, 1, 3], exact=True)
print(p.used, p.missing, p.withheld)
```

For verified TCV2 inputs, `keys, p = release_pair((wire_a, pin_a), (wire_b, pin_b))`
returns the ordered content keys and the allocation. The key includes byte
length and both payload identifiers. Supply metadata that has passed the
existing release and composition checks. A provider with index j stores
key i precisely when `p.missing[i] != j`. The three numbers in `p.used`
count payload bytes over the union. Each row in `p.withheld` counts the
absent unique bytes per store for one release. The caller must account
for metadata, indexes, transfer, staging, availability and readback separately.

## Feasibility for a pair

With two distinct copies in three stores, each chunk is omitted at exactly
one store. Either two stores therefore contain the whole union. Each release
must include all three omission labels to avoid residing entirely in any
one store. This is possible exactly when each release contains at least
three distinct keys.

To construct a placement, assign different labels to up to three common
keys. If there are fewer than three, each release has enough exclusive keys
to supply every missing label. Assign the remaining keys in decreasing
order of size to the store with the smallest sum of omitted bytes. This
takes O(N log N) comparisons after deduplicating the inputs, with N unique
keys. The argument applies to two releases. It makes no claim about a
third version or previously retained data outside this pair.

## Peak logical capacity

For union length T, total stored bytes equal 2T and peak load is T minus
the smallest omitted sum. The minimum possible peak is at least
ceil(2T/3). If this bound is reached, the default returns `optimal=True`.
Otherwise the default makes no optimality claim.

Use `exact=True` only for tiny inputs. The optional search maximizes the
smallest omitted sum. With current best B, improvement requires bringing
every omitted sum to at least B+1. A subtree can be skipped whenever the
sum of those deficits exceeds the remaining bytes. Store labels are
symmetric, so the search introduces them in first-use order. This removes
only global relabellings. Leaf candidates must include each omission
label in each release. Recursion depth is proportional to N and the
number of states can be exponential.

This layout concerns declared storage only. Any reader can fetch the
missing content if authorized, and a single operator can control several
stores. The calculator provides no confidentiality, independence or
live service guarantee. It uses whole chunks and differs from the
erasure-coded layout in [DOMAIN_PLAN.md](DOMAIN_PLAN.md). Changing
placement granularity changes directory overhead and invalidates
assumptions based solely on the number of complete files.

```sh
python3 -BO -m unittest test_chunk_placement
```
