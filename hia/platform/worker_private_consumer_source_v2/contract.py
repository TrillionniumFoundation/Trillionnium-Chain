"""Explicit candidate/reference source contract for a future private consumer.

This first version admits only the identity inverse of the retained Worker main
payload. It never redirects a legacy module's ROOT or relabels reference bytes
as the current candidate. Historical manifests and typed bindings remain raw.
"""
from __future__ import annotations

from hashlib import sha1, sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-private-consumer-source.v2"
REFERENCE_COMMIT = "cd269c1a2bec55c784a05e18c4673f8712e52206"
REFERENCE_TREE = "607d3e27a76c37020dd12953eb83198727f1a377"
ORIGINAL_COMMIT = "906e6320803fc3218f0f3b87de4d1c714873b2c4"
ORIGINAL_RUST_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
MAIN = "trillionnium/crates/trnm-worker-agent/src/main.rs"
RETAINED = "hia/platform/worker_private_consumer_source_v2/original_main.rs"
MAIN_IDENTITY = {"bytes": 70819,
                 "sha256": "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"}
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
COUNTS = {"task_lock": 109, "ack_append": 138, "log_append": 167}
UNION_COUNT = 231
STATIC_ARCHIVE = {"bytes": 1381714,
                  "sha256": "324523d0509ea25ad66e270d12ab53cf6b37333e31cd0c53cb482aceef9a50e7"}
DYNAMIC_IMAGE = {"bytes": 1378752,
                 "sha256": "67b553e01c9b106bbe979de71f081fbf550db9ea2c6775a4edc88f799b9e784b"}
