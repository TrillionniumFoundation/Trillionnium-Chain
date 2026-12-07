"""Prepare and execute the paired Circuit evaluation used by the isolated native ledger test."""
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from fractions import Fraction

ATTEMPT_FILE = "EVALUATION_ATTEMPT.json"
ATTEMPT_SCHEMA_V1 = "trnm-evaluation-child-attempt-v1"
ATTEMPT_SCHEMA = "trnm-evaluation-child-attempt-v2"
INTENT_FILE = "EVALUATION_STARTED.json"
INTENT_SCHEMA_V1 = "trnm-evaluation-child-intent-v1"
INTENT_SCHEMA = "trnm-evaluation-child-intent-v2"
CPU_SCOPE_V1 = "getrusage RUSAGE_CHILDREN delta; concurrent children are not isolated"
CPU_SCOPE = "wait4 owned PID; child plus descendants it reaped; excludes detached or unreaped descendants"
COST_SCHEMAS_V5 = {f"trnm-isolated-{kind}-evaluation-cost-v5" for kind in ("circuit", "plain-paired")}
COST_SCHEMAS_V4 = {f"trnm-isolated-{kind}-evaluation-cost-v4" for kind in ("circuit", "plain-paired")}
COST_SCHEMAS_V3 = {f"trnm-isolated-{kind}-evaluation-cost-v3" for kind in
                   ("circuit", "plain-paired", "historical")}
COST_SCHEMAS_V2 = {f"trnm-isolated-{kind}-evaluation-cost-v2" for kind in
                   ("circuit", "plain-paired", "historical")}
COST_SCHEMAS_V1 = {schema.removesuffix("v2") + "v1" for schema in COST_SCHEMAS_V2}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(canonical(value))


def read(path):
    return json.loads(path.read_bytes())


def record(path, value):
    data = canonical(value) + b"\n"
    with path.open("xb") as handle:
        handle.write(data)
    return sha(data)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_files(root):
    entries = []
    for p in sorted(root.rglob("*.py")):
        require(not p.is_symlink(), "symlinked evaluator source")
        entries.append(dict(path=p.relative_to(root).as_posix(), sha256=sha(p.read_bytes())))
    require(any(e["path"] == "paired_cold.py" for e in entries), "missing paired evaluator")
    return entries


def check_inputs(materials, pins, *, request_path=None, frozen_path=None, circuit=True):
    frozen = read(frozen_path or materials / "FROZEN.json")
    request = read(request_path or materials / "paired.json")
    require(frozen["schema"] == "hepta.paired-cold.freeze.v1" and
            request["schema"] == "hepta.paired-cold.request.v1", "incorrect evaluation schema")
    for key in ("candidate", "parent", "retention", "timeout_seconds"):
        # JSON identity and semantic grading distinguish true, 1 and 1.0;
        # Python container equality would let those frozen values be replaced.
        require(canonical(frozen[key]) == canonical(request[key]), "frozen evaluation fields changed")
    actual = dict(freeze=digest(frozen), request=digest(request), candidate=digest(request["candidate"]))
    require(actual == pins, "evaluation admission pins differ")
    schema = "hepta.frozen-circuit-bundle.v1" if circuit else "hepta.experimental-model.v1"
    require(all(request[arm]["schema"] == schema for arm in ("parent", "candidate")) and
            request["future"] and request["retention"], "unsupported model or empty evaluation")
    return request


def prepare(job, materials, source, pins, *, intake=None, request_path=None, frozen_path=None, inspect_only=False,
            loop_identity=None, expected_loop=None):
    import dev_intake_evaluation as plain

    require((loop_identity is None) == (expected_loop is None), "both loop identity and retained pin required")
    if loop_identity is not None:
        require(intake is not None and not inspect_only, "bound loop needs an original intake release")
    plain_model = intake is not None or inspect_only
    request_path = request_path or materials / "paired.json"
    frozen_path = frozen_path or materials / "FROZEN.json"
    retention_pin = None
    if intake is not None and plain.requires_retention(intake, read(frozen_path)["candidate"]):
        retention_pin = intake["source_retention_sha256"]
        source_report = Path(os.environ.get("TRNM_DEV_SOURCE_RETENTION_FILE", frozen_path.with_name("RETENTION.json")))
        record(job / "SOURCE_RETENTION.json", plain.original_retention(source_report, retention_pin))
    request = check_inputs(materials, pins, request_path=request_path, frozen_path=frozen_path, circuit=not plain_model)
    if plain_model:
        require(len(request["future"]) == 1, "single release requires one future record")
        retained = job / "PAIRED_INPUT.json"
        record(retained, request)
        request_path = retained
    else:
        retained = job / "PAIRED_INPUT.json"
        with retained.open("xb") as handle:
            handle.write(request_path.read_bytes())
        request_path = retained
    with (job / "FROZEN.json").open("xb") as handle:
        handle.write(frozen_path.read_bytes())
    require(digest(read(job / "FROZEN.json")) == pins["freeze"], "freeze changed during staging")
    # A private copy fixes the Python source used by both workers, even if the source checkout changes.
    original = source / "scripts" / "cell_experiments"
    entries = source_files(original)
    snapshot = job / "runtime" / "cell_experiments"
    for entry in entries:
        target = snapshot / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original / entry["path"], target)
    require(entries == source_files(snapshot), "source snapshot changed while copying")
    listing = entries if not plain_model else dict(package=entries, catalog=plain.catalog_snapshot(job, source, pins["freeze"]))
    source_hash = record(job / "SOURCE.json", listing)
    if loop_identity is not None:
        import dev_loop_identity as bound

        bound.validate(loop_identity, expected_loop, intake, request, read(job / "FROZEN.json"),
                       runtime=bound.observed_runtime(entries, loop_identity))
    if plain_model:
        plain.check_catalog(job, listing["catalog"], pins["freeze"])
        plain.preflight(job, materials, pins["request"], retention_pin)
    if inspect_only:
        result = dict(schema="trnm-plain-evaluation-input-preflight-v1", pins=pins,
                      source_listing_sha256=source_hash, catalog=listing["catalog"])
        record(job / "PREFLIGHT.json", result)
        return result
    terms = dict(schema="trnm-isolated-circuit-evaluation-request-v1", job_id=secrets.token_hex(16),
                 pins=pins, parent=digest(request["parent"]), source_listing_sha256=source_hash,
                 freeze_file_sha256=sha((job / "FROZEN.json").read_bytes()),
                 request_file_sha256=sha(request_path.read_bytes()),
                 runtime=dict(python=sys.version.split()[0],
                              packages={n: importlib.metadata.version(n) for n in ("torch", "transformers", "peft")}),
                 cpu_limit_ns=1_000_000_000_000, evaluated_examples=2 * (len(request["future"]) + len(request["retention"])),
                 output_schema="trnm-isolated-circuit-evaluation-delivery-v1")
    if intake is not None:
        terms.update(schema=plain.ADMISSION, output_schema=plain.DELIVERY, job_id=intake["admission_sha256"],
                     intake_release=intake, intake_release_sha256=digest(intake))
        if retention_pin is not None:
            terms["source_retention_sha256"] = retention_pin
    if loop_identity is not None:
        bound_admission, bound_delivery = bound.schemas(loop_identity)
        terms.update(schema=bound_admission, output_schema=bound_delivery,
                     loop_identity=loop_identity, loop_identity_sha256=expected_loop,
                     chain_evaluator_sources=bound.chain_sources(loop_identity))
    import dev_funded_owned_evaluation as funded

    terms = funded.freeze_admission(job, materials, request_path, terms, request["timeout_seconds"])
    record(job / "ADMISSION.json", terms)


