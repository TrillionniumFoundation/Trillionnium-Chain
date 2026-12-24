"""Replay complete immutable fixture histories through the ordinary native ABI."""
from pathlib import Path
import argparse
import json
import sys
import time
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_transition.qualification.api import Api


def run(image, corpus, output):
    output.mkdir()
    api = Api(image)
    owner = None
    count = 0
    started = time.monotonic()
    try:
        with corpus.open() as source, (output / "observations.jsonl").open("w") as result:
            for line in source:
                row = json.loads(line)
                if row["kind"] == "reset":
                    if owner is not None:
                        api.drop(owner)
                    owner = api.bootstrap(bytes.fromhex(row["root"]), bytes.fromhex(row["pin"]), row["at"])
                    assert api.t["kind"](owner) == 1
                    observed = {"id": row["id"], "state": api.snapshot(owner)}
                else:
                    assert owner is not None
                    observed = api.operation(owner, row)
                result.write(json.dumps(observed, sort_keys=True, separators=(",", ":")) + "\n")
                count += 1
        api.drop(owner)
        owner = None
        assert not api.live
        report = {"status": "PASS", "cases": count, "owned_handles_remaining": len(api.live),
                  "image_sha256": api.sha256, "seconds": time.monotonic() - started}
        (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        return report
    finally:
        if owner is not None:
            api.drop(owner)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("image", "corpus", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.image, args.corpus, args.output), sort_keys=True))
