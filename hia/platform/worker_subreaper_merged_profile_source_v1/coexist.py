"""Current ordinary carrier admission over the complete new Worker publication."""
from __future__ import annotations
import copy
from pathlib import Path
import subprocess
import sys
from hia.platform.worker_proc_children_consumer_v1 import coexist as retained
from hia.platform.worker_proc_children_consumer_v1 import publish as children
from hia.platform.worker_proc_identity_consumer_v1 import publish as identity_publication
from . import publish as upstream
from . import subreaper as subreaper_publication

ROOT = upstream.ROOT
PREFIX = "hia/platform/worker_subreaper_merged_profile_source_v1/"
SELF = PREFIX + "coexist.py"
OWN = (SELF, PREFIX + "qualify_ordinary.py", PREFIX + "README.md")
LOADED = Path(__file__).read_bytes()
need, identity, encoded = upstream.need, upstream.identity, upstream.encoded


def exact_rows(value, modes):
    need(type(value) is dict and value and type(modes) is dict and set(value) == set(modes),
         "complete carrier identities and source modes required")
    rows = {}
    for name, row in value.items():
        upstream.relative(name)
        need(type(row) is dict and set(row) == {"bytes", "sha256"}
             and type(row["bytes"]) is int and row["bytes"] >= 0
             and type(row["sha256"]) is str and len(row["sha256"]) == 64
             and all(c in "0123456789abcdef" for c in row["sha256"])
             and type(modes[name]) is int and modes[name] in (0o600, 0o644, 0o755),
             "type-exact current carrier identity required")
        rows[name] = {**row, "mode": modes[name]}
    return rows


def merge_rows(result, extra):
    for name, row in extra.items():
        need(name not in result or encoded(result[name]) == encoded(row),
             "overlapping complete source/output identity differs: " + name)
        result[name] = copy.deepcopy(row)


def historical_snapshot(root):
    h = upstream.history
    h.commit(root, h.SUBREAPER_PARENT, h.SUBREAPER_TREE, clean=True)
    program = (
        "import pathlib,sys,json;sys.path.insert(0,sys.argv[1]);"
        "from hia.platform.worker_proc_children_consumer_v1 import coexist as c;"
        "from hia.platform.worker_proc_identity_consumer_v1 import publish as p;"
        "r=pathlib.Path(sys.argv[1]);"
        "assert pathlib.Path(c.__file__).resolve()==r/'hia/platform/worker_proc_children_consumer_v1/coexist.py';"
        "assert pathlib.Path(p.__file__).resolve()==r/'hia/platform/worker_proc_identity_consumer_v1/publish.py';"
        "print(json.dumps({'five':c.verify_existing(r),'identity':p.verify_existing(r)},sort_keys=True))")
    argv = [sys.executable, "-I", "-B", "-S", "-c", program, str(root)]
    result = subprocess.run(argv, cwd=root, env=h.git_environment(), capture_output=True, timeout=240)
    need(result.returncode == 0 and not result.stderr and len(result.stdout) <= 8 << 20,
         "original carrier readers refused at genuine V: " + result.stderr.decode(errors="replace")[:2048])
    value = upstream.exact_json(result.stdout)
    need(type(value) is dict and set(value) == {"five", "identity"}
         and set(value["five"]["groups"]) == {g[0] for g in retained.GROUPS}
         and set(value["five"]["outputs"]) == set(retained.OUTPUTS),
         "complete original V carrier verification required")
    names = set()
    for record in (value["five"], value["five"]["child_list"], value["identity"]):
        names.update(record["sources"]); names.update(record["outputs"])
    captured = upstream.capture(root, names)
    upstream.committed_files(root, h.SUBREAPER_PARENT, captured)
    upstream.unchanged(root, captured)
    return value, captured, {"argv": argv, "cwd": str(root), "returncode": 0,
                            "stdout": identity(result.stdout), "stderr": identity(result.stderr)}


