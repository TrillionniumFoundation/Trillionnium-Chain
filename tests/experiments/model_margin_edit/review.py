"""Bind the calibrated V5 candidate to native decisions and the fixed panels."""
import argparse
from pathlib import Path
from panels import HERE, candidate, check, dump, full, sha
from observe import pair, fresh


def verify(folder):
    data, _ = candidate()
    trial = pair(data, folder)
    evidence = full()
    encoded = dump(evidence).encode()
    check((HERE / "counts.json").read_bytes() == encoded, "all panel details")
    compact = {k: [item["total"], item["minimum_margin"], item["paired"]["accuracy_conditions"]]
               for k, item in evidence["panels"].items()}
    h = evidence["historical"]
    return dict(native=trial, detail_digest=sha(encoded), totals_margin_pass=compact,
                all_grammar_conditions=all(v[-1] for v in compact.values()) and
                evidence["certificate"]["minimum"] > 0, minimum=evidence["certificate"]["minimum"],
                feature_cases=evidence["certificate"]["cases"],
                historic_wins=h["margin"][1], historic_losses=h["margin"][2],
                historic_non_regression=h["margin"][0] >= h["parent"][0],
                strict_gain_vs_dictionary=all(g["paired"]["beats_rule"] for g in evidence["panels"].values()),
                independent_gain=None, production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--new", type=Path, help="run Node histories in a new output directory")
    options.add_argument("--existing", type=Path, help="check a previous capture")
    args = parser.parse_args()
    if args.new:
        fresh(candidate()[0], args.new.resolve())
    path = args.new or args.existing or HERE / "observations"
    result = dump(verify(path))
    if path.resolve() == (HERE / "observations").resolve():
        check((HERE / "summary.json").read_text() == result, "captured summaries")
    print(result, end="")
