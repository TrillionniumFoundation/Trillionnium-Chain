"""Exercise the ordinary audit selector through both real Worker executables.

This is an independent CLI qualification, including expected failing children.
It never turns a child's refusal into a successful process record. The caller
binds the two executable identities to its actual Cargo/native observations.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import time


ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-selection-cli-qualification.v1"
MODES = ("default", "selfhost")
FORMATS = ("jsonl", "md")
INCLUDED = ("reveal_submitted", "rejected", "failed_submission", "failed_adapter")
MAX_LOG_BYTES = 64 * 1024 * 1024
NEAR_LIMIT_BYTES = MAX_LOG_BYTES - 4096
OVERSIZED_BYTES = (1 << 20) + 16384
SUCCESS_SCENARIOS = ("status-domain", "all-excluded", "empty", "oversized-status",
                     "near-journal-limit")
REFUSAL_SCENARIOS = ("late-incomplete", "late-malformed-json", "late-invalid-utf8",
                     "byte-capacity-plus-one")
DESTINATION_STATES = ("absent-parent", "existing-files")
SUCCESS_INVOCATIONS = len(MODES) * len(FORMATS) * len(SUCCESS_SCENARIOS)
REFUSAL_INVOCATIONS = (len(MODES) * len(FORMATS) * len(REFUSAL_SCENARIOS)
                       * len(DESTINATION_STATES))
STATUS_DOMAIN = (
    "", "pending", *INCLUDED, "Rejected", "REJECTED", "REVEAL_SUBMITTED",
    "Failed_Adapter", "failed_submissioN", " rejected", "rejected ", "rejected\t",
    "reveal_submitted\r\n", "\nfailed_adapter", "failed_submission\0", "\0rejected",
    "rejected\0", "未完成", "🧾", "rejected\u00a0", "ｒｅｊｅｃｔｅｄ",
    "rejected", "failed_adapter", "rejected", "reveal_submitted", "failed_submission",
)
SOURCE_PATHS = (
    "hia/platform/worker_decisions/audit_selection_cli.py",
    "hia/tests/worker_audit_original.py",
    "hia/tests/test_worker_audit_original.py",
    "hia/tests/test_worker_audit_select.py",
    "hia/tests/test_worker_audit_selection_cli.py",
    "hia/src/worker_agent/audit_select.hepta",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_selection.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-agent/src/dispatch.rs",
    "trillionnium/crates/trnm-worker-agent/src/audit.rs",
    "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def regular(path, *, allow_hardlinks=False):
    path = Path(path)
    require(path.is_file() and ".." not in path.parts
            and not any(p.is_symlink() for p in (path, *path.parents))
            and (allow_hardlinks or path.stat().st_nlink == 1),
            "Missing or aliased qualification file: " + str(path))
    return path


def file_identity(path, *, allow_hardlinks=False):
    path = regular(path, allow_hardlinks=allow_hardlinks)
    digest, length = sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1 << 20):
            digest.update(chunk)
            length += len(chunk)
    return {"bytes": length, "sha256": digest.hexdigest()}


def equal_files(first, second):
    with regular(first).open("rb") as left, regular(second).open("rb") as right:
        while True:
            a, b = left.read(1 << 20), right.read(1 << 20)
            if a != b:
                return False
            if not a:
                return True


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
                          + "\n", encoding="utf-8")


def write_new(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    Path(path).chmod(0o600)


def record(index, status):
    # Repeated request/task identifiers deliberately do not identify a unique row.
    return {
        "request_id": "repeated|鏈\r\n\0🧾" if index % 2 == 0 else f"selection-{index}",
        "task_id": (1 << 64) - 1 if index % 2 == 0 else 0,
        "channel": "fixture", "user_id": "local-test", "session_id": "selector-cli",
        "text": "full raw String selector domain", "idempotency_key": f"selector-{index}",
        "status": status, "created_at_unix_ms": 7,
        "reputation_delta": (-2, None, 0, (1 << 31) - 1)[index % 4],
    }


def encode(rows):
    return b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True,
                                separators=(",", ":")) + "\n").encode("utf-8")
                    for row in rows)


def attendance(rows):
    return [[row["request_id"], row["task_id"], row["status"]]
            for row in rows if row["status"] in INCLUDED]


def sized_status_rows(total_bytes):
    """Make an exact-size valid journal with a raw Unicode excluded middle status."""
    rows = [record(0, "rejected"), record(1, ""), record(2, "failed_adapter")]
    remaining = total_bytes - len(encode(rows))
    require(remaining >= 1, "Sized status fixture is too small")
    rows[1]["status"] = "界" * (remaining // 3) + "x" * (remaining % 3)
    require(rows[1]["status"] not in INCLUDED and len(encode(rows)) == total_bytes,
            "Sized status fixture did not retain the exact raw String extent")
    return rows


def success_rows(scenario):
    require(scenario in SUCCESS_SCENARIOS, "Unknown selection success scenario")
    if scenario == "status-domain":
        return [record(i, status) for i, status in enumerate(STATUS_DOMAIN)]
    if scenario == "all-excluded":
        return [record(i, status) for i, status in enumerate(STATUS_DOMAIN)
                if status not in INCLUDED]
    if scenario == "empty":
        return []
    return sized_status_rows(OVERSIZED_BYTES if scenario == "oversized-status"
                             else NEAR_LIMIT_BYTES)


def refusal_fixture(scenario):
    require(scenario in REFUSAL_SCENARIOS, "Unknown selection refusal scenario")
    if scenario == "byte-capacity-plus-one":
        source = encode(sized_status_rows(MAX_LOG_BYTES + 1))
        return source, b"Error: worker journal byte capacity\n", {
            "complete_valid_jsonl_before_capacity_check": True,
            "journal_bytes": MAX_LOG_BYTES + 1,
        }
    prefix = encode(sized_status_rows(OVERSIZED_BYTES))
    if scenario == "late-incomplete":
        suffix = b"{}"
        diagnostic = b"Error: incomplete worker journal record\n"
    elif scenario == "late-malformed-json":
        suffix = b"{}\n"
        diagnostic = (b"Error: invalid worker journal record\n\nCaused by:\n"
                      b"    missing field `request_id` at line 1 column 2\n")
    else:
        suffix = b"\xff\n"
        diagnostic = (f"Error: invalid utf-8 sequence of 1 bytes from index {len(prefix)}\n"
                      .encode("ascii"))
    return prefix + suffix, diagnostic, {
        "valid_prefix_bytes": len(prefix), "valid_prefix_records": 3,
        "valid_prefix_selected_records": 2, "suffix": identity(suffix),
        "late_failure_after_oversized_excluded_status": True,
    }


def metadata(path):
    entry = Path(path).lstat()
    return {name: getattr(entry, "st_" + name) for name in
            ("dev", "ino", "mode", "nlink", "uid", "gid", "size", "mtime_ns", "ctime_ns")}


def snapshot_outputs(parent, evidence, phase):
    """Capture content plus metadata without following any output-created symlink."""
    parent, evidence = Path(parent), Path(evidence)
    snapshot = {"exists": os.path.lexists(parent)}
    if snapshot["exists"]:
        snapshot["entries"] = {}
        destination = evidence / phase
        destination.mkdir(mode=0o700)
        pending = [(parent, Path("."))]
        while pending:
            path, relative = pending.pop()
            info = metadata(path)
            entry = {"metadata": info}
            mode = info["mode"]
            if stat.S_ISREG(mode):
                require(info["nlink"] == 1, "Audit CLI produced an aliased output")
                raw = path.read_bytes()
                entry["content"] = identity(raw)
                copy = destination / relative
                copy.parent.mkdir(parents=True, exist_ok=True)
                write_new(copy, raw)
            elif stat.S_ISDIR(mode):
                entry["directory"] = True
                pending.extend((child, relative / child.name) for child in
                               sorted(path.iterdir(), key=lambda p: p.name, reverse=True))
            elif stat.S_ISLNK(mode):
                entry["symlink_target"] = os.readlink(path)
            else:
                entry["special_file"] = True
            snapshot["entries"][str(relative)] = entry
    save(evidence / (phase + ".json"), snapshot)
    return snapshot


def runtime_environment():
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("TRNM_") and key not in
                   ("RUST_BACKTRACE", "RUST_LIB_BACKTRACE", "RUST_LOG")}
    environment.update(LANG="C.UTF-8", LC_ALL="C.UTF-8", RUST_BACKTRACE="0",
                       RUST_LIB_BACKTRACE="0")
    return environment


def run_process(command, cwd, evidence, *, timeout=180):
    """Record a real child's result, including exact bytes and actual nonzero rc."""
    evidence = Path(evidence)
    command = [str(part) for part in command]
    receipt = {"argv": command, "cwd": str(cwd), "timeout_seconds": timeout,
               "started_unix_ns": time.time_ns(), "launched": False,
               "timed_out": False, "returncode": None}
    save(evidence / "request.json", receipt)
    started = time.monotonic_ns()
    with (evidence / "stdout.raw").open("xb") as stdout, \
            (evidence / "stderr.raw").open("xb") as stderr:
        try:
            process = subprocess.Popen(command, cwd=cwd, env=runtime_environment(),
                                       stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       start_new_session=True)
        except OSError as error:
            receipt["launch_error"] = repr(error)
        else:
            receipt["launched"] = True
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            receipt["returncode"] = process.returncode
    receipt["elapsed_ns"] = time.monotonic_ns() - started
    receipt["stdout"] = file_identity(evidence / "stdout.raw")
    receipt["stderr"] = file_identity(evidence / "stderr.raw")
    receipt["directory"] = str(evidence)
    save(evidence / "process.json", receipt)
    return receipt