def valid_timeout(value):
    return value is None or (type(value) in (int, float) and 0 < value <= 86400)


def measure(job, command, env, *, timeout_seconds=None):
    """Retain measured child attempts, including failures; never infer full cost.

    A killed recorder may leave no receipt. Absence remains unknown, not zero.
    Receipt persistence and earlier/later pipeline stages are outside this clock.
    Optional wall timeout is at most one day; None retains the caller's existing
    supervision policy. It is not a CPU limit or a complete process-tree meter.
    """
    require(callable(getattr(os, "wait4", None)), "owned child CPU accounting requires wait4")
    require(valid_timeout(timeout_seconds), "invalid evaluation wall timeout")
    require(not os.path.lexists(job / ATTEMPT_FILE), "evaluation attempt already recorded")
    require(not any(os.path.lexists(job / name) for name in ("evaluation.stdout", "evaluation.stderr")),
            "evaluation logs already exist")
    request = sha((job / "ADMISSION.json").read_bytes())
    # The exclusive launch gate and output reservations are outside the terminal
    # recorder. A losing/colliding caller must not write another owner's outcome.
    intent = record(job / INTENT_FILE, dict(schema=INTENT_SCHEMA, request_sha256=request,
        command_sha256=digest(command), attempt_nonce=secrets.token_hex(16),
        wall_timeout_seconds=timeout_seconds, execution_authority=False))
    with (job / "evaluation.stdout").open("x+b") as stdout, (job / "evaluation.stderr").open("x+b") as stderr:
        return _measure_owned(job, command, env, request, intent, stdout, stderr, timeout_seconds)


def _wait_owned(child, deadline=None):
    """Only this owner reaps this PID; Popen.wait/poll must not run in parallel."""
    while True:
        pid, status, usage = os.wait4(child.pid, 0 if deadline is None else os.WNOHANG)
        if pid:
            require(pid == child.pid, "wait4 returned a different child")
            # Avoid a second waitpid in Popen cleanup. No process-global CPU
            # delta can attribute other evaluation jobs to this receipt.
            child.returncode = os.waitstatus_to_exitcode(status)
            return usage
        remaining = deadline - time.monotonic_ns()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(child.args, 0)
        time.sleep(min(remaining / 1_000_000_000, 0.01))


def _measure_owned(job, command, env, request, intent, stdout, stderr, timeout_seconds):
    start = time.monotonic_ns()
    deadline = None if timeout_seconds is None else start + int(timeout_seconds * 1_000_000_000)
    child, usage = None, None
    status, returncode, error_type, failure = "unknown", None, None, None
    try:
        child = subprocess.Popen(command, cwd=job, env=env, stdout=stdout, stderr=stderr,
                                 start_new_session=True)
        try:
            usage = _wait_owned(child, deadline)
        except subprocess.TimeoutExpired:
            raise subprocess.TimeoutExpired(command, timeout_seconds) from None
        returncode = child.returncode
        status = "succeeded" if returncode == 0 else "failed"
        if deadline is not None and time.monotonic_ns() > deadline:
            raise subprocess.TimeoutExpired(command, timeout_seconds)
        if returncode:
            raise subprocess.CalledProcessError(returncode, command)
    except BaseException as error:
        error_type = type(error).__name__
        failure = error
        if isinstance(error, subprocess.TimeoutExpired) and child is not None and child.returncode is not None:
            status = "failed"
        if child is not None and child.returncode is None and not isinstance(error, ChildProcessError):
            try:
                # The unreaped session leader still owns this process-group ID.
                # Terminate its remaining group before reaping; do not signal a
                # possibly reused PID after a successful terminal wait4.
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                usage = _wait_owned(child)
                returncode, status = child.returncode, "failed"
            except BaseException as cleanup_error:
                error.add_note("evaluation child cleanup could not be completed: " + type(cleanup_error).__name__)
        raise
    finally:
        wall_ns = time.monotonic_ns() - start
        late_timeout = None
        if error_type is None and deadline is not None and wall_ns > deadline - start:
            # Scheduling can cross the original deadline after the post-wait
            # check. The retained terminal clock is the cost we actually claim.
            # The child is already reaped; its zero exit remains an observation,
            # and its possibly reused PID must never be signalled again.
            late_timeout = subprocess.TimeoutExpired(command, timeout_seconds)
            failure, error_type, status = late_timeout, "TimeoutExpired", "failed"
        cpu_ns = None if usage is None else round((usage.ru_utime + usage.ru_stime) * 1_000_000_000)
        try:
            require(sha((job / INTENT_FILE).read_bytes()) == intent, "evaluation launch intent changed")
            logs = {}
            for name, stream in (("evaluation.stdout", stdout), ("evaluation.stderr", stderr)):
                stream.flush()
                stream.seek(0)
                logs[name] = hashlib.file_digest(stream, "sha256").hexdigest()
            record(job / ATTEMPT_FILE, dict(schema=ATTEMPT_SCHEMA, request_sha256=request,
                intent_sha256=intent,
                command_sha256=digest(command), child_status=status, returncode=returncode,
                error_type=error_type, cpu_ns=cpu_ns, wall_ns=wall_ns, cpu_scope=CPU_SCOPE,
                logs=logs, cost_completeness_verified=False, execution_authority=False))
        except Exception as receipt_error:
            # Preserve the original execution failure if recording also fails.
            if error_type is None:
                raise
            failure.add_note("evaluation attempt receipt could not be persisted: " + type(receipt_error).__name__)
        if late_timeout is not None:
            raise late_timeout
    return cpu_ns, wall_ns


def attempt_cost_fields(job):
    return dict(evaluation_attempt_sha256=sha((job / ATTEMPT_FILE).read_bytes()),
                cpu_scope=CPU_SCOPE, cost_completeness_verified=False)


