# Updating a grouped release through individual Cell transfers

When one middle component changed in a six-component group, the receiver
fetched 1,312 application response bytes instead of 15,796 with the
[previous group method](../repack_release_v1/README.md). The target release
ID was identical. For sixteen changed components this method took twice
as many connections. Charging for separate directory lookups can erase
the byte advantage.

## What was checked

The experiment adds a [test client](component.rs) in a disposable export.
It uses three provider stores and one receiver. The provider stores
contain only changed components, each replicated on two stores. The
publisher directory is closed and deleted before any peer starts. One
provider is omitted in turn, and the other two serve the original
[configured-peer protocol](../../../trillionnium/crates/trnm-data-availability/src/cell/network.rs)
over loopback. With four or sixteen changes neither available store
contains every change. Both contribute data for every omission in these
cases. With one change either of its two holders suffices.

The receiver begins with a verified copy of the previous release. An
external caller supplies its order, the new width, the exact target TCR1
and a 32-byte digest of the ordered target image. The TCR1 identifier
alone does not encode this order. An index suggests a sorted sequence
of positions and individual TCM1 identifiers. The test checks each
component's parent, layout, length, manifest and chunk. It substitutes
the retrieved bytes in the old image and checks the full ordered image
digest. Next it regenerates the complete target manifests and requires
equality of the resulting TCR1 to the pin before writing the target
groups. Presenting the previous image for that step fails and leaves
the initial cache accounting unchanged. Fetched donor objects themselves
are cached during retrieval. There is no transaction across cache writes.

The 124,096-byte image comprises sixteen synthetic triples of lengths
3,644, 1,028 and 3,084. Replace the middle component of the first k
triples. For zero-based i, the component goes to i mod 3 and (i+1) mod 3.
Removing any one store leaves at least one copy of each component.
Their destination intervals are pairwise disjoint and all bytes outside
these intervals agree with the prior version. Substitution therefore
recovers the exact test image regardless of which holder is used. The
old and new releases are both reread after the peers stop and the
receiver reopens. This argument requires the old image, its correct
order, complete change information and reachable surviving replicas.
It gives no liveness guarantee under churn.

## Results

The [first run](observed.jsonl) covers three old widths, three new widths,
three change counts and three missing stores. The [repeat](repeat.jsonl)
passed the complete release library suite with 944 passed, zero failed,
zero ignored. All 81 rows match across runs except for clocks. These
were measured on one Linux host on top of
`116fc00e8c4159bd0b742b54709bb2676f8b22e9` with Rust 1.95.0. The full
test log SHA-256 was
`db68f5bd9978e58ca851c91a630f7b215637a51388652629bb18fb02836f4ae8`.
The first version passed strict Clippy. The separate
[reader](transfer.py) generates the expected set, image, component IDs,
holder counts, supplier choices, cache keys and transfer counters.

The group columns use the previous measured warm-client results at
k = 1 and 16. At k = 4 the group columns are predictions only. All
component columns were measured. Each row applies to all old widths.
Counts refer to the update only. They exclude the initial download.

| New width | k | Group connections | Group response bytes | Component connections | Component response bytes | Extra logical cache bytes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 2 | 1,312 | 2 | 1,312 | 0 |
| 1 | 4 | 8 | 5,248 | 8 | 5,248 | 0 |
| 1 | 16 | 32 | 20,992 | 32 | 20,992 | 0 |
| 3 | 1 | 2 | 8,040 | 2 | 1,312 | 1,358 |
| 3 | 4 | 8 | 32,160 | 8 | 5,248 | 5,432 |
| 3 | 16 | 32 | 128,640 | 32 | 20,992 | 21,728 |
| 6 | 1 | 2 | 15,796 | 2 | 1,312 | 1,358 |
| 6 | 4 | 4 | 31,592 | 8 | 5,248 | 5,432 |
| 6 | 16 | 16 | 126,368 | 32 | 20,992 | 21,728 |

Each component contributes 1,028 payload bytes, 266 manifest bytes and
two 9-byte response headers. A distinct cached component costs the payload
and manifest plus two 32-byte keys. At width one those objects coincide
with the target. Local median acquisition times for k = 1, 4, 16 were
12.01, 42.05, 148.88 ms initially and 12.02, 39.33, 150.16 ms on repeat.
The clock includes reading the old image, fetching, reassembly and
verification. It excludes setup, the offline reread and provider lookup.
The observations do not estimate WAN throughput.

## Conditional cost with directory service

Consider separate single-record directory queries with the sizes from
[the discovery study](../discovery_cost_v1/README.md). For d directories,
assume a 7,257-byte lookup per needed manifest per directory and two
additional 10,597-byte announcements per changed component per directory.
Assume both methods obtain the same target catalog, and the component
method also receives 32 bytes for the ordered pin and 33k bytes of
unframed index. Each requested object adds 37 request bytes. The model
leaves ordinary target announcements fixed. It is deliberately redundant
at width one where direct reuse suffices.

Let G be group response bytes and g the number of changed groups, k for
widths one and three and ceil(k / 2) for six in this placement. For n
readers the component method saves application bytes exactly when

```text
M = G - 1312 k - 32 - 33 k - (74 + 7257 d) (k - g)
n M > 2 × 10597 d k
```

A positive M implies a first winning integer n of floor(21194 d k / M)
+ 1. Otherwise there is no strict saving. For width six and one change,
the threshold is two readers with one directory or six with four.
For width six and four or sixteen changes it is eight readers with one
directory and unreachable with four. For width three the corresponding
thresholds are four and thirteen. This is a scenario, with no measurement
of a two-record lookup, retries, leases, framing of the index, authority
distribution, WAN headers or the cost of building donor objects.
A shared lookup for a verified batch is worth measuring separately.

## Reproduction and scope

Run `bash scripts/experiments/component_transfer_v1/run.sh` as a
non-root user in a clean Linux checkout. Run `python3 -OB test_transfer.py`
and `python3 -OB transfer.py` here to check both retained runs and
the cost calculation offline. The experiment uses a known local address
list, homogeneous fixtures and a trusted target from the caller. It
does not implement a signed release map, public discovery, independent
operators, automatic promotion, recovery from two losses or serving a
model in the Hepta runtime.
