"""Versioned fixtures for the exact benign Node publication/qualification suites.

This module never executes a Node, Cargo, native entry or calibration ELF.
The old test modules are byte-exact capsules. Only their class-fixture inputs
and private helper-module identities are adapted for ordinary discovery.
"""
from __future__ import annotations

import builtins
from contextlib import contextmanager
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import types

PINS = json.loads(r'''{
  "immutable": {
    "config/hia-migration-v1.json": {
      "bytes": 613313,
      "sha256": "143c65f248708c024288872e8cfe7e99094eaf59a294f3357cefea0fd1557b34"
    },
    "config/portability-inventory-v1.json": {
      "bytes": 31818,
      "sha256": "1240fec3f3f04c71e53f49b867bc9d091ff57ea30dfbb6c3411126a7746f73a9"
    },
    "hia/toolchain.lock.json": {
      "bytes": 221,
      "sha256": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"
    }
  },
  "inverse": {
    "14": {
      "bytes": 12442,
      "sha256": "a71ba3908021509f8eb5ea616d96917c5add03949366b2540125712a3ccf058f"
    },
    "15": {
      "bytes": 3708,
      "sha256": "acef5f83dbaf2600b7441d26725d14b69c14a46ede5d6d90003af37e74eb3425"
    }
  },
  "platforms": {
    "14": {
      "install_publication": {
        "identity": {
          "bytes": 34898,
          "sha256": "baa22c37e7ebf2ebb37217e032fded8a7998eefc70c2623ea3d5acb37a1626a7"
        },
        "path": "hia/platform/node_init_io_v1/install_publication.py"
      },
      "node_init_elf": {
        "identity": {
          "bytes": 14970,
          "sha256": "b551551834632e4097ebb69222d2439bd0b7b978a0c6be9fb39fbac0a554a32e"
        },
        "path": "hia/platform/node_init_io_v1/node_init_elf.py"
      },
      "qualification_common": {
        "identity": {
          "bytes": 34597,
          "sha256": "54d83811fb73108211f1b104ddb099ae808365c2eed740d683ceca2eaf0b79a1"
        },
        "path": "hia/platform/node_init_io_v1/qualification_common.py"
      },
      "qualification_controller": {
        "identity": {
          "bytes": 8579,
          "sha256": "fdb7295c14579a95ea73645aa49f699917d9de0c9173e5d2b40a6f358f15e134"
        },
        "path": "hia/platform/node_init_io_v1/qualification_controller.py"
      },
      "qualify": {
        "identity": {
          "bytes": 25271,
          "sha256": "ccfa50494f29d13c9ca23220ef55aa411e46fc23f65d1962fe93a5393f6f5ef8"
        },
        "path": "hia/platform/node_init_io_v1/qualify.py"
      }
    },
    "15": {
      "install_publication": {
        "identity": {
          "bytes": 28225,
          "sha256": "2ac4d77a4c6fb1c13478ac932ef9590063d5d6a8716307b9af1c43cd523c26c8"
        },
        "path": "hia/platform/node_init_cleanup_v1/install_publication.py"
      },
      "node_init_elf": {
        "identity": {
          "bytes": 18950,
          "sha256": "7c4b12c8e2d69a1f858767df996d0629db0799503d53278f7e22628474516bb9"
        },
        "path": "hia/platform/node_init_cleanup_v1/node_init_elf.py"
      },
      "qualification_common": {
        "identity": {
          "bytes": 39024,
          "sha256": "b32327fbcdad324453fdbaea73dd2b3a27c1582b7402ba2f0386dbbf0e0c060f"
        },
        "path": "hia/platform/node_init_cleanup_v1/qualification_common.py"
      },
      "qualification_controller": {
        "identity": {
          "bytes": 8633,
          "sha256": "790885be93195703c40dc03f0bc140f4bb8893ca37d00bfb057fbe1455d637d1"
        },
        "path": "hia/platform/node_init_cleanup_v1/qualification_controller.py"
      },
      "qualify": {
        "identity": {
          "bytes": 26036,
          "sha256": "2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c"
        },
        "path": "hia/platform/node_init_cleanup_v1/qualify.py"
      },
      "store_original": {
        "identity": {
          "bytes": 3154,
          "sha256": "69170f9dbe334a1f92856ba808476e917ce2306df7a9303ed76a2bc1a2b5e962"
        },
        "path": "hia/platform/node_init_cleanup_v1/store_original.py"
      }
    }
  },
  "registration": {
    "14": {
      "config/hia-migration-additions-v2.json": {
        "bytes": 193782,
        "sha256": "d1bd5bc202537be08391f030f0310df37bb1047feeb84afbb01edb7b16fbce35"
      },
      "hia/components.json": {
        "bytes": 1099864,
        "sha256": "306068261cf5c1a4c79e8e9671310058da18f4c8165a0c67874ff64e9f87b4f5"
      }
    },
    "15": {
      "config/hia-migration-additions-v2.json": {
        "bytes": 197727,
        "sha256": "f3486c992d96ad9956caa89a523a5af85c4b3979df071983892554a78569285e"
      },
      "hia/components.json": {
        "bytes": 1099916,
        "sha256": "0612d72c25bbb5f02a53083c3628e5cbc53a66cd3b6365be12096174fa5ea98b"
      }
    }
  },
  "schema": "trnm.node-init.test-fixtures.contract.v1",
  "suites": {
    "cleanup-publication": {
      "capsule": "hia/tests/node_init_cleanup_publication_original.py",
      "capsule_identity": {
        "bytes": 16355,
        "sha256": "5d196cf0441c5dececad51f433e3d8eb098ee1959eaa93385638dfa34d65ed28"
      },
      "entry": "hia/tests/test_node_init_cleanup_publication.py",
      "entry_identity": {
        "bytes": 255,
        "sha256": "4a329d39758a9eecc378c676c2020f90c2a3df10346c3147d0c75651a1265bbd"
      },
      "kind": "publication",
      "methods": {
        "NodeInitCleanupPublicationTests": [
          "test_both_generations_receipts_bind_complete_current_registry",
          "test_complete_source_union_and_prior_source_groups_are_required",
          "test_complete_synthetic_composition_preserves_every_prior_record",
          "test_dynamic_caller_closure_and_generated_cycle_rejection",
          "test_exact_binding_constants_sorted_roster_and_parent_profile_are_retained",
          "test_five_member_archive_rejects_mutation_reordering_and_old_only",
          "test_full_registration_restores_exact_fourteenth_then_thirteenth_graph",
          "test_member_symbol_call_and_scope_changes_are_rejected",
          "test_predecessor_code_and_initial_native_members_remain_exact",
          "test_publication_replacement_requires_exact_complete_prior_set",
          "test_registration_rejects_partial_graph_prior_mutation_and_duplicate_owners",
          "test_unbound_current_caller_set_refuses_before_build"
        ]
      },
      "version": 15
    },
    "cleanup-qualification": {
      "additional_methods": {
        "NodeArtifactOutputIsolationTests": [
          "test_action_environments_match_plan_without_expanding_scope",
          "test_artifact_from_another_build_role_is_refused",
          "test_original_and_copied_artifacts_survive_integration_implicit_bin"
        ]
      },
      "capsule": "hia/tests/node_init_cleanup_qualification_original.py",
      "capsule_identity": {
        "bytes": 27496,
        "sha256": "a4ba7efa1e1f57c71f902655d44829ed3d987e85bd4cd0e78e7f3051d4e04b2b"
      },
      "entry": "hia/tests/test_node_init_cleanup_qualification.py",
      "entry_identity": {
        "bytes": 905,
        "sha256": "e86b18d7cda00703ce68de39ce16ab611118e2aa067f917ff13368219b6b5ef9"
      },
      "kind": "qualification",
      "methods": {
        "NodeCleanupQualificationTests": [
          "test_actual_artifact_role_source_and_features_are_required",
          "test_clean_environment_drops_ambient_profiles_and_flags",
          "test_declared_source_closure_retains_all_groups_and_rejects_cycles",
          "test_frozen_archive_and_manifest_cannot_silently_shrink",
          "test_historical_source_pins_and_parent_inverse_remain_exact",
          "test_launch_failure_and_changed_command_streams_never_pass",
          "test_metadata_refuses_unreviewed_build_helper_or_generation_native",
          "test_metadata_requires_both_package_feature_selections",
          "test_negative_control_rejects_unrelated_exception_and_false_success",
          "test_original_roster_rejects_omission_duplicate_and_extra",
          "test_plan_is_exact_benign_scope_and_cross_profile_reopen",
          "test_predecessor_and_two_transport_contracts_cannot_be_reduced",
          "test_process_cut_witnesses_must_be_complete_and_ordered",
          "test_real_libtest_interleaving_and_zero_test_refusal",
          "test_real_selected_elf_full_text_and_sixteen_exact_controls",
          "test_selected_build_needs_actual_archive_cfg_and_profile_metadata",
          "test_selected_inspection_cannot_use_only_the_old_three_members",
          "test_shared_module_export_and_complete_library_inverse_are_required",
          "test_source_contract_refusal_precedes_any_process_launch",
          "test_status_full_schema_and_interval_equality_are_required",
          "test_store_lifecycle_snapshot_refuses_remaining_marker_or_links",
          "test_strict_inverse_restores_whole_original_and_refuses_region_mutation",
          "test_timeout_racing_zero_exit_is_recorded_as_failure"
        ]
      },
      "version": 15
    },
    "io-publication": {
      "capsule": "hia/tests/node_init_io_publication_original.py",
      "capsule_identity": {
        "bytes": 20792,
        "sha256": "3f39684df342e24fd5403cf02d40a9b6379f2d95e69b573fad34180b1d465fba"
      },
      "entry": "hia/tests/test_node_init_io_publication.py",
      "entry_identity": {
        "bytes": 250,
        "sha256": "816358ef14d51a75ac868aa50d5dab29f4c356ff3a1965bb725ee574c4e5b6f4"
      },
      "kind": "publication",
      "methods": {
        "NodeInitIoPublicationTests": [
          "test_ar_decoder_preserves_long_member_names_order_and_complete_extent",
          "test_binding_has_exact_constants_sorted_complete_sources_and_no_cycle",
          "test_build_command_selects_same_roots_selfhost_and_every_caller",
          "test_caller_closure_contains_nested_production_sources_and_limited_roster",
          "test_complete_registration_inverse_retains_every_prior_entry",
          "test_complete_synthetic_metadata_is_accepted_without_artifact_execution",
          "test_isolated_or_changed_prior_component_graph_is_rejected",
          "test_malformed_source_identities_do_not_become_rust_binding",
          "test_manifest_rejects_different_object_scope_and_call_target",
          "test_manifest_rejects_incomplete_or_conflicting_caller_and_support_maps",
          "test_migration_and_owner_controls_do_not_accept_replacing_history",
          "test_publication_installation_commits_binding_last_and_checks_prior_identity",
          "test_publication_installation_requires_all_three_and_refuses_partial_existing",
          "test_read_regular_rejects_file_links_without_following_them",
          "test_receipts_must_bind_this_registry_selfhost_and_original_objects",
          "test_source_paths_and_generated_source_cycles_are_rejected"
        ]
      },
      "version": 14
    },
    "io-qualification": {
      "additional_methods": {
        "NodeArtifactOutputIsolationTests": [
          "test_action_environments_match_plan_without_expanding_scope",
          "test_artifact_from_another_build_role_is_refused",
          "test_original_and_copied_artifacts_survive_integration_implicit_bin"
        ]
      },
      "capsule": "hia/tests/node_init_io_qualification_original.py",
      "capsule_identity": {
        "bytes": 23283,
        "sha256": "15c7e8aee9a7062a0f5de6df5b61c99306deea405b744333b51a8c216ebbcf84"
      },
      "entry": "hia/tests/test_node_init_io_qualification.py",
      "entry_identity": {
        "bytes": 900,
        "sha256": "43683f5cb5d7c28c0f3df8d5a994857a66befd0038283e76f531da14631cce3a"
      },
      "kind": "qualification",
      "methods": {
        "NodeInitializationQualificationTests": [
          "test_actual_artifact_role_source_and_features_are_required",
          "test_clean_environment_drops_ambient_profiles_and_flags",
          "test_declared_source_closure_retains_all_groups_and_rejects_cycles",
          "test_frozen_archive_and_manifest_cannot_silently_shrink",
          "test_launch_failure_and_changed_command_streams_never_pass",
          "test_metadata_refuses_unreviewed_build_helper_or_generation_native",
          "test_metadata_requires_both_package_feature_selections",
          "test_negative_control_rejects_unrelated_exception_and_false_success",
          "test_original_roster_rejects_omission_duplicate_and_extra",
          "test_plan_is_exact_benign_scope_and_cross_profile_reopen",
          "test_process_cut_witnesses_must_be_complete_and_ordered",
          "test_real_libtest_interleaving_and_zero_test_refusal",
          "test_real_selected_elf_full_text_and_ten_exact_controls",
          "test_selected_build_needs_actual_archive_cfg_and_profile_metadata",
          "test_source_contract_refusal_precedes_any_process_launch",
          "test_status_full_schema_and_interval_equality_are_required",
          "test_store_lifecycle_snapshot_refuses_remaining_marker_or_links",
          "test_strict_inverse_restores_whole_original_and_refuses_region_mutation",
          "test_timeout_racing_zero_exit_is_recorded_as_failure"
        ]
      },
      "version": 14
    }
  }
}''')
BOUNDARY = "trillionnium/crates/trnm-sqlite-io-boundary"
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
PUBLICATION = BOUNDARY + "/native"
NAMES = ("node_init_io_selfhost.hex", "node_init_io_selfhost.manifest.json")
LOCAL_MODULES = frozenset(("node_init_elf", "qualification_common",
                          "qualification_controller", "qualify", "store_original",
                          "install_publication"))