def verify_attempt_cost(job, cost, *, admission=None):
    """Verify retained child-cost statements; this is not execution authentication."""
    schema = cost.get("schema")
    require(schema in COST_SCHEMAS_V1 | COST_SCHEMAS_V2 | COST_SCHEMAS_V3 | COST_SCHEMAS_V4 | COST_SCHEMAS_V5, "unknown evaluation cost schema")
    import dev_funded_owned_evaluation as funded

    owned_admission = admission is not None and admission.get("schema") in funded.LEGACY_ADMISSIONS
    raw_admission = admission is not None and admission.get("schema") in funded.LIVE_ADMISSIONS
    require((schema in COST_SCHEMAS_V4) == owned_admission
            and (schema in COST_SCHEMAS_V5) == raw_admission,
            "funded admission requires its exact cost epoch; historical admissions cannot upgrade")
    if admission is not None:
        import dev_intake_evaluation as plain

        request_schema = admission.get("schema")
        if request_schema == "trnm-isolated-historical-evaluation-request-v1":
            family = "historical"
        elif request_schema in plain.ADMISSIONS:
            family = "plain-paired"
        else:
            require(request_schema in ("trnm-isolated-circuit-evaluation-request-v1",
                                       "trnm-isolated-circuit-evaluation-request-v2",
                                       "trnm-isolated-circuit-evaluation-request-v3"), "unknown cost admission schema")
            family = "circuit"
        version = "v5" if schema in COST_SCHEMAS_V5 else "v4" if schema in COST_SCHEMAS_V4 else "v3" if schema in COST_SCHEMAS_V3 else "v2" if schema in COST_SCHEMAS_V2 else "v1"
        require(schema == f"trnm-isolated-{family}-evaluation-cost-{version}", "cost family differs from admission")
        if request_schema == plain.ARTIFACT_ADMISSION:
            require(schema in COST_SCHEMAS_V2 | COST_SCHEMAS_V3, "artifact-bound admission requires cost v2 or v3")
    if schema in COST_SCHEMAS_V4 | COST_SCHEMAS_V5:
        return funded.verify_cost(job, cost, admission)
    if schema in COST_SCHEMAS_V1:
        require("evaluation_attempt_sha256" not in cost, "attempt pin requires cost v2 or v3")
        require(cost.get("cost_completeness_verified", False) is False, "historical cost completeness differs")
        return dict(scope="historical_evaluation_only", attempt_receipt_bound=False,
                    cost_completeness_verified=False)
    isolated = schema in COST_SCHEMAS_V3
    cpu_scope = CPU_SCOPE if isolated else CPU_SCOPE_V1
    attempt_schema = ATTEMPT_SCHEMA if isolated else ATTEMPT_SCHEMA_V1
    intent_schema = INTENT_SCHEMA if isolated else INTENT_SCHEMA_V1
    require(cost.get("cpu_scope") == cpu_scope and cost.get("cost_completeness_verified") is False,
            "evaluation cost scope differs")
    raw = (job / ATTEMPT_FILE).read_bytes()
    require(sha(raw) == cost.get("evaluation_attempt_sha256"), "evaluation attempt pin differs")
    attempt = read(job / ATTEMPT_FILE)
    require(set(attempt) == {"schema", "request_sha256", "command_sha256", "intent_sha256", "child_status", "returncode",
                            "error_type", "cpu_ns", "wall_ns", "cpu_scope", "logs",
                            "cost_completeness_verified", "execution_authority"}
            and attempt["schema"] == attempt_schema
            and attempt["request_sha256"] == sha((job / "ADMISSION.json").read_bytes())
            and attempt["child_status"] == "succeeded" and type(attempt["returncode"]) is int
            and attempt["returncode"] == 0 and attempt["error_type"] is None
            and attempt["cost_completeness_verified"] is False and attempt["execution_authority"] is False
            and attempt["cpu_scope"] == cpu_scope, "evaluation attempt scope or request differs")
    for key in ("cpu_ns", "wall_ns"):
        require(type(attempt[key]) is int and 0 <= attempt[key] < 2**64
                and type(cost.get(key)) is int and cost[key] == attempt[key], "evaluation attempt counters differ")
    require(attempt["wall_ns"] > 0 and isinstance(attempt["command_sha256"], str)
            and len(attempt["command_sha256"]) == 64
            and all(c in "0123456789abcdef" for c in attempt["command_sha256"]), "invalid attempt identity")
    intent_raw = (job / INTENT_FILE).read_bytes()
    require(sha(intent_raw) == attempt["intent_sha256"], "evaluation launch intent pin differs")
    intent = read(job / INTENT_FILE)
    intent_fields = {"schema", "request_sha256", "command_sha256", "attempt_nonce", "execution_authority"}
    if isolated:
        intent_fields.add("wall_timeout_seconds")
        require(valid_timeout(intent.get("wall_timeout_seconds")), "evaluation launch timeout differs")
    require(set(intent) == intent_fields
            and intent["schema"] == intent_schema and intent["execution_authority"] is False
            and intent["request_sha256"] == attempt["request_sha256"]
            and intent["command_sha256"] == attempt["command_sha256"]
            and isinstance(intent["attempt_nonce"], str) and len(intent["attempt_nonce"]) == 32
            and all(c in "0123456789abcdef" for c in intent["attempt_nonce"]), "evaluation launch intent differs")
    if isolated and intent["wall_timeout_seconds"] is not None:
        require(attempt["wall_ns"] <= int(intent["wall_timeout_seconds"] * 1_000_000_000),
                "evaluation wall timeout exceeded")
    logs = {name: sha((job / name).read_bytes()) for name in ("evaluation.stdout", "evaluation.stderr")}
    require(attempt["logs"] == logs, "evaluation attempt logs differ")
    return dict(scope="owned_child_and_reaped_descendants" if isolated else "historical_process_children_delta",
                concurrent_child_cpu_isolation_declared=isolated, attempt_receipt_bound=True,
                cost_completeness_verified=False, execution_authenticated=False)


