"""Exhaustively explore an abstract, finite TSF1 / TCJ1 transfer.

Pure logic over labels and integers. There are no model bytes, network,
file transfers, database operations or timings in the state machine.
"""
from collections import Counter, defaultdict, deque
import json
from typing import NamedTuple


# Sorted TCM1 IDs from fixture() and fixture(84, 3). Prefixes below are only
# distinct symbolic labels. Neither a protocol identity nor a validation rule.
OLD = ("165fdab4", "a14e8821", "a59bd2fc", "b2d1535a")
NEW = ("165fdab4", "6442daf2", "a14e8821", "b2d1535a")
ORDERS = {1: OLD, 2: NEW}
SIZES = (16384, 16384, 1)
ALL = (1 << len(SIZES)) - 1
IDLE, READY, DONE = -1, -2, -3


class Limits(NamedTuple):
    probes: int
    reserved: int
    retained: int


class State(NamedTuple):
    head: int = 1
    commits: int = 0
    workers: tuple = (IDLE, IDLE)
    probes: int = 0
    reserved: int = 0
    retained: int = 0
    cache: int = 0
    borrowed: int = 0
    view: tuple = ()
    cursor: int = 0


def check(condition, reason, state):
    if not condition:
        raise RuntimeError(reason, state)


def move(s, i, new, **changes):
    workers = list(s.workers)
    workers[i] = new
    return s._replace(workers=tuple(workers), **changes)


def transitions(s, cap):
    if not s.borrowed:
        yield "borrow", s._replace(borrowed=s.head, view=ORDERS[s.head])
    else:
        yield "release", s._replace(borrowed=0, view=(), cursor=0)
        if s.cursor < 12:
            member, piece = divmod(s.cursor, 3)
            actual = (s.view[member], piece)
            expected = (ORDERS[s.borrowed][member], piece)
            check(actual == expected, "mixed generation read", s)
            yield "old_after_switch" if s.borrowed != s.head else "read", s._replace(
                cursor=s.cursor + 1)

    for i, worker in enumerate(s.workers):
        if worker == DONE:
            continue
        if worker == READY:
            if s.head == 1:
                yield "publish", move(s, i, DONE, head=2, commits=s.commits + 1)
                yield "abort_before_publish", move(s, i, IDLE)
            else:
                yield "stale_writer", move(s, i, DONE)
        elif worker == IDLE:
            if s.head != 1:
                continue
            if s.cache == ALL:
                # A successful ordered owner readback is a separate premise.
                yield "verified_readback", move(s, i, READY)
                yield "refused_readback", move(s, i, DONE)
            for k, length in enumerate(SIZES):
                if s.cache & (1 << k):
                    continue
                if (s.probes < cap.probes and s.reserved + length + 1 <= cap.reserved
                        and s.retained + length <= cap.retained):
                    yield "reserve", move(s, i, k, probes=s.probes + 1,
                                          reserved=s.reserved + length + 1)
                else:
                    yield "refuse_budget", s
        else:
            # A restart loses only the outstanding probe. Its debit remains.
            yield "restart", move(s, i, IDLE)
            bit = 1 << worker
            length = SIZES[worker]
            if s.cache & bit:
                yield "duplicate_hit", move(s, i, IDLE)
            elif s.retained + length <= cap.retained:
                yield "store_verified", move(s, i, IDLE, cache=s.cache | bit,
                                              retained=s.retained + length)
            else:
                yield "refuse_retention", move(s, i, IDLE)


def invariant(s, cap):
    check(s.head == 1 + s.commits and s.commits in (0, 1), "publication count", s)
    check(s.head == 1 or s.cache == ALL, "incomplete head", s)
    check(READY not in s.workers or s.cache == ALL, "early readback", s)
    check(0 <= s.probes <= cap.probes and 0 <= s.reserved <= cap.reserved
          and 0 <= s.retained <= cap.retained, "counter bounds", s)
    size = sum(n for k, n in enumerate(SIZES) if s.cache & (1 << k))
    check(size == s.retained and s.cache.bit_count() <= s.probes
          and s.reserved >= size + s.cache.bit_count(), "stage conservation", s)
    check((not s.borrowed and not s.view and s.cursor == 0) or
          (0 < s.borrowed <= s.head and s.view == ORDERS[s.borrowed]
           and 0 <= s.cursor <= 12), "unstable borrowed roster", s)


