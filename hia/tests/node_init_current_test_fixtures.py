"""Private, exact Node17/18 helpers; the historical providers remain unchanged.

Only the two version assertions in the four published inert artifact checks are
adapted. The two current suites recover their complete retained sources by
reversing the import and one explicit fixture registration. Their old data views
come from exact Git objects and complete retained inverses. No Cargo, Node or
native entry is executed by this fixture provider.
"""
from __future__ import annotations
import ast
import builtins
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import types

PROFILES = json.loads(r'''{
  "17": {
    "pins": {
      "node_init_elf": [
        24728,
        "ccdd2b4a4fbb9d251eec61dac57939ddcd4bddd1fbef0f10a767cd368b8c7f90"
      ],
      "qualification_common": [
        41857,
        "efdbb5c0f5a774d6b8be5b0507ad6fb91437a9fa8625d7e1e9b61421b7027a27"
      ],
      "qualification_controller": [
        8643,
        "b17fc6870fbc3dabd8bee355d91364d924312b02c8646ae1c7b044b2d8d73778"
      ],
      "qualify": [
        26332,
        "d5288320b632e8c09a164066747870bb9f3b96a11f11d1f0f84e9e6f4d646a87"
      ],
      "store_chain": [
        11589,
        "5ce20be05f9005aaabfefe29aca5fc2fa06bec15a539f48a36f55b06af36b96b"
      ],
      "store_original": [
        3358,
        "c428e743e85deba67c37b004f58ed0bd40079372c6541b9d27734d7febcb927b"
      ]
    },
    "prefix": "hia/platform/node_init_marker_validation_v1/"
  },
  "18": {
    "pins": {
      "node_init_elf": [
        30362,
        "509ea84f226f162062d0e18549244c36ebaaf1d54abe6336822bbc8d2e6ab091"
      ],
      "qualification_common": [
        45513,
        "154a3d97aeda403d889161e2e9cbe1f7827f6cd96d1c1e1824a2aaff8749f358"
      ],
      "qualification_controller": [
        8880,
        "f387c7adb87a88987686b077afe5fa1052eaf277310a6f8ed60a88b410cb3f91"
      ],
      "qualify": [
        26702,
        "04bea70bd3eef7d7a3d0ce5ebebe6990bcdd05271713724b70337ffea6d04be8"
      ],
      "source_census": [
        6678,
        "899c5a67352b9afa4c409ef8dadc4a507e467549362edeb0756d1a9e6a0c026f"
      ],
      "store_chain": [
        7970,
        "0e96ba201c481e8293f9672d5a79030dcddcfb74b8c76be2a0186d2a7d1adddd"
      ],
      "store_original": [
        3357,
        "757797c54101eb478ff91604ca0fa2ac142f7b9e5ceddc910993135676fda86d"
      ]
    },
    "prefix": "hia/platform/node_init_path_validation_v1/"
  }
}''')
LEGACY_PATH = "hia/tests/node_init_test_fixtures.py"
LEGACY_PIN = [47535, "937de2d1a5b7370490461c3f3882e15602c14e7781868bf32bbf1931efcaf6ce"]
CURRENT_FIXTURE_IMPORT = b"from hia.tests import node_init_current_test_fixtures as fixtures\n"
SUITE_TRANSITIONS = {
    17: {
        "path": "hia/tests/test_node_init_marker_validation_qualification.py",
        "retained_pin": [28847, "81acef6749dabef30b161c0bfe350fa06b7954bdcc564e3248a70fc48010b878"],
        "retained_import": b"from hia.tests import node_init_test_fixtures as fixtures\n",
    },
    18: {
        "path": "hia/tests/test_node_init_path_validation_qualification.py",
        "retained_pin": [30238, "d5b2baae9b405aaf313bde70254195eae8a0c3ab4df3788ad51e480b9c137baf"],
        "retained_import": (
            b'_FIXTURE_SPEC = importlib.util.spec_from_file_location("_node_path_test_fixtures",\n'
            b'                                                    PLATFORM / "qualification_test_fixtures.py")\n'
            b"fixtures = importlib.util.module_from_spec(_FIXTURE_SPEC)\n"
            b"_FIXTURE_SPEC.loader.exec_module(fixtures)\n"
        ),
    },
}
ARTIFACT_FUNCTIONS = ("assert_artifact_role_environments", "_artifact_output_fixture",
                      "assert_artifact_overwrite_isolation", "assert_artifact_role_escape")
LOCAL_MODULES = frozenset(name for row in PROFILES.values() for name in row["pins"])
_LOCK = threading.RLock()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _read_regular(root, relative):
    path = root / relative
    require(root.is_absolute() and root.resolve() == root and path.resolve() == path,
            "current Node fixture source is not canonical")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "current Node fixture source is not one regular file")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    stamp = lambda entry: tuple(getattr(entry, name) for name in fields)
    require(stamp(before) == stamp(after),
            "current Node fixture source interval changed: " + relative)
    return raw, stamp(after)


