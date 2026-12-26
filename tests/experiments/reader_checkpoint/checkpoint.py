"""Local application checkpoints. The original full review remains mandatory."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

BASE = Path(__file__).resolve().parent.parent/"paired_reader_recovery"
sys.path.insert(0, str(BASE))
from coordinator import check, read_rows, rows_for, review

PLAN = Path("reference")


def bodies(rows):
    return b"".join((row[3]+"\n").encode() for row in rows)


def reference(archive, tips):
    """One pass per trial. The entire input history is fixed before replay."""
    PLAN.mkdir()
    running = sha256()
    total = 0
    for h, tip in enumerate(tips[1:], 1):
        rows = rows_for(h, tip, json.loads((archive/f"answers-{h}").read_bytes()))
        previous = running.hexdigest()
        data = bodies(rows)
        running.update(data)
        total += len(rows)
        record = (h, tips[0], tip, len(rows), total, sha256(data).hexdigest(),
                  previous, running.hexdigest())
        (PLAN/str(h)).write_text(json.dumps(record))


def expected(h):
    return tuple(json.loads((PLAN/str(h)).read_bytes()))


def initialize(sink):
    sink.execute("""CREATE TABLE IF NOT EXISTS checkpoints (
        h INTEGER PRIMARY KEY, genesis TEXT NOT NULL, tip TEXT NOT NULL UNIQUE,
        amount INTEGER NOT NULL, total INTEGER NOT NULL, batch TEXT NOT NULL,
        prior TEXT NOT NULL, full_prefix TEXT NOT NULL)""")


def point(sink):
    return sink.execute("SELECT * FROM checkpoints ORDER BY h DESC LIMIT 1").fetchone()


def position(sink):
    row = point(sink)
    return 0 if row is None else row[0]


def apply(sink, h, rows, stop):
    """Commit all application rows and their descriptor together, including empty batches."""
    record = expected(h)
    check(record[3] == len(rows) and record[5] == sha256(bodies(rows)).hexdigest(),
          "application batch")
    with sink:
        sink.execute("BEGIN IMMEDIATE")
        latest = point(sink)
        logged = read_rows(sink, "delivered", h)
        if latest == record:
            check(logged == rows, "retry body")
            return 0, len(logged), False
        check(not logged, "already delivered")
        if h == 1:
            check(latest is None and record[4] == len(rows)
                  and record[6] == sha256(b"").hexdigest(), "first step")
        else:
            check(latest == expected(h-1) and latest[7] == record[6]
                  and latest[4]+len(rows) == record[4], "previous step")
        sink.executemany("INSERT INTO delivered VALUES (?,?,?,?)", rows)
        check(read_rows(sink, "delivered", h) == rows, "application content")
        if stop == f"rows{h}":
            sink.rollback()
            return 0, 0, True
        sink.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?,?)", record)
        check(point(sink) == record, "application checkpoint")
        if stop == f"pending{h}":
            sink.rollback()
            return 0, 0, True
        return len(rows), 0, False


def bounded(journal, sink, archive, tips):
    """Candidate read under a trusted preserved prefix. Never decides admission."""
    last = journal.execute("SELECT * FROM steps ORDER BY h DESC LIMIT 1").fetchone()
    g = last[0] if last else 0
    a = g-1 if last and not last[3] else g
    cp = point(sink)
    c = cp[0] if cp else 0
    d = cp[4] if cp else 0
    digest = cp[7] if cp else sha256(b"").hexdigest()
    check(0 <= a <= c <= g <= 16 and g-a <= 1, "progress ordering")
    if cp:
        check(cp == expected(c) and (cp[1], cp[2]) == (tips[0], tips[c]), "active checkpoint")
        if c > 1:
            previous = sink.execute("SELECT * FROM checkpoints WHERE h=?", (c-1,)).fetchone()
            check(previous == expected(c-1) and previous[7] == cp[6]
                  and previous[4]+cp[3] == d, "predecessor")
        else:
            check(cp[6] == sha256(b"").hexdigest() and d == cp[3], "initial checkpoint")
    if a and g > a:
        check(journal.execute("SELECT * FROM steps WHERE h=?", (a,)).fetchone()
              == (a, tips[a], expected(a)[3], 1), "preceding acknowledgement")
    amounts = [0,0]
    for h in sorted({c,g}-{0}):
        target = expected(h)
        rows = rows_for(h, tips[h], json.loads((archive/f"answers-{h}").read_bytes()))
        check((tips[0], tips[h], len(rows), sha256(bodies(rows)).hexdigest()) ==
              (target[1], target[2], target[3], target[5]), "boundary batch")
        check(journal.execute("SELECT * FROM steps WHERE h=?", (h,)).fetchone() ==
              (h, tips[h], len(rows), int(h<=a)), "journal tip")
        check(read_rows(journal, "outbox", h) == rows, "journal boundary")
        delivered = read_rows(sink, "delivered", h)
        check(delivered == (rows if h == c else []), "application boundary")
        amounts[0] += len(rows)
        amounts[1] += len(delivered)
    return (g, a, d, digest), c, amounts


def dual(journal, sink, archive, tips, first, final):
    durations = {}
    for kind in (("bounded","full") if first else ("full","bounded")):
        start = clock()
        if kind == "bounded":
            proposal, c, reads = bounded(journal, sink, archive, tips)
        else:
            original = review(journal, sink, archive, tips)
        durations[kind] = clock()-start
    check(original == proposal, "independent recovery views")
    if final:
        check(list(sink.execute("SELECT * FROM checkpoints ORDER BY h")) ==
              [expected(h) for h in range(1,17)], "complete checkpoint record")
    return original, [c, *reads, durations["bounded"], durations["full"], int(first)]
