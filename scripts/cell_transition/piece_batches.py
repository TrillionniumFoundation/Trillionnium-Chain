"""Offline admission and byte accounting for pinned, complementary P-mode visits.

Each batch contains one or two positions. Equal indices modulo three share
one session within that batch, in listed order. No I/O or trust decisions.
"""
from itertools import groupby

WIDTH = 16384
CREDIT = 2 * WIDTH


def _require(ok, label):
    if not ok:
        raise ValueError(label)


def _inputs(version, cached):
    sizes = tuple(version["sizes"])
    n = len(sizes)
    info = version["info_bytes"]
    _require(3 <= n <= 11 and sizes[:-1] == (WIDTH,) * (n - 1)
             and all(type(x) is int and 0 < x <= WIDTH for x in sizes)
             and type(info) is int and 100 <= info <= 999, "P-mode shape")
    cached = tuple(cached)
    _require(all(type(i) is int and 0 <= i < n for i in cached)
             and len(set(cached)) == len(cached), "target positions")
    return sizes, [i for i in range(n) if i not in cached], 178 + info + (n + 7) // 8


def fewest_sessions(version, cached):
    """Minimize session count then barrier steps with two pieces of credit."""
    _, missing, _ = _inputs(version, cached)
    batches, odd = [], []
    for peer in range(3):
        q = [i for i in missing if i % 3 == peer]
        batches.extend(tuple(q[j:j + 2]) for j in range(0, len(q) - 1, 2))
        if len(q) % 2:
            odd.append(q[-1])
    batches.extend(tuple(odd[j:j + 2]) for j in range(0, len(odd), 2))
    return tuple(batches)


def fewest_waves(version, cached):
    """Minimize serial request waves, then sessions, assuming equal request cost."""
    _, missing, _ = _inputs(version, cached)
    queues = [[i for i in missing if i % 3 == p] for p in range(3)]
    batches = []
    while any(queues):
        queues.sort(key=len, reverse=True)
        if not queues[1]:
            q = queues[0]
            batches.extend(tuple(q[j:j + 2]) for j in range(0, len(q), 2))
            break
        batches.append((queues[0].pop(0), queues[1].pop(0)))
    return tuple(batches)


def quote(version, cached, batches):
    """Return the piece_ledger source records, wire vector and planned peak."""
    sizes, missing, fixed = _inputs(version, cached)
    sources, order, peak = [], [], 0
    for batch in batches:
        _require(1 <= len(batch) <= 2, "batch width")
        _require(all(type(i) is int and i in missing for i in batch), "uncached")
        order.extend(batch)
        peak = max(peak, sum(sizes[i] for i in batch))
        for peer, stream in groupby(batch, key=lambda i: i % 3):
            indices = list(stream)
            body = sum(sizes[i] for i in indices)
            n = len(indices)
            sources.append([peer, indices, 139 + 17 * n, fixed + 13 * n + body, body])
    for peer in range(3):
        _require([i for i in order if i % 3 == peer] ==
                 [i for i in missing if i % 3 == peer], "exact serial coverage")
    sent, received = (sum(row[k] for row in sources) for k in (2, 3))
    wire = [sent, received, 10 * len(sources) + 2 * len(order), len(order)]
    _require(peak <= CREDIT and max(sent, received) <= 2 << 20 and wire[2] <= 256,
             "application limits")
    return dict(sources=sources, wire=wire, peak=peak)


def replay(version, checked, batches, visit):
    """Reconcile a completed barrier visit with its independently checked start.

    Visit events are the original nine-integer credit records. A replay checks
    accounting, not payload verification or native socket lifetimes.
    """
    batches = tuple(tuple(b) for b in batches)
    checked = tuple(checked)
    sizes, missing, fixed = _inputs(version, checked)
    result = quote(version, checked, batches)
    stored = sum(sizes[i] for i in checked)
    _require(visit["cached"] == sorted(checked) and visit["retained"] == stored
             and visit["payload"] == sum(sizes) and visit["verified"] is True
             and visit["mode"] == "P" and visit["mirror"] is False, "visit")
    _require(visit["sources"] == result["sources"] and visit["wire"] == result["wire"],
             "session totals")
    book = visit["credit"]
    if not missing:
        _require(book is None, "warm visit")
        return result
    _require(book["limit"] == CREDIT and book["peak"] == result["peak"]
             and book["granted"] == result["wire"] and book["waits"] == 0, "grant")
    sessions = len(result["sources"])
    tx, rx = 139 * sessions, fixed * sessions
    counts = [0, 0, stored]
    previous = 0
    events = iter(book["events"])
    for batch in batches:
        for phase in (1, 2, 3):
            remaining = set(batch)
            while remaining:
                row = next(events, None)
                _require(row is not None, "receipt length")
                tick, i, peer, step, *measured = row
                _require(tick >= previous and i in remaining and peer == i % 3
                         and step == phase, "barrier order")
                previous = tick
                remaining.remove(i)
                if phase == 1:
                    tx += 17
                    rx += 13 + sizes[i]
                else:
                    counts[phase - 2] -= sizes[i]
                counts[phase - 1] += sizes[i]
                _require(counts[0] + counts[1] <= CREDIT and min(counts) >= 0
                         and measured == counts + [tx, rx], "credit and debit")
        _require(counts[:2] == [0, 0], "batch committed")
    _require(next(events, None) is None and counts == [0, 0, sum(sizes)]
             and [tx, rx] == result["wire"][:2], "complete receipt")
    return result
