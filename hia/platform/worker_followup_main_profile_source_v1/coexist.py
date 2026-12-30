"""Current ordinary carrier admission over the complete new Worker publication."""
from __future__ import annotations
import copy
import os
import re
import stat
import tempfile
from pathlib import Path
import subprocess
import sys
from hia.platform.worker_proc_children_consumer_v1 import coexist as retained
from hia.platform.worker_proc_children_consumer_v1 import publish as children
from hia.platform.worker_proc_identity_consumer_v1 import publish as identity_publication
from . import publish as upstream
from . import subreaper as subreaper_publication

ROOT = upstream.ROOT
PREFIX = "hia/platform/worker_followup_main_profile_source_v1/"
SELF = PREFIX + "coexist.py"
OWN = (SELF, PREFIX + "qualify_ordinary.py", PREFIX + "README.md", "hia/tests/test_worker_followup_main_ordinary.py")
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
    anchor = h.HISTORICAL_ROOTS["subreaper"]
    h.commit(root, anchor["commit"], anchor["tree"], clean=True)
    program = (
        "import pathlib,sys,json;sys.path.insert(0,sys.argv[1]);"
        "from hia.platform.worker_proc_children_consumer_v1 import coexist as c;"
        "from hia.platform.worker_proc_identity_consumer_v1 import publish as p;"
        "r=pathlib.Path(sys.argv[1]);"
        "assert pathlib.Path(c.__file__).resolve()==r/'hia/platform/worker_proc_children_consumer_v1/coexist.py';"
        "assert pathlib.Path(p.__file__).resolve()==r/'hia/platform/worker_proc_identity_consumer_v1/publish.py';"
        "print(json.dumps({'five':c.verify_existing(r),'identity':p.verify_existing(r)},sort_keys=True))")
    with tempfile.TemporaryDirectory(prefix="trnm-combined-carrier-pycache-") as pycache:
        cache = Path(pycache)
        observed = cache.lstat()
        need(cache.resolve(strict=True) == cache and stat.S_ISDIR(observed.st_mode)
             and stat.S_IMODE(observed.st_mode) == 0o700 and observed.st_uid == os.getuid()
             and not list(cache.iterdir()), "fresh owned empty carrier interpreter cache required")
        argv = [sys.executable, "-I", "-B", "-S", "-X", "pycache_prefix=" + pycache,
                "-c", program, str(root)]
        result = subprocess.run(argv, cwd=root, env=h.environment(), capture_output=True, timeout=240)
        need(not list(cache.iterdir()), "original carrier interpreter wrote bytecode")
    need(not os.path.lexists(pycache), "owned carrier cache was not removed")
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
    upstream.committed_files(root, anchor["commit"], captured)
    upstream.unchanged(root, captured)
    h.commit(root, anchor["commit"], anchor["tree"], clean=True)
    return value, captured, {"argv": argv, "cwd": str(root), "returncode": 0,
                            "stdout": identity(result.stdout), "stderr": identity(result.stderr),
                            "isolated_bytecode_cache": {"created_fresh": True, "empty_before": True,
                                "empty_after": True, "removed_after": True}}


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
                    publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    context = upstream.context_arguments(root, head, baseline_root, source_parent_root, incoming_root,
               publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    roots = context
    need(roots[0] == ROOT and Path(__file__).resolve() == ROOT / SELF
         and upstream.read(ROOT, SELF)[0] == LOADED, "actual current consumer reader required")
    worker = upstream.context_call(upstream.verify_existing, context)
    subreaper = upstream.context_call(subreaper_publication.verify_existing, context)
    child = upstream.main_current_publication("children", context)
    process_identity = upstream.current_publication(identity_publication, ROOT,
                 tuple(identity_publication.NATIVE + name for name in identity_publication.OUTPUTS))
    bounded_read = upstream.additional_publication("bounded_read", context)
    aarch64_child = upstream.main_current_publication("aarch64_child", context)
    task_directory_arm = upstream.main_current_publication("task_directory_arm", context)
    task_directory = upstream.main_current_publication("task_directory", context)
    historical, history_capture, history_command = historical_snapshot(context[6])
    sources = {}; outputs = {}
    for value in (worker, subreaper):
        merge_rows(sources, exact_rows(value["sources"], value["source_modes"]))
        merge_rows(outputs, exact_rows(value["outputs"], value["output_modes"]))
    for value in (child, process_identity, bounded_read, aarch64_child, task_directory_arm, task_directory):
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
    upstream.unchanged(context[6], history_capture)
    upstream.history.commit(context[6], upstream.history.HISTORICAL_ROOTS["subreaper"]["commit"],
                            upstream.history.HISTORICAL_ROOTS["subreaper"]["tree"], clean=True)
    return {
        "schema": "trnm.worker-followup-main-profile-coexist.v1",
        "status": "PASS_CURRENT_SUBREAPER_AND_COMPLETE_EXISTING_CARRIERS",
        "head": head, "sources": upstream.identities(sources),
        "source_modes": {n: row["mode"] for n, row in sources.items()},
        "outputs": upstream.identities(outputs), "output_modes": {n: row["mode"] for n, row in outputs.items()},
        "file_count": len(outputs), "groups": groups,
        "bounded_read_verification": bounded_read["verification"],
        "aarch64_child_verification": aarch64_child["verification"],
        "task_directory_arm_verification": task_directory_arm["verification"],
        "task_directory_verification": task_directory["verification"],
        "source_epoch": upstream.history.CONTRACT_IDENTITY,
        "current_physical": {n: s for n, (_, s) in captured.items()},
        "genuine_v_physical": {n: s for n, (_, s) in history_capture.items()},
        "genuine_v_verification": historical, "genuine_v_command": history_command,
        "committed_sources_verified": True, "committed_outputs_verified": True,
        "native_execution_repeated": False, "ordinary_worker_execution_qualified": False,
        "whole_chain_native": False,
    }


def binding(value):
    """Compare every ordinary field, normalizing only the owned cache locator."""
    expected = {"schema", "status", "head", "sources", "source_modes", "outputs", "output_modes",
                "file_count", "groups", "source_epoch", "current_physical", "genuine_v_physical",
                "bounded_read_verification", "aarch64_child_verification",
                "genuine_v_verification", "genuine_v_command", "committed_sources_verified",
                "committed_outputs_verified", "native_execution_repeated",
                "ordinary_worker_execution_qualified", "whole_chain_native"}
    need(type(value) is dict and set(value) == expected, "complete ordinary source result required")
    result = copy.deepcopy(value)
    receipt = result["genuine_v_command"]
    need(type(receipt) is dict and set(receipt) == {
        "argv", "cwd", "returncode", "stdout", "stderr", "isolated_bytecode_cache"},
        "complete original V command evidence required")
    cache = receipt["isolated_bytecode_cache"]
    need(type(cache) is dict and set(cache) == {
        "created_fresh", "empty_before", "empty_after", "removed_after"}
        and all(v is True for v in cache.values()), "owned empty removed carrier cache required")
    argv = receipt["argv"]
    need(type(argv) is list and len(argv) == 9 and all(type(v) is str for v in argv)
         and argv[1:5] == ["-I", "-B", "-S", "-X"] and argv[6] == "-c"
         and argv[5].startswith("pycache_prefix="),
         "exact genuine carrier interpreter arguments required")
    cache_path = Path(argv[5][len("pycache_prefix="):])
    need(cache_path.is_absolute()
         and re.fullmatch(r"trnm-combined-carrier-pycache-[a-z0-9_]{8}", cache_path.name),
         "one verified owned carrier cache locator required")
    need(type(receipt["returncode"]) is int and receipt["returncode"] == 0
         and type(receipt["cwd"]) is str and Path(receipt["cwd"]).is_absolute()
         and argv[-1] == receipt["cwd"], "genuine carrier command root/status differs")
    for label in ("stdout", "stderr"):
        row = receipt[label]
        need(type(row) is dict and set(row) == {"bytes", "sha256"}
             and type(row["bytes"]) is int and row["bytes"] >= 0
             and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
             "complete actual carrier stream identity required")
    argv[5] = "pycache_prefix=<fresh-owned-empty-cache>"
    return result

def binding_v2(value):
    """Compare every ordinary field, normalizing only the owned cache locator."""
    expected = {"schema", "status", "head", "sources", "source_modes", "outputs", "output_modes",
                "file_count", "groups", "source_epoch", "current_physical", "genuine_v_physical",
                "bounded_read_verification", "aarch64_child_verification",
                "task_directory_arm_verification", "task_directory_verification",
                "genuine_v_verification", "genuine_v_command", "committed_sources_verified",
                "committed_outputs_verified", "native_execution_repeated",
                "ordinary_worker_execution_qualified", "whole_chain_native"}
    need(type(value) is dict and set(value) == expected, "complete ordinary source result required")
    result = copy.deepcopy(value)
    receipt = result["genuine_v_command"]
    need(type(receipt) is dict and set(receipt) == {
        "argv", "cwd", "returncode", "stdout", "stderr", "isolated_bytecode_cache"},
        "complete original V command evidence required")
    cache = receipt["isolated_bytecode_cache"]
    need(type(cache) is dict and set(cache) == {
        "created_fresh", "empty_before", "empty_after", "removed_after"}
        and all(v is True for v in cache.values()), "owned empty removed carrier cache required")
    argv = receipt["argv"]
    need(type(argv) is list and len(argv) == 9 and all(type(v) is str for v in argv)
         and argv[1:5] == ["-I", "-B", "-S", "-X"] and argv[6] == "-c"
         and argv[5].startswith("pycache_prefix="),
         "exact genuine carrier interpreter arguments required")
    cache_path = Path(argv[5][len("pycache_prefix="):])
    need(cache_path.is_absolute()
         and re.fullmatch(r"trnm-combined-carrier-pycache-[a-z0-9_]{8}", cache_path.name),
         "one verified owned carrier cache locator required")
    need(type(receipt["returncode"]) is int and receipt["returncode"] == 0
         and type(receipt["cwd"]) is str and Path(receipt["cwd"]).is_absolute()
         and argv[-1] == receipt["cwd"], "genuine carrier command root/status differs")
    for label in ("stdout", "stderr"):
        row = receipt[label]
        need(type(row) is dict and set(row) == {"bytes", "sha256"}
             and type(row["bytes"]) is int and row["bytes"] >= 0
             and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
             "complete actual carrier stream identity required")
    argv[5] = "pycache_prefix=<fresh-owned-empty-cache>"
    return result
