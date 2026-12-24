"""A selected source carrier with distinct original and effective byte domains."""
from __future__ import annotations

from hashlib import sha1
from pathlib import Path
import re
from types import SimpleNamespace

from hia.platform.worker_private_consumer_source_v2 import contract as common, snapshot

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-private-consumer-selected-source-pack.v2"
GENERATOR = "scripts/refresh_distributed_source_inventory.py"
GENERATOR_IDENTITY = {
    "bytes": 30800,
    "sha256": "2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d",
}
DELIVERY_SUPPORT = {
    GENERATOR: "unchanged native-source admission program",
    "tests/fuzz/fuzz_targets/support/work_certificate.rs": "ordinary Node path module required by workspace formatting",
    "hia/platform/worker_private_manual_pending_error_bridge/adapter_tests.rs":
        "unchanged manual-pending bridge test module required by workspace formatting",
    "hia/platform/worker_private_pending_error_bridge/adapter_tests.rs":
        "unchanged pending bridge test module required by workspace formatting",
}
INVENTORY = "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
TRANSFORM = "hia/platform/worker_private_consumer_v3/transform.py"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
MANIFEST = BOUNDARY + "private_submission_v6_source.json"
R4_IDENTITY = {
    "bytes": 196265,
    "sha256": "e00b1bf8c6568e828bffe1d0b3ee4ac03f39e2f3d7e9f248367efabac28d7204",
}
ADMISSIONS = (
    ("task_lock_inputs", 113), ("ack_append_inputs", 142), ("log_append_inputs", 171),
    ("ingress_flush_update_inputs", 18), ("private_owner_bridge_inputs", 375),
    ("private_submission_v6_inputs", 439),
)
ORDINARY = tuple("trillionnium/crates/trnm-worker-agent/" + name for name in (
    "Cargo.toml", "build.rs", "src/commit_salt.rs", "src/main.rs",
))
GENERATED = tuple("trillionnium/crates/trnm-worker-agent/" + name for name in (
    "private_submission_v6_build.rs", "src/private_native_v6/custody.rs",
    "src/private_submission_consumer_tests.rs", "src/private_submission_dispatch.rs",
    "src/private_submission_v6.rs",
))
OWN = tuple("hia/platform/worker_private_consumer_source_pack_v1/" + name for name in (
    "README.md", "contract.py", "pack.py", "qualify.py",
)) + ("hia/tests/test_worker_private_consumer_source_pack_v1.py",)
require, identity, read, save = common.require, common.identity, common.read_source, common.save


def git_object(kind, raw):
    return sha1(kind.encode("ascii") + b" " + str(len(raw)).encode("ascii") + b"\0" + raw,
                usedforsecurity=False).hexdigest()


def tree_identity(entries):
    """Recompute retained real tree identities; create no Git objects."""
    require(isinstance(entries, dict) and entries, "Empty retained Git tree")
    directories = {}
    for name, row in entries.items():
        common.canonical(name)
        require(isinstance(row, dict) and set(row) == {"mode", "blob"}
                and row["mode"] in ("100644", "100755")
                and re.fullmatch(r"[0-9a-f]{40}", row["blob"]) is not None,
                "Invalid retained Git tree entry")
        node = directories
        parts = name.split("/")
        for part in parts[:-1]:
            child = node.setdefault(part, {})
            require(isinstance(child, dict), "Git file/directory prefix collision")
            node = child
        require(parts[-1] not in node, "Duplicate retained Git tree entry")
        node[parts[-1]] = (row["mode"], row["blob"])

    def visit(node):
        rows = []
        for name, value in node.items():
            encoded = name.encode("utf-8")
            if isinstance(value, dict):
                mode, digest, order = "40000", visit(value), encoded + b"/"
            else:
                mode, digest = value
                order = encoded
            rows.append((order, mode.encode("ascii") + b" " + encoded + b"\0" + bytes.fromhex(digest)))
        return git_object("tree", b"".join(raw for _, raw in sorted(rows)))

    return visit(directories)


def proof(root, context):
    entries = snapshot.tree_entries(root)
    raw = snapshot.git(root, "cat-file", "commit", context["head"])
    result = {key: context[key] for key in ("role", "head", "tree", "origin")}
    result.update(commit_hex=raw.hex(), entries=entries)
    verify_proof(result, expected_head=context["head"], role=context["role"])
    return result


