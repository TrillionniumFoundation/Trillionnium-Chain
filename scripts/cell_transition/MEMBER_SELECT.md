# Member selection for approved releases

Python 3.11+ local experiment. Use one TRS1 coordinator, two authorized sources
and a previously authorized reader. The caller controls permissions, source
selection, independently approved pins and publication. No sockets are opened.

## Run

```sh
python3 -ISB scripts/cell_transition/test_member_select.py
```

Call `stage(db, release=g, pin=pin, pair=(0, 2), serial=i, exchange=exchange)`
with the approved release byte, HCT1 digest in hexadecimal and a 16-bit serial.
The callback receives a list of (domain, binary request) for **one** stage and
returns replies in the same order. A source already authorized for that release
can answer via `serve(q, domain=d, release=g, pin=pin, wire=wire, read=read)`.
The server gets its own approved 356-byte catalog independently. A read returns
a whole member as immutable bytes. Metadata queries cause no member reads.
For an executable example, see the test fixture in this directory.

The call returns a Cost after loading and checking missing content. It never
selects the active release. Use `db.publish(pin)` only after separate approval.
The reader and collection contract is in [DURABLE_READERS.md](DURABLE_READERS.md).
When an older reader must finish, an optional `on_wait()` may complete and
release it. Collection and reservation are retried once. A failed reservation
raises BufferError. Charges below cover successful transactions only. Cold
requests can already have transferred a directory or an entire pair before
capacity is known. One coordinator exclusively owns the transfer, starting
with an empty queue and no other pending version. Use only complete retained
members or entirely missing members. Partial-prefix resume is outside this API.

## Cost and decision

`quotes(wire, pin, gap, complete)` returns full, probe and cached quotes.
For analysis, supply only complete, currently retained (digest_hex, byte_size)
pairs. For actual decisions stage reads the admitted inventory from TRS1.

- With a pin alone there is no reliable estimate of member overlap. Cold
  policy defaults to probe, or set `cold="full"` to prefer one stage. No
  automatic estimates or price arguments apply on a pin-only request.
- With an approved `wire` and no refresh requirement, cached uses a single pair
  of selected replies or zero requests on a complete hit. A retained catalog
  alone does not imply a payload hit. The caller may use a previously accepted
  wire only while its pin is independently approved.
- With an approved `wire` but a required fresh directory response, set
  `refresh=True`. Compare full (both sources send their catalogs and all
  stripes) with probe (the last source in the pair sends a catalog, then
  both send only missing members). Both routes check the fresh catalog.
  Probe and cached request one representative of each missing content key.

Each request is 44 bytes and each response has a 48-byte header. Binary scores
charge both directions. Default scores charge Base64 plus one LF per frame,
so a frame of n bytes costs 4 ceil(n/3) + 1. The transport handles any
encoding. Set `encoded=False` for binary. Cost includes both byte totals,
catalog and stripe counts, requests, stages, and a ten-bit **missing** mask
even when the chosen route sends the entire release.

`choose(wire, pin, gap, complete, refresh=True, per_call=C, per_stage=L)`
minimizes bytes + C × requests + L × stages. C and L are nonnegative integer
byte equivalents for independent per-request work and serial dependencies.
Calls within a stage can overlap. Count a cost component once. Break ties by
fewer stages, fewer calls, then lower binary size. For a nonempty miss, probe
requires three calls in two stages and full requires two calls in one stage.
Probe wins exactly when its byte savings exceed C + L. A zero-miss refresh
needs only one catalog query. These are prices for ordered transport stages,
not measurements of elapsed time, source CPU, control-plane traffic or memory.

## Trial frame layout

Network byte order. TRQ1 carries four one-byte fields (operation, domain,
release, omitted domain), two unsigned 16-bit fields (serial and member mask)
and the complete 32-byte approved pin. TRA1 echoes those fields and adds a
32-bit payload size. Operations 1, 2 and 3 mean catalog, selection and full.
Domains 0 and 1 supply even and odd bytes in ascending member order. Domain 2
supplies the XOR of each pair, followed by one last byte per odd-size member.
For a selection with domain 1 absent, domain 0 already supplies those tails.
Each member is checked at the source, after reconstruction and on TRS1 write
completion. Full transfers verify both complete catalogs. Experimental frames
provide no discovery, access control, long-term availability or consensus.