def _read(root, relative, expected):
    raw, frame = _read_regular(root, relative)
    require([len(raw), hashlib.sha256(raw).hexdigest()] == expected,
            "current Node fixture source identity differs: " + relative)
    return raw, frame


def retained_suite_source(raw, version):
    """Invert only the import and registration; recover the entire old suite."""
    require(type(version) is int and version in SUITE_TRANSITIONS,
            "unsupported current Node fixture version")
    require(type(raw) is bytes, "current Node suite source must be bytes")
    transition = SUITE_TRANSITIONS[version]
    previous = transition["retained_import"]
    require(raw.count(CURRENT_FIXTURE_IMPORT) == 1 and raw.count(previous) == 0,
            "current Node suite import transition differs")
    registration = fixture_registration(version)
    require(raw.count(registration) == 1, "current Node suite fixture registration differs")
    retained = raw.replace(registration, b"", 1).replace(CURRENT_FIXTURE_IMPORT, previous, 1)
    require([len(retained), hashlib.sha256(retained).hexdigest()] == transition["retained_pin"],
            "retained Node suite source differs: " + transition["path"])
    repeated = retained.replace(previous, CURRENT_FIXTURE_IMPORT, 1)
    marker = b'if __name__ == "__main__":\n'
    require(repeated.count(marker) == 1, "retained Node suite main guard differs")
    repeated = repeated.replace(marker, registration + marker, 1)
    require(retained.count(previous) == 1 and repeated == raw,
            "current Node suite fixture roundtrip differs")
    return retained


def _execute(raw, path, namespace):
    exec(compile(raw, str(path), "exec", dont_inherit=True), namespace)


def private_modules(root, version):
    require(type(version) is int and str(version) in PROFILES,
            "unsupported current Node fixture version")
    root = Path(root)
    profile = PROFILES[str(version)]
    prefix, pins = profile["prefix"], profile["pins"]
    with _LOCK:
        suite_path = SUITE_TRANSITIONS[version]["path"]
        suite = _read_regular(root, suite_path)
        retained_suite_source(suite[0], version)
        captured = {name: _read(root, prefix + name + ".py", pin) for name, pin in pins.items()}
        modules = {}
        ordinary_import = builtins.__import__

        def load(name):
            require(name in pins, "undeclared current Node helper import: " + name)
            if name in modules:
                return modules[name]
            module = types.ModuleType("_trnm_node_current_v" + str(version) + "." + name)
            module.__file__ = str(root / (prefix + name + ".py"))
            module.__package__ = ""
            module.__dict__["__builtins__"] = {**vars(builtins), "__import__": private_import}
            modules[name] = module
            _execute(captured[name][0], module.__file__, module.__dict__)
            return module

        def private_import(name, globals=None, locals=None, fromlist=(), level=0):
            if level == 0 and name in LOCAL_MODULES:
                return load(name)
            return ordinary_import(name, globals, locals, fromlist, level)

        previous_path = list(sys.path)
        try:
            for name in pins:
                load(name)
            require(captured == {name: _read(root, prefix + name + ".py", pin)
                                 for name, pin in pins.items()},
                    "current Node fixture source interval changed")
            require(suite == _read_regular(root, suite_path),
                    "current Node suite source interval changed")
            return modules
        finally:
            sys.path[:] = previous_path


def artifact_source(root):
    """Keep the four original checks and the exact two version-guard changes."""
    raw, _ = _read(Path(root), LEGACY_PATH, LEGACY_PIN)
    source = raw.decode("utf-8")
    functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)
                 and node.name in ARTIFACT_FUNCTIONS]
    require(tuple(node.name for node in functions) == ARTIFACT_FUNCTIONS,
            "retained Node artifact function roster differs")
    selected = "\n\n".join(ast.get_source_segment(source, node) for node in functions) + "\n"
    old = "case.assertIn(version, (14, 15))"
    require(selected.count(old) == 2, "retained Node artifact version guards differ")
    return selected.replace(old, "case.assertIn(version, (17, 18))")


def _artifact_check(name, case, root, version):
    require(type(version) is int and str(version) in PROFILES,
            "unsupported current Node fixture version")
    namespace = {"__name__": __name__, "os": os, "json": json, "Path": Path,
                 "tempfile": tempfile, "subprocess": subprocess,
                 "identity": identity, "private_modules": private_modules}
    _execute(artifact_source(root), Path(root) / LEGACY_PATH, namespace)
    return namespace[name](case, root, version)


def assert_artifact_role_environments(case, root, version):
    return _artifact_check("assert_artifact_role_environments", case, root, version)


def assert_artifact_overwrite_isolation(case, root, version):
    return _artifact_check("assert_artifact_overwrite_isolation", case, root, version)


def assert_artifact_role_escape(case, root, version):
    return _artifact_check("assert_artifact_role_escape", case, root, version)