# These are raw file identities, not regenerated or normalized projections.
RAW_BINDINGS = {
    "task_lock_source.json": (19091, "ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068"),
    "task_lock_binding.rs": (15232, "29808015651f80de7ff11e6cc2ff6c633c4023ca69236998f4473283924cb1fc"),
    "task_lock_selfhost.hex": (104086, "515437bfecc8d367982e3951c02cc09dc7c9221747afea787daf7bf60dd59fab"),
    "task_lock_sections.ld": (445, "f9ef7382ccca8a3e6235bc20d7ae21dff7c0da40f49b193722c5a8590cd74fd1"),
    "ack_append_source.json": (30300, "027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513"),
    "ack_append_binding.rs": (19322, "0787d4ae153a3bd6c50a1ac7b90f8bab62a14335ef33950d1007ecd780400767"),
    "ack_append_selfhost.hex": (594695, "f8e28d4fbd25ac3179643ff3ce16b4c182d5b632332b6ee1f21a2be0ad8ae99c"),
    "ack_append_sections.ld": (492, "e1eb8cd2e06c14ee14a5de51f6689d9915ecbcdec046bb2c6b2aecf8c9c89713"),
    "log_append_source.json": (31666, "392935f5118437967494a3b3dab9b9709648ef9842df05dbeb13b6c59790294e"),
    "log_append_binding.rs": (23698, "b7f45372fb9140b419da97b392df68afc53e95ff9effb175b096b7b0b6e7d910"),
    "log_append_selfhost.hex": (177248, "342b4fff55b339f2e65db6ecc67f7ce5c06ccb2d2ffd4a51897316806552b7c9"),
}
ARCHIVES = {
    "task_lock": {"bytes": 51506, "sha256": "8a2e8a394f8a26fe9929775785bfe1be6382434aeaa879855a54f6275fe945ce"},
    "ack_append": {"bytes": 294282, "sha256": "9697a14c13884190ad6d10b786eacfeb581d9248bc042f28db16f89ba743dc08"},
    "log_append": {"bytes": 87710, "sha256": "4068a69b7fc770774939f4d66da0ec311dfb0728d8c592567c8833e38ebec556"},
}
LEGACY_RAW_GATES = {
    "hia/platform/worker_journal_ack_decode/original.py": (11012, "f9706c57e13878f5291ad8c0ab3073900be74e47fc785f564681a53a5dc90d7a"),
    "hia/platform/worker_journal_ack_encode/original.py": (11915, "f890aa2064ecfb3f331d3402002cb56ab13e0cf94d98b4dabb11f1ed347d2059"),
    "hia/platform/worker_journal_ack_lookup/original.py": (3955, "a01e882cbc99b3b2837056ece4f3877c6e8ddfc614ebe8125eb86b0ee2082718"),
    "hia/platform/worker_journal_ingress_decode/original.py": (11576, "cd8084c8082d9a4d30bf00e6df019fb33adba5bcf2ccfd4c4c295280ae2ab7cb"),
    "hia/platform/worker_journal_log_encode/original.py": (13591, "d1e6a35eeb66bf8ce022a4444ac08230556e501920582f41a7cb2c0f8c2fb6ba"),
    "hia/platform/worker_journal_next_task/original.py": (15388, "d338c15d35bfa8a41e9cb234489365ca26720f569552e89cd8590f47260246ef"),
    "hia/platform/worker_journal_replace/original.py": (8511, "b76ee07d74948c8aadd3f4c43006e05853a15a074ee1fecaca2ff08a37388c06"),
    "hia/platform/worker_journal_submission_decode/original.py": (12940, "35a9bb827bd69c79f6827561e308bb94e19cc2411214c30382319345a7422886"),
    "hia/platform/worker_task_lock/contract.py": (1747, "5b6d467127a86411714919064ffbf4548fd77c8a64666a320c53fb82590bb242"),
    "hia/tests/test_worker_clock.py": (14011, "b747b44533e40759c3b02f0e835272af2b026dc8b374613842fff08dac36f2c6"),
    "hia/tests/test_worker_commitment_hash.py": (25491, "d15acf9e51b6504d15cd1f7d1b25d1b1330a12611051d4959b0a30073fca7b0d"),
    "hia/tests/test_worker_execute_payload_digest.py": (12559, "77ff8377ce7d3b20e5e51913a7e021d66d9a825578b05c02bd4f1f6a69c24a07"),
    "hia/tests/test_worker_journal_ack_set.py": (21086, "2cb783a8130ea6b839a4f8322993deb269265344d67290b4985d0690c06e2c9b"),
    "hia/tests/test_worker_journal_ingress_encode.py": (28446, "b69d4f5336aa4ad76b18d98d6cac2fa67a8f393ccee59232320ec781a30e77e4"),
    "hia/tests/worker_adapter_tx_receipt_probe.py": (12723, "57c651f37c6bc6965bedcd604227d11676381019bd51312329197e976006841e"),
    "hia/tests/worker_automatic_submission_replay_original.py": (12021, "94c054e4e981aef1bd2171b56b7fadd3f521be9262883f044960ee49a30061c1"),
}
PACKAGE_FILES = (
    "README.md", "contract.py", "controls.py", "original_main.rs", "qualify.py",
    "reference_probe.py", "snapshot.py",
)
TEST = "hia/tests/test_worker_private_consumer_source_v2.py"
MAX_SOURCE_BYTES = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def valid_identity(value):
    return (type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= MAX_SOURCE_BYTES
            and type(value["sha256"]) is str
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None)


def canonical(name):
    require(type(name) is str and bool(name), "Empty or non-string source path")
    path = PurePosixPath(name)
    require(not path.is_absolute() and path.as_posix() == name and name != "."
            and ".." not in path.parts and not any(char in name for char in "\\\r\n\0"),
            "Noncanonical source path: " + repr(name))
    return name


