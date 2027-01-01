#!/usr/bin/env python3
"""Complete current source admission over the genuine frozen public V65 epoch."""
from __future__ import annotations
import ast
import importlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback

import hia_current_cargo_graph_v48_oracle_observed_v1 as retained_current
import hia_oracle_observed_relation_v1 as oracle
import hia_oracle_public_v65_relation_v1 as relation

SELF = relation.GRAPH
SCHEMA = "trnm.generation-current-producer-graph.v65-oracle-observed-v1"
METADATA_SCHEMA = "trnm.generation-current-metadata.v65-oracle-observed-v1"
PUBLIC_READER = "scripts/ci/hia_exact_ci_graph_v65.py"
PUBLIC_READER_PIN = {"bytes": 37942, "sha256": "9aab3d7ef720cc6e488b8894b6a2bf76de3c7ee0eaa659ffd3cc181e127b0526"}
PUBLIC_ROOT_ENV = "HIA_ORACLE_V65_RETAINED_ROOT"
EVIDENCE_ROOT_ENV = "HIA_ORACLE_V65_EVIDENCE_ROOT"
ORACLE_COUNTS = {"id": 31, "policy": 23, "snapshot_guards": 32, "deviation": 37, "observed_outcome": 51}
need, identity, canonical = relation.need, relation.identity, relation.canonical
physical, read = retained_current.physical, retained_current.read
source_identity, git = retained_current.source_identity, retained_current.git
git_snapshot, tree_rows = retained_current.git_snapshot, retained_current.tree_rows
capture_sources, bind_sources = retained_current.capture_sources, retained_current.bind_sources

PUBLIC_PROGRAM = """import json,sys
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(sys.argv[1])
sys.path[:0]=[str(root/'scripts/ci'),str(root)]
import hia_exact_ci_graph_v65 as public
assert Path(public.__file__).resolve(strict=True)==root/public.SELF
doc,graphs,binding=public.admit(root,sys.argv[2])
assert binding['head']==sys.argv[2]
value={'schema':'trnm.original-public-v65-cold-admission.v1',
       'binding':binding,'authority':public.identity(public.canonical(doc)),
       'graphs':{k:public.identity(public.canonical(v)) for k,v in graphs.items()},
       'physical_sources':public._snapshot(root,public.flatten(doc['source_maps']['current']),doc['source_modes']['current']),
       'physical_runners':public._runner_sources(root,include_authority=True)[2]}
with Path(sys.argv[3]).open('xb') as stream:
    stream.write((json.dumps(value,indent=2,sort_keys=True)+'\\n').encode())
print('PASS_ORIGINAL_PUBLIC_V65_SOURCE_ADMISSION_NOT_NEW_METADATA_OR_NATIVE')
"""


def backends(root):
    root = Path(root).resolve(strict=True)
    need(Path(__file__).resolve(strict=True) == root / SELF
         and Path(relation.__file__).resolve(strict=True) == root / relation.SELF
         and Path(oracle.__file__).resolve(strict=True) == root / oracle.SELF
         and Path(retained_current.__file__).resolve(strict=True) == root / oracle.GRAPH,
         "current or retained reader belongs to another checkout")
    return retained_current.backends(root)


def module(root, name):
    value = importlib.import_module(name)
    relative = name.replace(".", "/") + ".py"
    need(Path(value.__file__).resolve(strict=True) == root / relative,
         "native producer or source reader belongs to another checkout: " + name)
    return value


def native_modules(root):
    mempool = module(root, "hia.tests.mempool_typed_phases_current_scope_v2")
    worker = module(root, "hia.platform.worker_subreaper_current_v3.source_contract")
    publisher = module(root, relation.WORKER_MODULE)
    producers = {name: module(root, "hia.platform.oracle_" + name + "_consumer_v1.publish")
                 for name in ORACLE_COUNTS}
    return mempool, worker, publisher, producers


def loaded_paths(root):
    names = set()
    for value in tuple(sys.modules.values()):
        path = getattr(value, "__file__", None)
        if not path:
            continue
        path = Path(path).resolve(strict=True)
        if path.is_relative_to(root):
            need(path.suffix == ".py", "loaded local source is not explicit Python source: " + str(path))
            names.add(path.relative_to(root).as_posix())
    return names


