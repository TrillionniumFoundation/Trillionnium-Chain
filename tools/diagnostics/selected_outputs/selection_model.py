"""Enumerate bounded schedules of the local generation selector.

Three named readers, two permits, four ordered publications, one close.
A reader reserves three ordered milestones even after a denied admission.
"""
from functools import cache
from math import factorial
import json


def require(ok, name):
    if not ok:
        raise ValueError(name)


FIELDS = ("schedules", "released", "old_after_switch", "suppressed",
          "waiting", "at_capacity", "after_close", "drain_pending")


def explore(readers=3, permits=2, publications=4):
    require(1 <= readers <= 4 and 1 <= permits <= readers, "reader count")
    require(1 <= publications <= 5, "publication count")
    closed = publications + 1
    # Each entry is (milestone, reserved generation).
    # Milestones 0..3 are before entry, before decision, before drop and done.
    # Generation zero at an intermediate milestone means a padded no-op.
    initial = ((0, 0),) * readers

    @cache
    def visit(writer, rows):
        live = sum(bool(g) for _, g in rows)
        require(live <= permits, "capacity")
        require(all(0 <= g <= min(writer, publications) for _, g in rows), "selection")
        if writer == closed and all(step == 3 for step, _ in rows):
            require(live == 0, "drained")
            return (1,) + (0,) * (len(FIELDS) - 1)

        totals = [0] * len(FIELDS)

        def edge(w, state, label="", second=""):
            result = visit(w, state)
            for j, value in enumerate(result):
                totals[j] += value
            for key in (label, second):
                if key:
                    totals[FIELDS.index(key)] += result[0]

        if writer < closed:
            event = "drain_pending" if writer == publications and live else ""
            edge(writer + 1, rows, event)
        for i, (step, snap) in enumerate(rows):
            if step == 3:
                continue
            label = extra = ""
            if step == 0:
                require(snap == 0, "new request")
                if writer == closed:
                    label = "after_close"
                elif live == permits:
                    label = "at_capacity"
                elif writer == 0:
                    label = "waiting"
                else:
                    snap = writer
            elif step == 1 and snap:
                if writer == closed:
                    label = "suppressed"
                else:
                    # The output uses the reserved generation even after a switch.
                    require(0 < snap <= writer <= publications, "release")
                    label = "released"
                    if snap < writer:
                        extra = "old_after_switch"
            elif step == 2:
                snap = 0
            edge(writer, rows[:i] + ((step + 1, snap),) + rows[i + 1:], label, extra)
        return tuple(totals)

    values = dict(zip(FIELDS, visit(0, initial), strict=True))
    paths = factorial(closed + 3 * readers) // (factorial(closed) * 6 ** readers)
    require(paths == values["schedules"], "multinomial")
    outcomes = sum(values[k] for k in ("released", "suppressed", "waiting",
                                       "at_capacity", "after_close"))
    require(outcomes == readers * paths, "one outcome per reader")
    require(values["old_after_switch"] <= values["released"], "switch exposure")
    require(values["drain_pending"] <= paths, "drain points")
    if readers == permits:
        require(values["at_capacity"] == 0, "unconstrained reader count")
    if publications == 1:
        require(values["old_after_switch"] == 0, "single publication")
    values.update(readers=readers, capacity=permits, publications=publications,
                  reachable_states=visit.cache_info().currsize)
    return values


if __name__ == "__main__":
    print(json.dumps([explore(1, 1, 1), explore(2, 2, 4), explore(), explore(3, 3, 4)],
                     sort_keys=True, indent=2))
