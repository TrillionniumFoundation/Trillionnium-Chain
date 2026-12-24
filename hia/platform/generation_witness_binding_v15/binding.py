"""Bind actual repository inputs and the unchanged qualified HIA primitive."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from hia.tools.toolchain import HIA_ROOT

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
REFERENCE = ROOT / "hia/tests/rust_generation_witness_binding_v15_reference.rs"
TEST = ROOT / "hia/tests/test_settlement_generation_witness_binding_v15.py"
CI = ROOT / "scripts/ci/run_generation_witness_binding_v15.py"
WORKFLOW = ROOT / ".github/workflows/generation-witness-binding-v15.yml"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path
            and path.is_file() and not path.is_symlink(), "Canonical regular source required: " + str(path))
    return path.read_bytes()


def frozen_inputs():
    frozen = json.loads(read(HERE / "frozen-inputs.json"))
    require(frozen["schema"] == "trnm.generation-witness-binding-frozen-inputs.v15",
            "Wrong generation binding source schema")
    return frozen


def bind_sources():
    frozen = frozen_inputs()
    inputs = {}
    for group in ("original_sources", "qualified_draft_sources"):
        for name, expected in frozen[group].items():
            path = ROOT / name
            raw = read(path)
            require(identity(raw) == expected, "Changed frozen binding input: " + name)
            inputs[path] = raw
    components = HIA_ROOT / "components.json"
    component_bytes = read(components)
    manifest = json.loads(component_bytes)
    fragment = json.loads(read(HERE / "component-fragment.json"))
    require(manifest["schema"] == "trnm.hia.component-includes.v1"
            and all(manifest["includes"].get(name) == value for name, value in fragment.items()),
            "Unregistered generation binding HIA closure")
    inputs[components] = component_bytes
    additions_path = ROOT / "config/hia-migration-additions-v2.json"
    additions_bytes = read(additions_path)
    additions = json.loads(additions_bytes)
    foundation = json.loads(read(HERE / "foundation-fragment.json"))
    require([row for row in additions["native_foundations"] if row["id"] == foundation["id"]]
            == [foundation] and additions["whole_chain_native"] is False
            and additions["production_activation"] is False,
            "Generation binding foundation registration or retained boundary differs")
    inputs[additions_path] = additions_bytes
    paths = [path for path in HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    paths += [REFERENCE, TEST, CI, WORKFLOW, ROOT / "scripts/ci/hia_exact_ci_inputs.py"]
    for path in paths:
        inputs[path] = read(path)
    return inputs