# These are pure historical regressions, not current native qualification.
# The prepared Marker/Path views are never represented as published commits.
HISTORICAL_COMMIT = "4e6de45cde63be5df266388683c2470d046eb5bd"
HISTORICAL_TREE = "7189199e05f0c77f0eff1fbcb9e39b7b7c4b80a8"
HISTORICAL_COMMIT_PIN = [321, "8bcf8d1f6ff6e700a015d7bba990284b08476081750135d8ec4e73965dca8544"]
BOUNDARY = "trillionnium/crates/trnm-sqlite-io-boundary"
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = BOUNDARY + "/src/lib.rs"
MANIFEST = BOUNDARY + "/native/node_init_io_selfhost.manifest.json"
ENCODED = BOUNDARY + "/native/node_init_io_selfhost.hex"
PROJECTION_READER = "hia/platform/node_initialization_current_v1/merged_projection_before_shell_metadata_v1.py"
PROJECTION_CONTRACT = "hia/platform/node_initialization_current_v1/projection_contract_before_shell_metadata_v1.json"
SCHEMA_CHAIN = "hia/platform/node_init_schema_validation_v1/store_chain.py"
SCHEMA_ELF = "hia/platform/node_init_schema_validation_v1/node_init_elf.py"
PREPARATION_PINS = {
    PROJECTION_READER: [11133, "75a015708c81255707c36db30166ddc5332986295f3002785cf191d0715f51aa"],
    PROJECTION_CONTRACT: [265213, "42785b7d7dcddfdfafe3d67b11811a5b1e5e9c3c3c602654b426503ab5766a15"],
    SCHEMA_CHAIN: [8338, "e07a4a818a8b6d150c598bee767bd7ab1a2b14724c24c8aba4c723ac9bcbf0d4"],
    SCHEMA_ELF: [41799, "2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80"],
}
HISTORICAL_PREFIXES = tuple("hia/platform/node_init_" + name + "_v1/" for name in
                            ("io", "cleanup", "marker_validation", "path_validation",
                             "guard_validation", "schema_validation")) + (
                                 "hia/platform/sqlite_node_init_marker_encode/",)
CLASS_NAMES = {17: "NodeMarkerQualificationTests", 18: "NodePathQualificationTests"}


def fixture_registration(version):
    require(type(version) is int and version in SUITE_TRANSITIONS,
            "unsupported current Node fixture version")
    return ("\nfixtures.install_private_fixture(globals(), " + str(version) + ")\n").encode()


def _canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def _write_new(path, raw, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(mode)


def _git(root, *arguments, input=None):
    # Missing exact history is an admission failure. The fixture never fetches,
    # changes HEAD/index, or manufactures a Git directory in its source view.
    environment = {name: value for name, value in os.environ.items()
                   if not name.startswith("GIT_")}
    if "GIT_SSL_CAINFO" in os.environ:
        environment["GIT_SSL_CAINFO"] = os.environ["GIT_SSL_CAINFO"]
    environment.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                       GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "-c", "core.fsmonitor=false", *arguments],
                            cwd=root, input=input, capture_output=True,
                            env=environment, timeout=120, check=False)
    require(result.returncode == 0,
            "retained Node fixture Git read failed: " + result.stderr.decode(errors="replace")[:400])
    return result.stdout


