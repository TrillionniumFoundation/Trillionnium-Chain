# Legacy admission delta and packet readback

The native `admission_readback.hepta` unit ports the two ordered equality
checks in `Node::persist_admission_execution`: read the actual ordered
`Vec<Delta>` and compare it with the intended rows, then compare the
stored packet's re-encoded bytes with the intended bytes. A difference
in either comparison returns the original `STORAGE_WRITE` outcome.
The original Node retains the preceding decoder and resource errors,
subsequent full parent/child State and active/ancestry checks, SQL
transaction-identity fence, and final commit.

The bounded private frame has the ASCII tag `HIAARB01`, followed by four
LE64 lengths and then the four regions, with no padding or trailing
data: intended delta rows, observed delta rows, intended encoded packet,
observed encoded packet. Each row region has an LE64 count followed by
those ordered rows. Each row carries three sequential length/payload
fields for key, before, and after. All lengths are LE64. All-ones length
is SQL NULL for before/after, distinct from a present empty BLOB; it is
never allowed for a key. The trusted owner supplies UTF-8 TEXT keys and
previously encoded packet bytes. This fixture-only projection accepts up
to 256 rows per side and 1 MiB total; that is not an original Node limit.
Return 0 means equal, 1 means `STORAGE_WRITE`, and 100 means malformed
private input. No caller buffer is modified.

The test compiles the literal original equality and error-helper source
with pinned Rust and compares it to both pinned native machines. The
file-backed fixture uses the two original table declarations, exact
Legacy delta read query and exact bounded packet read SQL. It starts a
real SQLite WAL `BEGIN IMMEDIATE` with full synchronization and feeds
the actual projected rows and selected BLOB into HIA. A separate reader
connection sees no uncommitted rows. The fixture commits equal results
and rolls the whole transaction back on mismatch or explicit owner
cancellation. Fresh connections verify that only the successful case
preserves the packet and all rows on the same database inode.

This fixture does not run the actual packet codec: its synthetic packet
BLOB stands for already encoded bytes. It is not a Node transaction
provider, an admission grant, a sync-rate measurement or a crash/power
loss test; its SQLite writer is a disposable hosted test owner. The
production Rust original remains untouched.

    python3 -B -m unittest -v hia.tests.test_node_admission_readback
