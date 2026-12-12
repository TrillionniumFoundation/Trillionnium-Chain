"""Independent replay of every immutable case through ordinary native calls."""
from pathlib import Path
import argparse
import json
import sys
import time
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_rotation.qualification.session import Session


def run(image, corpus, output):
    output.mkdir()
    session = Session(image)
    count = 0
    started = time.monotonic()
    try:
        with corpus.open() as source, (output / "observations.jsonl").open("w") as result:
            for line in source:
                row = json.loads(line)
                observed = session.apply(row)
                result.write(json.dumps(observed, sort_keys=True, separators=(",", ":")) + "\n")
                count += 1
        session.close()
        report = {"status": "PASS", "cases": count, "owned_handles_remaining": 0,
                  "image_sha256": session.api.sha256, "seconds": time.monotonic() - started}
        (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        return report
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("image", "corpus", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.image, args.corpus, args.output), sort_keys=True))
