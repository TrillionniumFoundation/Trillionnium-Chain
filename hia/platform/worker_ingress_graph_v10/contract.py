"""Admit current Worker sources separately from the genuine frozen HIA donor."""
from pathlib import Path
import hashlib

from hia.platform.release_unsigned_full_v2 import contract as graph
from hia.platform.worker_ingress_consumer_v9 import contract as retained
from hia.platform.worker_ingress_consumer_v9 import native, transform

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_graph_v10/"
OWN_FILES = tuple(OWN + name for name in
                  ("contract.py", "package.py", "worker.py", "qualify.py", "README.md"))
V9 = "hia/platform/worker_ingress_consumer_v9/"
DONOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
SCHEMA = "trnm.worker-current-component-graph-source-pair-qualification.v10"
PACKAGE_SCHEMA = "trnm.worker-current-component-graph-package.v10"
original = retained.original
require, identity, read, save = (original.require, original.identity,
                                original.read_source, original.save)
read_source = read
COUNTS, SUITES, ROLES = retained.COUNTS, retained.SUITES, retained.ROLES
DEADLINES, RUST_NEEDED = retained.DEADLINES, retained.RUST_NEEDED
native_roster, additions, compare = (retained.native_roster, retained.additions, retained.compare)
GRAPH = "hia/components.json"
SHARED = "hia/platform/release_unsigned_full_v2/contract.py"
PHASE_SHA256 = "acddaf591875af648806c10f933e9a9d96e6c2ee3ffa492bbf84e2717f147be4"
PHASE_EDITS = (
    ("from . import contract as c, transform\nfrom . import native as composed\n",
     "from . import contract as c\nfrom hia.platform.worker_ingress_consumer_v9 import transform\n"),
    ("def inspect(binary, native, data, *, selected):",
     "def inspect(binary, native, data, *, selected, donor, commands):"),
    ("        result = composed.inspect_consumer(binary, native,\n"
     "            expected_needed=c.RUST_NEEDED, expected_runpaths=())",
     "        result = c.inspect_donor_consumer(binary, native, donor, commands)"),
    ('        result["worker_dev"] = inspect(worker, native, data, selected=role == "candidate")\n'
     '        shutil.copyfile(worker, artifacts / "worker-dev")',
     '        shutil.copyfile(worker, artifacts / "worker-dev")\n'
     '        result["worker_dev"] = inspect(worker, native, data, selected=role == "candidate",\n'
     '                                       donor=donor, commands=commands)'),
    ('        result["worker_test_profile"] = inspect(worker, native, data, selected=role == "candidate")\n'
     '        shutil.copyfile(worker, artifacts / "worker-test-profile")',
     '        shutil.copyfile(worker, artifacts / "worker-test-profile")\n'
     '        result["worker_test_profile"] = inspect(worker, native, data, selected=role == "candidate",\n'
     '                                                donor=donor, commands=commands)'),
    ('            inspected = (inspect(binary, native, data, selected=role == "candidate")',
     '            shutil.copyfile(binary, artifacts / name)\n'
     '            inspected = (inspect(binary, native, data, selected=role == "candidate",\n'
     '                                 donor=donor, commands=commands)'),
    ('            shutil.copyfile(binary, artifacts / name)\n'
     '            suites[name] =', '            suites[name] ='),
    ("def qualify(output, target, role, native):",
     "def qualify(output, target, role, native, donor):"),
    ('result["source_admission"] = c.effective_admission(c.ROOT, role)',
     'result["source_admission"] = c.effective_admission(c.ROOT, role, donor)'),
    ('    parser.add_argument("--native", required=True, type=Path)\n',
     '    parser.add_argument("--native", required=True, type=Path)\n'
     '    parser.add_argument("--donor", required=True, type=Path)\n'),
    ("result = qualify(args.output, args.target_dir, args.role, args.native)",
     "result = qualify(args.output, args.target_dir, args.role, args.native, args.donor)"),
    ('c.require(result["source_admission"] == c.effective_admission(c.ROOT, role),',
     'c.require(result["source_admission"] == c.effective_admission(c.ROOT, role, donor),'),
    ("This additive phase retains the original build, registry, runtime and deadline\n"
     "controls while identifying the new sixty-eight-test source composition separately.",
     "This additive phase retains the original build, registry, runtime and deadline\n"
     "controls. The current graph and the genuine frozen HIA donor have distinct source\n"
     "admission; all 68 selected Worker regressions and original suites stay unchanged."),
)


