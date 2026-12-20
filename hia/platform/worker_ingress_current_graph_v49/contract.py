"""Explicit V8/V42 Worker admission with separately executed metadata roles.

The complete V10 and V12 execution domains remain byte-frozen. This new V12
namespace retains the genuine donor transform, full Worker/types binding and
original native commands while closing actual default/selected source intervals.

V10 modules, V9 transforms, historical locks and all original refusals remain
unchanged. New modules execute a pinned, enumerated derivation in their own
namespace. No imported legacy module or legacy ROOT is patched.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys

from hia.platform.worker_ingress_graph_v10 import contract as legacy
from scripts.ci import hia_current_graph_compat_v49 as compat
from . import graph as cargo_graph

ROOT = Path(__file__).resolve().parents[3]
PLATFORM = "hia/platform/worker_ingress_current_graph_v49/"
CI_FILES = ('scripts/ci/run_worker_current_graph_v49.py',
 'scripts/ci/test_worker_current_graph_v49.py',
 'scripts/ci/run_current_profile_v49_worker_current_v12.py',
 'scripts/ci/hia_current_profile_v42.py',
 'scripts/ci/hia_current_profiles_v42.json',
 'scripts/ci/hia_current_profile_adapters_v42.json',
 '.github/workflows/hia-current-profiles-v42.yml',
 '.github/workflows/worker-current-graph-v11.yml',
 '.github/workflow-history/exact-source-v1/worker-current-graph-v11.yml')
GRAPH_FILES = tuple("scripts/ci/" + name for name in (
    "hia_current_graph_compat_v49.py", "hia_exact_ci_inputs_v49.py",
    "hia_exact_ci_graph_v49.py",
    "hia_exact_ci_graph_v41.py", "hia_exact_ci_graph_v40.py",
    "hia_exact_ci_graph_v39.py", "hia_exact_ci_graph_v37.py",
    "hia_exact_ci_graph_v33.py", "hia_exact_ci_graph_v32.py",
    "hia_exact_ci_python.py",
))
RETAINED_CONTEXT_FILES = {'hia/platform/worker_ingress_graph_v11/README.md': {'bytes': 4234, 'sha256': '4bf42dfdcaec8bf3f6d6b9dcf8d3460841695450e7521539509791fbe245aa77'}, 'hia/platform/worker_ingress_graph_v11/contract.py': {'bytes': 27430, 'sha256': '7399910d3c058ef284ecd44bd774f33b33560f823f803386c460bb2700f06cd3'}, 'hia/platform/worker_ingress_graph_v11/package.py': {'bytes': 147, 'sha256': 'fe9e461490712b7e627c4fb392b3f3f39de89321aca25c1318290acab61d7053'}, 'hia/platform/worker_ingress_graph_v11/qualify.py': {'bytes': 147, 'sha256': 'ee9757790cb42a36877f0b5802dfad10e2a76ee89642edb55f22e5de975def8f'}, 'hia/platform/worker_ingress_graph_v11/worker.py': {'bytes': 145, 'sha256': '5f602557e257d4c7daa7c46c5fa5d2f9d06c5117672cf99bdd799e55887d206a'}, 'hia/platform/worker_ingress_current_graph_v42/README.md': {'bytes': 2568, 'sha256': '3ea33c43beca6bba87bedcf0ac431f127017c7ba6e85d64d61e4ca6534dc5f80'}, 'hia/platform/worker_ingress_current_graph_v42/__init__.py': {'bytes': 72, 'sha256': 'edcb6b4260d25e219c1990b0e81a3241313c398657a29f102f91989c4017d6d8'}, 'hia/platform/worker_ingress_current_graph_v42/contract.py': {'bytes': 9839, 'sha256': '14c6fdc3e0b31081344ea74752cec0f38f3b96ea2a8d62ac748aba9079694cef'}, 'hia/platform/worker_ingress_current_graph_v42/graph.py': {'bytes': 18718, 'sha256': 'c509c687dbf6eb3cc132d5b2fed1bbb4b98428e323ef0326855daa543d3f3cfe'}, 'hia/platform/worker_ingress_current_graph_v42/package.py': {'bytes': 10516, 'sha256': '65b5ebd31316a27dc37e6c9eb677b9d4ea8a856ae2c94ce5f4ab6b65ef4c0509'}, 'hia/platform/worker_ingress_current_graph_v42/qualify.py': {'bytes': 15987, 'sha256': 'afbf42ffbd02abfe7025b176e0aaae3f36fa40601e65a6bcfa86e94c8315fc69'}, 'hia/platform/worker_ingress_current_graph_v42/relations.py': {'bytes': 4118, 'sha256': '909cdfb2a9da90922d49c6c09f8b02638605eec30ea61b0bfef9f98c43c57fd1'}, 'hia/platform/worker_ingress_current_graph_v42/worker.py': {'bytes': 14815, 'sha256': 'c93ec6f8e61c9447c481a3b13e361c337f055c1c84eba0d5bbed7235c526daa8'}, 'scripts/ci/run_worker_current_graph_v11.py': {'bytes': 7343, 'sha256': 'ada369d785eeda25c0e27f5e6372ad7af1d986c4a2de78a137925c01e78df6d4'}, 'scripts/ci/test_worker_current_graph_v11.py': {'bytes': 8221, 'sha256': '62ac1b9fbd8fc581a686e6b83f3e8405c0ee430e7bf6f3e3bad1386d0e1767cd'}, 'scripts/ci/run_current_profile_v42_worker_current_v42.py': {'bytes': 6054, 'sha256': '98f31941506bf852da7a80782a6331766a4c5973be189174aec75280521463f7'}, 'scripts/ci/test_hia_worker_current_graph_v42.py': {'bytes': 12299, 'sha256': '0bc20dce24ff717a48ad1f8c4c763fdf508151c598606276ef1b89388a3e3d40'}, 'hia/platform/worker_ingress_current_graph_v12/README.md': {'bytes': 2007, 'sha256': '34c9ec17915aa3fb24c07e18f381d5771653c50e54a6bc537022c8d700d42127'}, 'hia/platform/worker_ingress_current_graph_v12/contract.py': {'bytes': 33949, 'sha256': '4cfc3d22d62e3de14ee3594c8a8e0bd8f70d868cf2852413787475c38417f166'}, 'hia/platform/worker_ingress_current_graph_v12/graph.py': {'bytes': 22064, 'sha256': '5a8cea67866841a54c56e9b61bfd06261f0786bd1feba8663e710953f19938f5'}, 'hia/platform/worker_ingress_current_graph_v12/package.py': {'bytes': 147, 'sha256': '7d5a56f21fae4146188193cdfb5966f1012a8b71d690c30fb4d8eb586971b7c8'}, 'hia/platform/worker_ingress_current_graph_v12/qualify.py': {'bytes': 147, 'sha256': 'bdb6cd5ccbfe3c9d21e3f073f0462fa0224580e4d6db61e2634702b4d9409092'}, 'hia/platform/worker_ingress_current_graph_v12/worker.py': {'bytes': 145, 'sha256': '29b29581a2c118c7b9b7d9658e3846830e7b7cd4fe8475a50bcb48ac6f5fea9b'}, 'scripts/ci/run_worker_current_graph_v12.py': {'bytes': 7917, 'sha256': 'cf492d0545d22c2976f2b59b81e7d65efd0affe32ef3e0abe0c9e1464e0432da'}, 'scripts/ci/run_current_profile_v42_worker_current_v12.py': {'bytes': 6048, 'sha256': 'fe62553f5443e2d53b85843b7865359b83d52ad2a80938499af11b40ac019c26'}, 'scripts/ci/test_worker_current_graph_v12.py': {'bytes': 31116, 'sha256': 'b5d6a9d04af1119d93c70f631624aefda65f93a71966e0eb775bdd37c27c0618'}}
RETAINED_FILES = {
    "contract": (27579, "15ddf6ae76dd8183f75c0a5b69bf51ce71677bf1c37940a0e21cdc3506523ad7"),
    "worker": (14585, "3e8674846ed33927117f636bf5c84004b2f09b3390f2e082f3e16efbaf46840c"),
    "package": (10436, "0f2c7f70940905e6002367869c89b436089d7387ea9f75add4248a5eed0aaa6c"),
    "qualify": (15977, "5b961c9fd2881df941f555f534b1dc1169ebdb5429b240fc374895bcd162653c"),
}
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v9"
GRAPH_SCHEMA = "trnm.worker-decisions-source-producer-graph.v49"
TRANSFORM_SCHEMA = "trnm.worker-current-v49-donor-transform.v49"
INVENTORY = "config/portability-inventory-v1.json"
CURRENT_INVENTORY = {"bytes": 31818,
    "sha256": "1240fec3f3f04c71e53f49b867bc9d091ff57ea30dfbb6c3411126a7746f73a9"}
CARGO_DELTAS = frozenset(("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-service-settlement/Cargo.toml"))


def retained_bytes(name, root=ROOT):
    legacy.require(name in RETAINED_FILES, "Unknown retained Worker module")
    raw = legacy.read(root, "hia/platform/worker_ingress_graph_v10/" + name + ".py")
    size, digest = RETAINED_FILES[name]
    legacy.require(legacy.identity(raw) == {"bytes": size, "sha256": digest},
                   "The retained complete V10 source changed: " + name)
    return raw


DERIVATIONS = {'contract': (('OWN = "hia/platform/worker_ingress_graph_v10/"',
               'OWN = "hia/platform/worker_ingress_current_graph_v49/"'),
              ('("contract.py", "package.py", "worker.py", "qualify.py", "README.md"))',
               '("contract.py", "package.py", "worker.py", "qualify.py", "graph.py", "README.md")) + '
               'CI_FILES + GRAPH_FILES + tuple(RETAINED_CONTEXT_FILES) + '
               'tuple("hia/platform/worker_ingress_graph_v10/" + name + ".py" for name in RETAINED_FILES)'),
              ('SCHEMA = "trnm.worker-current-component-graph-source-pair-qualification.v10"',
               'SCHEMA = "trnm.worker-current-v49-source-pair-qualification.v49"'),
              ('PACKAGE_SCHEMA = "trnm.worker-current-component-graph-package.v10"',
               'PACKAGE_SCHEMA = "trnm.worker-current-v49-package.v49"'),
              ('worker = original.bind_original_worker(root)', 'worker = bind_current_worker(root, donor)'),
              ('                      | {SHARED} | set(core_source_names(data["graph_core"])))',
               '                      | {SHARED} | set(core_source_names(data["graph_core"])))\n'
               '    expected_names |= set(data["current_producer_graph"]["producer_manifests"]) | '
               '{"trillionnium/Cargo.lock"}')),
 'worker': (('c.original.bind_original_worker(c.ROOT)', 'c.bind_current_worker(c.ROOT, donor)'),
            ('    try:\n        data = c.original.manifest(c.ROOT)',
             '    phase_metadata = None\n    try:\n        data = c.original.manifest(c.ROOT)'),
            ('        c.require(metadata["workspace_root"] == str(WORKSPACE)\n'
             '                  and len(metadata["workspace_members"]) == 28,\n'
             '                  "Actual locked workspace graph differs")',
             '        phase_metadata = c.current_metadata(c.ROOT, role, result["source_admission"],\n'
             '                                            metadata, cargo, env, commands)\n'
             '        result["current_v49_metadata"] = phase_metadata'),
            ('                      workspace_packages=28, locked_graph="PASS")',
             '                      workspace_packages=phase_metadata["workspace_members"], '
             'locked_graph="PASS")'),
            ('            c.require(result["source_admission"] == c.effective_admission(c.ROOT, role, '
             'donor),\n'
             '                      "The effective composed source admission changed during execution")',
             '            c.require(result["source_admission"] == c.effective_admission(c.ROOT, role, '
             'donor),\n'
             '                      "The effective composed source admission changed during execution")\n'
             '            if phase_metadata is not None:\n'
             '                result["current_v49_metadata"] = c.close_metadata(c.ROOT, role, '
             'phase_metadata)')),
 'package': (('c.package_sources(admission, core)', 'c.package_sources(admission, core, frozen)'),
             ('transform.preview(c.ROOT).items()',
              'c.preview_from_donor(c.ROOT, donor, output / "donor-transform.json").items()'),
             ('            graph_core=core,\n',
              '            graph_core=core,\n'
              '            current_producer_graph=admission["current_producer_graph"],\n'
              '            current_portability_relation=admission["current_portability_relation"],\n')),
 'qualify': (('def materialize(commands, reference, output, package_directory):',
              'def materialize(commands, reference, output, package_directory, donor):'),
             ('feature/chain-worker-current-graph-v10-qualified',
              'feature/chain-worker-current-graph-v12-qualified'),
             ('transform.materialize(reference_root, root, package_directory)',
              'c.materialize_current(reference_root, root, package_directory, donor)'),
             ('proof["schema"] == transform.SCHEMA', 'proof["schema"] == c.TRANSFORM_SCHEMA'),
             ('transform.admit(reference_root, root)',
              'c.admit_current(reference_root, root, donor, package_directory)'),
             ('c.original.bind_original_worker(c.ROOT)', 'c.bind_current_worker(c.ROOT, donor)'),
             ('hia.platform.worker_ingress_graph_v10.package',
              'hia.platform.worker_ingress_current_graph_v49.package'),
             ('hia.platform.worker_ingress_graph_v10.worker',
              'hia.platform.worker_ingress_current_graph_v49.worker'),
             ('materialize(commands, reference, output, output / "package")',
              'materialize(commands, reference, output, output / "package", donor)'))}


def derived_source(name, root=ROOT):
    raw = retained_bytes(name, root)
    if name == "worker":
        legacy.require(raw == legacy.phase_source(root),
                       "V10 phase no longer has its original V9 byte derivation")
    text = raw.decode("utf-8")
    for before, after in DERIVATIONS[name]:
        legacy.require(text.count(before) == 1, "Ambiguous V12 derivation: " + repr(before))
        text = text.replace(before, after, 1)
    return text.encode("utf-8")


def launcher(name):
    legacy.require(name in ("worker", "package", "qualify"), "Unknown Worker phase")
    return ('"""Execute the reviewed V12 derivation of the complete retained ' + name + '."""\n'
            'from . import contract\n\n'
            'contract.execute_derived(' + repr(name) + ', globals())\n').encode()


def execute_derived(name, namespace):
    legacy.require(namespace.get("__file__") is not None
                   and Path(namespace["__file__"]).resolve(strict=True) == ROOT / PLATFORM / (name + ".py")
                   and (ROOT / PLATFORM / (name + ".py")).read_bytes() == launcher(name),
                   "V12 phase must execute through its actual committed launcher")
    exec(compile(derived_source(name), str(ROOT / PLATFORM / (name + ".py"))
                 + " [reviewed V10 derivation]", "exec", dont_inherit=True), namespace)


# Definitions below execute only in this new module. Legacy module globals,
# ROOT, schemas, phase source and refusal predicates are left untouched.
exec(compile(derived_source("contract"), __file__ + " [reviewed V10 derivation]",
             "exec", dont_inherit=True), globals())
_retained_capture = capture
_retained_reference_admission = reference_admission
_retained_candidate_admission = candidate_admission
_retained_compare = compare


def phase_source(root):
    derived_source("worker", root)
    return launcher("worker")


def retained_context(root=ROOT):
    for name, expected in RETAINED_CONTEXT_FILES.items():
        require(cargo_graph.same_json(identity(read(root, name)), expected),
                "A retained V11/V42 source changed: " + name)
    return dict(RETAINED_CONTEXT_FILES)


def capture(root, role):
    retained_context(root)
    result = _retained_capture(root, role)
    for name in ("worker", "package", "qualify"):
        require(read(root, PLATFORM + name + ".py") == launcher(name), "V12 launcher drift: " + name)
    result["v12_derived_sources"] = {name: identity(derived_source(name, root)) for name in RETAINED_FILES}
    return result


def current_graph(root):
    root = Path(root).resolve(strict=True)
    head = original.snapshot.git(root, "rev-parse", "HEAD").decode().strip()
    reader = compat.load_reader(root, head)
    admitted, authority = reader.producer_graph(root, head)
    require(admitted["schema"] == GRAPH_SCHEMA, "Worker V12 requires its exact V42 graph")
    compat.require_authority(root, admitted, authority)
    return admitted, authority


def require_current_inputs(prepared):
    selected = compat.input_profile(prepared)
    require(selected["input_schema"] == INPUT_SCHEMA
            and prepared["producer_graph"]["schema"] == GRAPH_SCHEMA,
            "Worker V12 requires its exact V9/V49 input pair")
    compat.metadata_profile(prepared["producer_graph"], prepared["producer_metadata"])
    return selected


def portability_relation(root, donor):
    actual, historical = read(root, INVENTORY), read(donor, INVENTORY)
    require(identity(actual) == CURRENT_INVENTORY, "The V12 current portability identity changed")
    expected = original.manifest(donor)["sources"][INVENTORY]
    require(identity(historical) == expected, "The original donor portability identity changed")
    before, after = json.loads(historical), json.loads(actual)
    require(set(before) == set(after) and all(before[k] == after[k] for k in before if k != "packages"),
            "A non-package portability field changed")
    added = [p for p in after["packages"] if p["package"] == "trnm-generation-prepare-boundary"]
    require(len(added) == 1 and [p for p in after["packages"] if p not in added] == before["packages"]
            and added[0]["migration_auxiliary"] is True
            and added[0]["consensus_authority"] is added[0]["production_activation"] is False,
            "The portability delta is not the one explicitly admitted auxiliary package")
    return {"original": expected, "current": identity(actual), "added": added,
            "all_original_entries_unchanged": True, "production_activation": False}


def worker_entry_binding(historical, current):
    """Compare the entire genuine Worker/types Git rosters, including modes and blobs."""
    require(type(historical) is dict and type(current) is dict,
            "Complete Worker/types Git entries are absent")
    paths = ("trillionnium/crates/trnm-worker-agent/", "trillionnium/crates/trnm-types/")
    require(all(type(name) is str for name in (*historical, *current)), "Nonstring Worker/types source path")
    expected = {name: row for name, row in historical.items() if name.startswith(paths)}
    actual = {name: row for name, row in current.items() if name.startswith(paths)}
    require(expected and all(any(name.startswith(path) for name in expected) for path in paths)
            and cargo_graph.same_json(actual, expected),
            "Complete original Worker/types source and test roster changed")
    return expected


def bind_current_worker(root, donor):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    old = original.bind_original_worker(donor)
    expected = worker_entry_binding(old["git_entries"], original.snapshot.tree_entries(root))
    admitted, _ = current_graph(root)
    return {"schema": "trnm.worker-current-v49-original-source-binding.v49",
            "original_donor_binding": old, "unchanged_worker_and_types_entries": expected,
            "current_cargo_graph": admitted, "current_graph_relabelled_as_historical": False}


def producer_for(root, current):
    if current["context"]["role"] == "reference":
        return Path(root).resolve(strict=True)
    package = graph.read(Path(root) / transform.ARTIFACT_ROOT / "manifest.json")
    producer = Path(package["producer"]["root"]).resolve(strict=True)
    require(original.snapshot.context(producer, "reference") == package["producer"],
            "Candidate's actual V42 producer changed")
    require(original.snapshot.git(root, "show", "-s", "--format=%P", "HEAD").decode().strip()
            == package["producer"]["head"], "Worker candidate is not a genuine direct child")
    return producer


def frozen_inputs(root, donor, current, historical, *, restored=None):
    root, donor = Path(root), Path(donor)
    frozen = original.manifest(donor)
    require(original.manifest(root) == frozen, "The original private manifest/archive/binding changed")
    restored = {} if restored is None else restored
    admitted, _ = current_graph(producer_for(root, current))
    portability_relation(root, donor)
    actual, recovered, historical_inputs = {}, {}, {}
    names, catalogue = source_names(root, donor, historical)
    for name in names:
        graph.canonical(name)
        require(name in current["sources"] and name in historical["sources"], "Missing retained input: " + name)
        actual[name], expected = current["sources"][name], historical["sources"][name]
        observed = identity(restored[name]) if name in restored else actual[name]
        if name in frozen["sources"]:
            require(expected == frozen["sources"][name], "The donor changed a fixed private input: " + name)
        if name in CARGO_DELTAS:
            wanted = admitted["producer_lock"] if name.endswith("Cargo.lock") else admitted["producer_manifests"][name]
            require(observed == wanted, "Current Cargo bytes differ from exact V42 admission: " + name)
        elif name == INVENTORY:
            require(observed == CURRENT_INVENTORY, "Current portability bytes differ")
        elif name != GRAPH:
            require(observed == expected, "A retained Worker input changed: " + name)
            if name not in restored:
                require(current["git_bindings"][name] == historical["git_bindings"][name],
                        "An unchanged Worker input has another Git identity: " + name)
        recovered[name], historical_inputs[name] = observed, expected
    require(set(restored) <= set(actual), "An inverse is outside the retained closure")
    return {"actual_sources": actual, "observed_current_or_inverse_identities": recovered,
            "historical_sources": historical_inputs, "frozen_manifest": original.MANIFEST_IDENTITY,
            "donor_source_catalogue": catalogue, "current_bytes_relabelled_as_original": False}


def reference_admission(root, donor):
    result = _retained_reference_admission(root, donor)
    result["current_producer_graph"] = current_graph(root)[0]
    result["current_v49_producer_graph"] = result["current_producer_graph"]
    result["current_portability_relation"] = portability_relation(root, donor)
    return result


def candidate_admission(root, donor):
    result = _retained_candidate_admission(root, donor)
    package = graph.read(Path(root) / transform.ARTIFACT_ROOT / "manifest.json")
    producer = Path(package["producer"]["root"])
    require(package["current_producer_graph"] == current_graph(producer)[0]
            and package["current_portability_relation"] == portability_relation(root, donor),
            "Candidate's V42 graph or portability relation changed")
    result["current_producer_graph"] = package["current_producer_graph"]
    result["current_v49_producer_graph"] = result["current_producer_graph"]
    result["current_v49_producer"] = package["producer"]
    cargo_graph.document_pair(producer, root, result["current_producer_graph"],
                              selected_worker_manifest(root, producer))
    return result


def package_sources(admission, core, frozen):
    snapshot = admission["current_snapshot"]
    names = (set(admission["sources"]) | set(OWN_FILES) | {SHARED} | set(core_source_names(core))
             | set(admission["current_producer_graph"]["producer_manifests"])
             | {"trillionnium/Cargo.lock"})
    require(435 <= len(names) <= 8192 and all(name in snapshot["sources"] for name in names),
            "Actual committed selected build-input roster differs")
    for name in names:
        graph.canonical(name)
    selected = frozen["candidate_sources"]
    require(frozen["schema"] == retained.PACKAGE_SCHEMA and len(selected) == transform.SOURCE_COUNT
            and set(names) & set(selected) == set(transform.ORIGINALS),
            "Fresh original package overlap differs from the seven originals")
    return {name: snapshot["sources"][name] for name in sorted(names)}


DONOR_TRANSFORM_PROGRAM = '''from pathlib import Path
import json
from hia.platform.worker_ingress_consumer_v9 import transform
root = Path.cwd().resolve(strict=True)
if transform.ROOT != root or Path(transform.__file__).resolve(strict=True) != root / "hia/platform/worker_ingress_consumer_v9/transform.py":
    raise ValueError("The original transform must run in its genuine donor")
selected = transform.preview(root)
restored = transform.inverse(selected, root)
print(json.dumps({"schema": transform.SCHEMA, "root": str(root), "sources": transform.sources(root),
    "payload_hex": {name: raw.hex() for name, raw in selected.items()},
    "originals": {name: transform.identity(raw) for name, raw in restored.items()}}, sort_keys=True))
'''


def decode_donor_payload(root, donor, historical, raw):
    data = original.original.unique_json(raw)
    require(set(data) == {"schema", "root", "sources", "payload_hex", "originals"}
            and data["schema"] == transform.SCHEMA and data["root"] == str(donor)
            and type(data["sources"]) is dict and data["sources"]
            and set(transform.ORIGINALS) <= set(data["sources"])
            and type(data["payload_hex"]) is dict
            and len(data["payload_hex"]) == transform.SOURCE_COUNT
            and set(data["originals"]) == set(transform.ORIGINALS), "Original transform domain differs")
    for name, wanted in data["sources"].items():
        graph.canonical(name)
        require(cargo_graph.same_json(historical["sources"].get(name), wanted)
                and cargo_graph.same_json(identity(read(donor, name)), wanted),
                "Original transform consumed an unbound donor input: " + name)
    payload = {}
    for name, encoded in data["payload_hex"].items():
        graph.canonical(name)
        require(type(encoded) is str, "Selected source payload is not canonical hexadecimal text")
        raw = bytes.fromhex(encoded)
        require(raw.hex() == encoded and name.startswith(transform.WORKER), "Noncanonical selected payload")
        payload[name] = raw
    inverse = transform.inverse(payload, root)
    require(set(inverse) == set(transform.ORIGINALS) and all(
        identity(raw) == data["originals"][name] == historical["sources"][name]
        and read(root, name) == raw for name, raw in inverse.items()),
        "The donor transform does not recover the actual current seven originals")
    return payload, data


def preview_from_donor(root, donor, receipt):
    root, donor, receipt = (Path(p).resolve() for p in (root, donor, receipt))
    historical = donor_snapshot(donor)
    argv = [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", DONOR_TRANSFORM_PROGRAM]
    expired = False
    try:
        process = subprocess.run(argv, cwd=donor, env=original.qualification_environment(),
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        code, stdout, stderr = process.returncode, process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, expired = None, error.stdout or b"", error.stderr or b"", True
    Path(str(receipt) + ".stdout.raw").write_bytes(stdout)
    Path(str(receipt) + ".stderr.raw").write_bytes(stderr)
    record = {"schema": "trnm.worker-donor-transform-observation.v12", "status": "FAIL",
        "argv": argv, "cwd": str(donor), "exit_code": code, "timed_out": expired, "timeout_seconds": 60,
        "stdout": identity(stdout), "stderr": identity(stderr), "donor": historical["context"],
        "legacy_transform_modified": False, "native_execution_qualified": False}
    save(receipt, record)
    require(code == 0 and not expired and stderr == b"", "Original donor transform failed: " + str(receipt))
    payload, data = decode_donor_payload(root, donor, historical, stdout)
    record.update(status="PASS", sources=data["sources"], originals=data["originals"],
                  selected={name: identity(raw) for name, raw in payload.items()})
    save(receipt, record)
    return payload


def observed_donor_payload(root, donor, package_directory):
    root, donor, directory = (Path(p).resolve(strict=True) for p in (root, donor, package_directory))
    receipt = graph.read(directory / "donor-transform.json")
    stdout = read(directory, "donor-transform.json.stdout.raw")
    stderr = read(directory, "donor-transform.json.stderr.raw")
    historical = donor_snapshot(donor)
    require(receipt["schema"] == "trnm.worker-donor-transform-observation.v12"
            and receipt["status"] == "PASS" and type(receipt["exit_code"]) is int and receipt["exit_code"] == 0
            and receipt["timed_out"] is False and type(receipt["timeout_seconds"]) is int
            and receipt["timeout_seconds"] == 60
            and receipt["argv"] == [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", DONOR_TRANSFORM_PROGRAM]
            and receipt["cwd"] == str(donor) and receipt["donor"] == historical["context"]
            and identity(stdout) == receipt["stdout"] and identity(stderr) == receipt["stderr"]
            and stderr == b"" and receipt["legacy_transform_modified"] is False,
            "Actual donor transform command or retained raw bytes differ")
    payload, data = decode_donor_payload(root, donor, historical, stdout)
    require(receipt["sources"] == data["sources"] and receipt["originals"] == data["originals"]
            and receipt["selected"] == {name: identity(raw) for name, raw in payload.items()},
            "Actual donor transform readback differs")
    package = graph.read(directory / "manifest.json")
    require(package["schema"] == PACKAGE_SCHEMA and package["producer"]["head"] ==
            original.snapshot.git(root, "rev-parse", "HEAD").decode().strip()
            and package["candidate_sources"] == receipt["selected"],
            "Donor transform evidence belongs to another actual current package")
    return payload


def materialize_current(reference, candidate, artifacts, donor):
    reference, candidate, artifacts = (Path(p).resolve(strict=True) for p in (reference, candidate, artifacts))
    require(reference != candidate, "Use distinct real current reference and candidate checkouts")
    before = capture(reference, "reference")
    require(capture(candidate, "reference")["sources"] == before["sources"], "Fresh candidate sources differ")
    effective = observed_donor_payload(reference, donor, artifacts)
    for name in effective:
        if name not in transform.ORIGINALS:
            require(not (candidate / name).exists(), "Generated source already exists: " + name)
    for name in transform.ARTIFACT_NAMES:
        require(not (candidate / name).exists(), "Generated artifact already exists: " + name)
    for name, raw in effective.items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    for name in transform.ARTIFACT_NAMES:
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(read(artifacts, Path(name).name))
    require({name: read(candidate, name) for name in effective} == effective, "Selected payload readback differs")
    require(capture(reference, "reference") == before, "Actual current reference changed during materialization")
    return {"schema": TRANSFORM_SCHEMA, "retained_donor_transform_schema": transform.SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in transform.ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in transform.inverse(effective, reference).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit_current(reference, candidate, donor, package_directory):
    expected = observed_donor_payload(reference, donor, package_directory)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Current Worker candidate differs from the real donor transform")
    require(transform.inverse(actual, reference) == {name: read(reference, name) for name in transform.ORIGINALS},
            "Current Worker candidate inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}


def selected_worker_manifest(candidate, producer):
    """Bind actual selected bytes and their complete inverse to the real producer."""
    candidate, producer = (Path(path).resolve(strict=True) for path in (candidate, producer))
    package = graph.read(candidate / transform.ARTIFACT_ROOT / "manifest.json")
    require(package["schema"] == PACKAGE_SCHEMA and package["profile"] == transform.PROFILE_VALUE
            and package["feature"] == transform.FEATURE
            and cargo_graph.same_json(package["producer"], original.snapshot.context(producer, "reference"))
            and original.snapshot.git(candidate, "show", "-s", "--format=%P", "HEAD").decode().strip()
                == package["producer"]["head"], "Selected manifest has another actual producer")
    require(type(package["candidate_sources"]) is dict
            and len(package["candidate_sources"]) == transform.SOURCE_COUNT,
            "Selected manifest lost its complete source roster")
    payload = {}
    for name, expected in package["candidate_sources"].items():
        graph.canonical(name)
        require(name.startswith(transform.WORKER), "Selected source escaped the Worker directory")
        payload[name] = read(candidate, name)
        require(cargo_graph.same_json(identity(payload[name]), expected),
                "Selected source differs from the actual package: " + name)
    restored = transform.inverse(payload, candidate)
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "Selected manifest lost the seven-original inverse")
    for name, raw in restored.items():
        require(raw == read(producer, name)
                and cargo_graph.same_json(identity(raw), package["overwritten_reference_sources"][name])
                and cargo_graph.same_json(identity(raw), package["sources"][name]),
                "Selected source does not recover the actual producer: " + name)
    return payload[cargo_graph.MANIFEST]


def current_metadata(root, role, admission, metadata, cargo, env, commands):
    return cargo_graph.begin(root, role, admission, metadata, cargo, env, commands,
                             sys.modules[__name__])


def close_metadata(root, role, report):
    return cargo_graph.close(root, role, report, sys.modules[__name__])


def compare(reference, candidate, added):
    for role, phase in (("reference", reference), ("candidate", candidate)):
        report = phase.get("current_v49_metadata")
        require(type(report) is dict and report.get("schema") == cargo_graph.SCHEMA
                and report.get("role") == role and report.get("through_end_verified") is True
                and type(report.get("workspace_members")) is int and report["workspace_members"] == 29
                and cargo_graph.same_json(report.get("actual_phase_context"), phase.get("actual_context"))
                and report.get("candidate_metadata_relabelled_as_default") is False,
                "The actual V12 Worker metadata/source interval did not close")
        require((report["selected_comparison"] is None) == (role == "reference"),
                "Actual default and selected Worker roles are mixed")
    observed = _retained_compare(reference, candidate, added)
    observed["current_v49_metadata_intervals_verified"] = True
    return observed
