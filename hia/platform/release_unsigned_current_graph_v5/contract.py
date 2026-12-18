"""Versioned V41 admission with a byte-pinned derivation of the complete V4 gate.

Original native commands, full Rust suites, raw comparisons and interval readers
remain in the derived bodies. Imported historical modules are never modified.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V5_PLATFORM = "hia/platform/release_unsigned_current_graph_v5"
V4_CONTROL_HEAD = "61e9e73113653c23fc53e6dba5e8bd68a1a08577"
RETAINED_V4 = {
    "hia/platform/release_unsigned_current_graph_v4/contract.py": {
        "bytes": 10681, "sha256": "3ecd5a17da417163e20e287cf8110e5221a568cf2141efa26b3817ac9a161bc6"},
    "hia/platform/release_unsigned_current_graph_v4/current.py": {
        "bytes": 19212, "sha256": "1307442c4dbee4bd7751ecdf4641fe3ec7143b472a883ad83d99e1d5bae44c2a"},
    "scripts/ci/hia_release_unsigned_full_v4.py": {
        "bytes": 24441, "sha256": "40ddc340b1e70a50f9a9047b56cb472b348317dbfa6a6e4d9a3c2dffedbb37be"},
    "scripts/ci/test_hia_release_unsigned_full_v4.py": {
        "bytes": 18646, "sha256": "40e81115b8980c54c38760b017e0595c9746359aa0fca413064beafe02ee7d07"},
    ".github/workflows/release-unsigned-source-pair-v3.yml": {
        "bytes": 6725, "sha256": "ab6f7358e7fabc1fa08fd9adc5954c98a36c99e89bbe7d66fd7ce600b49aa45e"},
}
BASE_PATHS = {
    "contract": "hia/platform/release_unsigned_current_graph_v4/contract.py",
    "current": "hia/platform/release_unsigned_current_graph_v4/current.py",
    "driver": "scripts/ci/hia_release_unsigned_full_v4.py",
}
GRAPH_FILES = tuple("scripts/ci/" + name for name in (
    "hia_current_graph_compat_v41.py", "hia_exact_ci_inputs_v41.py",
    "hia_exact_ci_graph_v41.py", "hia_exact_ci_graph_v40.py", "hia_exact_ci_graph_v39.py",
    "test_hia_exact_ci_graph_v41.py", "test_hia_exact_ci_inputs_v41.py",
))


def bytes_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def retained_bytes(name, root=ROOT):
    path = BASE_PATHS[name]
    raw = (Path(root) / path).read_bytes()
    if bytes_identity(raw) != RETAINED_V4[path]:
        raise ValueError("The complete retained V4 source changed: " + path)
    return raw


DERIVATIONS = {
    "contract": (
        ("Independent current V33/V37 Cargo admission", "Independent current V41 Cargo admission", 1),
        ("from scripts.ci import hia_current_graph_compat_v37 as compat",
         "from scripts.ci import hia_current_graph_compat_v41 as compat", 1),
        ('NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v4"',
         'NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v5"', 1),
        ('SCHEMA = "trnm.release-unsigned-current-graph-domains.v4"',
         'SCHEMA = "trnm.release-unsigned-current-graph-domains.v5"', 1),
        ('INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v3"',
         'INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v7"', 1),
        ('GRAPH_SCHEMA = "trnm.generation-local-mutation-producer-graph.v33"',
         'GRAPH_SCHEMA = "trnm.generation-payment-producer-graph.v41"', 1),
        ('CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v32.py"',
         'CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v41.py"', 1),
        ('"bytes": 26642, "sha256": "5efc111509741359da45d7cac5b1f767e8f55863e49d8f62f8bf157c6957fe97"',
         '"bytes": 27732, "sha256": "79f2d93498c217c8363337a5da860dcffdc121508757e651fe4ffdcc594e0e35"', 1),
        ('"scripts/ci/hia_release_unsigned_full_v4.py",', '"scripts/ci/hia_release_unsigned_full_v5.py",', 1),
        ('"scripts/ci/test_hia_release_unsigned_full_v4.py",', '"scripts/ci/test_hia_release_unsigned_full_v5.py",', 1),
        ('".github/workflows/release-unsigned-source-pair-v3.yml",',
         '".github/workflows/release-unsigned-current-graph-v5.yml",', 1),
        ("    'scripts/ci/test_hia_exact_ci_inputs_v37.py',\n)",
         "    'scripts/ci/test_hia_exact_ci_inputs_v37.py',\n) + GRAPH_FILES + tuple(RETAINED_V4)", 1),
        ('Path(root).resolve(strict=True) / "scripts/ci/hia_current_graph_compat_v37.py"',
         'Path(root).resolve(strict=True) / "scripts/ci/hia_current_graph_compat_v41.py"', 1),
        ("CURRENT_INPUTS_IDENTITY == compat.V33_READER_IDENTITY",
         "CURRENT_INPUTS_IDENTITY == compat.V41_READER_IDENTITY", 1),
        ("The retained V33 reader pin was changed", "The separately reviewed V41 reader pin was changed", 1),
        ("    graph, authority = reader.producer_graph(root, expected_head)\n",
         "    graph, authority = reader.producer_graph(root, expected_head)\n"
         '    require(graph["schema"] == GRAPH_SCHEMA, "Release V5 requires its exact V41 graph")\n', 1),
        ("    compat.input_profile(prepared, graph)\n", "    require_current_pair(prepared, graph)\n", 1),
        ("    return compat.metadata_profile(graph, observation)\n",
         '    require(graph["schema"] == GRAPH_SCHEMA, "Release V5 metadata belongs to another graph")\n'
         "    return compat.metadata_profile(graph, observation)\n", 1),
        ("trnm.release-unsigned-current-registry.v4", "trnm.release-unsigned-current-registry.v5", 1),
    ),
    "current": (
        ("Build complete V33/V37-admitted current release", "Build complete V41-admitted current release", 1),
        ("trnm.release-unsigned-actual-current-crate.v4", "trnm.release-unsigned-actual-current-crate.v5", 2),
        ("trnm.release-unsigned-actual-current-comparison.v4", "trnm.release-unsigned-actual-current-comparison.v5", 2),
    ),
    "driver": (
        ("complete V33/V37 current Cargo admission", "complete V41 current Cargo admission", 1),
        ("release_unsigned_current_graph_v4", "release_unsigned_current_graph_v5", 2),
        ("release_unsigned_v4_canonical_python", "release_unsigned_v5_canonical_python", 1),
        ("release_unsigned_v4_original_suite", "release_unsigned_v5_original_suite", 1),
        ("V4 current graph contract", "V5 current graph contract", 1),
        ("V4 current builder", "V5 current builder", 1),
        ("Executing V4 qualifier source", "Executing V5 qualifier source", 1),
        ("trnm.release-unsigned-current-graph-source-pair.v4", "trnm.release-unsigned-current-graph-source-pair.v5", 1),
    ),
}


def derived_source(name, root=ROOT):
    text = retained_bytes(name, root).decode("utf-8")
    for before, after, count in DERIVATIONS[name]:
        if text.count(before) != count:
            raise ValueError("Ambiguous Release V5 derivation: " + repr(before))
        text = text.replace(before, after)
    return text.encode("utf-8")


def launcher(name):
    if name == "current":
        return (b'"""Execute the reviewed V5 derivation of every retained current Release observation."""\n'
                b'from . import contract\n\ncontract.execute_derived("current", globals())\n')
    if name == "driver":
        return (b'#!/usr/bin/env python3\n'
                b'"""Execute the complete retained unsigned gate under its separate V41 namespace."""\n'
                b'from pathlib import Path\nimport sys\n\n'
                b'root = Path(__file__).resolve().parents[2]\n'
                b'if str(root) not in sys.path:\n    sys.path.insert(0, str(root))\n'
                b'from hia.platform.release_unsigned_current_graph_v5 import contract\n\n'
                b'contract.execute_derived("driver", globals())\n')
    raise ValueError("Unknown Release V5 entry")


def execute_derived(name, namespace):
    path = (ROOT / V5_PLATFORM / "current.py" if name == "current" else
            ROOT / "scripts/ci/hia_release_unsigned_full_v5.py")
    if (name not in ("current", "driver") or Path(namespace["__file__"]).resolve(strict=True) != path
            or path.read_bytes() != launcher(name)):
        raise ValueError("Execute through the actual unchanged V5 launcher")
    exec(compile(derived_source(name), str(path) + " [reviewed complete V4 derivation]",
                 "exec", dont_inherit=True), namespace)


exec(compile(derived_source("contract"), __file__ + " [reviewed complete V4 derivation]",
             "exec", dont_inherit=True), globals())
_retained_capture_domains = capture_domains


def require_current_pair(prepared, graph=None):
    selected = compat.input_profile(prepared, graph)
    require(selected["input_schema"] == INPUT_SCHEMA
            and prepared["producer_graph"]["schema"] == GRAPH_SCHEMA,
            "Release V5 requires its exact V7/V41 input pair")
    return selected


def verify_retained_sources(root):
    root = Path(root).resolve(strict=True)
    for name, expected in RETAINED_V4.items():
        require(identity(root / name) == expected, "An unchanged complete V4 source differs: " + name)
    for name in ("current", "driver"):
        path = root / (V5_PLATFORM + "/current.py" if name == "current" else
                       "scripts/ci/hia_release_unsigned_full_v5.py")
        require(path.read_bytes() == launcher(name), "Actual V5 launcher bytes differ")
    return dict(RETAINED_V4)


def capture_domains(root, donor, expected_head, helper):
    originals = verify_retained_sources(root)
    observed = _retained_capture_domains(root, donor, expected_head, helper)
    require(all(observed["producer"]["sources"].get(name) == value for name, value in originals.items()),
            "The complete retained V4 source escaped the actual producer interval")
    observed["retained_v4_sources"] = originals
    observed["reviewed_v5_derived_sources"] = {
        name: bytes_identity(derived_source(name, root)) for name in BASE_PATHS}
    observed["original_v4_source_control_head"] = V4_CONTROL_HEAD
    return observed