def declared_closure(root, legacy, production_names):
    names = retained_current.declared_closure(root, legacy, set(production_names))
    names |= set(relation.IMPLEMENTATION_PATHS) | {relation.PUBLIC_AUTHORITY, relation.PUBLIC_ARCHIVE}
    names |= loaded_paths(root)
    pending = set(names)
    while pending:
        name = pending.pop()
        if not name.endswith(".py"):
            continue
        raw, _ = read(root / name)
        package = Path(name).with_suffix("").parts[:-1]
        for node in ast.walk(ast.parse(raw, filename=name)):
            imports = []
            if isinstance(node, ast.Import):
                imports = [row.name.split(".") for row in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level <= len(package):
                    base = list(package[:len(package) - node.level + 1])
                    imports = [base + (node.module.split(".") if node.module else [])]
                elif not node.level and node.module:
                    imports = [node.module.split(".")]
            for parts in imports:
                if not parts:
                    continue
                if parts[0].startswith("hia_") and len(parts) == 1:
                    candidates = ["scripts/ci/" + parts[0] + ".py"]
                elif parts[0] == "hia":
                    stem = "/".join(parts)
                    candidates = [stem + ".py", stem + "/__init__.py"]
                    candidates += ["/".join(parts[:end]) + "/__init__.py" for end in range(1, len(parts))]
                else:
                    continue
                for candidate in candidates:
                    path = root / candidate
                    if path.exists() and candidate not in names:
                        read(path)
                        names.add(candidate)
                        pending.add(candidate)
    need(set(relation.IMPLEMENTATION_PATHS) <= names and len(relation.IMPLEMENTATION_PATHS) == 5,
         "complete new implementation source closure differs")
    return names


def frozen_oracle(root, sources):
    entries = tree_rows(root, relation.ORACLE_HEAD, set(relation.FROZEN_ORACLE))
    for name, expected in relation.FROZEN_ORACLE.items():
        need(sources[name]["identity"] == {key: expected[key] for key in ("bytes", "sha256", "git_blob")}
             and stat.S_IMODE(sources[name]["physical"][2]) == 0o644
             and entries[name] == ("100644", "blob", expected["git_blob"]),
             "frozen original Oracle reader or authority differs: " + name)
        need(source_identity(git(root, "cat-file", "blob", expected["git_blob"]))
             == sources[name]["identity"], "genuine frozen Oracle full blob differs: " + name)
    return entries


def original_graphs(root):
    authority_raw, _ = read(root / relation.PUBLIC_AUTHORITY)
    archive_raw, _ = read(root / relation.PUBLIC_ARCHIVE)
    public, public_graphs = relation.public_inputs(authority_raw, archive_raw)
    oracle_doc = oracle.load_relation(read(root / oracle.RELATION)[0])
    old = oracle.read_retained_graphs(read(root / oracle.ARCHIVE)[0], oracle_doc)
    expected = relation.expected_graphs(old, oracle_doc, public_graphs)
    explicit = relation.expected_explicit_graphs(expected)
    return public, public_graphs, oracle_doc, expected, explicit


def public_root(root):
    value = os.environ.get(PUBLIC_ROOT_ENV)
    need(type(value) is str and value, "explicit genuine public retained checkout is required")
    path = Path(value)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not path.is_relative_to(root) and not root.is_relative_to(path),
         "public retained checkout must be canonical and independent")
    return path


def evidence_root(root, public):
    value = os.environ.get(EVIDENCE_ROOT_ENV)
    need(type(value) is str and value, "explicit external cold-admission evidence root is required")
    path = Path(value)
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir()
         and not path.is_relative_to(root) and not root.is_relative_to(path)
         and not path.is_relative_to(public) and not public.is_relative_to(path),
         "cold-admission evidence is not canonical and independent")
    return path


def save(directory, name, value):
    path = directory / name
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path, limit=4 << 20)[0] == raw, "cold-admission evidence write differs")
    return identity(raw)


