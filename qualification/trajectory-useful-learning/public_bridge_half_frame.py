"""Pair the original partial-frame timeout with a clean early EOF in test processes."""
import argparse
import json
from pathlib import Path
import subprocess

from public_bridge_candidate import HERE, once
import public_bridge_chain as chain
from public_bridge_faults import FILES, patch
from public_bridge_trace_run import PARTIAL
from public_bridge_verify import require

HALF_PATCH = HERE / "public_bridge_half_frame.patch"
REASON = 'assert!(session.refusals()[0].1.contains("BEP52 original deadline"));'


def negative(original, strict):
    kind = "strict" if strict else "count"
    body = once(original, "fn " + PARTIAL, "fn early_eof_" + kind)
    body = once(body, "thread::sleep(Duration::from_millis(250));",
                "stream.shutdown(std::net::Shutdown::Write)?;")
    log = """eprintln!("test_partial deadline_refusal={}", session.refusals()[0].1.contains("BEP52 original deadline"));"""
    return once(body, REASON, (log + "\n    " + REASON) if strict else log)


def strengthen(directory, controls):
    listing = subprocess.check_output(["git", "apply", "--numstat", HALF_PATCH], cwd=directory)
    require(listing.decode().splitlines() == ["3\t0\t" + FILES[1]], "only three test checks")
    subprocess.run(["git", "apply", "--check", HALF_PATCH], cwd=directory, check=True)
    subprocess.run(["git", "apply", HALF_PATCH], cwd=directory, check=True)
    if controls:
        path = directory / FILES[1]
        original = path.read_text()
        start = original.index("#[test]\nfn " + PARTIAL)
        partial = original[start:original.index("\n}", start)+2]
        path.write_text(original + "\n" + negative(partial, False)
                        + "\n\n" + negative(partial, True) + "\n")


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
    strengthen(directory, args.negative_controls)
    print(info["candidate_source"])
