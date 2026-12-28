"""Owned wait-domain accounting inside the actual funded paired execution.

The new admission fixes execution policy before the existing native reservation
commits its bytes. Existing monetary rules and CPU allowances are unchanged.
This is local accounting and retained contract identity, never authentication
of a source, signature, current chain, model benefit, payment or full cost.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import shutil
import sys
import time

import dev_owned_evaluation as owned

LEGACY_POLICY = "trnm-funded-paired-owned-policy-v1"
LEGACY_INTENT = "trnm-funded-paired-owned-intent-v1"
LEGACY_ATTEMPT = "trnm-funded-paired-owned-attempt-v1"
POLICY = "trnm-funded-paired-owned-policy-v2"
INTENT = "trnm-funded-paired-owned-intent-v2"
ATTEMPT = "trnm-funded-paired-owned-attempt-v2"
DIRECTORY = "owned-evaluation"
SOURCES = "funded-evaluator-sources"
INTENT_FILE = "EVALUATION_STARTED.json"
ATTEMPT_FILE = "EVALUATION_ATTEMPT.json"
LEGACY_UPGRADES = {
    "trnm-isolated-circuit-evaluation-request-v1":
        ("trnm-isolated-circuit-evaluation-request-v2", "trnm-isolated-circuit-evaluation-delivery-v2"),
    "trnm-isolated-plain-paired-evaluation-request-v1":
        ("trnm-isolated-plain-paired-evaluation-request-v2", "trnm-isolated-plain-paired-evaluation-delivery-v2"),
    "trnm-isolated-bound-paired-evaluation-request-v2":
        ("trnm-isolated-bound-paired-evaluation-request-v4", "trnm-isolated-bound-paired-evaluation-delivery-v4"),
    "trnm-isolated-bound-paired-evaluation-request-v3":
        ("trnm-isolated-bound-paired-evaluation-request-v5", "trnm-isolated-bound-paired-evaluation-delivery-v5"),
}
UPGRADES = {
    "trnm-isolated-circuit-evaluation-request-v1":
        ("trnm-isolated-circuit-evaluation-request-v3", "trnm-isolated-circuit-evaluation-delivery-v3"),
    "trnm-isolated-plain-paired-evaluation-request-v1":
        ("trnm-isolated-plain-paired-evaluation-request-v3", "trnm-isolated-plain-paired-evaluation-delivery-v3"),
    "trnm-isolated-bound-paired-evaluation-request-v2":
        ("trnm-isolated-bound-paired-evaluation-request-v6", "trnm-isolated-bound-paired-evaluation-delivery-v6"),
    "trnm-isolated-bound-paired-evaluation-request-v3":
        ("trnm-isolated-bound-paired-evaluation-request-v7", "trnm-isolated-bound-paired-evaluation-delivery-v7"),
}
LEGACY_ADMISSIONS = {pair[0]: pair[1] for pair in LEGACY_UPGRADES.values()}
LIVE_ADMISSIONS = {pair[0]: pair[1] for pair in UPGRADES.values()}
ADMISSIONS = {**LEGACY_ADMISSIONS, **LIVE_ADMISSIONS}
LEGACY_SOURCE_NAMES = (
    "dev_circuit_evaluation.py", "dev_intake_evaluation.py", "dev_loop_identity.py",
    "dev_runtime_artifacts.py", "dev_evaluation_payment.py", "cell_learning_business_economics.py",
    "cell_adoption_readback.py",
    "dev_funded_owned_evaluation.py", "dev_owned_evaluation.py", "w1_owned_process_collector_v1.py",
)
SOURCE_NAMES = (*LEGACY_SOURCE_NAMES, owned.RAW_WAIT4)
# -I ignores caller PYTHONPATH and user site. Installed venv/system site
# initialization (.pth and sitecustomize) still runs and is not byte-bound here.
# Dependency closure and startup authentication are not established. Offline
# flags and the one retained package path are installed before importing Hepta.
# The original cold arms exec Python with -m, so that same fixed path is also
# passed to those children; no caller PYTHONPATH is inherited.
# The original user+network namespace command and each arm's timeout remain.
BOOTSTRAP = (
    "import os,runpy,sys;"
    "os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',"
    "TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1');"
    "sys.path.insert(0,sys.argv[1]);"
    "os.environ['PYTHONPATH']=sys.argv[1];"
    "sys.argv=['paired_cold',*sys.argv[2:]];"
    "runpy.run_module('cell_experiments.paired_cold',run_name='__main__')"
)
LEGACY_POLICY_FIELDS = set(("schema command cwd materials request_path python_executable "
    "python_elf pyvenv_config_sha256 payload_interpreter_binding "
    "unshare_executable wall_limit_ns cleanup_grace_ms max_processes max_log_bytes "
    "source_sha256 executable_sha256 supervisor_executable_sha256 "
    "original_per_arm_timeout_seconds").split())
POLICY_FIELDS = LEGACY_POLICY_FIELDS | {"caller_wait4_abi"}
FALSE_FLAGS = {key: False for key in (
    "execution_authenticated", "payment_signatures_verified", "native_transition_replayed",
    "current_branch_membership_authenticated", "native_payment_verified", "settlement_authorized",
    "learning_reward_authorized", "consensus_credit_authorized", "cost_completeness_verified",
    "hard_cpu_quota_enforced", "production_activation", "may_dispatch_again",
)}
require, canonical, sha, digest = owned.require, owned.canonical, owned.sha, owned.digest
read_bytes, read_json = owned.read_bytes, owned.read_json


def write_new(path, value):
    raw = canonical(value) + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(raw)


def absolute(value):
    require(type(value) is str and Path(value).is_absolute()
            and ".." not in Path(value).parts and "\x00" not in value, "absolute funded path required")
    return value


def command_for(policy, admission):
    return [policy["unshare_executable"], "-Urn", "--", policy["python_executable"], "-I", "-B",
            "-c", BOOTSTRAP, str(Path(policy["cwd"]) / "runtime"),
            policy["request_path"], admission["pins"]["request"], policy["materials"],
            str(Path(policy["cwd"]) / "evaluation")]


def executable_pin(path):
    fd, raw = owned.opened(path, 512 * 1024 * 1024, executable=True)
    os.close(fd)
    return sha(raw)


def freeze_admission(job, materials, request_path, admission, timeout_seconds, *, wall_limit_ns=None):
    """Commit a new policy before reservation; never upgrade old retained bytes."""
    require(admission["schema"] in UPGRADES, "unsupported fresh funded admission")
    require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
            and 0 < timeout_seconds <= 86400, "finite original arm timeout required")
    job, materials, request_path = (Path(p).resolve(strict=True) for p in (job, materials, request_path))
    python = str(Path(sys.executable).absolute())
    python_elf = str(Path(python).resolve(strict=True))
    pyvenv = Path(python).parent.parent / "pyvenv.cfg"
    launcher = shutil.which("unshare")
    require(launcher is not None, "the original unshare isolation is required")
    launcher = str(Path(launcher).resolve(strict=True))
    if wall_limit_ns is None:
        # Each original arm keeps its own cap. The new total wall envelope adds
        # a fixed 30-second outer-runner allowance, explicitly signed in policy.
        wall_limit_ns = 2 * math.ceil(timeout_seconds * 1_000_000_000) + 30_000_000_000
    require(owned.integer(wall_limit_ns, 1, 86400_000_000_000), "bounded funded wall envelope required")
    caller_wait4_abi = owned.raw_wait4_module().runtime_abi()
    source_dir = job / SOURCES
    source_dir.mkdir(exist_ok=False)
    pins = {}
    for name in SOURCE_NAMES:
        raw = read_bytes(Path(__file__).with_name(name), 4 * 1024 * 1024)
        with (source_dir / name).open("xb") as stream:
            stream.write(raw)
        pins[name] = sha(raw)
    pyvenv_pin = None
    if pyvenv.is_file():
        raw = read_bytes(pyvenv, 1024 * 1024)
        with (source_dir / "payload-pyvenv.cfg").open("xb") as stream:
            stream.write(raw)
        pyvenv_pin = sha(raw)
    policy = dict(schema=POLICY, cwd=str(job), materials=str(materials), request_path=str(request_path),
                  python_executable=python, python_elf=python_elf, pyvenv_config_sha256=pyvenv_pin,
                  payload_interpreter_binding="invocation path and ELF revalidated; secondary exec is not descriptor-bound",
                  unshare_executable=launcher,
                  wall_limit_ns=wall_limit_ns, cleanup_grace_ms=3000, max_processes=256,
                  max_log_bytes=16 * 1024 * 1024, source_sha256=pins,
                  executable_sha256=executable_pin(launcher),
                  supervisor_executable_sha256=executable_pin(python_elf),
                  original_per_arm_timeout_seconds=timeout_seconds, caller_wait4_abi=caller_wait4_abi)
    result = dict(admission)
    result["schema"], result["output_schema"] = UPGRADES[admission["schema"]]
    policy["command"] = command_for(policy, result)
    result["owned_execution_policy"] = policy
    result["owned_execution_policy_sha256"] = digest(policy)
    validate_policy(job, result, live=True)
    return result


def validate_policy(job, admission, *, live=False):
    require(admission.get("schema") in ADMISSIONS
            and admission.get("output_schema") == ADMISSIONS[admission["schema"]],
            "fresh owned funded admission required; historical admissions are read-only")
    legacy = admission["schema"] in LEGACY_ADMISSIONS
    require(not live or not legacy, "legacy funded owned admissions are read-only")
    policy = admission.get("owned_execution_policy")
    expected_fields = LEGACY_POLICY_FIELDS if legacy else POLICY_FIELDS
    require(type(policy) is dict and set(policy) == expected_fields
            and policy["schema"] == (LEGACY_POLICY if legacy else POLICY)
            and digest(policy) == admission.get("owned_execution_policy_sha256"), "funded execution policy differs")
    source_names = LEGACY_SOURCE_NAMES if legacy else SOURCE_NAMES
    if not legacy:
        module = owned.raw_wait4_module()
        module.validate_abi(policy["caller_wait4_abi"])
        if live:
            require(module.runtime_abi() == policy["caller_wait4_abi"], "funded raw wait4 ABI differs")
    for key in ("cwd", "materials", "request_path", "python_executable", "python_elf", "unshare_executable"):
        absolute(policy[key])
    require(policy["payload_interpreter_binding"] ==
            "invocation path and ELF revalidated; secondary exec is not descriptor-bound",
            "funded payload interpreter binding scope differs")
    config = Path(job) / SOURCES / "payload-pyvenv.cfg"
    config_pin = policy["pyvenv_config_sha256"]
    require((config_pin is None and not os.path.lexists(config))
            or (owned.hex_pin(config_pin) and sha(read_bytes(config, 1024 * 1024)) == config_pin),
            "retained payload Python environment differs")
    require(policy["request_path"] == str(Path(policy["cwd"]) / "PAIRED_INPUT.json")
            and policy["command"] == command_for(policy, admission), "funded isolated command differs")
    require(type(policy["source_sha256"]) is dict and set(policy["source_sha256"]) == set(source_names),
            "funded evaluator source roster differs")
    for key, low, high in (("wall_limit_ns", 1, 86400_000_000_000), ("cleanup_grace_ms", 100, 30000),
                          ("max_processes", 4, 4096), ("max_log_bytes", 1024, 16 * 1024 * 1024)):
        require(owned.integer(policy[key], low, high), "invalid funded limit: " + key)
    require(owned.integer(admission.get("cpu_limit_ns"), 1, 2**64 - 1), "original funded CPU cap required")
    require(owned.integer(admission.get("evaluated_examples"), 1, 2**64 - 1), "original evaluated example cap required")
    for key in ("executable_sha256", "supervisor_executable_sha256"):
        require(owned.hex_pin(policy[key]), "funded executable pin differs")
    for name, pin in policy["source_sha256"].items():
        require(owned.hex_pin(pin) and sha(read_bytes(Path(job) / SOURCES / name, 4 * 1024 * 1024)) == pin,
                "retained funded evaluator source differs")
        if live:
            require(sha(read_bytes(Path(__file__).with_name(name), 4 * 1024 * 1024)) == pin,
                    "live funded evaluator source differs")
    require(sha(read_bytes(Path(job) / "SOURCE.json")) == admission["source_listing_sha256"]
            and sha(read_bytes(Path(job) / "FROZEN.json")) == admission["freeze_file_sha256"]
            and sha(read_bytes(Path(job) / "PAIRED_INPUT.json")) == admission["request_file_sha256"],
            "funded retained input bytes differ")
    frozen = read_json(Path(job) / "FROZEN.json")
    require(type(policy["original_per_arm_timeout_seconds"]) in (int, float)
            and math.isfinite(policy["original_per_arm_timeout_seconds"])
            and 0 < policy["original_per_arm_timeout_seconds"] <= 86400
            and policy["original_per_arm_timeout_seconds"] == frozen["timeout_seconds"],
            "original per-arm timeout changed")
    require(policy["source_sha256"]["w1_owned_process_collector_v1.py"] == owned.COLLECTOR_SHA256,
            "funded collector differs from fixed reviewed source")
    if not legacy:
        require(policy["source_sha256"][owned.RAW_WAIT4] == owned.RAW_WAIT4_SHA256,
                "funded raw wait4 source differs from fixed reviewed source")
    if live:
        require(str(Path(job).resolve(strict=True)) == policy["cwd"]
                and str(Path(sys.executable).absolute()) == policy["python_executable"]
                and str(Path(sys.executable).resolve(strict=True)) == policy["python_elf"],
                "funded live working directory or interpreter differs")
        require(executable_pin(policy["unshare_executable"]) == policy["executable_sha256"]
                and executable_pin(policy["python_elf"]) == policy["supervisor_executable_sha256"],
                "funded live executable differs")
        live_config = Path(policy["python_executable"]).parent.parent / "pyvenv.cfg"
        require((config_pin is None and not os.path.lexists(live_config))
                or (owned.hex_pin(config_pin) and sha(read_bytes(live_config, 1024 * 1024)) == config_pin),
                "live payload Python environment differs")
    return policy


def contract_binding(job, admission):
    """Compare original committed fields and reservation wire; no signature claim."""
    import cell_learning_business_economics as economics
    import dev_evaluation_payment as payment

    raw = read_bytes(Path(job) / "ADMISSION.json")
    require(read_json(Path(job) / "ADMISSION.json") == admission, "funded admission changed")
    reservation_raw = read_bytes(Path(job) / "RESERVATION.json")
    reservation = owned.decode(reservation_raw)
    terms = economics._terms(reservation["terms"], wire=True)
    request = sha(raw)
    require(reservation["request"] == terms["request"] == request
            and terms["model"] == admission["pins"]["candidate"]
            and terms["input"] == admission["pins"]["request"]
            and terms["evaluation_protocol"] == admission["source_listing_sha256"],
            "funded model, evaluation, source or request identity differs")
    for key in ("task", "claim", "operation"):
        require(owned.hex_pin(reservation.get(key)), "funded reservation identity differs")
    namespace = payment.NAMESPACES[admission["schema"]]
    require(reservation["claim"] == economics._native_hash(namespace + b"-claim", bytes.fromhex(reservation["task"]))
            and reservation["operation"] == economics._native_hash(namespace + b"-operation",
                bytes.fromhex(reservation["task"]), bytes.fromhex(request)),
            "funded claim or operation differs")
    require(terms["output_spec"] == economics._native_hash(namespace + b"-output-spec",
                admission["output_schema"].encode()), "funded output specification differs")
    require(owned.integer(reservation.get("reserved_units"), 1, 2**64 - 1)
            and reservation["reserved_units"] == terms["budget"], "original funded amount differs")
    encoded = b"".join(bytes.fromhex(terms[key]) for key in economics.TERM_DIGESTS)
    encoded += b"".join(terms[key].to_bytes(8, "little") for key in economics.TERM_NUMBERS)
    wire = reservation["signed_reservation"]
    require(type(wire) is str and len(wire) >= 190, "funded reservation wire missing")
    try:
        head = bytes.fromhex(wire)
    except ValueError as error:
        raise ValueError("funded reservation wire differs") from error
    payment.signed_development_envelope(wire, tag=2, network=head[4:36].hex(), sender=head[36:68].hex(),
        payload=b"TSC1" + bytes.fromhex(reservation["task"]) + encoded, height=0)
    # Height zero above checks framing only. Current membership/expiry, the
    # parameter context and signature are exclusively the native owner's job.
    return dict(admission_sha256=request, reservation_sha256=sha(reservation_raw),
                native_terms_sha256=digest(reservation["terms"]), task=reservation["task"],
                claim=reservation["claim"], operation=reservation["operation"],
                candidate_sha256=terms["model"], paired_request_sha256=terms["input"],
                source_listing_sha256=terms["evaluation_protocol"],
                freeze_file_sha256=admission["freeze_file_sha256"],
                request_file_sha256=admission["request_file_sha256"],
                cpu_limit_ns=admission["cpu_limit_ns"], evaluated_examples=admission["evaluated_examples"],
                reserved_units=reservation["reserved_units"])


def measurement_profile(policy, binding):
    legacy = policy["schema"] == LEGACY_POLICY
    profile = dict(schema=owned.PROFILE if legacy else owned.RAW_PROFILE, scope=owned.SCOPE,
        request_sha256=binding["admission_sha256"],
        wall_limit_ns=policy["wall_limit_ns"], cleanup_grace_ms=policy["cleanup_grace_ms"],
        max_processes=policy["max_processes"], max_log_bytes=policy["max_log_bytes"],
        command_sha256=digest(policy["command"]), cwd=policy["cwd"], environment={},
        executable_sha256=policy["executable_sha256"],
        supervisor_executable_sha256=policy["supervisor_executable_sha256"],
        collector_source_sha256=policy["source_sha256"]["w1_owned_process_collector_v1.py"],
        measurement_source_sha256=policy["source_sha256"]["dev_owned_evaluation.py"],
        supervisor_environment=dict(owned.SUPERVISOR_ENV), supervisor_isolation_flags=list(owned.SUPERVISOR_FLAGS))
    if not legacy:
        profile.update(caller_wait4_abi=policy["caller_wait4_abi"],
                       caller_wait4_source_sha256=policy["source_sha256"][owned.RAW_WAIT4])
    return profile


def measure_funded(job, materials, request_path, admission):
    """Actual funded execute uses this once, with no legacy meter fallback."""
    job = Path(job)
    policy = validate_policy(job, admission, live=True)
    require(str(Path(materials).resolve(strict=True)) == policy["materials"]
            and str(Path(request_path).resolve(strict=True)) == policy["request_path"],
            "funded live input paths differ")
    binding = contract_binding(job, admission)
    profile = measurement_profile(policy, binding)
    profile_pin = digest(profile)
    intent = dict(schema=INTENT, contract=binding, policy_sha256=admission["owned_execution_policy_sha256"],
                  measurement_profile=profile, measurement_profile_sha256=profile_pin, **FALSE_FLAGS)
    # This exclusive file, before any launch, owns both the invocation and its
    # terminal record. A colliding caller cannot record or signal this job.
    intent_pin = write_new(job / INTENT_FILE, intent)
    measured, error = None, None
    try:
        measured = owned.measure_owned(job / DIRECTORY, policy["command"], job, profile, profile_pin)
    except BaseException as failure:
        error = failure
    result_path = job / DIRECTORY / "MEASUREMENT_RESULT.json"
    result_pin = sha(read_bytes(result_path)) if result_path.is_file() else None
    stable = False
    try:
        stable = (contract_binding(job, admission) == binding
                  and validate_policy(job, admission, live=True) == policy
                  and sha(read_bytes(job / INTENT_FILE)) == intent_pin)
    except (OSError, ValueError, TypeError, KeyError):
        pass
    cpu = measured.get("cpu_ns") if measured is not None else None
    wall = measured.get("wall_ns") if measured is not None else None
    complete = (measured is not None and measured["command_success"]
                and measured["collector_wait_domain_reaped"] and measured["caller_handoff_within_wall_cap"])
    within_cpu = owned.integer(cpu, 1, admission["cpu_limit_ns"])
    state = ("COMPLETED" if complete and within_cpu and stable and error is None else
             "CPU_BUDGET_EXCEEDED" if complete and not within_cpu and stable and error is None else
             "FAILED" if measured is not None and measured["status"] == "FAILED" and stable and error is None else "UNKNOWN")
    attempt = dict(schema=ATTEMPT, intent_sha256=intent_pin, contract=binding,
        measurement_profile_sha256=profile_pin, measurement_result_sha256=result_pin,
        status=state, error_type=None if error is None else type(error).__name__,
        cpu_ns=cpu, wall_ns=wall, cpu_scope=owned.CPU_SCOPE, live_handoff_observed=bool(complete),
        collector_wait_domain_reaped=bool(measured is not None and measured["collector_wait_domain_reaped"]),
        original_cpu_cap_satisfied=bool(within_cpu), input_and_source_stable=stable, **FALSE_FLAGS)
    write_new(job / ATTEMPT_FILE, attempt)
    if error is not None:
        raise error
    require(state == "COMPLETED", "funded owned execution refused: " + state)
    return cpu, wall


def cost_fields(job):
    return dict(evaluation_attempt_sha256=sha(read_bytes(Path(job) / ATTEMPT_FILE)),
                cpu_scope=owned.CPU_SCOPE, cost_completeness_verified=False)


def verify_cost(job, cost, admission):
    """Recompute retained bindings; live execution/payment authority stays false."""
    job = Path(job)
    policy = validate_policy(job, admission)
    binding = contract_binding(job, admission)
    profile = measurement_profile(policy, binding)
    raw = read_bytes(job / ATTEMPT_FILE)
    intent_raw = read_bytes(job / INTENT_FILE)
    attempt, intent = owned.decode(raw), owned.decode(intent_raw)
    legacy = policy["schema"] == LEGACY_POLICY
    expected_intent = dict(schema=LEGACY_INTENT if legacy else INTENT, contract=binding,
        policy_sha256=admission["owned_execution_policy_sha256"],
        measurement_profile=profile, measurement_profile_sha256=digest(profile), **FALSE_FLAGS)
    require(intent == expected_intent and sha(raw) == cost.get("evaluation_attempt_sha256"),
            "funded owned attempt or intent pin differs")
    keys = set(("schema intent_sha256 contract measurement_profile_sha256 measurement_result_sha256 "
        "status error_type cpu_ns wall_ns cpu_scope live_handoff_observed collector_wait_domain_reaped "
        "original_cpu_cap_satisfied input_and_source_stable").split()) | set(FALSE_FLAGS)
    require(type(attempt) is dict and set(attempt) == keys
            and attempt["schema"] == (LEGACY_ATTEMPT if legacy else ATTEMPT)
            and attempt["intent_sha256"] == sha(intent_raw) and attempt["contract"] == binding
            and attempt["measurement_profile_sha256"] == digest(profile), "funded owned binding differs")
    for key in FALSE_FLAGS:
        require(attempt[key] is False, "funded retained accounting cannot acquire authority")
    require(attempt["status"] == "COMPLETED" and attempt["error_type"] is None
            and all(attempt[key] is True for key in ("live_handoff_observed", "collector_wait_domain_reaped",
                "original_cpu_cap_satisfied", "input_and_source_stable")), "funded owned terminal state differs")
    result_raw = read_bytes(job / DIRECTORY / "MEASUREMENT_RESULT.json")
    result = owned.decode(result_raw)
    require(attempt["measurement_result_sha256"] == sha(result_raw), "funded measurement result pin differs")
    archived = owned.verify_owned_readback(job / DIRECTORY, digest(profile))
    operator_intent = read_json(job / DIRECTORY / "OPERATOR_INTENT.json")
    require(operator_intent["profile"] == profile
            and operator_intent["command"] == policy["command"]
            and archived["status"] == "COMPLETED" and archived["collector_wait_domain_reaped"],
            "funded collector or original profile differs")
    require(not (job / DIRECTORY / "LATE_HANDOFF.json").exists(), "late funded handoff")
    for key in ("cpu_ns", "wall_ns"):
        require(type(attempt[key]) is int and attempt[key] > 0
                and type(cost.get(key)) is int and cost[key] == attempt[key] == archived[key] == result[key],
                "funded owned cost counters differ")
    require(attempt["cpu_ns"] <= admission["cpu_limit_ns"]
            and attempt["wall_ns"] < policy["wall_limit_ns"]
            and cost.get("cpu_scope") == attempt["cpu_scope"] == owned.CPU_SCOPE
            and cost.get("cost_completeness_verified") is False, "funded owned cost scope or cap differs")
    return dict(scope="surviving_collector_owned_and_adopted_wait_domain",
                admission_and_reservation_identity_bound=True, attempt_receipt_bound=True,
                owned_wait_domain_reaped=True, concurrent_child_cpu_isolation_declared=True,
                 caller_wait4_integer_math_verified=not legacy, raw_cpu_provenance_authenticated=False,
                payload_site_startup_authenticated=False, dependency_runtime_closure_verified=False,
                payload_startup_scope="installed venv/system site initialization remains outside the byte binding",
                **FALSE_FLAGS)