def phase_source(root):
    raw = read(root, V9 + "worker.py")
    require(hashlib.sha256(raw).hexdigest() == PHASE_SHA256,
            "The complete retained Worker phase template changed")
    text = raw.decode()
    for before, after in PHASE_EDITS:
        require(text.count(before) == 1, "Worker phase adaptation is ambiguous")
        text = text.replace(before, after)
    return text.encode()


def capture(root, role):
    root = Path(root).resolve(strict=True)
    result = retained.capture(root, role)
    require(all(name in result["sources"] for name in OWN_FILES),
            "Current-graph qualifier sources are not all committed")
    require(read(root, OWN + "worker.py") == phase_source(root),
            "The new Worker phase changed a retained command, test or deadline")
    result["retained_v9_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = {name: result["sources"][name] for name in OWN_FILES}
    return result


def donor_snapshot(donor):
    donor = Path(donor).resolve(strict=True)
    snapshot = original.capture(donor, "reference")
    require(snapshot["context"]["head"] == DONOR,
            "Use the genuine fixed HIA donor checkout")
    return snapshot


DONOR_INSPECTION_PROGRAM = """from pathlib import Path
import json
import sys
from hia.platform.worker_ingress_consumer_v9 import native
root = Path.cwd().resolve(strict=True)
if (native.ROOT != root
        or Path(native.__file__).resolve() != root / "hia/platform/worker_ingress_consumer_v9/native.py"):
    raise ValueError("Original native inspector has another actual module root")
binary, directory = (Path(value).resolve(strict=True) for value in sys.argv[1:3])
parameters = json.loads(sys.argv[3])
result = native.inspect_consumer(binary, directory,
    expected_needed=tuple(parameters["needed"]), expected_runpaths=tuple(parameters["runpaths"]))
print(json.dumps({"schema": "trnm.worker-retained-native-inspection.v10",
    "root": str(root), "native_module": str(Path(native.__file__).resolve()),
    "binary": str(binary), "native_directory": str(directory), "parameters": parameters,
    "inspection": result}, sort_keys=True, separators=(",", ":"), allow_nan=False))
"""


def inspect_donor_consumer(binary, directory, donor, commands):
    """Inspect the actual candidate ELF with the unchanged donor-bound inspector."""
    import json
    import sys
    binary, directory, donor = (Path(value).resolve(strict=True)
                                for value in (binary, directory, donor))
    before = donor_snapshot(donor)
    manifest_path = directory / "composition.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = graph.read(manifest_path)
    require(manifest["source_inputs"] and all(before["sources"].get(name) == wanted
                for name, wanted in manifest["source_inputs"].items()),
            "Native construction belongs to another actual donor source domain")
    artifact = identity(binary.read_bytes())
    parameters = {"needed": list(RUST_NEEDED), "runpaths": []}
    argv = [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", DONOR_INSPECTION_PROGRAM,
            str(binary), str(directory), json.dumps(parameters, sort_keys=True)]
    process = commands.run("genuine-donor-native-inspection", argv, cwd=donor,
                           env=original.qualification_environment(), timeout=60,
                           succeeds=False, keep_timeout=True)
    command = commands.records[-1]
    evidence = commands.output / command["directory"]
    save(evidence / "donor-before.json", before)
    after = donor_snapshot(donor)
    save(evidence / "donor-after.json", after)
    require(before == after and manifest_path.read_bytes() == manifest_bytes
            and identity(binary.read_bytes()) == artifact,
            "Actual donor, native manifest or candidate ELF changed during inspection")
    require(process.returncode == 0 and not command["timed_out"] and process.stderr == b"",
            "Original donor native inspection failed: " + str(evidence))
    data = original.original.unique_json(process.stdout)
    require(set(data) == {"schema", "root", "native_module", "binary", "native_directory",
                          "parameters", "inspection"}
            and data["schema"] == "trnm.worker-retained-native-inspection.v10"
            and data["root"] == str(donor) and data["native_module"] == str(donor / V9 / "native.py")
            and data["binary"] == str(binary) and data["native_directory"] == str(directory)
            and data["parameters"] == parameters and data["inspection"]["artifact"] == artifact,
            "Original native inspection came from another donor, ELF or parameter domain")
    result = data["inspection"]
    result["donor_inspection"] = {
        "context": before["context"], "native_module": data["native_module"],
        "command_directory": command["directory"], "source_unchanged": True,
        "native_manifest": identity(manifest_bytes), "artifact": artifact,
        "original_inspector_rewritten": False, "source_root_overridden": False,
        "current_graph_relabelled_as_donor": False,
    }
    return result


def graph_relation(root, donor, current, historical):
    root, donor = Path(root), Path(donor)
    require(current["sources"][GRAPH] == graph.identity(root / GRAPH)
            and historical["sources"][GRAPH] == graph.identity(donor / GRAPH)
            == graph.GRAPH_ID, "Actual current or frozen graph identity differs")
    old, new = graph.read(donor / GRAPH), graph.read(root / GRAPH)
    require(isinstance(old, dict) and isinstance(new, dict) and set(old) == set(new)
            and all(graph.canonical_json(old[key]) == graph.canonical_json(new[key])
                    for key in old if key != "includes")
            and isinstance(old["includes"], dict) and isinstance(new["includes"], dict),
            "An original non-include component-graph field changed")
    before, after = old["includes"], new["includes"]
    require(set(before) <= set(after)
            and all(graph.canonical_json(after[name]) == graph.canonical_json(value)
                    for name, value in before.items()),
            "An original include mapping was removed or changed")
    added = {}
    for name in sorted(set(after) - set(before)):
        graph.canonical(name)
        entry = "hia/" + name
        require(entry in current["sources"] and isinstance(after[name], list),
                "An added include entry is not a real bound source")
        dependencies = {}
        for row in after[name]:
            require(isinstance(row, dict) and set(row) == {"source", "functions"}
                    and isinstance(row["functions"], list) and row["functions"],
                    "An added include mapping is malformed")
            dependency = "hia/" + graph.canonical(row["source"])
            require(dependency in current["sources"],
                    "An added include dependency is not a real bound source")
            dependencies[dependency] = current["sources"][dependency]
        added[name] = {"mapping": after[name], "entry": current["sources"][entry],
                       "dependencies": dependencies}
    return {"schema": "trnm.worker-component-graph-extension.v10",
            "historical_graph": historical["sources"][GRAPH],
            "actual_current_graph": current["sources"][GRAPH],
            "all_original_include_mappings_unchanged": True,
            "non_include_fields_unchanged": True, "added_include_mappings": added,
            "producer_graph_replaced": False, "legacy_pin_changed": False,
            "legacy_source_binding_rewritten": False}


def graph_core(root, snapshot, relation):
    root = Path(root).resolve(strict=True)
    require(root == ROOT, "Run the original graph parser in its actual source domain")
    # The unchanged parser binds every added closure and its genuine bytes. Its
    # extra unsigned entry is retained as a separate shared parser control.
    return graph.graph_admission(root, {"producer": snapshot, "relation": relation})


DONOR_CATALOGUE_PROGRAM = """from pathlib import Path
import json
from hia.platform.worker_ingress_consumer_v9 import native, transform
root = Path.cwd().resolve(strict=True)
if (native.ROOT != root
        or Path(native.__file__).resolve() != root / "hia/platform/worker_ingress_consumer_v9/native.py"
        or Path(transform.__file__).resolve() != root / "hia/platform/worker_ingress_consumer_v9/transform.py"):
    raise ValueError("Original source getter has another actual module root")
value = {
    "schema": "trnm.worker-retained-source-catalogue.v10",
    "root": str(root),
    "native_module": str(Path(native.__file__).resolve()),
    "transform_module": str(Path(transform.__file__).resolve()),
    "native_sources": native.sources(),
    "transform_sources": transform.sources(root),
}
print(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False))
"""


def donor_catalogue(donor, historical):
    """Run original frozen source getters in their actual unmodified donor."""
    import subprocess
    import sys
    donor = Path(donor).resolve(strict=True)
    argv = [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", DONOR_CATALOGUE_PROGRAM]
    process = subprocess.run(argv, cwd=donor, env=original.qualification_environment(),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    require(process.returncode == 0 and process.stderr == b"",
            "Original donor source catalogue failed: " + repr(process.returncode)
            + ": " + process.stderr.decode("utf-8", errors="replace"))
    data = original.original.unique_json(process.stdout)
    require(set(data) == {"schema", "root", "native_module", "transform_module",
                          "native_sources", "transform_sources"}
            and data["schema"] == "trnm.worker-retained-source-catalogue.v10"
            and data["root"] == str(donor)
            and data["native_module"] == str(donor / V9 / "native.py")
            and data["transform_module"] == str(donor / V9 / "transform.py"),
            "Source catalogue came from another actual Python module root")
    for field in ("native_sources", "transform_sources"):
        require(isinstance(data[field], dict) and data[field],
                "The genuine donor source catalogue is empty")
        for name, wanted in data[field].items():
            graph.canonical(name)
            require(isinstance(wanted, dict) and set(wanted) == {"bytes", "sha256"}
                    and type(wanted["bytes"]) is int and wanted["bytes"] >= 0
                    and isinstance(wanted["sha256"], str) and len(wanted["sha256"]) == 64
                    and historical["sources"].get(name) == wanted
                    and identity(read(donor, name)) == wanted,
                    "An original getter consumed a source outside the actual donor: " + name)
    return {"command": argv, "cwd": str(donor), "exit_code": process.returncode,
            "stdout": identity(process.stdout), "stderr": identity(process.stderr),
            "catalogue": data, "original_getter_rewritten": False,
            "source_root_overridden": False}


def source_names(root, donor, historical):
    """Obtain original input names from the donor, then read current bytes."""
    root = Path(root).resolve(strict=True)
    require(native.ROOT == ROOT and Path(native.__file__).resolve() == ROOT / V9 / "native.py",
            "Retained native inspector came from a foreign source root")
    frozen = original.manifest(root)
    catalogue = donor_catalogue(donor, historical)
    data = catalogue["catalogue"]
    names = set(frozen["sources"]) | set(data["native_sources"]) | set(data["transform_sources"])
    for name in names:
        graph.canonical(name)
    return sorted(names), catalogue


def frozen_inputs(root, donor, current, historical, *, restored=None):
    root, donor = Path(root), Path(donor)
    frozen = original.manifest(donor)
    require(original.manifest(root) == frozen,
            "The original private manifest, archive or typed binding changed")
    restored = {} if restored is None else restored
    actual, recovered, historical_inputs = {}, {}, {}
    names, catalogue = source_names(root, donor, historical)
    for name in names:
        graph.canonical(name)
        require(name in current["sources"] and name in historical["sources"],
                "A retained Worker input is missing from a genuine source tree: " + name)
        actual[name] = current["sources"][name]
        observed = identity(restored[name]) if name in restored else actual[name]
        expected = historical["sources"][name]
        if name in frozen["sources"]:
            require(expected == frozen["sources"][name],
                    "The genuine donor changed a pinned private input: " + name)
        if name != GRAPH:
            require(observed == expected, "A retained Worker input changed: " + name)
            if name not in restored:
                require(current["git_bindings"][name] == historical["git_bindings"][name],
                        "An unchanged Worker input has another Git identity: " + name)
        recovered[name] = observed
        historical_inputs[name] = expected
    require(set(restored) <= set(actual), "A restored original is outside the retained closure")
    return {"actual_sources": actual, "recovered_original_identities": recovered,
            "historical_sources": historical_inputs, "frozen_manifest": original.MANIFEST_IDENTITY,
            "donor_source_catalogue": catalogue,
            "current_bytes_relabelled_as_original": False}


def reference_admission(root, donor):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    require(root != donor and not root.is_relative_to(donor) and not donor.is_relative_to(root),
            "Use distinct genuine producer and HIA donor directories")
    current, historical = capture(root, "reference"), donor_snapshot(donor)
    # This real legacy admission executes against its unchanged real donor,
    # including the full 435-input pin and original inventory implementation.
    legacy = original.reference_admission(donor)
    retained_inputs = frozen_inputs(root, donor, current, historical)
    relation = graph_relation(root, donor, current, historical)
    worker = original.bind_original_worker(root)
    require(original.snapshot.git(root, "rev-parse", DONOR + "^{tree}").decode().strip()
            == historical["context"]["tree"],
            "Donor is not the actual producer's genuine historical tree")
    return {"schema": SCHEMA, "role": "reference",
            "actual_context": current["context"], "donor_context": historical["context"],
            "sources": retained_inputs["actual_sources"],
            "historical_sources": retained_inputs["historical_sources"],
            "donor_source_catalogue": retained_inputs["donor_source_catalogue"],
            "graph_relation": relation, "frozen_private_admission": legacy,
            "complete_original_worker_binding": worker,
            "original_graph_pin_satisfied_at_genuine_donor": True,
            "original_graph_pin_relabelled_as_current": False,
            "graph_core_admission_owned_by_outer_gate": True,
            "current_snapshot": current, "donor_snapshot": historical}


def core_source_names(core):
    return sorted({name for entry in core["entries"].values() for name in entry["inputs"]})


def package_sources(admission, core):
    snapshot = admission["current_snapshot"]
    names = set(admission["sources"]) | set(OWN_FILES) | {SHARED} | set(core_source_names(core))
    require(435 <= len(names) <= 8192, "Actual selected build-input roster exceeds the retained ABI")
    require(all(name in snapshot["sources"] for name in names),
            "A current build input is not committed")
    for name in names:
        graph.canonical(name)
    sources = {name: snapshot["sources"][name] for name in sorted(names)}
    require(set(sources) & set(transform.preview(ROOT)) == set(transform.ORIGINALS),
            "Build-input and selected-source overlap differs from the seven originals")
    return sources


def candidate_admission(root, donor):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    current, historical = capture(root, "candidate"), donor_snapshot(donor)
    frozen = original.reference_admission(donor)
    name = transform.ARTIFACT_ROOT + "manifest.json"
    data = graph.read(root / name)
    require(data["schema"] == PACKAGE_SCHEMA and data["profile"] == transform.PROFILE_VALUE
            and data["feature"] == transform.FEATURE,
            "The current-graph candidate package identity differs")
    require(data["producer"]["head"]
            == original.snapshot.git(root, "show", "-s", "--format=%P", "HEAD").decode().strip(),
            "Candidate is not a genuine direct child of its package producer")
    require(data["donor"] == historical["context"]
            and data["frozen_private_admission"] == frozen
            and data["original_private_binding_replaced"] is False,
            "Candidate changed the frozen donor source admission")
    require(len(data["candidate_sources"]) == transform.SOURCE_COUNT
            and set(data["overwritten_reference_sources"]) == set(transform.ORIGINALS)
            and set(data["archives"]) == set(data["scripts"]) == set(ROLES),
            "Candidate source/artifact roster changed")
    selected = {key: read(root, key) for key in data["candidate_sources"]}
    restored = transform.inverse(selected, root)
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "The unchanged transform did not recover exactly seven originals")
    for key, raw in restored.items():
        require(identity(raw) == data["sources"][key]
                == data["overwritten_reference_sources"][key]
                == historical["sources"][key], "Candidate inverse differs: " + key)
    effective = {**data["sources"], **data["candidate_sources"]}
    for key, wanted in effective.items():
        graph.canonical(key)
        require(current["sources"].get(key) == wanted and identity(read(root, key)) == wanted,
                "An actual candidate source drifted: " + key)
    inputs = frozen_inputs(root, donor, current, historical, restored=restored)
    require(inputs["historical_sources"] == data["historical_sources"]
            and inputs["donor_source_catalogue"] == data["donor_source_catalogue"],
            "The separately retained historical input map or actual getter changed")
    relation = graph_relation(root, donor, current, historical)
    require(relation == data["graph_relation"], "The actual candidate graph relation differs")
    expected_names = (set(inputs["actual_sources"]) | set(OWN_FILES)
                      | {SHARED} | set(core_source_names(data["graph_core"])))
    require(set(data["sources"]) == expected_names,
            "Candidate changed the complete selected input roster")
    for entry in data["graph_core"]["entries"].values():
        for key, wanted in entry["inputs"].items():
            require(current["sources"].get(key) == wanted and data["sources"].get(key) == wanted,
                    "Candidate changed an original-parser input")
    roster = native_roster(data["native"])
    return {"schema": SCHEMA, "role": "candidate", "actual_context": current["context"],
            "donor_context": historical["context"], "sources": effective,
            "source_count": len(effective), "graph_relation": relation,
            "manifest": identity(read(root, name)), "native_roster": roster,
            "artifacts": {key: identity(read(root, key)) for key in transform.ARTIFACT_NAMES},
            "recovered_original_count": len(restored), "complete_inverse_verified": True,
            "original_private_manifest_unchanged": True,
            "graph_core_admission_owned_by_outer_gate": True,
            "current_bytes_are_inverse_projection": False}


def effective_admission(root, role, donor):
    require(role in COUNTS, "Unknown current-graph Worker phase role")
    if role == "candidate":
        return candidate_admission(root, donor)
    result = reference_admission(root, donor)
    # Full actual snapshots are retained by the phase itself and outer gate.
    return {key: value for key, value in result.items()
            if key not in ("current_snapshot", "donor_snapshot")}


def exact_tools():
    """Read the original two-job Worker toolchain before and after the gate."""
    import os
    import shutil
    import sys
    from hia.platform.auth_delta_candidate import run_signed_h1 as rust_tools
    helper, _ = graph.legacy(ROOT)
    _, build_env, _ = rust_tools.toolchain()
    require(os.environ.get("CARGO_BUILD_JOBS") == build_env["CARGO_BUILD_JOBS"] == "2"
            and os.environ.get("CARGO_NET_OFFLINE") == "true",
            "Use the original two-job offline Worker Cargo environment")
    env = {**helper.environment(), **build_env}
    for name in ("HIA_TOOLCHAIN_ROOT", "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256"):
        require(os.environ.get(name), "Missing actual pinned HIA tool: " + name)
        env[name] = os.environ[name]
    rust_tools.check_cargo_context(ROOT / "trillionnium", env)
    require(env["CARGO_NET_OFFLINE"] == "true"
            and env["HIA_NATIVE_COMPILER_SHA256"] == helper.COMPILER,
            "Original offline/compiler settings changed")
    rustc = Path(env["TRNM_HIA_RUSTC"]).resolve(strict=True)
    tools = {}
    for name in ("rustc", "cargo", "rustdoc", "rustfmt", "clippy-driver", "cargo-clippy"):
        path = rustc.parent / name
        require(path.is_file() and not path.is_symlink(), "Missing genuine Rust tool: " + name)
        tools[name] = {"path": str(path), **graph.identity(path)}
    for name in ("cc", "ld", "ar", "objcopy", "readelf", "nm"):
        path = Path(shutil.which(name, path=env["PATH"]) or "").resolve(strict=True)
        tools[name] = {"path": str(path), **graph.identity(path)}
    python = Path(sys.executable).resolve(strict=True)
    tools["python"] = {"path": str(python), **graph.identity(python)}
    tools["hia_compiler"] = {"path": env["HIA_NATIVE_COMPILER"],
                             **graph.identity(env["HIA_NATIVE_COMPILER"])}
    require({key: tools["hia_compiler"][key] for key in ("bytes", "sha256")}
            == {"bytes": 673903, "sha256": helper.COMPILER}, "HIA compiler changed")
    return {"schema": "trnm.worker-current-graph-exact-tools.v10", "tools": tools,
            "hepta": helper.hepta_snapshot(Path(env["HIA_TOOLCHAIN_ROOT"])),
            "rust_commit": helper.RUST, "original_cargo_build_jobs": 2,
            "cargo_net_offline": True, "original_worker_toolchain_policy_unchanged": True,
            "exact_compiler_rebuilt_this_driver": False,
            "full_upstream_cold_qualification_executed": False}
