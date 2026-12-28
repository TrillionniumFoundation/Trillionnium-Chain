"""Pair native TCP output with a separately built receiver in an isolated CLI control.

The launcher executes the existing synthetic echo probe. This script independently
replays its exact argument vector against the receiver. No protected installation,
valid recovery history, model, inference or FinalUse authority is supplied.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from test_llm_cell_host_handoff import CAPS, NATIVE, SCRIPTS, fixture


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pin(stream, digest):
    stream.seek(0)
    require(hashlib.file_digest(stream, "sha256").hexdigest() == digest, "binary digest mismatch")


def transfer(f, root, env):
    command = [sys.executable, str(SCRIPTS / "run_llm_cell_native_handoff.py"), *CAPS,
               "--runtime-snapshot", str(f.args.runtime_snapshot),
               "--runtime-snapshot-sha256", f.args.runtime_snapshot_sha256,
               "--consumer-mode", "cell-host-v2", "--handoff-config", f.config_pin["path"],
               "--handoff-config-sha256", f.config_pin["sha256"], *f.operator_startup.arguments()]
    for name, value in {"chain": f.args.chain, "hepta": root / "unused-host-tree",
                        "source-parent": f.args.source_parent, "source-materials": f.args.source_materials,
                        "output": f.args.output, "python": f.args.python, "cell-bin": f.args.cell_bin,
                        "just": root / "unused-just", "hepta-target": root / "unused-target"}.items():
        command.extend(("--" + name, str(value)))
    result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=60)
    require(result.returncode == 0, "synthetic transport failed")
    host = f.value["host"]
    base = ["--host-format", "cell-v2", "--host-config", host["path"], "--host-config-sha256", host["sha256"]]
    pair = list(f.operator_startup.arguments())
    # echo's flat output only identifies arguments if no token contains whitespace.
    require(all(len(word.split()) == 1 and word.strip() == word for word in base + pair),
            "a whitespace-free temporary prefix is required for the argv probe")
    lines = result.stdout.splitlines()
    require(len(lines) == 2 and lines[1] == " ".join(base + pair), "probe argv mismatch")
    report = json.loads((f.args.output / "handoff.json").read_bytes())
    require(report["status"] == "transport-complete-handoff-pending"
            and report["native_receipt_status"] == "UNVERIFIED"
            and report["producer_exit_code_before_consumer_load"] == 0
            and report["transfer"]["within_original_deadline"] is True
            and report["transfer"]["limit_seconds"] == 35, "transport record mismatch")
    require(all(report[key] is False for key in ("installation_observed", "final_use_observed",
                                                "product_qualification", "production_activation")),
            "transport reported a downstream effect")
    require((f.args.output / "consumer-release.tcd1").read_bytes() == f.tcd
            and json.loads((f.args.output / "consumer-cell-sidecar.json").read_bytes()) == f.sidecar,
            "materialized files differ")
    return base, pair


def check(args):
    require(sys.platform == "linux" and os.geteuid() != 0, "nonroot Linux caller required")
    require(NATIVE and Path(NATIVE).is_absolute() and args.receiver.is_absolute(), "absolute native paths required")
    results = {}
    with tempfile.TemporaryDirectory() as directory, args.receiver.open("rb") as image, Path(NATIVE).open("rb") as cell:
        pin(image, args.receiver_sha256)
        pin(cell, args.cell_sha256)
        root = Path(directory)
        f = fixture(root)
        env = dict(HOME=directory, PATH=os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1", **f.environment)
        base, pair = transfer(f, root, env)
        # All receiver calls are separate child processes. Use an explicit
        # configuration stop before any Fleet or recovery admission is possible.
        env["HEPTA_AGENT_GENERATION"] = "unset-for-cli-control"

        def expect(case, argv, status, *required):
            result = subprocess.run(argv, executable=f"/proc/self/fd/{image.fileno()}",
                                    pass_fds=(image.fileno(),), cwd=root, env=env,
                                    capture_output=True, text=True, timeout=10)
            message = result.stdout + result.stderr
            require(result.returncode == status and all(s in message for s in required),
                    "unexpected receiver outcome at " + case)
            results[case] = status

        owner = [str(args.receiver)]
        expect("help", owner + base[:2] + ["--help"], 0, "--host-format owner-v1|owner-v2|cell-v2",
               pair[0] + " ABSOLUTE_JSON", pair[2] + " ABSOLUTE_JSON")
        expect("helper", ["apply_patch", *base[:2]], 2, "apply_patch accepts exactly one argument")
        expect("neither", owner + base, 1, pair[0] + " is required")
        expect("only_trust", owner + base + pair[2:], 1, pair[0] + " is required")
        expect("only_frontier", owner + base + pair[:2], 1, pair[2] + " is required")
        expect("both_stop_at_identity", owner + base + pair, 1, "HEPTA_AGENT_GENERATION", "unsigned integer")
        require(not (root / "must-not-claim-a-model-run").exists() and not (root / "not-opened.control").exists(),
                "model or journal artifact appeared")
        pin(image, args.receiver_sha256)
        pin(cell, args.cell_sha256)
        with Path(NATIVE).open("rb") as current:
            pin(current, args.cell_sha256)
    return {"schema": "cell-receiver-cli-control-v1", "cell_sha256": args.cell_sha256,
            "receiver_sha256": args.receiver_sha256, "exit_codes": results, "synthetic_transport": True,
            "separate_cli_replay": True, "installed_image_verified": False,
            "recovery_admitted": False, "model_loaded": False, "final_use_observed": False,
            "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receiver", type=Path, required=True)
    parser.add_argument("--receiver-sha256", required=True)
    parser.add_argument("--cell-sha256", required=True)
    print(json.dumps(check(parser.parse_args()), sort_keys=True))
