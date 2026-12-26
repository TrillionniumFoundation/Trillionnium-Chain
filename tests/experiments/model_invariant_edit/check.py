"""Compare the two fixed panels and keep the stricter second-panel decision."""
import argparse
from pathlib import Path
from learn import HERE, check, dump, sha
from measure import evaluate, frozen
from observe import pair


def verify(path):
    data, _ = frozen()
    chain = pair(data, path)
    result = evaluate()
    raw = dump(result).encode()
    check(raw == (HERE / "measurements.json").read_bytes(), "rebuild all measures")
    decisions = [result[k]["comparisons"]["coordinate"] for k in ("first", "second")]
    misses = sum(512 - hist[y] for _, y, _, _, _, hist in result["all_names"])
    return dict(native=chain, measurements=sha(raw), panel_pass=[r["accuracy_conditions"] for r in decisions],
                strict_advantage_over_rule=[r["beats_rule"] for r in decisions],
                all_names_correct=result["all_names_correct"], feature_cases=len(result["all_names"]) * 512,
                feature_misses=misses, primary_second_panel=decisions[1]["accuracy_conditions"],
                independent_use=None, production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="?", type=Path, default=HERE / "observations")
    args = parser.parse_args()
    out = dump(verify(args.records))
    if args.records.resolve() == (HERE / "observations").resolve():
        check((HERE / "summary.json").read_text() == out, "summary")
    print(out, end="")
