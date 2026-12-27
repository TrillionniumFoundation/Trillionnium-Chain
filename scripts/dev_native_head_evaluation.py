#!/usr/bin/env python3
"""Cold native head comparison and selected-head next-use, without owner authority."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time

import dev_owned_evaluation as owned

ADMISSION = "trnm-native-head-learning-admission-v1"
RUN = "trnm-native-head-learning-run-v1"
ATTEMPT = "trnm-native-head-learning-attempt-v1"
SELECTION = "trnm-native-head-local-selection-v1"
NEXT_USE = "trnm-native-head-next-use-v1"
COMPLETION = "trnm-native-head-learning-completion-v1"
BUILD = "hepta.cell-head.snapshot-evaluation.build.v1"
REQUEST = "hepta.cell-head.snapshot-evaluation.request.v1"
OUTPUT = "hepta.cell-head.snapshot-evaluation.v1"
SCOPE = "local-operator-controlled-feature-evaluation"
Q24 = 1 << 24
MAX_Q24 = 8 * Q24
MAX_JSON = 16 * 1024 * 1024
SOURCES = ("dev_native_head_evaluation.py", "dev_owned_evaluation.py", owned.COLLECTOR, owned.RAW_WAIT4)
ARMS = ("parent", "candidate", "next_use")
PINS = ("feature_schema_digest", "normalization_digest", "target_units_digest")
HEAD_FIELDS = set(("cell_id generation encoder_digest head_digest input_width action_width "
                   "action_ids weights_q24 bias_q24 abstain_threshold_q24").split())
ROW_META = {"task_id", "cluster_id", "source_event_sha256", "outcome_receipt_sha256"}
ROW_DATA = {"features_q24", "feature_digest", "expected_action_id"}
FALSE_FLAGS = {key: False for key in (
    "execution_authenticated", "source_build_authenticated", "outcomes_authenticated", "training_lineage_verified",
    "statistical_independence_established", "independent_user_evidence",
    "native_learning_checkpoint_replayed", "candidate_adoption_authorized", "final_use_authorized",
    "cost_completeness_verified", "hard_cpu_quota_enforced", "learning_reward_authorized",
    "consensus_credit_authorized", "settlement_authorized", "production_activation", "may_dispatch_again")}
require, canonical, sha, digest = owned.require, owned.canonical, owned.sha, owned.digest


def fields(value, names, label):
    require(type(value) is dict and set(value) == set(names), label + " fields differ")


def integer(value, low, high, label):
    require(owned.integer(value, low, high), label + " integer range differs")
    return value


def stable_id(value, label):
    require(type(value) is str and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value) is not None,
            label + " StableId differs")
    return value


def hex_pin(value, label):
    require(owned.hex_pin(value), label + " digest differs")
    return value


def absolute(value):
    require(type(value) is str and Path(value).is_absolute() and ".." not in Path(value).parts
            and "\0" not in value, "absolute unredirected path required")
    return value


def vector(values, length, label):
    require(type(values) is list and len(values) == length, label + " vector shape differs")
    for value in values:
        integer(value, -MAX_Q24, MAX_Q24, label)


def u64(value):
    return struct.pack(">Q", value)


def i64(value):
    return struct.pack(">q", value)


def qvector(values):
    return u64(len(values)) + b"".join(i64(value) for value in values)


def id_bytes(value):
    raw = value.encode("ascii")
    return u64(len(raw)) + raw


def feature_digest(values):
    return sha(b"hepta.neuron.shared-encoder.feature.q24.v1" + qvector(values))


def input_digest(values):
    return sha(b"hepta.neuron.shared-encoder.input.q24.v1" + qvector(values))


def head_digest(head):
    return sha(b"hepta.neuron.cell-head.v1" + id_bytes(head["cell_id"])
               + u64(head["generation"]) + bytes.fromhex(head["encoder_digest"])
               + u64(head["input_width"]) + u64(head["action_width"])
               + i64(head["abstain_threshold_q24"]) + qvector(head["weights_q24"])
               + qvector(head["bias_q24"]))


def validate_head(head):
    fields(head, HEAD_FIELDS, "head")
    stable_id(head["cell_id"], "cell")
    integer(head["generation"], 1, 2**64 - 1, "generation")
    hex_pin(head["encoder_digest"], "encoder")
    hex_pin(head["head_digest"], "head")
    width = integer(head["input_width"], 1, 4096, "input width")
    actions = integer(head["action_width"], 1, 16, "action width")
    require((actions + 2) * width <= 262144, "native parameter limit exceeded")
    require(type(head["action_ids"]) is list and len(head["action_ids"]) == actions,
            "action identifiers shape differs")
    for value in head["action_ids"]:
        stable_id(value, "action")
    require(len(set(head["action_ids"])) == actions, "duplicate action identifier")
    vector(head["weights_q24"], (actions + 2) * width, "weights")
    vector(head["bias_q24"], actions + 2, "bias")
    integer(head["abstain_threshold_q24"], 0, MAX_Q24, "abstain threshold")
    require(head_digest(head) == head["head_digest"], "native head parameter digest differs")


def replay_query(head, row):
    """Compatibility replay of existing native integer arithmetic; no fitting."""
    width, actions = head["input_width"], head["action_width"]
    scores = []
    for index, bias in enumerate(head["bias_q24"]):
        offset = index * width
        accumulator = bias * Q24 + sum(value * head["weights_q24"][offset + i]
                                       for i, value in enumerate(row["features_q24"]))
        # Rust signed division truncates toward zero, unlike Python //.
        score = (abs(accumulator) // Q24) * (-1 if accumulator < 0 else 1)
        integer(score, -MAX_Q24, MAX_Q24, "native output")
        scores.append(score)
    logits, value, uncertainty = scores[:actions], scores[actions], scores[actions + 1]
    require(uncertainty >= 0, "native uncertainty range differs")
    abstain = uncertainty > head["abstain_threshold_q24"]
    inp, feature = input_digest(row["features_q24"]), feature_digest(row["features_q24"])
    action = sha(b"hepta.neuron.cell-head.action.v1" + id_bytes(head["cell_id"])
                 + u64(head["generation"]) + bytes.fromhex(head["encoder_digest"])
                 + bytes.fromhex(head["head_digest"]) + bytes.fromhex(inp)
                 + bytes.fromhex(feature) + qvector(logits) + i64(value)
                 + i64(uncertainty) + bytes([int(abstain)]))
    return dict(task_id=row["task_id"], input_digest=inp, feature_digest=feature,
                action_digest=action, action_logits_q24=logits, value_q24=value,
                uncertainty_q24=uncertainty, abstain=abstain)


def validate_admission(admission):
    fields(admission, ("schema operation_id scope source_pair native_executable "
           "native_executable_sha256 native_build_manifest_sha256 semantic_pins "
           "parent candidate training_rows evaluation_rows next_use_rows "
           "execution_limits selection_rule").split(), "admission")
    require(admission["schema"] == ADMISSION and admission["scope"] == SCOPE,
            "native-head admission namespace differs")
    stable_id(admission["operation_id"], "operation")
    fields(admission["source_pair"], ("hepta", "chain"), "source pair")
    for name, anchor in admission["source_pair"].items():
        fields(anchor, ("commit", "tree"), name + " anchor")
        for value in anchor.values():
            require(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value)
                    and value != "0" * 40, "source anchor differs")
    absolute(admission["native_executable"])
    for key in ("native_executable_sha256", "native_build_manifest_sha256"):
        hex_pin(admission[key], key)
    fields(admission["semantic_pins"], PINS, "semantic pins")
    for key, value in admission["semantic_pins"].items():
        hex_pin(value, key)
    parent, candidate = admission["parent"], admission["candidate"]
    validate_head(parent)
    validate_head(candidate)
    for key in ("cell_id", "encoder_digest", "input_width", "action_width", "action_ids"):
        require(parent[key] == candidate[key], "parent/candidate semantic geometry differs")
    require(candidate["generation"] == parent["generation"] + 1,
            "candidate must be the next immutable head generation")
    task_ids, split_clusters, split_pins = set(), {}, {}
    for split, minimum, maximum in (("training", 1, 16384), ("evaluation", 2, 4096),
                                     ("next_use", 1, 4096)):
        rows = admission[split + "_rows"]
        require(type(rows) is list and minimum <= len(rows) <= maximum, "bounded split rows required")
        clusters = set()
        for row in rows:
            required = ROW_META | (ROW_DATA if split != "training" else set())
            if split == "evaluation":
                required |= {"partition"}
            fields(row, required, split + " row")
            task = stable_id(row["task_id"], "task")
            cluster = stable_id(row["cluster_id"], "cluster")
            require(task not in task_ids, "task repeated within or across splits")
            task_ids.add(task)
            clusters.add(cluster)
            for key in ("source_event_sha256", "outcome_receipt_sha256"):
                hex_pin(row[key], key)
            if split != "training":
                vector(row["features_q24"], parent["input_width"], "features")
                require(row["feature_digest"] == feature_digest(row["features_q24"]),
                        "declared feature digest differs")
                require(type(row["expected_action_id"]) is str
                        and row["expected_action_id"] in parent["action_ids"], "unknown target action")
                # Invalid native arithmetic refuses before a child is launched.
                replay_query(parent, row)
                replay_query(candidate, row)
            if split == "evaluation":
                require(row["partition"] in ("future", "retention"), "unknown evaluation partition")
        split_clusters[split] = clusters
        split_pins[split] = {key: {row[key] for row in rows}
                             for key in ("source_event_sha256", "outcome_receipt_sha256")}
    for one, two in (("training", "evaluation"), ("training", "next_use"),
                     ("evaluation", "next_use")):
        require(not split_clusters[one] & split_clusters[two], "task clusters overlap across splits")
        for key in ("source_event_sha256", "outcome_receipt_sha256"):
            require(not split_pins[one][key] & split_pins[two][key], "source/outcome identity overlaps across splits")
    partitions = {name: {row["cluster_id"] for row in admission["evaluation_rows"]
                         if row["partition"] == name} for name in ("future", "retention")}
    require(all(partitions.values()) and not partitions["future"] & partitions["retention"],
            "future/retention clusters must be nonempty and disjoint")
    limits = admission["execution_limits"]
    fields(limits, ("wall_limit_ns cpu_limit_ns cleanup_grace_ms max_processes max_log_bytes").split(),
           "execution limits")
    integer(limits["wall_limit_ns"], 1, 86400 * 10**9, "wall cap")
    integer(limits["cpu_limit_ns"], 1, 4096 * 86400 * 10**9, "CPU acceptance cap")
    integer(limits["cleanup_grace_ms"], 100, 30000, "cleanup grace")
    integer(limits["max_processes"], 4, 4096, "process cap")
    integer(limits["max_log_bytes"], 1024, MAX_JSON, "log cap")
    rule = admission["selection_rule"]
    fields(rule, ("minimum_future_correct_gain maximum_retention_regressions "
                  "candidate_max_cpu_over_parent_ns candidate_max_wall_over_parent_ns").split(),
           "selection rule")
    integer(rule["minimum_future_correct_gain"], 1, 4096, "minimum future gain")
    integer(rule["maximum_retention_regressions"], 0, 4096, "retention regressions")
    integer(rule["candidate_max_cpu_over_parent_ns"], 0, limits["cpu_limit_ns"], "CPU excess cap")
    integer(rule["candidate_max_wall_over_parent_ns"], 0, limits["wall_limit_ns"], "wall excess cap")
    return admission


def validate_build(raw, admission):
    require(sha(raw) == admission["native_build_manifest_sha256"], "build manifest bytes differ")
    build = owned.decode(raw)
    fields(build, ("profile git_anchor source_state source_files executable_sha256").split(),
           "native build manifest")
    require(build["profile"] == BUILD and build["git_anchor"] == admission["source_pair"]["hepta"]
            and build["executable_sha256"] == admission["native_executable_sha256"],
            "native build declaration differs")
    require(build["source_state"] in ("committed", "working-tree-overlay"), "build source state differs")
    sources = build["source_files"]
    require(type(sources) is dict and 5 <= len(sources) <= 256, "bounded native source roster required")
    required = {"codex-rs/hepta-neuron/examples/head_snapshot_eval.rs",
                "codex-rs/hepta-neuron/examples/support/head_snapshot.rs",
                "codex-rs/hepta-neuron/src/cell_head.rs", "codex-rs/hepta-neuron/src/shared_encoder.rs",
                "codex-rs/hepta-types/src/digest.rs"}
    require(required <= set(sources), "native replay source declaration incomplete")
    for name, pin in sources.items():
        require(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts
                and "\0" not in name and name == Path(name).as_posix(), "unsafe native source name")
        hex_pin(pin, "native source")
    return build


def request_for(admission, head, rows):
    return dict(profile=REQUEST, **admission["semantic_pins"], head=head,
                queries=[{key: row[key] for key in ("task_id", "feature_digest", "features_q24")}
                         for row in rows])


def validate_request(request):
    fields(request, {"profile", "head", "queries", *PINS}, "native request")
    require(request["profile"] == REQUEST, "native request namespace differs")
    for key in PINS:
        hex_pin(request[key], key)
    head = request["head"]
    validate_head(head)
    queries = request["queries"]
    require(type(queries) is list and 1 <= len(queries) <= 4096, "bounded native query rows required")
    seen = set()
    for row in queries:
        fields(row, ("task_id", "feature_digest", "features_q24"), "native query")
        task = stable_id(row["task_id"], "task")
        require(task not in seen, "duplicate native task")
        seen.add(task)
        vector(row["features_q24"], head["input_width"], "native features")
        require(row["feature_digest"] == feature_digest(row["features_q24"]), "native feature digest differs")
        replay_query(head, row)
    return request


def verify_native(raw, request_raw):
    request, output = validate_request(owned.decode(request_raw)), owned.decode(raw)
    expected_fields = {"profile", "request_digest", "feature_driver", "encoder_invocations",
                       "head_evaluations", "evaluation_elapsed_nanos", "queries", *PINS,
                       "cell_id", "generation", "encoder_digest", "head_digest", "input_width",
                       "action_width", "action_ids"}
    fields(output, expected_fields, "native output")
    require(output["profile"] == OUTPUT and output["request_digest"] == sha(request_raw)
            and output["feature_driver"] == "supplied_q24_features", "native request binding differs")
    for key in PINS:
        require(output[key] == request[key], "native semantic pin differs")
    head = request["head"]
    for key in ("cell_id", "generation", "encoder_digest", "head_digest", "input_width",
                "action_width", "action_ids"):
        require(type(output[key]) is type(head[key]) and output[key] == head[key], "native head identity differs")
    count = len(request["queries"])
    for key in ("encoder_invocations", "head_evaluations"):
        require(type(output[key]) is int and output[key] == count, "native evaluation counter differs")
    integer(output["evaluation_elapsed_nanos"], 0, 2**64 - 1, "native elapsed time")
    expected = [replay_query(head, row) for row in request["queries"]]
    # Canonical bytes reject bool-as-int, reordered/missing rows and extra fields.
    require(canonical(output["queries"]) == canonical(expected), "native full output replay differs")
    return output


def score_rows(head, rows, output):
    require(len(rows) == len(output["queries"]), "score row count differs")
    scores = []
    for row, result in zip(rows, output["queries"], strict=True):
        require(row["task_id"] == result["task_id"], "score task order differs")
        logits = result["action_logits_q24"]
        # Stable first-maximum tie policy is frozen by this schema.
        predicted = (None if result["abstain"] else
                     head["action_ids"][max(range(len(logits)), key=logits.__getitem__)])
        scores.append(dict(task_id=row["task_id"], cluster_id=row["cluster_id"],
                           expected_action_id=row["expected_action_id"], predicted_action_id=predicted,
                           correct=predicted == row["expected_action_id"], action_digest=result["action_digest"]))
    return scores


def select(admission, parent, candidate, parent_cost, candidate_cost):
    rows = admission["evaluation_rows"]
    left = score_rows(admission["parent"], rows, parent)
    right = score_rows(admission["candidate"], rows, candidate)
    future = [i for i, row in enumerate(rows) if row["partition"] == "future"]
    retention = [i for i, row in enumerate(rows) if row["partition"] == "retention"]
    parent_future = sum(left[i]["correct"] for i in future)
    candidate_future = sum(right[i]["correct"] for i in future)
    regressions = sum(left[i]["correct"] and not right[i]["correct"] for i in retention)
    cpu_excess = max(0, candidate_cost["cpu_ns"] - parent_cost["cpu_ns"])
    wall_excess = max(0, candidate_cost["wall_ns"] - parent_cost["wall_ns"])
    rule = admission["selection_rule"]
    gates = dict(future_gain=candidate_future - parent_future >= rule["minimum_future_correct_gain"],
                 retention=regressions <= rule["maximum_retention_regressions"],
                 cpu_excess=cpu_excess <= rule["candidate_max_cpu_over_parent_ns"],
                 wall_excess=wall_excess <= rule["candidate_max_wall_over_parent_ns"])
    selected = "candidate" if all(gates.values()) else "parent"
    return dict(schema=SELECTION, scope=SCOPE, decision="Selection" if selected == "candidate" else "NoUpdate",
                selected_arm=selected, selected_head_digest=admission[selected]["head_digest"],
                rule=rule, gates=gates, parent_future_correct=parent_future,
                candidate_future_correct=candidate_future, retention_regressions=regressions,
                candidate_cpu_excess_ns=cpu_excess, candidate_wall_excess_ns=wall_excess,
                parent_scores=left, candidate_scores=right, **FALSE_FLAGS)


def write_raw_new(path, raw, *, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(raw)


def write_new(path, value):
    return write_raw_new(path, canonical(value) + b"\n")


def source_bytes():
    return {name: owned.read_bytes(Path(__file__).with_name(name), 2 * 1024 * 1024) for name in SOURCES}


def profile_for(admission, run, arm, request_raw):
    root = Path(run["output_directory"])
    command = [str(root / "native/head_snapshot_eval"), str(root / "requests" / (arm + ".json"))]
    limits = admission["execution_limits"]
    profile = dict(schema=owned.RAW_PROFILE, scope=owned.SCOPE, request_sha256=sha(request_raw),
        **{key: limits[key] for key in ("wall_limit_ns", "cleanup_grace_ms", "max_processes", "max_log_bytes")},
        command_sha256=digest(command), cwd=str(root / "work" / arm),
        environment={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "RAYON_NUM_THREADS": "1"},
        executable_sha256=admission["native_executable_sha256"],
        supervisor_executable_sha256=run["supervisor_executable_sha256"],
        collector_source_sha256=owned.COLLECTOR_SHA256,
        measurement_source_sha256=run["source_sha256"]["dev_owned_evaluation.py"],
        supervisor_environment=dict(owned.SUPERVISOR_ENV), supervisor_isolation_flags=list(owned.SUPERVISOR_FLAGS),
        caller_wait4_abi=run["caller_wait4_abi"], caller_wait4_source_sha256=owned.RAW_WAIT4_SHA256)
    return command, profile


def validate_run(run, admission_raw, build_raw):
    fields(run, {"schema", "scope", "admission_sha256", "build_manifest_sha256", "output_directory",
                 "supervisor_executable", "supervisor_executable_sha256", "source_sha256",
                 "caller_wait4_abi", *FALSE_FLAGS}, "run")
    require(run["schema"] == RUN and run["scope"] == SCOPE
            and run["admission_sha256"] == sha(admission_raw)
            and run["build_manifest_sha256"] == sha(build_raw), "run binding differs")
    absolute(run["output_directory"])
    absolute(run["supervisor_executable"])
    hex_pin(run["supervisor_executable_sha256"], "supervisor")
    fields(run["source_sha256"], SOURCES, "source roster")
    require(run["source_sha256"] == {name: sha(raw) for name, raw in source_bytes().items()},
            "reader/collector exact source differs")
    owned.raw_wait4_module().validate_abi(run["caller_wait4_abi"])
    for key in FALSE_FLAGS:
        require(run[key] is False, "run authority promotion")


def measure_arm(root, admission, run, arm, head, rows):
    request_raw = canonical(request_for(admission, head, rows)) + b"\n"
    require(len(request_raw) <= MAX_JSON, "native request limit exceeded")
    write_raw_new(root / "requests" / (arm + ".json"), request_raw)
    command, profile = profile_for(admission, run, arm, request_raw)
    write_new(root / "profiles" / (arm + ".json"), profile)
    output = root / "measurements" / arm
    result = owned.measure_owned(output, command, profile["cwd"], profile, digest(profile))
    observed = dict(observed_returncode=0,
                    observed_boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                    observed_completed_monotonic_ns=time.monotonic_ns())
    checked = owned.verify_owned_readback(output, digest(profile), **observed)
    require(result["command_success"] and checked["command_success"]
            and checked["collector_wait_domain_reaped"], "native child failed or handoff unqualified")
    require(checked["cpu_ns"] <= admission["execution_limits"]["cpu_limit_ns"],
            "native arm CPU acceptance cap exceeded")
    raw = owned.read_bytes(output / "collector/stdout.log", admission["execution_limits"]["max_log_bytes"])
    native = verify_native(raw, request_raw)
    attempt = dict(schema=ATTEMPT, scope=SCOPE, arm=arm, status="COMPLETED",
                   request_sha256=sha(request_raw), profile_sha256=digest(profile),
                   native_output_sha256=sha(raw), observation=observed, cost=checked, **FALSE_FLAGS)
    write_new(root / "attempts" / (arm + ".json"), attempt)
    return native, checked


def inventory(root, *, excluded=("COMPLETION.json",)):
    """Bound a quiescent archive; repeated cuts are not an atomic snapshot."""
    root = Path(root)
    require(root.is_dir() and root.resolve() == root, "unredirected archive directory required")
    result, total, directory_count = {}, 0, 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        directory_count += 1
        require(directory_count <= 256, "bounded archive directory count required")
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), "redirected archive directory")
        for name in files:
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            if relative in excluded:
                continue
            before = path.lstat()
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "non-unique regular archive file")
            # The collector permits empty stdout/stderr. Keep their exact bytes.
            require(before.st_size <= 512 * 1024 * 1024, "archive member limit exceeded")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
            try:
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    raw = stream.read(before.st_size + 1)
                after = os.fstat(fd)
            finally:
                os.close(fd)
            identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            require(identity(before) == identity(after) == identity(path.lstat())
                    and len(raw) == before.st_size, "archive changed during read")
            total += len(raw)
            require(total <= 512 * 1024 * 1024 and len(result) < 256, "bounded archive required")
            result[relative] = dict(sha256=sha(raw), bytes=len(raw))
    return result


def review_arm(root, admission, run, arm, head, rows):
    request_raw = owned.read_bytes(root / "requests" / (arm + ".json"), MAX_JSON)
    require(request_raw == canonical(request_for(admission, head, rows)) + b"\n", "frozen arm request differs")
    command, profile = profile_for(admission, run, arm, request_raw)
    require(canonical(owned.read_json(root / "profiles" / (arm + ".json"))) == canonical(profile),
            "retained arm profile differs")
    attempt = owned.read_json(root / "attempts" / (arm + ".json"))
    fields(attempt, {"schema", "scope", "arm", "status", "request_sha256", "profile_sha256",
                     "native_output_sha256", "observation", "cost", *FALSE_FLAGS}, "arm attempt")
    require(attempt["schema"] == ATTEMPT and attempt["scope"] == SCOPE and attempt["arm"] == arm
            and attempt["status"] == "COMPLETED" and attempt["request_sha256"] == sha(request_raw)
            and attempt["profile_sha256"] == digest(profile), "arm attempt binding differs")
    for key in FALSE_FLAGS:
        require(attempt[key] is False, "attempt authority promotion")
    fields(attempt["observation"], ("observed_returncode", "observed_boot_id",
                                     "observed_completed_monotonic_ns"), "caller observation")
    measured = root / "measurements" / arm
    intent = owned.read_json(measured / "OPERATOR_INTENT.json")
    require(canonical(intent["command"]) == canonical(command), "owned command differs")
    checked = owned.verify_owned_readback(measured, digest(profile), **attempt["observation"])
    require(checked["command_success"] and checked["collector_wait_domain_reaped"]
            and checked["cpu_ns"] <= admission["execution_limits"]["cpu_limit_ns"]
            and canonical(attempt["cost"]) == canonical(checked), "owned successful cost readback differs")
    raw = owned.read_bytes(measured / "collector/stdout.log", admission["execution_limits"]["max_log_bytes"])
    require(sha(raw) == attempt["native_output_sha256"], "original native stdout differs")
    return verify_native(raw, request_raw), checked


def next_use_result(admission, selection, native, cost):
    head = admission[selection["selected_arm"]]
    rows = score_rows(head, admission["next_use_rows"], native)
    return dict(schema=NEXT_USE, scope=SCOPE, selection_sha256=digest(selection),
                decision=selection["decision"], head_digest=head["head_digest"],
                correct=sum(row["correct"] for row in rows), total=len(rows), scores=rows,
                cpu_ns=cost["cpu_ns"], wall_ns=cost["wall_ns"],
                evidence_kind="same-operator-distinct-cold-process-and-disjoint-declared-task-clusters",
                **FALSE_FLAGS)


def _review(root, expected_admission_sha256, *, completed):
    root = Path(root).absolute()
    before = inventory(root)
    require("EXECUTION_FAILURE.json" not in before, "failed execution cannot qualify as NoUpdate")
    admission_raw = owned.read_bytes(root / "ADMISSION.json", MAX_JSON)
    require(sha(admission_raw) == expected_admission_sha256, "independent admission pin differs")
    admission = validate_admission(owned.decode(admission_raw))
    build_raw = owned.read_bytes(root / "BUILD_MANIFEST.json", MAX_JSON)
    validate_build(build_raw, admission)
    run = owned.read_json(root / "RUN.json")
    validate_run(run, admission_raw, build_raw)
    for name in SOURCES:
        require(sha(owned.read_bytes(root / "sources" / name, 2 * 1024 * 1024)) == run["source_sha256"][name],
                "retained source bytes differ")
    require(sha(owned.read_bytes(root / "native/head_snapshot_eval", 512 * 1024 * 1024))
            == admission["native_executable_sha256"], "retained native executable differs")
    outputs, costs = {}, {}
    for arm in ("parent", "candidate"):
        outputs[arm], costs[arm] = review_arm(root, admission, run, arm, admission[arm], admission["evaluation_rows"])
    selection = select(admission, outputs["parent"], outputs["candidate"], costs["parent"], costs["candidate"])
    require(canonical(owned.read_json(root / "SELECTION.json")) == canonical(selection), "local selection replay differs")
    outputs["next_use"], costs["next_use"] = review_arm(root, admission, run, "next_use",
        admission[selection["selected_arm"]], admission["next_use_rows"])
    later = next_use_result(admission, selection, outputs["next_use"], costs["next_use"])
    require(canonical(owned.read_json(root / "NEXT_USE.json")) == canonical(later), "next-use selected head differs")
    identities = [owned.read_json(root / "measurements" / arm / "collector/result.json")["collector_identity"]
                  for arm in ARMS]
    require(len({(identity["boot_id"], identity["pid"], identity["start_ticks"])
                 for identity in identities}) == len(ARMS), "cold arm collector identity reused")
    require(len({identity["boot_id"] for identity in identities}) == 1, "cold arms cross boot domains")
    for earlier, later_arm in zip(ARMS, ARMS[1:]):
        observed = owned.read_json(root / "attempts" / (earlier + ".json"))["observation"]
        started = owned.read_json(root / "measurements" / later_arm / "OPERATOR_INTENT.json")["started_monotonic_ns"]
        require(observed["observed_completed_monotonic_ns"] <= started, "cold arm sequencing differs")
    after = inventory(root)
    require(before == after, "retained evaluation changed during review")
    result = dict(schema=COMPLETION, scope=SCOPE, status="COMPLETED_LOCAL_RESEARCH_READBACK",
                  admission_sha256=sha(admission_raw), run_sha256=digest(run), selection=selection, next_use=later,
                  cost_scope=owned.CPU_SCOPE, total_owned_cpu_ns=sum(cost["cpu_ns"] for cost in costs.values()),
                  total_owned_wall_ns=sum(cost["wall_ns"] for cost in costs.values()), artifacts=before, **FALSE_FLAGS)
    if completed:
        require(canonical(owned.read_json(root / "COMPLETION.json")) == canonical(result), "completion replay differs")
    return result


def review(root, expected_admission_sha256):
    return _review(root, expected_admission_sha256, completed=True)


def execute(admission_path, build_manifest_path, output, expected_admission_sha256):
    admission_raw = owned.read_bytes(admission_path, MAX_JSON)
    require(sha(admission_raw) == expected_admission_sha256, "independent admission pin differs")
    admission = validate_admission(owned.decode(admission_raw))
    build_raw = owned.read_bytes(build_manifest_path, MAX_JSON)
    validate_build(build_raw, admission)
    fd, binary = owned.opened(admission["native_executable"], 512 * 1024 * 1024, executable=True)
    os.close(fd)
    require(sha(binary) == admission["native_executable_sha256"], "native executable pin differs")
    root = Path(output).absolute()
    require(root.parent.resolve() == root.parent, "unredirected output parent required")
    root.mkdir(mode=0o700, exist_ok=False)
    for name in ("native", "sources", "requests", "profiles", "attempts", "measurements", "work"):
        (root / name).mkdir(mode=0o700)
    for arm in ARMS:
        (root / "work" / arm).mkdir(mode=0o700)
    source = source_bytes()
    supervisor = str(Path(sys.executable).resolve())
    run = dict(schema=RUN, scope=SCOPE, admission_sha256=sha(admission_raw), build_manifest_sha256=sha(build_raw),
               output_directory=str(root), supervisor_executable=supervisor,
               supervisor_executable_sha256=sha(owned.read_bytes(supervisor, 512 * 1024 * 1024)),
               source_sha256={name: sha(raw) for name, raw in source.items()},
               caller_wait4_abi=owned.raw_wait4_module().runtime_abi(), **FALSE_FLAGS)
    validate_run(run, admission_raw, build_raw)
    write_raw_new(root / "ADMISSION.json", admission_raw)
    write_raw_new(root / "BUILD_MANIFEST.json", build_raw)
    write_raw_new(root / "native/head_snapshot_eval", binary, mode=0o700)
    for name, raw in source.items():
        write_raw_new(root / "sources" / name, raw)
    write_new(root / "RUN.json", run)
    try:
        parent, parent_cost = measure_arm(root, admission, run, "parent", admission["parent"], admission["evaluation_rows"])
        candidate, candidate_cost = measure_arm(root, admission, run, "candidate", admission["candidate"], admission["evaluation_rows"])
        selection = select(admission, parent, candidate, parent_cost, candidate_cost)
        write_new(root / "SELECTION.json", selection)
        native, cost = measure_arm(root, admission, run, "next_use", admission[selection["selected_arm"]], admission["next_use_rows"])
        write_new(root / "NEXT_USE.json", next_use_result(admission, selection, native, cost))
        result = _review(root, expected_admission_sha256, completed=False)
        write_new(root / "COMPLETION.json", result)
        return result
    except BaseException as error:
        write_new(root / "EXECUTION_FAILURE.json", dict(schema=COMPLETION + "/failure", scope=SCOPE,
                  status="FAILED_OR_UNKNOWN_NOT_NOUPDATE", error_type=type(error).__name__,
                  error_message=str(error)[:1024], **FALSE_FLAGS))
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("execute")
    run.add_argument("--admission", required=True, type=Path)
    run.add_argument("--build-manifest", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    read = commands.add_parser("review")
    read.add_argument("--output", required=True, type=Path)
    for command in (run, read):
        command.add_argument("--admission-sha256", required=True)
    args = parser.parse_args(argv)
    result = (execute(args.admission, args.build_manifest, args.output, args.admission_sha256)
              if args.command == "execute" else review(args.output, args.admission_sha256))
    print(canonical({"schema": result["schema"], "status": result["status"],
                     "decision": result["selection"]["decision"], "next_use": result["next_use"]["correct"],
                     "next_use_total": result["next_use"]["total"], **FALSE_FLAGS}).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
