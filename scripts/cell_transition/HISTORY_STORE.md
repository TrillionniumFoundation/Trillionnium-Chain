# Offline history of already checked TCV2 releases

This optional Python development store preserves the bytes for older reads.
It has no network interface, current selection, training function or permission
to use a model. It does not alter the TCJ1 journal or the Rust storage layer.

Run the local positive fixtures with Python 3.11 or newer in this directory.

```sh
python3 -B test_history_store.py
```

## Input and use

Use a new private file. Keep a single writer. The caller first obtains trusted
TCV2 inputs validated by the native owner, including each version's full
loader context and permission to retain those bytes. The caller keeps the
approved sequence outside the file. The implementation reuses the byte
projection and readback routines in [cell_transition.py](cell_transition.py).

- `History.create(path, max_bytes, max_positions)` initializes a new TCH1 file.
- `History(path, max_bytes, max_positions)` addresses the same private file on
  a later open. Each operation opens and closes its own connection.
- `append(prior, entries, fetch)` requires all preceding pins in order and a
  nonempty sequence of (wire, pin) pairs. Supply bounded, immutable sequences.
  Only group items already approved for a single publication boundary.
  Missing parts are requested once per distinct key. A writer rechecks the
  prefix in the transaction, stores new unique bytes, records one ordinal per
  input and reads each added selection back before committing. The return value
  counts unique new parts, requested bytes and new wire bytes separately.
- `read(revision, pin)` requires a one-based position and the corresponding
  externally approved pin. It checks the complete content and returns a
  materialized immutable view. A re-selection occupies a new position even if
  the declaration and all its chunks are already present.
- `read_many(requests)` accepts a nonempty list or tuple of at most
  `max_positions` pairs, each with a revision and its external pin. It returns
  views in request order, including duplicates, after one read transaction.
  Each distinct part is loaded once per transaction. All member digests are
  recomputed for every requested selection. A slow item delays all results.
  Budget memory for the union of requested chunks and per-view metadata.
  Use individual reads if the caller needs the first result immediately.

## Invariant and cost

After a successful append the recorded sequence is the old sequence followed
by the input. Initially all tables are empty. The sole write transaction
compares the full prior sequence, inserts previously absent wires and chunks,
and inserts only the consecutive new positions. No previous row is replaced
or removed. All views of added positions must verify using stored bytes.
Induction gives the invariant for successful calls, assuming serial commits,
a trusted initial file and SQLite's normal transaction guarantees.

If M is the set of distinct pins and C the set of distinct
(size, legacy, content) keys, the logical budget is the sum of the wire sizes
over M plus the sum of the sizes over C. It excludes indexes, positions, SQL
pages, the rollback file, allocator overhead and process memory. A larger
batch may retain more memory until commit. Full prefix and size scans have
linear cost in the history or inventory. No deletion, expiry, encryption,
external effects or independent authority are provided. Use only where
retaining every listed revision is explicitly allowed.
