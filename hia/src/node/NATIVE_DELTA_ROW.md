# Private retained native-state delta row

`native_delta_row.hepta` is a native candidate for the relational check in
`trnm-pon-node::store::native_authenticated::visit_deltas`. It consumes an
already typed, immutable row and rejects non-increasing Rust string keys,
unchanged before/after values (including optional presence), or a row beyond
the 131,072-row allowance. Rust `str` byte ordering and the HIA ordering agree
on validated UTF-8. A present empty BLOB differs from NULL, but still fails the
original JSON parser if the row passes the relational check.

The private `f0(readbuf,mutbuf,mutbuf)->u32` frame is `TDY1`, a little-endian
u32 row ordinal, then four u16 byte lengths (previous key, current key, before,
after). The exact carried spans follow in order. Length 65,535 is absent only
for the previous key and before/after. The previous key is at most 160 bytes;
the current key can carry a 161-byte one-over limit sentinel, and each value
can carry a 4,097-byte sentinel. The complete frame is at most 8,531 bytes.
Output and scratch are never used. Codes: 0 accept, 1 row extent, 2 row
relation, 256 malformed frame or invalid UTF-8 carrier. The byte frame does not
accept the arbitrary oversized SQLite input itself. In the linked fixture the
original SQL owner still checks raw stored lengths and then SQLite types,
before constructing this frame. For example, the original empty TEXT key
projection becomes SQL NULL and fails at extraction. The original canonical
JSON checks still run after this gate. This preserves the original error order rather than
substituting a frame error for an earlier SQL/type error.

The pinned locked Rust comparison copies the complete original query and
visit loop, original error mapping and canonical check byte-for-byte into a
private fixture. Its alternate copy replaces only the relational predicate
with the direct or Selfhost ELF call. Both copies execute the original SQL
over separately reopened read-only snapshots of the same real committed
SQLite WAL. They compare visited order and bytes, typed errors and causes,
and progress/cancellation, including the actual 131,072-row boundary. Reads
do not change either the database file or its WAL; the owner can commit a
second epoch and a fresh reader sees it.

No production dispatch, real Node or durable owner activation, arbitrary SQL
execution, packet or network input, write authority, state-root validation,
or package retirement is implemented here.