def verify_proof(value, *, expected_head, role):
    require(isinstance(value, dict)
            and set(value) == {"role", "head", "tree", "origin", "commit_hex", "entries"}
            and value["role"] == role and value["head"] == expected_head
            and re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None
            and value["origin"] in snapshot.ORIGINS
            and isinstance(value["commit_hex"], str)
            and len(value["commit_hex"]) <= 2 * (1 << 20)
            and re.fullmatch(r"(?:[0-9a-f]{2})+", value["commit_hex"]) is not None,
            "Retained real Git commit identity or role differs")
    raw = bytes.fromhex(value["commit_hex"])
    require(git_object("commit", raw) == expected_head and b"\n\n" in raw,
            "Retained commit bytes do not match the expected genuine commit")
    headers = raw.split(b"\n\n", 1)[0].splitlines()
    trees = [line[5:].decode("ascii") for line in headers if line.startswith(b"tree ")]
    parents = [line[7:].decode("ascii") for line in headers if line.startswith(b"parent ")]
    require(trees == [value["tree"]] and re.fullmatch(r"[0-9a-f]{40}", value["tree"])
            and all(re.fullmatch(r"[0-9a-f]{40}", parent) for parent in parents)
            and tree_identity(value["entries"]) == value["tree"],
            "Full retained Git tree does not match its genuine commit")
    return parents


def verify_pair_proof(reference, candidate, *, expected_reference, expected_candidate):
    verify_proof(reference, expected_head=expected_reference, role="reference")
    parents = verify_proof(candidate, expected_head=expected_candidate, role="candidate")
    require(parents == [expected_reference] and expected_reference != expected_candidate,
            "Selected source commit is not the genuine reference's single child")
    before, after = reference["entries"], candidate["entries"]
    require(set(after) == set(before) | set(GENERATED)
            and not set(GENERATED) & set(before)
            and {name for name in before if before[name] != after[name]} == set(ORDINARY)
            and all(before[name] == after[name] for name in before if name not in ORDINARY)
            and all(after[name]["mode"] == "100644" for name in (*ORDINARY, *GENERATED)),
            "Full Git-tree change is not exactly four reviewed modifications and five additions")


def load_module(root, name, expected):
    raw = read(root, name)
    require(identity(raw) == expected, "Pinned admission program changed: " + name)
    namespace = {"__file__": str(Path(root) / name), "__name__": "retained_source_pack_admission"}
    exec(compile(raw, str(Path(root) / name), "exec", dont_inherit=True), namespace)
    return SimpleNamespace(**namespace)


def reference_admission(root, *, check_render=False):
    """Run unchanged legacy/current admission on actual original payload bytes."""
    generator = load_module(root, GENERATOR, GENERATOR_IDENTITY)
    closures, names = {}, set(generator.WORKER_STATIC_INPUTS)
    for function, count in ADMISSIONS:
        admitted = getattr(generator, function)()
        require(isinstance(admitted, set) and len(admitted) == count,
                "Frozen native source admission count differs: " + function)
        closures[function] = sorted(admitted)
        names.update(admitted)
    require(len(names) == 466, "Complete unchanged original admission and legacy input union differs")
    raw = read(root, MANIFEST)
    require(identity(raw) == R4_IDENTITY, "Frozen r4 manifest changed")
    data = common.unique_json(raw)
    require(len(data["sources"]) == 435 and len(data["candidate_sources"]) == 9
            and set(data["candidate_sources"]) == set(ORDINARY) | set(GENERATED),
            "Frozen original/effective source roster differs")
    if check_render:
        require(read(root, INVENTORY) == generator.render().encode(),
                "Original embedded inventory requires its unchanged refresh gate")
    return {"closures": closures, "union": sorted(names), "manifest": data,
            "generator": GENERATOR_IDENTITY, "original_v6_inputs": 439,
            "frozen_source_manifest": R4_IDENTITY}


