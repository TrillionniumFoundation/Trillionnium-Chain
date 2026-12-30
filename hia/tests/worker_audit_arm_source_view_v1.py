"""Bind actual ARM-integrated callers to the unchanged Worker leaf guards.

The frozen ARM inverse already proves the two exact source transitions.
This view never accepts the old leaf bytes as current, changes a historical
reader, or substitutes a prior qualification for a new method execution.
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from hia.platform.worker_decisions_aarch64_v2 import source_history as arm
from hia.tests import worker_audit_shell_projection as projection

SELF = "hia/tests/worker_audit_arm_source_view_v1.py"
LOADED = Path(__file__).read_bytes()
ARM_READER_IDENTITY = (7364, "b457f7bea319c603e4881ceccfbf3b650544b37af3b6003725bc153d05fd5dcd")
PROOF = "verified-fourteenth-current-source.json"


def git(root, *args):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, env=env,
                          check=True, capture_output=True, timeout=30).stdout


def captured(root, names):
    result = {}
    for name in sorted(names):
        path = root / name
        before = path.stat()
        raw = projection.read_regular(path)
        after = path.stat()
        physical = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                                 item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        projection.require(physical(before) == physical(after), "current Worker source changed while read: " + name)
        result[name] = (raw, physical(after))
    return result


@contextmanager
def current_view(root):
    from hia.tests.worker_audit_verified_fourteenth_parent import fixture_sources

    root = Path(root)
    projection.require(root.is_absolute() and root.resolve(strict=True) == root,
                       "canonical current Worker source root required")
    material = fixture_sources(root)
    projection.require(material[SELF] == LOADED
                       and projection.identity(material[arm.READER]) == ARM_READER_IDENTITY
                       and material[arm.READER] == arm.LOADED,
                       "executing Worker source-view or frozen ARM inverse reader differs")
    transition = arm.contract(root)
    leaf = projection.leaf_integration.contract(root)
    git(root, "merge-base", "--is-ancestor", arm.PREDECESSOR, "HEAD")
    head = git(root, "rev-parse", "HEAD")
    recovered = {}
    for name, row in transition["sources"].items():
        physical = projection.read_regular(root / name)
        previous = arm.inverse(name, physical, transition)
        projection.require(arm.identity(previous) == row["previous"] == leaf["sources"][name]["current"]
                           and previous == git(root, "show", arm.PREDECESSOR + ":" + name),
                           "current ARM caller does not recover the exact Git leaf predecessor: " + name)
        recovered[name] = previous
    names = set(material) | set(leaf["sources"]) | set(leaf["support"]) | {
        projection.leaf_integration.READER, projection.leaf_integration.CONTRACT,
        *projection.ROWS, *projection.EXTRA, projection.CAPSULE}
    # Use the original capsule's own named support roster, exactly as binding().
    capsule = projection.read_regular(root / projection.CAPSULE)
    with tempfile.TemporaryDirectory(prefix="trnm-worker-current-leaf-view-") as temporary:
        view = Path(temporary)
        frozen = projection.historical_reader(view, capsule)
        names.update((frozen.AUDIT, frozen.PATH_FORMAT_BOUNDARY, frozen.PATH_FORMAT_NATIVE,
                      frozen.QUERY_OFFSETS_BOUNDARY, frozen.QUERY_OFFSETS_NATIVE,
                      frozen.LOOKUP_BOUNDARY, frozen.LOOKUP_NATIVE,
                      frozen.INDEX_VALIDATION_BOUNDARY, frozen.INDEX_VALIDATION_NATIVE,
                      frozen.QUERY_BOUNDARY, frozen.PROVENANCE_BOUNDARY, frozen.PROVENANCE_NATIVE,
                      *(row[0] for row in frozen.QUERY_NATIVE_SOURCES)))
        before = captured(root, names)
        projection.require(all(before[name][0] == raw for name, raw in material.items()),
                           "physical Worker source changed during current admission")
        for name, (raw, physical) in before.items():
            projection.write(view, name, recovered.get(name, raw))
            (view / name).chmod(stat.S_IMODE(physical[2]))
        proof = {
            "schema": "trnm.worker-audit-current-source-view.v1",
            "physical_root": str(root), "physical_head": head.decode().strip(),
            "arm_predecessor_commit": arm.PREDECESSOR,
            "arm_reader": {"path": arm.READER, "bytes": ARM_READER_IDENTITY[0],
                           "sha256": ARM_READER_IDENTITY[1]},
            "arm_contract": {"path": arm.CONTRACT, "sha256": arm.CONTRACT_SHA256},
            "leaf_contract": {"path": projection.leaf_integration.CONTRACT,
                              "sha256": projection.leaf_integration.CONTRACT_SHA256},
            "source_transitions": transition["sources"],
            "physical_sources": {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                                       "mode": stat.S_IMODE(physical[2])}
                                 for name, (raw, physical) in before.items()},
            "historical_source_is_current": False,
            "original_leaf_reader_changed": False,
        }
        proof_raw = (json.dumps(proof, sort_keys=True, indent=2) + "\n").encode()
        (view / PROOF).write_bytes(proof_raw)
        # The unchanged leaf reader now sees its exact, proved predecessor.
        projection.capture(view)
        try:
            yield view
        finally:
            projection.require(all(projection.read_regular(view / name) == recovered.get(name, raw)
                                   and stat.S_IMODE((view / name).stat().st_mode) == stat.S_IMODE(physical[2])
                                   for name, (raw, physical) in before.items())
                               and projection.read_regular(view / PROOF) == proof_raw,
                               "owned Worker leaf source view changed during history")
            projection.require(captured(root, names) == before and fixture_sources(root) == material
                               and git(root, "rev-parse", "HEAD") == head,
                               "physical current Worker source changed during history")