def validate_process(receipt, *, returncode, stdout, stderr):
    directory = Path(receipt["directory"])
    require(receipt["launched"] and not receipt["timed_out"]
            and receipt["returncode"] == returncode,
            "Actual selection CLI child returned an unexpected process result")
    for name, expected in (("stdout", stdout), ("stderr", stderr)):
        raw = regular(directory / (name + ".raw")).read_bytes()
        require(identity(raw) == receipt[name] and raw == expected,
                "Actual selection CLI child differs from the exact target " + name)


def source_snapshot(root=ROOT):
    return {name: file_identity(Path(root) / name) for name in SOURCE_PATHS}


def prepare_fixture(directory, source):
    directory.mkdir(mode=0o700)
    original, journal = directory / "source.raw", directory / "ingress.jsonl"
    write_new(original, source)
    write_new(journal, source)
    return {"directory": str(directory), "source": str(original), "journal": str(journal),
            "identity": identity(source)}


def invoke(directory, worker, fixture, extension, destination_state):
    directory.mkdir(mode=0o700)
    evidence = directory / "evidence"
    evidence.mkdir(mode=0o700)
    parent = directory / "destination-parent"
    destination = parent / ("export." + extension)
    if destination_state == "existing-files":
        parent.mkdir(mode=0o700)
        write_new(destination, b"existing audit output\x00must survive\r\n")
        write_new(Path(str(destination) + ".index.json"), b"existing index\xffmust survive\n")
    else:
        require(destination_state == "absent-parent", "Unknown output side-effect fixture")
    original, journal = Path(fixture["source"]), Path(fixture["journal"])
    require(file_identity(original) == fixture["identity"] and equal_files(original, journal),
            "Selection CLI fixture changed before invocation")
    before = snapshot_outputs(parent, evidence, "before")
    input_before = {"content": file_identity(journal), "metadata": metadata(journal)}
    # Cargo may hard-link its top-level binary to its own deps artifact. Match
    # the formal qualifier's executable rule; source/evidence links stay refused.
    binary_before = file_identity(worker, allow_hardlinks=True)
    receipt = run_process([worker, "export-audit", "--ingress-file", journal,
                           "--output-file", destination], directory, evidence)
    after = snapshot_outputs(parent, evidence, "after")
    input_after = {"content": file_identity(journal), "metadata": metadata(journal)}
    if input_before != input_after:
        shutil.copyfile(journal, evidence / "changed-ingress.raw")
    result = {"process": receipt, "extension": extension,
              "destination_state": destination_state, "destination": str(destination),
              "before": before, "after": after, "input_before": input_before,
              "input_after": input_after, "worker_before": binary_before,
              "worker_after": file_identity(worker, allow_hardlinks=True)}
    save(evidence / "observation.json", result)
    require(input_before == input_after and equal_files(original, journal),
            "Actual selection CLI changed its input journal")
    require(result["worker_before"] == result["worker_after"],
            "Actual selection CLI executable changed during invocation")
    return result