def unique_json(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "Duplicate JSON field")
        return result
    return json.loads(raw, object_pairs_hook=unique)


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def read_source(root, name):
    """Read an ordinary singly linked source, retaining no mutable alias."""
    canonical(name)
    root = Path(root)
    require(root.is_absolute() and root.is_dir(), "Source root must be an existing absolute directory")
    path = root
    for part in PurePosixPath(name).parts:
        path = path / part
        require(not path.is_symlink(), "Symlink source path: " + name)
    named = path.lstat()
    require(stat.S_ISREG(named.st_mode) and named.st_nlink == 1
            and named.st_size <= MAX_SOURCE_BYTES, "Missing, aliased or oversized source: " + name)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as held:
        before = os.fstat(held.fileno())
        require((before.st_dev, before.st_ino, before.st_size, before.st_nlink)
                == (named.st_dev, named.st_ino, named.st_size, 1), "Source open changed: " + name)
        raw = held.read(MAX_SOURCE_BYTES + 1)
        after = os.fstat(held.fileno())
    final = path.lstat()
    def stable(info):
        return (info.st_dev, info.st_ino, info.st_size, info.st_nlink, info.st_mode,
                info.st_mtime_ns, info.st_ctime_ns)
    require(len(raw) == named.st_size and stable(before) == stable(after)
            and stable(named) == stable(final),
            "Source read changed: " + name)
    return raw


def source_map(root, names):
    names = list(names)
    require(len(names) == len(set(names)), "Repeated source path")
    return {name: identity(read_source(root, name)) for name in sorted(names)}


def validate_map(value):
    require(type(value) is dict and bool(value), "Missing source map")
    for name, expected in value.items():
        canonical(name)
        require(valid_identity(expected), "Invalid source identity: " + name)
    return value


def require_map(root, expected, role):
    validate_map(expected)
    observed = source_map(root, expected)
    require(observed == expected, role + " source drift")
    return observed


def require_interval(before, after, role):
    validate_map(before)
    validate_map(after)
    require(before == after, role + " source interval changed")


def join_manifests(manifests):
    require(set(manifests) == set(COUNTS), "Historical manifest family differs")
    combined = {}
    for kind, count in COUNTS.items():
        sources = validate_map(manifests[kind]["sources"])
        require(len(sources) == count, "Historical source roster differs: " + kind)
        for name, expected in sources.items():
            require(name not in combined or combined[name] == expected,
                    "Historical source union conflict: " + name)
            combined[name] = expected
    require(len(combined) == UNION_COUNT, "Historical source union count differs")
    require(combined.get(MAIN) == MAIN_IDENTITY, "Historical main source differs")
    return dict(sorted(combined.items()))


def historical(root):
    observed, manifests = {}, {}
    legacy = {}
    for name, (size, digest) in LEGACY_RAW_GATES.items():
        expected = {"bytes": size, "sha256": digest}
        require(identity(read_source(root, name)) == expected, "Original raw source gate changed: " + name)
        legacy[name] = expected
    for name, (size, digest) in RAW_BINDINGS.items():
        raw = read_source(root, BOUNDARY + name)
        expected = {"bytes": size, "sha256": digest}
        require(identity(raw) == expected, "Raw historical binding changed: " + name)
        observed[BOUNDARY + name] = expected
        if name.endswith("_source.json"):
            manifests[name.removesuffix("_source.json")] = unique_json(raw)
    union = join_manifests(manifests)
    require_map(root, union, "Historical")
    for kind, manifest in manifests.items():
        encoded = read_source(root, BOUNDARY + kind + "_selfhost.hex")
        archive = bytes.fromhex(encoded.decode("ascii"))
        require(manifest["archive"] == ARCHIVES[kind] == identity(archive)
                and archive.startswith(b"!<arch>\n"), "Historical archive differs: " + kind)
    return {"raw_bindings": dict(sorted(observed.items())), "legacy_raw_gates": legacy, "sources": union,
            "source_counts": dict(COUNTS), "union_count": len(union),
            "archives": ARCHIVES}


def identity_inverse(candidate, reference, retained):
    require(identity(reference) == MAIN_IDENTITY and reference == retained,
            "Retained original main payload differs")
    require(candidate == reference, "Only the identity main inverse is admitted")
    return {"schema": "trnm.worker-private-main-identity-inverse.v2",
            "kind": "identity", "path": MAIN, "retained_path": RETAINED,
            "candidate_raw": identity(candidate), "reference_raw": identity(reference),
            "inverse_raw": identity(candidate), "retained_raw": identity(retained),
            "edits": [], "raw_candidate_is_reference": True,
            "projected_bytes_claimed_as_current": False}


