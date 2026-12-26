"""Two-process listener with a non-authoritative measured application observer."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from checkpoint import apply, dual, initialize, position
from coordinator import (check, check_frontier, database, live, load_index, NAMES,
                         read_rows, request, rows_for, STAGES)


def session(exe, archive, stop, first):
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
        initialize(sink)
        workers = [stack.enter_context(live(exe, name, archive)) for name in NAMES]
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=2))
        heights = []
        for name, p in zip(NAMES, workers):
            who, h, tip = json.loads(p.stdout.readline())
            check(name == who and 0 <= h <= 16 and tips[h] == tip, "owner greeting")
            heights.append(h)
        mark("start")
        (g, a, d, digest), measured = dual(journal, sink, archive, tips, first, stop=="inspect")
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
            event[4], event[5], rolled_back = apply(sink, h, rows, stop)
            d += event[4]
            mark("sink")
            if rolled_back or stop == f"sink{h}":
                break
            with journal:
                update = journal.execute("UPDATE steps SET ack=1 WHERE h=? AND ack=0", (h,))
                check(update.rowcount == 1, "single acknowledgement")
            a = h
            event[6] = 1
            mark("ack")
        check_frontier(heights, g, a)
        final = [*heights, g, a, d]
        measured.append(position(sink))
    mark("shutdown")
    return dict(stop=stop, start=initial, end=final, start_body_sha256=digest,
                events=log, ns=times, checkpoint=measured)


if __name__ == "__main__":
    print(json.dumps(session(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]=="first"),
                     separators=(",", ":")))
