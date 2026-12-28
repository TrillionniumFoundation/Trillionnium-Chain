# Receive an approved HCT1 catalog in bounded slices

Python 3.11+ experiment using the [TRS1 coordinator](DURABLE_READERS.md).
The caller approves the immutable read handles, readers, catalog, independent
pin and pair. No network service, authorization changes or activation.

```sh
python3 -ISB scripts/cell_transition/test_member_stream.py
```

## One release

Use a dedicated Coordinator with one queue slot and a positive chunk C at
most 65,535. Reserve the union of active, held and incoming content. Each
Source binds an authorized immutable snapshot, checking every member by
digest in reads of at most C bytes **once at source construction**. Each
subsequent request reads at most C+2 bytes from that same immutable handle
to cover adjacent pairs. Do not change or replace the backing data while
the handle is live. Auditing two new sources reads the full catalog twice.
Keep this startup cost separate from transfer and from receiver memory.

```python
from member_stream import Source, stage_stream

peers = {d: Source(domain=d, release=g, pin=pin, wire=wire,
                   read=authorized_read[d], chunk=db.chunk) for d in pair}

def exchange(queries):
    return [peers[d].serve(q) for d, q in queries]

receipt = stage_stream(db, wire=wire, pin=pin, pair=pair, release=g,
                       serial=7, exchange=exchange, max_chunks=4)
```

A read callback takes (member, start, length) and returns exactly that many
immutable bytes. The example uses a synchronous in-process transport.
Exchange carries one or two ordered binary replies per nonempty slice.
Omit max_chunks to drain all missing slices. Each return leaves no queued
writes. Reopen the same coordinator with the same limits and repeat with
the same independently authorized wire and pin. An approved new pair can
continue an existing prefix. A partial prefix is stored but remains outside
the published selection. Every completed member, including one spanning
sessions, gets a full digest readback in the final slice transaction.

Only a separate authorized caller may issue db.publish(pin) after remaining
is zero. Retain older readers explicitly and collect after release. For a
zero-transfer rollback, the old content must still be retained. A catalog
in history alone does not retain its bytes. If reservation fails, complete
and collect eligible old readers before retrying. Use one exclusive writer,
no other pending release and no reentrant database access in exchange.
Clean stop and reopen are covered. Interrupted writes, expired leases,
concurrent publishers and changing approvals are outside this experiment.

## Layout and counting

This experimental profile has its own MSQ1 and MSA1 frames. Neither is a
[whole-member frame](MEMBER_SELECT.md). HCT1 has exactly ten members, each
1 to 65,535 bytes. The logical maximum is 655,350 bytes and a complete
catalog is 356 bytes. Both sides already have that approved catalog. No
catalog refresh, discovery or multi-catalog assembly is included here.

Network byte order. A 46-byte MSQ1 request holds the tag, four 8-bit values
(domain, release, missing domain, member), three unsigned 16-bit values
(serial, member offset, length) and the 32-byte pin. The 48-byte MSA1 reply
header echoes the fields and appends a 16-bit stripe length. Serial is
caller-chosen per transfer invocation. Member and offset identify slices.

Pair j comprises bytes 2j and 2j+1 within a member. Domains 0 and 1 give
the even and odd values. Domain 2 gives their XOR, or the last even byte
at an odd tail. For a missing systematic lane, fetch a sibling only if
needed, and query parity only for the requested missing indices. Empty
lane spans cause no call. At most one sibling outside each requested slice
is needed. The extra byte is at an odd start when domain 1 is missing, or
an odd exclusive end before the member ends when domain 0 is missing.
Even chunk lengths starting at zero avoid both cases.

Receipt fields count calls, slices, returned stripes, bytes in both
directions and the optional Base64-plus-LF length per frame. The latter
is a quote, not a second transfer. Saved counts newly committed bytes.
Verified counts whole members whose verification finished in this call,
so it may be smaller or larger than saved. Remaining counts unfilled bytes
of the reserved union. All offsets and lengths are in unencoded bytes.

For n at most C, stripe contents total at most n+1. With one slot, at
most two request and response headers, their replies, a reconstruction
bytearray and its returned bytes total at most 3C+189 logical bytes at
the receiving callback. This bound assumes a non-retaining transport and
excludes interpreter objects, source-side buffers, database pages,
resident catalogs, encoders and caller-owned output. SQLite also reserves
the full union on disk. Metadata is bounded by the fixed catalog size
for each release. Long-term history and reader records can grow.