_GROUPS = {}
_LOCK = threading.RLock()
_CAPSULE_SERIAL = 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(path):
    path = Path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink(),
            "Node fixture input is not a regular file: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    require((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            "Node fixture input changed while reading: " + str(path))
    return raw


def _json(raw):
    def unique(items):
        result = {}
        for name, value in items:
            require(name not in result, "duplicate Node fixture JSON key: " + name)
            result[name] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def _canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def _root(path):
    path = Path(path).resolve()
    require(path.is_dir(), "Node fixture checkout is absent")
    return path


def _verify(root, relative, expected):
    raw = regular(root / relative)
    require(identity(raw) == expected, "Node fixture source identity differs: " + relative)
    return raw


def _execute_source(raw, path, namespace):
    exec(compile(raw, str(path), "exec", dont_inherit=True), namespace)


class _PrivateModules:
    def __init__(self, root, version):
        self.root = root
        self.version = version
        self.pins = PINS["platforms"][str(version)]
        token = hashlib.sha256(str(root).encode()).hexdigest()[:20]
        self.prefix = "_trnm_node_fixture_v" + str(version) + "_" + token
        self.cache = {}

    def source(self, name):
        row = self.pins[name]
        return _verify(self.root, row["path"], row["identity"])

    def load(self, name):
        raw = self.source(name)
        if name in self.cache:
            return self.cache[name]
        qualified = self.prefix + "." + name
        module = types.ModuleType(qualified)
        module.__file__ = str(self.root / self.pins[name]["path"])
        module.__package__ = self.prefix
        inherited_import = builtins.__import__

        def private_import(imported, globals=None, locals=None, fromlist=(), level=0):
            if level == 0 and imported in LOCAL_MODULES:
                require(imported in self.pins,
                        "undeclared private Node helper import: " + imported)
                return self.load(imported)
            return inherited_import(imported, globals, locals, fromlist, level)

        module.__dict__["__builtins__"] = {
            **vars(builtins), "__import__": private_import,
        }
        self.cache[name] = module
        sys.modules[qualified] = module
        _execute_source(raw, module.__file__, module.__dict__)
        return module

    def transaction(self, names):
        with _LOCK:
            for name in names:
                self.source(name)
            previous = set(self.cache)
            old_path = list(sys.path)
            try:
                return tuple(self.load(name) for name in names)
            except BaseException:
                for name in set(self.cache) - previous:
                    sys.modules.pop(self.prefix + "." + name, None)
                    del self.cache[name]
                raise
            finally:
                sys.path[:] = old_path


