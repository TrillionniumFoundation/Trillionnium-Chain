# Read approved HCX1 pages lazily

Python 3.11+, standard library. This is an optional application sidecar.
HCX1 pages, HCT1 children and the existing stripe requests are unchanged.
The book publishes nothing and has no discovery, identity or service layer.

```sh
python3 -ISB scripts/cell_transition/test_paged_catalog.py
```

## Composition

```python
from paged_catalog import PageBook, paginate
from catalog_view import CacheLimits

# Publisher, using an independently approved flat HCX1
root, bodies = paginate(flat_wire, flat_pin, 160)
# Arrange independent approval of this root, its pages and their children.
# On the reader side, supply the separately approved root pin.
book = PageBook(authorize=approve, max_pages=256, max_parts=160,
                keep_pages=2, cache=CacheLimits(32768, 2, 2, True))
book.select(root, approved_pin)
view = book.capture()
r = view.read(start, stop, pair=(0, 2), serial=15, chunk=4096,
              fetch=fetch_page, exchange=exchange_parts, write=sink.write)
print(r.page_loads, r.page_bytes, r.calls, r.binary, book.retained())
book.clear_cache(view.pin)
```

Use one book per authorization scope. All callbacks are synchronous.

* approve(root_pin, page, part) must return True for the current reader.
  Both trailing fields are None for a root check. A page check has part
  set to None. Child checks must include permission for the entire path.
  All three levels must remain approved, including on warm reads.
* fetch_page(root_pin, page) returns exactly page.length immutable bytes.
  Bound the response at the transport. The reader checks the HCX1 digest,
  entry count, total size and child bounds before reading a member.
* exchange_parts(root_pin, page, part, requests) follows the
  [captured view](CATALOG_VIEW.md) contract. part.index, part.start and
  part.stop are relative to this page. The caller and sources must enforce
  their own approved routing and reader permissions. Every page keeps
  its original child pins. The serial can repeat across distinct pages.
* write(bytes) consumes a verified slice and returns its length. A range
  can stream through multiple pages. The caller owns any atomic output
  commit, rollback or persistence.

Selecting a root checks the table and authorization only. A captured
view keeps its root across selection changes. This makes no availability
claim about unfetched pages. Root selection, clearing and page retention
are protected by a lock. External work runs outside that lock. Overlapping
loads may duplicate work. Clearing retained pages drops their nested caches
from the book, without revoking a reader or cancelling an in-flight call.

## Format, costs and limits

HCP1 is an 8-byte big-endian header (four byte tag, u32 page count),
then one 44-byte row per page (u64 exclusive global end, u32 child count,
32-byte SHA-256 of the complete page). HCX1 ends reset to zero origin on
each page. The partition preserves ordered release numbers and child pins.
The helper materializes all pages on the publisher. Readers binary search
the root and request only intersecting pages.

For C children and up to W children per page, the root occupies
8 + 44 ceil(C/W) bytes. A full page has 8 + 41 W bytes. Compared with
a single 8 + 41 C directory, a complete traversal costs 52 extra bytes
per page before transport. For one full page, the continuous minimum is
near W = sqrt(44 C / 41). Use integer counts and include request costs
before choosing a width. For small C or many distinct reads the flat
directory can be cheaper.

Set max_pages and max_parts explicitly. Bound the root at the transport
by 8 + 44 max_pages. Persistently retained page wires occupy at most
keep_pages times (8 + 41 max_parts) bytes per book. The [window
limits](VERIFIED_WINDOW.md) apply **per page**. For example, keeping two
pages with 32 KiB each can retain 64 KiB of payload. By default no pages
are retained. Allow separately for captured roots, one active page per
in-flight read, borrowed entries, Python objects, temporary files and
transport buffers. This is an in-process cache only.

Receipt pages counts touched pages, page_loads and page_bytes count new
page bodies. The remaining fields sum child RangeReceipt values, including
child calls only. Add initial root transfer, page requests, reply headers,
routing context, approvals and external indexing separately. A repeated
small read can avoid transfer only while all required entries are retained.