def execute(job, materials):
    import dev_intake_evaluation as plain
    import dev_funded_owned_evaluation as funded

    terms = read(job / "ADMISSION.json")
    funded.validate_policy(job, terms, live=True)
    reservation = read(job / "RESERVATION.json")
    require(reservation["request"] == sha((job / "ADMISSION.json").read_bytes()), "reservation request mismatch")
    plain_model = terms["schema"] in plain.ADMISSIONS
    request_path = job / "PAIRED_INPUT.json"
    request = check_inputs(materials, terms["pins"], request_path=request_path, frozen_path=job / "FROZEN.json",
                           circuit=not plain_model)
    listing = read(job / "SOURCE.json")
    if plain_model:
        require(sha(request_path.read_bytes()) == terms["request_file_sha256"], "original paired request bytes differ")
        plain.check_retention_record(job, terms)
        plain.check_catalog(job, listing["catalog"], terms["pins"]["freeze"])
        if terms["schema"] in plain.BOUND_ADMISSIONS:
            import dev_loop_identity as bound

            bound.check_terms(job, terms, live=True)
    snapshot = job / "runtime" / "cell_experiments"
    before = source_files(snapshot)
    require(sha((job / "SOURCE.json").read_bytes()) == terms["source_listing_sha256"]
            and before == (listing["package"] if plain_model else listing), "evaluator snapshot mismatch")
    output = job / "evaluation"
    require(not output.exists(), "evaluation output exists")
    require(all(not os.path.lexists(job / name) for name in ("COST.json", "DELIVERY.json")),
            "evaluation publication exists")
    cpu_ns, wall_ns = funded.measure_funded(job, materials, request_path, terms)
    require(0 < cpu_ns <= terms["cpu_limit_ns"] and source_files(snapshot) == before, "CPU cap or evaluator changed")
    require(check_inputs(materials, terms["pins"], request_path=request_path, frozen_path=job / "FROZEN.json",
                           circuit=not plain_model) == request, "input changed after execution")
    result = read(output / "RESULT.json")
    if plain_model:
        plain.check_catalog(job, listing["catalog"], terms["pins"]["freeze"])
        plain.check_plain_result(result, terms)
        if terms["schema"] in plain.BOUND_ADMISSIONS:
            bound.check_terms(job, terms, live=True)
    require(result["schema"] == "hepta.paired-cold.result.v1" and result["circuit_loaded"] is (not plain_model)
            and result["external_teacher_calls_by_runner"] == 0 and result["request_sha256"] == terms["pins"]["request"],
            "wrong cold result")
    receipts = result["cold_receipts"]
    require([r["arm"] for r in receipts] == ["parent", "candidate"] and receipts[0]["pid"] != receipts[1]["pid"]
            and [r["model_digest"] for r in receipts] == [terms["parent"], terms["pins"]["candidate"]]
            and all(r["request_sha256"] == terms["pins"]["request"] for r in receipts),
            "wrong reloaded model or request")
    evaluated = sum(len(r["row_hashes"]) for r in receipts)
    require(evaluated == terms["evaluated_examples"], "incomplete paired rows")
    require(digest(read(output / "REQUEST.json")) == terms["pins"]["request"],
            "evaluated paired request differs")
    # A successful worker exit is insufficient to publish settlement inputs.
    # Reuse the existing row/score/route checks before either public file exists;
    # validation failures retain the worker but publish neither COST nor DELIVERY.
    # This does not authenticate execution or promote a declared gain to reward.
    paired_performance(job, terms, request, result)
    cost = dict(schema="trnm-isolated-circuit-evaluation-cost-v5", evaluated_examples=evaluated,
                cpu_ns=cpu_ns, wall_ns=wall_ns, **funded.cost_fields(job))
    if plain_model:
        cost.update(schema="trnm-isolated-plain-paired-evaluation-cost-v5")
    else:
        cost["circuit_work"] = result["measured_circuit_work"]
    cost_hash = record(job / "COST.json", cost)
    files = {p.relative_to(output).as_posix(): sha(p.read_bytes()) for p in sorted(output.rglob("*")) if p.is_file()}
    record(job / "DELIVERY.json", dict(schema=terms["output_schema"], request=reservation["request"],
        task=reservation["task"], reservation_sha256=sha((job / "RESERVATION.json").read_bytes()),
        model=terms["pins"]["candidate"], paired_request=terms["pins"]["request"], result_sha256=files["RESULT.json"],
        cost_sha256=cost_hash, raw_evaluation_files=files))


