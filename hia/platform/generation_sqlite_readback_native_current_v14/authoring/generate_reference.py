"""Checked source adaptation; the original oracle is still built unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def derive(root):
    record = json.loads((HERE / "reference-edits.json").read_bytes())
    if record["schema"] != "trnm.generation-native-current-reference-authoring.v14":
        raise ValueError("Wrong source-authoring schema")
    raw = (root / record["original"]).read_bytes()
    effects = (root / record["physical_effect_source"]).read_bytes()
    if blob(raw) != record["original_git_blob"] or blob(effects) != record["physical_effect_git_blob"]:
        raise ValueError("Original fixture or actual physical effects changed")
    text = raw.decode("utf-8")
    for edit in record["edits"]:
        if text.count(edit["before"]) != 1:
            raise ValueError("Source adaptation is not unique")
        text = text.replace(edit["before"], edit["after"], 1)
    return root / record["target"], text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.reference_root.resolve(strict=True)
    subprocess.run(["bash", root / "scripts/project-preflight.sh", "--dev"],
                   cwd=root, capture_output=True, check=True, timeout=30)
    target, text = derive(root)
    if args.check:
        if target.read_text() != text:
            raise ValueError("Candidate fixture differs from its checked adaptation")
    else:
        target.write_text(text)
    print(json.dumps({"candidate_reference_sha256": hashlib.sha256(text.encode()).hexdigest(),
                      "original_oracle_unchanged": True, "execution": False}, sort_keys=True))


if __name__ == "__main__":
    main()
