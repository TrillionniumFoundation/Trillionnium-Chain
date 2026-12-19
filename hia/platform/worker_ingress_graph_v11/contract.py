"""Explicit V41 Worker admission; original transforms execute in their donor.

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
from scripts.ci import hia_current_graph_compat_v41 as compat

ROOT = Path(__file__).resolve().parents[3]
PLATFORM = "hia/platform/worker_ingress_graph_v11/"
CI_FILES = (
    "scripts/ci/run_worker_current_graph_v11.py",
    "scripts/ci/test_worker_current_graph_v11.py",
    ".github/workflows/worker-current-graph-v11.yml",
)
GRAPH_FILES = tuple("scripts/ci/" + name for name in (
    "hia_current_graph_compat_v41.py", "hia_exact_ci_inputs_v41.py",
    "hia_exact_ci_graph_v41.py", "hia_exact_ci_graph_v40.py",
    "hia_exact_ci_graph_v39.py", "hia_exact_ci_graph_v37.py",
    "hia_exact_ci_graph_v33.py", "hia_exact_ci_graph_v32.py",
    "hia_exact_ci_python.py",
))
RETAINED_FILES = {
    "contract": (27579, "15ddf6ae76dd8183f75c0a5b69bf51ce71677bf1c37940a0e21cdc3506523ad7"),
    "worker": (14585, "3e8674846ed33927117f636bf5c84004b2f09b3390f2e082f3e16efbaf46840c"),
    "package": (10436, "0f2c7f70940905e6002367869c89b436089d7387ea9f75add4248a5eed0aaa6c"),
    "qualify": (15977, "5b961c9fd2881df941f555f534b1dc1169ebdb5429b240fc374895bcd162653c"),
}
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v7"
GRAPH_SCHEMA = "trnm.generation-payment-producer-graph.v41"
TRANSFORM_SCHEMA = "trnm.worker-current-v41-donor-transform.v11"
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


DERIVATIONS = {
    "contract": (
        ('OWN = "hia/platform/worker_ingress_graph_v10/"',
         'OWN = "hia/platform/worker_ingress_graph_v11/"'),
        ('("contract.py", "package.py", "worker.py", "qualify.py", "README.md"))',
         '("contract.py", "package.py", "worker.py", "qualify.py", "README.md")) + CI_FILES + GRAPH_FILES + tuple("hia/platform/worker_ingress_graph_v10/" + name + ".py" for name in RETAINED_FILES)'),
        ('SCHEMA = "trnm.worker-current-component-graph-source-pair-qualification.v10"',
         'SCHEMA = "trnm.worker-current-v41-source-pair-qualification.v11"'),
        ('PACKAGE_SCHEMA = "trnm.worker-current-component-graph-package.v10"',
         'PACKAGE_SCHEMA = "trnm.worker-current-v41-package.v11"'),
        ('worker = original.bind_original_worker(root)',
         'worker = bind_current_worker(root, donor)'),
    ),
    "worker": (
        ('c.original.bind_original_worker(c.ROOT)', 'c.bind_current_worker(c.ROOT, donor)'),
        ('        c.require(metadata["workspace_root"] == str(WORKSPACE)\n'
         '                  and len(metadata["workspace_members"]) == 28,\n'
         '                  "Actual locked workspace graph differs")',
         '        result["current_worker_metadata"] = c.validate_worker_metadata(\n'
         '            c.ROOT, role, donor, metadata, env, output)'),
        ('workspace_packages=28, locked_graph="PASS"', 'workspace_packages=29, locked_graph="PASS"'),
    ),
    "package": (
        ('c.package_sources(admission, core)', 'c.package_sources(admission, core, frozen)'),
        ('transform.preview(c.ROOT).items()',
         'c.preview_from_donor(c.ROOT, donor, output / "donor-transform.json").items()'),
        ('            graph_core=core,\n',
         '            graph_core=core,\n'
         '            current_producer_graph=admission["current_producer_graph"],\n'
         '            current_portability_relation=admission["current_portability_relation"],\n'),
    ),
    "qualify": (
        ('def materialize(commands, reference, output, package_directory):',
         'def materialize(commands, reference, output, package_directory, donor):'),
        ('feature/chain-worker-current-graph-v10-qualified',
         'feature/chain-worker-current-graph-v11-qualified'),
        ('transform.materialize(reference_root, root, package_directory)',
         'c.materialize_current(reference_root, root, package_directory, donor)'),
        ('proof["schema"] == transform.SCHEMA', 'proof["schema"] == c.TRANSFORM_SCHEMA'),
        ('transform.admit(reference_root, root)',
         'c.admit_current(reference_root, root, donor, package_directory)'),
        ('c.original.bind_original_worker(c.ROOT)', 'c.bind_current_worker(c.ROOT, donor)'),
        ('hia.platform.worker_ingress_graph_v10.package', 'hia.platform.worker_ingress_graph_v11.package'),
        ('hia.platform.worker_ingress_graph_v10.worker', 'hia.platform.worker_ingress_graph_v11.worker'),
        ('materialize(commands, reference, output, output / "package")',
         'materialize(commands, reference, output, output / "package", donor)'),
    ),
}


def derived_source(name, root=ROOT):
    raw = retained_bytes(name, root)
    if name == "worker":
        legacy.require(raw == legacy.phase_source(root),
                       "V10 phase no longer has its original V9 byte derivation")
    text = raw.decode("utf-8")
    for before, after in DERIVATIONS[name]:
        legacy.require(text.count(before) == 1, "Ambiguous V11 derivation: " + repr(before))
        text = text.replace(before, after, 1)
    return text.encode("utf-8")


def launcher(name):
    legacy.require(name in ("worker", "package", "qualify"), "Unknown Worker phase")
    return ('"""Execute the reviewed V11 derivation of the complete retained ' + name + '."""\n'
            'from . import contract\n\n'
            'contract.execute_derived(' + repr(name) + ', globals())\n').encode()


def execute_derived(name, namespace):
    legacy.require(namespace.get("__file__") is not None
                   and Path(namespace["__file__"]).resolve(strict=True) == ROOT / PLATFORM / (name + ".py")
                   and (ROOT / PLATFORM / (name + ".py")).read_bytes() == launcher(name),
                   "V11 phase must execute through its actual committed launcher")
    exec(compile(derived_source(name), str(ROOT / PLATFORM / (name + ".py"))
                 + " [reviewed V10 derivation]", "exec", dont_inherit=True), namespace)


# Definitions below execute only in this new module. Legacy module globals,
# ROOT, schemas, phase source and refusal predicates are left untouched.
exec(compile(derived_source("contract"), __file__ + " [reviewed V10 derivation]",
             "exec", dont_inherit=True), globals())
_retained_capture = capture
_retained_reference_admission = reference_admission
_retained_candidate_admission = candidate_admission


def phase_source(root):
    derived_source("worker", root)
    return launcher("worker")


def capture(root, role):
    result = _retained_capture(root, role)
    for name in ("worker", "package", "qualify"):
        require(read(root, PLATFORM + name + ".py") == launcher(name), "V11 launcher drift: " + name)
    result["v11_derived_sources"] = {name: identity(derived_source(name, root)) for name in RETAINED_FILES}
    return result


def current_graph(root):
    root = Path(root).resolve(strict=True)
    head = original.snapshot.git(root, "rev-parse", "HEAD").decode().strip()
    reader = compat.load_reader(root, head)
    admitted, authority = reader.producer_graph(root, head)
    require(admitted["schema"] == GRAPH_SCHEMA, "Worker V11 requires its exact V41 graph")
    compat.require_authority(root, admitted, authority)
    return admitted, authority


def require_current_inputs(prepared):
    selected = compat.input_profile(prepared)
    require(selected["input_schema"] == INPUT_SCHEMA
            and prepared["producer_graph"]["schema"] == GRAPH_SCHEMA,
            "Worker V11 requires its exact V7/V41 input pair")
    compat.metadata_profile(prepared["producer_graph"], prepared["producer_metadata"])
    return selected


def portability_relation(root, donor):
    actual, historical = read(root, INVENTORY), read(donor, INVENTORY)
    require(identity(actual) == CURRENT_INVENTORY, "The V11 current portability identity changed")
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


def bind_current_worker(root, donor):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    old = original.bind_original_worker(donor)
    paths = ("trillionnium/crates/trnm-worker-agent/", "trillionnium/crates/trnm-types/")
    expected = {name: row for name, row in old["git_entries"].items() if name.startswith(paths)}
    actual = {name: row for name, row in original.snapshot.tree_entries(root).items() if name.startswith(paths)}
    require(expected and actual == expected, "Complete original Worker/types source and test roster changed")
    admitted, _ = current_graph(root)
    return {"schema": "trnm.worker-current-v41-original-source-binding.v11",
            "original_donor_binding": old, "unchanged_worker_and_types_entries": expected,
            "current_cargo_graph": admitted, "current_graph_relabelled_as_historical": False}


def producer_for(root, current):
    if current["context"]["role"] == "reference":
        return Path(root).resolve(strict=True)
    package = graph.read(Path(root) / transform.ARTIFACT_ROOT / "manifest.json")
    producer = Path(package["producer"]["root"]).resolve(strict=True)
    require(original.snapshot.context(producer, "reference") == package["producer"],
            "Candidate's actual V41 producer changed")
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
            require(observed == wanted, "Current Cargo bytes differ from exact V41 admission: " + name)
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
    result["current_portability_relation"] = portability_relation(root, donor)
    return result


def candidate_admission(root, donor):
    result = _retained_candidate_admission(root, donor)
    package = graph.read(Path(root) / transform.ARTIFACT_ROOT / "manifest.json")
    producer = Path(package["producer"]["root"])
    require(package["current_producer_graph"] == current_graph(producer)[0]
            and package["current_portability_relation"] == portability_relation(root, donor),
            "Candidate's V41 graph or portability relation changed")
    result["current_producer_graph"] = package["current_producer_graph"]
    return result


def package_sources(admission, core, frozen):
    snapshot = admission["current_snapshot"]
    names = set(admission["sources"]) | set(OWN_FILES) | {SHARED} | set(core_source_names(core))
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
            and len(data["payload_hex"]) == transform.SOURCE_COUNT
            and set(data["originals"]) == set(transform.ORIGINALS), "Original transform domain differs")
    for name, wanted in data["sources"].items():
        graph.canonical(name)
        require(historical["sources"].get(name) == wanted and identity(read(donor, name)) == wanted,
                "Original transform consumed an unbound donor input: " + name)
    payload = {}
    for name, encoded in data["payload_hex"].items():
        graph.canonical(name)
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
    record = {"schema": "trnm.worker-donor-transform-observation.v11", "status": "FAIL",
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
    require(receipt["schema"] == "trnm.worker-donor-transform-observation.v11"
            and receipt["status"] == "PASS" and receipt["exit_code"] == 0
            and receipt["timed_out"] is False and receipt["timeout_seconds"] == 60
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


def project_worker_selection(metadata, root, role):
    require(role in COUNTS, "Unknown Worker metadata role")
    result = copy.deepcopy(metadata)
    if role == "reference":
        return result
    packages = [p for p in result["packages"] if p["name"] == "trnm-worker-agent" and p["source"] is None]
    require(len(packages) == 1, "Actual Worker metadata package is ambiguous")
    worker = packages[0]
    for feature in ("worker-private-submission-candidate", transform.FEATURE):
        require(worker["features"].pop(feature, None) == [], "Selected Worker feature declaration differs")
    target = {"kind": ["lib"], "crate_types": ["lib"], "name": "trnm_worker_private_submission_v6",
              "src_path": str(Path(root) / transform.WORKER / "src/private_submission_v6.rs"),
              "edition": "2021", "doc": True, "doctest": False, "test": False}
    require(worker["targets"].count(target) == 1, "Selected Worker library target differs")
    worker["targets"].remove(target)
    for name in ("hex", "sha2"):
        regular = [d for d in worker["dependencies"] if d["name"] == name and d["kind"] is None]
        require(len(regular) == 1, "Original Worker dependency is ambiguous")
        added = {**regular[0], "kind": "build"}
        require(worker["dependencies"].count(added) == 1, "Selected build dependency differs")
        worker["dependencies"].remove(added)
    nodes = [n for n in result["resolve"]["nodes"] if n["id"] == worker["id"]]
    require(len(nodes) == 1 and nodes[0]["features"] == [transform.FEATURE], "Selected resolved Worker features differ")
    node = nodes[0]
    node["features"] = []
    for name in ("hex", "sha2"):
        edges = [d for d in node["deps"] if d["name"] == name]
        require(len(edges) == 1 and len(edges[0]["dep_kinds"]) == 2
                and {json.dumps(k, sort_keys=True) for k in edges[0]["dep_kinds"]} == {
                    json.dumps({"kind": None, "target": None}, sort_keys=True),
                    json.dumps({"kind": "build", "target": None}, sort_keys=True)},
                "Selected resolved build edge differs")
        edges[0]["dep_kinds"].remove({"kind": "build", "target": None})
    return result


def rebase_metadata(value, old, new):
    if isinstance(value, dict):
        return {key: rebase_metadata(item, old, new) for key, item in value.items()}
    if isinstance(value, list):
        return [rebase_metadata(item, old, new) for item in value]
    if isinstance(value, str):
        for prefix, replacement in ((str(old), str(new)), ("path+" + old.as_uri(), "path+" + new.as_uri())):
            if value == prefix or value.startswith(prefix + "/"):
                return replacement + value[len(prefix):]
    return value


def validate_worker_metadata(root, role, donor, metadata, env, output):
    root = Path(root).resolve(strict=True)
    require(metadata["workspace_root"] == str(root / "trillionnium"), "Actual Worker metadata has a foreign root")
    if role == "reference":
        producer = root
    else:
        package = graph.read(root / transform.ARTIFACT_ROOT / "manifest.json")
        producer = Path(package["producer"]["root"]).resolve(strict=True)
        require(original.snapshot.context(producer, "reference") == package["producer"], "Current producer changed")
    admitted, authority = current_graph(producer)
    projected = rebase_metadata(project_worker_selection(metadata, root, role), root, producer)
    checked = authority.validate_metadata(producer, admitted, projected, env["CARGO_HOME"])
    compat.metadata_profile(admitted, checked)
    command_root = Path(output) / "commands/locked-workspace-metadata"
    require(graph.read(command_root / "stdout.raw") == metadata, "Actual metadata output and supplied value differ")
    record = {"schema": "trnm.worker-current-v41-metadata.v11", "role": role,
              "actual_metadata": graph.identity(command_root / "stdout.raw"),
              "actual_command": graph.identity(command_root / "command.json"),
              "producer_graph": admitted, "projected_default_metadata": checked,
              "projection": "only the two declared Worker features, one library target and two existing build edges",
              "candidate_projection_claimed_as_default_execution": False,
              "native_runtime_qualified": False}
    save(Path(output) / "current-v41-metadata.json", record)
    return record
