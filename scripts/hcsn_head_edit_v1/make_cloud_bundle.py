"""Create a public-code-only HeptaRuntime source bundle; never include inputs."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("select", "evaluate"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    names = ["head_edit_v1.py", "patch_models.py", "video_metrics.py", "pinned_upstream/model.py",
             "pinned_upstream/config.py", "PROTOCOL_V1.md", "UPSTREAM_PROVENANCE.json", "LICENSE.upstream.txt"]
    if args.mode == "evaluate":
        names.append("evaluate_frozen_v1.py")
    files = {name: (root / name).read_text() for name in names}
    hashes = {name: hashlib.sha256(body.encode()).hexdigest() for name, body in files.items()}
    entry = "head_edit_v1.py" if args.mode == "select" else "evaluate_frozen_v1.py"
    source = ("# Public code only. Private inputs are provided by HeptaRuntime.\n"
              "import hashlib, json, pathlib, runpy, sys\n"
              "files = json.loads(" + repr(json.dumps(files, sort_keys=True)) + ")\n"
              "hashes = json.loads(" + repr(json.dumps(hashes, sort_keys=True)) + ")\n"
              "root = pathlib.Path('science')\nroot.mkdir(mode=0o700, exist_ok=False)\n"
              "for name, body in files.items():\n"
              "    raw = body.encode()\n"
              "    if hashlib.sha256(raw).hexdigest() != hashes[name]: raise ValueError('source identity')\n"
              "    target = root / name\n    target.parent.mkdir(parents=True, exist_ok=True)\n"
              "    with target.open('xb') as handle: handle.write(raw)\n"
              "sys.path.insert(0, str(root.resolve()))\n"
              "runpy.run_path(str(root / " + repr(entry) + "), run_name='__main__')\n")
    raw = source.encode()
    if len(raw) > 262144:
        raise ValueError("Colab source bundle exceeds declared source limit")
    with args.output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"mode": args.mode, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "source_files": hashes, "private_data_included": False}, sort_keys=True))


if __name__ == "__main__":
    main()