def cold_public_admission(root, public, doc, graphs):
    base = evidence_root(root, public)
    directory = Path(tempfile.mkdtemp(prefix="original-v65-", dir=base))
    need(directory.resolve(strict=True) == directory, "aliased cold-admission directory")
    before = git_snapshot(public, relation.PUBLIC_HEAD)
    need(before["tree"] == relation.PUBLIC_TREE
         and identity(read(public / PUBLIC_READER)[0]) == PUBLIC_READER_PIN,
         "genuine complete public reader/head/tree differs")
    original = read(public / PUBLIC_READER)[1]
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_") and key not in (
               "PYTHONHOME", "PYTHONPATH", "PYTHONOPTIMIZE", "LD_PRELOAD", "LD_LIBRARY_PATH")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(public / "scripts/ci") + os.pathsep + str(public),
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0",
               GIT_TERMINAL_PROMPT="0")
    destination = directory / "original-binding.json"
    argv = [sys.executable, "-B", "-c", PUBLIC_PROGRAM, str(public), relation.PUBLIC_HEAD, str(destination)]
    request = {"argv": argv, "cwd": str(public), "timeout_seconds": 900,
               "public_root": str(public), "public_head": relation.PUBLIC_HEAD,
               "public_tree": relation.PUBLIC_TREE, "reader_before": original}
    save(directory, "request.json", request)
    command = {**request, "returncode": None, "timed_out": False}
    started = time.monotonic()
    process = None
    primary = None
    try:
        with (directory / "stdout.raw").open("xb") as out, (directory / "stderr.raw").open("xb") as err:
            process = subprocess.Popen(argv, cwd=public, env=env, stdout=out, stderr=err,
                                       start_new_session=True)
            try:
                command["returncode"] = process.wait(timeout=900)
            except subprocess.TimeoutExpired:
                command["timed_out"] = True
                os.killpg(process.pid, signal.SIGKILL)
                command["returncode"] = process.wait(timeout=10)
    except BaseException as error:
        primary = error
        command["error"] = traceback.format_exc()
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)
        command["seconds"] = time.monotonic() - started
        try:
            for stream in ("stdout", "stderr"):
                if (directory / (stream + ".raw")).exists():
                    command[stream] = read(directory / (stream + ".raw"), limit=16 << 20)[1]
            save(directory, "command.json", command)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("cold-admission evidence cleanup failed: " + repr(error))
    if primary is not None:
        raise primary
    need(command["returncode"] == 0 and command["timed_out"] is False,
         "original complete public V65 admission failed; original streams retained at " + str(directory))
    raw, state = read(destination, limit=4 << 20)
    value = relation.strict_json(raw)
    need(type(value) is dict and set(value) == {"schema", "binding", "authority", "graphs", "physical_sources", "physical_runners"}
         and value["schema"] == "trnm.original-public-v65-cold-admission.v1"
         and value["authority"] == identity(canonical(doc))
         and value["graphs"] == {key: identity(canonical(graph)) for key, graph in graphs.items()}
         and value["binding"]["head"] == relation.PUBLIC_HEAD
         and value["binding"]["tree"] == relation.PUBLIC_TREE
         and value["binding"]["source_maps"] == doc["source_maps"]
         and value["binding"]["source_modes"] == doc["source_modes"]
         and value["binding"]["native_input_roster"] == doc["native_input_roster"]
         and set(value["physical_sources"]) == set(relation.flatten(doc["source_maps"]["current"]))
         and set(value["physical_runners"]) == set(value["binding"]["authority_sources"]),
         "original cold public admission returned another authority or source domain")
    need(git_snapshot(public, relation.PUBLIC_HEAD) == before
         and read(public / PUBLIC_READER)[1] == original and read(destination, limit=4 << 20)[1] == state,
         "genuine public reader/Git or cold-admission evidence interval changed")
    return {"public_head": relation.PUBLIC_HEAD, "public_tree": relation.PUBLIC_TREE,
            "original_reader": PUBLIC_READER_PIN, "original_binding": identity(canonical(value)),
            "complete_public_git": before,
            "public_current_source_count": 841, "complete_original_cold_admission_performed": True,
            **relation.SCOPE}