def validate_success(observation, expected):
    destination = Path(observation["destination"])
    extension = observation["extension"]
    index = Path(str(destination) + ".index.json")
    stdout = (f"[agent] exported audit records={len(expected)} file={destination} "
              f"index_file={index} format={'Jsonl' if extension == 'jsonl' else 'Markdown'}\n"
              .encode("utf-8"))
    validate_process(observation["process"], returncode=0, stdout=stdout, stderr=b"")
    require(observation["before"] == {"exists": False},
            "Selection success destination was not initially absent")
    entries = observation["after"].get("entries", {})
    require(set(entries) == {".", destination.name, index.name}
            and entries["."].get("directory") is True
            and all("content" in entries[name] for name in (destination.name, index.name)),
            "Actual selection CLI created unexpected output artifacts")
    payload, index_bytes = regular(destination).read_bytes(), regular(index).read_bytes()
    require(identity(payload) == entries[destination.name]["content"]
            and identity(index_bytes) == entries[index.name]["content"],
            "Actual selection CLI artifacts changed after capture")
    require(json.loads(index_bytes)["total_records"] == len(expected),
            "Actual selection CLI index attendance differs")
    if extension == "jsonl":
        exports = [json.loads(line) for line in payload.splitlines()]
        actual = [[row["request_id"], row["task_id"], row["status"]] for row in exports]
        require(actual == expected, "Actual selection CLI changed exact status attendance or order")
    else:
        header = payload.split(b"\n", 1)[0] + b"\n"
        require(payload and payload.count(header) == 1
                and len(payload.splitlines()) == len(expected) + 2,
                "Actual selection CLI Markdown row or single-header count differs")
    return {"output": identity(payload), "index": identity(index_bytes)}


