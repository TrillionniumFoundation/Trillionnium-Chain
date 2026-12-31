#!/usr/bin/env python3
"""V2 complete-partition native head execution and cold readback.

The actual evaluator, owned process measurement and native arithmetic stay V1.
This new admission/run/completion namespace binds every supplied partition body.
It does not authenticate original data, replay a trainer, adopt a head or pay work.
"""
import argparse
import os
from pathlib import Path
import sys

import dev_native_head_evaluation as native
import dev_native_head_partitions_v2 as partitions

ADMISSION = "trnm-native-head-learning-admission-v2"
RUN = "trnm-native-head-learning-run-v2"
COMPLETION = "trnm-native-head-learning-completion-v2"
SCOPE = native.SCOPE
FALSE_FLAGS = dict(native.FALSE_FLAGS)
SOURCES = ("dev_native_head_evaluation_v2.py", "dev_native_head_partitions_v2.py", *native.SOURCES)
ADMISSION_FIELDS = ("schema operation_id scope source_pair native_executable "
    "native_executable_sha256 native_build_manifest_sha256 semantic_pins "
    "parent candidate partition_set execution_limits selection_rule").split()
owned = native.owned
require, canonical, sha, digest = native.require, native.canonical, native.sha, native.digest


def _prepare(admission_raw, expected_admission_sha256, partition_directory):
    native.hex_pin(expected_admission_sha256, "independent admission")
    require(sha(admission_raw) == expected_admission_sha256, "independent V2 admission pin differs")
    declaration = owned.decode(admission_raw)
    native.fields(declaration, ADMISSION_FIELDS, "V2 admission")
    require(declaration["schema"] == ADMISSION and declaration["scope"] == SCOPE,
            "V2 admission namespace differs")
    for arm in ("parent", "candidate"):
        native.validate_head(declaration[arm])
    snapshot = partitions.read_partitions(partition_directory, declaration["partition_set"],
        declaration["parent"]["input_width"], declaration["parent"]["action_ids"])
    # Only this private immutable snapshot is projected into the unchanged native protocol.
    admission = {key: value for key, value in declaration.items() if key != "partition_set"}
    admission["schema"] = native.ADMISSION
    admission["training_rows"] = [{key: row[key] for key in native.ROW_META}
                                  for row in snapshot.rows("training")]
    admission["evaluation_rows"] = [dict(row, partition=role)
        for role in ("future", "retention") for row in snapshot.rows(role)]
    admission["next_use_rows"] = snapshot.rows("next_use")
    native.validate_admission(admission)
    return declaration, admission, snapshot


def source_bytes():
    return {name: owned.read_bytes(Path(__file__).with_name(name), 2 * 1024 * 1024) for name in SOURCES}


def _validate_run(run, admission_raw, build_raw, snapshot):
    native.fields(run, {"schema", "scope", "admission_sha256", "build_manifest_sha256",
        "partition_set_sha256", "output_directory", "supervisor_executable",
        "supervisor_executable_sha256", "source_sha256", "caller_wait4_abi", *FALSE_FLAGS}, "V2 run")
    require(run["schema"] == RUN and run["scope"] == SCOPE
            and run["admission_sha256"] == sha(admission_raw)
            and run["build_manifest_sha256"] == sha(build_raw)
            and run["partition_set_sha256"] == digest(snapshot.manifest()), "V2 run binding differs")
    native.absolute(run["output_directory"])
    native.absolute(run["supervisor_executable"])
    native.hex_pin(run["supervisor_executable_sha256"], "supervisor")
    native.fields(run["source_sha256"], SOURCES, "V2 source roster")
    require(run["source_sha256"] == {name: sha(raw) for name, raw in source_bytes().items()},
            "V2 reader/collector exact source differs")
    owned.raw_wait4_module().validate_abi(run["caller_wait4_abi"])
    for key in FALSE_FLAGS:
        require(run[key] is False, "V2 run authority promotion")