def private_modules(root, version):
    root = _root(root)
    require(version in (14, 15), "unsupported Node fixture version")
    key = (str(root), version)
    with _LOCK:
        group = _GROUPS.setdefault(key, _PrivateModules(root, version))
        names = tuple(name for name in ("node_init_elf", "qualification_common",
                                        "qualification_controller", "qualify", "store_original")
                      if name in group.pins)
        values = group.transaction(names)
        return dict(zip(names, values))


def _publisher(root, version):
    root = _root(root)
    key = (str(root), version)
    with _LOCK:
        group = _GROUPS.setdefault(key, _PrivateModules(root, version))
        return group.transaction(("install_publication",))[0]


def registration_fixture(root, version):
    root = _root(root)
    require(version in (14, 15), "unsupported Node fixture version")
    paths = ("hia/components.json", "config/hia-migration-additions-v2.json",
             *PINS["immutable"])
    files = {name: regular(root / name) for name in paths}
    for name, expected in PINS["immutable"].items():
        require(identity(files[name]) == expected,
                "Node fixture immutable registration differs: " + name)
    observed = {name: identity(files[name]) for name in paths[:2]}
    choices = [int(key) for key, value in PINS["registration"].items()
               if observed == value]
    require(len(choices) == 1, "Node fixture current registration is not an admitted version")
    current = choices[0]
    require(version <= current, "Node15 fixture requires an actual Node15 publication")
    _publisher(root, current).validate_registration(files)
    scope = "current-node" + str(current)
    if version == 14 and current == 15:
        publication = _publisher(root, 15)
        components = files["hia/components.json"]
        require(components.count(publication.COMPONENT_DELTA) == 1,
                "Node fixture cleanup component inverse is not unique")
        old_components = components.replace(publication.COMPONENT_DELTA, b"", 1)
        migration = _json(files["config/hia-migration-additions-v2.json"])
        require(migration["native_foundations"].pop() == publication.foundation_record(),
                "Node fixture cleanup foundation differs")
        require(migration["caller_extensions"].pop(publication.BASE.FOUNDATION_ID) ==
                list(publication.REUSED_CALLERS), "Node fixture prior caller extension differs")
        require(migration["caller_extensions"][publication.BASE.ENCODER_ID] ==
                list(publication.BASE.ENCODER_CALLERS + publication.REUSED_CALLERS),
                "Node fixture marker caller extension differs")
        migration["caller_extensions"][publication.BASE.ENCODER_ID] = list(publication.BASE.ENCODER_CALLERS)
        files = dict(files)
        files["hia/components.json"] = old_components
        files["config/hia-migration-additions-v2.json"] = publication.canonical_json(migration)
        require({name: identity(files[name]) for name in paths[:2]} ==
                PINS["registration"]["14"], "Node fixture exact Node14 registration inverse differs")
        scope = "verified-node14-parent-from-node15"
    _publisher(root, version).validate_registration(files)
    return files, {"requested_version": version, "current_version": current, "scope": scope,
                   "current_registration": observed,
                   "fixture_registration": {name: identity(raw) for name, raw in files.items()}}


