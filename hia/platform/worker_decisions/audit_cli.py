"""Observe actual audit CLI artifacts in both ordinary Worker profiles."""
from __future__ import annotations

import json
from pathlib import Path

from . import static_build as native

require, identity, save = native.require, native.identity, native.save
SCHEMA = "trnm.worker-decisions-audit-cli.v2"
INCLUDED = ("reveal_submitted", "rejected", "failed_submission", "failed_adapter")
EXCLUDED = ("pending", "Rejected", "rejected ", " rejected", "failed_adapter ",
            "", "REVEAL_SUBMITTED", "reveal_submitted\r", "未完成")
ARTIFACTS = ("export.jsonl", "export.jsonl.index.json", "export.md", "export.md.index.json")
SCENARIOS = ("mixed", "all-excluded", "empty", "oversized")
INVOCATIONS_PER_MODE = 2 * len(SCENARIOS)


def record(index, delta, status):
    row = {
        "request_id": "repeat|鏈🧾\r\n" if index % 7 == 0 else f"audit-{index}-鏈🧾",
        "task_id": (1 << 64) - 1 if index % 5 == 0 else 100 + index % 11,
        "channel": "fixture", "user_id": "local-test", "session_id": "audit-cli",
        "text": "ordinary audit export fixture", "idempotency_key": f"audit-id-{index}",
        "status": status, "created_at_unix_ms": 7,
        "provider_request_id": None if index % 3 == 0 else "  request|鏈  ",
    }
    if delta is not None or index % 2 == 0:
        row["reputation_delta"] = delta
    schema = (None, "", "llm.v1", "LLM.v2", "LLM V2", "unknown")[index % 6]
    if schema is not None:
        row["provenance_schema_version"] = schema
    if index % 4:
        row["llm_provenance"] = {
            "provider": "  fixture|provider  ", "model": "  model-鏈  ", "adapter": "  local  ",
            "agent_protocol": "a2a" if index % 2 else "mcp",
            "compliance_profile": "cn-pii-restricted" if index % 2 else None,
        }
    return row


def fixtures():
    deltas = [None, -(1 << 31), -(1 << 31) + 1, -4, -3, -2, -1, 0, 1, 2, 3, 4,
              (1 << 31) - 2, (1 << 31) - 1]
    # Fixed seeded signed samples; no environment, clock or process RNG input.
    state = 0x12345678
    for _ in range(32):
        state = (1664525 * state + 1013904223) & 0xffffffff
        deltas.append(state if state < 1 << 31 else state - (1 << 32))
    mixed, selected = [], []
    for index, delta in enumerate(deltas):
        if index < len(EXCLUDED):
            mixed.append(record(1000 + index, None, EXCLUDED[index]))
        for offset, status in enumerate(INCLUDED):
            row = record(index * len(INCLUDED) + offset, delta, status)
            mixed.append(row)
            selected.append((row["request_id"], row["task_id"], status))
    # 524,288-byte fragment boundaries split this three-byte UTF-8 scalar.
    # Keep an excluded large row between selected rows to exercise the actual
    # filter-before-conversion route without admitting a whole-report wire cap.
    large_id = "界" * 400_001 + "|tail\r\n\0🧾"
    oversized = [record(4001, -2, "reveal_submitted"),
                 record(4002, None, "failed_adapter"),
                 record(4003, 1, "Rejected"),
                 record(4004, -1, "failed_submission")]
    for index, suffix in ((0, "first"), (2, "excluded"), (3, "last")):
        oversized[index]["request_id"] = large_id + suffix
    oversized_selected = [(row["request_id"], row["task_id"], row["status"])
                          for row in oversized if row["status"] in INCLUDED]
    return {
        "mixed": (mixed, selected),
        "all-excluded": ([record(2000 + i, -1, status) for i, status in enumerate(EXCLUDED)], []),
        "empty": ([], []),
        "oversized": (oversized, oversized_selected),
    }


def encode(rows):
    return b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True,
                                separators=(",", ":")) + "\n").encode("utf-8") for row in rows)


