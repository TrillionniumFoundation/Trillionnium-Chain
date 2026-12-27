# Deliver a reply tied to the sixth successor

Use only the original full answer bytes after all native receiver checks
and matching the producer's serialization. Retain the identity of the
observation tip. Two requests per group ask for this historical observation,
at the producer's original ready mark plus 6 and 8 seconds. Neither requests
the current tip. Never substitute this result for a current-view answer.
Make one complete copy per due request, recompute its digest and match every
byte before counting its completion. Include times even when the native
receipt did not exist by its requested service time.

Use the same receiver on a SQLite backup as the copy arm of reader overlap.
One mode delivers between block operations and through the final drain.
Another transfers ownership of checked receipts into a separate thread in
the same process via a two-slot channel. This bounds the channel only. Report
outstanding retained payloads and the cgroup peak separately. Include separate
per-request waiting for the original receipt, dispatch and delivery.

Two pilots, then four matched pairs in this order.

1. Inline then worker, 1,000 ms between scheduled blocks
2. Worker then inline, 1,150 ms
3. Inline then worker, 1,150 ms
4. Worker then inline, 1,000 ms

CPU cap is 25% of a core with a 100 ms period, 2 GiB and zero swap. Keep 120
of 128 blocks then offer 80 at a 10 s lead with 256 transfers per loaded
block, five store changes and the native parent walk. Check the original
one-second producer binding, six-second startup and scheduled delivery.
Retain 100 complete historical deliveries per full stream with p95, worst
case and counts within 250 ms and 1 s, even when other checks fail. No live
node API, durable queue, independent fault domain or network is added.
