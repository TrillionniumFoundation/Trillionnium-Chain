# Local reconstruction before requesting a Cell

One small update changed the total application responses for nine
transitions from 829,595 bytes to 75,444 bytes when the client regrouped
verified local bytes under the target layout. This is a measured 90.91%
reduction on loopback with a warm, complete previous release. With sixteen
dispersed changes the reduction was 22.64%. There was no general reduction
in the storage needed to retain both versions.

This is a test-only consumer attached to a disposable copy of M09.
It uses the original [manifest](../../../trillionnium/crates/trnm-data-availability/src/cell/manifest.rs),
[store](../../../trillionnium/crates/trnm-data-availability/src/cell/store.rs)
and [configured-peer fetch](../../../trillionnium/crates/trnm-data-availability/src/cell/network.rs).
The [previous experiment](../manifest_online_v1/README.md) began each
release cold. This one examines a different case in which a consumer
already holds the old data. It does not establish an operational model
upgrade, a new signed format, identity of the publisher or live network
availability.

## How reuse works

The caller knows the exact target TCR1 set, a candidate layout width,
an old local catalog in model order and the required parent. TCR1 sorts
identifiers. It does not contain a component-to-offset map. The ordered
catalog remains an explicit, external assumption. The test compares
a reconstructed target set identifier to the one pinned by the fixture.

1. Verify the entire old TCR1 from the local CAS, check its ordered
   catalog against the set, read each single-chunk manifest and recheck
   its bytes. Confirm the target context, parent and declared width.
2. Segment this old byte stream at the target boundaries. Recompute TCM1
   using the target context, payload and chunk lengths and digests.
   Accept the candidate into the verified cache only when its entire
   identifier belongs to the target TCR1. The reconstruction function
   has no target bytes, target-order map, update mask or provider input.
3. Call the regular fetch for every member. Missing groups still require
   peer transfers. Verify the complete target. Fetch it again with
   zero additional connections. Reopen the receiver and verify both
   releases and both byte streams in order.

With unique single-chunk groups, let H be the exact matches found in
step 2 and C the set of target chunks absent from the initial CAS.
The ordinary path in this test must fetch all target manifests because
the parent changes. Both paths use the same external TCR1. Under the
local method, fetch one manifest for each target outside H and one
chunk for each of those absent from the CAS. The two response sizes
are 266 + 9 bytes and payload + 9 bytes. Each such request opens one
connection in this protocol. The [reader](check.py) regenerates all
TCM1 and TCR1 bytes, cache key sets, logical accounting and transport
counters independently. It requires equal target IDs and final storage
on both paths.

This construction relies on normal content-address validation.
The receiver has to possess the authorized target pin independently.
It checks exact bytes within the declared model, with no inference on
whether the model is complete for a particular runtime. In particular
TCR1 does not infer order, provenance, learning utility or use permission.

## Measurements

The workload contains 16 synthetic triples of 3,644, 1,028 and
3,084 bytes, for 124,096 bytes in total. A changed triple replaces
its middle component. The nine pairs of old and new widths come from
1, 3 and 6 components. Each pair uses zero, one and sixteen changed
triples, with two separate receiving stores for each comparison.
The initial fetch transfers 124,096 payload bytes in all 54 cases.
The receiver closes and reopens before switching. The three rows
below sum the next fetch across nine pairs in each arm.

| Changed triples | Plain connections | Reuse connections | Plain response bytes | Reuse response bytes | Plain payload | Reuse payload |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 360 | 0 | 805,272 | 0 | 744,576 | 0 |
| 1 | 363 | 18 | 829,595 | 75,444 | 768,872 | 72,888 |
| 16 | 400 | 240 | 1,070,272 | 828,000 | 1,009,216 | 793,920 |

The target catalogs would add 8,586 bytes per row to each arm if
transferred once without framing. They were provided locally. The
response column excludes requests, directory traffic, signatures, TCP
headers and retransmissions. The known peer, consumer and producer
share a Linux machine and clock.

| New width | Catalog bytes | Reuse response for one update | Payload for one update | Payload for sixteen updates |
|---:|---:|---:|---:|---:|
| 1 | 1,722 | 1,312 | 1,028 | 16,448 |
| 3 | 698 | 8,040 | 7,756 | 124,096 |
| 6 | 442 | 15,796 | 15,512 | 124,096 |

In the one-change case, reusing bytes with a six-component target still
downloads 15,512 bytes for 1,028 changed bytes. Sixteen dispersed changes
invalidate every target group at widths three and six, so six of the nine
dense pairs save no responses. A useful next comparison is to supply
small changed components separately, count those extra manifests and
then verify the full independently pinned target before use.

The [54 observations](observed.jsonl) came from the filtered release
test on `5bfccddd316b44de185c36b6b8163d452d8f37ea` with Rust 1.95.0. The target
passed strict Clippy. Repeating it in the complete library suite gave
943 passed, zero failed and zero ignored. The [second run](repeat.jsonl)
agrees on every field except the measured clocks. The full log SHA-256
is `8b63ba5a30527c51a094e80b54f5df321637e0b0bb1c2ab10d31186c6963b35c`.
Each clock pair records local preparation and
target acquisition including its completeness scan, in nanoseconds.
The median of their sum for a single change was 161.25 ms plain and
9.64 ms with reuse. For sixteen changes it was 161.76 and 161.95 ms.
Each pair ran plain first. The host was shared. Clocks are descriptive,
without randomized order, WAN latency or a throughput claim.

## Reproduction

Use a clean Linux checkout as an ordinary user and run
`bash scripts/experiments/repack_release_v1/run.sh` from the root.
The script uses the original tree pins and inserts only the [Rust
test](repack.rs) in the temporary export. It runs the full library
suite and checks the fresh observations. From this directory run
`python3 -OB check.py` and `python3 -OB test_check.py` for offline
verification.