def source_transformations(root, public, public_doc, oracle_doc, doc):
    old_registry = oracle_doc["oracle_existing_changes"][relation.REGISTRY]
    public_registry = relation.flatten(public_doc["source_maps"]["current"])[relation.REGISTRY]
    public_raw = read(public / relation.REGISTRY)[0]
    need(source_identity(public_raw) == public_registry, "genuine public registry bytes differ")
    old_rows = tree_rows(root, retained_current.BEFORE, {relation.REGISTRY})
    oracle_rows = tree_rows(root, relation.ORACLE_HEAD, {relation.REGISTRY})
    need(old_rows[relation.REGISTRY] == ("100644", "blob", old_registry["before"]["git_blob"])
         and oracle_rows[relation.REGISTRY] == ("100644", "blob", old_registry["after"]["git_blob"]),
         "genuine Oracle registry preimage/successor differs")
    before_raw = git(root, "cat-file", "blob", old_registry["before"]["git_blob"])
    oracle_raw = git(root, "cat-file", "blob", old_registry["after"]["git_blob"])
    need(source_identity(before_raw) == old_registry["before"]
         and source_identity(oracle_raw) == old_registry["after"],
         "complete genuine Oracle registry objects differ")
    current_raw = read(root / relation.REGISTRY)[0]
    merged = relation.merged_registry(public_raw, before_raw, oracle_raw)
    need(relation.strict_json(current_raw) == merged
         and source_identity(current_raw) == doc["overrides"][relation.REGISTRY]["after"],
         "current complete registry is not the exact reviewed public/Oracle combination")
    old_sha, new_sha = old_registry["after"]["sha256"], source_identity(current_raw)["sha256"]
    builder_rows = tree_rows(root, relation.ORACLE_HEAD, set(relation.BUILDERS))
    result = {}
    for name in sorted(relation.BUILDERS):
        change = doc["overrides"][name]
        need(builder_rows[name] == ("100644", "blob", change["before"]["git_blob"]),
             "original Oracle builder object differs: " + name)
        old_raw = git(root, "cat-file", "blob", change["before"]["git_blob"])
        new_raw = read(root / name)[0]
        need(source_identity(old_raw) == change["before"] and source_identity(new_raw) == change["after"]
             and old_raw.count(old_sha.encode()) == 1 and new_raw.count(new_sha.encode()) == 1
             and new_raw == old_raw.replace(old_sha.encode(), new_sha.encode()),
             "builder change exceeds its single actual migration pin: " + name)
        for raw, digest in ((old_raw, old_sha), (new_raw, new_sha)):
            need(sum(isinstance(node, ast.Constant) and node.value == digest
                     for node in ast.walk(ast.parse(raw, filename=name))) == 1,
                 "builder source change is not one complete literal: " + name)
        result[name] = {"before": change["before"], "after": change["after"],
                        "complete_single_literal_inverse_passed": True}
    public_route = read(public / relation.WORKER_ROUTE)[0]
    route_row = relation.flatten(public_doc["source_maps"]["current"])[relation.WORKER_ROUTE]
    route_after = read(root / relation.WORKER_ROUTE)[0]
    need(source_identity(public_route) == route_row
         and route_after == relation.worker_route_successor(public_route)
         and source_identity(route_after) == doc["overrides"][relation.WORKER_ROUTE]["after"],
         "current complete Worker route exceeds the exact original import change")
    return {"worker_route": {"before": route_row, "after": source_identity(route_after),
                             "complete_single_import_inverse_passed": True},
            "registry": {"public": public_registry, "oracle_before": old_registry["before"],
                         "oracle_after": old_registry["after"], "current": source_identity(current_raw),
                         "complete_json_relation_passed": True},
            "builders": result}


