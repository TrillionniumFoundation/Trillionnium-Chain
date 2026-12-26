"""Keep unproved input premises separate from measured credit and qualification status."""
import json
from pathlib import Path
import subprocess
import sys

from bounds import exact, min_items, need, pack, range_bound

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "confirmation_work_windows"


def inputs():
    raw = subprocess.check_output([sys.executable, "-B", "verify.py"], cwd=BASE)
    need(raw == (BASE/"summary.json").read_bytes(), "mismatched source")
    records = json.loads(raw)["paths"]
    for i, name in enumerate(("even", "pulse", "graded")):
        rows = json.loads((BASE/f"observations/trial-{i*2}.json").read_bytes())
        credit = [b[2] for b in rows]
        need(sum(credit) == records[name]["recorded"]["credit"] and len(credit) == 80, "history")
        yield name, credit


def evaluate():
    result = []
    for name, credit in inputs():
        for p, q in ((1, 2), (2, 3), (3, 4)):
            one = min_items(credit, p, q)
            coarse = range_bound(credit, p, q)
            for width in (4, 6, 8):
                counts = {}
                for all_lengths, tag in [(False, "fixed"), (True, "at_least")]:
                    best, peak = exact(credit, p, q, width, all_lengths)
                    disjoint = pack(credit, p, q, width, all_lengths)
                    need(0 <= disjoint <= best <= len(credit), "count bounds")
                    counts[tag] = dict(disjoint=disjoint, sharp=best, peak_states=peak)
                need(coarse <= one <= counts["at_least"]["sharp"], "whole-interval implication")
                need(counts["fixed"]["sharp"] <= counts["at_least"]["sharp"], "nested conditions")
                result.append(dict(clock=name, length=len(credit), credit=sum(credit),
                                   assumed_share=[p, q], width=width, range_only=coarse,
                                   one_interval=one, **counts))
    return dict(native_qualified_share=None, observed_labels=0, stability_proved=False,
                probability_bound=None, production=False, conditional_results=result)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, sort_keys=True))