def semantic_sources(listing):
    """Keep source paths when binding a registered verifier implementation.

    Membership in an unordered set of package hashes cannot distinguish the
    registered verifier from a runner or test module in the same package.
    """
    require(type(listing) in (list, dict) and
            (type(listing) is list or "package" in listing), "semantic source listing differs")
    entries = listing if type(listing) is list else listing["package"]
    require(type(entries) is list and entries, "semantic source listing differs")
    sources = {}
    for entry in entries:
        require(type(entry) is dict and set(entry) == {"path", "sha256"}
                and type(entry["path"]) is str and entry["path"] not in sources
                and type(entry["sha256"]) is str and len(entry["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in entry["sha256"]),
                "semantic source entry differs")
        sources[entry["path"]] = entry["sha256"]
    return sources


def score_receipt(task, prediction, outcome, sources):
    from cell_adoption_readback import decode

    fields = {"schema", "record_id", "input_sha256", "answer_sha256", "verifier",
              "verifier_source_sha256", "parameters_sha256", "result",
              "student_execution_claimed", "production_eligible", "receipt_sha256", "success"}
    require(type(outcome) is dict and set(outcome) == fields
            and outcome["student_execution_claimed"] is False
            and outcome["production_eligible"] is False,
            "semantic receipt fields or scope differ")
    require(type(sources) is dict and sources, "semantic source mapping required")
    spec = task["task"]["verifier"]
    name = [spec["name"], spec["version"]]
    answer = prediction["answer"].encode()
    success = outcome["result"]["success"]
    receipt = {key: value for key, value in outcome.items() if key not in ("success", "receipt_sha256")}
    require(outcome["schema"] == "hepta.cell-experiments.semantic-receipt.v1"
            and outcome["record_id"] == task["record_id"] and outcome["verifier"] == name
            and outcome["verifier_source_sha256"] in sources.values()
            and outcome["parameters_sha256"] == digest(spec["parameters"])
            and outcome["input_sha256"] == prediction["input_sha256"] == sha(task["task"]["input"].encode())
            and outcome["answer_sha256"] == sha(answer) and outcome["receipt_sha256"] == digest(receipt)
            and type(success) is bool and outcome["success"] is success, "semantic receipt differs from original task")
    if name != ["json_artifact", "1"]:
        return success, False
    # data.register_verifier hashes the callback's source file. The built-in
    # json_artifact/1 callback belongs to data.py, not an arbitrary package file.
    require(sources.get("data.py") == outcome["verifier_source_sha256"],
            "JSON verifier source differs from registered implementation")
    require(set(spec["parameters"]) == {"expected"} and len(answer) <= 65536, "invalid JSON task or answer")
    try:
        matched = canonical(decode(answer, 65536)) == canonical(spec["parameters"]["expected"])
        reason = "structure_equal" if matched else "structure_mismatch"
    except (ValueError, TypeError):
        matched, reason = False, "invalid_json"
    require(outcome["result"] == {"success": matched, "reason": reason}, "semantic answer replay differs")
    return success, True


def circuit_work_from_rows(prediction, bundle):
    """Recount retained node/token records; this does not authenticate execution.

    The outer prediction exposes only the original input and final answer.
    Circuit work must include every local generation, including relay tokens.
    """
    trace = prediction.get("circuit_trace")
    require(type(trace) is dict and trace.get("profile") == "local_last_answer_v1",
            "unsupported retained Circuit work profile")
    graph, nodes, cost = (trace.get(name) for name in ("graph", "nodes", "cost"))
    require(type(graph) is dict and type(nodes) is list and nodes
            and graph in bundle["router"]["graphs"]
            and len(nodes) == len(graph["path"]), "retained Circuit node inventory differs")
    totals = dict(model_calls=len(nodes), input_tokens=0, output_tokens=0)
    provider_times = []
    budget = bundle["budget"]
    require(type(budget["model_calls"]) is int and len(nodes) <= budget["model_calls"],
            "retained Circuit call budget differs")
    for slot, (node, cell_id) in enumerate(zip(nodes, graph["path"])):
        require(type(node) is dict and type(node.get("slot")) is int
                and node["slot"] == slot and node.get("cell_id") == cell_id
                and cell_id in bundle["models"], "retained Circuit node identity differs")
        output = node.get("output")
        require(type(output) is dict and output.get("pid") == prediction["pid"]
                and output.get("loaded_model_digest") == digest(bundle["models"][cell_id])
                and output.get("external_effect_executed") is False,
                "retained Circuit model identity differs")
        runtime = bundle["models"][cell_id].get("runtime")
        require(type(runtime) is dict and runtime.get("message_protocol") == "native_chat_v2",
                "retained Circuit model message protocol differs")
        for kind in ("input", "output"):
            tokens, count = output.get(kind + "_ids"), output.get(kind + "_tokens")
            require(type(tokens) is list and type(count) is int
                    and (1 if kind == "input" else 0) <= count < 2**64
                    and count == len(tokens)
                    and all(type(token) is int and token >= 0 for token in tokens),
                    "retained Circuit token count differs")
            limit = budget["max_" + kind + "_tokens_per_call"]
            require(type(limit) is int and 0 < limit < 2**64 and count <= limit,
                    "retained Circuit token budget differs")
            # A Circuit ceiling cannot enlarge a component's frozen budget.
            # Match the original bundle registry and Predictor input refusal.
            configured = runtime.get("max_input_tokens" if kind == "input" else "max_new_tokens")
            require(type(configured) is int and 0 < configured <= limit and count <= configured,
                    "retained Circuit model token budget differs")
            totals[kind + "_tokens"] += len(tokens)
        require(digest(output["input_ids"]) == output.get("input_ids_sha256"),
                "retained Circuit token identity differs")
        circuit_generation_from_rows(output, bundle["models"][cell_id])
        elapsed = output.get("elapsed_seconds")
        require(_finite_nonnegative_seconds(elapsed), "retained Circuit node timing differs")
        provider_times.append(elapsed)
    require(type(cost) is dict and all(type(cost.get(key)) is int
            and cost[key] == value and value < 2**64 for key, value in totals.items()),
            "retained Circuit row cost differs from node records")
    # The frozen local_last_answer_v1 producer sums these serial generate/decode
    # clocks in node order. They are nested observations, not independent CPU
    # charges or authenticated physical cost, and must not be added to total time.
    provider_seconds = sum(provider_times)
    require(_finite_nonnegative_seconds(provider_seconds)
            and _finite_nonnegative_seconds(cost.get("provider_seconds"))
            and cost["provider_seconds"] == provider_seconds,
            "retained Circuit provider timing differs")
    require(type(cost.get("verifier_calls")) is int and cost["verifier_calls"] == 0,
            "retained Circuit verifier count differs")
    require(_finite_nonnegative_seconds(prediction.get("elapsed_seconds"))
            and prediction["elapsed_seconds"] >= provider_seconds,
            "retained Circuit elapsed timing differs")
    circuit_dataflow_from_rows(prediction, bundle, graph, nodes)
    return totals


def _finite_nonnegative_seconds(value):
    # Bound integers before math.isfinite so malformed JSON integers fail closed
    # instead of raising OverflowError while converting them to binary64.
    return (type(value) in (int, float) and 0 <= value <= sys.float_info.max
            and math.isfinite(value))


def circuit_generation_from_rows(output, model):
    """Replay the original native-chat generation limit and termination rule.

    EOS identity is retained metadata, not independently loaded tokenizer state.
    This checks its exact type and the discrete relation to retained output IDs;
    it does not prove decoding, model execution or successful task completion.
    """
    maximum = model["runtime"]["max_new_tokens"]
    require(type(maximum) is int and 0 < maximum < 2**64
            and type(output.get("max_new_tokens")) is int
            and output["max_new_tokens"] == maximum
            and len(output["output_ids"]) <= maximum,
            "retained Circuit generation limit differs")
    eos = output.get("eos_token_id")
    require("eos_token_id" in output and (eos is None or type(eos) is int and eos >= 0),
            "retained Circuit EOS identity differs")
    seen = eos is not None and eos in output["output_ids"]
    capped = len(output["output_ids"]) >= maximum and not seen
    expected = dict(eos_seen=seen, hit_output_limit=capped,
                    finish_reason="eos_token" if seen else "max_new_tokens" if capped else "other")
    observed = {key: output.get(key) for key in expected}
    require(canonical(observed) == canonical(expected),
            "retained Circuit generation termination differs")


def circuit_dataflow_from_rows(prediction, bundle, graph, nodes):
    """Replay the frozen two-slot input/relay/final-output relation only.

    This is the retained local_last_answer_v1 contract. It neither executes
    archived evaluator code nor authenticates the recorded model generations.
    Tokenizer execution remains outside this structural readback. The frozen
    prompt router is independently checked after the dataflow relation.
    """
    require(len(nodes) == 2 and len(set(graph["path"])) == 2
            and graph.get("edges") in ([], ["answer"]),
            "retained Circuit dataflow profile differs")
    initial = nodes[0].get("request")
    require(type(initial) is dict and set(initial) == {"input", "messages"}
            and type(initial["input"]) is str and type(initial["messages"]) is list
            and 1 <= len(initial["messages"]) <= 129,
            "retained Circuit initial request differs")
    messages = initial["messages"]
    require(all(type(message) is dict and set(message) == {"role", "content"}
            and message["role"] in ("user", "assistant", "tool")
            and type(message["content"]) is str and len(message["content"].encode()) <= 65536
            for message in messages)
            and messages[0] == {"role": "user", "content": initial["input"]}
            and messages[-1]["role"] != "assistant",
            "retained Circuit initial messages differ")
    for node in nodes:
        output = node["output"]
        require(type(output.get("answer")) is str
                and type(output.get("rendered_input")) is str
                and output.get("message_protocol") == "native_chat_v2"
                and output.get("input_sha256") == sha(initial["input"].encode())
                and output.get("rendered_input_sha256") == sha(output["rendered_input"].encode()),
                "retained Circuit node input identity differs")
    expected_messages = list(messages)
    if graph["edges"]:
        answer = nodes[0]["output"]["answer"]
        limit = bundle["budget"]["max_relay_bytes"]
        require(type(limit) is int and 0 < limit < 2**64 and len(answer.encode()) <= limit,
                "retained Circuit relay byte budget differs")
        expected_messages.append({"role": "tool", "content": answer})
    require(nodes[1].get("request") == {"input": initial["input"], "messages": expected_messages},
            "retained Circuit answer relay differs")
    first, last = nodes[0]["output"], nodes[-1]["output"]
    expected = {**last, **{key: first[key] for key in (
        "input_sha256", "rendered_input_sha256", "input_tokens", "input_ids",
        "input_ids_sha256", "rendered_input")},
        "loaded_model_digest": digest(bundle), "elapsed_seconds": prediction.get("elapsed_seconds"),
        "time_scope": "route and both local generations; excludes model load",
        "circuit_trace": prediction["circuit_trace"]}
    require(canonical(expected) == canonical(prediction), "retained Circuit final prediction differs")
    route = prediction["circuit_trace"].get("route")
    require(type(route) is dict and route.get("router_digest") == bundle["router_sha256"]
            == digest(bundle["router"]) and route.get("graph_id") == graph["graph_id"],
            "retained Circuit route identity differs")
    circuit_router_from_rows(route, bundle["router"], initial["input"])


def circuit_router_from_rows(route, router, prompt):
    """Check the lexical ridge route without loading models or archived code.

    Binary64 dot products can differ across BLAS reduction orders. Exact rational
    references and a declared roundoff envelope admit those score differences;
    a distinct-row winner must remain separated across the complete envelope.
    Ambiguous near ties are refused, not labelled successful router replay.
    This does not authenticate execution, training provenance or measured time.
    """
    graphs, weights = router.get("graphs"), router.get("weights")
    plan = router.get("plan")
    require(type(plan) is dict and type(plan.get("feature_dimensions")) is int,
            "retained Circuit router numeric contract differs")
    dimensions = plan["feature_dimensions"]
    require(router.get("schema") == "hepta.prompt-graph-router.v4"
            and router.get("feature_spec") == "signed SHA256 lexical hashes of original prompt; L2 normalize; bias=1"
            and dimensions in (8, 16, 32, 64)
            and type(graphs) is list and 1 <= len(graphs) <= 32
            and all(type(row) is dict and type(row.get("graph_id")) is str
                    and row["graph_id"] for row in graphs)
            and len({row["graph_id"] for row in graphs}) == len(graphs)
            and type(weights) is list and len(weights) == len(graphs)
            and all(type(row) is list and len(row) == dimensions + 1 for row in weights)
            and sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.min_exp == -1021 and sys.float_info.max_exp == 1024,
            "retained Circuit router numeric contract differs")
    finite = lambda value: (type(value) in (int, float) and abs(value) <= sys.float_info.max
                            and math.isfinite(value))
    require(all(finite(value) for row in weights for value in row),
            "retained Circuit router numeric contract differs")
    require(type(prompt) is str and 0 < len(prompt.encode()) <= 65536,
            "retained Circuit router numeric contract differs")
    tokens = re.findall(r"[a-z_]+|\d+|[^\s]", prompt.lower())
    counts = [0] * dimensions
    for token in tokens:
        hashed = hashlib.sha256(token.encode()).digest()
        counts[int.from_bytes(hashed[:4], "big") % dimensions] += 1 if hashed[4] & 1 else -1
    squared = sum(value * value for value in counts)
    # The bounded integer norm reduction is exact in binary64; only sqrt and
    # normalization round, as in the original NumPy feature implementation.
    require(squared <= 2**53, "retained Circuit router numeric contract differs")
    norm = math.sqrt(squared)
    features = [value / norm if norm else 0.0 for value in counts] + [1.0]
    require(route.get("features_digest") == digest(features), "retained Circuit router features differ")
    require(route.get("reads") == "original visible task input only; no final outcome or reference",
            "retained Circuit router input scope differs")
    scores = route.get("scores")
    require(type(scores) is list and len(scores) == len(graphs)
            and all(type(value) is float and math.isfinite(value) for value in scores),
            "retained Circuit router score differs")
    intervals, products = [], []
    unit = Fraction(1, 2**53)
    subnormal = Fraction(1, 2**1074)
    for row, observed in zip(weights, scores):
        terms = [Fraction.from_float(float(weight)) * Fraction.from_float(feature)
                 for weight, feature in zip(row, features)]
        total, magnitude = sum(terms), sum(map(abs, terms))
        require(magnitude <= Fraction.from_float(sys.float_info.max) / 2,
                "retained Circuit router numeric contract differs")
        if sum(term != 0 for term in terms) <= 1:
            # Zero terms and addition of zero introduce no dot-reduction error.
            rounded = Fraction.from_float(float(total))
            lower = upper = rounded
        else:
            operations = 2 * len(terms)
            denominator = 1 - operations * unit
            error = (operations * unit * magnitude + operations * subnormal) / denominator
            lower, upper = total - error, total + error
        require(lower <= Fraction.from_float(observed) <= upper,
                "retained Circuit router score differs")
        intervals.append((lower, upper))
        products.append(terms)
    chosen = min(range(len(scores)), key=lambda index: (-scores[index], graphs[index]["graph_id"]))
    require(route.get("graph_id") == graphs[chosen]["graph_id"],
            "retained Circuit router selection differs")
    low, high = intervals[chosen]
    for index, (other_low, other_high) in enumerate(intervals):
        if index == chosen:
            continue
        exact_tie = (scores[index] == scores[chosen]
                     and (products[index] == products[chosen] or low == high == other_low == other_high))
        require(exact_tie or low > other_high,
                "retained Circuit router winner is numerically ambiguous")
    expected_cost = dict(prompt_bytes=len(prompt.encode()), lexical_hashes=len(tokens),
                         score_dot_mac=len(graphs) * len(features))
    cost = route.get("cost")
    require(type(cost) is dict and all(type(cost.get(key)) is int and cost[key] == value
            for key, value in expected_cost.items()) and cost.get("full_operation_count_known") is False,
            "retained Circuit router cost differs")
    require(all(finite(cost.get(key)) and cost[key] >= 0 for key in ("wall_seconds", "cpu_seconds")),
            "retained Circuit router timing differs")


def paired_performance(job, admission, request, result):
    import dev_intake_evaluation as plain

    panels = ("future", "retention")
    arms = ("parent", "candidate")
    models = dict(parent=admission["parent"], candidate=admission["pins"]["candidate"])
    output = job / "evaluation"
    listing = read(job / "SOURCE.json")
    sources = semantic_sources(listing)
    tasks = [(panel, task) for panel in panels for task in request[panel]]
    receipts = [read(output / arm / "END.json") for arm in arms]
    require(result["schema"] == "hepta.paired-cold.result.v1" and result["evaluation_order"] == list(panels)
            and result["circuit_loaded"] is (request["parent"]["schema"] == "hepta.frozen-circuit-bundle.v1")
            and result["external_teacher_calls_by_runner"] == 0
            and all(result[field] is False for field in ("authenticated_users_established",
                    "prospective_arrival_authenticated", "production_adoption", "settlement"))
            and result["request_sha256"] == admission["pins"]["request"]
            and receipts == result["cold_receipts"] and receipts[0]["pid"] != receipts[1]["pid"]
            and 2 * len(tasks) == admission["evaluated_examples"], "paired evaluation scope or cold processes differ")
    for arm, receipt in zip(arms, receipts):
        require(receipt["arm"] == arm and receipt["model_digest"] == models[arm]
                and receipt["request_sha256"] == result["request_sha256"]
                and len(receipt["row_hashes"]) == len(tasks), "cold arm or row count differs")

    categories = {(False, False): "neither", (True, False): "parent_only",
                  (False, True): "candidate_only", (True, True): "both"}
    counts = {panel: dict.fromkeys(categories.values(), 0) for panel in panels}
    work = {arm: dict(model_calls=0, input_tokens=0, output_tokens=0) for arm in arms}
    rows = []
    seen_tasks, seen_inputs = set(), set()
    for index, (panel, task) in enumerate(tasks):
        # The original paired runner checks both panels together. Rehashing a
        # copied archived row must not turn one task into additional evidence.
        task_id = task["task_id"]
        require(type(task_id) is str and task_id and task_id not in seen_tasks,
                "paired repeated task identity")
        seen_tasks.add(task_id)
        task_hash = digest(task)
        inputs, scores, replayed, node_inputs = [], [], [], []
        for arm, receipt in zip(arms, receipts):
            row = read(output / arm / f"{index:04d}.json")
            prediction = row["prediction"]
            require(row["panel"] == panel and row["task_id"] == task["task_id"] and row["task_sha256"] == task_hash
                    and prediction["pid"] == receipt["pid"] and prediction["loaded_model_digest"] == models[arm]
                    and digest(row) == receipt["row_hashes"][index], "cold row differs from model, task, or receipt")
            inputs.append((row["input_ids_sha256"], prediction["rendered_input_sha256"], prediction["input_tokens"]))
            if result["circuit_loaded"]:
                measured = circuit_work_from_rows(prediction, request[arm])
                original_messages = task["task"].get("messages")
                if original_messages is None:
                    original_messages = [{"role": "user", "content": task["task"]["input"]}]
                require(prediction["circuit_trace"]["nodes"][0]["request"] == {
                    "input": task["task"]["input"], "messages": original_messages},
                    "retained Circuit task input differs")
                node_inputs.append(prediction["input_ids_sha256"])
                for key, value in measured.items():
                    work[arm][key] += value
                    require(work[arm][key] < 2**64, "retained Circuit total exceeds counter range")
            else:
                plain.check_plain_prediction(prediction, request[arm])
            score, independent = score_receipt(task, prediction, row["outcome"], sources)
            scores.append(score)
            replayed.append(independent)
        require(inputs[0] == inputs[1], "paired effective inputs differ")
        token_hash = inputs[0][0]
        require(type(token_hash) is str and len(token_hash) == 64
                and all(char in "0123456789abcdef" for char in token_hash),
                "paired model input token digest differs")
        require(token_hash not in seen_inputs, "paired repeated model input token IDs")
        seen_inputs.add(token_hash)
        require(all(value == token_hash for value in node_inputs),
                "retained Circuit task token identity differs")
        category = categories[tuple(scores)]
        counts[panel][category] += 1
        rows.append(dict(panel=panel, task_sha256=task_hash, outcome=category, answers_regraded=all(replayed)))
    delta = counts["future"]["candidate_only"] - counts["future"]["parent_only"]
    retained = counts["retention"]["both"] > 0 and counts["retention"]["parent_only"] == 0
    require(canonical(counts) == canonical(result["counts"]) and type(result["future_success_count_delta"]) is int
            and delta == result["future_success_count_delta"] and retained is result["old_parent_successes_preserved"],
            "paired aggregate differs from cold rows")
    if result["circuit_loaded"]:
        require(canonical(work) == canonical(result.get("measured_circuit_work")),
                "paired Circuit work differs from cold node records")
    return dict(parent_sha256=models["parent"], candidate_sha256=models["candidate"],
                request_sha256=result["request_sha256"], rows=rows, counts=counts,
                future_success_count_delta=delta, old_parent_successes_preserved=retained,
                prospective_arrival_authenticated=False, actual_consumer_use_verified=False,
                production_adoption=False, learning_improvement_bonus=False)


def verify(job, *, expected_release=None):
    """Read the retained byte and operation commitments without modifying the capture."""
    import cell_learning_business_economics as economics
    import dev_intake_evaluation as plain

    a, r, c, d, n = (read(job / (name + ".json")) for name in
                      ("ADMISSION", "RESERVATION", "COST", "DELIVERY", "CURRENT"))
    request = sha((job / "ADMISSION.json").read_bytes())
    output = sha((job / "DELIVERY.json").read_bytes())
    evidence = sha((job / "evaluation/RESULT.json").read_bytes())
    charge = sha((job / "COST.json").read_bytes())
    cost_scope = verify_attempt_cost(job, c, admission=a)
    require(type(a.get("evaluated_examples")) is int and 0 < a["evaluated_examples"] < 2**64
            and type(c.get("evaluated_examples")) is int
            and c["evaluated_examples"] == a["evaluated_examples"],
            "evaluation example counters differ")
    require(type(a.get("cpu_limit_ns")) is int and 0 < a["cpu_limit_ns"] < 2**64
            and type(c.get("cpu_ns")) is int and 0 < c["cpu_ns"] <= a["cpu_limit_ns"],
            "evaluation CPU cap exceeded or invalid")
    historical = a["schema"] == "trnm-isolated-historical-evaluation-request-v1"
    if expected_release is not None:
        require(a["schema"] in plain.ADMISSIONS and a["intake_release_sha256"] == expected_release,
                "independently retained release differs")
    if a["schema"] in plain.ADMISSIONS:
        spec, input_key = plain.ADMISSIONS[a["schema"]], "paired_request"
        retained = job / "PAIRED_INPUT.json"
        require(sha(retained.read_bytes()) == a["request_file_sha256"] and
                digest(read(retained)) == a["pins"]["request"], "original paired request bytes differ")
        plain.check_retention_record(job, a)
        plain.check_catalog(job, read(job / "SOURCE.json")["catalog"], a["pins"]["freeze"])
        plain.check_plain_result(read(job / "evaluation/RESULT.json"), a)
        if a["schema"] in plain.BOUND_ADMISSIONS:
            import dev_loop_identity as bound

            bound.check_terms(job, a)
    elif historical:
        scope = "retrospective_historical_A_and_authored_retention"
        spec = "trnm-isolated-historical-evaluation-delivery-v1"
        input_key = "retrospective_request"
    else:
        circuit_schemas = {f"trnm-isolated-circuit-evaluation-request-v{version}":
                           f"trnm-isolated-circuit-evaluation-delivery-v{version}" for version in (1, 2, 3)}
        require(a["schema"] in circuit_schemas, "wrong admission schema")
        spec = circuit_schemas[a["schema"]]
        input_key = "paired_request"
    require(d["schema"] == a["output_schema"] == spec and n["schema"] == "pon-native-task-operation-current-v3",
            "wrong capture schema")
    require(sha((job / "SOURCE.json").read_bytes()) == a["source_listing_sha256"], "source pin mismatch")
    frozen = read(job / "FROZEN.json")
    require(sha((job / "FROZEN.json").read_bytes()) == a["freeze_file_sha256"] and
            digest(frozen) == a["pins"]["freeze"] and digest(frozen["parent"]) == a["parent"]
            and digest(frozen["candidate"]) == a["pins"]["candidate"], "freeze pin mismatch")
    submitted = read(job / "evaluation/REQUEST.json")
    require(digest(submitted) == a["pins"]["request"], "evaluation request differs")
    if historical:
        history = read(job / "evaluation/RESULT.json")
        require(submitted == a["historical_work"] and history["scope"] == submitted["scope"] == scope
                and history["future_records"] == history["prospective_arrivals"] == history["certified_hepta_users"] == 0
                and history["request_sha256"] == a["pins"]["request"] and history["external_teachers_used"] == 0
                and history["weight_updates"] == 0 and history["adoption"] is False and
                history["arms"]["parent"]["model_sha256"] == a["parent"] and
                history["arms"]["candidate"]["model_sha256"] == a["pins"]["candidate"] and
                all(set(history["arms"][arm]["outcomes"]) == {"historical_training_A", "old_capability"}
                    and sha((job / "evaluation" / (arm + "-cold.json")).read_bytes()) ==
                    history["arms"][arm]["raw_file_sha256"] for arm in ("parent", "candidate")),
                "historical replay scope differs")
    else:
        # Replay the original admission relation, including retained tasks and
        # timeout. Separate self-consistent hashes cannot establish that these
        # request fields agree with the frozen paired contract.
        checked = check_inputs(job, a["pins"], request_path=job / "evaluation/REQUEST.json",
                               frozen_path=job / "FROZEN.json", circuit=a["schema"] not in plain.ADMISSIONS)
        require(checked == submitted and digest(submitted["parent"]) == a["parent"], "paired input mismatch")
        if a["schema"] not in plain.ADMISSIONS:
            result = read(job / "evaluation/RESULT.json")
            require("circuit_work" in c and "measured_circuit_work" in result
                    and canonical(c["circuit_work"]) == canonical(result["measured_circuit_work"]),
                    "evaluation Circuit cost differs")
    require(r["terms"] == n["original_full_contract"]["terms"] and
            r["request"] == request == d["request"] == bytes(r["terms"]["request"]).hex() and
            bytes(r["terms"]["model"]).hex() == a["pins"]["candidate"] == d["model"] and
            bytes(r["terms"]["input"]).hex() == a["pins"]["request"] == d[input_key], "funded terms mismatch")
    require(d["reservation_sha256"] == sha((job / "RESERVATION.json").read_bytes()) and
            r["task"] == d["task"] == n["task"] and n["output"] == output and
            evidence == d["result_sha256"] == n["target_receipt_commitment"] and
            charge == d["cost_sha256"] == n["declared_costs"]["measurement_receipt"] and
            n["declared_costs"]["evaluation_units"] == c["cpu_ns"], "delivery or measured cost mismatch")
    files = {p.relative_to(job / "evaluation").as_posix(): sha(p.read_bytes())
             for p in sorted((job / "evaluation").rglob("*")) if p.is_file()}
    require(files == d["raw_evaluation_files"], "raw evaluation bytes differ")
    effects = read(job / "SIGNED_EFFECTS.json")
    for key, expected in (("signed_delivery", n["original_delivery_operation"]),
                          ("signed_arbitration", n["current_payment"]["operation"])):
        require(economics._native_hash(b"tx-id", bytes.fromhex(effects[key])) == expected, "signed operation differs")
    payment = n["current_payment"]
    require(n["native_status"] == "settled" and n["remaining_native_escrow"] == 0 and
            n["current_branch_payment_membership"] is True and payment["subject"] == output and
            r["reserved_units"] == r["terms"]["budget"] == payment["beneficiary_credit"] == payment["gross_escrow_debit"]
            and n["actual_consumer_use_verified"] is False and n["learning_improvement_bonus"] is False and
            n["chainwork_awarded"] == 0, "native development fee or scope mismatch")
    from dev_evaluation_payment import payment_wire_bindings

    payment_evidence = payment_wire_bindings(a, r, n, effects, output)
    verified = dict(task=n["task"], output=output, result=evidence, measurement_receipt=charge,
                    payment_operation=payment["operation"], development_units=payment["beneficiary_credit"],
                    checked_evaluation_files=len(files), cost_scope=cost_scope,
                    payment_evidence=payment_evidence)
    if not historical:
        verified["paired_performance"] = paired_performance(job, a, submitted, read(job / "evaluation/RESULT.json"))
    return verified


def public_verification_summary(job, *, expected_release=None):
    """Verify all retained material, then expose only the public CLI contract.

    ``verify`` remains the internal ledger readback API. Its payment identifiers,
    amount, receipt commitments and nested evidence must not enter console logs.
    New internal fields do not automatically become public output fields.
    """
    verified = verify(job, expected_release=expected_release)
    return dict(schema="trnm.development-evaluation-public-summary.v2",
                status="CONSISTENT_ARCHIVED_STATEMENTS", scope="archived_development_evaluation",
                evaluation_mode="paired" if "paired_performance" in verified else "historical",
                checked_evaluation_files=verified["checked_evaluation_files"],
                signed_development_payment_bindings_consistent=True,
                native_development_fee_verified=False,
                payment_signatures_verified=False, native_transition_replayed=False,
                current_branch_membership_authenticated=False,
                actual_consumer_use_verified=False, learning_improvement_bonus=False,
                settlement_authorized=False, consensus_credit_authorized=False)


if __name__ == "__main__":
    if len(sys.argv) in (3, 4) and sys.argv[1] == "verify":
        expected = sys.argv[3] if len(sys.argv) == 4 else None
        print(json.dumps(public_verification_summary(Path(sys.argv[2]).resolve(strict=True),
                                                   expected_release=expected), sort_keys=True))
        sys.exit(0)
    mode, job_path, material_path, *extra = sys.argv[1:]
    job, materials = Path(job_path).resolve(strict=True), Path(material_path).resolve(strict=True)
    if mode == "prepare":
        source, freeze, request, candidate = extra
        prepare(job, materials, Path(source).resolve(strict=True), dict(freeze=freeze, request=request, candidate=candidate))
    elif mode == "execute" and not extra:
        execute(job, materials)
    else:
        raise ValueError("expected prepare or execute")