def _new_output(root, version):
    explicit = os.environ.get("TRNM_NODE_INIT_TEST_FIXTURE_OUTPUT")
    if explicit:
        base = Path(explicit).resolve()
        require(not base.is_relative_to(root), "Node fixture evidence must be outside the checkout")
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
    elif os.environ.get("RUNNER_TEMP"):
        base = (Path(os.environ["RUNNER_TEMP"]) / "hia-observations/node-init-test-fixtures").resolve()
        require(not base.is_relative_to(root), "Node fixture evidence must be outside the checkout")
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
    else:
        base = None
    path = Path(tempfile.mkdtemp(prefix="node" + str(version) + "-", dir=base)).resolve()
    require(not path.is_relative_to(root), "Node fixture evidence must be outside the checkout")
    return path


def _save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(_canonical(value))


def _write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(raw)


def _command(output, name, argv, cwd):
    require(Path(argv[0]).name in ("ar", "cc"), "Node fixture command is not an object tool")
    directory = output / "commands" / name
    directory.mkdir(parents=True, mode=0o700)
    environment = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                   "TMPDIR": str(output)}
    try:
        result = subprocess.run(argv, cwd=cwd, env=environment, capture_output=True,
                                timeout=60, check=False)
    except BaseException as error:
        _save(directory / "launch-or-timeout.json",
              {"argv": list(argv), "type": type(error).__name__, "message": str(error),
               "native_output_executed": False})
        raise
    _write(directory / "stdout.raw", result.stdout)
    _write(directory / "stderr.raw", result.stderr)
    row = {"argv": list(argv), "cwd": str(cwd), "environment": environment,
           "returncode": result.returncode, "stdout": identity(result.stdout),
           "stderr": identity(result.stderr), "native_output_executed": False,
           "tool": {"path": str(Path(argv[0]).resolve()),
                    **identity(regular(Path(argv[0]).resolve()))}}
    _save(directory / "result.json", row)
    require(result.returncode == 0, "Node fixture object tool failed: " + name)
    return row


def _link(output, members):
    directory = output / "objects"
    directory.mkdir()
    names = []
    for name, raw in members.items():
        require(Path(name).name == name and name.endswith(".o"), "invalid Node fixture object name")
        _write(directory / name, raw)
        names.append(name)
    linked = output / "calibration.so"
    command = _command(output, "link-calibration",
                       ["/usr/bin/cc", "-shared", "-Wl,-Bsymbolic", "-Wl,--build-id=none",
                        *[str(directory / name) for name in names], "-o", str(linked)], output)
    require({name: regular(directory / name) for name in names} == members,
            "Node fixture object changed while linking")
    return regular(linked), linked, command