def validate_refusal(observation, diagnostic):
    validate_process(observation["process"], returncode=1, stdout=b"", stderr=diagnostic)
    require(observation["before"] == observation["after"],
            "Rejected journal created or changed an output directory, file, or index")
    if observation["destination_state"] == "absent-parent":
        require(observation["after"] == {"exists": False},
                "Rejected journal created the absent output parent")
    return {"actual_returncode": observation["process"]["returncode"],
            "exact_diagnostic": identity(diagnostic), "output_state_unchanged": True}


def compare_success(observations):
    require(set(observations) == set(MODES), "Selection success Worker profile roster differs")
    artifacts = {}
    for extension in FORMATS:
        first = Path(observations["default"][extension]["destination"])
        second = Path(observations["selfhost"][extension]["destination"])
        require(equal_files(first, second) and equal_files(str(first) + ".index.json",
                                                          str(second) + ".index.json"),
                "Default/selected complete audit output or index bytes differ")
        artifacts[extension] = {"output": file_identity(first),
                                "index": file_identity(str(first) + ".index.json")}
    for mode in MODES:
        a, b = (observations[mode][extension]["destination"] + ".index.json"
                for extension in FORMATS)
        require(equal_files(a, b), "JSONL/Markdown selection indices differ")
    return {"artifacts": artifacts, "complete_output_and_index_bytes_equal": True}