def _blob_identity(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def _git_blobs(root, object_ids):
    ordered = sorted(set(object_ids))
    raw = _git(root, "cat-file", "--batch",
               input=("\n".join(ordered) + "\n").encode())
    result, cursor = {}, 0
    for object_id in ordered:
        end = raw.index(b"\n", cursor)
        header = raw[cursor:end].decode("ascii").split()
        require(len(header) == 3 and header[:2] == [object_id, "blob"],
                "retained Node fixture exact Git blob is unavailable: " + object_id)
        size = int(header[2])
        value = raw[end + 1:end + 1 + size]
        require(len(value) == size and raw[end + 1 + size:end + 2 + size] == b"\n"
                and _blob_identity(value) == object_id,
                "retained Node fixture Git blob bytes differ")
        result[object_id] = value
        cursor = end + 2 + size
    require(cursor == len(raw), "retained Node fixture Git batch has extra data")
    return result


def _historical_view(root, view):
    commit = _git(root, "cat-file", "commit", HISTORICAL_COMMIT)
    require([len(commit), identity(commit)["sha256"]] == HISTORICAL_COMMIT_PIN
            and commit.startswith(("tree " + HISTORICAL_TREE + "\n").encode())
            and hashlib.sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest()
            == HISTORICAL_COMMIT, "retained Node fixture commit identity differs")
    tree = _git(root, "cat-file", "tree", HISTORICAL_TREE)
    require(hashlib.sha1(b"tree " + str(len(tree)).encode() + b"\0" + tree).hexdigest()
            == HISTORICAL_TREE, "retained Node fixture tree identity differs")
    entries = {}
    for line in _git(root, "ls-tree", "-r", "-z", HISTORICAL_TREE).split(b"\0"):
        if not line:
            continue
        metadata, encoded_path = line.split(b"\t", 1)
        mode, kind, object_id = metadata.decode("ascii").split()
        name = encoded_path.decode("utf-8")
        require(name not in entries and not Path(name).is_absolute()
                and ".." not in Path(name).parts and Path(name).as_posix() == name,
                "retained Node fixture Git path differs")
        entries[name] = (mode, kind, object_id)
    manifest_raw = _git_blobs(root, [entries[MANIFEST][2]])[entries[MANIFEST][2]]
    manifest = json.loads(manifest_raw)
    names = set(manifest["source_files"]) | set(manifest["caller_sources"]) | {
        MANIFEST, ENCODED, BOUNDARY + "/native/node_init_io_binding.rs"}
    names.update(name for name in entries if name.startswith(HISTORICAL_PREFIXES)
                 or name.startswith(BOUNDARY + "/native/"))
    require(names <= set(entries), "retained Node fixture source is absent from actual tree")
    blobs = _git_blobs(root, [entries[name][2] for name in names])
    roster = {}
    for name in sorted(names):
        mode, kind, object_id = entries[name]
        require(kind == "blob" and mode in ("100644", "100755"),
                "retained Node fixture source is not a regular Git file")
        value = blobs[object_id]
        _write_new(view / name, value, int(mode, 8) & 0o777)
        roster[name] = {"git_blob": object_id, "mode": int(mode, 8) & 0o777,
                        **identity(value)}
    require(not (view / ".git").exists(), "retained Node fixture view gained Git metadata")
    return manifest, roster


def _module(raw, path, label):
    module = types.ModuleType(label)
    module.__file__ = str(path)
    _execute(raw, path, module.__dict__)
    return module


def _projection_roundtrip(raw, row, project):
    result = project(raw, row)
    pieces, cursor, growth = [], 0, 0
    for edit in row["edits"]:
        removed, inserted = bytes.fromhex(edit["remove_hex"]), bytes.fromhex(edit["insert_hex"])
        at = edit["offset"] + growth
        require(at >= cursor and result[at:at + len(inserted)] == inserted,
                "retained Node fixture reverse projection region differs")
        pieces.extend((result[cursor:at], removed))
        cursor = at + len(inserted)
        growth += len(inserted) - len(removed)
    recovered = b"".join(pieces) + result[cursor:]
    require(recovered == raw, "retained Node fixture complete projection roundtrip differs")
    return result


RETAINED_FIXTURE_SOURCE_DELTAS = {'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs': {'versions': [18], 'before': {'bytes': 4260, 'sha256': '6ef69f98cad125f2dc82b207c8763454fbca52221f36df898f12998c936273e1'}, 'after': {'bytes': 4165, 'sha256': '3f09bc19b54552ffbf40b8f08060e1e5a8357f8631134b3f649b49dacff6ebf5'}, 'edits': [{'before_offset': 2205, 'after_offset': 2205, 'before_hex': '20202020202020205f203d3e2045727228696e76616c6964280a20202020202020202020202022706174686e616d65206e61746976652072657475726e656420616e20696e76616c6964206f62736572766174696f6e2f616374696f6e2070616972222c0a202020202020202029292c0a', 'after_hex': '20202020202020205f203d3e2045727228696e76616c69642822706174686e616d65206e61746976652072657475726e656420616e20696e76616c6964206f62736572766174696f6e2f616374696f6e20706169722229292c0a'}, {'before_offset': 3593, 'after_offset': 3570, 'before_hex': '20202020202020207c7c206f75747075745b4755415244202b204f55545055542e2e5d0a2020202020202020202020202e6974657228290a2020202020202020202020202e616e79287c26627974657c206279746520213d2053454e54494e454c290a', 'after_hex': '20202020202020207c7c206f75747075745b4755415244202b204f55545055542e2e5d2e6974657228292e616e79287c26627974657c206279746520213d2053454e54494e454c290a'}, {'before_offset': 3698, 'after_offset': 3649, 'before_hex': '202020202020202072657475726e2045727228696e76616c6964280a20202020202020202020202022706174686e616d65206e6174697665206368616e67656420616e20756e75736564206f7220696d6d757461626c65207370616e222c0a202020202020202029293b0a', 'after_hex': '202020202020202072657475726e2045727228696e76616c69642822706174686e616d65206e6174697665206368616e67656420616e20756e75736564206f7220696d6d757461626c65207370616e2229293b0a'}, {'before_offset': 3974, 'after_offset': 3902, 'before_hex': '202020202020202072657475726e2045727228696e76616c6964280a20202020202020202020202022706174686e616d65206e61746976652072656a656374656420697473206578616374206672616d65206f722072657475726e20656e76656c6f7065222c0a202020202020202029293b0a', 'after_hex': '202020202020202072657475726e2045727228696e76616c69642822706174686e616d65206e61746976652072656a656374656420697473206578616374206672616d65206f722072657475726e20656e76656c6f70652229293b0a'}], 'provenance': {'retained_artifact': '/home/qian-qi/chain-hia-913b-node-init-path-validation-design-r1/preparation-r2/source.diff', 'identity': {'bytes': 37506, 'sha256': 'c7a1e594c674bf17dbe5fcdc518bf165f9f2132dfab8d0439f6dd97568c5afe8'}, 'old_header': '--- /dev/null', 'new_header': '+++ b/trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs', 'complete_added_file_verified': True}}, 'hia/platform/node_init_cleanup_v1/qualify.py': {'after': {'bytes': 26126, 'sha256': '929723cc5c7d0a20ae24b166ad118d210212c988a982e788237adf46452e17b3'}, 'before': {'bytes': 26036, 'sha256': '2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c'}, 'edits': [{'after_hex': '2020202020202020202020202020202063616e646964617465203d20726567756c61722863616e646964617465290a2020202020202020202020202020202069662063616e646964617465206e6f7420696e2063616e646964617465733a0a202020202020202020202020202020202020202063616e646964617465732e617070656e642863616e646964617465290a', 'after_offset': 5295, 'before_hex': '2020202020202020202020202020202063616e646964617465732e617070656e6428726567756c61722863616e64696461746529290a', 'before_offset': 5295}], 'provenance': {'complete_original_parent_pin_recovered': True, 'kind': 'reconstructed-from-retained-shared-source-block-and-verified-original-complete-pin', 'original_historical_archive_found': False, 'original_historical_commit_found': False, 'original_parent_pin_paths': ['hia/platform/node_init_marker_validation_v1/qualification_common.py', 'hia/platform/node_init_path_validation_v1/qualification_common.py'], 'published_git_source_replaced': False, 'retained_region_identity': {'bytes': 144, 'sha256': 'eee218c85ba58d638cfdc616a2a5a19a0c6737555d340ba7afcd0fc5385408b7'}, 'retained_region_offset': 5308, 'retained_source_identity': {'bytes': 26332, 'sha256': 'd5288320b632e8c09a164066747870bb9f3b96a11f11d1f0f84e9e6f4d646a87'}, 'retained_source_path': 'hia/platform/node_init_marker_validation_v1/qualify.py'}, 'versions': [17, 18]}}


def _retained_delta(raw, row, forward=True):
    source = row["before"] if forward else row["after"]
    target = row["after"] if forward else row["before"]
    require(identity(raw) == source, "retained Node fixture source delta input differs")
    pieces, cursor, before_end, after_end, growth = [], 0, 0, 0, 0
    for edit in row["edits"]:
        before, after = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["after_hex"])
        require(edit["before_offset"] >= before_end and edit["after_offset"] >= after_end
                and edit["after_offset"] == edit["before_offset"] + growth,
                "retained Node fixture source delta overlaps")
        offset = edit["before_offset"] if forward else edit["after_offset"]
        wanted, replacement = (before, after) if forward else (after, before)
        require(offset >= cursor and raw[offset:offset + len(wanted)] == wanted,
                "retained Node fixture source delta region differs")
        pieces.extend((raw[cursor:offset], replacement))
        cursor = offset + len(wanted)
        before_end = edit["before_offset"] + len(before)
        after_end = edit["after_offset"] + len(after)
        growth += len(after) - len(before)
    result = b"".join(pieces) + raw[cursor:]
    require(identity(result) == target, "retained Node fixture source delta output differs")
    return result


