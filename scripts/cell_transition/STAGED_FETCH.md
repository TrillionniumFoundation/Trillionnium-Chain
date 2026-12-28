# TSF1 resumable input for a local Cell transition

[staged_fetch.py](staged_fetch.py) implements the missing-chunk callback for
[Window](cell_transition.py) and [Journal](journal.py). Each source is a
caller-owned directory of raw chunks, one file per lowercase SHA-256 hex
locator. Supply one to eight distinct roots in lookup order. A source need
only hold part of the release. These are local inputs. No peer is contacted.

## Call and recover

Obtain the TCV2 wire and the independent 64-byte pin from the existing owner
after its Rust decode and loader-context approval. Use private, stable local
directories of regular files and a separate disposable SQLite file per
campaign. Work with Python 3.10+ in `scripts/cell_transition`.

```python
from journal import Journal
from staged_fetch import Limits, Stage

limits = Limits(probes=64, reserved=1_048_576, retained=262_144)
owner = Journal.open(journal_path, owner_budget, revision, active_pin)
stage = Stage.create(new_scratch_path, wire, target_pin, limits)
receipt = stage.switch(owner, revision, [source_one, source_two])
usage = stage.usage()
```

The example limits are suitable for the tiny test vector. Use the same
limits, wire and independent pin in `Stage.open(path, wire, target_pin, limits)`
to resume an interrupted fetch. If the owner might already have committed,
reconcile its anchored journal first. TSF1 never infers the active revision
from cache state. After confirming an unchanged TCJ1 anchor, retry the same
switch with the available source directories. Missing data or exhaustion
raises an exception. No automatic budget reset, fallback campaign or garbage
collection occurs.

## Bounds and invariants

- Each attempted source lookup reserves one probe and chunk length plus one
  byte to detect oversized inputs. Commit the reservation before reading, even
  on a miss. A failed or interrupted read keeps the debit. The actual source
  body read is bounded by this reservation. Metadata, filesystem I/O,
  staging reads, journal traffic and wall time are outside this measure.
- TSF1 accepts a chunk only after length, the TCM1 SHA-256 and the TCV2
  length-prefixed SHA-512 match. It checks staged bytes again on every hit.
  The key is the complete digest pair and length. The transaction inserting
  a new key increments retained bytes exactly once. Concurrent readers can
  pay for duplicate probes while storing one copy.
- For an admitted transfer with unchanged private storage, the committed
  probes and reserved bytes never decrease. Within a transaction the relevant
  counter increases only when enough allowance remains, or the transaction
  aborts. Retention and the chunk row commit together. These properties
  follow by induction from the zero counters, serialized SQLite writer
  transactions and the absence of a reset/delete operation. Restoring an
  old database file is outside these assumptions.
- Let A denote keys already supplied by the owner, B the target keys, and S
  the previously staged verified keys. A single successful writer with no
  concurrent stage changes needs to source exactly B minus (A union S).
  Each such key may consume several probes. The owner's receipt counts B
  minus A as fetched, including TSF1 hits. The owner rechecks ordered whole
  payloads before publication. The stage can never publish a partial version.

The limits bound logical bytes in this separate store. The underlying
Window/Journal still materializes complete byte views. Plan independently
for its resident memory, SQLite overhead, deadlines, disk capacity and
cleanup. This experiment does not exercise BEP52 networking, independent
custody, real weights, loader execution, crash-safe Hepta CURRENT or FinalUse.

## Reproduction

From the repository root run both commands. The tests include the shared
[TCV2 vector](../../formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json),
process exit after charging but before reading a third chunk, reusing a
partial delta with an old reader, complete readback, two concurrent owners
and budget refusal.

```sh
python3 -B -m unittest discover -s scripts/cell_transition -p test_staged_fetch.py -v
python3 -B -O -m unittest discover -s scripts/cell_transition -p test_staged_fetch.py -v
```
