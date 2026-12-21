"""Current Worker source relation over the unchanged genuine V9 donor.

This module qualifies source construction only. Runtime, native-package, service
budget, mixed-profile and Rust-retirement acceptance remain separate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_current_source_r4/"
WORKER = "trillionnium/crates/trnm-worker-agent/"
TYPES = "trillionnium/crates/trnm-types/"
CURRENT = "2e9d8cf8e69eca6276708e19cb42994398a33b3b"
WORKER_SOURCE_COMMIT = "9dfb260cdc75f52349c7735296906bc46f695d33"
WORKER_SOURCE_TREE = "e473e6aa5f733eefd44f288a0176fe4bdf40131c"
CURRENT_TREE = "4248173538975c7a5c5de9cb0f23a0ba3ad273ea"
CORPUS = "config/pon/pq-cross-branch-corpus-v1.json"
PLAN = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
BINDING_FILES = (CORPUS, PLAN)
DONOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
RELATION_SHA256 = "45728ac4490fc110e7865e67830aac99818cf49b262e666b55905057cb6280d1"
SCHEMA = "trnm.worker-current-source-relation-observation.r4"
SOURCE_FILES = (OWN+"transform.py", OWN+"relation.json", OWN+"README.md")
JOURNAL = WORKER+"src/worker_journal.rs"
SELECTED_JOURNAL = WORKER+"src/worker_journal_cas_v2.rs"
JOURNAL_CFG = b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
JOURNAL_IMPORT = b"use serde::{de::DeserializeOwned, Serialize};\n"
SELECTED_IMPORT = b"use serde::de::DeserializeOwned;\n"+JOURNAL_CFG+b"use serde::Serialize;\n"
JOURNAL_FUNCTIONS = (
    b"fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {\n",
    b"pub(crate) fn replace<T: Serialize>(\n",
)
JOURNAL_ROUTE = (
    b"#[cfg(not(worker_ingress_replace_v2_hia))]\nmod worker_journal;\n"
    b"#[cfg(worker_ingress_replace_v2_hia)]\n"
    b'#[path = "worker_journal_cas_v2.rs"]\nmod worker_journal;\n'
)

DONOR_PROGRAM = r'''from pathlib import Path
import json,subprocess,sys
from hia.platform.worker_ingress_consumer_v9 import transform as t
root=Path.cwd().resolve()
if not __debug__ or t.ROOT!=root or Path(t.__file__).resolve()!=root/"hia/platform/worker_ingress_consumer_v9/transform.py":
    raise ValueError("Original transform is not executing at its genuine donor path")
head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root).decode().strip()
if head!="d7624f818394c5d365f5d610dbd125396aa3cf7d":
    raise ValueError("Original transform donor commit differs")
request=json.load(sys.stdin)
if request["action"]=="preview":
    payload=t.preview(root)
elif request["action"]=="inverse":
    payload=t.inverse({name:bytes.fromhex(value) for name,value in request["payload_hex"].items()},root)
else:
    raise ValueError("Unknown original transform action")
print(json.dumps({"schema":t.SCHEMA,"root":str(root),"head":head,"action":request["action"],
                  "payload_hex":{name:raw.hex() for name,raw in sorted(payload.items())}},sort_keys=True))
'''


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_json(raw):
    def pairs(items):
        value = dict(items)
        require(len(value) == len(items), "Duplicate JSON member")
        return value
    return json.loads(raw, object_pairs_hook=pairs)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def canonical(name):
    require(type(name) is str and name and PurePosixPath(name).as_posix() == name
            and not name.startswith("/") and ".." not in PurePosixPath(name).parts
            and not any(c in name for c in "\\\0\r\n"), "Noncanonical source path")


def read(root, name):
    canonical(name)
    root = Path(root).resolve(strict=True)
    path = root/name
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(p.is_symlink() for p in (path, *path.parents)),
            "Missing or aliased source: "+name)
    return path.read_bytes()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def contract():
    raw = read(ROOT, OWN+"relation.json")
    require(identity(raw)["sha256"] == RELATION_SHA256, "Current source relation changed")
    data = unique_json(raw)
    require(data["schema"] == "trnm.worker-current-source-relation.r4"
            and data["producer_worker_commit"] == CURRENT and data["worker_source_commit"] == WORKER_SOURCE_COMMIT
            and data["donor_commit"] == DONOR
            and data["namespace"] == OWN and data["runtime_qualification"] is False
            and data["full_worker_accepted"] is False
            and data["composed_profile_enables_worker_decisions"] is False,
            "Current source relation domain differs")
    return data


def exact_replace(raw, old, new, count):
    require(type(count) is int and count > 0 and old and old != new
            and raw.count(old) == count, "Exact source splice is absent or ambiguous")
    return raw.replace(old, new)


def edits(raw, changes, *, selected=False, inverse=False):
    field = ("selected_" if selected else "ordinary_")+("after" if inverse else "before")
    before_key, after_key = ("new", "old") if inverse else ("old", "new")
    require(all(type(row[field]) is int for row in changes)
            and [row[field] for row in changes] == sorted(row[field] for row in changes),
            "Source edits are not ordered")
    previous, result = len(raw)+1, raw
    for row in reversed(changes):
        start = row[field]
        old, new = row[before_key].encode("utf-8"), row[after_key].encode("utf-8")
        require(0 <= start <= len(raw) and start+len(old) <= previous
                and raw[start:start+len(old)] == old, "Exact source edit input differs")
        result = result[:start]+new+result[start+len(old):]
        previous = start
    return result


def payload_identity(payload):
    require(type(payload) is dict and all(type(v) is bytes for v in payload.values()),
            "Selected payload is not a complete byte mapping")
    for name in payload:
        canonical(name)
        require(name.startswith(WORKER), "Selected payload escaped the Worker")
    return {name: identity(raw) for name, raw in sorted(payload.items())}


def select_journal(raw):
    selected = exact_replace(raw, JOURNAL_IMPORT, SELECTED_IMPORT, 1)
    for marker in JOURNAL_FUNCTIONS:
        selected = exact_replace(selected, marker, JOURNAL_CFG+marker, 1)
    return selected


def unselect_journal(raw):
    original = raw
    for marker in reversed(JOURNAL_FUNCTIONS):
        original = exact_replace(original, JOURNAL_CFG+marker, marker, 1)
    return exact_replace(original, SELECTED_IMPORT, JOURNAL_IMPORT, 1)


def version_builder(raw, data, *, inverse=False):
    version = data["builder_versioning"]
    require(identity(raw) == version["current" if inverse else "old"],
            "Versioned builder input differs")
    rows = reversed(version["rules"]) if inverse else version["rules"]
    for row in rows:
        old, new = row["old"].encode("utf-8"), row["new"].encode("utf-8")
        raw = exact_replace(raw, new if inverse else old, old if inverse else new, row["count"])
    require(identity(raw) == version["old" if inverse else "current"],
            "Versioned builder output differs")
    return raw


def version_payload(payload, data, *, inverse=False):
    version, result = data["builder_versioning"], dict(payload)
    source = version["new_path" if inverse else "old_path"]
    target = version["old_path" if inverse else "new_path"]
    require(source in result and target not in result, "Builder namespace collision")
    result[target] = version_builder(result.pop(source), data, inverse=inverse)
    old, new = b"composed_native_v9_build", b"composed_native_current_r4_build"
    result[WORKER+"build.rs"] = exact_replace(
        result[WORKER+"build.rs"], new if inverse else old, old if inverse else new,
        version["primary_build_identifier_occurrences"])
    old = b"worker-composed-native-v9-candidate = []\n"
    new = (data["feature"]+" = []\n").encode()
    result[WORKER+"Cargo.toml"] = exact_replace(
        result[WORKER+"Cargo.toml"], new if inverse else old, old if inverse else new, 1)
    return result


def forward(donor_payload, data):
    require(payload_identity(donor_payload) == data["donor_payload"],
            "Actual original donor payload differs")
    result = dict(donor_payload)
    for row in data["relations"]:
        name = row["selected_path"]
        require(identity(result[name]) == row["donor_selected"], "Original selected input differs")
        result[name] = edits(result[name], row["edits"], selected=True)
        require(identity(result[name]) == row["current_selected"], "Current selected output differs")
    require(payload_identity(result) == data["current_payload_before_builder_versioning"],
            "Current overlay before versioning differs")
    result = version_payload(result, data)
    require(payload_identity(result) == data["current_payload"], "Current selected payload differs")
    return result


def inverse_to_donor(selected, data):
    require(payload_identity(selected) == data["current_payload"], "Current selected input differs")
    result = version_payload(selected, data, inverse=True)
    require(payload_identity(result) == data["current_payload_before_builder_versioning"],
            "Unversioned current overlay differs")
    for row in reversed(data["relations"]):
        name = row["selected_path"]
        result[name] = edits(result[name], row["edits"], selected=True, inverse=True)
        require(identity(result[name]) == row["donor_selected"], "Original selected restoration differs")
    require(payload_identity(result) == data["donor_payload"],
            "Selected inverse did not recover the real original donor payload")
    return result


def current_originals_from_donor_inverse(originals, data):
    names = set(data["ordinary_source_pins"]["current"]) & set(data["donor_payload"])
    require(set(originals) == names and len(names) == 7, "Original inverse lost a complete original")
    result = dict(originals)
    for name, raw in result.items():
        pin = data["ordinary_source_pins"]["donor"][name]
        require(identity(raw) == {key: pin[key] for key in ("bytes", "sha256")}
                and git_blob(raw) == pin["blob"], "Original inverse source identity differs")
    for row in data["relations"]:
        name = row["ordinary_path"]
        if name in result:
            result[name] = edits(result[name], row["edits"])
    for name, raw in result.items():
        pin = data["ordinary_source_pins"]["current"][name]
        require(identity(raw) == {key: pin[key] for key in ("bytes", "sha256")}
                and git_blob(raw) == pin["blob"], "Current inverse source identity differs")
    return result


class Commands:
    def __init__(self, output):
        self.output, self.records = output, []
        self.env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0",
                        PYTHONDONTWRITEBYTECODE="1")

    def run(self, label, argv, *, cwd, stdin=b"", timeout=30):
        directory = self.output/("%03d-" % len(self.records)+label)
        directory.mkdir()
        argv = [str(value) for value in argv]
        record = {"argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
                  "stdin": identity(stdin), "directory": str(directory)}
        (directory/"stdin.raw").write_bytes(stdin)
        save(directory/"command.json", record)
        start = time.monotonic()
        try:
            process = subprocess.run(argv, cwd=cwd, env=self.env, input=stdin,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
            stdout, stderr, code, expired = process.stdout, process.stderr, process.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, expired = error.stdout or b"", error.stderr or b"", None, True
        (directory/"stdout.raw").write_bytes(stdout)
        (directory/"stderr.raw").write_bytes(stderr)
        record.update(exit_code=code, timed_out=expired, seconds=time.monotonic()-start,
                      stdout=identity(stdout), stderr=identity(stderr))
        self.records.append(record)
        save(directory/"command.json", record)
        require(code == 0 and not expired,
                "Command failed: "+label+": "+stderr.decode(errors="replace")[:2000])
        return stdout

    def git(self, root, *args):
        return self.run("git", ["git", "--no-replace-objects", *args], cwd=root)


def tree_entries(commands, root, revision):
    raw = commands.git(root, "ls-tree", "-r", "-z", revision)
    rows = {}
    for record in raw.split(b"\0"):
        if record:
            header, name = record.split(b"\t", 1)
            mode, kind, blob = header.decode().split()
            if kind == "blob":
                name = name.decode()
                canonical(name)
                require(name not in rows, "Duplicate source tree path")
                rows[name] = {"mode": mode, "blob": blob}
    return rows


def bind_reviewed_source_repair(commands, data, current_entries):
    """Bind the exact old repair and uniquely derived five-file current scope."""
    repair = data["reviewed_source_corpus_repair"]
    require(repair["base_commit"] == WORKER_SOURCE_COMMIT and repair["producer_commit"] == CURRENT
            and repair["base_tree"] == WORKER_SOURCE_TREE and repair["producer_tree"] == CURRENT_TREE,
            "Reviewed source repair identity differs")
    parent = commands.git(ROOT, "rev-list", "--parents", "-n", "1", CURRENT).decode().split()
    require(parent == [CURRENT, WORKER_SOURCE_COMMIT], "Published repair has another parent")
    require(commands.git(ROOT, "rev-parse", WORKER_SOURCE_COMMIT+"^{tree}").decode().strip() == WORKER_SOURCE_TREE
            and commands.git(ROOT, "rev-parse", CURRENT+"^{tree}").decode().strip() == CURRENT_TREE,
            "Published source repair trees differ")
    before = tree_entries(commands, ROOT, WORKER_SOURCE_COMMIT)
    after = tree_entries(commands, ROOT, CURRENT)
    require(set(before) == set(after), "Source repair changed the complete path roster")
    changed = {name for name in before if before[name] != after[name]}
    require(changed == set(repair["files"]) == set(BINDING_FILES),
            "Historical source repair extends beyond the exact two reviewed files")
    baseline = {}
    for name, pair in repair["files"].items():
        require(before[name] == {key: pair["before"][key] for key in ("mode", "blob")}
                and after[name] == {key: pair["after"][key] for key in ("mode", "blob")},
                "Historical corpus/plan tree entries differ: "+name)
        original = commands.git(ROOT, "cat-file", "blob", WORKER_SOURCE_COMMIT+":"+name)
        require({**before[name], **identity(original)} == pair["before"]
                and git_blob(original) == before[name]["blob"],
                "Historical original corpus/plan object differs: "+name)
        raw = commands.git(ROOT, "cat-file", "blob", CURRENT+":"+name)
        require({**after[name], **identity(raw)} == pair["after"] and git_blob(raw) == after[name]["blob"],
                "Historical repaired corpus/plan object differs: "+name)
        baseline[name] = raw
    scope = data["current_source_rebinding"]
    require(scope["source_paths"] == list(SOURCE_FILES)
            and scope["changed_paths"] == sorted((*SOURCE_FILES, *BINDING_FILES)),
            "Current rebind declares another source scope")
    actual = bind_physical(ROOT, current_entries, scope["changed_paths"])
    final_plan = read(ROOT, PLAN)
    require(actual[PLAN] == scope["final_plan"]
            and final_plan == baseline[PLAN] + scope["plan_append_utf8"].encode("utf-8"),
            "Final sole plan is not the exact reviewed append")
    expected = unique_json(baseline[CORPUS])
    require(len(expected["pinned_blobs"]) == 3825 and len(expected["required_paths"]) == 3729
            and not set(SOURCE_FILES).intersection(expected["pinned_blobs"])
            and not set(SOURCE_FILES).intersection(expected["required_paths"])
            and CORPUS not in expected["pinned_blobs"], "Current corpus baseline extent differs")
    expected["pinned_blobs"][PLAN] = actual[PLAN]["blob"]
    for name in SOURCE_FILES:
        expected["pinned_blobs"][name] = actual[name]["blob"]
    expected["pinned_blobs"] = dict(sorted(expected["pinned_blobs"].items()))
    expected["required_paths"] = sorted(expected["required_paths"] + list(SOURCE_FILES))
    require(len(expected["pinned_blobs"]) == scope["final_pin_count"] == 3828
            and len(expected["required_paths"]) == scope["final_required_count"] == 3732,
            "Current corpus rebind extent differs")
    derived = (json.dumps(expected, ensure_ascii=False, indent=2)+"\n").encode("utf-8")
    require(read(ROOT, CORPUS) == derived, "Current corpus is not the unique exact source/plan rebind")
    return {"base_commit": WORKER_SOURCE_COMMIT, "producer_commit": CURRENT,
            "base_tree": WORKER_SOURCE_TREE, "producer_tree": CURRENT_TREE,
            "exact_historical_two_file_scope": True, "exact_current_five_file_scope": True,
            "actual_current_inputs": actual, "final_pin_count": 3828,
            "final_required_count": 3732, "historical_worker_roster_unchanged": True}


def bind_physical(root, entries, names):
    values = {}
    for name in sorted(names):
        require(name in entries and entries[name]["mode"] in ("100644", "100755"),
                "Missing regular source tree entry: "+name)
        raw = read(root, name)
        require(bool((root/name).stat().st_mode & 0o111) == (entries[name]["mode"] == "100755"),
                "Physical source execution mode differs from Git: "+name)
        require(git_blob(raw) == entries[name]["blob"], "Physical source differs from Git: "+name)
        values[name] = {**entries[name], **identity(raw)}
    return values


def bind_roster(root, entries, expected):
    actual = {name: row for name, row in entries.items() if name.startswith((WORKER, TYPES))}
    require(actual == expected, "Complete Worker/types Git roster differs")
    return bind_physical(root, entries, actual)


def bind_ordinary(root, entries, pins):
    required = {name: row for name, row in pins.items() if row is not None}
    bound = bind_physical(root, entries, required)
    require(bound == required, "Complete ordinary source bytes or modes differ")
    require(all(name not in entries for name, row in pins.items() if row is None),
            "A previously absent source path exists in the donor")
    return bound


def donor_call(commands, donor, action, data, payload=None):
    request = {"action": action}
    if payload is not None:
        request["payload_hex"] = {name: raw.hex() for name, raw in sorted(payload.items())}
    raw = commands.run("original-donor-"+action, [sys.executable, "-B", "-c", DONOR_PROGRAM],
                       cwd=donor, stdin=json.dumps(request, sort_keys=True).encode(), timeout=60)
    result = unique_json(raw)
    require(result["root"] == str(donor) and result["head"] == DONOR
            and result["action"] == action and result["schema"] ==
            "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-source.v9",
            "Original donor result belongs to another source domain")
    payload = {name: bytes.fromhex(value) for name, value in result["payload_hex"].items()}
    for name, encoded in result["payload_hex"].items():
        require(payload[name].hex() == encoded, "Noncanonical original donor byte result")
    if action == "preview":
        require(payload_identity(payload) == data["donor_payload"], "Fresh original donor result differs")
    return payload


def explicit_routes(producer, selected, data):
    rows = []
    for route in data["explicit_rust_module_routes"]:
        origin = route["from"]
        marker = ('#[path = "'+route["path_attribute"]+'"]').encode()
        require(selected[origin].count(marker) >= 1, "Explicit module route was lost")
        target = (producer/PurePosixPath(origin).parent/route["path_attribute"]).resolve()
        require(target.is_relative_to(producer)
                and target.relative_to(producer).as_posix() == route["target"],
                "Explicit module route resolves outside the declared source")
        name = route["target"]
        raw = selected[name] if route["source"] == "generated" else read(producer, name)
        expected = route["expected_source_identity"]
        require(identity(raw) == {key: expected[key] for key in ("bytes", "sha256")},
                "Explicit module route current bytes differ: "+name)
        rows.append({**route, "observed_identity": identity(raw)})
    require(selected[WORKER+"src/main.rs"].count(JOURNAL_ROUTE) == 1,
            "Actual selected journal module route changed")
    current = read(producer, JOURNAL)
    require(select_journal(current) == selected[SELECTED_JOURNAL]
            and unselect_journal(selected[SELECTED_JOURNAL]) == current,
            "Selected journal does not derive from the complete current journal")
    return rows


def materialize(producer, candidate, selected, data, commands, producer_head, required_current):
    require(candidate != producer and not candidate.is_relative_to(producer)
            and not producer.is_relative_to(candidate), "Use an independent candidate")
    require(commands.git(candidate, "rev-parse", "HEAD").decode().strip() == producer_head,
            "Fresh source candidate has another parent")
    require(commands.git(candidate, "status", "--porcelain", "--untracked-files=all") == b"",
            "Preserve existing candidate work")
    commands.run("candidate-preflight", ["bash", "scripts/project-preflight.sh"], cwd=candidate)
    entries = tree_entries(commands, candidate, "HEAD")
    bind_roster(candidate, entries, data["complete_worker_types_rosters"]["current"])
    original_inputs = bind_physical(candidate, entries, required_current)
    require(original_inputs == bind_physical(producer, entries, required_current),
            "Candidate is missing or differs from an actual required producer input")
    for name in SOURCE_FILES:
        require(read(candidate, name) == read(producer, name), "Candidate relation source differs")
    originals = set(data["ordinary_source_pins"]["current"]) & set(data["donor_payload"])
    require(len(originals) == 7 and len(selected) == 23, "Selected source roster differs")
    for name in selected:
        if name not in originals:
            require(not (candidate/name).exists(), "Generated candidate source already exists")
    for name, raw in selected.items():
        path = candidate/name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name in originals:
            require(read(candidate, name) == read(producer, name), "Current original changed before selection")
        with path.open("wb" if name in originals else "xb") as stream:
            stream.write(raw)
    require({name: read(candidate, name) for name in selected} == selected,
            "Actual selected source readback differs")
    tracked = set(commands.git(candidate, "diff", "--name-only", "--no-renames").decode().splitlines())
    added = set(commands.git(candidate, "ls-files", "--others", "--exclude-standard").decode().splitlines())
    require(tracked == originals and added == set(selected)-originals,
            "Source candidate difference is not exactly seven modifications and sixteen additions")
    for name in data["preserved_current_paths"]:
        expected = selected[name] if name in selected else read(producer, name)
        require(read(candidate, name) == expected, "Current source or new test was lost")
    retained = set(required_current)-set(selected)
    require(bind_physical(candidate, entries, retained) ==
            {name: original_inputs[name] for name in sorted(retained)},
            "A retained candidate input changed during source materialization")
    routes = explicit_routes(candidate, selected, data)
    return {"root": str(candidate), "parent": producer_head,
            "tracked_modifications": sorted(tracked), "generated_additions": sorted(added),
            "required_input_count": len(original_inputs), "retained_input_count": len(retained),
            "actual_explicit_module_routes_bound": len(routes),
            "retained_source_interval_unchanged": True,
            "source_worktree_materialized": True, "actual_candidate_commit": False,
            "native_artifacts_materialized": False, "runtime_qualification": False}


def qualify_source(donor, output, candidate=None):
    require(__debug__, "Run with Python assertions enabled")
    require(Path.cwd().resolve() == ROOT and Path(__file__).resolve() == ROOT/(OWN+"transform.py"),
            "Execute the committed source relation at its actual producer root")
    donor = Path(donor).resolve(strict=True)
    output = Path(output).resolve()
    require(donor != ROOT and not donor.is_relative_to(ROOT) and not ROOT.is_relative_to(donor),
            "Use a genuinely separate historical donor")
    require(not output.exists() and all(not output.is_relative_to(p) and not p.is_relative_to(output)
                                        for p in (ROOT, donor)), "Use fresh independent source evidence")
    output.mkdir(parents=True)
    command_dir = output/"commands"
    command_dir.mkdir()
    commands = Commands(command_dir)
    result = {"schema": SCHEMA, "status": "FAIL", "full_worker_accepted": False,
              "native_execution_performed": False, "native_package_accepted": False,
              "whole_worker_native": False, "production_activation": False,
              "old_qualifiers_modified": False, "old_failures_relabelled": False,
              "composed_profile_enables_worker_decisions": False}
    before = donor_before = required_current = required_donor = current_entries = donor_entries = None
    producer_head = None
    try:
        data = contract()
        commands.run("producer-preflight", ["bash", "scripts/project-preflight.sh"], cwd=ROOT)
        commands.run("donor-preflight", ["bash", "scripts/project-preflight.sh"], cwd=donor)
        producer_head = commands.git(ROOT, "rev-parse", "HEAD").decode().strip()
        require(commands.git(donor, "rev-parse", "HEAD").decode().strip() == DONOR, "Historical donor HEAD changed")
        for root in (ROOT, donor):
            require(commands.git(root, "status", "--porcelain", "--untracked-files=all") == b"",
                    "Source gate requires clean independent checkouts")
        changes = commands.git(ROOT, "diff", "--name-status", "--no-renames", CURRENT, "HEAD").decode().splitlines()
        require(sorted(changes) == sorted(["A\t"+name for name in SOURCE_FILES]
                                           + ["M\t"+name for name in BINDING_FILES]),
                "Producer differs from the exact three additions and two source rebinds")
        current_entries = tree_entries(commands, ROOT, "HEAD")
        repaired_source = bind_reviewed_source_repair(commands, data, current_entries)
        save(output/"reviewed-source-corpus-repair.json", repaired_source)
        donor_entries = tree_entries(commands, donor, "HEAD")
        current_roster = bind_roster(ROOT, current_entries, data["complete_worker_types_rosters"]["current"])
        old_roster = bind_roster(donor, donor_entries, data["complete_worker_types_rosters"]["donor"])
        require(len(current_roster) == 306 and len(old_roster) == 301, "Complete ordinary roster extent differs")
        bind_ordinary(ROOT, current_entries, data["ordinary_source_pins"]["current"])
        bind_ordinary(donor, donor_entries, data["ordinary_source_pins"]["donor"])
        required_current = set(current_roster) | set(SOURCE_FILES) | set(data["retained_python_module_pins"])
        required_current |= {r["target"] for r in data["explicit_rust_module_routes"] if r["source"] == "current_tracked"}
        required_current |= {"trillionnium/Cargo.toml", "trillionnium/Cargo.lock", "AGENTS.md"}
        required_current |= set(BINDING_FILES)
        required_donor = set(data["donor_preparation_source_pins"]) | set(old_roster)
        before = bind_physical(ROOT, current_entries, required_current)
        donor_before = bind_physical(donor, donor_entries, required_donor)
        require(donor_before == data["donor_preparation_source_pins"], "Actual original donor source interval differs")
        for name, pin in data["retained_python_module_pins"].items():
            require(identity(read(ROOT, name)) == pin, "Retained original Python transform changed in producer")
        save(output/"producer-before.json", before)
        save(output/"donor-before.json", donor_before)
        original = donor_call(commands, donor, "preview", data)
        selected = forward(original, data)
        restored = inverse_to_donor(selected, data)
        require(restored == original, "Current selected inverse differs from the fresh real donor output")
        original_inverse = donor_call(commands, donor, "inverse", data, restored)
        current_inverse = current_originals_from_donor_inverse(original_inverse, data)
        require(all(raw == read(ROOT, name) for name, raw in current_inverse.items()),
                "Original inverse plus current relation does not recover current producer bytes")
        routes = explicit_routes(ROOT, selected, data)
        for name, raw in selected.items():
            path = output/"selected"/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        for name, raw in current_inverse.items():
            path = output/"inverse"/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        (output/"inverse-current-journal.rs").write_bytes(unselect_journal(selected[SELECTED_JOURNAL]))
        save(output/"explicit-module-routes.json", routes)
        if candidate is not None:
            candidate = Path(candidate).resolve(strict=True)
            require(all(candidate != p and not candidate.is_relative_to(p)
                        and not p.is_relative_to(candidate) for p in (donor, output)),
                    "Candidate overlaps the historical donor or evidence")
            result["candidate"] = materialize(ROOT, candidate, selected, data, commands,
                                               producer_head, required_current)
        result.update(
            status="PASS_SOURCE_RELATION_ONLY", producer_head=producer_head,
            current_worker_commit=WORKER_SOURCE_COMMIT, reviewed_corpus_producer=CURRENT,
            reviewed_source_corpus_repair=repaired_source, donor_commit=DONOR,
            current_roster_count=len(current_roster), donor_roster_count=len(old_roster),
            selected_sources=payload_identity(selected), original_inverse_count=len(current_inverse),
            current_journal_inverse=identity(unselect_journal(selected[SELECTED_JOURNAL])),
            explicit_module_route_count=len(routes),
            complete_current_source_and_test_bytes_bound=True,
            original_donor_preview_and_inverse_executed=True,
            current_directory_sync_code_preserved_in_selected_journal=True,
            current_persistence_runtime_executed=False,
        )
    except Exception as error:
        result.update(status="FAIL", error=type(error).__name__+": "+str(error))
        (output/"failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        result["source_interval_unchanged"] = False
        try:
            require(before is not None and donor_before is not None,
                    "Source interval did not begin for both checkouts")
            require(commands.git(ROOT, "rev-parse", "HEAD").decode().strip() == producer_head,
                    "Producer HEAD changed during the source gate")
            require(commands.git(donor, "rev-parse", "HEAD").decode().strip() == DONOR,
                    "Historical donor HEAD changed during the source gate")
            require(tree_entries(commands, ROOT, "HEAD") == current_entries
                    and tree_entries(commands, donor, "HEAD") == donor_entries,
                    "An actual source tree changed during the source gate")
            after = bind_physical(ROOT, current_entries, required_current)
            donor_after = bind_physical(donor, donor_entries, required_donor)
            save(output/"producer-after.json", after)
            save(output/"donor-after.json", donor_after)
            require(after == before and donor_after == donor_before,
                    "Actual source bytes or modes changed during the source gate")
            for root in (ROOT, donor):
                require(commands.git(root, "status", "--porcelain", "--untracked-files=all") == b"",
                        "An original checkout changed during the source gate")
            result["source_interval_unchanged"] = True
            result["source_interval_counts"] = {"producer": len(before), "donor": len(donor_before)}
        except Exception as error:
            result.update(status="FAIL", source_interval_error=type(error).__name__+": "+str(error))
            (output/"source-interval-failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
        save(output/"command-index.json", commands.records)
        save(output/"result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    result = qualify_source(args.donor, args.output, args.candidate)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS_SOURCE_RELATION_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
