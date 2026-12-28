# Bounded full-snapshot staging

This experimental receiver uses Python 3.11+ and SQLite incremental BLOBs.
It implements a single coordinating writer with reader objects in the same
process. It provides no network transport, grants or automatic activation.
Only use an owned database and existing authorization for every complete
release and retained reader. The caller supplies an independently approved
SHA-256 pin and canonical HCT1 profile-zero catalog of ten nonempty members.

## Use

```python
from snapshots import Snapshots

cache = Snapshots(path, capacity=byte_limit, chunk=1024, slots=4,
                  readers=3, preparing=2)
if cache.prepare(pin, wire):
    while cache.prefetch(fetch):
        cache.commit_one()
    epoch = cache.publish(pin)
    with cache.acquire() as reader:
        first_byte = reader.read(0, 0, 1)
cache.close()
```

`fetch(key, offset, count)` must synchronously return exactly that many bytes
of an approved member keyed by its hexadecimal SHA-256. It must not re-enter
the coordinator. The example assumes an idle receiver and a successful
positive transfer. An application can drive one bounded step at a time.

* `prepare` reserves all missing objects or returns false, preserving current
  state. Repeating it for a staged or active pin succeeds idempotently.
* `prefetch` fills up to the slot limit. `commit_one` persists the oldest
  slice together with its prefix progress. A member becomes complete only
  after the final transaction rereads and checks its entire payload.
* `publish` selects a complete preparation in one transaction. It returns
  None while incomplete. Repeating an active pin keeps its epoch. Selecting
  an earlier approved pin after another release creates a new epoch.
* `acquire` captures a release once and returns None when there is no current
  release or the reader limit has been reached. Each reader owns a separate
  read-only connection. Use the context manager or close each reader to
  release its lease. Each read is bounded by the configured chunk size.
* `close` requires all readers closed and the queue drained. A later
  coordinator can resume persistent preparation prefixes. Retained reader
  leases and queued bytes are in memory. Never run two coordinators on the
  same file. History entries retain catalog bytes independently of eviction.

## Accounting and limits

Capacity covers the union of reserved content lengths across the current,
prepared and leased releases. Slots times chunk bounds the additional queue.
The final verification pass reads one bounded chunk at a time. SQLite pages,
journals, catalog history, interpreter allocations, source callback work and
copies held by the caller are outside the content budget. File size and
resident memory are separate measurements. This helper does not prescribe a
history retention policy. There is no cancellation protocol, unattended
failure recovery or multi-process lease management.

Run `python3 -B -m unittest test_snapshots` in this directory for duplicate
member and retained-release rollback examples.