def _restore_retained_sources(view, version):
    proof = {}
    for name, row in RETAINED_FIXTURE_SOURCE_DELTAS.items():
        if version not in row["versions"]:
            continue

        provenance = row["provenance"]
        if name == "hia/platform/node_init_cleanup_v1/qualify.py":
            require(row["versions"] == [17, 18]
                    and provenance["kind"] ==
                    "reconstructed-from-retained-shared-source-block-and-verified-original-complete-pin"
                    and provenance["original_historical_archive_found"] is False
                    and provenance["original_historical_commit_found"] is False,
                    "retained cleanup source reconstruction scope differs")
            reference_path = "hia/platform/node_init_marker_validation_v1/qualify.py"
            reference, _ = _read(view, reference_path, PROFILES["17"]["pins"]["qualify"])
            require(provenance["retained_source_path"] == reference_path
                    and identity(reference) == provenance["retained_source_identity"]
                    and len(row["edits"]) == 1,
                    "retained cleanup source block authority differs")
            inserted = bytes.fromhex(row["edits"][0]["after_hex"])
            at = provenance["retained_region_offset"]
            require(reference[at:at + len(inserted)] == inserted
                    and reference.count(inserted) == 1
                    and identity(inserted) == provenance["retained_region_identity"],
                    "retained cleanup source block differs")
            for retained_version in (17, 18):
                profile = PROFILES[str(retained_version)]
                path = profile["prefix"] + "qualification_common.py"
                raw, _ = _read(view, path, profile["pins"]["qualification_common"])
                module = ast.parse(raw)
                declared_updates = ["CLEANUP_RUNNER_PINS"]
                if retained_version == 18:
                    declared_updates.append("MARKER_RUNNER_PINS")
                dictionaries = {}
                for declaration in ["PARENT_RUNNER_PINS", *declared_updates]:
                    definitions = [node for node in module.body
                                   if isinstance(node, ast.Assign)
                                   and any(isinstance(target, ast.Name) and target.id == declaration
                                           for target in node.targets)]
                    require(len(definitions) == 1,
                            "retained cleanup parent-pin declaration differs")
                    value = ast.literal_eval(definitions[0].value)
                    require(isinstance(value, dict),
                            "retained cleanup parent-pin dictionary differs")
                    dictionaries[declaration] = value
                parent_pins = dict(dictionaries["PARENT_RUNNER_PINS"])
                observed_updates = []
                for expression in module.body:
                    if isinstance(expression, ast.Expr) and isinstance(expression.value, ast.Call):
                        call = expression.value
                        if isinstance(call.func, ast.Attribute) and call.func.attr == "update" \
                                and isinstance(call.func.value, ast.Name) \
                                and call.func.value.id == "PARENT_RUNNER_PINS":
                            require(len(call.args) == 1 and not call.keywords
                                    and isinstance(call.args[0], ast.Name)
                                    and call.args[0].id in declared_updates,
                                    "retained cleanup parent-pin update differs")
                            observed_updates.append(call.args[0].id)
                            additions = dictionaries[call.args[0].id]
                            require(not set(additions) & set(parent_pins),
                                    "retained cleanup parent pins overlap")
                            parent_pins.update(additions)
                require(observed_updates == declared_updates,
                        "retained cleanup parent-pin update order differs")
                require(name in parent_pins, "retained cleanup original parent pin is absent")
                expected = parent_pins[name]
                require(row["after"] == {"bytes": expected[0], "sha256": expected[1]},
                        "retained cleanup complete original parent pin differs")
        else:
            require(name == BOUNDARY + "/src/node_init_path_validation.rs"
                    and row["versions"] == [18], "undeclared retained Node source delta")
            contract, _ = _read(view, "hia/platform/node_init_path_validation_v1/store_inverse.json",
                               [10877, "59dc133bd3d770d4652302fe099bbda1e6007ab55ffba63ac42dd74cc94360ef"])
            require(row["after"] == json.loads(contract)["required_sources"][name],
                    "retained pathname complete original source pin differs")
        before, _ = _read_regular(view, name)
        after = _retained_delta(before, row)
        require(_retained_delta(after, row, False) == before,
                "retained Node fixture source delta roundtrip differs")
        (view / name).write_bytes(after)
        proof[name] = {**row, "complete_source_roundtrip_verified": True}
    return proof


