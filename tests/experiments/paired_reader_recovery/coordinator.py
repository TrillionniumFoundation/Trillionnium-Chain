"""A single reader process. Each planned stop returns to a fresh supervisor call."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import perf_counter_ns as clock

NAMES = ("legacy", "authenticated")
STAGES = ("start", "review", "pair", "journal", "sink", "ack", "shutdown")


def check(condition, label):
    if not condition:
        raise ValueError(label)


def database(path, table):
    db = sqlite3.connect(path)
    check(db.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",), "journal mode")
    db.execute("PRAGMA synchronous=FULL")
    check(db.execute("PRAGMA synchronous").fetchone() == (2,), "synchronous")
    db.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
        tx TEXT PRIMARY KEY NOT NULL, h INTEGER NOT NULL, pos INTEGER NOT NULL,
        body TEXT NOT NULL, UNIQUE(h,pos))""")
    if table == "outbox":
        db.execute("""CREATE TABLE IF NOT EXISTS steps (
            h INTEGER PRIMARY KEY, tip TEXT UNIQUE NOT NULL,
            amount INTEGER NOT NULL, ack INTEGER NOT NULL CHECK (ack IN (0,1)))""")
    return db


def load_index(archive):
    index = json.loads((archive/"index").read_bytes())
    return [index["genesis"], *(item[0] for item in index["blocks"])]


def rows_for(h, tip, answer):
    if h <= 6:
        check(answer is None, "no early receipts")
        return []
    check(answer["ancestry_checked"] == h and answer["distinct_bodies_checked"] == 1,
          "native batch")
    rows = []
    for i, o in enumerate(answer["observations"]):
        check(o["observed_tip"] == tip and o["observed_height"] == h
              and o["included_height"] == h-6 and o["depth"] == 6, "anchor")
        check(o["confirmed"] is True and o["execution_authority"] is False
              and o["finalized"] is False and o["reorged"] is False, "receipt type")
        rows.append((o["transaction"], h, i, json.dumps(o, sort_keys=True, separators=(",", ":"))))
    check(len(rows) == len({r[0] for r in rows}) == 256, "unique batch")
    return rows


def read_rows(db, table, h):
    return list(db.execute(f"SELECT tx,h,pos,body FROM {table} WHERE h=? ORDER BY pos", (h,)))


def deliver(sink, h, rows):
    """The append-only SQLite table is the entire effect in this experiment."""
    with sink:
        sink.execute("BEGIN IMMEDIATE")
        logged = read_rows(sink, "delivered", h)
        if logged:
            check(logged == rows, "sink retry identity")
            return 0, len(logged)
        sink.executemany("INSERT INTO delivered VALUES (?,?,?,?)", rows)
        check(read_rows(sink, "delivered", h) == rows, "sink contents")
        return len(rows), 0


def review(journal, sink, archive, tips):
    """Re-read every prior receipt, including any effect whose ACK was interrupted."""
    steps = list(journal.execute("SELECT h,tip,amount,ack FROM steps ORDER BY h"))
    g, a, d, out, digest = len(steps), 0, 0, 0, sha256()
    check(g <= 16, "prefix")
    for expected, (h, tip, count, ack) in enumerate(steps, 1):
        check(h == expected and tip == tips[h] and (ack == 1 or h == g), "journal prefix")
        rows = rows_for(h, tip, json.loads((archive/f"answers-{h}").read_bytes()))
        check(len(rows) == count and read_rows(journal, "outbox", h) == rows, "journal bodies")
        a += ack
        out += count
        observed = read_rows(sink, "delivered", h)
        check(observed == rows or (not ack and not observed), "sink prefix")
        d += len(observed)
        for row in observed:
            digest.update((row[3]+"\n").encode())
    check(journal.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == out, "journal size")
    check(sink.execute("SELECT COUNT(*) FROM delivered").fetchone()[0] == d, "sink size")
    return g, a, d, digest.hexdigest()


def check_frontier(heights, g, a):
    check(len(heights) == 2 and 0 <= a <= g <= a+1 and g <= 16, "progress")
    check(all(g <= x <= min(16, g+int(a==g)) for x in heights), "owner frontier")


@contextmanager
def live(exe, name, archive):
    with subprocess.Popen([exe, name, archive], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        try:
            yield p
        finally:
            p.stdin.close()
            p.stdout.close()
            check(p.wait() == 0, "owner exit")


def request(p, h):
    p.stdin.write(f"{h}\n".encode())
    p.stdin.flush()
    return json.loads(p.stdout.readline())


def session(exe, archive, stop):
    tick = clock()
    times = {key: 0 for key in STAGES}

    def mark(stage):
        nonlocal tick
        now = clock()
        times[stage] += now-tick
        tick = now

    log = []
    with ExitStack() as stack:
        tips = load_index(archive)
        journal = stack.enter_context(closing(database("progress.db", "outbox")))
        sink = stack.enter_context(closing(database("application.db", "delivered")))
        workers = [stack.enter_context(live(exe, name, archive)) for name in NAMES]
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=2))
        heights = []
        for name, p in zip(NAMES, workers):
            who, h, tip = json.loads(p.stdout.readline())
            check(name == who and 0 <= h <= 16 and tips[h] == tip, "owner greeting")
            heights.append(h)
        mark("start")
        g, a, d, digest = review(journal, sink, archive, tips)
        check_frontier(heights, g, a)
        initial = [*heights, g, a, d]
        mark("review")
        if stop == "inspect":
            check(a == 16, "read-only audit requires completed run")
        while a < 16:
            h = a+1
            mask = 1 if stop == f"L{h}" else 2 if stop == f"R{h}" else 3
            selected = [i for i in range(2) if mask & (1 << i)]
            jobs = {i: pool.submit(request, workers[i], h) for i in selected}
            answers = []
            applied = 0
            expected = json.loads((archive/f"answers-{h}").read_bytes())
            for i in selected:
                name, at, tip, new, body = jobs[i].result()
                check((name, at, tip) == (NAMES[i], h, tips[h]), "owner response")
                check(new is (heights[i] == h-1) and body == expected, "owner evidence")
                applied |= int(new) << i
                heights[i] = at
                answers.append(body)
            # h, verified mask, applied mask, new step, inserts, matched retries, ACK
            event = [h, mask, applied, 0, 0, 0, 0]
            log.append(event)
            if mask != 3:
                mark("pair")
                break
            check(answers[0] == answers[1], "joint view")
            rows = rows_for(h, tips[h], answers[0])
            mark("pair")
            if stop == f"both{h}":
                break
            if g == h-1:
                with journal:
                    journal.execute("INSERT INTO steps VALUES (?,?,?,0)", (h, tips[h], len(rows)))
                    journal.executemany("INSERT INTO outbox VALUES (?,?,?,?)", rows)
                g = h
                event[3] = 1
            check(g == h and read_rows(journal, "outbox", h) == rows, "progress before delivery")
            mark("journal")
            if stop == f"journal{h}":
                break
            event[4], event[5] = deliver(sink, h, rows)
            d += event[4]
            mark("sink")
            if stop == f"sink{h}":
                break
            with journal:
                update = journal.execute("UPDATE steps SET ack=1 WHERE h=? AND ack=0", (h,))
                check(update.rowcount == 1, "single acknowledgement")
            a = h
            event[6] = 1
            mark("ack")
        check_frontier(heights, g, a)
        final = [*heights, g, a, d]
    mark("shutdown")
    return dict(stop=stop, start=initial, end=final, start_body_sha256=digest,
                events=log, ns=times)


if __name__ == "__main__":
    print(json.dumps(session(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]),
                     separators=(",", ":")))
