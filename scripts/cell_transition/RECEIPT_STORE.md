# TRC1 local request receipts

TRC1 is a single-writer development format in a **new** SQLite file.
It reuses the table definitions and full readback routines in
`history_store.py`. A distinct application ID and a fourth table identify
the new database. Existing TCH1 files remain under the `History` API.

The caller checks release permission and context freshness independently.
Supply a Rust-checked TCV2 declaration and its full 64-byte owner pin.
Keep a stable 32-byte request identifier for a retry and a 32-byte context
reference, for example an independently checked catalog binding. Each
request binds one publication ordinal. Only pass already authorized reads.
Run `python3 -m unittest -v test_receipt_store` in this folder.

```python
from receipt_store import Request, Store

args = (new_private_path, 1 << 26, 128, 4096)
db = Store.create(*args)
first = Request(publish_id, 1, pin, context)
issued = db.publish(first, [], wire, fetch_complete_chunk)
read = Request(read_id, 1, pin, context)
done = db.read(read)
again = Store(*args).read(read)
assert again.receipt == done.receipt
assert (again.request_units, again.publications) == (0, 0)
check = Store(*args).completed("publish", first)
assert check.receipt == issued.receipt
```

A publish takes the full approved prefix of pins and the next ordinal.
Checked missing content is obtained before the write transaction. The
transaction checks the prefix again, stores new content and metadata,
appends the publication, reads it back, and records the completed request
before one commit. A read records a completed request for an existing
ordinal after checking the stored bytes. A successful repeat resolves the
original receipt and checks its view again. For a publish retry, supply
its original prefix and declaration, even after later publications.

| Call | New request units | New publication positions |
|---|---:|---:|
| First success for a publish ID | 1 | 1 |
| First success for a read ID | 1 | 0 |
| Retry of the same completed operation | 0 | 0 |
| Read-only `completed(kind, request)` | 0 | 0 |

An explicit new publication of an existing pin can add a position while
adding zero content bytes. Receipt fields `new_parts` and `new_bytes`
describe the original insertion. Use `Outcome.inserted` for current-call
accounting. These units represent logical requests. No external payment,
transfer cost or durable callback delivery is implied.

The byte limit covers unique payload and TCV2 declaration bytes. Separate
limits bound publication and request counts. Budget memory, SQL pages,
request records and journals separately. Keep the file local and private.
For a TCH1 copy, load the approved old view with `History.read`, map each
complete chunk identity to its checked bytes and supply that mapping as
the new publication source. The positive compatibility test demonstrates
this path without writing to the old archive.
