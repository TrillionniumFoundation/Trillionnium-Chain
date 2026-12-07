# M12 same-transaction SQLite journal snapshot

The HIA continuation opens READONLY and NOFOLLOW, disables trusted schema,
takes one DEFERRED transaction, and reads the original durable journal's
singleton and every physical event in ascending sequence in the same SQLite
cursor. It reuses the selected observer's exact native lifecycle and
publication helpers. The fixed query retains all event keys rather than
filtering invalid rows and returns SQL NULL for malformed payload/root
values, so the HIA boundary rejects rather than skipping them. Before the
view is published, HIA requires exact journal identity, original app/version
and schema, expected stored count, consecutive sequence starting at one,
original BLOB lengths, and stored head equality with the last observed root
(or the all-zero empty head). It requires actual SQLITE_DONE, FINALIZE,
COMMIT, finalization, and CLOSE in that order.

Private input is a 32-byte journal identity followed by 1–512 path bytes.
The one-MiB private continuation starts zero and owns all staged bytes.
Its only interim status is 198 with the exact ordered provider wire request
at offset 256; status 100 rejects and 102 is an explicit temporary capacity
refusal. Neither refusal publishes any bytes, and the retaining test carrier
resets the actual retained handles. Status 0 is only after physical CLOSE,
with output starting at 4,096. The 172-byte metadata prefix is identity,
100-byte original Borsh configuration, little-endian 8-byte stored count,
and 32-byte stored head. Each following event is little-endian 8-byte
sequence, 32-byte stored root, little-endian 8-byte payload length,
and exact payload (1–16,384 bytes). A larger journal than this private
observation buffer fails closed; this is not a new production store limit.

The scoped test uses both pinned native emitters, the freshly built and
checked native provider, and six actual events across two original locked
Rust cold-reopened SQLite journals. It validates an empty fixture and
real SQL WAL reader/writer interleaving, including a coherent disposable
rewind after the native query has started. It also verifies no publication
on schema, identity, chain extent/count or malformed BLOB refusals and on
a real over-one-MiB cursor. For unchanged inputs the observed bytes are
compared to the original store, not to the candidate's own prior output.
The test additionally forwards those exact physically obtained rows into
the native row-hash gate and original Borsh codec, carrying the previous
position only from real native acceptance. A shape-valid physical change
to a payload with the old root proves the distinction: raw extraction
succeeds, but native row admission refuses with no publication. The test
host couples the separate images; this is not a same-owner native verdict.

This snapshot retains physical bytes. It does not recompute event hashes,
make Borsh/business decisions, compare configuration to an independently
expected value, authenticate rollback-floor/history, or join the eight
reducers. It is read-only qualification, not live acceptance, durable
write ownership, full-capacity coverage, or Node integration. The subprocess
test uses a mechanical carrier, not a production API.

```sh
python3 -B -m unittest hia.tests.test_settlement_generation_sqlite_snapshot_v2 -v
```
