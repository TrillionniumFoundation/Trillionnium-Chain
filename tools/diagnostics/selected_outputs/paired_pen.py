"""Stage the shared-encoder comparison alongside the unchanged Linux replay."""
import argparse
import json
import os
from pathlib import Path
import tempfile

import native_pen
import stage

BASE = "f58ce0c9d8baf9f6364f660e9186f5d500cf0ab3db95d029a82f625c627cca53"
READER = "bc0fe554ada56994d2d82bf0c32de8389e7582aa24c1964f134e511882f35909"
DECISION = "58694327a48a17f6095e7f0cbd1a6f1969861afc0bfc90be72c2ec7c91847ab5"
TESTS = "f87de9da5c1f2faeecc283b1df302274d4afd2aed579079390b3b0a313afc099"


def extend(text):
    change = native_pen.change
    text = change(text, "mod common;", "mod common;\nmod decision;\nmod dual;\nmod paired;")
    text = change(text, "u64), inflight::Loaded) {", "u64), inflight::Loaded, paired::Capture) {")
    text = change(text, "    let received = {", "    let (received, capture) = {")
    text = change(text, """        inflight::Loaded {
            raw: recovered,
            tail,
        }
""", """        (
            inflight::Loaded { raw: recovered, tail },
            paired::Capture::new(model, pin, policy),
        )
""")
    text = change(text, "downloaded), received)", "downloaded), received, capture)")
    text = change(text, "    let mut history = Vec::new();",
                  "    let mut history = Vec::new();\n    let mut shadow = paired::Replay::default();")
    text = change(text, "(current, received) =", "(current, received, captured) =")
    text = change(text, "        let release = observe::Release",
                  "        shadow.compare(op, captured);\n        let release = observe::Release")
    text = change(text, "(cold, _) = pen_transaction", "(cold, _, separate) = pen_transaction")
    text = change(text, "            assert_eq!(cold, (10, 11031));",
                  "            assert_eq!(cold, (10, 11031));\n            shadow.compare(12, separate);")
    return change(text, "    reader.close();", "    shadow.finish();\n    reader.close();")


def project(base, donor, loader, calibration, meter, shared, decisions, dest):
    stage.need(not dest.exists() and not dest.is_symlink(), "fresh private destination required")
    extra = {}
    for name, path, pin in [
        ("dual.rs", shared, READER),
        ("decision.rs", decisions / "decision.rs", DECISION),
        ("decision_tests.rs", decisions / "decision_tests.rs", TESTS),
    ]:
        value = path.read_bytes()
        stage.need(stage.digest(value) == pin, "different shared readout source")
        extra[name] = value
    extra["paired.rs"] = (stage.HERE / "paired.rs").read_bytes()
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        root = Path(temp) / "paired"
        result = native_pen.project(base, donor, loader, calibration, meter, root)
        stage.need(result["replay_sha256"] == BASE, "unexpected starting projection")
        folder = root / native_pen.TESTS / "pen_replay"
        main = folder / "main.rs"
        transformed = extend(main.read_text("utf8")).encode()
        main.write_bytes(transformed)
        stage.need(main.read_bytes() == transformed, "comparison entry point")
        for name, data in extra.items():
            with (folder / name).open("xb") as f:
                f.write(data)
            stage.need((folder / name).read_bytes() == data, "comparison readback")
        files = stage.inventory(root)
        stage.need(len(files) == 290, "projection count")
        result.update(pair_files=len(files), pair_sha256=stage.identity(files))
        root.replace(dest)
    return result


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "donor", "loader", "calibration", "meter", "shared", "decisions", "dest"):
        parser.add_argument(arg, type=Path)
    print(json.dumps(project(**vars(parser.parse_args())), sort_keys=True))
