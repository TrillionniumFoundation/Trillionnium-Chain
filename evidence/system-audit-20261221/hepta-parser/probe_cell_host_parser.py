#!/usr/bin/env python3
"""Execute the reviewed, unchanged Hepta parser against Chain's actual Cell-v2 argv.

This standalone source-pair diagnostic compiles only the existing std-only parser.
It never runs a daemon, opens owner state, installs a model or grants FinalUse.
A parser rejection exits 2. A parser acceptance still exits 3 (runtime unqualified).
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

CHAIN_COMMIT = "5c2631ba6723e8b65d683e365fe61103370c8771"
CHAIN_BLOB = "ba245691983091df938d538d4095c9dcfc8c6989"
PARSER_BLOB = "c8d43e5469dacbe094a7ef40f7d0c2132dfe4586"
HEPTA_COMMITS = ("7e6060e2290d126527565933ba74a50836990ed0",
                 "ef04ac6c05bdcfe75ecc25e0a5a240b75a7070a9")
MAX_SOURCE = 2 * 1024 * 1024
HARNESS = """#[path = "native_cli.rs"]
mod native_cli;
fn main() {
    match native_cli::parse(std::env::args().skip(1)) {
        Ok(value) => println!("{value:?}"),
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(2);
        }
    }
}
"""
OWNER_PLACEHOLDERS = {
    "executable": {"path": "/source-probe/no-daemon"},
    "host": {"path": "/source-probe/no-owner.json", "sha256": "00" * 32},
}
NATIVE_CONTROL = [
    "--profile", "native-app-server", "--agentd-socket", "/source-probe/no-socket",
    "--agent-id", "parser-control", "--generation", "1", "--model", "parser-control",
    "--journal", "/source-probe/no-journal", "--request-id", "parser-control",
    "--maximum-in-flight", "1", "--final-use-authority-config", "/source-probe/no-authority",
]


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def reviewed_source(path, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError("source must be an existing regular file: " + str(path))
    with path.open("rb") as stream:
        raw = stream.read(MAX_SOURCE + 1)
    if len(raw) > MAX_SOURCE or git_blob(raw) != expected:
        raise ValueError("reviewed source identity mismatch: " + str(path))
    raw.decode("utf-8")
    return raw


def producer_arguments(raw):
    """Read the one existing execve argv expression without importing its module."""
    tree = ast.parse(raw)
    plans = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Plan"]
    if len(plans) != 1:
        raise ValueError("expected the original Plan")
    methods = [node for node in plans[0].body
               if isinstance(node, ast.FunctionDef) and node.name == "exec_owner"]
    if len(methods) != 1:
        raise ValueError("expected the original exec_owner")
    calls = [node for node in ast.walk(methods[0])
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and isinstance(node.func.value, ast.Name)
             and node.func.value.id == "os" and node.func.attr == "execve"]
    if len(calls) != 1 or len(calls[0].args) != 3 or calls[0].keywords:
        raise ValueError("expected one original three-argument execve")

    def literal(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id == "self" and node.attr == "value"):
            return OWNER_PLACEHOLDERS
        if isinstance(node, ast.Subscript):
            container, key = literal(node.value), literal(node.slice)
            if not isinstance(container, dict) or key not in container:
                raise ValueError("unreviewed argv field")
            return container[key]
        raise ValueError("unreviewed executable argv expression")

    expression = calls[0].args[1]
    if not isinstance(expression, ast.List):
        raise ValueError("expected original literal argv list")
    values = [literal(item) for item in expression.elts]
    if not values or not all(isinstance(item, str) for item in values):
        raise ValueError("invalid original argv")
    return values


def command(argv, timeout):
    run = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
    return {"argv": [str(value) for value in argv], "returncode": run.returncode,
            "stdout": run.stdout, "stderr": run.stderr}


def probe(chain_path, parser_path, rustc, hepta_commit, output):
    if output.exists() or output.is_symlink():
        raise ValueError("refusing to replace existing diagnostic output")
    chain = reviewed_source(chain_path, CHAIN_BLOB)
    parser = reviewed_source(parser_path, PARSER_BLOB)
    argv = producer_arguments(chain)
    if hepta_commit not in HEPTA_COMMITS:
        raise ValueError("unreviewed Hepta source commit")
    compiler = command([rustc, "--version", "--verbose"], 15)
    if compiler["returncode"] != 0:
        raise ValueError("compiler identity unavailable")
    with tempfile.TemporaryDirectory(prefix="cell-host-parser-") as directory:
        root = Path(directory)
        (root / "native_cli.rs").write_bytes(parser)
        (root / "probe.rs").write_text(HARNESS, encoding="utf-8")
        binary = root / "parser-probe"
        build = command([rustc, "--edition=2024", "-O", str(root / "probe.rs"),
                         "-o", str(binary)], 60)
        if build["returncode"] != 0:
            raise ValueError("unchanged original parser did not compile: " + build["stderr"][:4096])
        help_control = command([binary, "--help"], 5)
        native_control = command([binary, *NATIVE_CONTROL], 5)
        observed = command([binary, *argv[1:]], 5)
        if (help_control["returncode"] != 0 or help_control["stdout"].strip() != "Help"
                or native_control["returncode"] != 0
                or not native_control["stdout"].startswith("Run(")):
            raise ValueError("original native parser positive controls failed")
        if (chain_path.read_bytes() != chain or parser_path.read_bytes() != parser
                or (root / "native_cli.rs").read_bytes() != parser):
            raise ValueError("source changed during parser observation")
        binary_sha = sha256(binary.read_bytes())
    rejected = observed["returncode"] == 2 and observed["stderr"].strip() == "unknown argument: --host-format"
    accepted = observed["returncode"] == 0
    if not rejected and not accepted:
        raise ValueError("unexpected parser result: " + json.dumps(observed))
    report = {
        "schema": "trnm-cell-host-parser-preflight-v1",
        "status": "INCOMPATIBLE_STANDARD_WORKER_ARGUMENTS" if rejected else "PARSER_ACCEPTED_RUNTIME_UNQUALIFIED",
        "scope": "original-std-only-parser-execution; not daemon or owner execution",
        "chain_commit": CHAIN_COMMIT, "chain_blob": CHAIN_BLOB, "chain_sha256": sha256(chain),
        "hepta_commit": hepta_commit, "hepta_parser_blob": PARSER_BLOB,
        "hepta_parser_sha256": sha256(parser), "wrapper_sha256": sha256(HARNESS.encode()),
        "compiler": compiler, "build": build, "binary_sha256": binary_sha,
        "producer_argv": argv, "positive_controls": [help_control, native_control],
        "actual_parser_observation": observed, "original_parser_bytes_unchanged": True,
        "full_daemon_executed": False, "owner_state_opened": False,
        "binary_compatibility_verified": False, "installation_observed": False,
        "hepta_final_use_accepted": False, "production_activation": False,
        "authority": "DENY_ALL",
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    return report, 2 if rejected else 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chain-producer", type=Path, required=True)
    parser.add_argument("--hepta-parser", type=Path, required=True)
    parser.add_argument("--hepta-commit", choices=HEPTA_COMMITS, required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report, exit_code = probe(args.chain_producer, args.hepta_parser, args.rustc,
                                  args.hepta_commit, args.output)
    except (OSError, ValueError, SyntaxError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"schema": "trnm-cell-host-parser-preflight-v1",
                          "status": "PROBE_REFUSED", "error": str(error),
                          "production_activation": False, "authority": "DENY_ALL"}))
        return 4
    print(json.dumps({"status": report["status"], "output": str(args.output),
                      "runtime_qualified": False, "authority": "DENY_ALL"}))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
