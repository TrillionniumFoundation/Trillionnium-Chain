"""Independent clock-by-clock check on small positive-service streams."""
from itertools import product

from intervals import Marks, check, classify, partition


def clock(x, gamma, delay):
    n = len(x.ready)
    next_ready = views = 0
    due = {}
    selected = []
    allowed = 0
    passed = [True] * 4
    # Process all events on a tick before checking the obligations due there.
    for tick in range(x.ready[-1] + delay + 1):
        while views < n and x.done[views] == tick:
            views += 1
        if next_ready < n and x.ready[next_ready] == tick:
            if tick >= allowed:
                selected.append(next_ready)
                due[tick+delay] = next_ready, len(selected)
                allowed = tick + gamma + delay + 1
            next_ready += 1
        if tick in due:
            packet, ordinal = due[tick]
            passed[0] &= views >= ordinal
            passed[1] &= x.admit[packet] <= tick
            passed[2] &= x.verified[packet] <= tick
            passed[3] &= views > packet
    return tuple(selected), "".join("1" if p else "0" for p in passed)


def witness():
    # Times relative to an already paced history. The first live output is eligible.
    x = Marks((0,3,4), (0,3,7), (1,4,8), (1,4,8))
    check(clock(x, 1, 1) == ((0,1), "1111"), "smaller service allowance")
    check(clock(x, 1, 2) == ((0,2), "1000"), "later selected identity")


def sweep():
    witness()
    profiles = [(0,1,0), (0,1,1), (1,1,0), (0,2,1)]
    streams = cases = intervals = changed = regressions = 0
    for gaps in product((1,2,3), repeat=3):
        r = [0]
        for gap in gaps:
            r.append(r[-1]+gap)
        for work in product(profiles, repeat=4):
            a, v, c = [], [], []
            previous = 0
            for t, (wait, validate, commit) in zip(r, work, strict=True):
                a.append(max(t, previous)+wait)
                v.append(a[-1]+validate)
                previous = v[-1]+commit
                c.append(previous)
            x = Marks(tuple(r), tuple(a), tuple(v), tuple(c))
            for gamma in range(3):
                streams += 1
                tiles = partition(x, gamma, 0, 7)
                intervals += len(tiles)
                oracle = [clock(x, gamma, d) for d in range(8)]
                for left,right,sel,*levels in tiles:
                    check(all(oracle[d][0] == sel for d in range(left, right+1)), "exact selected set")
                    check(left == 0 or oracle[left-1][0] != sel, "maximal left interval")
                    check(right == 7 or oracle[right+1][0] != sel, "maximal right interval")
                states = [key for left,right,key in classify(tiles) for _ in range(left,right+1)]
                check([key for sel,key in oracle] == states, "four exact chronological gates")
                for d, (sel, state) in enumerate(oracle):
                    cases += 1
                    if d:
                        old_sel, old = oracle[d-1]
                        check(old[0] <= state[0], "score monotonicity")
                        if sel != old_sel:
                            changed += 1
                        if old[-1] == "1" and state[-1] == "0":
                            check(sel != old_sel, "a fixed selection cannot regress")
                            regressions += 1
    return dict(streams=streams, integer_delays=cases, selection_intervals=intervals,
                changes=changed, selected_ack_regressions=regressions)


if __name__ == "__main__":
    print(sweep())
