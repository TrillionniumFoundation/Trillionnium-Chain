"""Source domains for the complete r4 private Worker qualification.

This contract is additive. The 435-source bridge and historical native owners
are admitted byte for byte; none of their manifests is normalized or rewritten.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from hia.platform.worker_private_consumer_source_v2 import contract as original
from hia.platform.worker_private_consumer_source_v2 import snapshot
from hia.platform.worker_private_consumer_v3 import transform

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-private-consumer-qualification.v3"
REFERENCE_WORKER_COMMIT = "d465b6268f0d37063d86bdd972ea6b005ecee0c6"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
MANIFEST = BOUNDARY + "private_submission_v6_source.json"
BRIDGE_FILES = tuple(BOUNDARY + "private_submission_v6_" + suffix
                     for suffix in ("source.json", "binding.rs", "selfhost.hex", "sections.ld"))
MANIFEST_IDENTITY = {
    "bytes": 196265,
    "sha256": "e00b1bf8c6568e828bffe1d0b3ee4ac03f39e2f3d7e9f248367efabac28d7204",
}
BINDING_IDENTITY = {
    "bytes": 64028,
    "sha256": "da4b1cbc38c4fc352035fffe2a706afb28748ff5e899051b7d7bae35632256db",
}
ARCHIVE_IDENTITY = {
    "bytes": 1405708,
    "sha256": "1ae3857c117013f3a3dfd2ba31494cd3060dfb497140d7d3df7d41882c589e2e",
}
SCRIPT_IDENTITY = {
    "bytes": 438,
    "sha256": "ba9a82f18df0a81ce8c3072dff1b560b1c14c704779dc6a39f395366387e0894",
}
FEATURE = "worker-private-submission-candidate"
PROFILE = "TRNM_WORKER_PRIVATE_SUBMISSION_PROFILE"
PROFILE_VALUE = "selfhost-v6"
SUITES = ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio")
COUNTS = {
    "reference": dict(zip(SUITES, (390, 5, 5))),
    "candidate": dict(zip(SUITES, (398, 5, 5))),
}
DEADLINES = dict(zip(SUITES, (1200, 60, 60)))
RUST_NEEDED = ("libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2")
COMPILER_REPORTS = (
    "hia/qualification/compiler-binding.json",
    "hia/qualification/compiler-cold.json",
    "hia/qualification/compiler-cold-full.json.xz",
)
PREFIXES = (".githooks/", ".github/", "config/", "scripts/", "tests/", "trillionnium/", "hia/")
POLICY = (
    "all tracked root files and complete .githooks/.github/config/scripts/tests/trillionnium/hia "
    "trees, except hia/qualification archives other than the three pinned compiler reports; "
    "all remaining paths stay bound by the genuine full Git tree"
)
SPARSE = ("/*\n!/*/\n" + "".join("/" + name + "\n" for name in PREFIXES)
          + "!/hia/qualification/\n" + "".join("/" + name + "\n" for name in COMPILER_REPORTS))
OWN_FILES = tuple("hia/platform/worker_private_consumer_v3_qualification/" + name for name in (
    "README.md", "contract.py", "checkout.py", "worker.py", "qualify.py",
)) + (
    "hia/tests/test_worker_private_consumer_v3_qualification.py",
    "hia/tests/test_worker_private_consumer_v3_qualification_contract.py",
)
require, identity, read_source, save = (
    original.require, original.identity, original.read_source, original.save,
)


def qualification_environment(base=None):
    env = snapshot.environment() if base is None else dict(base)
    env.update(LC_ALL="C", LANG="C", LANGUAGE="C")
    return env


def active(name):
    original.canonical(name)
    return ("/" not in name or name.startswith(PREFIXES)) and (
        not name.startswith("hia/qualification/") or name in COMPILER_REPORTS
    )


def capture(root, role):
    root = Path(root).resolve(strict=True)
    context = snapshot.context(root, role)
    entries = snapshot.tree_entries(root)
    sources, bindings, omitted = {}, {}, []
    for name, row in entries.items():
        if not active(name):
            omitted.append(name)
            continue
        raw = read_source(root, name)
        require(original.git_blob(raw) == row["blob"], "Actual source differs from Git blob: " + name)
        require(bool((root / name).stat().st_mode & 0o111) == (row["mode"] == "100755"),
                "Actual source mode differs: " + name)
        sources[name], bindings[name] = identity(raw), row
    require(context == snapshot.context(root, role), "Actual source domain changed during capture")
    own = {name: sources[name] for name in OWN_FILES}
    return {
        "context": context, "sources": dict(sorted(sources.items())),
        "git_bindings": dict(sorted(bindings.items())), "materialization_policy": POLICY,
        "qualifier_sources": own, "qualifier_sources_separately_bound": True,
        "active_source_count": len(sources), "genuine_tree_entries": len(entries),
        "unmaterialized_tree_paths": len(omitted),
        "unmaterialized_path_roster": identity(("\n".join(sorted(omitted)) + "\n").encode()),
        "all_active_sources_match_genuine_git_blobs": True,
        "complete_archive_payload_checkout_claimed": False,
    }


def manifest(root):
    raw = read_source(root, MANIFEST)
    require(identity(raw) == MANIFEST_IDENTITY, "Fixed r4 source manifest changed")
    data = original.unique_json(raw)
    require(data["schema"] == "trnm.worker-private-submission-rust-bridge.v6"
            and len(data["sources"]) == 435 and len(data["candidate_sources"]) == 9
            and data["archive"] == ARCHIVE_IDENTITY
            and data["linker_script"] == SCRIPT_IDENTITY
            and data["complete_continuation_objects"] == 19
            and data["genuine_hia_objects"] == 11
            and len(data["public_entries"]) == 23
            and len(data["static_owner"]["defined_globals"]) == 43,
            "Fixed r4 source/owner shape differs")
    require(identity(read_source(root, BRIDGE_FILES[1])) == BINDING_IDENTITY,
            "Fixed r4 typed binding changed")
    require(identity(bytes.fromhex(read_source(root, BRIDGE_FILES[2]).decode())) == ARCHIVE_IDENTITY,
            "Fixed r4 delivered archive changed")
    require(identity(read_source(root, BRIDGE_FILES[3])) == SCRIPT_IDENTITY,
            "Fixed r4 linker script changed")
    return data


def reference_admission(root):
    root = Path(root).resolve(strict=True)
    data = manifest(root)
    # This is the already reviewed admission implementation at its actual path,
    # not a ROOT override, generated reference projection or patched legacy gate.
    path = root / "scripts/refresh_distributed_source_inventory.py"
    spec = importlib.util.spec_from_file_location("private_v6_inventory_admission", path)
    require(spec is not None and spec.loader is not None, "Missing current inventory admission")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    admitted = module.private_submission_v6_inputs()
    require(set(admitted) == set(data["sources"]) | set(BRIDGE_FILES)
            and len(admitted) == 439, "Original v6 inventory closure differs")
    expected = transform.preview(root)
    require({name: identity(raw) for name, raw in expected.items()} == data["candidate_sources"],
            "Actual r4 transform differs from fixed effective source identities")
    return {
        "manifest": MANIFEST_IDENTITY, "original_sources": data["sources"],
        "candidate_sources": data["candidate_sources"],
        "bridge_files": {name: identity(read_source(root, name)) for name in BRIDGE_FILES},
        "archive": ARCHIVE_IDENTITY, "original_count": 435, "candidate_count": 9,
        "original_inventory_admission_count": 439,
        "old_owner_manifests_rewritten": False,
    }


def effective_admission(root, role):
    require(role in COUNTS, "Unknown actual Worker role")
    data = manifest(root)
    expected = dict(data["sources"])
    if role == "candidate":
        expected.update(data["candidate_sources"])
    for name, wanted in expected.items():
        require(identity(read_source(root, name)) == wanted, "Actual r4 source drift: " + name)
    generated = set(data["candidate_sources"]) - set(transform.ORIGINALS)
    require(len(generated) == 5 and len(expected) == (435 if role == "reference" else 440),
            "Actual effective source union differs")
    if role == "reference":
        require(all(not (Path(root) / name).exists() for name in generated),
                "Original source domain already contains generated candidate files")
        reference_admission(root)
    else:
        restored = transform.inverse({name: read_source(root, name)
                                      for name in data["candidate_sources"]})
        require(set(restored) == set(transform.ORIGINALS), "Candidate inverse roster differs")
    interval = {**expected, **{name: identity(read_source(root, name)) for name in BRIDGE_FILES}}
    return {"role": role, "sources": dict(sorted(interval.items())),
            "source_count": len(interval), "original_sources": 435, "candidate_sources": 9,
            "archive": ARCHIVE_IDENTITY, "current_bytes_are_inverse_projection": False}


def bind_original_worker(root):
    """Bind the complete original Worker crate to its retained genuine producer."""
    root = Path(root).resolve(strict=True)
    require(snapshot.git(root, "cat-file", "-t", REFERENCE_WORKER_COMMIT) == b"commit\n",
            "The retained original Worker producer commit must be available")
    prefixes = ("trillionnium/crates/trnm-worker-agent/", "trillionnium/crates/trnm-types/")
    exact = {"trillionnium/Cargo.toml", "trillionnium/Cargo.lock"}
    raw = snapshot.git(root, "ls-tree", "-r", "-z", REFERENCE_WORKER_COMMIT, "--",
                       *(name[:-1] for name in prefixes), *sorted(exact))
    expected = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, name = record.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        name = name.decode()
        original.canonical(name)
        require(kind == "blob" and mode in ("100644", "100755") and name not in expected,
                "Original Worker producer tree is malformed")
        expected[name] = {"mode": mode, "blob": blob}
    actual = {name: row for name, row in snapshot.tree_entries(root).items()
              if name in exact or name.startswith(prefixes)}
    require(expected and actual == expected, "Complete original Worker or its retained tests changed")
    return {"genuine_commit": REFERENCE_WORKER_COMMIT, "git_entries": expected,
            "all_worker_source_and_test_paths_preserved": True,
            "current_head_relabelled_as_historical_original": False}


def bind_domains(reference, candidate, reference_root, candidate_root):
    before, after = snapshot.tree_entries(reference_root), snapshot.tree_entries(candidate_root)
    data = manifest(reference_root)
    effective = data["candidate_sources"]
    added = set(effective) - set(transform.ORIGINALS)
    require(snapshot.git(candidate_root, "show", "-s", "--format=%P", "HEAD").decode().strip()
            == reference["context"]["head"], "Candidate is not a real single child of the reference")
    require(set(after) == set(before) | added
            and all(after[name] == before[name] for name in before if name not in effective),
            "Candidate changed an unreviewed full Git tree entry")
    require({name for name in before if after[name] != before[name]} == set(transform.ORIGINALS),
            "Candidate ordinary-source changes differ from the reviewed four paths")
    require(all(after[name]["mode"] == "100644" for name in effective),
            "Candidate effective source mode differs")
    proof = transform.admit(reference_root, candidate_root)
    require(proof["candidate_sources"] == effective, "Candidate effective source identities differ")
    require(reference["qualifier_sources"] == candidate["qualifier_sources"],
            "Candidate changed the separately bound qualifier")
    return {"schema": SCHEMA, "reference": reference["context"], "candidate": candidate["context"],
            "effective_sources": effective, "inverse": proof["inverse"],
            "full_git_tree_changes": sorted(effective), "four_modified_five_added": True,
            "unreviewed_tree_changes": [], "projection_used_as_current_source": False}


def selected_pack_scope(root):
    data = manifest(root)
    generated = sorted(set(data["candidate_sources"]) - set(data["sources"]))
    inventory_path = "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
    raw = read_source(root, inventory_path)
    require(len(generated) == 5, "Selected delivery source addition roster changed")
    # An ordinary embedded pack is not the selected consumer source domain.
    # This qualifier does not synthesize a selected pack or mark that open route accepted.
    present = [name for name in generated if ('"' + name + '"').encode() in raw]
    return {"status": "OPEN", "ordinary_inventory": identity(raw),
            "required_generated_sources": {name: data["candidate_sources"][name] for name in generated},
            "generated_paths_present_in_ordinary_inventory": present,
            "selected_constructor_qualified": False, "selected_pack_acceptance": False,
            "actual_candidate_git_commit_is_separately_bound": True,
            "reason": "No separately qualified selected-candidate distributed source-pack constructor is bound."}