def _review(root, expected_admission_sha256, *, completed):
    root = Path(root).absolute()
    before = native.inventory(root)
    require("EXECUTION_FAILURE.json" not in before, "failed execution cannot qualify as NoUpdate")
    admission_raw = owned.read_bytes(root / "ADMISSION.json", native.MAX_JSON)
    declaration, admission, snapshot = _prepare(admission_raw, expected_admission_sha256, root / "partitions")
    build_raw = owned.read_bytes(root / "BUILD_MANIFEST.json", native.MAX_JSON)
    native.validate_build(build_raw, admission)
    run = owned.read_json(root / "RUN.json")
    _validate_run(run, admission_raw, build_raw, snapshot)
    require(run["output_directory"] == str(root), "V2 archive location differs")
    for name in SOURCES:
        require(sha(owned.read_bytes(root / "sources" / name, 2 * 1024 * 1024))
                == run["source_sha256"][name], "retained V2 source bytes differ")
    require(sha(owned.read_bytes(root / "native/head_snapshot_eval", 512 * 1024 * 1024))
            == admission["native_executable_sha256"], "retained native executable differs")
    outputs, costs = {}, {}
    for arm in ("parent", "candidate"):
        outputs[arm], costs[arm] = native.review_arm(root, admission, run, arm,
            admission[arm], admission["evaluation_rows"])
    selection = native.select(admission, outputs["parent"], outputs["candidate"], costs["parent"], costs["candidate"])
    require(canonical(owned.read_json(root / "SELECTION.json")) == canonical(selection), "local selection replay differs")
    outputs["next_use"], costs["next_use"] = native.review_arm(root, admission, run, "next_use",
        admission[selection["selected_arm"]], admission["next_use_rows"])
    later = native.next_use_result(admission, selection, outputs["next_use"], costs["next_use"])
    require(canonical(owned.read_json(root / "NEXT_USE.json")) == canonical(later), "next-use selected head differs")
    identities = [owned.read_json(root / "measurements" / arm / "collector/result.json")["collector_identity"]
                  for arm in native.ARMS]
    require(len({(item["boot_id"], item["pid"], item["start_ticks"]) for item in identities}) == len(native.ARMS),
            "cold arm collector identity reused")
    require(len({item["boot_id"] for item in identities}) == 1, "cold arms cross boot domains")
    for earlier, later_arm in zip(native.ARMS, native.ARMS[1:]):
        observed = owned.read_json(root / "attempts" / (earlier + ".json"))["observation"]
        started = owned.read_json(root / "measurements" / later_arm / "OPERATOR_INTENT.json")["started_monotonic_ns"]
        require(observed["observed_completed_monotonic_ns"] <= started, "cold arm sequencing differs")
    require(before == native.inventory(root), "retained V2 evaluation changed during review")
    result = dict(schema=COMPLETION, scope=SCOPE, status="COMPLETED_LOCAL_RESEARCH_READBACK",
        admission_sha256=sha(admission_raw), run_sha256=digest(run),
        partition_set_sha256=digest(snapshot.manifest()),
        partition_rows={role: declaration["partition_set"]["partitions"][role]["rows"] for role in partitions.ROLES},
        selection=selection, next_use=later, cost_scope=owned.CPU_SCOPE,
        total_owned_cpu_ns=sum(cost["cpu_ns"] for cost in costs.values()),
        total_owned_wall_ns=sum(cost["wall_ns"] for cost in costs.values()), artifacts=before, **FALSE_FLAGS)
    if completed:
        require(canonical(owned.read_json(root / "COMPLETION.json")) == canonical(result), "V2 completion replay differs")
    return result


def review(root, expected_admission_sha256):
    return _review(root, expected_admission_sha256, completed=True)


