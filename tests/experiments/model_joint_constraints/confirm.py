"""Rebuild the arithmetic from the stored integer solution and check paired Node observations."""
import argparse
from pathlib import Path
from maps import HERE, check, dump, sha, recover
from evaluate import results
from observe import pair, fresh


def verify(folder):
    data, _, _ = recover()
    counts = results()
    stored = (HERE / "arithmetic.json").read_bytes()
    check(dump(counts).encode() == stored, "arithmetic")
    trial = pair(data, folder)
    main = counts["exposed"]["joint"]
    check(trial["score"] == main["score"], "confirmed score")
    return dict(native=trial, arithmetic=sha(stored), exposed_history=main["strict_history"],
                exposed_feature_cases=main["finite"]["strict"], historical_margin=main["bounds"]["history"],
                grammar_margin=main["finite"]["minimum"], independent_tasks=0, real_generalization=None,
                training_performance_gain=None, production_activation=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    options = ap.add_mutually_exclusive_group()
    options.add_argument("--fresh", type=Path)
    options.add_argument("--records", type=Path)
    args = ap.parse_args()
    if args.fresh:
        fresh(recover()[0], args.fresh.resolve())
    path = args.fresh or args.records or HERE / "observations"
    s = dump(verify(path))
    if path.resolve() == (HERE / "observations").resolve():
        check((HERE / "summary.json").read_text() == s, "summary")
    print(s, end="")