def qualification_fixture(root, version):
    root = _root(root)
    _, scope = registration_fixture(root, version)
    current = scope["current_version"]
    current_helpers = private_modules(root, current)
    selected_helpers = private_modules(root, version)
    active_manifest_raw = regular(root / PUBLICATION / NAMES[1])
    active_encoded = regular(root / PUBLICATION / NAMES[0])
    active_store = regular(root / STORE)
    manifest = _json(active_manifest_raw)
    archive, members = current_helpers["node_init_elf"].validate_archive(active_encoded, manifest)
    original_inputs = {NAMES[1]: identity(active_manifest_raw), NAMES[0]: identity(active_encoded),
                       STORE: identity(active_store)}
    if current == 15:
        parent_store = current_helpers["store_original"].recover_store(active_store)
        current_helpers["store_original"].recover_library(regular(root / BOUNDARY / "src/lib.rs"))
    else:
        parent_store = active_store
    inverse14 = _json(_verify(root, "hia/platform/node_init_io_v1/store_inverse.json",
                             PINS["inverse"]["14"]))
    private_modules(root, 14)["qualification_common"].recover_original_store(parent_store, inverse14)
    output = _new_output(root, version)
    commands = []
    try:
        selected_store = active_store if version == 15 else parent_store
        selected_manifest = manifest
        selected_encoded = active_encoded
        selected_archive = archive
        selected_members = members
        if version == 14 and current == 15:
            selected_manifest = copy.deepcopy(manifest["prior_three_manifest"])
            selected_members = {name: members[name] for name in selected_helpers["node_init_elf"].MEMBERS}
            directory = output / "parent-archive"
            directory.mkdir()
            for name, raw in selected_members.items():
                _write(directory / name, raw)
            commands.append(_command(output, "archive-parent-three",
                            ["/usr/bin/ar", "rcsD", str(directory / "parent.a"),
                             *list(selected_members)], directory))
            selected_archive = regular(directory / "parent.a")
            selected_encoded = (selected_archive.hex() + "\n").encode()
        checked_archive, checked_members = selected_helpers["node_init_elf"].validate_archive(
            selected_encoded, selected_manifest)
        require(checked_archive == selected_archive and checked_members == selected_members,
                "Node fixture selected archive changed")
        prefix = "TRNM_NODE_INIT_IO_TEST_" if version == 14 else "TRNM_NODE_INIT_CLEANUP_TEST_"
        overrides = {}
        explicit_publication = os.environ.get(prefix + "PUBLICATION")
        if explicit_publication:
            supplied = Path(explicit_publication)
            supplied_manifest_raw = regular(supplied / NAMES[1])
            supplied_encoded = regular(supplied / NAMES[0])
            supplied_manifest = _json(supplied_manifest_raw)
            supplied_archive, supplied_members = selected_helpers["node_init_elf"].validate_archive(
                supplied_encoded, supplied_manifest)
            require(supplied_archive == selected_archive and supplied_members == selected_members,
                    "explicit Node fixture publication has different native objects")
            selected_manifest = supplied_manifest
            selected_encoded = supplied_encoded
        publication = output / "publication"
        publication.mkdir()
        _write(publication / NAMES[0], selected_encoded)
        _write(publication / NAMES[1], _canonical(selected_manifest))
        overrides[prefix + "PUBLICATION"] = str(publication)
        supplied_store = os.environ.get(prefix + "STORE")
        if supplied_store:
            require(regular(Path(supplied_store)) == selected_store,
                    "explicit Node fixture store is not the verified version")
        store = output / "store.rs"
        _write(store, selected_store)
        overrides[prefix + "STORE"] = str(store)
        supplied_elf = os.environ.get(prefix + "ELF")
        if supplied_elf:
            linked_path = Path(supplied_elf)
            linked = regular(linked_path)
            linked_kind = "explicit-already-linked-elf-static-inspection-only"
        else:
            linked, linked_path, record = _link(output, selected_members)
            commands.append(record)
            linked_kind = "calibration-linked-from-actual-publication-objects-never-executed"
        inspected = selected_helpers["node_init_elf"].inspect_elf(linked, selected_members, "selected")
        overrides[prefix + "ELF"] = str(linked_path)
        require(regular(root / PUBLICATION / NAMES[1]) == active_manifest_raw and
                regular(root / PUBLICATION / NAMES[0]) == active_encoded and
                regular(root / STORE) == active_store,
                "Node fixture source interval changed")
        report = {"schema": "trnm.node-init.versioned-pure-fixture.v1", "status": "PREPARED",
                  **scope, "active_inputs": original_inputs,
                  "fixture_manifest": identity(_canonical(selected_manifest)),
                  "fixture_archive": identity(selected_archive),
                  "fixture_store": identity(selected_store), "fixture_elf": identity(linked),
                  "elf_kind": linked_kind, "elf_inspection": inspected, "commands": commands,
                  "environment_overrides_for_private_capsule_only": overrides,
                  "native_entries_executed": 0, "node_processes": 0, "cargo_processes": 0,
                  "whole_node_qualified": False}
        _save(output / "result.json", report)
        return overrides, report, output
    except BaseException as error:
        _save(output / "failure.json", {"type": type(error).__name__, "message": str(error),
                                        "commands": commands, "native_entries_executed": 0})
        raise


class _PrivateOs:
    def __init__(self, environment):
        self.environ = environment

    def __getattr__(self, name):
        return getattr(os, name)


def _invoke_setup(original, cls):
    return original(cls)