def _prepared_consumers(root, view, version):
    captured = {name: _read(root, name, pin) for name, pin in PREPARATION_PINS.items()}
    source = captured[PROJECTION_READER][0]
    definitions = [node for node in ast.parse(source).body
                   if isinstance(node, ast.FunctionDef) and node.name == "_project"]
    require(len(definitions) == 1 and not definitions[0].decorator_list,
            "retained complete projection definition differs")
    scope = {"require": require, "identity": identity}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), str(root / PROJECTION_READER),
                 "exec", dont_inherit=True), scope)
    contract = json.loads(captured[PROJECTION_CONTRACT][0])
    require(contract["schema"] == "trnm.node-initialization-current.exact-projection.v1",
            "retained Node fixture projection contract differs")
    chain = _module(captured[SCHEMA_CHAIN][0], root / SCHEMA_CHAIN, "_node_fixture_schema_chain")
    context = chain._context(root)
    values, proof = {}, {}
    try:
        for role, name in (("store", STORE), ("library", LIBRARY)):
            before, _ = _read_regular(view, name)
            row = contract["files"][name]["projections"]["prepared20"]
            prepared = _projection_roundtrip(before, row, scope["_project"])
            stages = getattr(chain, "_" + role + "_chain")(context, prepared)
            selected = stages["marker" if version == 17 else "path_validation"]
            delta = {"before": identity(before), "after": identity(selected),
                     "edits": [{"before_offset": 0, "after_offset": 0,
                                "before_hex": before.hex(), "after_hex": selected.hex()}]}
            reconstructed = _retained_delta(before, delta)
            require(reconstructed == selected and _retained_delta(reconstructed, delta, False) == before,
                    "retained Node fixture complete consumer source roundtrip differs")
            proof[name] = {"actual_git_source": identity(before), "prepared20": identity(prepared),
                           "selected": identity(selected),
                           "stages": {key: identity(value) for key, value in stages.items()},
                           "complete_source_delta": delta, "prepared_projection": row,
                           "complete_source_roundtrip_verified": True}
            values[name] = reconstructed
    finally:
        chain._close(context)
    require(captured == {name: _read(root, name, pin) for name, pin in PREPARATION_PINS.items()},
            "retained Node fixture preparation source interval changed")
    for name, selected in values.items():
        (view / name).write_bytes(selected)
    return captured, proof


def _object_command(output, name, argv):
    require(argv[0] in ("/usr/bin/ar", "/usr/bin/cc"),
            "retained Node fixture command is not an admitted object tool")
    directory = output / "commands" / name
    directory.mkdir(parents=True)
    tool = Path(argv[0]).resolve(strict=True)
    tool_raw = tool.read_bytes()
    environment = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "TMPDIR": str(output)}
    result = subprocess.run(argv, cwd=output, env=environment, capture_output=True,
                            timeout=60, check=False)
    row = {"argv": argv, "cwd": str(output), "environment": environment,
           "returncode": result.returncode, "tool": {"path": str(tool), **identity(tool_raw)},
           "stdout": identity(result.stdout), "stderr": identity(result.stderr),
           "native_output_executed": False}
    _write_new(directory / "stdout.raw", result.stdout)
    _write_new(directory / "stderr.raw", result.stderr)
    _write_new(directory / "result.json", _canonical(row))
    require(tool.read_bytes() == tool_raw, "retained Node fixture object tool changed")
    require(result.returncode == 0, "retained Node fixture object tool failed: " + name)
    return row



