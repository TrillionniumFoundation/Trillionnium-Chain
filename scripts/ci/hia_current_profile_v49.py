#!/usr/bin/env python3
"""Bind retained native profiles to genuine V42 inputs without old-receipt projection.

The generated current drivers are ordinary tracked source files. This module
checks their complete declared source relation; it never executes a rewritten
historical module or changes an old reader's globals.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import types

ROOT = Path(__file__).resolve().parents[2]
CATALOG = "scripts/ci/hia_current_profiles_v49.json"
RELATIONS = "scripts/ci/hia_current_profile_adapters_v49.json"
HELPER = "scripts/ci/hia_current_profile_v49.py"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v9"
GRAPH_SCHEMA = "trnm.worker-decisions-producer-graph.v49"
V44_BASE_DRIVERS = {
    "generation-checked-bulk-consumer-v37": {"bytes": 61547,
        "sha256": "b60916051933c48f428e74320936ab1054da39dac8d05700dbecc6f0d2e52455"},
    "generation-verify-consumer-v39": {"bytes": 64768,
        "sha256": "0f5653bbe364016813a470659bbd510131702f964b8c1a45793316749b866e9d"},
}
V45_BASE_DRIVERS = {
    "generation-checked-bulk-consumer-v37": {
        "base_current_driver": "scripts/ci/run_current_profile_v42_generation_checked_bulk_consumer_v37.py",
        "base_current_identity": {"bytes": 63101, "sha256": "0f856b8ffa7b9d3a72ac3cc2bb309c1797b8cd5477917836e6b4d3cab8a5f8ab"},
        "base_edit_count": 20,
        "source_scope": "scripts/ci/hia_current_execution_scope_v45.json"},
    "generation-verify-consumer-v39": {
        "base_current_driver": "scripts/ci/run_current_profile_v42_generation_verify_consumer_v39.py",
        "base_current_identity": {"bytes": 66289, "sha256": "d392f4349a597d82665737e0e136cebc1e1c2ceaa5d80b13b6d260ec166f79a6"},
        "base_edit_count": 23,
        "source_scope": "scripts/ci/hia_current_execution_scope_v45.json"},
}
WORKER_V12_BASE_DRIVER = "scripts/ci/run_current_profile_v42_worker_current_v42.py"
WORKER_V12_BASE_IDENTITY = {"bytes": 6054,
    "sha256": "98f31941506bf852da7a80782a6331766a4c5973be189174aec75280521463f7"}
RELEASE_V6_BASES = {
    "release-unsigned-current-v6": {
        "base_edit_count": 10,
        "base_identity": {"bytes": 24448, "sha256": "06893733d9ee67ca4e64481848ac9a327e57081dcfa5d1b9613f2c22bcfcba1c"},
        "previous_path": "scripts/ci/run_current_profile_v42_release_unsigned_current_v5.py"},
    "hia/platform/release_unsigned_current_graph_v6/contract.py": {
        "base_edit_count": 20,
        "base_identity": {"bytes": 12710, "sha256": "548efe7e553ed0b11d3c24682a5ab2c2ad77b6fe6418e67833b0d387b182c280"},
        "previous_path": "hia/platform/release_unsigned_current_graph_v5/contract.py"},
    "hia/platform/release_unsigned_current_graph_v6/current.py": {
        "base_edit_count": 3,
        "base_identity": {"bytes": 19213, "sha256": "2211dda366c7590eb2374bdef4b730e6be42b7a21ae75db8c91446872d5067b4"},
        "previous_path": "hia/platform/release_unsigned_current_graph_v5/current.py"},
}
V48_BASE_DRIVERS = {'generation-checked-bulk-consumer-v37': {'base_current_driver': 'scripts/ci/run_current_profile_v45_generation_checked_bulk_consumer_v37.py', 'base_current_identity': {'bytes': 63627, 'sha256': '6883f9d79dfa8a555c71627d434a4fce30f50d4ecc9665b38ec6536fc7edb9dd'}, 'base_edit_count': 35, 'source_scope': 'scripts/ci/hia_current_execution_scope_v48.json'}, 'generation-verify-consumer-v39': {'base_current_driver': 'scripts/ci/run_current_profile_v45_generation_verify_consumer_v39.py', 'base_current_identity': {'bytes': 66815, 'sha256': '13b16b6489806bf30ae54bb3c0538f8502384251941eb638870a7848e0b84362'}, 'base_edit_count': 38, 'source_scope': 'scripts/ci/hia_current_execution_scope_v48.json'}}
V49_BASE_DRIVERS = {'generation-checked-bulk-consumer-v37': {'base_current_driver': 'scripts/ci/run_current_profile_v48_generation_checked_bulk_consumer_v37.py', 'base_current_identity': {'bytes': 64946, 'sha256': '8ca179fac46771a563216cbc4b41d875a5dd0fabcbf3861f97da1d4302058400'}, 'base_edit_count': 47, 'source_scope': 'scripts/ci/hia_current_execution_scope_v49.json'}, 'generation-verify-consumer-v39': {'base_current_driver': 'scripts/ci/run_current_profile_v48_generation_verify_consumer_v39.py', 'base_current_identity': {'bytes': 68142, 'sha256': '18ba65332fb3b947b9a8e082539a19eabef7ff912affc63b240867ab1e4a68a4'}, 'base_edit_count': 52, 'source_scope': 'scripts/ci/hia_current_execution_scope_v49.json'}}
PREVIOUS_ROUTING_HISTORY = '.github/workflow-history/current-routing-v48/manifest.json'
PREVIOUS_ROUTING_HISTORY_FILES = ('.github/workflow-history/current-routing-v48/.github/workflows/generation-current-consumers-v42.yml', '.github/workflow-history/current-routing-v48/.github/workflows/generation-recovery-digests-v47.yml', '.github/workflow-history/current-routing-v48/.github/workflows/hia-current-profiles-v42.yml', '.github/workflow-history/current-routing-v48/scripts/ci/hia_current_profile_adapters_v42.json', '.github/workflow-history/current-routing-v48/scripts/ci/hia_current_profile_v42.py', '.github/workflow-history/current-routing-v48/scripts/ci/hia_current_profiles_v42.json', '.github/workflow-history/current-routing-v48/scripts/ci/hia_current_workflow_v42.py', '.github/workflow-history/current-routing-v48/scripts/ci/test_generation_witness_owned_transport_current_v3.py', '.github/workflow-history/current-routing-v48/scripts/ci/test_hia_current_profiles_v42.py', '.github/workflow-history/current-routing-v48/scripts/ci/test_hia_workflow_source_scope_v42.py')
ROUTING_HISTORY = '.github/workflow-history/current-routing-v49/manifest.json'
ROUTING_HISTORY_SHA256 = "ee8be68e25ced154866786a0eea4860eb5d69426065b817caa58e390ee749e32"
ROUTING_HISTORY_FILES = ('.github/workflow-history/current-routing-v49/.github/workflows/generation-current-consumers-v42.yml', '.github/workflow-history/current-routing-v49/.github/workflows/generation-recovery-digests-v47.yml', '.github/workflow-history/current-routing-v49/.github/workflows/hia-current-profiles-v42.yml', '.github/workflow-history/current-routing-v49/scripts/ci/hia_current_profile_adapters_v42.json', '.github/workflow-history/current-routing-v49/scripts/ci/hia_current_profile_v42.py', '.github/workflow-history/current-routing-v49/scripts/ci/hia_current_profiles_v42.json', '.github/workflow-history/current-routing-v49/scripts/ci/hia_current_workflow_v42.py', '.github/workflow-history/current-routing-v49/scripts/ci/test_generation_witness_owned_transport_current_v3.py', '.github/workflow-history/current-routing-v49/scripts/ci/test_hia_current_profiles_v42.py', '.github/workflow-history/current-routing-v49/scripts/ci/test_hia_workflow_source_scope_v42.py')
COMMON_SOURCES = (HELPER, CATALOG, RELATIONS, ROUTING_HISTORY, *ROUTING_HISTORY_FILES,
    "scripts/ci/hia_exact_ci_inputs_v49.py", "scripts/ci/hia_exact_ci_graph_v49.py",
    "scripts/ci/hia_current_graph_compat_v49.py",
    "scripts/ci/test_hia_exact_ci_inputs_v49.py", "scripts/ci/test_hia_exact_ci_graph_v49.py",
    "scripts/ci/test_hia_current_profiles_v49.py",
    PREVIOUS_ROUTING_HISTORY, *PREVIOUS_ROUTING_HISTORY_FILES,
    "scripts/ci/hia_exact_ci_inputs_v42.py", "scripts/ci/hia_exact_ci_graph_v42.py",
    "scripts/ci/hia_current_graph_compat_v42.py",
    "scripts/ci/test_hia_current_profiles_v42.py",
    "scripts/ci/hia_current_workflow_v42.py",
    "scripts/ci/hia_workflow_source_scope_v42.py",
    "scripts/ci/test_hia_workflow_source_scope_v42.py",
    "scripts/ci/README-hia-current-source-routing-v42.md",
    ".github/workflows/hia-current-profiles-v42.yml",
    ".github/workflows/generation-current-consumers-v42.yml",
    ".github/workflows/generation-recovery-digests-v47.yml",
    ".github/workflow-history/exact-source-v1/generation-current-consumers-v42-initial.yml")


CURRENT_GRAPH_BASES = {'generation-checked-bulk-consumer-v37': {'base_current_driver': 'scripts/ci/run_current_profile_v48_generation_checked_bulk_consumer_v37.py', 'base_current_identity': {'bytes': 64946, 'sha256': '8ca179fac46771a563216cbc4b41d875a5dd0fabcbf3861f97da1d4302058400'}, 'base_edit_count': 47, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-checkpoint-v22': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_checkpoint_v22.py', 'base_current_identity': {'bytes': 26959, 'sha256': '1fb8a20584df56c8c8c4d6bdf8edefa2ff13f8aa574de8813a08768474e46ec9'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-native-current-v14': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_native_current_v14.py', 'base_current_identity': {'bytes': 6375, 'sha256': 'bc74050896ba2a393a2855f26b52402a5920456067a85f31809155355c587806'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-native-mutation-v29': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_native_mutation_v29.py', 'base_current_identity': {'bytes': 16299, 'sha256': '3d5cef46f6a3b530281551d278ab4043cc26b5d3a1def9e35687788f8432a5c6'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-optimized-native-mutation-v31': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_optimized_native_mutation_v31.py', 'base_current_identity': {'bytes': 20237, 'sha256': '001c16e377f1d7c98ead1f1fe7044afcd72180c4c89959910599730b94ec359e'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-physical-result-v23': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_physical_result_v23.py', 'base_current_identity': {'bytes': 12984, 'sha256': '3c86b0e65e4ebe798f46949fe63fbed6601794a3d0ebab09bc74742041660e3b'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-sqlite-fenced-prepare-v21': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_sqlite_fenced_prepare_v21.py', 'base_current_identity': {'bytes': 26491, 'sha256': '0943d59f5747382b72802337b6c2b41d97e81120bfa3ef7f214e17610554e452'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-sqlite-readback-owned-witness-v18': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_sqlite_readback_owned_witness_v18.py', 'base_current_identity': {'bytes': 9319, 'sha256': '301af96d615f58c318ec032777c114b731dc8744e82236a0ce0391c079be4226'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-sqlite-readback-recoverable-owner-v20': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_sqlite_readback_recoverable_owner_v20.py', 'base_current_identity': {'bytes': 21707, 'sha256': '783cb71d5c2a1b17af8a137653cceb2091584dbe7eb15c88355860b34ab77220'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-streaming-bulk-fold-v34': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_streaming_bulk_fold_v34.py', 'base_current_identity': {'bytes': 13176, 'sha256': 'd1a01a4576a841cfaea6f0df282d172f550668c418c7fdb18986715de513557d'}, 'base_edit_count': 7, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-streaming-local-mutation-v33': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_streaming_local_mutation_v33.py', 'base_current_identity': {'bytes': 53339, 'sha256': '50a2c604ca2e907413b29becf8a56ac783555f6cd6fae8bbba3d94b73eddc1bd'}, 'base_edit_count': 7, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-streaming-prepare-v32': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_streaming_prepare_v32.py', 'base_current_identity': {'bytes': 61626, 'sha256': 'b79ccf8983376999631b026e493ebbb0383afa555d729b0041c07c7e8a739cdf'}, 'base_edit_count': 6, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-verify-consumer-v39': {'base_current_driver': 'scripts/ci/run_current_profile_v48_generation_verify_consumer_v39.py', 'base_current_identity': {'bytes': 68142, 'sha256': '18ba65332fb3b947b9a8e082539a19eabef7ff912affc63b240867ab1e4a68a4'}, 'base_edit_count': 52, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-binding-v15': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_binding_v15.py', 'base_current_identity': {'bytes': 6184, 'sha256': 'a2cda19a0a37be1e2876665c8001019dab917c2f53157efa0d48ee5de821b01a'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-constructor-v17': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_constructor_v17.py', 'base_current_identity': {'bytes': 8849, 'sha256': '2b0bd7f7461da8e0e449a9ccf3802a3411347da74f2e608560dba8534a1946cb'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-linux-io-v26': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_linux_io_v26.py', 'base_current_identity': {'bytes': 8922, 'sha256': 'd6a5aa928d3b697b502243cc56468f72bd0993e3c65ce7e7026270de9958d952'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-native-stack-v27': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_native_stack_v27.py', 'base_current_identity': {'bytes': 14605, 'sha256': '4c70706dc23fa41b16e3f6ff132a1a26fb96fe6001358c19f31aa87805cf5af0'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-optimized-native-stack-v30': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_optimized_native_stack_v30.py', 'base_current_identity': {'bytes': 17605, 'sha256': '62b15275bf3521f29f96cc905276da94a6264a3d3302f1e32033d707b65d9b6d'}, 'base_edit_count': 7, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-owned-transport-v25': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_owned_transport_v25.py', 'base_current_identity': {'bytes': 12060, 'sha256': '49fd47e780d9ba2ba7f0a65b8d1f35181a9051a0678247ed502a5b73e66464c2'}, 'base_edit_count': 7, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-request-v16': {'base_current_driver': 'scripts/ci/run_current_profile_v42_generation_witness_request_v16.py', 'base_current_identity': {'bytes': 8283, 'sha256': '954d8e72fbecbca641db44fa50e40d7112e428204fcf4a5c0a685d9906a433c8'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'pq-sign-matrix-cache-v24': {'base_current_driver': 'scripts/ci/run_current_profile_v42_pq_sign_matrix_cache_v24.py', 'base_current_identity': {'bytes': 5071, 'sha256': '953b13dae07b6dff667c53be7f455d0abca9cd7a861e1be1fc0dc1b520d9b912'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'release-unsigned-current-v6': {'base_current_driver': 'scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py', 'base_current_identity': {'bytes': 24448, 'sha256': '5cecb04507f9cb01c6c8198b6643614226e19aaa72e602023124b57920e1a085'}, 'base_edit_count': 14, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'worker-current-v42': {'base_current_driver': 'scripts/ci/run_current_profile_v42_worker_current_v12.py', 'base_current_identity': {'bytes': 6048, 'sha256': 'fe62553f5443e2d53b85843b7865359b83d52ad2a80938499af11b40ac019c26'}, 'base_edit_count': 10, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'generation-witness-owned-transport-current-v3': {'base_current_driver': 'scripts/ci/run_generation_witness_owned_transport_current_v3.py', 'base_current_identity': {'bytes': 12881, 'sha256': '0fe663a8df8812a3e32246eefb04a563750070623cc5bd8e1fb3b2deec9cc16c'}, 'base_edit_count': 4, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}, 'worker-current-v12': {'base_current_driver': 'scripts/ci/run_worker_current_graph_v12.py', 'base_current_identity': {'bytes': 7917, 'sha256': 'cf492d0545d22c2976f2b59b81e7d65efd0affe32ef3e0abe0c9e1464e0432da'}, 'base_edit_count': 5, 'input_schema': 'trnm.hia-public-exact-ci-inputs.v9', 'graph_schema': 'trnm.worker-decisions-producer-graph.v49'}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(root, name):
    require(type(name) is str and name and not name.startswith("/")
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "Noncanonical current profile source path")
    path = Path(root) / name
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Linked or nonregular current profile source")
    return path.read_bytes(), info.st_mode


def transform(raw, relation):
    require(type(relation) is dict and identity(raw) == relation.get("retained_identity"),
            "Retained native driver differs from its reviewed source relation")
    text = raw.decode("utf-8")
    require(type(relation.get("edits")) is list and relation["edits"],
            "An explicit complete current-adapter relation is required")
    for change in relation["edits"]:
        require(type(change) is dict and set(change) == {"old", "new", "occurrences"}
                and type(change["old"]) is str and change["old"]
                and type(change["new"]) is str and change["new"]
                and type(change["occurrences"]) is int and change["occurrences"] > 0
                and text.count(change["old"]) == change["occurrences"],
                "Ambiguous or incomplete current-adapter source relation")
        text = text.replace(change["old"], change["new"])
    actual = text.encode("utf-8")
    require(identity(actual) == relation.get("current_identity"),
            "Complete current driver relation does not reproduce its identity")
    return actual


def source_files(profile, root=ROOT):
    catalog = json.loads(regular(root, CATALOG)[0])
    require(catalog.get("schema") == "trnm.hia-current-profile-source-routing.v49"
            and catalog.get("historical_execution_qualifies_current") is False
            and profile in catalog.get("profiles", {}), "Unknown current native profile")
    spec = catalog["profiles"][profile]
    relations = json.loads(regular(root, RELATIONS)[0])
    controls = spec.get("current_control_scripts", ())
    components = spec.get("component_relations", ())
    return tuple(dict.fromkeys((*COMMON_SOURCES, spec["retained_driver"],
        spec["current_driver"], *controls, *components, *spec.get("extra_source_files", ()),
        *(relations["controls"][name]["retained_driver"] for name in controls),
        *(relations["components"][name]["retained_driver"] for name in components),
        *(row["archive"] for row in catalog["workflows"]
                                 if profile in row["current_profiles"]),
        *(scope["archive"] for row in catalog["workflows"]
          if profile in row["current_profiles"]
          for scope in row.get("historical_job_scopes", {}).values()))))


def source_relation(profile, root=ROOT):
    catalog = json.loads(regular(root, CATALOG)[0])
    relations = json.loads(regular(root, RELATIONS)[0])
    require(relations.get("schema") == "trnm.hia-current-profile-adapter-relations.v49"
            and profile in catalog.get("profiles", {}) and profile in relations.get("profiles", {}),
            "The complete native profile relation is missing")
    spec, relation = catalog["profiles"][profile], relations["profiles"][profile]
    require(relation["retained_driver"] == spec["retained_driver"]
            and relation["current_driver"] == spec["current_driver"]
            and relation["current_schema"] == spec["current_schema"]
            and spec.get("require_original_native_profile_and_commands") is True,
            "Current profile source map and relation disagree")
    if profile == "worker-current-v42":
        previous = worker_v12_base(regular(root, relation["retained_driver"])[0], relation)
        require(regular(root, WORKER_V12_BASE_DRIVER)[0] == previous
                and relation["current_schema"] == "trnm.hia-current-profile.worker-current-v42.v13"
                and WORKER_V12_BASE_DRIVER in spec.get("extra_source_files", ()),
                "V12 Worker route must preserve the exact prior current adapter")
    if profile == "release-unsigned-current-v6":
        previous = release_v6_base(profile, regular(root, relation["retained_driver"])[0], relation)
        require(regular(root, RELEASE_V6_BASES[profile]["previous_path"])[0] == previous,
                "V6 Release must preserve the complete prior current driver separately")
    if profile in V44_BASE_DRIVERS:
        execution_base(profile, regular(root, relation["retained_driver"])[0], relation)
        previous = execution_v45_base(profile, regular(root, relation["retained_driver"])[0], relation)
        require(regular(root, V45_BASE_DRIVERS[profile]["base_current_driver"])[0] == previous
                and {"scripts/ci/hia_current_execution_scope_v45.py",
                     "scripts/ci/hia_current_execution_scope_v45.json",
                     "scripts/ci/test_hia_current_execution_scope_v45.py",
                     V45_BASE_DRIVERS[profile]["base_current_driver"]}
                    <= set(spec.get("extra_source_files", ())),
                "Common V45 execution lacks both components or its retained V44 source scope")
        complete_v45 = execution_v48_base(profile, regular(root, relation["retained_driver"])[0], relation, root)
        require(regular(root, V48_BASE_DRIVERS[profile]["base_current_driver"])[0] == complete_v45
                and {"scripts/ci/hia_current_execution_scope_v48.py", "scripts/ci/hia_current_execution_scope_v48.json",
                     "scripts/ci/test_hia_current_execution_scope_v48.py",
                     "scripts/ci/hia_current_profile_common_v48.py",
                     "scripts/ci/test_hia_current_profile_common_v48.py",
                     V48_BASE_DRIVERS[profile]["base_current_driver"]}
                    <= set(spec.get("extra_source_files", ())),
                "Current V48 execution lacks G47 admission or the complete retained V45 adapter")
        complete_v48 = execution_v49_base(profile, regular(root, relation["retained_driver"])[0], relation, root)
        require(regular(root, V49_BASE_DRIVERS[profile]["base_current_driver"])[0] == complete_v48
                and spec.get("execution_scope") == "scripts/ci/hia_current_execution_scope_v49.json"
                and relation["current_schema"].endswith(".v49")
                and {"scripts/ci/hia_current_execution_scope_v49.py", spec["execution_scope"],
                     "scripts/ci/test_hia_current_execution_scope_v49.py",
                     "scripts/ci/hia_current_profile_common_v49.py",
                     "scripts/ci/test_hia_current_profile_common_v49.py",
                     V49_BASE_DRIVERS[profile]["base_current_driver"]}
                    <= set(spec.get("extra_source_files", ())),
                "Current V49 execution lacks the exact registry revision or retained V48 adapter")
    current_graph_base(profile, regular(root, relation["retained_driver"])[0], relation, root)
    expected = transform(regular(root, relation["retained_driver"])[0], relation)
    require(regular(root, relation["current_driver"])[0] == expected,
            "The actual current driver changes more than its declared source admission")
    for name in spec.get("current_control_scripts", ()):
        control = relations["controls"][name]
        require(control["current_driver"] == name
                and control.get("historical_workflow_checks_qualify_current") is False,
                "A retained historical source control cannot qualify current execution")
        require(regular(root, name)[0] == transform(regular(root, control["retained_driver"])[0], control),
                "Retained native controls changed beyond the explicit workflow source scope")
    for name in spec.get("component_relations", ()):
        component = relations["components"][name]
        if profile == "release-unsigned-current-v6" and name in RELEASE_V6_BASES:
            release_v6_base(name, regular(root, component["retained_driver"])[0], component)
        require(component["current_driver"] == name
                and regular(root, name)[0] == transform(regular(root, component["retained_driver"])[0], component),
                "A new internal component changes more than its explicit source-domain relation")
    return relation


def release_v6_base(name, retained, relation):
    """Keep the whole prior V42 implementation before its explicit namespace move."""
    require(name in RELEASE_V6_BASES, "Unknown Release namespace migration")
    extension = relation.get("release_v6_extension")
    expected = RELEASE_V6_BASES[name]
    require(type(extension) is dict
            and json.dumps(extension, sort_keys=True, allow_nan=False)
                == json.dumps(expected, sort_keys=True, allow_nan=False)
            and type(extension.get("base_edit_count")) is int
            and len(relation["edits"]) > extension["base_edit_count"],
            "V6 Release must preserve its exact complete earlier current source relation")
    return transform(retained, {**relation,
        "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": expected["base_identity"]})


def worker_v12_base(retained, relation):
    """Keep the complete previous current Worker driver as a separate exact source."""
    extension = relation.get("worker_v12_extension")
    require(type(extension) is dict and set(extension) == {
                "base_current_driver", "base_current_identity", "base_edit_count", "component"}
            and extension["base_current_driver"] == WORKER_V12_BASE_DRIVER
            and extension["base_current_identity"] == WORKER_V12_BASE_IDENTITY
            and type(extension["base_edit_count"]) is int
            and 0 < extension["base_edit_count"] < len(relation["edits"])
            and extension["component"] == "hia/platform/worker_ingress_current_graph_v12/contract.py",
            "V12 Worker extension must preserve its genuine prior current source relation")
    return transform(retained, {**relation,
        "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": WORKER_V12_BASE_IDENTITY})


def execution_base(profile, retained, relation):
    """Reproduce the exact prior current adapter before the reviewed V44 additions."""
    require(profile in V44_BASE_DRIVERS, "Unknown V44 current adapter extension")
    extension = relation.get("v44_execution_extension")
    require(type(extension) is dict and set(extension) == {
                "base_current_identity", "base_edit_count", "source_scope"}
            and extension["base_current_identity"] == V44_BASE_DRIVERS[profile]
            and type(extension["base_edit_count"]) is int
            and 0 < extension["base_edit_count"] < len(relation["edits"])
            and extension["source_scope"] == "scripts/ci/hia_current_execution_scope_v44.json",
            "V44 extension must preserve its exact prior current adapter")
    return transform(retained, {**relation,
        "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": V44_BASE_DRIVERS[profile]})


def execution_v45_base(profile, retained, relation):
    """Reproduce the entire V44 adapter before adding the common checkpoint."""
    require(profile in V45_BASE_DRIVERS, "Unknown V45 current adapter extension")
    extension = relation.get("v45_execution_extension")
    expected = V45_BASE_DRIVERS[profile]
    require(type(extension) is dict
            and json.dumps(extension, sort_keys=True, allow_nan=False)
                == json.dumps(expected, sort_keys=True, allow_nan=False)
            and type(extension.get("base_edit_count")) is int
            and len(relation["edits"]) > extension["base_edit_count"],
            "V45 extension must preserve its complete earlier V44 adapter")
    return transform(retained, {**relation,
        "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": expected["base_current_identity"]})



def execution_v48_base(profile, retained, relation, root=ROOT):
    """Reconstruct the complete immutable V45 adapter before any V48 edit."""
    require(profile in V48_BASE_DRIVERS, "Unknown V48 current-profile extension")
    expected = V48_BASE_DRIVERS[profile]
    extension = relation.get("v48_execution_extension")
    require(type(extension) is dict
            and json.dumps(extension, sort_keys=True, allow_nan=False)
                == json.dumps(expected, sort_keys=True, allow_nan=False)
            and type(extension.get("base_edit_count")) is int
            and len(relation["edits"]) > extension["base_edit_count"],
            "V48 must preserve the entire V45 adapter and its original edit prefix")
    archive = ".github/workflow-history/current-routing-v48/scripts/ci/hia_current_profile_adapters_v42.json"
    raw = regular(root, archive)[0]
    require(identity(raw) == {"bytes": 167188,
            "sha256": "4f3751e6c84ae5934d1f8313e605f4d337f15527d3791d211767108f4f2e557d"},
            "The complete published V45 adapter relations changed")
    prior = json.loads(raw)["profiles"][profile]
    require(relation["edits"][:extension["base_edit_count"]] == prior["edits"]
            and all(relation[key] == prior[key] for key in (
                "retained_driver", "retained_identity", "v44_execution_extension", "v45_execution_extension"))
            and prior["current_driver"] == expected["base_current_driver"]
            and prior["current_identity"] == expected["base_current_identity"],
            "V48 changed or reordered an original V44/V45 relation prefix")
    return transform(retained, {**relation,
        "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": expected["base_current_identity"]})


def current_graph_base(profile, retained, relation, root=ROOT):
    """Preserve the full published adapter before an explicit V49 source layer."""
    require(profile in CURRENT_GRAPH_BASES, "Unknown V49 native profile")
    expected = CURRENT_GRAPH_BASES[profile]
    extension = relation.get("v49_graph_extension")
    require(type(extension) is dict
            and json.dumps(extension, sort_keys=True, allow_nan=False)
                == json.dumps(expected, sort_keys=True, allow_nan=False)
            and type(extension.get("base_edit_count")) is int,
            "V49 graph admission must preserve the complete published adapter")
    raw = regular(root, ".github/workflow-history/current-routing-v49/scripts/ci/hia_current_profile_adapters_v42.json")[0]
    require(identity(raw) == {"bytes": 179323, "sha256": "4c584560942cf545252fe00af69c541d2a0556ed423c8005a2ae6a291114248a"},
            "The complete published adapter authority changed")
    previous = json.loads(raw)["profiles"][profile]
    require(relation["edits"][:extension["base_edit_count"]] == previous["edits"]
            and relation["retained_driver"] == previous["retained_driver"]
            and relation["retained_identity"] == previous["retained_identity"],
            "A V49 adapter omitted or reordered its complete original source relation")
    observed = transform(retained, {**relation, "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": expected["base_current_identity"]})
    require(regular(root, expected["base_current_driver"])[0] == observed,
            "The original published current adapter changed")
    return observed


def execution_v49_base(profile, retained, relation, root=ROOT):
    """Reconstruct every byte and edit of the published V48 adapter."""
    require(profile in V49_BASE_DRIVERS, "Unknown V49 current-profile extension")
    expected = V49_BASE_DRIVERS[profile]
    extension = relation.get("v49_execution_extension")
    require(type(extension) is dict
            and json.dumps(extension, sort_keys=True, allow_nan=False)
                == json.dumps(expected, sort_keys=True, allow_nan=False)
            and type(extension.get("base_edit_count")) is int
            and len(relation["edits"]) > extension["base_edit_count"],
            "V49 must preserve the entire V48 adapter and original edit prefix")
    raw = regular(root, ".github/workflow-history/current-routing-v49/scripts/ci/hia_current_profile_adapters_v42.json")[0]
    require(identity(raw) == {'bytes': 179323, 'sha256': '4c584560942cf545252fe00af69c541d2a0556ed423c8005a2ae6a291114248a'},
            "The complete published V48 adapter relations changed")
    prior = json.loads(raw)["profiles"][profile]
    require(relation["edits"][:extension["base_edit_count"]] == prior["edits"]
            and all(relation[key] == prior[key] for key in (
                "retained_driver", "retained_identity", "v44_execution_extension", "v45_execution_extension", "v48_execution_extension"))
            and prior["current_driver"] == expected["base_current_driver"]
            and prior["current_identity"] == expected["base_current_identity"],
            "V49 changed or reordered an original V44/V45/V48 relation prefix")
    return transform(retained, {**relation,
        "edits": relation["edits"][:extension["base_edit_count"]],
        "current_identity": expected["base_current_identity"]})

def tracked(root, expected_head, name):
    raw, mode = regular(root, name)
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    record = subprocess.check_output(["/usr/bin/git", "--no-replace-objects", "ls-tree",
        "-z", expected_head, "--", name], cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)
    rows = [row for row in record.split(b"\0") if row]
    require(len(rows) == 1, "Current native profile source is absent from actual Git")
    header, actual_name = rows[0].split(b"\t", 1)
    git_mode, kind, oid = header.decode("ascii").split()
    observed = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                            usedforsecurity=False).hexdigest()
    require(actual_name.decode("utf-8") == name and kind == "blob"
            and git_mode in ("100644", "100755") and observed == oid
            and bool(mode & 0o111) == (git_mode == "100755"),
            "Current native profile bytes or mode differ from the actual triggering source")
    return raw


def admit_pair(prepared):
    require(type(prepared) is dict and prepared.get("schema") == INPUT_SCHEMA
            and type(prepared.get("workspace_members")) is int
            and prepared["workspace_members"] == 29
            and type(prepared.get("producer_graph")) is dict,
            "Current native profiles require genuine exact inputs.v9")
    graph = prepared["producer_graph"]
    require(graph.get("schema") == GRAPH_SCHEMA
            and type(graph.get("workspace_members")) is int and graph["workspace_members"] == 29
            and type(graph.get("registry_packages")) is int and graph["registry_packages"] == 162,
            "Current native profiles require the actual V49 graph authority")
    return prepared


def load_inputs(profile, receipt, root, expected_head):
    root = Path(root).resolve(strict=True)
    require(root == ROOT and Path(__file__).absolute() == root / HELPER
            and type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head),
            "Current profile admission belongs to another source")
    source_relation(profile, root)
    captured = {name: tracked(root, expected_head, name) for name in source_files(profile, root)}
    compat_name = "scripts/ci/hia_current_graph_compat_v49.py"
    compat = types.ModuleType("trnm_actual_v49_native_profile_compat")
    compat.__file__ = str(root / compat_name)
    exec(compile(captured[compat_name], compat.__file__, "exec", dont_inherit=True), compat.__dict__)
    reader = compat.load_reader(root, expected_head)
    prepared, env = reader.load_inputs(receipt, root, expected_head)
    admit_pair(prepared)
    compat.input_profile(prepared)
    require(not any(value for name, value in env.items()
                    if re.match(r"TRNM_V[0-9]+_GRAPH_TEST_", name)),
            "A current native profile cannot consume a synthetic graph control")
    require(captured == {name: tracked(root, expected_head, name) for name in captured},
            "Current native profile admission source changed while loading actual inputs")
    return prepared, env
