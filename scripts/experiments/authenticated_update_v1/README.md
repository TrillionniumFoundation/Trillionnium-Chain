# Two authenticated advertisements per update object

Changing sixteen of the 48 components of an installed image gave a
first-read response of **48,914 bytes** when the changes were grouped
by their two holders. Fetching the affected full groups took 210,672
bytes. Fetching one object per change took 189,600. All three readings
include one directory lookup per requested object. With four changes
the answer depends on whether one counts just the first read or also
the announcements and the next cached read.

The [previous transfer experiment](../component_transfer_v1/README.md)
tested each provider omission with known addresses. This test runs the
actual [authenticated V3 directory and materializer](../../../trillionnium/crates/trnm-data-availability/src/cell/discovery/pq/auth.rs)
with both advertised endpoints available. The directory returns two
signed records. Its measured response differs from the single-record
scenario in the previous study. These experiments have different scopes.

## Experiment

The receiver holds a complete 124,096-byte synthetic image, partitioned
into eight groups of six components. Each group comprises two triples
of 3,644, 1,028 and 3,084 bytes. The first k triples have a new middle
component. A separate test producer builds the target TCR1, supplies
its pin and an ordered image digest, and removes its database before
network service begins. Each arm uses the same target and a fresh receiver.

* **Group** transfers each affected 15,512-byte target group.
* **Component** transfers k separate 1,028-byte objects.
* **Stripe** concatenates the changed components with equal index modulo
  three in increasing index order. It fetches up to three TCM1 objects
  with their own experimental layout. They are unpacked by the client
  into the original offsets. This is direct storage without coding.

Object j is stored on j mod 3 and (j+1) mod 3. All three providers use
the original native service. The directory assignment is external and
fixed before evaluation. Consecutive blocks of up to four objects use
separate directory stores. Each block uses one or two pinned services.
This costs up to eight services per trial. No server's original
64-verification budget or timeout was increased. Each holder announces
the object to every assigned service. Each initial read and warm reread
uses new signed replies and the original data cache. The client requires
both advertised addresses and a verified payload for each object. There
is a single ten-second deadline across the network calls of each pass.
Each object keeps its original individual connection and response bounds.
The experiment has no single release-wide verification budget.

On each pass the consumer reads the old version, uses only materialized
objects for replacements, checks the full ordered image digest, repacks
the target and checks equality of its TCR1 to the supplied pin. The
checked database reopens after all services have stopped. Both versions
are compared byte for byte. Cached writes do not establish atomic model
adoption. TCR1 does not supply offsets or authorize an installation.

## Exact accounting

Each row reports application bytes for two announcements per object per
directory, one initial read and one cached read. The two read columns
contain measured responses, including directory replies once. The last
two columns count the total for the whole sequence and the number of
reserved directory verification slots across all its services. **Total**
includes exact request sizes derived from native encoders. It is not a
packet capture. The directory factor d means replicas per shard.

| k | d | Arm | First read | Warm read | Total | Directory slots |
|---:|---:|---|---:|---:|---:|---:|
| 1 | 1 | Group | 26,334 | 10,538 | 58,778 | 12 |
| 1 | 1 | Component or Stripe | 11,850 | 10,538 | 44,294 | 12 |
| 1 | 2 | Group | 36,872 | 21,076 | 101,686 | 24 |
| 1 | 2 | Component or Stripe | 22,388 | 21,076 | 87,202 | 24 |
| 4 | 1 | Group | 52,668 | 21,076 | 117,556 | 24 |
| 4 | 1 | Component | 47,400 | 42,152 | 177,176 | 48 |
| 4 | 1 | Stripe | 36,578 | 31,614 | 133,910 | 36 |
| 4 | 2 | Group | 73,744 | 42,152 | 203,372 | 48 |
| 4 | 2 | Component | 89,552 | 84,304 | 348,808 | 96 |
| 4 | 2 | Stripe | 68,192 | 63,228 | 262,634 | 72 |
| 16 | 1 | Group | 210,672 | 84,304 | 470,224 | 96 |
| 16 | 1 | Component | 189,600 | 168,608 | 708,704 | 192 |
| 16 | 1 | Stripe | 48,914 | 31,614 | 146,246 | 36 |
| 16 | 2 | Group | 294,976 | 168,608 | 813,488 | 192 |
| 16 | 2 | Component | 358,208 | 337,216 | 1,395,232 | 384 |
| 16 | 2 | Stripe | 80,528 | 63,228 | 274,970 | 72 |