def _adapt_class(cls, module, root, version, kind):
    original = cls.__dict__["setUpClass"].__func__

    def setup(target):
        if kind == "publication":
            files, scope = registration_fixture(root, version)
            with tempfile.TemporaryDirectory(prefix="node-registration-fixture-") as temporary:
                fixture = Path(temporary)
                for name, raw in files.items():
                    _write(fixture / name, raw)
                prior = module.ROOT
                try:
                    module.ROOT = fixture
                    _invoke_setup(original, target)
                finally:
                    module.ROOT = prior
            target.node_fixture_scope = scope
        else:
            environment, report, output = qualification_fixture(root, version)
            prior = module.os
            try:
                module.os = _PrivateOs({**os.environ, **environment})
                _invoke_setup(original, target)
            finally:
                module.os = prior
            target.node_fixture_scope = report
            target.node_fixture_evidence = str(output / "result.json")
            print("Node pure fixture: " + str(output / "result.json") +
                  " (" + report["scope"] + "; native execution=0)", file=sys.stderr)
    setup.__name__ = "setUpClass"
    setup.__wrapped__ = original
    cls.setUpClass = classmethod(setup)


def install_test_module(namespace, suite):
    """Expose byte-exact retained cases with normal unittest ids and class fixtures."""
    global _CAPSULE_SERIAL
    require(suite in PINS["suites"], "unknown Node capsule suite")
    row = PINS["suites"][suite]
    root = _root(Path(namespace["__file__"]).resolve().parents[2])
    require(Path(namespace["__file__"]).resolve() == root / row["entry"],
            "Node capsule active entry path differs")
    _verify(root, row["entry"], row["entry_identity"])
    raw = _verify(root, row["capsule"], row["capsule_identity"])
    _publisher(root, row["version"])
    inherited_import = builtins.__import__

    def capsule_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in LOCAL_MODULES:
            values = private_modules(root, row["version"])
            require(name in values, "undeclared Node capsule helper import")
            return values[name]
        return inherited_import(name, globals, locals, fromlist, level)

    with _LOCK:
        _CAPSULE_SERIAL += 1
        private_name = "_trnm_node_capsule_" + suite.replace("-", "_") + "_" + str(_CAPSULE_SERIAL)
        module = types.ModuleType(private_name)
        module.__file__ = str(root / row["entry"])
        module.__package__ = "hia.tests"
        module.__dict__["__builtins__"] = {**vars(builtins), "__import__": capsule_import}
        before_path = list(sys.path)
        sys.modules[private_name] = module
        try:
            _execute_source(raw, root / row["capsule"], module.__dict__)
        except BaseException:
            sys.modules.pop(private_name, None)
            raise
        finally:
            sys.path[:] = before_path
        import unittest
        classes = [value for value in module.__dict__.values()
                   if isinstance(value, type) and issubclass(value, unittest.TestCase)
                   and value.__module__ == private_name]
        observed = {value.__name__: sorted(name for name in value.__dict__
                                          if name.startswith("test_")) for value in classes}
        require(observed == row["methods"], "Node capsule original test roster differs")
        for cls in classes:
            cls.__module__ = namespace["__name__"]
            _adapt_class(cls, module, root, row["version"], row["kind"])
        for name, value in module.__dict__.items():
            if not name.startswith("__"):
                namespace[name] = value
        namespace["__node_fixture_capsule__"] = module
        namespace["__node_fixture_version__"] = row["version"]
        namespace["__node_fixture_kind__"] = row["kind"]
        namespace["__node_fixture_methods__"] = observed


def assert_artifact_role_environments(case, root, version):
    """Check the actual planner and runner without creating or executing products."""
    from unittest.mock import patch
    case.assertIn(version, (14, 15))
    helpers = private_modules(root, version)
    common = helpers["qualification_common"]
    controller = helpers["qualification_controller"]
    runner = helpers["qualify"]
    settings = dict(controller.DESKTOP_SETTINGS)
    with tempfile.TemporaryDirectory(prefix="node-artifact-environments-") as temporary:
        output = Path(temporary).resolve() / "uncreated-output"
        with patch.dict(os.environ, {"RUSTFLAGS": "unreviewed", common.PROFILE: "wrong"}):
            plan = controller.execution_plan(root, output, settings)
        roles = {"ordinary-build": "ordinary", "unit-build": "unit",
                 "integration-build": "integration", "clippy": "clippy"}
        targets = set()
        for mode in ("default", "selected"):
            runtime = common.environment(settings, output, mode)
            row = plan["profiles"][mode]
            case.assertEqual(row["env"], runtime)
            case.assertEqual(set(row["cargo_env"]), {"metadata", *roles})
            for action, observed in row["cargo_env"].items():
                case.assertEqual(observed, runner.cargo_environment(settings, output, mode, action))
                expected = dict(runtime)
                if action in roles:
                    expected["CARGO_TARGET_DIR"] = str(output / "targets" / mode / roles[action])
                    targets.add(expected["CARGO_TARGET_DIR"])
                case.assertEqual(observed, expected)
                case.assertNotIn("RUSTFLAGS", observed)
                case.assertEqual(row["cargo"][action], common.cargo_argv(root, settings["rust_bin"], mode, action))
            case.assertEqual(row["directly_executed_unit_list"], list(common.UNIT_ACTIVE))
            case.assertEqual(row["unit_list"], [*common.UNIT_ACTIVE, common.UNIT_CHILD])
            case.assertEqual(row["integration_list"], [common.INTEGRATION])
            case.assertEqual(len(row["original_tests"]), 5)
            for action in ("", "build", "all-targets", "ordinary", "integration-build/../ordinary"):
                with case.assertRaisesRegex(ValueError, "^unapproved Cargo environment action$"):
                    runner.cargo_environment(settings, output, mode, action)
        case.assertEqual(len(targets), 8)
        case.assertEqual(len(plan["cli"]), 8)
        case.assertEqual({row["operation"] for row in plan["cli"]}, {"status", "recover"})
        case.assertFalse(output.exists())


