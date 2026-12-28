# Retain verified HCX1 windows under explicit limits

Python 3.11+ opt-in extension of the [captured catalog view](CATALOG_VIEW.md).
There is no disk cache, network service, change to the wire formats or
change to the authority for selecting a release. All limits default to zero.

```sh
python3 -ISB scripts/cell_transition/test_verified_window.py
python3 -ISB scripts/cell_transition/test_catalog_view.py
```

## Limited reuse

```python
from catalog_view import CacheLimits, Catalogs

limits = CacheLimits(payload_bytes=4096, windows=8, catalogs=4)
book = Catalogs(authorize=authorize_current_reader, max_parts=8192, cache=limits)
book.select(sidecar_bytes, approved_pin)
snapshot = book.capture()
r = snapshot.read(start, stop, chunk=4096, pair=(0, 2), serial=7,
                  exchange=exchange, write=sink.write)
print(book.cache_info())
book.clear_cache(approved_pin)
book.clear_cache()
```

Use a separate book per authorized reader scope. The parent pin and every
touched catalog must remain approved on each read. Each sink call requires
current approval of the captured parent and child, even when all bytes are
local. Continue to authorize all source requests in the transport. The
caller owns permission decisions, revocation and the external sink.

On a miss, the ordinary read path reconstructs the whole touched member,
spools it and verifies its complete digest by readback. Only then may a
copy of the requested bytes be retained. This is not a protocol for
validating partial members independently. The cache holds one immutable
window per key. A hit requires full containment. An overlapping request
that extends beyond the window fetches the member again. A fitting new
window replaces the old one. An oversized window is never admitted and
does not displace existing entries. Set whole_members=True to retain a
complete verified member when it fits, useful for nearby reads.

The payload key includes parent pin, child index, release, child pin,
member index, content digest and length. Even identical members under
different parent pins use independent entries. A rollback can reuse
remaining entries for the same approved pin. An earlier captured view
keeps its own immutable directory. The source pair is a transport choice,
not a component of the content identity.

## Accounting and clearing

The two independent least-recently-used stores hold at most windows
entries with payload_bytes total logical bytes, plus at most catalogs
entries of 356 bytes each. Both payload limits must be positive to retain
any body. The metadata store checks the child catalog against its pin on
each access. cache_info reports resident counts, cumulative hits and
capacity evictions. Explicit clearing and same-key replacement are not
counted as capacity evictions.

RangeReceipt.parts and members include hits. verified counts full members
newly verified in **bytes**. delivered includes all emitted bytes. All
transport counts exclude hits. A read with known body but no retained
child catalog still fetches the authorized child metadata. The receipt
excludes initial directory transfer, routing context and external costs.

clear_cache(pin) drops entries for that parent. With no argument it drops
all entries. Close the reader scope explicitly and clear it before disposal.
Dropping retained entries is not revocation. A running read may still hold
a reference, and subsequent authorized work can populate the store again.
No cache state is promised across processes.

Limits cover resident content only. Allow extra space for a new entry
copy up to one member, active borrowed windows, directory bytes, keys,
buffers, temporary files and runtime overhead. Near capacity, alternating
over-budget requests can evict the entries needed by the next query.
