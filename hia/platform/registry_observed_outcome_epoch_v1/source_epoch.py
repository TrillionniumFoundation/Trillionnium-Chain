"""One exact registry source transition; retained guards execute in a separate view."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/registry_observed_outcome_epoch_v1/"
SELF = HERE + "source_epoch.py"
DATA = HERE + "source-epoch.json"
DOC = HERE + "CONTRACT.md"
CONTROLS = HERE + "source_epoch_controls.py"
REGISTRY = "hia/components.json"
ORIGIN = "hia/platform/worker_subreaper_current_v3/source-epoch.json"
LEGACY_READER = "hia/platform/worker_registry_current_v1/source_history.py"
LEGACY_DATA = "hia/platform/worker_registry_current_v1/source-transition-v2.json"
DATA_BYTES = 3770
DATA_SHA256 = "0a9f3bbc89f26a4b2bcd27a897bb1ab275b5b942e64c9ee2bc38a61a4636f721"
SOURCES = tuple(sorted((SELF, DATA, DOC, CONTROLS, REGISTRY, ORIGIN, LEGACY_READER, LEGACY_DATA)))
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
          "st_size", "st_mtime_ns", "st_ctime_ns")
LOADED = Path(__file__).read_bytes()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    need(type(raw) is bytes, "complete bytes required")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def exact_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def bad_constant(value):
        raise ValueError("non-finite JSON value: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad_constant)


def _name(value):
    need(type(value) is str and value and "\\" not in value and "\0" not in value
         and "\n" not in value and "\r" not in value, "invalid relative source name")
    path = PurePosixPath(value)
    need(not path.is_absolute() and str(path) == value
         and all(part not in ("", ".", "..", ".git") for part in path.parts),
         "canonical source name required")
    return value


def _root(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "canonical existing source root required")
    return root


def _physical(value):
    return {name: getattr(value, name) for name in FIELDS}


def _read(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "canonical regular source path required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "single-link regular source required")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        need(_physical(os.fstat(descriptor)) == _physical(before),
             "source owner changed before reading")
        parts = []
        while True:
            part = os.read(descriptor, 1024 * 1024)
            if not part:
                break
            parts.append(part)
        raw = b"".join(parts)
        need(_physical(os.fstat(descriptor)) == _physical(before)
             and _physical(path.lstat()) == _physical(before)
             and len(raw) == before.st_size, "source changed while reading")
    finally:
        os.close(descriptor)
    return raw, {"pin": {**identity(raw), "mode": stat.S_IMODE(before.st_mode)},
                 "git_blob": git_blob(raw), "physical": _physical(before)}


def _capture(root, names):
    return {name: _read(root / _name(name)) for name in sorted(names)}


def _same_capture(root, captured):
    need(_capture(root, captured) == captured, "complete source interval changed")


def _environment():
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("GIT_")}
    environment.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                       GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                       GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_ATTR_NOSYSTEM="1", LC_ALL="C", LANG="C")
    return environment


def _git(root, observations, *arguments):
    argv = ["/usr/bin/git", "--no-replace-objects", "--literal-pathspecs",
            "-C", str(root), *arguments]
    completed = subprocess.run(argv, env=_environment(), capture_output=True,
                               check=False, timeout=30)
    observations.append({"argv": argv, "timeout_seconds": 30,
                         "returncode": completed.returncode,
                         "stdout": identity(completed.stdout),
                         "stderr": identity(completed.stderr)})
    need(completed.returncode == 0,
         "actual Git source validation failed: " + " ".join(arguments)
         + "\n" + completed.stderr.decode("utf-8", errors="replace"))
    return completed.stdout


def _bytes_match(raw, expected):
    return (identity(raw) == {key: expected[key] for key in ("bytes", "sha256")}
            and ("git_blob" not in expected or git_blob(raw) == expected["git_blob"]))


def _document(raw):
    need(identity(raw) == {"bytes": DATA_BYTES, "sha256": DATA_SHA256},
         "fixed registry epoch bytes differ")
    value = exact_json(raw)
    need(encoded(value) == raw and value["schema"] == "trnm.registry-observed-outcome-source-epoch.v1"
         and tuple(value["source_closure"]) == SOURCES,
         "exact registry epoch document required")
    return value


def _relationship(binding):
    need(type(binding) is dict and type(binding.get("document")) is dict,
         "bound registry source contract required")
    return _document(encoded(binding["document"]))


def _transition(raw, binding, reverse):
    value = _relationship(binding)
    row = value["registry"]
    source, target = (row["after"], row["before"]) if reverse else (row["before"], row["after"])
    need(_bytes_match(raw, source), "complete registry transition input differs")
    need(row["path"] == REGISTRY and len(row["patches"]) == 1,
         "only the fixed components transition is permitted")
    old, new = (text.encode("utf-8") for text in row["patches"][0])
    if reverse:
        old, new = new, old
    need(old != new and raw.count(old) == 1, "registry transition occurrence differs")
    transformed = raw.replace(old, new, 1)
    need(_bytes_match(transformed, target) and transformed.count(new) == 1
         and transformed.replace(new, old, 1) == raw,
         "complete registry transition inverse differs")
    prior = exact_json(transformed if reverse else raw)
    current = exact_json(raw if reverse else transformed)
    need(set(prior) == set(current) == {"includes", "schema"}
         and prior["schema"] == current["schema"] == "trnm.hia.component-includes.v1"
         and current["includes"] == {**prior["includes"],
             "platform/oracle_observed_outcome_callable_v1/entry.hepta": []}
         and "platform/oracle_observed_outcome_callable_v1/entry.hepta" not in prior["includes"],
         "registry change exceeds the single observed-outcome include")
    return transformed


def forward(prior_bytes, binding):
    return _transition(prior_bytes, binding, False)


def inverse(current_bytes, binding):
    return _transition(current_bytes, binding, True)


def contract(root, head):
    """Read actual Git ancestry and full source bytes; never write source or index."""
    need(__debug__ and not os.environ.get("PYTHONOPTIMIZE"),
         "optimized Python is not an admitted source-validation mode")
    root = _root(root)
    need(root == ROOT and Path(__file__).absolute() == root / SELF,
         "executing registry epoch belongs to another source root")
    need(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head) is not None,
         "exact actual source commit required")
    before = _capture(root, SOURCES)
    need(before[SELF][0] == LOADED, "executing registry epoch changed")
    need(all(row[1]["pin"]["mode"] == 0o644 for row in before.values()),
         "registry epoch source mode differs")
    value = _document(before[DATA][0])
    origin = exact_json(before[ORIGIN][0])
    need(_bytes_match(before[ORIGIN][0], value["original_relation"])
         and origin["schema"] == "trnm.worker-subreaper-current-source-epoch.v3"
         and origin["registry"] == value["registry"]
         and origin["baseline"] == {key: value["git_bindings"]["current"][key]
                                    for key in ("commit", "tree")},
         "actual original registry relation differs")
    for name, expected in value["frozen_legacy_sources"].items():
        need(_bytes_match(before[name][0], expected)
             and before[name][1]["pin"]["mode"] == expected["mode"],
             "frozen legacy registry source differs: " + name)
    legacy = exact_json(before[LEGACY_DATA][0])
    need(legacy["files"][REGISTRY]["current"] ==
         {key: value["registry"]["before"][key] for key in ("bytes", "sha256")},
         "retained registry contract does not name the exact execution view")
    observations = []
    actual_head = _git(root, observations, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    refs = _git(root, observations, "show-ref", "--head")
    need(actual_head == head and _git(root, observations, "rev-parse", "--show-toplevel").decode().strip() == str(root),
         "actual source HEAD/root differs")
    tree = _git(root, observations, "rev-parse", head + "^{tree}").decode().strip()
    for role, anchor in value["git_bindings"].items():
        need(_git(root, observations, "rev-parse", "--verify", anchor["commit"] + "^{commit}").decode().strip() == anchor["commit"]
             and _git(root, observations, "rev-parse", anchor["commit"] + "^{tree}").decode().strip() == anchor["tree"],
             "actual fixed registry commit/tree differs: " + role)
        entry = _git(root, observations, "ls-tree", "-z", "--full-tree", anchor["commit"], "--", REGISTRY)
        expected = ("100644 blob " + anchor["git_blob"] + "\t" + REGISTRY + "\0").encode()
        need(entry == expected and anchor["mode"] == 0o644 and anchor["path"] == REGISTRY,
             "actual fixed registry tree entry differs: " + role)
    for parent, child in value["ancestry"]:
        _git(root, observations, "merge-base", "--is-ancestor",
             value["git_bindings"][parent]["commit"], value["git_bindings"][child]["commit"])
    _git(root, observations, "merge-base", "--is-ancestor",
         value["git_bindings"]["current"]["commit"], head)
    actual_entry = _git(root, observations, "ls-tree", "-z", "--full-tree", head, "--", REGISTRY)
    need(actual_entry == ("100644 blob " + value["registry"]["after"]["git_blob"]
                         + "\t" + REGISTRY + "\0").encode(),
         "actual current commit changed the fixed registry")
    prior = _git(root, observations, "cat-file", "blob", value["registry"]["before"]["git_blob"])
    current = _git(root, observations, "cat-file", "blob", value["registry"]["after"]["git_blob"])
    binding = {"document": value}
    need(current == before[REGISTRY][0]
         and forward(prior, binding) == current and inverse(current, binding) == prior,
         "actual complete Git/source registry relation differs")
    _same_capture(root, before)
    need(_git(root, observations, "rev-parse", "--verify", "HEAD^{commit}").decode().strip() == head
         and _git(root, observations, "show-ref", "--head") == refs,
         "source Git HEAD/refs changed during registry validation")
    return {"schema": "trnm.registry-observed-outcome-bound-source.v1",
            "document": value, "head": head, "tree": tree,
            "source_root": str(root), "sources": {name: row[1]["pin"] for name, row in before.items()},
            "physical": {name: row[1]["physical"] for name, row in before.items()},
            "source_epoch": {"path": DATA, **identity(before[DATA][0])},
            "reader": {"path": SELF, **identity(before[SELF][0])},
            "refs": identity(refs), "git_observations": observations,
            "include_domains": {
                "current": sorted("hia/" + name for name in exact_json(current)["includes"]),
                "execution_view": sorted("hia/" + name for name in exact_json(prior)["includes"]),
                "added": ["hia/platform/oracle_observed_outcome_callable_v1/entry.hepta"],
                "removed": []},
            "source_only": True, "native_qualified": False,
            "index_accessed": False, "source_writes": False}


def execution_view_inputs(root, captured, head):
    """Return an independent byte-map with only components reversed, plus actual evidence."""
    root = _root(root)
    need(type(captured) is dict and set(SOURCES).issubset(captured),
         "complete explicit registry epoch source closure required")
    original = {}
    for name, item in captured.items():
        _name(name)
        need(type(item) is tuple and len(item) == 2 and type(item[0]) is bytes
             and type(item[1]) is dict and set(item[1]) == {"bytes", "sha256", "mode"},
             "captured source must be a complete (bytes, identity-and-mode) tuple")
        raw, pin = item
        need(type(pin["bytes"]) is int and type(pin["mode"]) is int
             and identity(raw) == {key: pin[key] for key in ("bytes", "sha256")},
             "captured source identity differs: " + name)
        original[name] = (raw, dict(pin))
    before = _capture(root, original)
    need(all((row[0], row[1]["pin"]) == original[name] for name, row in before.items()),
         "captured current bytes/modes differ from actual source")
    bound = contract(root, head)
    need(all(bound["physical"][name] == before[name][1]["physical"]
             and bound["sources"][name] == before[name][1]["pin"] for name in SOURCES),
         "bound registry interval differs from captured inputs")
    execution = {name: (raw, dict(pin)) for name, (raw, pin) in original.items()}
    prior = inverse(original[REGISTRY][0], bound)
    execution[REGISTRY] = (prior, {**identity(prior), "mode": original[REGISTRY][1]["mode"]})
    need(set(execution) == set(original)
         and {name for name in original if execution[name] != original[name]} == {REGISTRY},
         "registry view changed another input")
    _same_capture(root, before)
    need(captured == original, "caller-owned captured map changed during registry validation")
    need(_git(root, bound["git_observations"], "rev-parse", "--verify", "HEAD^{commit}").decode().strip() == head
         and identity(_git(root, bound["git_observations"], "show-ref", "--head")) == bound["refs"],
         "source Git changed after registry view construction")
    proof = {
        "schema": "trnm.registry-observed-outcome-execution-inputs.v1",
        "relationship": bound["document"],
        "source_epoch": bound["source_epoch"], "reader": bound["reader"],
        "head": bound["head"], "tree": bound["tree"],
        "captured_paths": sorted(original), "source_count": len(original),
        "current_sources": {name: identity(row[0]) for name, row in sorted(original.items())},
        "current_source_modes": {name: row[1]["mode"] for name, row in sorted(original.items())},
        "execution_view_sources": {name: identity(row[0]) for name, row in sorted(execution.items())},
        "execution_view_source_modes": {name: row[1]["mode"] for name, row in sorted(execution.items())},
        "exact_inverse_paths": [REGISTRY], "include_domains": bound["include_domains"],
        "physical_current_interval": {name: row[1]["physical"] for name, row in before.items()},
        "git_observations": bound["git_observations"],
        "physical_current_interval_unchanged": True,
        "source_only": True, "historical_guards_changed": False,
        "native_qualified": False, "ordinary_dispatch_qualified": False,
        "whole_chain_native": False, "execution_view_is_current_native_source": False,
        "execution_view_materialized": False, "source_writes": False,
        "index_accessed": False,
    }
    publication_binding(proof)
    return execution, proof


def publication_binding(proof):
    """Select stable source evidence; runtime HEAD/refs/physical state stays in the result."""
    need(type(proof) is dict and proof.get("schema") ==
         "trnm.registry-observed-outcome-execution-inputs.v1",
         "complete registry execution-input evidence required")
    value = _document(encoded(proof["relationship"]))
    need(proof["source_only"] is True and proof["historical_guards_changed"] is False
         and all(proof[key] is False for key in (
             "native_qualified", "ordinary_dispatch_qualified", "whole_chain_native",
             "execution_view_is_current_native_source", "execution_view_materialized",
             "source_writes", "index_accessed")),
         "source evidence may not claim a native or materialized-view qualification")
    names = proof["captured_paths"]
    maps = ("current_sources", "current_source_modes",
            "execution_view_sources", "execution_view_source_modes")
    need(type(names) is list and names == sorted(set(names))
         and set(SOURCES).issubset(names) and type(proof["source_count"]) is int
         and proof["source_count"] == len(names)
         and all(type(proof[key]) is dict and set(proof[key]) == set(names) for key in maps),
         "complete explicit current/view source maps required")
    for name in names:
        _name(name)
        for key in ("current_sources", "execution_view_sources"):
            row = proof[key][name]
            need(type(row) is dict and set(row) == {"bytes", "sha256"}
                 and type(row["bytes"]) is int and row["bytes"] >= 0
                 and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                 "complete source identity required")
        need(type(proof["current_source_modes"][name]) is int
             and proof["execution_view_source_modes"][name] == proof["current_source_modes"][name],
             "registry view source mode changed")
    need({name for name in names if proof["current_sources"][name] !=
          proof["execution_view_sources"][name]} == {REGISTRY}
         and proof["exact_inverse_paths"] == [REGISTRY],
         "only the fixed registry inverse is admitted")
    for side, field in (("after", "current_sources"), ("before", "execution_view_sources")):
        need(proof[field][REGISTRY] == {key: value["registry"][side][key] for key in ("bytes", "sha256")}
             and proof["current_source_modes"][REGISTRY] == 0o644,
             "registry proof endpoint differs")
    need(proof["source_epoch"] == {"path": DATA, "bytes": DATA_BYTES, "sha256": DATA_SHA256}
         and proof["current_sources"][DATA] == {"bytes": DATA_BYTES, "sha256": DATA_SHA256}
         and proof["reader"] == {"path": SELF, **proof["current_sources"][SELF]},
         "executing epoch source identity differs")
    for name, expected in value["frozen_legacy_sources"].items():
        need(proof["current_sources"][name] == {key: expected[key] for key in ("bytes", "sha256")}
             and proof["current_source_modes"][name] == expected["mode"],
             "frozen legacy reader/data was changed")
    origin = value["original_relation"]
    need(proof["current_sources"][ORIGIN] == {key: origin[key] for key in ("bytes", "sha256")}
         and all(proof["current_source_modes"][name] == 0o644 for name in SOURCES),
         "complete registry relation source modes differ")
    domains = proof["include_domains"]
    need(set(domains) == {"current", "execution_view", "added", "removed"}
         and domains["current"] == sorted(set(domains["current"]))
         and domains["execution_view"] == sorted(set(domains["execution_view"]))
         and domains["added"] == ["hia/platform/oracle_observed_outcome_callable_v1/entry.hepta"]
         and domains["removed"] == []
         and set(domains["current"]) - set(domains["execution_view"]) == set(domains["added"])
         and not (set(domains["execution_view"]) - set(domains["current"])),
         "complete registry include domain differs")
    for field, expected in value["include_domain_identities"].items():
        need(len(domains[field]) == expected["count"]
             and identity(encoded(domains[field])) == {key: expected[key] for key in ("bytes", "sha256")},
             "complete actual registry include roster differs")
    stable = {
        "schema": "trnm.registry-observed-outcome-publication-binding.v1",
        "epoch_anchor": {key: value["git_bindings"]["current"][key] for key in ("commit", "tree")},
        "public_predecessors": {key: value["git_bindings"][key] for key in ("public577", "public304")},
        "source_epoch": proof["source_epoch"], "reader": proof["reader"],
        "frozen_legacy_sources": value["frozen_legacy_sources"],
        "captured_paths": names, "source_count": proof["source_count"],
        **{key: proof[key] for key in maps},
        "exact_inverse_paths": proof["exact_inverse_paths"],
        "include_domains": domains,
        "source_only": True, "historical_guards_changed": False,
        "native_qualified": False, "ordinary_dispatch_qualified": False,
        "whole_chain_native": False, "execution_view_is_current_native_source": False,
        "publication_binding_excludes_runtime_head": True,
        "runtime_head_tree_and_physical_state_are_external_evidence": True,
    }
    return exact_json(encoded(stable))