def _artifact_output_fixture(case, root, version, output, mode, shared):
    """Model Cargo's integration implicit binary overwrite with inert bytes only."""
    from contextlib import nullcontext
    from unittest.mock import patch
    case.assertIn(version, (14, 15))
    helpers = private_modules(root, version)
    common = helpers["qualification_common"]
    controller = helpers["qualification_controller"]
    runner = helpers["qualify"]
    settings = dict(controller.DESKTOP_SETTINGS)
    source = output.parent / (output.name + "-source")
    source.mkdir()
    output.mkdir()
    features = ["default", common.FEATURE] if mode == "selected" else ["default"]
    metadata = {"packages": [
        {"id": "node", "name": "trnm-pon-node", "source": None,
         "manifest_path": str(source / common.NODE / "Cargo.toml"),
         "targets": [{"name": "trnm_pon_node", "kind": ["lib"],
                      "src_path": str(source / common.NODE / "src/lib.rs")}]},
        {"id": "boundary", "name": "trnm-sqlite-io-boundary", "source": None,
         "manifest_path": str(source / common.BOUNDARY / "Cargo.toml"),
         "targets": [{"name": "build-script-build", "kind": ["custom-build"],
                      "src_path": str(source / common.BOUNDARY / "build.rs")}]},
    ], "resolve": {"nodes": [
        {"id": "node", "features": features,
         "deps": [{"pkg": "boundary", "dep_kinds": [{"kind": None}]}]},
        {"id": "boundary", "features": features, "deps": []},
    ]}}
    archive = b"inert synthetic archive; never linked or executed\n"

    class SyntheticCommands:
        """This interface returns fixture JSON; it never delegates to Commands."""
        def __init__(self):
            self.records = []
            self.implicit_bin = None

        def artifact(self, role, target, opt_level):
            shapes = {
                "ordinary": ("trnm-pon-node", ["bin"], "src/main.rs", False, "debug/trnm-pon-node"),
                "unit": ("trnm_pon_node", ["lib"], "src/lib.rs", True, "debug/deps/unit-fixture"),
                "integration": ("native_node", ["test"], "tests/native_node.rs", True, "debug/deps/integration-fixture"),
            }
            name, kind, source_file, test, relative = shapes[role]
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("synthetic " + mode + " " + role + " opt_level=" + opt_level + "; never executed\n").encode())
            return {"reason": "compiler-artifact", "package_id": "node", "executable": str(path),
                    "target": {"name": name, "kind": kind, "src_path": str(source / common.NODE / source_file)},
                    "features": features, "profile": {"test": test, "opt_level": opt_level}, "fresh": False}

        def binding(self, target, action):
            out = target / "debug/build" / ("boundary-" + action) / "out"
            out.mkdir(parents=True)
            lines, cfgs, links, paths = [], [], [], []
            if mode == "selected":
                lines = ["cargo:rustc-cfg=node_init_io_hia", "cargo:metadata=node_init_io=selfhost",
                         "cargo:rustc-link-lib=static=" + runner.LIBRARY]
                cfgs = ["node_init_io_hia"]
                links = ["static=" + runner.LIBRARY]
                paths = ["native=" + str(out)]
                (out / ("lib" + runner.LIBRARY + ".a")).write_bytes(archive)
            (out.parent / "output").write_bytes(("\n".join(lines) + "\n").encode())
            return {"reason": "build-script-executed", "package_id": "boundary", "out_dir": str(out),
                    "cfgs": cfgs, "linked_libs": links, "linked_paths": paths}

        def run(self, label, argv, env, cwd=None, timeout=1800):
            case.assertTrue(label.startswith(mode + "-"))
            action = label[len(mode) + 1:]
            self.records.append({"label": label, "argv": list(argv), "env": dict(env)})
            if action == "metadata":
                return json.dumps(metadata).encode()
            roles = {"ordinary-build": "ordinary", "unit-build": "unit", "integration-build": "integration"}
            if action in roles:
                target = Path(env["CARGO_TARGET_DIR"])
                role = roles[action]
                rows = [self.artifact(role, target, "0" if role == "ordinary" else "3")]
                if role == "integration":
                    implicit = self.artifact("ordinary", target, "3")
                    rows.append(implicit)
                    self.implicit_bin = implicit["executable"]
                rows += [self.binding(target, action), {"reason": "build-finished", "success": True}]
                return b"".join(json.dumps(row).encode() + b"\n" for row in rows)
            rosters = {"unit-roster": (*common.UNIT_ACTIVE, common.UNIT_CHILD),
                       "ignored-child-roster": (common.UNIT_CHILD,),
                       "integration-roster": (common.INTEGRATION,)}
            if action in rosters:
                return "".join(name + ": test\n" for name in rosters[action]).encode()
            if action.startswith("unit-test-"):
                name = common.UNIT_ACTIVE[int(action.rsplit("-", 1)[1])]
                cuts = ""
            elif action == "initialization-process-cuts":
                name = common.INTEGRATION
                cuts = "".join("actual child exit86 at " + cut + "\n" for cut in common.CUTS)
            elif action == "strict-clippy":
                return b'{"reason":"build-finished","success":true}\n'
            else:
                raise AssertionError("unapproved synthetic command: " + action)
            return ("running 1 test\ntest " + name + " ... \n" + cuts +
                    "ok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 99 filtered out; finished in 0.01s\n").encode()

    commands = SyntheticCommands()
    override = patch.object(runner, "cargo_environment",
                            side_effect=lambda settings, output, mode, action:
                            common.environment(settings, output, mode)) if shared else nullcontext()
    with patch.object(subprocess, "Popen", side_effect=AssertionError("pure artifact test cannot launch a process")) as launch:
        with patch.object(runner, "inspect_elf", return_value={"synthetic_bytes_only": True}):
            with override:
                result = runner.execute_mode(source, output, settings, commands, mode, archive, {})
        launch.assert_not_called()
    case.assertEqual(len(commands.records), 13)
    expected_labels = [mode + "-" + action for action in (
        "metadata", "ordinary-build", "unit-build", "integration-build", "unit-roster",
        "ignored-child-roster", "integration-roster", *["unit-test-" + str(n) for n in range(len(common.UNIT_ACTIVE))],
        "initialization-process-cuts", "strict-clippy")]
    case.assertEqual([row["label"] for row in commands.records], expected_labels)
    plan = controller.execution_plan(source, output, settings)
    for row in commands.records:
        action = row["label"][len(mode) + 1:]
        cargo_action = "clippy" if action == "strict-clippy" else action
        if cargo_action in plan["profiles"][mode]["cargo"]:
            case.assertEqual(row["argv"], plan["profiles"][mode]["cargo"][cargo_action])
            wanted = common.environment(settings, output, mode) if shared else plan["profiles"][mode]["cargo_env"][cargo_action]
        else:
            wanted = plan["profiles"][mode]["env"]
        case.assertEqual(row["env"], wanted)
    return result, commands.implicit_bin