def qualify(output, workers):
    """Run the fixed actual CLI roster. Expected child rc=1 stays rc=1 in evidence."""
    from hia.tests.worker_audit_original import original_audit_binding

    require(set(workers) == set(MODES), "Selection CLI requires default and selfhost Workers")
    workers = {mode: regular(Path(workers[mode]).absolute(), allow_hardlinks=True) for mode in MODES}
    require(workers["default"] != workers["selfhost"]
            and file_identity(workers["default"], allow_hardlinks=True)
            != file_identity(workers["selfhost"], allow_hardlinks=True),
            "Selection CLI requires two independently built Worker executables")
    output = Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists() and ".." not in output.parts
            and not any(path.is_symlink() for path in (output, *output.parents)),
            "Selection CLI evidence must be a fresh external nonaliased directory")
    sources = source_snapshot()
    binding = original_audit_binding()
    output.mkdir(mode=0o700)
    fixtures = output / "fixtures"
    fixtures.mkdir(mode=0o700)
    invocations = output / "invocations"
    invocations.mkdir(mode=0o700)
    report = {"schema": SCHEMA, "status": "RUNNING", "directory": str(output),
              "sources_before": sources, "audit_binding": binding,
              "workers_before": {mode: file_identity(path, allow_hardlinks=True)
                                  for mode, path in workers.items()},
              "journal_limit_bytes": MAX_LOG_BYTES, "near_limit_bytes": NEAR_LIMIT_BYTES,
              "included_exact_statuses": list(INCLUDED), "successes": {}, "refusals": {},
              "success_invocations": 0, "refusal_invocations": 0,
              "expected_refusals_are_preserved_as_nonzero_children": True}
    save(output / "result.json", report)
    try:
        for scenario in SUCCESS_SCENARIOS:
            rows = success_rows(scenario)
            source, expected = encode(rows), attendance(rows)
            maximum = max((len(row["status"].encode("utf-8")) for row in rows), default=0)
            fixture = prepare_fixture(fixtures / scenario, source)
            summary = {"fixture": fixture, "input_records": len(rows),
                       "selected_records": len(expected), "expected_attendance": expected,
                       "maximum_status_bytes": maximum, "observations": {}}
            if scenario in ("oversized-status", "near-journal-limit"):
                require(maximum > 1 << 20, "Large selection fixture lost its oversized status")
            if scenario == "near-journal-limit":
                require(len(source) == MAX_LOG_BYTES - 4096,
                        "Near-capacity selection fixture changed its exact journal extent")
            del rows, source
            report["successes"][scenario] = summary
            for mode in MODES:
                summary["observations"][mode] = {}
                for extension in FORMATS:
                    directory = invocations / f"{scenario}-{mode}-{extension}"
                    observation = invoke(directory, workers[mode], fixture, extension, "absent-parent")
                    summary["observations"][mode][extension] = observation
                    report["success_invocations"] += 1
                    save(output / "result.json", report)
                    observation["verified_artifacts"] = validate_success(observation, expected)
            summary["comparison"] = compare_success(summary["observations"])
            save(output / "result.json", report)
        for scenario in REFUSAL_SCENARIOS:
            source, diagnostic, coverage = refusal_fixture(scenario)
            fixture = prepare_fixture(fixtures / scenario, source)
            del source
            summary = {"fixture": fixture, "coverage": coverage,
                       "exact_expected_stderr": diagnostic.decode("utf-8"), "observations": {}}
            report["refusals"][scenario] = summary
            for mode in MODES:
                summary["observations"][mode] = {}
                for extension in FORMATS:
                    for state in DESTINATION_STATES:
                        name = f"{extension}-{state}"
                        directory = invocations / f"{scenario}-{mode}-{name}"
                        observation = invoke(directory, workers[mode], fixture, extension, state)
                        summary["observations"][mode][name] = observation
                        report["refusal_invocations"] += 1
                        save(output / "result.json", report)
                        observation["verified_refusal"] = validate_refusal(observation, diagnostic)
            save(output / "result.json", report)
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {mode: file_identity(path, allow_hardlinks=True)
                                    for mode, path in workers.items()}
        require(report["sources_before"] == report["sources_after"]
                and report["workers_before"] == report["workers_after"]
                and original_audit_binding() == binding,
                "Selection CLI sources or bound executables changed during observation")
        require(report["success_invocations"] == SUCCESS_INVOCATIONS
                and report["refusal_invocations"] == REFUSAL_INVOCATIONS,
                "Selection CLI actual invocation roster differs")
        report["status"] = "PASS"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = repr(error)
        save(output / "result.json", report)
        raise
    save(output / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--default-worker", type=Path, required=True)
    parser.add_argument("--selected-worker", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.output, {"default": args.default_worker, "selfhost": args.selected_worker})
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
                      "success_invocations": report["success_invocations"],
                      "refusal_invocations": report["refusal_invocations"],
                      "result": str(Path(report["directory"]) / "result.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