def read_artifact(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Audit CLI evidence is missing or aliased: " + str(path))
    return path.read_bytes()


def observe(commands, directory, worker, runtime, mode):
    require(mode in ("default", "selfhost"), "Unexpected audit CLI Worker profile")
    directory, worker = Path(directory), Path(worker)
    directory.mkdir(mode=0o700)
    binary_before = identity(worker.read_bytes())
    result = {"schema": SCHEMA, "mode": mode, "directory": str(directory),
              "worker_before": binary_before, "scenarios": {}, "invocations": 0}
    for scenario, (rows, expected) in fixtures().items():
        private = directory / scenario
        private.mkdir(mode=0o700)
        journal = private / "ingress.jsonl"
        source = encode(rows)
        with journal.open("xb") as stream:
            stream.write(source)
        journal.chmod(0o600)
        observation = {"input": identity(source), "input_records": len(rows),
                       "selected_records": len(expected), "commands": {}, "artifacts": {}}
        result["scenarios"][scenario] = observation
        save(private / "observation.json", observation)
        for extension in ("jsonl", "md"):
            destination = private / ("export." + extension)
            process = commands.run(mode + "-audit-" + scenario + "-" + extension,
                [worker, "export-audit", "--ingress-file", journal, "--output-file", destination],
                env=runtime, cwd=private, timeout=30)
            observation["commands"][extension] = commands.records[-1]["directory"]
            result["invocations"] += 1
            require(not process.stderr, "Actual audit CLI emitted unexpected stderr")
            require(read_artifact(journal) == source, "Actual audit CLI changed its ingress input")
            for path in (destination, private / (destination.name + ".index.json")):
                observation["artifacts"][path.name] = identity(read_artifact(path))
            observation["input_after"] = identity(read_artifact(journal))
            save(private / "observation.json", observation)
        exports = [json.loads(line) for line in read_artifact(private / "export.jsonl").splitlines()]
        observed = [(row["request_id"], row["task_id"], row["status"]) for row in exports]
        require(observed == expected, "Actual audit CLI changed fixture attendance or ordering")
        json_index = read_artifact(private / "export.jsonl.index.json")
        require(json_index == read_artifact(private / "export.md.index.json")
                and json.loads(json_index)["total_records"] == len(expected),
                "Actual audit CLI formats disagree on their record index")
        markdown = read_artifact(private / "export.md")
        require(markdown, "Actual audit CLI omitted its Markdown header")
        if scenario == "oversized":
            maximum_cell = max(len(row[0].encode("utf-8")) for row in expected)
            first_line = markdown.split(b"\n", 1)[0] + b"\n"
            require(maximum_cell > 1 << 20 and len(markdown) > 2 << 20
                    and markdown.count(first_line) == 1,
                    "Actual audit CLI did not preserve one complete oversized multirow report")
            observation["oversized"] = {"maximum_selected_text_cell_bytes": maximum_cell,
                                        "markdown_bytes": len(markdown), "header_occurrences": 1}
            save(private / "observation.json", observation)
    result["worker_after"] = identity(worker.read_bytes())
    require(result["worker_after"] == binary_before, "Actual audit CLI Worker executable changed")
    require(result["invocations"] == INVOCATIONS_PER_MODE, "Actual audit CLI invocation roster differs")
    save(directory / "result.json", result)
    return result


def compare(modes):
    observations = {mode: modes[mode]["audit_cli_observations"] for mode in ("default", "selfhost")}
    for mode, row in observations.items():
        require(row["schema"] == SCHEMA and row["mode"] == mode
                and row["invocations"] == INVOCATIONS_PER_MODE
                and set(row["scenarios"]) == set(SCENARIOS)
                and row["worker_before"] == row["worker_after"],
                "Audit CLI observation roster or executable identity differs")
    comparisons = {}
    for scenario in SCENARIOS:
        checked = {}
        for mode, row in observations.items():
            private = Path(row["directory"]) / scenario
            observation = row["scenarios"][scenario]
            raw = {name: read_artifact(private / name) for name in ("ingress.jsonl", *ARTIFACTS)}
            require(observation["input"] == observation["input_after"] == identity(raw["ingress.jsonl"])
                    and set(observation["artifacts"]) == set(ARTIFACTS)
                    and set(observation["commands"]) == {"jsonl", "md"}
                    and all(observation["artifacts"][name] == identity(raw[name]) for name in ARTIFACTS),
                    "Audit CLI evidence changed after its actual invocation")
            checked[mode] = raw
        require(checked["default"] == checked["selfhost"],
                "Default/selected actual audit CLI input or full output bytes differ: " + scenario)
        default = observations["default"]["scenarios"][scenario]
        selected = observations["selfhost"]["scenarios"][scenario]
        require((default["input_records"], default["selected_records"]) ==
                (selected["input_records"], selected["selected_records"]),
                "Default/selected audit CLI attendance evidence differs")
        if scenario == "oversized":
            require(default["oversized"] == selected["oversized"]
                    and default["oversized"]["markdown_bytes"] == len(checked["default"]["export.md"])
                    and default["oversized"]["header_occurrences"] == 1,
                    "Default/selected oversized audit CLI evidence differs")
        comparisons[scenario] = {
            "input_records": default["input_records"], "selected_records": default["selected_records"],
            "files": {name: identity(raw) for name, raw in checked["default"].items()},
            "full_input_and_output_bytes_equal": True,
        }
        if scenario == "oversized":
            comparisons[scenario]["oversized"] = dict(default["oversized"])
    return {"schema": SCHEMA, "invocations_per_mode": INVOCATIONS_PER_MODE, "scenarios": comparisons,
            "all_actual_export_artifacts_equal": True}
