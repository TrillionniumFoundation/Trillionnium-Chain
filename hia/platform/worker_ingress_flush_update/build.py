"""Pinned selfhost emission and complete source intervals for ingress update."""
from __future__ import annotations
from hashlib import sha256
import json
import os
from pathlib import Path
import tarfile
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import build_native, compose_source, pinned_toolchain
from . import original
from .contract import verify_authored

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
FROZEN = {
    "task_lock": "ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068",
    "ack_append": "027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513",
    "log_append": "392935f5118437967494a3b3dab9b9709648ef9842df05dbeb13b6c59790294e",
}
require, identity = original.require, original.identity


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def sources():
    paths = {p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts}
    for owner, digest in FROZEN.items():
        name = "trillionnium/crates/trnm-worker-task-state-boundary/native/" + owner + "_source.json"
        raw = (ROOT / name).read_bytes()
        require(sha256(raw).hexdigest() == digest, "Frozen native owner manifest changed: " + owner)
        manifest = json.loads(raw)
        for source, expected in manifest["sources"].items():
            require(identity((ROOT / source).read_bytes()) == expected,
                    "Frozen native owner source changed: " + source)
        paths.add(name); paths.update(manifest["sources"])
    paths.update(("hia/tests/native_support.py", "hia/tests/test_request_status.py",
                  "hia/tests/test_worker_journal_ingress_encode.py", "hia/tests/original_locked_graph.py",
                  "hia/tests/test_worker_commitment_hash.py",
                  "hia/tools/ml_dsa_original.py", "hia/tools/toolchain.py", "hia/toolchain.lock.json",
                  "hia/components.json", "config/hia-migration-v1.json",
                  "hia/tests/test_worker_ingress_flush_update.py",
                  "trillionnium/crates/trnm-worker-agent/src/flush_submission.rs"))
    for name in ("hia/src/worker_agent/journal_ingress_encode.hepta", "hia/src/types/request_status.hepta"):
        _, inputs = compose_source(ROOT / name)
        paths.update(p.relative_to(ROOT).as_posix() for p, _ in inputs)
    paths.update("trillionnium/crates/trnm-types/src/request_status/" + name
                 for name in ("mod.rs", "models.rs", "parsing.rs", "transitions.rs"))
    return {name: identity((ROOT / name).read_bytes()) for name in sorted(paths)}


def module(directory, stem):
    """Use the original isolated native worker with checked prelinked artifacts."""
    directory = Path(directory)
    receipt = json.loads((directory / (stem + "-receipt.json")).read_bytes())
    core = json.loads((directory / (stem + "-core.json")).read_bytes())
    path = directory / (stem + ".so")
    require(sha256(path.read_bytes()).hexdigest() == receipt["artifact_sha256"], "Native artifact changed")
    require(receipt["compiler_sha256"] == COMPILER_SHA
            and receipt["claims"]["self_hosted"] and not receipt["claims"]["fallback_used"],
            "Native emission provenance differs")
    result = NativeModule.__new__(NativeModule)
    result.library = path; result.artifact_sha256 = receipt["artifact_sha256"]
    result.exports = frozenset(receipt["exports"]); result.byte_exports = ("f0",)
    result.functions = {fn["name"]: fn for fn in core["functions"]}
    return result


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources(); save(out / "source-before.json", before)
    _, preflight = original.command(COMMAND, out / "preflight", cwd=ROOT, timeout=30)
    save(out / "preflight/receipt.json", preflight)
    require_audit(out / "preflight")
    proof = verify_authored(HERE / "update.hepta", HERE / "authoring/receipt.json")
    archive = out / "source.tar.xz"
    with tarfile.open(archive, "w:xz", preset=2) as stream:
        for name in before:
            stream.add(ROOT / name, arcname=name, recursive=False)
    with tarfile.open(archive, "r:xz") as stream:
        require({row.name for row in stream.getmembers()} == set(before), "Source archive roster differs")
        for row in stream.getmembers():
            require(row.isfile() and identity(stream.extractfile(row).read()) == before[row.name],
                    "Source archive bytes differ: " + row.name)
    receipts = {}
    for stem, source in (("update", HERE / "update.hepta"),
                         ("encoder", ROOT / "hia/src/worker_agent/journal_ingress_encode.hepta")):
        receipt, core = build_native(source, out / (stem + ".so"), byte_exports=("f0",),
            backend="selfhost", compiler=os.environ.get("HIA_NATIVE_COMPILER"), compiler_sha256=COMPILER_SHA)
        save(out / (stem + "-receipt.json"), receipt); save(out / (stem + "-core.json"), core)
        receipts[stem] = receipt
    object_receipt, _ = build_native(HERE / "update.hepta", out / "update.o", kind="object",
        byte_exports=("f0",), backend="selfhost", compiler=os.environ.get("HIA_NATIVE_COMPILER"),
        compiler_sha256=COMPILER_SHA)
    require(object_receipt["object_sha256"] == receipts["update"]["object_sha256"],
            "Standalone update object differs from actual shared emission")
    save(out / "update-object-receipt.json", object_receipt)
    after = sources(); save(out / "source-after.json", after)
    require(before == after, "Ingress update source changed during emission")
    result = {"status": "PASS", "sources": before, "source_archive": identity(archive.read_bytes()),
              "native": receipts, "original_helpers_byte_exact": proof,
              "frozen_owner_manifests": FROZEN, "artifact_executed": False,
              "whole_worker_native": False, "production_activation": False}
    save(out / "result.json", result)
    return out, result
