"""Build-input policy for frozen preparation and explicit current qualification."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

PREFIX = "hia/platform/node_init_build_inputs_v1/"
CURRENT_QUALIFIER = PREFIX + "qualify.py"
CURRENT_RESULT_SCHEMA = "trnm.node-init.build-input-initialization-qualification.v1"
C_BUILD_CHECKER = PREFIX + "c_builds.py"
C_BUILD_FIXTURE = PREFIX + "c_build_fixture_v1.json"
POLICY_FILES = (PREFIX + "build_inputs.py", PREFIX + "controller.py", C_BUILD_CHECKER, C_BUILD_FIXTURE, CURRENT_QUALIFIER,
                "hia/tests/test_node_init_build_inputs_v1.py",
                "hia/tests/test_node_init_build_inputs_qualifier_v1.py",
                "hia/tests/test_node_init_c_builds_v1.py", PREFIX + "README.md")
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build.rs"
C_INPUT = "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c"
MANIFEST = "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json"
MANDATORY_CALLERS = (C_INPUT, *POLICY_FILES)
BUILD_PIN = {"bytes": 21239, "sha256": "66b43780a04ec90c28dbc12ba280dabff5c923d90f444ba0b8cc7ac6e649912d"}
C_PIN = {"bytes": 3256, "sha256": "c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1"}
LEGACY_DIRECTORIES = ("hia/platform/node_init_io_v1", "hia/platform/node_init_cleanup_v1")
LEGACY_PUBLISHER = LEGACY_DIRECTORIES[1] + "/install_publication.py"
LEGACY_CONTROLLER = LEGACY_DIRECTORIES[1] + "/qualification_controller.py"
LEGACY_QUALIFIER = LEGACY_DIRECTORIES[1] + "/qualify.py"
LEGACY_MANIFEST_SCHEMA = "trnm.node-init-io.complete-cleanup-static-publication.v2"
LEGACY_CONTRACT_SCHEMA = "trnm.node-init-cleanup.qualification-source.v1"
LEGACY_RESULT_SCHEMA = "trnm.node-init-cleanup.initialization-qualification.v2"
FROZEN_FILES = {'hia/platform/node_init_cleanup_v1/install_publication.py': {'bytes': 28225,
                                                              'sha256': '2ac4d77a4c6fb1c13478ac932ef9590063d5d6a8716307b9af1c43cd523c26c8'},
 'hia/platform/node_init_cleanup_v1/node_init_elf.py': {'bytes': 18950,
                                                        'sha256': '7c4b12c8e2d69a1f858767df996d0629db0799503d53278f7e22628474516bb9'},
 'hia/platform/node_init_cleanup_v1/qualification_common.py': {'bytes': 39024,
                                                               'sha256': 'b32327fbcdad324453fdbaea73dd2b3a27c1582b7402ba2f0386dbbf0e0c060f'},
 'hia/platform/node_init_cleanup_v1/qualification_controller.py': {'bytes': 8633,
                                                                   'sha256': '790885be93195703c40dc03f0bc140f4bb8893ca37d00bfb057fbe1455d637d1'},
 'hia/platform/node_init_cleanup_v1/qualify.py': {'bytes': 26036,
                                                  'sha256': '2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c'},
 'hia/platform/node_init_cleanup_v1/static_build.py': {'bytes': 12669,
                                                       'sha256': '506bb3b7ac801bcdd5a4847493deefa064d6d7da4375421d81889a2b368086e8'},
 'hia/platform/node_init_cleanup_v1/store_inverse.json': {'bytes': 3708,
                                                          'sha256': 'acef5f83dbaf2600b7441d26725d14b69c14a46ede5d6d90003af37e74eb3425'},
 'hia/platform/node_init_cleanup_v1/store_original.py': {'bytes': 3154,
                                                         'sha256': '69170f9dbe334a1f92856ba808476e917ce2306df7a9303ed76a2bc1a2b5e962'},
 'hia/platform/node_init_io_v1/install_publication.py': {'bytes': 34898,
                                                         'sha256': 'baa22c37e7ebf2ebb37217e032fded8a7998eefc70c2623ea3d5acb37a1626a7'},
 'hia/platform/node_init_io_v1/node_init_elf.py': {'bytes': 14970,
                                                   'sha256': 'b551551834632e4097ebb69222d2439bd0b7b978a0c6be9fb39fbac0a554a32e'},
 'hia/platform/node_init_io_v1/qualification_common.py': {'bytes': 34597,
                                                          'sha256': '54d83811fb73108211f1b104ddb099ae808365c2eed740d683ceca2eaf0b79a1'},
 'hia/platform/node_init_io_v1/qualification_controller.py': {'bytes': 8579,
                                                              'sha256': 'fdb7295c14579a95ea73645aa49f699917d9de0c9173e5d2b40a6f358f15e134'},
 'hia/platform/node_init_io_v1/qualify.py': {'bytes': 25271,
                                             'sha256': 'ccfa50494f29d13c9ca23220ef55aa411e46fc23f65d1962fe93a5393f6f5ef8'},
 'hia/platform/node_init_io_v1/static_build.py': {'bytes': 12457,
                                                  'sha256': 'aa20692246eb5b688b1b0edfd81cfd4759c23b4548a36d5f0dfe2497991554d7'},
 'hia/platform/node_init_io_v1/store_inverse.json': {'bytes': 12442,
                                                     'sha256': 'a71ba3908021509f8eb5ea616d96917c5add03949366b2540125712a3ccf058f'}}

class PolicyError(ValueError):
    """A required source or frozen execution boundary was not admitted."""


def require(value, message):
    if not value:
        raise PolicyError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical_root(root):
    root = Path(root)
    require(root.is_absolute() and ".." not in root.parts
            and root.resolve() == root and root.is_dir(), "noncanonical checkout")
    require(not any(p.is_symlink() for p in (root, *root.parents)), "linked checkout")
    return root


def regular_bytes(path):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "noncanonical file")
    require(not any(p.is_symlink() for p in (path, *path.parents)), "linked source")
    before = path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "source is not one regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read()
        after_fd = os.fstat(stream.fileno())
    after = path.stat()
    def shape(item):
        return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    require(shape(before) == shape(opened) == shape(after_fd) == shape(after)
            and len(raw) == before.st_size, "source changed during read")
    return raw


def strict_json(raw):
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=object_pairs)


def required_build_inputs(root):
    root = canonical_root(root)
    require(identity(regular_bytes(root / BUILD)) == BUILD_PIN, "unreviewed build.rs")
    require(identity(regular_bytes(root / C_INPUT)) == C_PIN,
            "missing or changed C build input")
    return {BUILD: dict(BUILD_PIN), C_INPUT: dict(C_PIN)}


def capture_policy_sources(root):
    root = canonical_root(root)
    require(Path(__file__).resolve() == root / POLICY_FILES[0],
            "policy module does not belong to checkout")
    expected_py = {p for p in FROZEN_FILES if p.endswith(".py")}
    observed_py = set()
    for directory in LEGACY_DIRECTORIES:
        for path in (root / directory).iterdir():
            if path.suffix == ".py":
                observed_py.add(path.relative_to(root).as_posix())
            require(path.suffix not in (".pyc", ".so", ".pyd"),
                    "unreviewed direct import artifact")
            require(not path.is_dir() or path.name == "__pycache__",
                    "unreviewed import package directory")
    require(observed_py == expected_py, "frozen Python import roster differs")
    result = required_build_inputs(root)
    for name, expected in FROZEN_FILES.items():
        actual = identity(regular_bytes(root / name))
        require(actual == expected, "frozen source differs: " + name)
        result[name] = actual
    for name in POLICY_FILES:
        result[name] = identity(regular_bytes(root / name))
    return dict(sorted(result.items()))


def require_interval(root, before):
    after = capture_policy_sources(root)
    require(before == after, "policy/source interval changed")
    return after

def validate_manifest(raw, before):
    manifest = strict_json(raw)
    require(manifest.get("schema") == LEGACY_MANIFEST_SCHEMA, "legacy manifest schema differs")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = manifest.get(group)
        require(isinstance(rows, dict) and rows, "missing source group")
        for name, value in rows.items():
            require(name not in merged or merged[name] == value, "manifest groups disagree")
            merged[name] = value
    for name, expected in before.items():
        require(merged.get(name) == expected, "manifest omits/changes input: " + name)
    prior = manifest.get("prior_three_manifest", {}).get("caller_sources")
    current = manifest.get("caller_sources")
    require(isinstance(prior, dict) and isinstance(current, dict), "missing current/prior caller map")
    for name in MANDATORY_CALLERS:
        require(current.get(name) == prior.get(name) == before[name],
                "mandatory input missing from both caller maps: " + name)
    require(manifest.get("minimum_caller_binding_present") is True, "old minimum caller assertion absent")
    return manifest


def publication_snapshot(root, before):
    raw = regular_bytes(canonical_root(root) / MANIFEST)
    validate_manifest(raw, before)
    return identity(raw)


def validate_source_contract(root, raw, before):
    contract = strict_json(raw)
    require(contract.get("schema") == LEGACY_CONTRACT_SCHEMA, "legacy source contract schema differs")
    files = contract.get("files")
    require(isinstance(files, dict), "source files map absent")
    for name, expected in before.items():
        require(files.get(name) == expected, "source contract omits/changes input: " + name)
    require(files.get(MANIFEST) == publication_snapshot(root, before), "contract binds another manifest")
    return contract


def fixed_python():
    path = Path(sys.executable).resolve()
    require(path.is_absolute() and path.is_file(), "Python executable absent")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest}


def command_labels():
    labels = ["before-git-head", "before-git-index", "before-git-tracked-status",
              "original-project-preflight", "rustc-version"]
    for mode in ("default", "selected"):
        labels += [mode + "-" + action for action in (
            "metadata", "ordinary-build", "unit-build", "integration-build",
            "unit-roster", "ignored-child-roster", "integration-roster",
            "unit-test-0", "unit-test-1", "unit-test-2", "unit-test-3",
            "initialization-process-cuts", "strict-clippy")]
    labels += ["scoped-rustfmt"]
    for backend in ("legacy-v2", "authenticated-v1"):
        for creator in ("default", "selected"):
            labels += ["cli-" + backend + "-" + creator + "-" + action
                       for action in ("status", "recover")]
    return tuple(labels + ["after-git-head", "after-git-index", "after-git-tracked-status"])


def validate_retained_result_fields(result, before, contract_files):
    require(result.get("status") == "PASS", "retained qualification did not pass")
    rows = result.get("commands", [])
    require(tuple(row.get("label") for row in rows) == command_labels(),
            "original 43-command roster differs")
    require(all(row.get("returncode") == 0 and row.get("timed_out") is False
                and row.get("launch_error") is None for row in rows), "original command failed")
    require(result.get("source_before") == result.get("source_after") == contract_files,
            "original complete source interval differs")
    for name, expected in before.items():
        require(contract_files.get(name) == expected, "policy source omitted by qualifier")
    for name in ("node_initialization_qualified", "node_cleanup_qualified",
                 "source_interval_unchanged", "native_interval_unchanged",
                 "predecessor_three_members_unchanged"):
        require(result.get(name) is True, "original acceptance missing: " + name)
    require(result.get("whole_node_qualified") is False and result.get("production_activation") is False
            and result.get("research_targets_executed") == 0, "qualification scope changed")
    require(result.get("original_tests_per_profile") == 5 and result.get("actual_cli_invocations") == 8
            and result.get("actual_cargo_artifacts") == 6
            and result.get("original_ignored_child_in_unit_roster") == 1
            and result.get("full_archive_members_verified") == 5
            and result.get("scoped_rustfmt") == "PASS", "original functionality roster differs")


def validate_original_result(result, before, contract_files):
    """Read an original historical result; never accepts the current schema."""
    require(result.get("schema") == LEGACY_RESULT_SCHEMA, "original qualifier schema differs")
    validate_retained_result_fields(result, before, contract_files)


def validate_current_result(result, before, contract_files):
    """Read only the checked-in current qualifier's distinct result schema."""
    require(result.get("schema") == CURRENT_RESULT_SCHEMA, "current qualifier schema differs")
    expected_provenance = {
        "current_entry": CURRENT_QUALIFIER, "current_source": before[CURRENT_QUALIFIER],
        "retained_entry": LEGACY_QUALIFIER, "retained_source": before[LEGACY_QUALIFIER],
        "historical_acceptance_reused": False,
    }
    require(result.get("executor_provenance") == expected_provenance
            and result["executor_provenance"].get("historical_acceptance_reused") is False,
            "current qualifier provenance differs")
    validate_retained_result_fields(result, before, contract_files)