def qualification_fixture(root, version):
    root = Path(root)
    private_modules(root, version)
    source_suite = SUITE_TRANSITIONS[version]["path"]
    source_names = {source_suite, "hia/tests/node_init_current_test_fixtures.py", *PREPARATION_PINS}
    source_names.update(path.relative_to(root).as_posix() for prefix in HISTORICAL_PREFIXES
                        for path in (root / prefix).rglob("*") if path.is_file()
                        and "__pycache__" not in path.parts)
    source_before = {name: _read_regular(root, name) for name in sorted(source_names)}
    output = Path(tempfile.mkdtemp(prefix="node-retained-fixture-" + str(version) + "-")).resolve()
    view = output / "source-view"
    view.mkdir()
    commands = []
    try:
        base_manifest, roster = _historical_view(root, view)
        captured, projections = _prepared_consumers(root, view, version)
        projections.update(_restore_retained_sources(view, version))
        current_suite = source_before[source_suite][0]
        retained_suite_source(current_suite, version)
        suite_path = view / source_suite
        suite_path.parent.mkdir(parents=True, exist_ok=True)
        suite_before = suite_path.read_bytes() if suite_path.exists() else None
        suite_path.write_bytes(current_suite)
        helpers = private_modules(view, version)
        elf = helpers["node_init_elf"]
        schema = _module(captured[SCHEMA_ELF][0], root / SCHEMA_ELF, "_node_fixture_schema_elf")
        original_encoded, _ = _read_regular(view, ENCODED)
        _, original_members = schema.validate_archive(original_encoded, base_manifest)
        selected_manifest = base_manifest["prior_eight_manifest"]["prior_seven_manifest"]
        if version == 17:
            selected_manifest = selected_manifest["prior_six_manifest"]
        members = {name: original_members[name] for name in elf.MEMBERS}
        objects = output / "objects"
        objects.mkdir()
        for name, value in members.items():
            require(Path(name).name == name and name.endswith(".o"), "retained Node object name differs")
            _write_new(objects / name, value)
        archive_path = output / "fixture.a"
        commands.append(_object_command(output, "archive", ["/usr/bin/ar", "rcsD", str(archive_path),
                          *[str(objects / name) for name in members]]))
        archive = archive_path.read_bytes()
        encoded = archive.hex().encode("ascii") + b"\n"
        validated, validated_members = elf.validate_archive(encoded, selected_manifest)
        require(validated == archive and validated_members == members,
                "retained Node fixture reconstructed archive differs")
        prefix = "TRNM_NODE_INIT_" + ("MARKER" if version == 17 else "PATH") + "_TEST_"
        supplied = os.environ.get(prefix + "PUBLICATION")
        if supplied:
            location = Path(supplied).resolve(strict=True)
            require(json.loads((location / "node_init_io_selfhost.manifest.json").read_bytes())
                    == selected_manifest and (location / "node_init_io_selfhost.hex").read_bytes() == encoded,
                    "explicit retained Node publication differs")
        supplied_store = os.environ.get(prefix + "STORE")
        if supplied_store:
            require(Path(supplied_store).read_bytes() == (view / STORE).read_bytes(),
                    "explicit retained Node store differs")
        publication = output / "publication"
        _write_new(publication / "node_init_io_selfhost.manifest.json", _canonical(selected_manifest))
        _write_new(publication / "node_init_io_selfhost.hex", encoded)
        supplied_elf = os.environ.get(prefix + "ELF")
        if supplied_elf:
            linked = Path(supplied_elf).resolve(strict=True)
            elf_kind = "explicit-already-built-elf-static-inspection-only"
        else:
            linked = output / "calibration.so"
            commands.append(_object_command(output, "calibration", ["/usr/bin/cc", "-shared",
                "-Wl,-Bsymbolic", "-Wl,--build-id=none",
                *[str(objects / name) for name in members], "-o", str(linked)]))
            elf_kind = "actual-historical-objects-calibration-never-executed"
        linked_raw = linked.read_bytes()
        inspected = elf.inspect_elf(linked_raw, members, "selected")
        require({name: (objects / name).read_bytes() for name in members} == members,
                "retained Node object changed during preparation")
        overrides = {prefix + "PUBLICATION": str(publication), prefix + "STORE": str(view / STORE),
                     prefix + "ELF": str(linked)}
        view_before = {name: _read_regular(view, name) for name in sorted(set(roster) | {source_suite})}
        artifact_names = ["fixture.a", "publication/node_init_io_selfhost.manifest.json",
                          "publication/node_init_io_selfhost.hex",
                          *["objects/" + name for name in members]]
        if not supplied_elf:
            artifact_names.append("calibration.so")
        artifacts_before = {name: _read_regular(output, name) for name in artifact_names}
        report = {"schema": "trnm.node-init-retained-test-fixture.v1", "status": "PREPARED",
                  "version": version, "scope": "historical-source-and-inert-object-regressions-only",
                  "historical_base_commit": HISTORICAL_COMMIT, "historical_base_tree": HISTORICAL_TREE,
                  "source_view": str(view), "source_view_is_git_commit": False,
                  "prepared_source_views_were_published": False, "historical_git_roster": roster,
                  "complete_consumer_projections": projections,
                  "test_adapter": {"path": source_suite,
                                   "historical_tree_source": identity(suite_before) if suite_before is not None else None,
                                   "current_adapter_source": identity(current_suite),
                                   "retained_source": identity(retained_suite_source(current_suite, version))},
                  "source_view_files": {name: {**identity(value[0]),
                                              "mode": stat.S_IMODE(value[1][2])}
                                        for name, value in view_before.items()},
                  "archive": identity(archive), "archive_hex": identity(encoded),
                  "manifest": identity(_canonical(selected_manifest)),
                  "elf": identity(linked_raw), "elf_kind": elf_kind, "elf_inspection": inspected,
                  "commands": commands, "environment_overrides_for_private_capsule_only": overrides,
                  "native_entries_executed": 0, "cargo_processes": 0, "node_processes": 0,
                  "current_publication_qualified": False, "whole_node_qualified": False}
        _write_new(output / "result.json", _canonical(report))

        def verify_interval():
            require(source_before == {name: _read_regular(root, name) for name in source_before}
                    and captured == {name: _read(root, name, pin)
                                     for name, pin in PREPARATION_PINS.items()},
                    "retained Node fixture actual source interval changed")
            actual_names = set()
            for path in view.rglob("*"):
                mode = path.lstat().st_mode
                require(stat.S_ISREG(mode) or stat.S_ISDIR(mode),
                        "retained Node fixture source view contains a link or special file")
                if stat.S_ISREG(mode):
                    actual_names.add(path.relative_to(view).as_posix())
            require(actual_names == set(view_before),
                    "retained Node fixture historical source roster changed")
            require(view_before == {name: _read_regular(view, name) for name in view_before},
                    "retained Node fixture historical source interval changed")
            require(artifacts_before == {name: _read_regular(output, name) for name in artifacts_before},
                    "retained Node fixture artifact source interval changed")
            require(linked.read_bytes() == linked_raw and archive_path.read_bytes() == archive,
                    "retained Node fixture artifact interval changed")
            return True

        verify_interval()
        return {"root": view, "helpers": helpers, "environment": overrides,
                "report": report, "output": output, "verify_interval": verify_interval}
    except BaseException as error:
        _write_new(output / "failure.json", _canonical({
            "type": type(error).__name__, "message": str(error),
            "commands": commands, "native_entries_executed": 0, "whole_node_qualified": False}))
        raise