def source_pair(reference, candidate):
    admitted = reference_admission(reference)
    data = admitted["manifest"]
    transform = load_module(reference, TRANSFORM, data["sources"][TRANSFORM])
    expected = transform.preview(reference)
    require({name: identity(raw) for name, raw in expected.items()} == data["candidate_sources"],
            "Reviewed effective source preview differs")
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Selected payload differs from the reviewed nine files")
    recovered = transform.inverse(actual)
    require(set(recovered) == set(ORDINARY)
            and all(recovered[name] == read(reference, name) for name in ORDINARY),
            "Complete inverse does not recover the actual original source payload")
    for name in admitted["union"]:
        wanted = data["candidate_sources"].get(name, identity(read(reference, name)))
        require(identity(read(candidate, name)) == wanted,
                "Selected source changed an unmodified admitted input: " + name)
    effective = {**data["sources"], **data["candidate_sources"]}
    require(len(effective) == 440
            and all(identity(read(candidate, name)) == wanted for name, wanted in effective.items()),
            "Selected 440-source effective domain differs")
    selected_generator = load_module(candidate, GENERATOR, GENERATOR_IDENTITY)
    try:
        selected_generator.private_submission_v6_inputs()
    except ValueError as error:
        require("private submission v6 source identity differs:" in str(error),
                "Selected original-route refusal occurred at the wrong boundary")
        refusal = str(error)
    else:
        raise ValueError("The original-only admission accepted selected Worker sources")
    support = {name: identity(read(reference, name)) for name in DELIVERY_SUPPORT}
    require(all(identity(read(candidate, name)) == wanted for name, wanted in support.items()),
            "Selected delivery support differs from its actual original bytes")
    return {"legacy_admission_counts": {name: len(rows) for name, rows in admitted["closures"].items()},
            "original_admission_union": 466, "original_v6_inputs": 439,
            "effective_v6_sources": 440, "effective_sources_and_artifacts": 444,
            "candidate_sources": data["candidate_sources"],
            "inverse": {name: identity(raw) for name, raw in recovered.items()},
            "delivery_support_sources": support,
            "original_only_selected_refusal": refusal, "legacy_pins_changed": False,
            "inverse_used_as_current_selected_bytes": False}


def inventory_names(raw):
    text = raw.decode("utf-8")
    names = re.findall(r'^        "([A-Za-z0-9_./+\-]+)",$', text, re.MULTILINE)
    require(names and names == sorted(set(names)), "Original inventory path roster is ambiguous")
    lines = ["// Embedded exact bytes. Regenerate inventory when adding native source files.",
             "pub const FILES: &[(&str, &[u8])] = &["]
    for name in names:
        common.canonical(name)
        lines.extend(("    (", '        "' + name + '",', "        include_bytes!(concat!(",
                      '            env!("CARGO_MANIFEST_DIR"),', '            "/../../../' + name + '"',
                      "        )),", "    ),"))
    require(raw == ("\n".join(lines + ["];", ""])).encode(),
            "Original include-bytes syntax differs from the pinned generator")
    return names


def selected_inventory(names, reference_head, candidate_head):
    require(names == sorted(set(names)) and set(GENERATED) <= set(names),
            "Selected inventory must include every generated source")
    require(set(DELIVERY_SUPPORT) <= set(names), "Selected inventory omitted explicit delivery support")
    for name in names:
        common.canonical(name)
        require(re.fullmatch(r"[A-Za-z0-9_./+\-]+", name) is not None,
                "Unsupported selected inventory source path")
    require(reference_head != candidate_head
            and all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (reference_head, candidate_head)),
            "Selected inventory requires real commit identities")
    rows = ["// Derived selected source inventory v2; the original inventory remains unchanged.",
            'pub const SCHEMA: &str = "' + SCHEMA + '";',
            'pub const REFERENCE_HEAD: &str = "' + reference_head + '";',
            'pub const CANDIDATE_HEAD: &str = "' + candidate_head + '";',
            "pub const SELECTED_FILES_V2: &[(&str, &[u8])] = &["]
    for name in names:
        rows.extend(("    (", '        "' + name + '",', "        include_bytes!(concat!(",
                     '            env!("CARGO_MANIFEST_DIR"),', '            "/../../../' + name + '"',
                     "        )),", "    ),"))
    return ("\n".join(rows + ["];", ""])).encode()


def payload_snapshot(root, expected, proof_entries):
    root = Path(root).resolve(strict=True)
    expected = sorted(expected)
    require(len(expected) == len(set(expected)) and ".git" not in expected,
            "Ambiguous or Git-bearing source payload")
    actual = sorted(path.relative_to(root).as_posix() for path in root.rglob("*")
                    if not path.is_dir() or path.is_symlink())
    require(actual == expected, "Source payload contains missing, extra or linked entries")
    directories = {parent.as_posix() for name in expected for parent in Path(name).parents
                   if parent.as_posix() != "."}
    require({path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_dir()}
            == directories, "Source payload contains an extra or missing directory")
    result = {}
    for name in expected:
        raw = read(root, name)
        row = proof_entries[name]
        require(common.git_blob(raw) == row["blob"]
                and bool((root / name).stat().st_mode & 0o111) == (row["mode"] == "100755"),
                "Delivered bytes or mode differ from the genuine Git entry: " + name)
        result[name] = {"mode": row["mode"], **identity(raw)}
    return result