def native_admission(root, head, modules, doc, public, captured):
    mempool, worker, publisher, producers = modules
    mempool.verify(root)
    mempool_rows = mempool.publication(root)
    need(set(mempool_rows) == set(public["native_input_roster"]["mempool_typed_current_v2"])
         and len(mempool_rows) == 96 and set(mempool_rows) <= set(captured),
         "complete current Mempool input roster differs")
    worker.verify(root)
    worker_rows = worker.capture(root)
    need(set(worker.SOURCES) == set(worker_rows) == set(doc["native_successor"]["roster"])
         and set(worker_rows) <= set(captured)
         and sorted(publisher.OUTPUTS) == doc["native_successor"]["outputs"],
         "complete current Worker successor source/publication roster differs")
    publisher.verify_candidate(root)
    worker_publication = publisher.verify_existing(root, head)
    oracle_readers = {}
    for family, producer in producers.items():
        value = producer.verify_existing()
        need(len(value["sources"]) == ORACLE_COUNTS[family] and len(value["outputs"]) == 2
             and set(value["sources"]) <= set(captured) and set(value["outputs"]) <= set(captured),
             "complete current original Oracle source/publication roster differs: " + family)
        oracle_readers[family] = value
    return {"mempool": identity(canonical(mempool_rows)),
            "worker": identity(canonical(worker_rows)),
            "worker_publication": identity(canonical(worker_publication)),
            "oracle": {family: identity(canonical(value)) for family, value in oracle_readers.items()},
            "complete_current_original_readers_passed": True, **relation.SCOPE}


def admit(root, expected_head):
    root = Path(root).resolve(strict=True)
    git_before = git_snapshot(root, expected_head)
    legacy = backends(root)
    public = public_root(root)
    doc_raw, _ = read(root / relation.RELATION)
    doc = relation.load_relation(doc_raw)
    public_doc, public_graphs, oracle_doc, expected, explicit = original_graphs(root)
    maps, modes = relation.validate_source_maps(doc, public_doc, oracle_doc)
    relation.validate_expected_graph_identities(doc, expected, explicit)
    production = relation.flatten(maps)
    modules = native_modules(root)
    names = declared_closure(root, legacy, set(production))
    before = capture_sources(root, names)
    tree_before = bind_sources(root, expected_head, before)
    need(before[relation.RELATION]["identity"] == source_identity(doc_raw),
         "relation changed before current source capture")
    for name, value in production.items():
        need(before[name]["identity"] == value
             and stat.S_IMODE(before[name]["physical"][2]) == modes[name],
             "current production source bytes or full mode differ: " + name)
    need(all(stat.S_IMODE(before[name]["physical"][2]) == 0o644
             for name in relation.IMPLEMENTATION_PATHS), "new reader full source mode differs")
    frozen = frozen_oracle(root, before)
    retained = retained_current.retained_source_preimages(root, oracle_doc, expected_head)
    for anchor in (relation.PUBLIC_HEAD, relation.ORACLE_HEAD, relation.R4_HEAD):
        git(root, "merge-base", "--is-ancestor", anchor, expected_head)
    transformed = source_transformations(root, public, public_doc, oracle_doc, doc)
    cold = cold_public_admission(root, public, public_doc, public_graphs)
    native = native_admission(root, expected_head, modules, doc, public_doc, before)
    loaded = loaded_paths(root)
    need(loaded <= names, "a loaded current module escaped the complete source closure")
    retained_current.loaded_sources(root, legacy, before)
    after = capture_sources(root, names)
    need(after == before and bind_sources(root, expected_head, after) == tree_before
         and frozen_oracle(root, after) == frozen
         and retained_current.retained_source_preimages(root, oracle_doc, expected_head) == retained
         and source_transformations(root, public, public_doc, oracle_doc, doc) == transformed
         and git_snapshot(root, expected_head) == git_before,
         "complete current source, genuine object or Git interval changed")
    return {"schema": SCHEMA, "producer_head": expected_head, "producer_tree": git_before["tree"],
            "source_maps": maps, "source_modes": modes, "production_source_count": len(production),
            "implementation_source_paths": list(relation.IMPLEMENTATION_PATHS),
            "complete_source_count": len(before), "complete_source_capture": before,
            "complete_current_git": git_before, "complete_current_git_entries": tree_before,
            "historical_source_binding": retained, "original_public_v65_admission": cold,
            "current_source_transformations": transformed, "current_native_readers": native,
            "relation": {"path": relation.RELATION, **identity(doc_raw)},
            "current_graph_identities": {key: identity(canonical(value)) for key, value in expected.items()},
            "explicit_oracle_graph_identities": {key: identity(canonical(value)) for key, value in explicit.items()},
            "current_graph_summaries": {key: legacy.observed.summary(value) for key, value in expected.items()},
            "actual_current_metadata_required": True, **relation.SCOPE}