def execute(admission_path, partition_directory, build_manifest_path, output, expected_admission_sha256):
    admission_raw = owned.read_bytes(admission_path, native.MAX_JSON)
    _, admission, snapshot = _prepare(admission_raw, expected_admission_sha256, partition_directory)
    build_raw = owned.read_bytes(build_manifest_path, native.MAX_JSON)
    native.validate_build(build_raw, admission)
    fd, binary = owned.opened(admission["native_executable"], 512 * 1024 * 1024, executable=True)
    os.close(fd)
    require(sha(binary) == admission["native_executable_sha256"], "native executable pin differs")
    root = Path(output).absolute()
    require(root.parent.resolve() == root.parent, "unredirected output parent required")
    root.mkdir(mode=0o700, exist_ok=False)
    for name in ("native", "sources", "partitions", "requests", "profiles", "attempts", "measurements", "work"):
        (root / name).mkdir(mode=0o700)
    for arm in native.ARMS:
        (root / "work" / arm).mkdir(mode=0o700)
    source = source_bytes()
    supervisor = str(Path(sys.executable).resolve())
    run = dict(schema=RUN, scope=SCOPE, admission_sha256=sha(admission_raw), build_manifest_sha256=sha(build_raw),
        partition_set_sha256=digest(snapshot.manifest()), output_directory=str(root),
        supervisor_executable=supervisor,
        supervisor_executable_sha256=sha(owned.read_bytes(supervisor, 512 * 1024 * 1024)),
        source_sha256={name: sha(raw) for name, raw in source.items()},
        caller_wait4_abi=owned.raw_wait4_module().runtime_abi(), **FALSE_FLAGS)
    _validate_run(run, admission_raw, build_raw, snapshot)
    native.write_raw_new(root / "ADMISSION.json", admission_raw)
    native.write_raw_new(root / "BUILD_MANIFEST.json", build_raw)
    native.write_raw_new(root / "native/head_snapshot_eval", binary, mode=0o700)
    for role, raw in snapshot.body_items():
        native.write_raw_new(root / "partitions" / (role + ".jsonl"), raw)
    for name, raw in source.items():
        native.write_raw_new(root / "sources" / name, raw)
    native.write_new(root / "RUN.json", run)
    try:
        parent, parent_cost = native.measure_arm(root, admission, run, "parent",
            admission["parent"], admission["evaluation_rows"])
        candidate, candidate_cost = native.measure_arm(root, admission, run, "candidate",
            admission["candidate"], admission["evaluation_rows"])
        selection = native.select(admission, parent, candidate, parent_cost, candidate_cost)
        native.write_new(root / "SELECTION.json", selection)
        output_native, cost = native.measure_arm(root, admission, run, "next_use",
            admission[selection["selected_arm"]], admission["next_use_rows"])
        native.write_new(root / "NEXT_USE.json", native.next_use_result(admission, selection, output_native, cost))
        result = _review(root, expected_admission_sha256, completed=False)
        native.write_new(root / "COMPLETION.json", result)
        return result
    except BaseException as error:
        native.write_new(root / "EXECUTION_FAILURE.json", dict(schema=COMPLETION + "/failure", scope=SCOPE,
            status="FAILED_OR_UNKNOWN_NOT_NOUPDATE", error_type=type(error).__name__,
            error_message=str(error)[:1024], **FALSE_FLAGS))
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execute_parser = commands.add_parser("execute")
    execute_parser.add_argument("--admission", required=True, type=Path)
    execute_parser.add_argument("--partition-directory", required=True, type=Path)
    execute_parser.add_argument("--build-manifest", required=True, type=Path)
    for child in (execute_parser, commands.add_parser("review")):
        child.add_argument("--output", required=True, type=Path)
        child.add_argument("--admission-sha256", required=True)
    args = parser.parse_args(argv)
    result = (execute(args.admission, args.partition_directory, args.build_manifest, args.output,
                      args.admission_sha256) if args.command == "execute"
              else review(args.output, args.admission_sha256))
    print(canonical(dict(schema=result["schema"], status=result["status"],
        decision=result["selection"]["decision"], partition_rows=result["partition_rows"], **FALSE_FLAGS)).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
