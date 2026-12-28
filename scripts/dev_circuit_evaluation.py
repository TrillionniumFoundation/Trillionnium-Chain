"""Explicit local development-only paired Circuit evaluation: no production authority."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import secrets
import shutil
import stat
import subprocess
import sys
import time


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


def check_inputs(materials, pins, *, request_path=None, frozen_path=None):
    frozen = read(frozen_path or materials / "FROZEN.json")
    request = read(request_path or materials / "paired.json")
    require(frozen["schema"] == "hepta.paired-cold.freeze.v1" and
            request["schema"] == "hepta.paired-cold.request.v1", "incorrect evaluation schema")
    for key in ("candidate", "parent", "retention", "timeout_seconds"):
        # Canonical JSON preserves semantic types and signed zero while sorting object keys.
        require(canonical(frozen[key]) == canonical(request[key]), "frozen evaluation fields changed")
    actual = dict(freeze=digest(frozen), request=digest(request), candidate=digest(request["candidate"]))
    require(actual == pins, "evaluation admission pins differ")
    require(all(request[arm]["schema"] == "hepta.frozen-circuit-bundle.v1"
                for arm in ("parent", "candidate")) and
            isinstance(request["future"], list) and request["future"] and
            isinstance(request["retention"], list) and request["retention"],
            "non-Circuit or empty evaluation")
    return request


def prepare(job, materials, source, pins):
    request = check_inputs(materials, pins)
    with (job / "FROZEN.json").open("xb") as handle:
        handle.write((materials / "FROZEN.json").read_bytes())
    # A private copy fixes the Python source used by both workers, even if the source checkout changes.
    original = source / "scripts" / "cell_experiments"
    entries = source_files(original)
    snapshot = job / "runtime" / "cell_experiments"
    for entry in entries:
        target = snapshot / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original / entry["path"], target)
    require(entries == source_files(snapshot), "source snapshot changed while copying")
    source_hash = record(job / "SOURCE.json", entries)
    terms = dict(schema="trnm-isolated-circuit-evaluation-request-v1", job_id=secrets.token_hex(16),
                 pins=pins, parent=digest(request["parent"]), source_listing_sha256=source_hash,
                 freeze_file_sha256=sha((materials / "FROZEN.json").read_bytes()),
                 request_file_sha256=sha((materials / "paired.json").read_bytes()),
                 runtime=dict(python=sys.version.split()[0],
                              packages={n: importlib.metadata.version(n) for n in ("torch", "transformers", "peft")}),
                 cpu_limit_ns=1_000_000_000_000, evaluated_examples=2 * (len(request["future"]) + len(request["retention"])),
                 output_schema="trnm-isolated-circuit-evaluation-delivery-v1")
    record(job / "ADMISSION.json", terms)


def execute(job, materials):
    terms = read(job / "ADMISSION.json")
    require(terms.get("schema") == "trnm-isolated-circuit-evaluation-request-v1"
            and terms.get("output_schema") == "trnm-isolated-circuit-evaluation-delivery-v1",
            "legacy Circuit execute requires v1 admission; use the explicit owned epoch")
    reservation = read(job / "RESERVATION.json")
    require(reservation["request"] == sha((job / "ADMISSION.json").read_bytes()), "reservation request mismatch")
    request = check_inputs(materials, terms["pins"])
    snapshot = job / "runtime" / "cell_experiments"
    before = source_files(snapshot)
    require(sha((job / "SOURCE.json").read_bytes()) == terms["source_listing_sha256"]
            and before == read(job / "SOURCE.json"), "evaluator snapshot mismatch")
    output = job / "evaluation"
    require(not output.exists(), "evaluation output exists")
    env = dict(os.environ, PYTHONPATH=str(snapshot.parent), PYTHONDONTWRITEBYTECODE="1",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    command = ["unshare", "-Urn", "--", sys.executable, "-B", "-m", "cell_experiments.paired_cold",
               str(materials / "paired.json"), terms["pins"]["request"], str(materials), str(output)]
    cpu0, start = resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic_ns()
    with (job / "evaluation.stdout").open("xb") as stdout, (job / "evaluation.stderr").open("xb") as stderr:
        subprocess.run(command, check=True, cwd=job, env=env, stdout=stdout, stderr=stderr)
    wall_ns = time.monotonic_ns() - start
    cpu1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_ns = round(((cpu1.ru_utime - cpu0.ru_utime) + (cpu1.ru_stime - cpu0.ru_stime)) * 1_000_000_000)
    require(0 < cpu_ns <= terms["cpu_limit_ns"] and source_files(snapshot) == before, "CPU cap or evaluator changed")
    require(check_inputs(materials, terms["pins"]) == request, "input changed after execution")
    result = read(output / "RESULT.json")
    require(result["schema"] == "hepta.paired-cold.result.v1" and result["circuit_loaded"] is True
            and result["external_teacher_calls_by_runner"] == 0 and result["request_sha256"] == terms["pins"]["request"],
            "wrong cold result")
    receipts = result["cold_receipts"]
    require([r["arm"] for r in receipts] == ["parent", "candidate"]
            and all(type(r["pid"]) is int and r["pid"] > 0 for r in receipts)
            and receipts[0]["pid"] != receipts[1]["pid"]
            and [r["model_digest"] for r in receipts] == [terms["parent"], terms["pins"]["candidate"]]
            and all(r["request_sha256"] == terms["pins"]["request"] and
                    type(r["row_hashes"]) is list for r in receipts),
            "wrong reloaded model or request")
    evaluated = sum(len(r["row_hashes"]) for r in receipts)
    require(evaluated == terms["evaluated_examples"], "incomplete paired rows")
    cost = dict(schema="trnm-isolated-circuit-evaluation-cost-v1", evaluated_examples=evaluated,
                cpu_ns=cpu_ns, cpu_scope="getrusage waited child process group and reaped descendants",
                wall_ns=wall_ns, circuit_work=result["measured_circuit_work"])
    cost_hash = record(job / "COST.json", cost)
    files = {p.relative_to(output).as_posix(): sha(p.read_bytes()) for p in sorted(output.rglob("*")) if p.is_file()}
    record(job / "DELIVERY.json", dict(schema=terms["output_schema"], request=reservation["request"],
        task=reservation["task"], reservation_sha256=sha((job / "RESERVATION.json").read_bytes()),
        model=terms["pins"]["candidate"], paired_request=terms["pins"]["request"], result_sha256=files["RESULT.json"],
        cost_sha256=cost_hash, raw_evaluation_files=files))


def verify(job):
    """Check caller-provided local development byte commitments; no native payment authority."""
    import cell_learning_business_economics as economics

    a, r, c, d, n = (read(job / (name + ".json")) for name in
                      ("ADMISSION", "RESERVATION", "COST", "DELIVERY", "CURRENT"))
    request = sha((job / "ADMISSION.json").read_bytes())
    output = sha((job / "DELIVERY.json").read_bytes())
    evidence = sha((job / "evaluation/RESULT.json").read_bytes())
    charge = sha((job / "COST.json").read_bytes())
    require(a["schema"] == "trnm-isolated-circuit-evaluation-request-v1" and
            d["schema"] == a["output_schema"] == "trnm-isolated-circuit-evaluation-delivery-v1" and
            n["schema"] == "pon-native-task-operation-current-v3", "wrong capture schema")
    require(sha((job / "SOURCE.json").read_bytes()) == a["source_listing_sha256"], "source pin mismatch")
    require(sha((job / "FROZEN.json").read_bytes()) == a["freeze_file_sha256"] and
            digest(read(job / "FROZEN.json")) == a["pins"]["freeze"], "freeze pin mismatch")
    # Separate self-consistent hashes do not establish the frozen relation.
    submitted = check_inputs(job, a["pins"], request_path=job / "evaluation/REQUEST.json",
                             frozen_path=job / "FROZEN.json")
    require(digest(submitted) == a["pins"]["request"] and digest(submitted["candidate"]) == a["pins"]["candidate"]
            and digest(submitted["parent"]) == a["parent"], "paired input mismatch")
    require(r["terms"] == n["original_full_contract"]["terms"] and
            r["request"] == request == d["request"] == bytes(r["terms"]["request"]).hex() and
            bytes(r["terms"]["model"]).hex() == a["pins"]["candidate"] == d["model"] and
            bytes(r["terms"]["input"]).hex() == a["pins"]["request"] == d["paired_request"], "funded terms mismatch")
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
    return verification_projection(task=n["task"], output=output, result=evidence,
                                   measurement_receipt=charge, payment_operation=payment["operation"],
                                   development_units=payment["beneficiary_credit"],
                                   checked_evaluation_files=len(files))


def verification_projection(**receipt):
    """Keep external values in their public protocol domain, never arbitrary text."""
    require(set(receipt) == {"task", "output", "result", "measurement_receipt", "payment_operation",
                             "development_units", "checked_evaluation_files"}, "invalid verification receipt")
    for field in ("task", "output", "result", "measurement_receipt", "payment_operation"):
        value = receipt[field]
        require(isinstance(value, str) and len(value) == 64 and
                all(character in "0123456789abcdef" for character in value),
                "invalid verification receipt digest")
    for field in ("development_units", "checked_evaluation_files"):
        value = receipt[field]
        require(type(value) is int and 0 <= value < (1 << 64), "invalid verification receipt count")
    return receipt


def verify_cli(job, private_receipt=None):
    """Do not log local capture commitments or payment metadata to ambient stdout."""
    receipt = verify(job)
    if private_receipt is not None:
        # Explicit output only: do not follow or overwrite an existing file.
        fd = os.open(private_receipt, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(canonical(receipt) + b"\n")
    print('{"status":"CONSISTENT_DEVELOPMENT_CAPTURE"}')


# Explicit new epoch: v1 prepare/execute/verify remain available.
# The verify CLI no longer prints full receipts; choose an explicit private file.
OWNED_CIRCUIT_ADMISSION = "trnm-isolated-circuit-evaluation-request-v3"
OWNED_CIRCUIT_DELIVERY = "trnm-isolated-circuit-evaluation-delivery-v3"
OWNED_CIRCUIT_COST = "trnm-isolated-circuit-evaluation-cost-v5"


def check_owned_circuit_inputs(job, pins, *, request_path, frozen_path):
    """Exact retained paired input relation, not a source or purpose attestation."""
    frozen = read(frozen_path)
    request = read(request_path)
    require(frozen["schema"] == "hepta.paired-cold.freeze.v1" and
            request["schema"] == "hepta.paired-cold.request.v1", "incorrect evaluation schema")
    for key in ("candidate", "parent", "retention", "timeout_seconds"):
        # Canonical JSON preserves semantic types and signed zero while sorting object keys.
        require(canonical(frozen[key]) == canonical(request[key]), "frozen evaluation fields changed")
    require(dict(freeze=digest(frozen), request=digest(request),
                 candidate=digest(request["candidate"])) == pins, "evaluation admission pins differ")
    require(all(request[arm]["schema"] == "hepta.frozen-circuit-bundle.v1"
                for arm in ("parent", "candidate")) and
            isinstance(request["future"], list) and request["future"] and
            isinstance(request["retention"], list) and request["retention"],
            "unsupported model or empty evaluation")
    require(type(request["timeout_seconds"]) in (int, float) and
            0 < request["timeout_seconds"] <= 86400, "finite original arm timeout required")
    return request


def prepare_owned_circuit_v3(job, materials, source, pins):
    """Explicit fresh Circuit-only policy epoch; no dispatch or reservation."""
    import dev_funded_owned_evaluation as funded
    job, materials, source = (Path(path).resolve(strict=True) for path in (job, materials, source))
    require(job.is_dir() and job.stat().st_mode & 0o077 == 0 and not any(job.iterdir()),
            "new private owned Circuit job required")
    request_path, frozen_path = materials / "paired.json", materials / "FROZEN.json"
    request = check_owned_circuit_inputs(job, pins, request_path=request_path, frozen_path=frozen_path)
    # Preserve the original request/freeze bytes, not a reserialized substitute.
    for name, path in (("PAIRED_INPUT.json", request_path), ("FROZEN.json", frozen_path)):
        with (job / name).open("xb") as handle:
            handle.write(funded.read_bytes(path))
    request_path = job / "PAIRED_INPUT.json"
    require(check_owned_circuit_inputs(job, pins, request_path=request_path,
                                       frozen_path=job / "FROZEN.json") == request,
            "retained input changed during staging")
    original = source / "scripts" / "cell_experiments"
    entries = source_files(original)
    snapshot = job / "runtime" / "cell_experiments"
    for entry in entries:
        target = snapshot / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(funded.read_bytes(original / entry["path"], 4 * 1024 * 1024))
    require(entries == source_files(snapshot), "source snapshot changed while copying")
    source_hash = record(job / "SOURCE.json", entries)
    terms = dict(schema="trnm-isolated-circuit-evaluation-request-v1", job_id=secrets.token_hex(16),
                 pins=pins, parent=digest(request["parent"]), source_listing_sha256=source_hash,
                 freeze_file_sha256=sha((job / "FROZEN.json").read_bytes()),
                 request_file_sha256=sha(request_path.read_bytes()),
                 runtime=dict(python=sys.version.split()[0],
                              packages={n: importlib.metadata.version(n)
                                        for n in ("torch", "transformers", "peft")}),
                 cpu_limit_ns=1_000_000_000_000,
                 evaluated_examples=2 * (len(request["future"]) + len(request["retention"])),
                 output_schema="trnm-isolated-circuit-evaluation-delivery-v1")
    terms = funded.freeze_admission(job, materials, request_path, terms, request["timeout_seconds"])
    require(terms["schema"] == OWNED_CIRCUIT_ADMISSION and
            terms["output_schema"] == OWNED_CIRCUIT_DELIVERY, "wrong fresh owned Circuit epoch")
    record(job / "ADMISSION.json", terms)


def owned_circuit_result(terms, result):
    require(result["schema"] == "hepta.paired-cold.result.v1" and result["circuit_loaded"] is True
            and type(result["external_teacher_calls_by_runner"]) is int
            and result["external_teacher_calls_by_runner"] == 0
            and result["request_sha256"] == terms["pins"]["request"], "wrong cold result")
    receipts = result["cold_receipts"]
    require([r["arm"] for r in receipts] == ["parent", "candidate"]
            and all(type(r["pid"]) is int and r["pid"] > 0 for r in receipts)
            and receipts[0]["pid"] != receipts[1]["pid"]
            and [r["model_digest"] for r in receipts] == [terms["parent"], terms["pins"]["candidate"]]
            and all(r["request_sha256"] == terms["pins"]["request"] and
                    type(r["row_hashes"]) is list for r in receipts),
            "wrong reloaded model or request")
    evaluated = sum(len(r["row_hashes"]) for r in receipts)
    require(evaluated == terms["evaluated_examples"], "incomplete paired rows")
    return evaluated


def owned_evaluation_files(output):
    """Bound the original output inventory; empty logs remain valid."""
    require(output.is_dir() and not output.is_symlink(), "invalid owned output root")
    files, directories, total = {}, {}, 0
    identity = lambda m: (m.st_dev, m.st_ino, m.st_mode, m.st_nlink, m.st_size,
                          m.st_mtime_ns, m.st_ctime_ns)
    directories[output] = identity(output.lstat())
    for path in sorted(output.rglob("*")):
        before = path.lstat()
        require(not stat.S_ISLNK(before.st_mode), "symlinked owned output")
        if stat.S_ISDIR(before.st_mode):
            directories[path] = identity(before)
            continue
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= 16 * 1024 * 1024
                and total + before.st_size <= 128 * 1024 * 1024
                and len(files) < 4096, "bounded regular owned output required")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as stream:
            require(identity(os.fstat(stream.fileno())) == identity(before), "owned output changed before read")
            raw = stream.read(before.st_size + 1)
            require(len(raw) == before.st_size and
                    identity(os.fstat(stream.fileno())) == identity(before), "owned output changed during read")
        require(identity(path.lstat()) == identity(before), "owned output path changed")
        files[path.relative_to(output).as_posix()] = sha(raw)
        total += len(raw)
    require(all(identity(path.lstat()) == expected for path, expected in directories.items()),
            "owned output directory changed")
    return files


def execute_owned_circuit_v3(job, materials):
    """Explicit new owned Circuit epoch, no fallback and no payment authorization."""
    import dev_funded_owned_evaluation as funded
    job, materials = (Path(path).resolve(strict=True) for path in (job, materials))
    terms = read(job / "ADMISSION.json")
    require(terms["schema"] == OWNED_CIRCUIT_ADMISSION and
            terms["output_schema"] == OWNED_CIRCUIT_DELIVERY,
            "fresh owned Circuit v3 admission required")
    funded.validate_policy(job, terms, live=True)
    reservation = read(job / "RESERVATION.json")
    funded.contract_binding(job, terms)
    request_path = job / "PAIRED_INPUT.json"
    request = check_owned_circuit_inputs(job, terms["pins"], request_path=request_path,
                                        frozen_path=job / "FROZEN.json")
    snapshot = job / "runtime" / "cell_experiments"
    before = source_files(snapshot)
    listing = read(job / "SOURCE.json")
    require(sha((job / "SOURCE.json").read_bytes()) == terms["source_listing_sha256"]
            and before == listing, "evaluator snapshot mismatch")
    output = job / "evaluation"
    require(not output.exists(), "evaluation output exists")
    cpu_ns, wall_ns = funded.measure_funded(job, materials, request_path, terms)
    require(0 < cpu_ns <= terms["cpu_limit_ns"] and source_files(snapshot) == before,
            "CPU cap or evaluator changed")
    require(check_owned_circuit_inputs(job, terms["pins"], request_path=request_path,
                                       frozen_path=job / "FROZEN.json") == request,
            "input changed after execution")
    result = read(output / "RESULT.json")
    evaluated = owned_circuit_result(terms, result)
    cost = dict(schema=OWNED_CIRCUIT_COST, evaluated_examples=evaluated,
                cpu_ns=cpu_ns, wall_ns=wall_ns, circuit_work=result["measured_circuit_work"],
                **funded.cost_fields(job))
    cost_hash = record(job / "COST.json", cost)
    files = owned_evaluation_files(output)
    record(job / "DELIVERY.json", dict(schema=terms["output_schema"], request=reservation["request"],
        task=reservation["task"], reservation_sha256=sha((job / "RESERVATION.json").read_bytes()),
        model=terms["pins"]["candidate"], paired_request=terms["pins"]["request"],
        result_sha256=files["RESULT.json"], cost_sha256=cost_hash, raw_evaluation_files=files))


def verify_owned_circuit_v3(job):
    """Recheck the fresh owned process and byte relationships, not native payment."""
    import dev_funded_owned_evaluation as funded
    job = Path(job).resolve(strict=True)
    terms, reservation, cost, delivery = (read(job / (name + ".json"))
        for name in ("ADMISSION", "RESERVATION", "COST", "DELIVERY"))
    require(terms["schema"] == OWNED_CIRCUIT_ADMISSION and
            delivery["schema"] == terms["output_schema"] == OWNED_CIRCUIT_DELIVERY and
            cost["schema"] == OWNED_CIRCUIT_COST, "wrong fresh owned Circuit epoch")
    require(set(cost) == {"schema", "evaluated_examples", "cpu_ns", "wall_ns", "circuit_work",
                         "evaluation_attempt_sha256", "cpu_scope", "cost_completeness_verified"}
            and set(delivery) == {"schema", "request", "task", "reservation_sha256", "model",
                                 "paired_request", "result_sha256", "cost_sha256", "raw_evaluation_files"},
            "unexpected owned cost or delivery fields")
    scope = funded.verify_cost(job, cost, terms)
    require(source_files(job / "runtime" / "cell_experiments") == read(job / "SOURCE.json"),
            "retained evaluator source differs")
    output = job / "evaluation"
    result = read(output / "RESULT.json")
    retained = check_owned_circuit_inputs(job, terms["pins"],
        request_path=job / "PAIRED_INPUT.json", frozen_path=job / "FROZEN.json")
    require(canonical(read(output / "REQUEST.json")) == canonical(retained), "evaluation request differs")
    require(cost["evaluated_examples"] == owned_circuit_result(terms, result) and
            cost["circuit_work"] == result["measured_circuit_work"], "evaluation cost or work differs")
    files = owned_evaluation_files(output)
    require(files == delivery["raw_evaluation_files"] and
            files["RESULT.json"] == delivery["result_sha256"] and
            sha((job / "COST.json").read_bytes()) == delivery["cost_sha256"] and
            sha((job / "RESERVATION.json").read_bytes()) == delivery["reservation_sha256"] and
            delivery["task"] == reservation["task"] and
            delivery["request"] == reservation["request"] == sha((job / "ADMISSION.json").read_bytes()) and
            delivery["model"] == terms["pins"]["candidate"] and
            delivery["paired_request"] == terms["pins"]["request"], "owned delivery bytes differ")
    return dict(schema="trnm-owned-circuit-v3-fresh-readback-v1",
                status="CONSISTENT_OWNED_DEVELOPMENT_STATEMENTS",
                checked_evaluation_files=len(files), evaluated_examples=cost["evaluated_examples"],
                cost_scope=scope, native_payment_verified=False, settlement_authorized=False,
                production_activation=False)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "verify-owned-v3":
        print(json.dumps(verify_owned_circuit_v3(Path(sys.argv[2])), sort_keys=True))
        sys.exit(0)
    if len(sys.argv) >= 2 and sys.argv[1] == "verify":
        if len(sys.argv) not in (3, 5) or (len(sys.argv) == 5 and sys.argv[3] != "--private-receipt"):
            raise ValueError("expected verify JOB [--private-receipt NEW_FILE]")
        verify_cli(Path(sys.argv[2]).resolve(strict=True),
                   Path(sys.argv[4]) if len(sys.argv) == 5 else None)
        sys.exit(0)
    mode, job_path, material_path, *extra = sys.argv[1:]
    job, materials = Path(job_path).resolve(strict=True), Path(material_path).resolve(strict=True)
    if mode == "prepare-owned-v3":
        source, freeze, request, candidate = extra
        prepare_owned_circuit_v3(job, materials, Path(source).resolve(strict=True),
                                 dict(freeze=freeze, request=request, candidate=candidate))
    elif mode == "execute-owned-v3" and not extra:
        execute_owned_circuit_v3(job, materials)
    elif mode == "prepare":
        source, freeze, request, candidate = extra
        prepare(job, materials, Path(source).resolve(strict=True), dict(freeze=freeze, request=request, candidate=candidate))
    elif mode == "execute" and not extra:
        execute(job, materials)
    else:
        raise ValueError("expected prepare or execute")
