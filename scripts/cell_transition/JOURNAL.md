# TCJ1 offline release journal

Use this reference with the same independently admitted TCV2 metadata, pins and
read-only fetch callback as the [local window](README.md). It stores one current
byte set plus an append-only sequence of revision, predecessor pin and selected
pin. It creates its own SQLite file with application ID 0x54434A31 and schema
version 1. It does not touch TCA1, a deployed cache or a running owner.

## Calls

Place these modules together in scripts/cell_transition. From that directory,
the following illustrates the interface. The caller supplies the path, budget,
approved metadata, both pins and the fetch function.

```python
from journal import Journal

store = Journal.create(path, max_bytes)
first = store.switch(0, wire_a, pin_a, fetch)
reopened = Journal.open(path, max_bytes, 1, pin_a)
with reopened.read() as old:
    second = reopened.switch(1, wire_b, pin_b, fetch)
    assert old.pin == second.previous_pin == pin_a
latest = Journal.open(path, max_bytes, 2, pin_b)
```

Creation refuses to overwrite any existing file. An empty created journal can
be opened with revision 0 and pin None. Every operation closes its own file
connection. Reopening requires a revision and expected pin independently held
by the caller. It checks the contiguous journal, predecessor links, active
revision, metadata pin, exact chunk count, both chunk digests and full ordered
payload digests. Reads repeat these checks in a SQLite snapshot and return
a detached immutable view. A read in progress may finish using the old version.
The journal stores only the active payloads. Rolling back requires resupplying
approved old metadata and missing bytes under a fresh revision.

## Publication and recovery

The writer first verifies its anchored snapshot, checks the logical byte
budget over the old and new key union, then fetches and verifies the complete
target outside the SQLite writer transaction. It uses BEGIN IMMEDIATE to
serialize writers and rechecks the expected revision and pin under that lock.
Within the transaction each shared row is compared to the verified bytes.
The writer removes retired keys, inserts only new keys, checks the resulting
count, and updates the active wire and history in that same transaction. A competing writer starting with the same anchor
cannot pass that comparison after the first commits. Keep a separate handle
per writer. A stale handle must be reopened with an approved anchor.

The database uses the SQLite DELETE rollback journal and synchronous FULL.
The in-memory anchor advances only after commit. A process can exit after a
successful commit but before the caller receives a receipt. In that case
reconcile the previously approved old and candidate anchors through fresh
opens before retrying. Preserve storage errors separately. An unexpected
state requires investigation. Never create a new file to recover a missing
existing database. A local database alone cannot establish freshness after
a filesystem restore or supply independent authorization.

Receipt fields match [paired next-use accounting](PAIRED_USE.md), including
the immediately preceding local pin. Fetched bytes count newly requested
payload bytes. Payload readback counts the ordered target scan. The previous
snapshot scan, shared row comparisons and later reopen checks are additional
costs. The union budget excludes retained reader copies, metadata, SQLite
pages, database growth, temporary journal space and allocator overhead.
History checking is linear in revisions. This prototype does not implement a
log retention policy, cross-node finality, revocation, device installation,
ordinary Hepta CURRENT, FinalUse, or a provider availability guarantee.

## Checks

Run from the repository root with Python 3.10+ and standard-library sqlite3.

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest discover -s scripts/cell_transition -p 'test_journal.py' -v
python3 -B -O -m unittest discover -s scripts/cell_transition -p 'test_journal.py' -v
```

The twelve tests use temporary on-disk files. They cover verified reopening,
rollback as a new revision, namespace and anchor checks, changed metadata,
changed chunk bytes, history continuity, failed staging, a SQL abort, and two
writers synchronized after observing the same starting revision. Two of the
tests terminate disposable child processes immediately before or immediately
after the SQLite commit. They reopen the same file and check all active bytes.
The first also requires a remaining rollback journal and a successful retry.
These tests exercise process exit with local SQLite, without simulating disk
power loss, filesystem corruption recovery or durable external approval.

The row-count test uses temporary triggers to measure logical writes. One
new file replaces 3 of 12 rows (32,769 payload bytes). The 9 shared rows
are compared and kept. A metadata-only change does not mutate chunk rows.
This does not measure page writes, filesystem latency or energy. A separate
test changes a shared row during staging and checks that publication refuses
to advance. The caller must recover the affected storage before reuse.