The measured reply for a two-record lookup is 28 + 1 + 2 × 3,600 +
3,309 = 10,538 bytes. An announcement receives 3,369. As in the
[single-record study](../discovery_cost_v1/README.md), requests take
319 bytes for lookup, 7,228 for announcement and 37 per data object.
One cold manifest and one chunk add 266 + 18 response bytes plus the
payload. The warm path still queries the directory. Write P for the
sum of payload lengths and m for the number of single-chunk manifests.

```math
B=P + m[284+2(37)+2d(3369+7228)+2d(10538+319)]
  =P+m(358+42908d).
```

Across 54 trials the test measured 702 advertisements and 468 object
reads. There were 1,872 connection attempts, 1,282,848 downloaded payload
bytes and 11,112,018 response bytes. The encoded requests add 5,315,310
bytes. Directory, announcing-client and reading-client verification slots
were 4,212, 2,106 and 2,106 respectively. Slots include signing self-checks
under the native accounting. They are not CPU durations.

## A minimum with explicit constraints

Require direct copies on three stores, preservation under any one known
omission, and no single store holding every changed object. The first
condition on loss forces each object to have at least two distinct
holders. Each object can therefore be absent on at most one store. To
leave something missing on each store requires at least three objects.
For 3 ≤ k ≤ 16 the Stripe construction attains three and downloads
exactly 1,028k payload bytes. Each stripe fits in one 16 KiB chunk.
At least one store must have at least ceil(2k/3) component copies by
averaging. The construction attains that maximum because the omitted
sets have sizes differing by at most one. For a protocol restricted to
one manifest per single-chunk object, these facts minimize the expression
above among whole-component, uncoded transfers with this placement
requirement. The bound excludes compression, differential coding,
multiple chunks per manifest and prior copies of the changed bytes.

At k = 4, Group is cheaper over the full sequence but one holder has
every changed group. At k = 1 both component arms have a complete donor.
The non-concentration requirement does not hold for those cases. The
three-store argument concerns placement, with no assertion that the
operators are distinct. The service was live throughout this measurement.

## Evidence and limits

The [test fixture](shard.rs) ran on one Linux machine over loopback with
a clean source at `d6f28c92f59918220945f8051fffff5f4a69e8f8`, Rust 1.95,
release mode and strict Clippy. Three cyclic orders put each method once
in each position. At k = 16 and d = 1 median first-read times were
86.65 ms for Group, 200.11 ms for Component and 41.93 ms for Stripe.
The clock includes local reassembly and checks. It excludes directory
startup and announcement. These are three trials per point on a shared
machine. No WAN latency or production throughput is inferred.

The [filtered experiment](observed.jsonl) passed. The
[first library run](first_suite.jsonl) gave 942 passes and one failure in
`authenticated_v3_real_tcp_receipt_time_equivocation_survives_later_source_expiry`.
The complete log SHA-256 is
`3f52d07bed545eb4acfddb9ab9f0718c8f207c3e05d0986bf75d6b0dd9693a24`.
An unchanged [second library run](repeat.jsonl) passed 943/943, with log
SHA-256 `336042611641bc99630923a1f25dcc7f2faec72081a3bc40782f45d1a021f61a`.
The earlier discrepancy remains open. All 54 experiment rows agree in
all three runs after excluding clocks.

The target layout, current external pin, index, directory identities
and roster come from the fixture. Their publication cost, provider
independence, WAN overhead, churn, repair, authorization, training,
value assessment and settlement remain outside the measurements.

Run `bash scripts/experiments/authenticated_update_v1/run.sh` from a
clean Linux checkout as a non-root user. The runner exports only test
inputs to a temporary directory. For archived observations use
`python3 -OB test_analyze.py` and `python3 -OB analyze.py` here. The
[reader](analyze.py) independently derives the ordered image, all
manifest identifiers, unique cache keys and transport counters before
computing totals.