class _PrivateOs:
    def __init__(self, environment):
        self.environ = environment

    def __getattr__(self, name):
        return getattr(os, name)


def install_private_fixture(namespace, version):
    """Run unchanged retained methods against an explicit, proved old data view."""
    root = Path(namespace["__file__"]).resolve().parents[2]
    source, _ = _read_regular(root, SUITE_TRANSITIONS[version]["path"])
    retained_suite_source(source, version)
    cls = namespace[CLASS_NAMES[version]]
    original = cls.__dict__["setUpClass"].__func__
    require(not hasattr(original, "__wrapped__"), "retained Node fixture adapter is duplicated")

    def setup(target):
        fixture = qualification_fixture(root, version)
        names = ("ROOT", "PLATFORM", "_HELPERS", "elf", "common", "controller", "runner", "os")
        previous = {name: namespace[name] for name in names}
        private_os = _PrivateOs({**os.environ, **fixture["environment"]})
        helpers = fixture["helpers"]
        for module in helpers.values():
            if "os" in module.__dict__:
                module.os = private_os
        namespace.update(ROOT=fixture["root"],
                         PLATFORM=fixture["root"] / PROFILES[str(version)]["prefix"],
                         _HELPERS=helpers, elf=helpers["node_init_elf"],
                         common=helpers["qualification_common"],
                         controller=helpers["qualification_controller"], runner=helpers["qualify"],
                         os=private_os)

        def restore():
            namespace.update(previous)
            fixture["verify_interval"]()
            _write_new(fixture["output"] / "interval.json", _canonical({
                "source_interval_unchanged": True, "historical_view_interval_unchanged": True,
                "native_entries_executed": 0, "whole_node_qualified": False}))

        target.addClassCleanup(restore)
        original(target)
        target.node_fixture_scope = fixture["report"]
        target.node_fixture_evidence = str(fixture["output"] / "result.json")
        print("Retained Node fixture: " + target.node_fixture_evidence
              + " (historical regressions only; native execution=0)", file=sys.stderr)

    setup.__name__ = original.__name__
    setup.__wrapped__ = original
    cls.setUpClass = classmethod(setup)
