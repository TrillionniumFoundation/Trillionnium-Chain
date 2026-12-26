"""Verify a test-only patch, then add two disposable negative controls for cancellation."""
import argparse
import json
from pathlib import Path
import subprocess

from public_bridge_candidate import HERE, manifest, once
import public_bridge_chain as chain
from public_bridge_trace_run import CANCEL
from public_bridge_verify import require

PATCH = HERE / "public_bridge_sync_tests.patch"
BASE = chain.CELL + "/bep52_storage/peer/"
FILES = (BASE + "tests.rs", BASE + "tests/window/parallel_controls.rs")


def patch(directory, expected):
    listing = subprocess.check_output(["git", "apply", "--numstat", PATCH], cwd=directory)
    require([row.split("\t")[2] for row in listing.decode().splitlines()] == list(FILES),
            "unexpected patch scope")
    for args in (("--check",), ()):
        subprocess.run(["git", "apply", *args, PATCH], cwd=directory, check=True)
    changed = manifest({k.removeprefix("trillionnium/"): (directory / k).read_bytes()
                        for k in FILES})
    require(changed == expected, "not the previously tested fixture")


def control(original, strict):
    name = "strict" if strict else "positive"
    text = once(original, "fn " + CANCEL, f"fn one_trigger_with_{name}_count")
    marker = "for (arrived, other) in [(left_tx, right_rx), (right_tx, left_rx)] {"
    text = once(text, marker, """for (role, (arrived, other)) in
            [(left_tx, right_rx), (right_tx, left_rx)].into_iter().enumerate() {""")
    marker = """triggered.fetch_add(1, Ordering::SeqCst);
                cancel.store(true, Ordering::Release);"""
    text = once(text, marker, """if role == 0 {
                    triggered.fetch_add(1, Ordering::SeqCst);
                    cancel.store(true, Ordering::Release);
                }""")
    marker = "assert!(triggered.load(Ordering::SeqCst) > 0);"
    text = once(text, marker, 'eprintln!("observed_cancellations={}", triggered.load(Ordering::SeqCst));\n    ' + marker)
    if not strict:
        text = once(text, "    assert_eq!(triggered.load(Ordering::SeqCst), 2);\n", "")
    return text


def add_controls(directory):
    path = directory / FILES[1]
    original = path.read_text()
    start = original.index("#[test]\nfn " + CANCEL)
    cancel = original[start:original.index("\n}", start)+2]
    path.write_text(original + "\n" + control(cancel, False) + "\n\n" + control(cancel, True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("main", "bridge", "hepta", "output"):
        parser.add_argument(arg, type=lambda p: Path(p).resolve())
    parser.add_argument("--negative-controls", action="store_true")
    args = parser.parse_args()
    sources, info = chain.build(args.main, args.bridge, args.hepta)
    chain.materialize(args.output, {"qualified": sources["qualified"]})
    directory = args.output / "qualified"
    expected = json.loads((HERE / "public_bridge_trace_results.json").read_bytes())
    patch(directory, expected["unobserved_sync"]["changed"])
    if args.negative_controls:
        add_controls(directory)
    print(info["candidate_source"])
