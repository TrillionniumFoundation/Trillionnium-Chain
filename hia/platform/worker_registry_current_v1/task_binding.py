"""Exact current Task receipts, with the unchanged bounded guard executed separately."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from hia.platform.worker_task_lock_aarch64_v1 import wide_path_binding as original
from . import derive, source_history as registry

ROOT = Path(__file__).resolve().parents[3]
SELF = registry.HERE + "task_binding.py"
ORIGINAL = "hia/platform/worker_task_lock_aarch64_v1/wide_path_binding.py"
FIXTURE = registry.HERE + "task-receipt-fixture-v1.json"
COMPONENT = "hia/components.json"
CURRENT_REFERENCE_BODY_SHA256 = "4ab531af69b8fa61012b1423698ab654f9260fb9c414c30ce35638c8f4986129"
CURRENT_RECEIPT_BODY_SHA256 = "ced765574d460be178844ab702209aa9573d8c5a10131200e0219ed823d567a7"
LOADED = Path(__file__).read_bytes()
entry = original.entry
need, identity, read, encoded = registry.need, registry.identity, registry.read, registry.encoded


def source_names():
    names, _imported = registry.python_inputs(ROOT, set(original.source_names()) | {SELF, ORIGINAL})
    return tuple(sorted(names))


def project_receipts(receipt_raw, reference_receipt_raw, *, reverse, value):
    """Transform one registry leaf and the dependent complete bounded-receipt identity."""
    need(type(reverse) is bool, "exact Task receipt transition direction required")
    receipt = original.document(receipt_raw)
    reference = original.document(reference_receipt_raw)
    row = value["files"][COMPONENT]
    before = row["current" if reverse else "prior"]["sha256"]
    after = row["prior" if reverse else "current"]["sha256"]
    source_inputs = [
        {"path": "src/worker_agent/task_lock_path.hepta", "sha256": original.SOURCE_IDENTITY["sha256"]},
        {"path": "components.json", "sha256": before},
    ]
    need(receipt["chain_migration"]["inputs"] == reference["chain_migration"]["inputs"] == source_inputs,
         "exact Task business source and sole current registry receipt leaf required")
    need(receipt["bounded_reference"]["receipt"] == identity(reference_receipt_raw),
         "complete actual bounded receipt identity must precede Task projection")
    projected_receipt = copy.deepcopy(receipt)
    projected_reference = copy.deepcopy(reference)
    for document in (projected_receipt, projected_reference):
        document["chain_migration"]["inputs"][1]["sha256"] = after
    projected_reference_raw = encoded(projected_reference)
    projected_receipt["bounded_reference"]["receipt"] = identity(projected_reference_raw)
    return encoded(projected_receipt), projected_reference_raw


def _original_guard(captured, projected_receipt_raw, projected_reference_raw,
                    raw, core_raw, reference_raw, value):
    """Run original verify in an owned prior-registry proof view; never compile there."""
    prior_component = registry.strict.project(captured[COMPONENT][0],
                                              value["files"][COMPONENT], reverse=True)
    with tempfile.TemporaryDirectory(prefix="worker-task-current-receipt-proof-") as temporary:
        view = Path(temporary).resolve()
        expected = {}
        for name, (data, pin) in captured.items():
            selected = prior_component if name == COMPONENT else data
            registry.put(view / name, selected, pin["mode"])
            expected[name] = (selected, {**pin, **identity(selected)})
        inputs = {
            "program.o": raw, "receipt.json": projected_receipt_raw,
            "core.json": core_raw, "bounded-program.o": reference_raw,
            "bounded-receipt.json": projected_reference_raw,
        }
        for name, data in inputs.items():
            registry.put(view / "guard-inputs" / name, data, 0o600)
        program = (
            "import hashlib,json\nfrom pathlib import Path\n"
            "from hia.platform.worker_task_lock_aarch64_v1 import wide_path_binding as guard\n"
            "root=Path.cwd()\n"
            "assert guard.ROOT==root\n"
            "assert Path(guard.__file__).resolve()==root/"
            + repr(ORIGINAL) + "\n"
            "def data(name):return (root/'guard-inputs'/name).read_bytes()\n"
            "result=guard.verify(data('program.o'),data('receipt.json'),data('core.json'),"
            "data('bounded-program.o'),data('bounded-receipt.json'))\n"
            "code=Path(guard.__file__).read_bytes()\n"
            "print(json.dumps({'guard':{'bytes':len(code),'sha256':hashlib.sha256(code).hexdigest()},"
            "'result':result},sort_keys=True))\n"
        )
        environment = dict(os.environ, PYTHONPATH=str(view), PYTHONDONTWRITEBYTECODE="1",
                           GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                           GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
        completed = subprocess.run([sys.executable, "-B", "-c", program], cwd=view,
                                   env=environment, capture_output=True, timeout=180)
        need(completed.returncode == 0,
             "unchanged original Task receipt guard refused finite proof:\n"
             + completed.stdout.decode(errors="replace") + completed.stderr.decode(errors="replace"))
        observed = registry.strict.exact_json(completed.stdout)
        need(set(observed) == {"guard", "result"}
             and observed["guard"] == value["original_readers"][ORIGINAL],
             "actual original Task verifier identity differs")
        need(all(read(view / name) == item for name, item in expected.items())
             and all(read(view / "guard-inputs" / name)[0] == data for name, data in inputs.items()),
             "owned original Task proof source or input interval changed")
    return observed["result"], {
        "returncode": completed.returncode, "timeout_seconds": 180,
        "guard": {"path": ORIGINAL, **observed["guard"]},
        "stdout": identity(completed.stdout), "stderr": identity(completed.stderr),
        "stdout_utf8": completed.stdout.decode(), "stderr_utf8": completed.stderr.decode(),
        "original_guard_result": observed["result"],
        "only_source_inverse": COMPONENT,
        "native_compiler_or_consumer_executed_in_proof_view": False,
    }


def verify(raw, receipt_raw, core_raw, reference_raw, reference_receipt_raw):
    """Validate complete actual current artifacts and a reversible original-guard proof."""
    need(read(ROOT / SELF)[0] == LOADED, "executing current Task receipt verifier changed")
    value = registry.contract(ROOT)
    derive.verify(ROOT, value)
    names = source_names()
    captured = {name: read(ROOT / name) for name in names}
    before = registry.physical(ROOT, captured)
    current_inputs = original.qualified_sources()
    need(identity(raw) == original.OBJECT and identity(reference_raw) == original.REFERENCE
         and identity(core_raw) == original.CORE,
         "complete actual current Task object, bounded object and Core identities")
    current_receipt = original.document(receipt_raw)
    current_reference = original.document(reference_receipt_raw)
    original.document(core_raw)
    normalized = dict(current_reference)
    normalized["output"] = "<external-output>"
    need(identity(original.canonical(normalized))["sha256"] == CURRENT_REFERENCE_BODY_SHA256,
         "complete fixed current-registry bounded receipt body differs")
    normalized_actual = copy.deepcopy(current_receipt)
    normalized_actual["output"] = "<external-output>"
    normalized_actual["bounded_reference"]["receipt"] = identity(encoded(normalized))
    need(identity(original.canonical(normalized_actual))["sha256"] == CURRENT_RECEIPT_BODY_SHA256,
         "complete fixed current Task receipt body or field type differs")
    projected_receipt_raw, projected_reference_raw = project_receipts(
        receipt_raw, reference_receipt_raw, reverse=True, value=value)
    need(project_receipts(projected_receipt_raw, projected_reference_raw,
                          reverse=False, value=value) == (receipt_raw, reference_receipt_raw),
         "complete current Task receipt round trip differs")
    projected = original.document(projected_reference_raw)
    projected_normalized = dict(projected)
    projected_normalized["output"] = "<external-output>"
    need(identity(original.canonical(projected_normalized))["sha256"]
         == original.REFERENCE_RECEIPT_BODY_SHA256,
         "complete unchanged original bounded receipt body differs after exact inverse")
    binding, actual_guard = _original_guard(
        captured, projected_receipt_raw, projected_reference_raw, raw, core_raw, reference_raw, value)
    need(binding["current_object"] == original.OBJECT
         and binding["bounded_object"] == original.REFERENCE
         and binding["core_file"] == original.CORE
         and binding["current_receipt"] == identity(projected_receipt_raw)
         and binding["bounded_receipt"] == identity(projected_reference_raw),
         "complete original Task binding differs from its actual proof inputs")
    prior_inputs = copy.deepcopy(current_inputs)
    prior_inputs[COMPONENT] = {**prior_inputs[COMPONENT], **value["files"][COMPONENT]["prior"]}
    need(binding["source_inputs"] == prior_inputs
         and binding["preservation"] == current_receipt["entry_preservation"]
         == entry.preserve_core_and_helpers(reference_raw, raw),
         "unchanged complete original Task sources and object preservation")
    current = copy.deepcopy(binding)
    current.update(current_receipt=identity(receipt_raw),
                   bounded_receipt=identity(reference_receipt_raw),
                   source_inputs=current_inputs,
                   receipt_output_path_is_only_location_projection=False)
    current["current_registry_proof"] = {
        "schema": "trnm.worker-task-current-registry-receipt-proof.v1",
        "reader": {"path": SELF, **identity(LOADED)},
        "transition": {"path": registry.CONTRACT, **identity(captured[registry.CONTRACT][0])},
        "registry": {"path": COMPONENT, **value["files"][COMPONENT]["current"]},
        "prior_registry": value["files"][COMPONENT]["prior"],
        "exact_receipt_leaf": "/chain_migration/inputs/1/sha256",
        "dependent_actual_receipt_field": "/bounded_reference/receipt",
        "complete_current_receipt": identity(receipt_raw),
        "complete_current_bounded_receipt": identity(reference_receipt_raw),
        "current_bounded_normalized_body_sha256": CURRENT_REFERENCE_BODY_SHA256,
        "current_actual_normalized_body_sha256": CURRENT_RECEIPT_BODY_SHA256,
        "original_bounded_normalized_body_sha256": original.REFERENCE_RECEIPT_BODY_SHA256,
        "projected_receipt": identity(projected_receipt_raw),
        "projected_bounded_receipt": identity(projected_reference_raw),
        "actual_original_guard": actual_guard,
        "current_source_map": identity(encoded({name: pin for name, (_, pin) in captured.items()})),
        "complete_current_receipts_restored_exactly": True,
        "actual_native_objects_or_receipts_rewritten": False,
        "current_native_registry_restored_to_prior": False,
        "original_guard_is_current_native_execution": False,
    }
    need(original.qualified_sources() == current_inputs
         and registry.physical(ROOT, captured) == before
         and all(read(ROOT / name) == item for name, item in captured.items()),
         "physical current Task source interval changed during original proof")
    return current
