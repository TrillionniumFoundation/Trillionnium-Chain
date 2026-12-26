"""Project three opt-in release executions. Full machine logs remain local."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import textwrap
import zlib


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def project(directory):
    records = {}
    data = {}
    for i, stem in [(454, "selector-release-extra-a-454"), (459, "selector-release-extra-a-459"),
                    (463, "selector-capacity-a")]:
        raw = (directory / (stem + ".log")).read_bytes()
        text = raw.decode()
        binary = Path(re.findall(r"Running unittests src/lib.rs \((.*)\)", text)[-1])
        tests = re.findall(r"^test (\S+) \.\.\. ", text, re.M)
        need(len(tests) == 1, "named native test")
        result = re.findall(r"^test result: (.*)$", text, re.M)
        need(len(result) == 1 and result[0].startswith("ok. 1 passed; 0 failed; 0 ignored;"), "outcome")
        data[str(i)] = dict(target=binary.name, binary_sha256=digest(binary.read_bytes()),
                            bytes=len(raw), transcript_sha256=digest(raw), name=tests[0], result=result[0])
        if i == 463:
            stages = list(re.findall(r"pon_capacity_phase_v1 (\{.*\})", text))
            need(len(stages) == 218, "capacity event count")
            records["capacity"] = ("\n".join(stages) + "\n").encode()
            data["genesis"] = re.findall(r"^authenticated full capacity: initialized (.*)$", text, re.M)[0]
            data["final"] = re.findall(r"^authenticated full capacity: accepted(.*)$", text, re.M)[0]
            data["final"] = "accepted" + data["final"]
            data["checker"] = json.loads((directory / (stem + "-check.log")).read_bytes())
    parent = directory / "select-transcript/release"
    records["verify"] = (parent / "account/observations.jsonl").read_bytes()
    records["roots"] = (parent / "root.jsonl").read_bytes()
    data["records"] = {name: {"bytes": len(b), "sha256": digest(b)} for name, b in records.items()}
    return records, data


def export(directory, output):
    records, data = project(directory)
    output.mkdir()
    for name, b in records.items():
        s = base64.b64encode(zlib.compress(b, 9)).decode("ascii")
        (output / (name + ".z64")).write_text(textwrap.fill(s, width=100) + "\n")
    (output / "execution.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("logs", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    export(args.logs, args.out)