def validate_inverse(proof):
    expected = {"schema": "trnm.worker-private-main-identity-inverse.v2",
                "kind": "identity", "path": MAIN, "retained_path": RETAINED,
                "candidate_raw": MAIN_IDENTITY, "reference_raw": MAIN_IDENTITY,
                "inverse_raw": MAIN_IDENTITY, "retained_raw": MAIN_IDENTITY,
                "edits": [], "raw_candidate_is_reference": True,
                "projected_bytes_claimed_as_current": False}
    require(proof == expected, "Unsupported or stale main inverse")


def require_reference_context(context):
    require(context["role"] == "reference" and context["head"] == REFERENCE_COMMIT
            and context["tree"] == REFERENCE_TREE and context["clean_worktree"] is True,
            "Reference is not the actual frozen static-owner source checkout")


def compare_domains(candidate, reference):
    validate_map(candidate)
    validate_map(reference)
    shared = set(candidate) & set(reference)
    return {"candidate_only": sorted(set(candidate) - set(reference)),
            "reference_only": sorted(set(reference) - set(candidate)),
            "shared_raw_differences": {name: {"candidate": candidate[name], "reference": reference[name]}
                                       for name in sorted(shared) if candidate[name] != reference[name]},
            "shared_equal_count": sum(candidate[name] == reference[name] for name in shared)}


def git_blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def validate_capsule(value, candidate, reference, history, inverse):
    """Admit two actual domains; no caller-supplied projected candidate map."""
    require(value["schema"] == SCHEMA, "Unexpected private consumer source schema")
    require_reference_context(reference["context"])
    require(value["candidate"] == candidate and value["reference"] == reference,
            "Candidate/reference source domain differs")
    require(value["historical"] == history and history["union_count"] == UNION_COUNT,
            "Historical binding or union omitted from capsule")
    expected_bindings = {BOUNDARY + name: {"bytes": size, "sha256": digest}
                         for name, (size, digest) in sorted(RAW_BINDINGS.items())}
    require(history["raw_bindings"] == expected_bindings and history["source_counts"] == COUNTS
            and history["archives"] == ARCHIVES and len(validate_map(history["sources"])) == UNION_COUNT,
            "Historical raw binding constants differ")
    expected_gates = {name: {"bytes": size, "sha256": digest} for name, (size, digest) in LEGACY_RAW_GATES.items()}
    require(history["legacy_raw_gates"] == expected_gates, "Original sixteen raw source gates differ")
    for name, expected in {**history["sources"], **history["raw_bindings"], **expected_gates}.items():
        require(candidate["sources"].get(name) == reference["sources"].get(name) == expected,
                "Historical source missing from an actual domain: " + name)
    require(value["inverse"] == inverse, "Main inverse differs")
    validate_inverse(inverse)
    require(value["domain_comparison"] == compare_domains(candidate["sources"], reference["sources"]),
            "Raw candidate/reference difference roster differs")
    require(value["original_main_origin"] == {
        "commit": ORIGINAL_COMMIT, "rust_tree": ORIGINAL_RUST_TREE,
        "path": MAIN, "payload": MAIN_IDENTITY, "retained_path": RETAINED,
    }, "Original body origin differs")
    require(value["scope"] == {
        "candidate_source_is_actual_raw": True, "reference_source_is_actual_raw": True,
        "historical_raw_bindings_unchanged": True, "identity_inverse_only": True,
        "worker_runtime_selection": False, "worker_error_abi_equivalence": False,
        "clock_unwind_poisoning_equivalence": False, "original_full_test_suite_executed": False,
        "ptrace_invoked": False, "production_activation": False,
    }, "Unqualified private consumer scope")