def explore(cap, should_publish):
    initial = State()
    queue = deque([initial])
    seen = {initial}
    edges = Counter()
    reverse = defaultdict(set)
    resumed = set()
    overlap = set()
    while queue:
        s = queue.popleft()
        invariant(s, cap)
        for label, t in transitions(s, cap):
            edges[label] += 1
            reverse[t].add(s)
            if label == "restart" and s.cache and s.cache != ALL and t.workers == (IDLE, IDLE):
                resumed.add(t)
            if label == "publish" and s.borrowed == 1 and 0 < s.cursor < 12:
                overlap.add(t)
            check(s.cache & t.cache == s.cache and s.retained <= t.retained,
                  "lost staged bytes", (s, label, t))
            check((t.probes - s.probes) == int(label == "reserve"),
                  "probe debit", (s, label, t))
            check((t.reserved - s.reserved) ==
                  (SIZES[next(b for a, b in zip(s.workers, t.workers) if a != b)] + 1
                   if label == "reserve" else 0), "byte debit", (s, label, t))
            check(t.head - s.head == int(label == "publish"), "owner revision", (s, label, t))
            if s.borrowed and label != "release":
                check((s.borrowed, s.view) == (t.borrowed, t.view), "reader moved", (s, label, t))
            if t not in seen:
                seen.add(t)
                queue.append(t)
    check(bool(edges["publish"]) == should_publish, "publication reachability", cap)
    check(edges["restart"] and edges["duplicate_hit"], "empty recovery coverage", cap)
    if should_publish:
        check(edges["stale_writer"] and edges["old_after_switch"]
              and edges["refused_readback"], "empty overlap coverage", cap)
        check(any(s.head == 2 and s.borrowed == 1 and s.cursor == 12 for s in seen),
              "old reader completion", cap)
        check(any(s.head == 2 and s.borrowed == 2 and s.cursor == 12 for s in seen),
              "new reader completion", cap)
    # Reverse reachability distinguishes "some transfer can finish" from
    # "some transfer can finish after a paid interruption with saved progress".
    live = {s for s in seen if s.head == 2}
    queue = deque(live)
    while queue:
        for prior in reverse[queue.popleft()]:
            if prior not in live:
                live.add(prior)
                queue.append(prior)
    can_resume = should_publish and cap.probes >= 4 and cap.reserved >= 32774
    check(bool(resumed & live) == can_resume,
          "saved progress recovery reachability", cap)
    check(bool(overlap) == should_publish, "mid-read publication reachability", cap)
    return {"restart_states_reaching_publication": len(resumed & live),
            "mid_read_publication_states": len(overlap),
            "limits": cap._asdict(), "states": len(seen), "transitions": sum(edges.values()),
            "event_counts": dict(edges), "publication_reachable": bool(edges["publish"]),
            "violations": 0}


def report():
    scenarios = {
        "exact": (Limits(3, 32772, 32769), True),
        "extra_probe_only": (Limits(4, 32772, 32769), True),
        "one_short_retry": (Limits(4, 32774, 32769), True),
        "one_full_retry": (Limits(4, 49157, 32769), True),
        "bounded_retry": (Limits(5, 49159, 32769), True),
        "one_probe_short": (Limits(2, 32772, 32769), False),
        "one_reserved_byte_short": (Limits(3, 32771, 32769), False),
        "one_retained_byte_short": (Limits(3, 32772, 32768), False),
    }
    return {"scope": "Finite abstract safety and existential reachability only",
            "old_order": OLD, "new_order": NEW, "new_chunk_lengths": SIZES,
            "scenarios": {key: explore(*args) for key, args in scenarios.items()}}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
