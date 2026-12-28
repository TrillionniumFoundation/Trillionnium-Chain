"""Run the three ignored controls against a new release build in a private export."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from analyze import observe, check


def select_artifacts(out, roster):
    targets = {x["target"]: x for x in roster}
    root = out / "src/trillionnium/crates/trnm-pon-node"
    items = {}
    for line in (out / "build.jsonl").read_text().splitlines():
        value = json.loads(line)
        if value["reason"] != "compiler-artifact" or not value.get("executable"):
            continue
        name = value["target"]["name"]
        if name not in targets:
            continue
        want_test = "exact" in targets[name]
        if value["profile"]["test"] is not want_test:
            continue
        src = root / (f"tests/{name}.rs" if want_test else "src/main.rs")
        path = Path(value["executable"]).resolve(strict=True)
        check(src == Path(value["target"]["src_path"]).resolve(strict=True), "source mismatch")
        check(name not in items and value["fresh"] is False, "unexpected reuse")
        check(path.is_relative_to(out / "target/release") and path.is_file(), "file scope")
        items[name] = path
    check(set(items) == set(targets) and len(set(items.values())) == 4, "executable roster")
    return items


def digest(paths):
    return {k: sha256(p.read_bytes()).hexdigest() for k, p in paths.items()}


def main(out):
    roster = observe("binaries")["executables"]
    paths = select_artifacts(out, roster)
    first = digest(paths)
    (out / "digests.json").write_text(json.dumps(first, sort_keys=True))
    crate = out / "src/trillionnium/crates/trnm-pon-node"
    for row in roster:
        if "exact" not in row:
            continue
        name = row["target"]
        env = dict(os.environ, CARGO_MANIFEST_DIR=str(crate), CARGO_PKG_NAME="trnm-pon-node",
                   CARGO_MANIFEST_PATH=str(crate/"Cargo.toml"))
        env[row["output"]] = str(out / row["dir"])
        check(first == digest(paths), "executable changed")
        args = [paths[name], "--exact", row["exact"], "--ignored", "--nocapture"]
        log = out / (name + ".log")
        with log.open("xb") as f:
            subprocess.run(args, env=env, cwd=crate, stdout=f, stderr=subprocess.STDOUT, check=True)
        text = log.read_text()
        ok = re.findall(r"^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;", text, re.M)
        check(ok == [("ok", "1", "0", "0")] and "test " + row["exact"] in text, name)
        check(first == digest(paths), "executable changed")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
