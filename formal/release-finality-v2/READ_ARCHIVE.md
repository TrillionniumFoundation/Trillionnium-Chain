# Resuming a local release-v2 read

This optional offline research database stores a checked release prefix and the
input bytes needed to replay it. It has no production authority. No network,
publisher, installer, Hepta integration, signing format, vote, or release
condition is changed.

## Contract

Use one local owner, a dedicated file and trusted storage. Supply independently
trusted initial context and committee bytes on every open. Create with
`create=True` only for initialization. The default open requires an existing
file. SQLite uses its delete journal and full synchronous setting. Close the
reader with `contextlib.closing`. The caller supplies the expected height
independently and obtains complete artifact pieces under its own policy.

- `append(height, wire, chunks)` checks one canonical entry and the concatenation
  of ordered, nonempty byte pieces with both existing readers. An empty iterable
  represents an empty body. The reference artifact limit applies. Returns True
  after the first successful commit. Redelivery of an existing wire and identical
  body returns False and leaves the original layout and current height unchanged.
  A new release of previous model bytes gets its own height and statement.
- `next_height()` returns the next local position. Treat the local position only
  as a checkpoint. To establish completeness, call `verify(last_height)` with an
  independent expected end. This replays every stored entry and successor pin
  from the initial trust inputs and requires the exact endpoint.
- `read(height)` returns immutable body bytes and the reference result using
  that height's local predecessor. A single-height read assumes its checkpoint.
  The reference flags for quality, long-term availability, final use and
  activation stay false.

## Local invariant

The empty database represents the initial pins. At every nonempty prefix, the
latest entry contains its successor context and committee. A new transaction
starts at that successor, checks the next release, stores content parts, reads
back the ordered bytes and writes the record with both new pins. These writes
commit together. Assuming SQLite transaction durability, a process exit before
commit leaves the previous prefix. An exit after commit leaves the extended
prefix, and repeating the same delivery is idempotent. By induction a repeated
body never rewinds the checkpoint. Exact retries compare both entry and body.

The fresh tables are read_v1_origin, read_v1_piece, read_v1_layout and
read_v1_entry. Entries refer to shared parts through ordered positions. Keep
all history. No garbage collection, storage replication, anti-rollback service,
host failure protection or cross-system atomic commit is provided. The sum of
unique body bytes excludes database, journal, layout and certificate overhead.
Use appropriately sized parts. Verification cost and retained history grow with
the interval. A full artifact must fit in memory.

## Local exercise

On POSIX with the original reference dependencies, run here

```sh
python3 -BO -m unittest -v test_sequence test_read_archive
```

The public fixture covers repeated content, disjoint committee transitions,
reopening at every height, a later trusted starting point, and an earlier
reader retaining immutable bytes. Each example has a separate temporary database.
