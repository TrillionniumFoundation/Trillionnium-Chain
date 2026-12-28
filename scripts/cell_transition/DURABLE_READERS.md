# Explicit leases while the coordinator reopens

TRS1 is an opt-in experiment using the standard-library `snapshots` module
in the same directory. It uses an independent SQLite file and application ID.
Do not use it on an existing snapshots database, open a TRS1 store with the
base Snapshots class, vacuum a live store or replace a live file.

One coordinating process at a time may prepare full releases and publish.
A reader in another process may keep its snapshot across clean coordinator
closures. The storage and queue limits belong to the database and must match
on reopen. Both the coordinator and readers require an owned local database
with SQLite locking. Callers supply all grants and pins outside the helper.

```python
from durable_readers import Coordinator, acquire, inventory

store = Coordinator(path, capacity=14601, chunk=1024, slots=1)
if store.prepare(pin, wire):
    while store.prefetch(fetch):
        store.commit_one()
    store.publish(pin)
store.close()

# This section may run in a different process.
reader = acquire(path)
if reader is not None:
    with reader:
        first_byte = reader.read(0, 0, 1)

report = inventory(path)
```

A successful acquisition selects the current epoch, resolves the verified
members and records one open lease in a single immediate transaction. A fresh
read-only connection then handles payload reads. Registration and release both
write lease metadata, so the caller needs the corresponding local access.
An open lease is never timed out. A closed lease records bytes copied and no
longer keeps a release alive. Publication, coordinator reopen and explicit
`store.collect()` each collect unreferenced payloads transactionally.
A repeated pin may identify several epochs. Lease identities remain separate
while the member data are shared.

Use `inventory(path)` for a consistent snapshot of all cross-process holds
and payload accounting. The coordinator's inherited local counters do not
include other processes. Each distinct payload is counted once, in priority
order active, preparing, retained exclusively by readers, then reclaimable.
The sum is reserved content. Saved bytes exclude uncommitted prefixes.
SQLite pages, journal, history, metadata, buffered slices and process memory
are outside the content bound. Reclamation removes unreferenced content rows.
It does not promise to shrink the file.

This helper assumes cooperative clients and clean closes. A reader must use
its original object through the end of its lease. There is no network service,
lease expiry, abandoned-reader cleanup, multi-coordinator operation, process
crash handling or migration tool. A reader that never releases its lease can
keep capacity occupied indefinitely. Run the positive examples from this
directory with `python3 -B -m unittest test_durable_readers`.
