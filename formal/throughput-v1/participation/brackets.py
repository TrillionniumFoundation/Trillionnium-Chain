"""Conditional entry frontier with intervals for publication times."""
from dataclasses import dataclass

from entry import entry, minimum_grace, critical_graces


@dataclass(frozen=True)
class Bounds:
    """Entry as an extended integer. None denotes no admissible suffix."""
    earliest: int | None
    latest: int | None
    censored_min: int
    censored_max: int
    missed_min: int
    missed_max: int


class Publications:
    """Analyze a finite retained lineage. Other histories need separate spans."""

    def __init__(self, views, windows, end):
        self.views = tuple(views)
        self.end = end
        rows = tuple(windows)
        self.first = tuple((a, target) for a, _, target in rows)
        self.last = tuple((b, target) for _, b, target in rows)
        if any(a > b for a, b, _ in rows):
            raise ValueError("inverted release window")
        self.cuts = tuple(sorted(set(critical_graces(self.views, self.first, end))
                                 | set(critical_graces(self.views, self.last, end))))

    def bounds(self, grace):
        """Late releases relax the suffix. Early ones require at least as much."""
        lo = entry(self.views, self.last, grace, self.end)
        hi = entry(self.views, self.first, grace, self.end)
        return Bounds(lo.earliest, hi.earliest, len(hi.censored), len(lo.censored),
                      len(lo.after_deadline) + len(lo.outstanding),
                      len(hi.after_deadline) + len(hi.outstanding))

    def required_grace(self, start):
        """Smallest grace for a fixed start under each endpoint schedule.

        Call bounds again to see how many obligations extend beyond the horizon.
        """
        return (minimum_grace(self.views, self.last, start, self.end),
                minimum_grace(self.views, self.first, start, self.end))

    def frontier(self):
        """Left endpoints of constant integer-grace intervals, including zero."""
        previous = None
        for cut in self.cuts:
            value = self.bounds(cut)
            if value != previous:
                yield cut, value
                previous = value