def assert_artifact_overwrite_isolation(case, root, version):
    """Require a failing shared-target witness and intact originals plus copies."""
    with tempfile.TemporaryDirectory(prefix="node-artifact-overwrite-") as temporary:
        base = Path(temporary).resolve()
        for mode in ("default", "selected"):
            for shared in (True, False):
                output = base / (mode + ("-shared" if shared else "-isolated"))
                result, implicit = _artifact_output_fixture(case, root, version, output, mode, shared)
                for role, artifact in result["artifacts"].items():
                    expected = {key: artifact[key] for key in ("bytes", "sha256")}
                    original = Path(artifact["cargo_path"])
                    copied = Path(artifact["path"])
                    case.assertEqual(copied, output / mode / (role + ".elf"))
                    case.assertEqual(identity(copied.read_bytes()), expected)
                    if shared and role == "ordinary":
                        case.assertEqual(str(original), implicit)
                        case.assertNotEqual(identity(original.read_bytes()), expected)
                    else:
                        case.assertEqual(identity(original.read_bytes()), expected)
                    if not shared:
                        case.assertTrue(original.is_relative_to(output / "targets" / mode / role))
                        case.assertNotEqual(str(original), implicit)


def assert_artifact_role_escape(case, root, version):
    """The real event validator must reject an artifact owned by another role."""
    helpers = private_modules(root, version)
    common = helpers["qualification_common"]
    with tempfile.TemporaryDirectory(prefix="node-artifact-escape-") as temporary:
        base = Path(temporary).resolve()
        source = base / "source"
        for mode in ("default", "selected"):
            ordinary = base / "targets" / mode / "ordinary"
            wrong = base / "targets" / mode / "integration" / "debug/trnm-pon-node"
            wrong.parent.mkdir(parents=True)
            wrong.write_bytes(b"inert wrong-role artifact; never executed\n")
            features = ["default", common.FEATURE] if mode == "selected" else ["default"]
            metadata = {"node": "node", "features": features}
            row = {"reason": "compiler-artifact", "package_id": "node", "executable": str(wrong),
                   "target": {"name": "trnm-pon-node", "kind": ["bin"], "src_path": str(source / common.NODE / "src/main.rs")},
                   "profile": {"test": False}, "features": features}
            with case.assertRaisesRegex(ValueError, "^Node artifact leaves its dedicated target directory$"):
                common.artifact_event(source, [row], metadata, mode, "ordinary", ordinary)


# Explicit current Marker fixture extension. The complete original 14/15
# provider above is retained as an exact prefix and in its original-source
# capsule. All existing 14/15 calls still execute their original functions.
# The independently pinned V2 helper owns only the added version17 route.
_original_private_modules_v15 = private_modules
_original_artifact_role_environments_v15 = assert_artifact_role_environments
_original_artifact_overwrite_isolation_v15 = assert_artifact_overwrite_isolation
_original_artifact_role_escape_v15 = assert_artifact_role_escape


def private_modules(root, version):
    if type(version) is int and version == 17:
        from hia.tests import node_init_qualification_fixtures_v2 as current
        return current.private_modules(root, version)
    return _original_private_modules_v15(root, version)


def assert_artifact_role_environments(case, root, version):
    if type(version) is int and version == 17:
        from hia.tests import node_init_qualification_fixtures_v2 as current
        return current.assert_artifact_role_environments(case, root, version)
    return _original_artifact_role_environments_v15(case, root, version)


def assert_artifact_overwrite_isolation(case, root, version):
    if type(version) is int and version == 17:
        from hia.tests import node_init_qualification_fixtures_v2 as current
        return current.assert_artifact_overwrite_isolation(case, root, version)
    return _original_artifact_overwrite_isolation_v15(case, root, version)


def assert_artifact_role_escape(case, root, version):
    if type(version) is int and version == 17:
        from hia.tests import node_init_qualification_fixtures_v2 as current
        return current.assert_artifact_role_escape(case, root, version)
    return _original_artifact_role_escape_v15(case, root, version)