def group_machine(group, manifest_raw, encoded_archive, genuine_archive):
    need(type(manifest_raw) is bytes and type(encoded_archive) is bytes
         and type(genuine_archive) is bytes and encoded_archive == genuine_archive,
         "complete current/genuine archive bytes required")
    need(len(encoded_archive) == group[6] * 2 + 1 and encoded_archive[-1:] == b"\n"
         and all(c in b"0123456789abcdef" for c in encoded_archive[:-1]),
         "canonical full carrier archive required")
    archive = bytes.fromhex(encoded_archive[:-1].decode())
    need(identity(archive) == {"bytes": group[6], "sha256": group[7]},
         "complete original carrier machine differs")
    members = retained.archive_members(archive)
    need(tuple(members) == group[8], "complete original member roster differs")
    value = upstream.canonical_json(manifest_raw)
    need(value["schema"] == upstream.SCHEMA
         and encoded(value["scope"]) == encoded(upstream.SCOPE)
         and encoded(value["source_transition"]) == encoded(
             {"path": upstream.history.CONTRACT, **upstream.history.CONTRACT_IDENTITY}),
         "explicit current merged subreaper envelope required")
    return {"archive": identity(archive), "members": {n: identity(b) for n, b in members.items()},
            "public_symbols": list(group[9]), "whole_archive_matches_genuine_v": True,
            "typed_binding_verified_by_complete_current_publication": True}


def verify_existing(root, head, baseline_root, source_parent_root, incoming_root,
                    publication_parent_root, subreaper_root):
    context = (root, head, baseline_root, source_parent_root, incoming_root,
               publication_parent_root, subreaper_root)
    roots = upstream.history.independent_roots(root, *context[2:])
    need(roots[0] == ROOT and Path(__file__).resolve() == ROOT / SELF
         and upstream.read(ROOT, SELF)[0] == LOADED, "actual current consumer reader required")
    worker = upstream.verify_existing(*context)
    subreaper = subreaper_publication.verify_existing(*context)
    child = upstream.current_publication(children, ROOT,
                 tuple(children.NATIVE + name for name in children.OUTPUTS))
    process_identity = upstream.current_publication(identity_publication, ROOT,
                 tuple(identity_publication.NATIVE + name for name in identity_publication.OUTPUTS))
    historical, history_capture, history_command = historical_snapshot(roots[-1])
    sources = {}; outputs = {}
    for value in (worker, subreaper):
        merge_rows(sources, exact_rows(value["sources"], value["source_modes"]))
        merge_rows(outputs, exact_rows(value["outputs"], value["output_modes"]))
    for value in (child, process_identity):
        rows = upstream.portable(value["captured"])
        merge_rows(sources, {n: rows[n] for n in value["sources"]})
        merge_rows(outputs, {n: rows[n] for n in value["outputs"]})
    own = upstream.capture(ROOT, OWN); merge_rows(sources, upstream.portable(own))
    names = set(sources) | set(outputs)
    captured = upstream.capture(ROOT, names)
    portable = upstream.portable(captured)
    need(encoded({n: portable[n] for n in sources}) == encoded(sources)
         and encoded({n: portable[n] for n in outputs}) == encoded(outputs),
         "complete current consumer source/output interval differs")
    upstream.committed_files(ROOT, head, captured)
    groups = {}
    for group in retained.GROUPS:
        manifest, archive, binding = retained.output_names(group)
        need({manifest, archive, binding} <= set(worker["outputs"]),
             "current ordinary carrier must be a complete Worker subset")
        groups[group[0]] = group_machine(group, captured[manifest][0], captured[archive][0],
                                        history_capture[archive][0])
    upstream.unchanged(ROOT, captured)
    upstream.unchanged(roots[-1], history_capture)
    upstream.history.commit(roots[-1], upstream.history.SUBREAPER_PARENT,
                            upstream.history.SUBREAPER_TREE, clean=True)
    return {
        "schema": "trnm.worker-subreaper-current-profile-coexist.v1",
        "status": "PASS_CURRENT_SUBREAPER_AND_COMPLETE_EXISTING_CARRIERS",
        "head": head, "sources": upstream.identities(sources),
        "source_modes": {n: row["mode"] for n, row in sources.items()},
        "outputs": upstream.identities(outputs), "output_modes": {n: row["mode"] for n, row in outputs.items()},
        "file_count": len(outputs), "groups": groups,
        "source_epoch": upstream.history.CONTRACT_IDENTITY,
        "current_physical": {n: s for n, (_, s) in captured.items()},
        "genuine_v_physical": {n: s for n, (_, s) in history_capture.items()},
        "genuine_v_verification": historical, "genuine_v_command": history_command,
        "committed_sources_verified": True, "committed_outputs_verified": True,
        "native_execution_repeated": False, "ordinary_worker_execution_qualified": False,
        "whole_chain_native": False,
    }