def validate_metadata_set(root, graph, metadata, cargo_home, *, explicit_metadata=None):
    """Accept twenty actual complete graphs, optionally all sixteen new selections."""
    root = Path(root).resolve(strict=True)
    cargo_home = Path(cargo_home)
    need(cargo_home.is_absolute() and cargo_home.resolve(strict=True) == cargo_home,
         "actual Cargo home is not canonical")
    need(type(graph) is dict and graph.get("schema") == SCHEMA
         and set(metadata) == relation.TWENTY,
         "actual complete twenty-graph metadata roster differs")
    legacy = backends(root)
    doc = relation.load_relation(read(root / relation.RELATION)[0])
    _, _, _, expected, expected_explicit = original_graphs(root)
    relation.validate_expected_graph_identities(doc, expected, expected_explicit)
    actual = {}
    for key in sorted(relation.TWENTY):
        raw = metadata[key]
        legacy.require_unique_metadata_entries(raw)
        workspace = root / ("tests/fuzz" if key.startswith("fuzz_") else "trillionnium")
        normalized = (legacy.observed.core.previous.normalize_fuzz(raw, root, cargo_home)
                      if key.startswith("fuzz_") else
                      legacy.observed.core.v49.normalize(raw, workspace, cargo_home))
        actual[key] = relation.compare_normalized(normalized, expected, key)
    explicit = {}
    if explicit_metadata is not None:
        need(set(explicit_metadata) == relation.PAIRS, "complete explicit sixteen roster differs")
        for label in sorted(relation.PAIRS):
            raw = explicit_metadata[label]
            legacy.require_unique_metadata_entries(raw)
            normalized = legacy.observed.core.v49.normalize(raw, root / "trillionnium", cargo_home)
            explicit[label] = relation.compare_normalized(normalized, expected_explicit, label)
    # Both full source captures invoke the real original cold authority. The
    # metadata comparison itself never returns an admitted receipt on its own.
    need(graph == admit(root, graph.get("producer_head")),
         "actual metadata belongs to another complete committed source capture")
    need(graph == admit(root, graph.get("producer_head")),
         "complete current source and historical policy replay interval changed")
    return {"schema": METADATA_SCHEMA, "producer_head": graph["producer_head"],
            "complete_graphs": actual, "complete_explicit_graphs": explicit,
            "original_metadata_command_count": 20, "explicit_metadata_command_count": len(explicit),
            "complete_current_source_bound": True, "complete_metadata_comparison_pass": True,
            "actual_command_evidence_required": True, "metadata_execution_qualified": False,
            "historical_native_qualifies_current": False, "native_execution_qualified": False,
            "production_activation": False}


def validate_metadata(root, graph, metadata, cargo_home):
    """Single-default adapter; does not imply the complete twenty-command gate."""
    root = Path(root).resolve(strict=True)
    cargo_home = Path(cargo_home)
    need(cargo_home.is_absolute() and cargo_home.resolve(strict=True) == cargo_home,
         "actual Cargo home is not canonical")
    legacy = backends(root)
    legacy.require_unique_metadata_entries(metadata)
    doc = relation.load_relation(read(root / relation.RELATION)[0])
    _, _, _, expected, expected_explicit = original_graphs(root)
    relation.validate_expected_graph_identities(doc, expected, expected_explicit)
    normalized = legacy.observed.core.v49.normalize(metadata, root / "trillionnium", Path(cargo_home))
    pin = relation.compare_normalized(normalized, expected, "workspace_default")
    need(graph == admit(root, graph.get("producer_head")), "default metadata source capture differs")
    need(graph == admit(root, graph.get("producer_head")), "default metadata source interval differs")
    return {"schema": METADATA_SCHEMA, "producer_head": graph["producer_head"],
            "normalized_graph": pin, "complete_twenty_qualified": False,
            "native_execution_qualified": False, "production_activation": False}
