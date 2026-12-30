"""Controls for shard coverage and same-run component result admission."""
from __future__ import annotations

import copy
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock
import zipfile

from hia.tools import component_partition as part
from hia.tools import qualify_components_ci as ci
from hia.tests import test_sha256_word_evidence as word_fixture

IDS = ["hia.tests.test_example.Example.test_one",
       "hia.tests.test_example.Example.test_two",
       "hia.tests.test_state_root_adversarial.Example.test_maximum",
       "hia.tests.test_transfer.Example.test_signature",
       "hia.tests.test_research_canonical.Example.test_original",
       "hia.tests.test_research_command.Example.test_signature",
       "hia.tests.test_ml_dsa.Example.test_signature",
       "hia.tests.test_oracle.Example.test_original"]
BENCH_IDS = [
    "hia.tests.test_bench_main.NativeBenchMain.test_ordinary_classic_footprint_desc_exact_bounded_process",
    "hia.tests.test_bench_main.NativeBenchMain.test_ordinary_classic_footprint_desc_default_direct_process",
]
SPLIT_IDS = IDS + BENCH_IDS
GENERAL_IDS = SPLIT_IDS + [
    "hia.tests.test_control_guard.Example.test_a",
    "hia.tests.test_sha256_words.Example.test_c",
]
SETTLEMENT_IDS = GENERAL_IDS + [
    "hia.tests.test_settlement_held_variable_stream_replay.Example.test_actual_original",
    "hia.tests.test_settlement_held_variable_stream_replay.Example.test_companion",
    "hia.tests.test_settlement_read_only_uri.Example.test_original_uri",
]
STATE_IMPORT_IDS = SETTLEMENT_IDS + [
    "hia.tests.test_state_import_checkpoint_context.Example.test_original_context",
    "hia.tests.test_state_import_sqlite_update_write.Example.test_original_update",
]
DA_IDS = STATE_IMPORT_IDS + [
    "hia.tests.test_da_attestation_verify.Example.test_real_strict",
    "hia.tests.test_da_availability_certificate_verify.Example.test_whole_standard",
]
WORKER_IDS = DA_IDS + [
    "hia.tests.test_worker_audit_jsonl_row.Example.test_native_rows",
    "hia.tests.test_worker_audit_select.Example.test_actual_rust_selection",
]
HEAVY_COMPONENT_IDS = WORKER_IDS + [
    "hia.tests.test_cell_release_manifest.Example.test_native_model",
    "hia.tests.test_da_cell_cache_payload_cursor.Example.test_original_cursor",
    "hia.tests.test_da_cell_tensor_header_json.Example.test_original_tensor",
]
TENSOR_READBACK_IDS = HEAVY_COMPONENT_IDS + [
    f"hia.tests.{module}.Example.test_{method}"
    for module in sorted(part.DA_TENSOR_READBACK_MODULES)
    for method in ("frozen_original", "physical_bounds")
]
REPEAT_TIMEOUT_IDS = TENSOR_READBACK_IDS + [
    "hia.tests.test_da_cell_version_catalog_anchor_value.Example.test_retained",
    "hia.tests.test_checkpoint_tile_activation_full.Example.test_original",
    "hia.tests.test_node_history_page_fold.Example.test_original",
    "hia.tests.test_cell_model_artifact.Example.test_original",
    "hia.tests.test_da_cell_cache_payload_windowed.Example.test_original",
    "hia.tests.test_da_cell_complete_version_content.Example.test_original",
]
RELEASE_SQLITE_IDS = REPEAT_TIMEOUT_IDS + [
    "hia.tests.test_release_scope.Example.test_native_release",
    "hia.tests.test_sqlite_boundary.Example.test_native_sqlite",
    "hia.tests.test_release_file_descriptor.Example.test_stays_on_general_b",
    "hia.tests.test_task_archive.Example.test_stays_on_general_c",
]
MARGIN_IDS = RELEASE_SQLITE_IDS + [
    "hia.tests.test_settlement_held_first_replay.Example.test_frozen",
]
DA_CELL_CONTENT_IDS = MARGIN_IDS + [
    "hia.tests.test_da_cell_content_claim_verify.Example.test_original",
    "hia.tests.test_da_cell_content_future.Example.test_stays_on_da_cell",
]
SQLITE_HELD_ID = 'hia.tests.test_sqlite_node_lock_handoff.SqliteNodeLockHandoff.test_original_open_description_holds_native_acquired_lock'
SQLITE_HELD_IDS = DA_CELL_CONTENT_IDS + [SQLITE_HELD_ID]
DERIVE_OWNER_ID = ("hia.tests.test_state_import_derive_owner.StateImportDeriveOwner."
                   "test_complete_original_derive_million_custody_and_kernel_failure")
RUNTIME_MARGIN_IDS = SQLITE_HELD_IDS + [
    "hia.tests.test_checkpoint_tile_context_binding.Example.test_original",
    "hia.tests.test_model_tasks_root.Example.test_original",
    "hia.tests.test_node_history_persistent_full_owner.Example.test_original",
    DERIVE_OWNER_ID,
]
FINALITY_MARGIN_IDS = RUNTIME_MARGIN_IDS + [
    "hia.tests.test_release_finality_certificate.Example.test_whole_original",
    "hia.tests.test_release_finality_files.Example.test_whole_original",
    "hia.tests.test_release_finality_public_raw_order.Example.test_whole_original",
]
COLD_NODE_IDS = FINALITY_MARGIN_IDS + [
    "hia.tests.test_sqlite_node_lock_acquire.SqliteNodeLockAcquire."
    "test_native_nonblocking_lock_and_same_original_node",
    "hia.tests.test_sqlite_node_metadata.SqliteNodeMetadata.test_fixed_metadata_live_and_cold_original_node",
]
PQ_ROOT_IDS = COLD_NODE_IDS + [
    f"hia.tests.{module}.Example.test_{method}"
    for modules in part.PQ_ROOT_MODULES.values() for module in sorted(modules)
    for method in ("complete_original", "retained_readback")
]
PQ_ROTATION_IDS = PQ_ROOT_IDS + [
    "hia.tests.test_pq_release_rotation.Example.test_" + name
    for name in ("complete_original", "full_state_atomicity", "strict_readback", "changed_sources")
]
SNAPSHOT_IDS = PQ_ROTATION_IDS + [
    "hia.tests.test_state_import_snapshot_owner.Example.test_" + name
    for name in ("complete_original", "required_control_denial")
] + [
    "hia.tests." + module + ".Example.test_complete_checked_dependency"
    for module in ("test_state_import_sqlite_checked_digest", "test_state_import_sqlite_commit_ack")
]
PLAN_FIXTURES = {part.LEGACY_PLAN: IDS, part.SPLIT_PLAN: SPLIT_IDS,
                 part.GENERAL_PLAN: GENERAL_IDS, part.SETTLEMENT_PLAN: SETTLEMENT_IDS,
                 part.STATE_IMPORT_PLAN: STATE_IMPORT_IDS, part.DA_PLAN: DA_IDS,
                 part.WORKER_PLAN: WORKER_IDS, part.HEAVY_COMPONENT_PLAN: HEAVY_COMPONENT_IDS,
                 part.TENSOR_READBACK_PLAN: TENSOR_READBACK_IDS,
                 part.REPEAT_TIMEOUT_PLAN: REPEAT_TIMEOUT_IDS,
                 part.RELEASE_SQLITE_PLAN: RELEASE_SQLITE_IDS,
                 part.MARGIN_PLAN: MARGIN_IDS,
                 part.LATE_SETTLEMENT_PLAN: MARGIN_IDS,
                 part.DA_CELL_CONTENT_PLAN: DA_CELL_CONTENT_IDS,
                 part.SQLITE_HELD_NODE_PLAN: SQLITE_HELD_IDS,
                 part.RUNTIME_MARGIN_PLAN: RUNTIME_MARGIN_IDS,
                 part.FINALITY_MARGIN_PLAN: FINALITY_MARGIN_IDS,
                 part.SQLITE_COLD_NODE_PLAN: COLD_NODE_IDS,
                 part.PQ_ROOT_PLAN: PQ_ROOT_IDS, part.PQ_ROTATION_PLAN: PQ_ROTATION_IDS,
                 part.SNAPSHOT_PLAN: SNAPSHOT_IDS}
LINEAGE = {"git_head": "a" * 40, "run_id": "42", "attempt": 1}
SOURCES = {"hia/src/fixture.hepta": "d" * 64, "hia/components.json": "f" * 64}
SOURCES.update(word_fixture.fixture()[2])
COMPILER = word_fixture.COMPILER


def fixture_case(identifier):
    class Fixture(unittest.TestCase):
        def id(self):
            return identifier

        def runTest(self):
            self.assertEqual(2 + 2, 4)
    return Fixture()


def complete_report(group, plan=part.LEGACY_PLAN):
    selection = part.descriptor(PLAN_FIXTURES[plan], group, plan)
    selected = selection["selected_tests"]
    oracle_records = {key: {"executable_sha256": "e" * 64}
                      for key in ci.qualify.rust_oracle_names(group)}
    return {"schema": ci.qualify.ORACLE_FENCE_SCHEMA, "status": "PASS",
            "lineage": copy.deepcopy(LINEAGE), "source_commit_observed": LINEAGE["git_head"],
            "working_tree_dirty": False, "source_unchanged_during_tests": True,
            "independent_rust_oracles_required": True,
            "source_inputs": SOURCES, "source_set_sha256": part.object_hash(SOURCES),
            "tests": {"run": len(selected), "failures": [], "errors": [], "skipped": []},
            "test_partition": {**selection, "started_tests": selected,
                               "finished_tests": selected, "all_selected_completed": True},
            "selfhost_compiler_matches_cold_qualified_image": True,
            "retained_compiler_binding_sha256": COMPILER["binding_sha256"],
            "builds": [{"source": "hia/src/fixture.hepta",
                        "chain_migration": {"backend": "selfhost", "source_sha256": "d" * 64,
                                            "inputs": [{"path": "src/fixture.hepta", "sha256": "d" * 64},
                                                       {"path": "components.json", "sha256": "f" * 64}]},
                        "compiler_sha256": COMPILER["compiler_sha256"]}]
                       + (word_fixture.fixture()[1]["builds"] if group in part.SHA_WORD_GROUPS else []),
            "rust_oracles": oracle_records, "rust_oracles_before": copy.deepcopy(oracle_records),
            "rust_oracles_unchanged": True, "rust_oracle_measurement_failure": None,
            "pinned_rust_oracles": {ci.qualify.ML_DSA_ORACLE: "e" * 64} if group == "ml-dsa" else {},
            "pinned_rust_oracles_unchanged": True,
            "whole_chain_native": False, "old_stack_can_be_removed": False,
            "production_activation": False}


def log_for(value):
    count = value["tests"]["run"]
    summary = {"status": "PASS", "tests": count, "skipped": 0,
               "source_set_sha256": value["source_set_sha256"],
               "shared_runner_calls": 7, "wall_seconds": 0.01,
               "shard": value["test_partition"]["group"]}
    return ("Ran " + str(count) + " tests in 0.01s\n\nOK\n"
            + json.dumps(summary, sort_keys=True) + "\n").encode()


class ComponentPartitions(unittest.TestCase):
    def test_diagnostics_flush_before_later_tests_without_marking_a_pass(self):
        snapshots = []

        class Captured(io.StringIO):
            def flush(self):
                snapshots.append(self.getvalue())
                super().flush()

        class Cases(unittest.TestCase):
            def test_1_assertion(self):
                self.fail("first assertion details")

            def test_2_error(self):
                raise RuntimeError("ordinary exception details")

            def test_3_subtests(self):
                with self.subTest(case="assertion"):
                    self.fail("subtest assertion details")
                with self.subTest(case="error"):
                    raise ValueError("subtest exception details")
                with self.subTest(case="success"):
                    pass

            def test_4_verify_stream_is_already_flushed(self):
                log = snapshots[-1]
                markers = (
                    ("failure", "test_1_assertion", "first assertion details"),
                    ("error", "test_2_error", "ordinary exception details"),
                    ("failure", "test_3_subtests (case='assertion')", "subtest assertion details"),
                    ("error", "test_3_subtests (case='error')", "subtest exception details"),
                )
                for kind, identifier, detail in markers:
                    self.assertRegex(log, rf"Immediate component {kind}: .*{re.escape(identifier)}")
                    self.assertIn(detail, log)
                self.assertEqual(log.count("Immediate component "), 4)
                self.assertNotIn("Ran 4 tests", log)

        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
        ids = sorted(case.id() for case in suite)
        stream = Captured()
        result = unittest.TextTestRunner(stream=stream, verbosity=2,
                                        resultclass=part.ObservedResult).run(suite)
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(len(result.failures), 2)
        self.assertEqual(len(result.errors), 2)
        self.assertTrue(part.record_completion({"selected_tests": ids}, result)["all_selected_completed"])
        self.assertIn("FAILED (failures=2, errors=2)", stream.getvalue())

    def test_finite_worker_cache_and_executor_oracles_bind_exact_original_sources(self):
        sources = ci.qualify.sources()
        for name in (
            "config/hia-migration-v1.json",
            "hia/platform/state_import_delta/includes.json",
            "hia/platform/state_import_derive/includes.json",
            "hia/platform/state_import_derive/artifact_reader.py",
            "hia/tests/test_state_import_derive_owner.py",
            "hia/platform/root_v3/includes.json",
            "hia/platform/root_v3/adapter_linux_x64.S",
            "rust-toolchain.toml",
            "scripts/ci/bind_native_component_source.sh",
            "scripts/ci/build_original_rust_core_policies.sh",
            "scripts/ci/build_original_rust_state_policies.sh",
            "scripts/ci/prepare_original_m06_m09_components.sh",
            "scripts/ci/bind_typed_store_lineage.sh",
            "scripts/ci/archive_typed_store_observations.sh",
            "trillionnium/crates/trnm-worker-agent/src/audit_render.rs",
            "trillionnium/crates/trnm-worker-agent/src/audit.rs",
            "trillionnium/crates/trnm-worker-agent/src/main.rs",
            "trillionnium/crates/trnm-data-availability/src/cell/cache_budget.rs",
            "trillionnium/crates/trnm-data-availability/src/cell.rs",
            "trillionnium/crates/trnm-executor/src/env_config.rs",
            "trillionnium/crates/trnm-executor/src/lib.rs",
            "trillionnium/crates/trnm-verification-profiles/Cargo.toml",
            "trillionnium/crates/trnm-verification-profiles/src/exact_integer_linear_v1.rs",
            "trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs",
            "trillionnium/crates/trnm-types/src/relay.rs",
            "hia/src/verification/INTEGER_LINEAR_VERIFY.md",
            "hia/src/state/INTEGER_EVOLUTION_DERIVE.md",
            "hia/src/types/RELAY_AUTH_VALUES.md",
            "hia/src/state/INTEGER_EVOLUTION_BINDING.md",
            "hia/src/types/RELAY_AUTH_PREFLIGHT.md",
            "hia/src/state/INTEGER_FACTOR_BINDING.md",
            "hia/src/types/RELAY_AUTH_HISTORY.md",
            "hia/platform/pq_content_checked/build.py",
            "hia/platform/pq_content_checked/README.md",
            "hia/platform/relay_auth_capacity/fixture.hepta",
            "hia/platform/relay_auth_capacity/README.md",
            "hia/platform/integer_linear_checked/build.py",
            "hia/platform/integer_linear_checked/compare.hepta",
            "hia/platform/integer_linear_checked/emitter.hepta",
            "hia/platform/integer_linear_checked/README.md",
        ):
            with self.subTest(name=name):
                expected = hashlib.sha256((ci.qualify.ROOT / name).read_bytes()).hexdigest()
                self.assertEqual(sources.get(name), expected)

    def test_all_native_owner_headers_are_bound_by_component_reports(self):
        sources = ci.qualify.sources()
        headers = sorted(path for lane in ("platform", "storage")
                         for path in (ci.qualify.ROOT / "hia" / lane).rglob("*.h"))
        self.assertTrue(headers)
        for path in headers:
            name = path.relative_to(ci.qualify.ROOT).as_posix()
            with self.subTest(name=name):
                self.assertEqual(sources.get(name), hashlib.sha256(path.read_bytes()).hexdigest())

    def test_cell_native_original_files_bound_by_component_reports(self):
        # The private training reference and the public Model oracle depend
        # on this owner. Bind source bytes, not just the caller and lockfile.
        prefix = "trillionnium/crates/trnm-pon-node/src/"
        sources = ci.qualify.sources()
        for relative in (
            "cell_native_v1.rs",
            "cell_native_v1/execution.rs",
            "cell_native_v1/source.rs",
            "cell_native_v1/work.rs",
        ):
            with self.subTest(relative=relative):
                name = prefix + relative
                expected = hashlib.sha256((ci.qualify.ROOT / name).read_bytes()).hexdigest()
                self.assertEqual(sources.get(name), expected)

    def test_all_partitions_execute_every_fixture_exactly_once(self):
        observed = []
        for group in part.GROUPS:
            suite = unittest.TestSuite([unittest.TestSuite(
                fixture_case(identifier) for identifier in IDS)])
            selected, inventory = part.select_suite(suite, group)
            result = unittest.TextTestRunner(stream=io.StringIO(),
                                             resultclass=part.ObservedResult).run(selected)
            value = part.record_completion(inventory, result)
            observed.extend(part.validate_completion(value, IDS, group, result.testsRun))
        self.assertEqual(sorted(observed), sorted(IDS))
        self.assertEqual(len(observed), len(set(observed)))
        self.assertEqual(part.descriptor(IDS, "all")["selected_tests"], sorted(IDS))

    def test_live_bench_executes_each_id_exactly_once_without_source_fallback(self):
        observed = []
        for group in part.SPLIT_GROUPS:
            suite = unittest.TestSuite(fixture_case(i) for i in SPLIT_IDS)
            selected, inventory = part.select_suite(suite, group, part.SPLIT_PLAN)
            result = unittest.TextTestRunner(stream=io.StringIO(),
                                             resultclass=part.ObservedResult).run(selected)
            completion = part.record_completion(inventory, result)
            observed.extend(part.validate_completion(
                completion, SPLIT_IDS, group, result.testsRun, part.SPLIT_PLAN))
            self.assertEqual(inventory["schema"], part.SPLIT_SCHEMA)
        self.assertEqual(sorted(observed), sorted(SPLIT_IDS))
        self.assertEqual(len(observed), len(set(observed)))
        self.assertEqual(part.descriptor(SPLIT_IDS, "bench", part.SPLIT_PLAN)["selected_tests"],
                         sorted(BENCH_IDS))
        self.assertEqual(part.descriptor(SPLIT_IDS, "all", part.LEGACY_PLAN)["discovered_sha256"],
                         part.descriptor(SPLIT_IDS, "all", part.SPLIT_PLAN)["discovered_sha256"])
        with self.assertRaisesRegex(ValueError, "differs from tracked source"):
            part.source_bound_plan(Path(__file__).resolve().parents[2], part.LEGACY_PLAN)

    def test_live_discovery_preserves_legacy_inventory_and_all_bench_modules(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        old = {g: part.descriptor(ids, g, part.LEGACY_PLAN)["selected_tests"] for g in part.GROUPS}
        new = {g: part.descriptor(ids, g, part.SPLIT_PLAN)["selected_tests"] for g in part.SPLIT_GROUPS}
        self.assertEqual(sorted(old["general"]), sorted(new["general"] + new["bench"]))
        self.assertEqual(sorted(ids), sorted(i for names in new.values() for i in names))
        self.assertEqual(set(new["bench"]), {i for i in ids if i.split(".")[2].startswith("test_bench_")})
        # This declared standalone CLI has no unittest methods; its complete
        # direct/selfhost command remains owned by the original Bench profile.
        standalone = {"test_bench_profile_epoch_basename_differential"}
        extensions = json.loads((root / "config/hia-migration-additions-v2.json").read_text())
        from importlib import import_module
        for name in standalone:
            module = import_module("hia.tests." + name)
            self.assertEqual(Path(module.__file__).resolve(), root / "hia/tests" / (name + ".py"))
            self.assertTrue(callable(module.main))
            self.assertEqual(unittest.TestLoader().loadTestsFromModule(module).countTestCases(), 0)
            self.assertIn("hia/tests/" + name + ".py", extensions["caller_extensions"]["bench/profile"])
        self.assertEqual({i.split(".")[2] for i in new["bench"]} | standalone,
                         {p.stem for p in (root / "hia/tests").glob("test_bench_*.py")})
        for group in set(part.GROUPS)-{"general"}:
            self.assertEqual(old[group], new[group])
        self.assertTrue(set(BENCH_IDS) <= set(new["bench"]))

    def test_invalid_discovery_never_silently_drops_a_test(self):
        variants = [[], IDS + [IDS[0]], IDS[:-1], [i for i in IDS if "state_root" not in i],
                    [i for i in IDS if "test_transfer" not in i],
                    [i for i in IDS if "test_ml_dsa" not in i],
                    [i for i in IDS if "test_research_" not in i],
                    ["unittest.loader._FailedTest.test_missing"], IDS + ["bad identity"]]
        for identifiers in variants:
            with self.subTest(identifiers=identifiers), self.assertRaises(ValueError):
                part.descriptor(identifiers, "general")
        with self.assertRaises(ValueError):
            part.select_suite(unittest.defaultTestLoader.loadTestsFromName(
                "hia.tests.module_that_does_not_exist"), "general")
        with self.assertRaises(ValueError):
            part.descriptor(IDS, "unregistered-shard")

    def test_oracle_profile_and_preflight_controls_have_one_explicit_partition(self):
        for identifier in ("hia.tests.test_oracle.OracleNativeTests.test_01_original_source_graph_and_retained_roster",
                           "hia.tests.test_oracle_preflight.OraclePreflightTests.test_detached_qualification_reaches_source_admission_without_mutating_git"):
            self.assertEqual(part.group_for(identifier), "oracle")
        self.assertEqual(part.group_for("hia.tests.test_oracle_extra.Example.test_one"), "general")
        self.assertEqual(part.descriptor(IDS, "oracle")["selected_tests"], [IDS[-1]])
        self.assertEqual(set(part.GROUPS), {"general", "crypto-types", "state-root", "oracle", "ml-dsa", "research"})

    def test_complete_research_module_family_has_one_owner(self):
        for module in ("canonical", "external_key", "payload", "command", "future_owner"):
            identifier = "hia.tests.test_research_" + module + ".Example.test_case"
            self.assertEqual(part.group_for(identifier), "research")
        for identifier in ("hia.tests.test_research.Example.test_case",
                           "hia.tests.test_researcher.Example.test_case",
                           "hia.tests.test_example.Research.test_case"):
            self.assertEqual(part.group_for(identifier), "general")
        self.assertEqual(part.descriptor(IDS, "research")["selected_tests"], sorted(IDS[4:6]))
        self.assertEqual(ci.qualify.rust_oracle_names("research"), ci.qualify.RUST_ORACLES)

    def test_actual_discovery_keeps_all_research_methods_and_all_six_groups(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        identifiers = [case.id() for case in part.flatten(suite)]
        research = sorted(identifier for identifier in identifiers
                          if identifier.split(".")[2].startswith("test_research_"))
        modules = {identifier.split(".")[2] for identifier in research}
        self.assertEqual(modules, {path.stem for path in (root / "hia/tests").glob("test_research_*.py")})
        self.assertTrue(research)
        self.assertEqual(part.descriptor(identifiers, "research")["selected_tests"], research)
        observed = []
        for group in part.GROUPS:
            selected = part.descriptor(identifiers, group)["selected_tests"]
            if group != "research":
                self.assertFalse(set(selected).intersection(research))
            observed.extend(selected)
        self.assertEqual(sorted(observed), sorted(identifiers))
        self.assertEqual(len(observed), len(set(observed)))

    def test_general_discovery_keeps_new_finite_differentials(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        identifiers = [case.id() for case in part.flatten(suite)]
        general = set(part.descriptor(identifiers, "general")["selected_tests"])
        for identity in (
            "test_cache_capacity.CacheCapacityTests.test_deterministic_full_width_differential",
            "test_executor_env_toggle.ExecutorEnvToggle.test_exact_active_and_retained_environment_and_all_three_callers",
            "test_executor_config_grouped_u64.ExecutorGroupedU64Tests.test_deterministic_differential_corpus",
            "test_executor_config_grouped_u64.ExecutorGroupedU64SourceTests.test_retains_exact_active_bytes_and_refuses_ambiguous_source",
            "test_market_reputation.MarketReputationTests.test_every_u16_tier_including_out_of_range",
            "test_worker_audit_text.WorkerAuditText.test_exact_compiled_rust_original",
            "test_worker_audit_report.WorkerAuditReport.test_exact_original_full_report",
            "test_worker_audit_active_scope.WorkerAuditActiveScope.test_active_markdown_has_seven_typed_columns_beyond_war1",
            "test_worker_audit_active_composition.WorkerAuditActiveComposition.test_native_pieces_reconstruct_active_reports_including_oversized_cell",
        ):
            self.assertIn("hia.tests." + identity, general)


    def test_contribution_owner_keeps_all_four_fixtures_and_complete_artifacts(self):
        root = Path(__file__).resolve().parents[2]
        plan = part.source_plan(root)
        expected = [
            "hia.tests.test_model_contribution_owner.ModelContributionOwnerTests.test_complete_original_view_and_two_native_backends",
            "hia.tests.test_model_contribution_sha.ModelContributionSha.test_complete_native_sha_observations",
            "hia.tests.test_model_contribution_values.ModelContributionValues.test_complete_native_value_observations",
            "hia.tests.test_model_contribution_literals.ModelContributionLiterals.test_complete_native_literal_observations"
        ]
        actual = []
        for module in sorted(part.MODEL_CONTRIBUTION_MODULES):
            suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests." + module)
            actual.extend(case.id() for case in part.flatten(suite))
        self.assertEqual(sorted(actual), sorted(expected))
        self.assertEqual(len(part.groups_for(plan)), 37)
        for identifier in actual:
            self.assertEqual(part.group_for(identifier, plan), part.MODEL_EVIDENCE_ADMISSION_SHARD)
            self.assertEqual(part.group_for(identifier, part.FINALITY_MARGIN_PLAN), "general-b")
        self.assertEqual(part.group_for(
            "hia.tests.test_model_contribution_owner.Future.test_complete_fixture", plan),
            part.MODEL_EVIDENCE_ADMISSION_SHARD)
        self.assertEqual(part.group_for(
            "hia.tests.test_model_contribution_owner_future.Future.test_unassigned", plan),
            "general-b")
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-model-node-values:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        variables = {
            "TRNM_HIA_MODEL_CONTRIBUTION_ARTIFACT_DIR": "${{ runner.temp }}/hia-model-contribution",
            "TRNM_HIA_MODEL_CONTRIBUTION_SHA_ARTIFACTS": "${{ runner.temp }}/hia-model-contribution-sha",
            "TRNM_HIA_MODEL_CONTRIBUTION_VALUES_ARTIFACTS": "${{ runner.temp }}/hia-model-contribution-values",
            "TRNM_HIA_MODEL_CONTRIBUTION_LITERALS_ARTIFACTS": "${{ runner.temp }}/hia-model-contribution-literals"
        }
        for variable, value in variables.items():
            self.assertEqual(text.count(variable + ": " + value), 1)
            self.assertIn(variable + ": " + value, job)
        upload = re.search(
            r"(?ms)^      - name: Retain complete original and native contribution observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("name: hia-model-contribution-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}", upload)
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-model-contribution/",
            "${{ runner.temp }}/hia-model-contribution-sha/",
            "${{ runner.temp }}/hia-model-contribution-values/",
            "${{ runner.temp }}/hia-model-contribution-literals/",
        ])
        self.assertNotIn("continue-on-error:", job)

    def test_model_evidence_owner_keeps_complete_gate_and_failure_artifacts(self):
        root = Path(__file__).resolve().parents[2]
        plan = part.source_plan(root)
        suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_model_evidence_admission_owner")
        identifiers = [case.id() for case in part.flatten(suite)]
        self.assertEqual(identifiers, [
            "hia.tests.test_model_evidence_admission_owner.ModelEvidenceAdmissionOwnerTests."
            "test_complete_original_state_view_and_two_native_backends"
        ])
        self.assertEqual(len(part.groups_for(plan)), 37)
        for identifier in identifiers:
            self.assertEqual(part.group_for(identifier, plan), part.MODEL_EVIDENCE_ADMISSION_SHARD)
            self.assertEqual(part.group_for(identifier, part.FINALITY_MARGIN_PLAN), "general-b")
        self.assertEqual(part.group_for(
            "hia.tests.test_model_evidence_admission_owner.Future.test_whole_fixture", plan),
            part.MODEL_EVIDENCE_ADMISSION_SHARD)
        self.assertEqual(part.group_for(
            "hia.tests.test_model_evidence_admission_owner_future.Example.test_unassigned", plan),
            "general-b")
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-model-node-values:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        variable = "TRNM_HIA_MODEL_EVIDENCE_ADMISSION_ARTIFACT_DIR: ${{ runner.temp }}/hia-model-evidence-admission/qualification"
        self.assertEqual(text.count(variable), 1)
        self.assertIn(variable, job)
        upload = re.search(
            r"(?ms)^      - name: Retain complete original and native model evidence admission observations\n(.*?)(?=^      - name:|\Z)",
            job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("name: hia-model-evidence-admission-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}", upload)
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-model-evidence-admission/",
            "!${{ runner.temp }}/hia-model-evidence-admission/qualification-cargo-target/**",
        ])
        self.assertNotIn("continue-on-error:", job)

    def test_release_initial_owner_keeps_complete_originals_and_full_artifacts(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-pq-release:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_pq_release_owner")
        actual = []
        def collect(value):
            for item in value:
                if isinstance(item, unittest.TestSuite):
                    collect(item)
                else:
                    actual.append(item.id())
        collect(suite)
        self.assertEqual(len(actual), 4)
        for identifier in actual:
            self.assertEqual(part.group_for(identifier, part.source_plan(root)), "pq-release")
            self.assertEqual(part.group_for(identifier, part.RUNTIME_MARGIN_PLAN), "ml-dsa")
        for variable, value in (
            ("HIA_PQ_RELEASE_OWNER_EVIDENCE", "${{ runner.temp }}/hia-pq-release-owner"),
            ("HIA_PQ_RELEASE_OWNER_FULL_ORIGINAL", "${{ runner.temp }}/hia-pq-original/full-original"),
            ("HIA_PQ_RELEASE_OWNER_ORIGINAL_REPOSITORY", "${{ github.workspace }}/chain"),
            ("HIA_PQ_RELEASE_OWNER_ORIGINAL_TARGET", "${{ runner.temp }}/hia-pq-original/full-original/target"),
            ("HIA_PQ_RELEASE_PROVIDER_ENV", "${{ runner.temp }}/hia-pq-original/provider.env"),
        ):
            binding = variable + ": " + value
            self.assertEqual(job.count(binding), 1)
            if variable == "HIA_PQ_RELEASE_PROVIDER_ENV":
                owner_jobs = ("native-components-pq-release", "native-components-pq-release-rotation")
                self.assertEqual(text.count(binding), len(owner_jobs))
                for name in owner_jobs:
                    body = re.search(r"(?ms)^  " + name + r":\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
                    self.assertEqual(body.count(binding), 1)
            else:
                self.assertEqual(text.count(binding), 1)
        self.assertIn('export HIA_PQ_RELEASE_RUST_BIN="$(dirname "$(rustup which --toolchain 1.95.0 rustc)")"', job)
        upload = re.search(
            r"(?ms)^      - name: Retain complete native release initial owner observations\n(.*?)(?=^      - name:|\Z)",
            job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("name: hia-pq-release-owner-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}", upload)
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-pq-release-owner/",
            "!${{ runner.temp }}/hia-pq-release-owner/full-original/target/**",
        ])
        self.assertNotIn("continue-on-error:", job)

    def test_worker_pipe_owner_keeps_all_methods_and_nested_evidence(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_worker_pipe_drain")
        actual = [case.id() for case in part.flatten(suite)]
        self.assertEqual(len(actual), 4)
        for identifier in actual:
            for plan in (part.source_plan(root), part.RUNTIME_MARGIN_PLAN):
                self.assertEqual(part.group_for(identifier, plan), "general-worker")
        binding = "HIA_WORKER_PIPE_DRAIN_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-pipe-drain"
        self.assertEqual(text.count(binding), 1)
        self.assertIn(binding, job)
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("            ${{ runner.temp }}/hia-observations/\n", upload)
        self.assertNotIn("!${{ runner.temp }}/hia-observations/worker-pipe-drain", upload)
        self.assertNotIn("continue-on-error:", job)

    def test_worker_shared_install_keeps_all_methods_and_all_nested_proof(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        actual = [case.id() for case in part.flatten(unittest.defaultTestLoader.loadTestsFromName(
            "hia.tests.test_worker_subreaper_shared"))]
        self.assertEqual(actual, [
            "hia.tests.test_worker_subreaper_shared.WorkerSharedSubreaperTests.test_actual_contended_once_has_one_initializer_and_independent_results",
            "hia.tests.test_worker_subreaper_shared.WorkerSharedSubreaperTests.test_cached_errno_property_recheck_fork_and_thread_local_failures",
            "hia.tests.test_worker_subreaper_shared.WorkerSharedSubreaperTests.test_full_readback_rejects_resealed_omissions_and_correlated_wrong_results",
            "hia.tests.test_worker_subreaper_shared.WorkerSharedSubreaperTests.test_normal_elf_c11_cxx17_and_actual_owned_release",
            "hia.tests.test_worker_subreaper_shared.WorkerSharedSubreaperTests.test_selected_libc_profile_keeps_both_exact_images_distinct",
        ])
        for identifier in actual:
            self.assertEqual(part.group_for(identifier, part.source_plan(root)), "general-worker")
            self.assertEqual(part.group_for(identifier, part.PQ_ROOT_PLAN), "general-worker")
        binding = "HIA_WORKER_SUBREAPER_SHARED_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-subreaper-shared"
        self.assertEqual(text.count(binding), 1)
        self.assertIn(binding, job)
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("            ${{ runner.temp }}/hia-observations/\n", upload)
        self.assertNotIn("!${{ runner.temp }}/hia-observations/worker-subreaper-shared", upload)
        self.assertNotIn("continue-on-error:", job)

    def test_worker_journal_file_keeps_all_methods_and_complete_nested_evidence(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        actual = [case.id() for case in part.flatten(unittest.defaultTestLoader.loadTestsFromName(
            "hia.tests.test_worker_journal_file"))]
        self.assertEqual(len(actual), 4)
        for identifier in actual:
            for plan in (part.source_plan(root), part.PQ_ROOT_PLAN, part.RUNTIME_MARGIN_PLAN):
                self.assertEqual(part.group_for(identifier, plan), "general-worker")
        binding = "HIA_WORKER_JOURNAL_FILE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-file"
        self.assertEqual(text.count(binding), 1)
        self.assertIn(binding, job)
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("            ${{ runner.temp }}/hia-observations/\n", upload)
        self.assertNotIn("!${{ runner.temp }}/hia-observations/worker-journal-file", upload)
        self.assertNotIn("continue-on-error:", job)

    def test_worker_journal_read_and_stream_keep_ci_ownership_and_evidence(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        for module in ("test_worker_journal_read", "test_worker_journal_stream_validate"):
            name = "hia.tests." + module
            identifiers = [case.id() for case in part.flatten(
                unittest.defaultTestLoader.loadTestsFromName(name))]
            self.assertGreaterEqual(len(identifiers), 4)
            self.assertEqual(len(identifiers), len(set(identifiers)))
            for identifier in identifiers:
                with self.subTest(identifier=identifier):
                    self.assertTrue(identifier.startswith(name + "."))
                    self.assertEqual(part.group_for(identifier, part.source_plan(root)),
                                     "general-worker")
        binding = "HIA_WORKER_JOURNAL_READ_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-read"
        self.assertEqual(text.count(binding), 1)
        self.assertIn(binding, job)
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("            ${{ runner.temp }}/hia-observations/\n", upload)
        self.assertNotIn("!${{ runner.temp }}/hia-observations/worker-journal-read", upload)
        self.assertNotIn("continue-on-error:", job)

    def test_native_owner_linker_and_build_metadata_are_source_bound(self):
        root = ci.qualify.ROOT
        sources = ci.qualify.sources()
        required = (
            "hia/platform/worker_journal_write/owned.map",
            "hia/platform/worker_journal_write/owner_sections.ld",
            "hia/platform/worker_journal_lock/authoring/path_parts_source.json",
            "hia/platform/worker_journal_next_task/owned.map",
            "hia/platform/worker_journal_next_task/owner_sections.ld",
            "hia/platform/worker_journal_next_task/authoring/parser_sources.json",
            "hia/platform/worker_journal_next_task/native_profile.json",
            "hia/platform/worker_journal_ack_decode/owned.map",
            "hia/platform/worker_journal_ingress_decode/owned.map",
            "hia/platform/worker_journal_append/owner_sections.ld",
            "hia/platform/worker_journal_replace/owner_sections.ld",
            "hia/src/worker_agent/journal_ingress_encode.md",
            "hia/src/worker_agent/journal_snapshot_digest.md",
            "hia/src/worker_agent/journal_lines_plan.md",
            "hia/platform/worker_journal_ack_encode/abi.md",
            "hia/platform/worker_journal_ack_encode/qualification/legacy_string.hepta.txt",
            "hia/platform/worker_journal_next_task/qualification/legacy_string.hepta.txt",
            "hia/platform/worker_journal_next_task/qualification/legacy_utf8.hepta.txt",
            "hia/platform/worker_journal_next_task/qualification/string_runs.md",
            "hia/platform/worker_journal_next_task/qualification/utf8_runs.md",
            "hia/platform/worker_journal_log_encode/abi.md",
            "hia/platform/worker_journal_submission_decode/abi.md",
            "hia/src/worker_agent/journal_ingress_pack.md",
            "hia/src/worker_agent/journal_ack_set.md",
            "hia/platform/worker_journal_ack_encode/owned.map",
            "hia/platform/worker_journal_log_encode/owned.map",
            "hia/platform/worker_journal_submission_decode/owned.map",
            "hia/platform/worker_journal_typed_read/owned.map",
            "hia/platform/worker_journal_typed_read/owner_sections.ld",
            "hia/platform/worker_journal_typed_read/abi.json",
            "hia/tools/WORKER_SUITE_PROCESSES.md",
            "hia/platform/worker_journal_next_task/qualification/state_cases.json",
            "hia/platform/pq_auth/owned.map",
            "hia/platform/pq_auth/owned_exports.json",
            "hia/platform/pq_release_transition/source-pins.json",
            "hia/platform/state_import_snapshot/driver/driver_private.map",
            "hia/platform/task_kernel/store_owned.map",
        )
        for name in required:
            with self.subTest(name=name):
                self.assertEqual(sources.get(name),
                                 hashlib.sha256((root / name).read_bytes()).hexdigest())
        for lane in ("platform", "storage"):
            for pattern in ("*.map", "*.ld", "*.inc", "*.json"):
                for path in (root / "hia" / lane).rglob(pattern):
                    name = path.relative_to(root).as_posix()
                    with self.subTest(name=name):
                        self.assertEqual(sources.get(name), hashlib.sha256(path.read_bytes()).hexdigest())

    def test_worker_journal_transactions_keep_ci_ownership_and_evidence(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        cases = (
            ("test_worker_journal_write", 4, "HIA_WORKER_JOURNAL_WRITE_EVIDENCE", "worker-journal-write"),
            ("test_worker_journal_lock", 4, "HIA_WORKER_JOURNAL_LOCK_EVIDENCE", "worker-journal-lock"),
            ("test_worker_journal_next_task", 3, "HIA_WORKER_JOURNAL_NEXT_TASK_EVIDENCE", "worker-journal-next-task"),
            ("test_worker_journal_next_task_consumers", 1, "HIA_WORKER_JOURNAL_NEXT_TASK_CONSUMERS_EVIDENCE", "worker-journal-next-task-consumers"),
            ("test_worker_journal_value_validate", 6, "TRNM_JOURNAL_VALUE_EVIDENCE", "worker-journal-value"),
            ("test_worker_journal_ack_decode", 4, "HIA_WORKER_JOURNAL_ACK_DECODE_EVIDENCE", "worker-journal-ack-decode"),
            ("test_worker_journal_ingress_decode", 4, "HIA_WORKER_JOURNAL_INGRESS_DECODE_EVIDENCE", "worker-journal-ingress-decode"),
            ("test_worker_journal_append", 5, "TRNM_JOURNAL_APPEND_EVIDENCE", "worker-journal-append"),
            ("test_worker_journal_ingress_encode", 5, "TRNM_JOURNAL_INGRESS_ENCODE_EVIDENCE", "worker-journal-ingress-encode"),
            ("test_worker_journal_snapshot_digest", 3, "HIA_WORKER_SNAPSHOT_DIGEST_EVIDENCE", "worker-snapshot-digest"),
            ("test_worker_journal_replace", 5, "HIA_WORKER_JOURNAL_REPLACE_EVIDENCE", "worker-journal-replace"),
            ("test_worker_journal_lines_plan", 4, "HIA_WORKER_JOURNAL_LINES_PLAN_EVIDENCE", "worker-journal-lines-plan"),
            ("test_worker_journal_ack_encode", 5, "HIA_WORKER_JOURNAL_ACK_ENCODE_EVIDENCE", "worker-journal-ack-encode"),
            ("test_worker_journal_ack_append", 7, "HIA_WORKER_JOURNAL_ACK_APPEND_EVIDENCE", "worker-journal-ack-append"),
            ("test_worker_private_automatic_submission", 8, "TRNM_PRIVATE_AUTOMATIC_SUBMISSION_EVIDENCE", "worker-private-automatic-submission"),
            ("test_worker_private_manual_submission", 8, "TRNM_PRIVATE_MANUAL_SUBMISSION_EVIDENCE", "worker-private-manual-submission"),
            ("test_worker_task_lock", 6, "HIA_WORKER_TASK_LOCK_EVIDENCE", "worker-task-lock"),
            ("test_worker_journal_log_encode", 6, "HIA_WORKER_JOURNAL_LOG_ENCODE_EVIDENCE", "worker-journal-log-encode"),
            ("test_worker_journal_string_runs", 4, "TRNM_JOURNAL_STRING_RUNS_EVIDENCE", "worker-journal-string-runs"),
            ("test_worker_journal_string_decode_runs", 4, "TRNM_JOURNAL_STRING_DECODE_RUNS_EVIDENCE", "worker-journal-string-decode-runs"),
            ("test_worker_journal_utf8_runs", 4, "TRNM_JOURNAL_UTF8_RUNS_EVIDENCE", "worker-journal-utf8-runs"),
            ("test_worker_journal_submission_decode", 6, "HIA_WORKER_JOURNAL_SUBMISSION_DECODE_EVIDENCE", "worker-journal-submission-decode"),
            ("test_worker_journal_typed_read", 6, "TRNM_JOURNAL_TYPED_READ_EVIDENCE", "worker-journal-typed-read"),
            ("test_worker_journal_ingress_pack", 4, "HIA_WORKER_JOURNAL_INGRESS_PACK_EVIDENCE", "worker-journal-ingress-pack"),
            ("test_worker_journal_ack_set", 4, "HIA_WORKER_JOURNAL_ACK_SET_EVIDENCE", "worker-journal-ack-set"),
            ("test_worker_private_automatic_diagnostics_v2", 1, "HIA_WORKER_AUTOMATIC_DIAGNOSTIC_V2_EVIDENCE", "worker-automatic-diagnostic-v2"),
            ("test_worker_private_automatic_owner_v2", 6, "HIA_WORKER_AUTOMATIC_OWNER_V2_EVIDENCE", "worker-private-automatic-owner-v2"),
            ("test_worker_private_automatic_owner_static_v2", 2, "HIA_WORKER_AUTOMATIC_OWNER_STATIC_V2_EVIDENCE", "worker-private-automatic-owner-static-v2"),
            ("test_worker_private_owner_bridge", 1, "HIA_PRIVATE_OWNER_BRIDGE_EVIDENCE", "private-owner-bridge"),
            ("test_worker_private_consumer_source_v2", 24, "HIA_PRIVATE_SOURCE_V2_EVIDENCE", "private-source-v2"),
            ("test_worker_private_consumer_source_v2_qualification", 1, "HIA_PRIVATE_SOURCE_V2_EVIDENCE", "private-source-v2"),
            ("test_worker_private_main_split_v2", 10, "HIA_PRIVATE_MAIN_SPLIT_V2_EVIDENCE", "private-main-split-v2"),
            ("test_worker_private_main_split_v2_qualification", 1, "HIA_PRIVATE_MAIN_SPLIT_V2_EVIDENCE", "private-main-split-v2"),
            ("test_worker_private_owner_error_bridge", 1, "HIA_WORKER_PRIVATE_OWNER_ERROR_BRIDGE_EVIDENCE", "private-owner-error-bridge"),
            ("test_worker_private_owner_io_error_bridge", 1, "HIA_WORKER_PRIVATE_OWNER_IO_ERROR_BRIDGE_EVIDENCE", "private-owner-io-error-bridge"),
            ("test_worker_private_owner_domain_error_bridge", 1, "HIA_WORKER_PRIVATE_OWNER_DOMAIN_ERROR_BRIDGE_EVIDENCE", "private-owner-domain-error-bridge"),
            ("test_worker_private_resource_custody_v3", 1, "HIA_WORKER_PRIVATE_RESOURCE_CUSTODY_V3_EVIDENCE", "private-resource-custody-v3"),
            ("test_worker_private_automatic_continuation_v3", 1, "HIA_WORKER_PRIVATE_AUTOMATIC_CONTINUATION_V3_EVIDENCE", "private-automatic-continuation-v3"),
            ("test_worker_private_pending_error_bridge", 1, "HIA_WORKER_PRIVATE_PENDING_ERROR_BRIDGE_EVIDENCE", "private-pending-error-bridge"),
            ("test_worker_private_manual_continuation_v4", 1, "HIA_WORKER_PRIVATE_MANUAL_CONTINUATION_V4_EVIDENCE", "private-manual-continuation-v4"),
            ("test_worker_private_manual_pending_error_bridge", 1, "HIA_WORKER_MANUAL_PENDING_ERROR_BRIDGE_EVIDENCE", "private-manual-pending-error-bridge"),
            ("test_worker_private_automatic_continuation_v5", 1, "HIA_WORKER_PRIVATE_AUTOMATIC_CONTINUATION_V5_EVIDENCE", "private-automatic-continuation-v5"),
            ("test_worker_private_automatic_poison_error_bridge", 1, "HIA_AUTOMATIC_V5_POISON_ERROR_EVIDENCE", "automatic-v5-poison-error"),
            ("test_worker_private_submission_facade_v6", 1, "HIA_WORKER_PRIVATE_SUBMISSION_FACADE_V6_EVIDENCE", "private-submission-facade-v6"),
            ("test_worker_ingress_flush_update", 2, "TRNM_INGRESS_FLUSH_UPDATE_EVIDENCE", "worker-ingress-flush-update"),
            ("test_worker_suite", 5, "HIA_WORKER_SUITE_EVIDENCE", "worker-suite-processes"),
        )
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("            ${{ runner.temp }}/hia-observations/\n", upload)
        self.assertNotIn("continue-on-error:", job)
        for module, count, variable, directory in cases:
            name = "hia.tests." + module
            identifiers = [case.id() for case in part.flatten(
                unittest.defaultTestLoader.loadTestsFromName(name))]
            self.assertEqual(len(identifiers), count)
            self.assertEqual(len(identifiers), len(set(identifiers)))
            for identifier in identifiers:
                with self.subTest(identifier=identifier):
                    self.assertTrue(identifier.startswith(name + "."))
                    self.assertEqual(part.group_for(identifier, part.source_plan(root)), "general-worker")
            binding = variable + ": ${{ runner.temp }}/hia-observations/" + directory
            self.assertEqual(text.count(binding), 1)
            self.assertIn(binding, job)
            self.assertNotIn("!${{ runner.temp }}/hia-observations/" + directory, upload)


    def test_release_transition_keeps_complete_originals_and_nested_artifacts(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-pq-release:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_pq_release_transition")
        actual = [case.id() for case in part.flatten(suite)]
        self.assertEqual(len(actual), 4)
        for identifier in actual:
            self.assertEqual(part.group_for(identifier, part.source_plan(root)), "pq-release")
            self.assertEqual(part.group_for(identifier, part.RUNTIME_MARGIN_PLAN), "ml-dsa")
        for variable, value in (
            ("HIA_PQ_RELEASE_TRANSITION_EVIDENCE", "${{ runner.temp }}/hia-pq-release-owner/transition"),
            ("HIA_PQ_RELEASE_TRANSITION_FULL_ORIGINAL", "${{ runner.temp }}/hia-pq-original/full-original"),
            ("HIA_PQ_RELEASE_TRANSITION_ORIGINAL_REPOSITORY", "${{ github.workspace }}/chain"),
            ("HIA_PQ_RELEASE_TRANSITION_ORIGINAL_TARGET", "${{ runner.temp }}/hia-pq-original/full-original/target"),
        ):
            self.assertEqual(text.count(variable + ": " + value), 1)
            self.assertIn(variable + ": " + value, job)
        upload = re.search(
            r"(?ms)^      - name: Retain complete native release initial owner observations\n(.*?)(?=^      - name:|\Z)", job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("            ${{ runner.temp }}/hia-pq-release-owner/\n", upload)
        self.assertNotIn("!${{ runner.temp }}/hia-pq-release-owner/transition", upload)
        self.assertNotIn("continue-on-error:", job)

    def test_tuf_public_owner_keeps_complete_originals_and_full_artifacts(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-pq-tuf:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_pq_tuf_owner")
        actual = []
        def collect(value):
            for item in value:
                if isinstance(item, unittest.TestSuite):
                    collect(item)
                else:
                    actual.append(item.id())
        collect(suite)
        self.assertEqual(len(actual), 4)
        for identifier in actual:
            self.assertEqual(part.group_for(identifier, part.source_plan(root)), "pq-tuf")
            self.assertEqual(part.group_for(identifier, part.RUNTIME_MARGIN_PLAN), "ml-dsa")
        for variable, value in (
            ("HIA_PQ_TUF_OWNER_EVIDENCE", "${{ runner.temp }}/hia-pq-tuf-owner"),
            ("HIA_PQ_TUF_OWNER_ORIGINAL_BASE", "${{ runner.temp }}/hia-pq-tuf/original-tuf"),
            ("HIA_PQ_TUF_OWNER_FULL_ORIGINAL", "${{ runner.temp }}/hia-pq-original/full-original"),
        ):
            self.assertEqual(text.count(variable + ": " + value), 1)
            self.assertIn(variable + ": " + value, job)
        self.assertIn('export HIA_PQ_TUF_RUST_BIN="$(dirname "$(rustup which --toolchain 1.95.0 rustc)")"', job)
        upload = re.search(
            r"(?ms)^      - name: Retain complete native TUF public owner observations\n(.*?)(?=^      - name:|\Z)",
            job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("name: hia-pq-tuf-owner-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}", upload)
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-pq-tuf-owner/",
            "!${{ runner.temp }}/hia-pq-tuf-owner/full-original/target/**",
            "!${{ runner.temp }}/hia-pq-tuf-owner/original-tuf/target/**",
        ])
        self.assertNotIn("continue-on-error:", job)

    def test_tuf_message_gate_keeps_original_prerequisite_and_exact_artifacts(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text()
        job = re.search(r"(?ms)^  native-components-pq-tuf:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", text)[0]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
        suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_pq_tuf")
        actual = []
        def collect(value):
            for item in value:
                if isinstance(item, unittest.TestSuite):
                    collect(item)
                else:
                    actual.append(item.id())
        collect(suite)
        self.assertEqual(len(actual), 5)
        for identifier in actual:
            self.assertEqual(part.group_for(identifier, part.source_plan(root)), "pq-tuf")
        for variable, value in (
            ("HIA_PQ_TUF_EVIDENCE", "${{ runner.temp }}/hia-pq-tuf"),
            ("HIA_PQ_TUF_PROVIDER_ENV", "${{ runner.temp }}/hia-pq-original/provider.env"),
            ("HIA_PQ_TUF_ORIGINAL_PREPARED", "${{ runner.temp }}/hia-pq-original/full-original"),
        ):
            self.assertEqual(text.count(variable + ": " + value), 1)
            self.assertIn(variable + ": " + value, job)
        self.assertIn('export HIA_PQ_TUF_RUST_BIN="$(dirname "$(rustup which --toolchain 1.95.0 rustc)")"', job)
        upload = re.search(
            r"(?ms)^      - name: Retain complete original and native TUF message observations\n(.*?)(?=^      - name:|\Z)",
            job)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("if-no-files-found: error", upload)
        self.assertIn("name: hia-pq-tuf-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}", upload)
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-pq-tuf/",
            "!${{ runner.temp }}/hia-pq-tuf/full-original/target/**",
            "!${{ runner.temp }}/hia-pq-tuf/original-tuf/target/**",
        ])
        self.assertNotIn("continue-on-error:", job)

    def test_workflow_wires_every_exact_job_with_unchanged_deadlines(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / ".github/workflows/hia-native-migration.yml").read_text().split("jobs:\n", 1)[1]
        headers = list(re.finditer(r"(?m)^  ([a-z][a-z0-9-]*):\n", text))
        jobs = {match[1]: text[match.start():headers[index + 1].start() if index + 1 < len(headers) else len(text)]
                for index, match in enumerate(headers)}
        expected = {group: "native-components" + ("-" + group if group != "general-a" else "")
                    for group in part.SNAPSHOT_GROUPS}
        for group, name in expected.items():
            job = jobs[name]
            self.assertEqual(re.findall(r"(?m)^    timeout-minutes: ([0-9]+)$", job), ["20"])
            self.assertEqual(job.count("qualify.py --require-rust-oracle --shard " + group + " --output"), 1)
            self.assertNotIn("continue-on-error:", job)
        research = jobs["native-components-research"]
        self.assertIn("cargo fetch --locked --manifest-path trillionnium/Cargo.toml", research)
        self.assertIn("$RUNNER_TEMP/hia-research-dependencies/cargo-fetch.stderr.raw", research)
        self.assertIn("name: Verify candidate sources remained unchanged\n        if: always()", research)
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", research)[1]
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-observations/", "${{ runner.temp }}/hia-bootstrap/bootstrap.json",
            "${{ runner.temp }}/original-rust-build.jsonl"])
        self.assertIn("if: always()", upload)
        general = jobs["native-components"]
        general_b = jobs["native-components-general-b"]
        da = jobs["native-components-general-da"]
        general_c = jobs["native-components-general-c"]
        release_sqlite = jobs[expected[part.RELEASE_SQLITE_SHARD]]
        settlement = jobs["native-components-general-settlement"]
        state_import = jobs["native-components-general-state-import"]
        worker = jobs["native-components-general-worker"]
        bench = jobs["native-components-bench"]
        for shard in (general, general_b, da, general_c, release_sqlite, settlement, state_import, worker):
            self.assertNotIn("HIA_BENCH_PROFILE_OBSERVATIONS:", shard)
            self.assertNotIn("hia-bench-${{", shard)
            self.assertNotIn("archive_ci_evidence.py", shard)
            self.assertIn("run: bash scripts/ci/fetch_original_rust_component_inputs.sh", shard)
        for shard in (general, general_b, da):
            self.assertIn("prepare_original_m06_m09_components.sh", shard)
            self.assertNotIn("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", shard)
        self.assertNotIn("prepare_original_m06_m09_components.sh", general_c)
        self.assertIn("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", general_c)
        self.assertIn("TRNM_HIA_TASK_METADATA_ARTIFACT_DIR", general_c)
        self.assertIn("formal/pon-nakamoto-v1/requirements.txt", general_c)
        self.assertIn("TRNM_HIA_FORMAL_RECEIPT_PYTHON: ${{ runner.temp }}/hia-canary-python/bin/python", general_c)
        canary = ("hia.tests.test_upgrade_canary_prerequisite.UpgradeCanaryPrerequisiteTests."
                  "test_signed_original_observation_prerequisites_and_atomic_refusal")
        self.assertEqual(part.group_for(canary, part.SQLITE_COLD_NODE_PLAN), "general-c")
        self.assertNotIn("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", settlement)
        self.assertNotIn("TRNM_HIA_TASK_METADATA_ARTIFACT_DIR", settlement)
        self.assertNotIn("hia-task-metadata-boundaries", settlement)
        self.assertNotIn("prepare_original_m06_m09_components.sh", settlement)
        c_base, added = general_c.split("      - name: Prepare the pinned original signed canary comparator\n", 1)
        canary_setup = added.split("      - name: Execute every assigned native HIA", 1)[0]
        self.assertIn("python3 -m venv", canary_setup)
        self.assertIn(' --only-binary=:all: "$pin"', canary_setup)
        settlement_base = settlement.split("      - name: Execute every assigned native HIA", 1)[0]
        self.assertEqual(c_base.replace("  native-components-general-c:",
                                        "  native-components-general-settlement:", 1), settlement_base)
        # Preserve the complete original setup and gate. The real rowset owner
        # additionally retains all native process and fault observations.
        rowset_environment = (
            "        env:\n"
            "          TRNM_HIA_STATE_IMPORT_ROWS_OUTPUT: ${{ runner.temp }}/hia-state-import-rows\n"
            "          TRNM_HIA_STATE_IMPORT_ROW_STREAM_OUTPUT: ${{ runner.temp }}/hia-state-import-row-stream\n"
            "          HIA_HANDOFF_EVIDENCE: ${{ runner.temp }}/hia-state-import-handoff\n"
            "          TRNM_HIA_STATE_IMPORT_DELTA_OUTPUT: ${{ runner.temp }}/hia-state-import-delta\n"
        )
        rowset_upload = (
            "      - name: Retain complete private rowset success and failure observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-state-import-rows-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-state-import-rows/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        handoff_upload = (
            "      - name: Retain complete native handoff transition observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-state-import-handoff-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-state-import-handoff/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        delta_upload = (
            "      - name: Retain complete delta owner observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-state-import-delta-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-state-import-delta/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        snapshot_uploads = "\n"
        for label, suffix in (("streamed row owner", "row-stream"),):
            snapshot_uploads += (
                f"      - name: Retain complete {label} observations\n"
                "        if: always()\n"
                "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
                "        with:\n"
                f"          name: hia-state-import-{suffix}-" +
                "${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
                "          path: |\n"
                "            ${{ runner.temp }}/hia-state-import-" + suffix + "/\n"
                "            !${{ runner.temp }}/hia-state-import-" + suffix + "/original/target/**\n"
                "          if-no-files-found: error\n"
                "          retention-days: 30\n"
            )
        state_import_expected = settlement.replace("general-settlement", "general-state-import").replace(
            "      - name: Execute every assigned native HIA and independent reference case\n",
            "      - name: Execute every assigned native HIA and independent reference case\n" + rowset_environment,
            1,
        ).replace(
            "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard general-state-import",
            "          for tool in strace as readelf objcopy nm; do command -v \"$tool\" >/dev/null; done\n"
            "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard general-state-import",
            1,
        ) + rowset_upload + handoff_upload + delta_upload + snapshot_uploads + "\n"
        self.assertEqual(state_import_expected, state_import)
        snapshot = jobs["native-components-" + part.SNAPSHOT_SHARD]
        snapshot_environment = ("        env:\n"
            "          TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT: ${{ runner.temp }}/hia-state-import-snapshot\n")
        snapshot_upload = (
            "      - name: Retain complete single-process snapshot observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-state-import-snapshot-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: |\n"
            "            ${{ runner.temp }}/hia-state-import-snapshot/\n"
            "            !${{ runner.temp }}/hia-state-import-snapshot/original/target/**\n"
            "            !${{ runner.temp }}/hia-state-import-snapshot/**/original/target/**\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n")
        snapshot_expected = settlement.replace("general-settlement", part.SNAPSHOT_SHARD).replace(
            "      - name: Execute every assigned native HIA and independent reference case\n",
            "      - name: Execute every assigned native HIA and independent reference case\n" + snapshot_environment, 1).replace(
            "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard " + part.SNAPSHOT_SHARD,
            "          for tool in strace as readelf objcopy nm; do command -v \"$tool\" >/dev/null; done\n"
            "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard " + part.SNAPSHOT_SHARD, 1)
        self.assertEqual(snapshot_expected.rstrip("\n") + "\n\n" + snapshot_upload + "\n", snapshot)
        self.assertEqual(part.group_for(
            "hia.tests.test_state_import_delta_owner.StateImportDeltaOwner."
            "test_complete_original_delta_million_projection_and_kernel_failure",
            part.RUNTIME_MARGIN_PLAN), "general-state-import")
        self.assertEqual(part.group_for(
            "hia.tests.test_state_import_rows_owner.StateImportRowsOwner.test_complete_original_rows_private_lifetime_and_kernel_failure",
            part.RUNTIME_MARGIN_PLAN), "general-state-import")
        for identifier in (
            "hia.tests.test_state_import_row_stream_owner.StateImportRowStreamOwner.test_actual_full_sqlite_value_and_private_stream_lifecycle",
            "hia.tests.test_state_import_snapshot_owner.StateImportSnapshotOwner.test_actual_original_complete_rows_and_opaque_snapshot_custody",
        ):
            self.assertEqual(part.group_for(identifier, part.RUNTIME_MARGIN_PLAN), "general-state-import")
            self.assertEqual(part.group_for(identifier, part.LEGACY_PLAN), "general")
        self.assertEqual(part.group_for(
            "hia.tests.test_state_import_sqlite_handoff_transition.StateImportSqliteHandoffTransition."
            "test_native_original_install_cas_cutover_readiness_and_real_transaction_cuts",
            part.RUNTIME_MARGIN_PLAN), "general-state-import")
        worker_cli = (
            "      - name: Compare ordinary Worker CLI command previews against the frozen original\n"
            "        run: bash scripts/ci/qualify_original_worker_display_cli.sh\n"
        )
        worker_cli_upload = (
            "      - name: Retain ordinary Worker CLI success and failure observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-worker-cli-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-worker-cli-observations/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        worker_environment = (
            '        env:\n'
            '          HIA_WORKER_SUBREAPER_INSTALL_EVIDENCE: ${{ runner.temp }}/hia-worker-subreaper-install\n'
            '          HIA_WORKER_PROC_CHILDREN_EVIDENCE: ${{ runner.temp }}/hia-worker-proc-children\n'
            '          HIA_WORKER_CHILD_SNAPSHOT_EVIDENCE: ${{ runner.temp }}/hia-worker-child-snapshot\n'
            '          HIA_WORKER_DESCENDANT_REAP_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-descendant-reap\n'
            '          HIA_WORKER_PIPE_DRAIN_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-pipe-drain\n'
            '          HIA_WORKER_SUBREAPER_SHARED_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-subreaper-shared\n'
            '          HIA_WORKER_JOURNAL_FILE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-file\n'
            '          HIA_WORKER_JOURNAL_READ_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-read\n'
            '          HIA_WORKER_JOURNAL_WRITE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-write\n'
            '          HIA_WORKER_JOURNAL_LOCK_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-lock\n'
            '          HIA_WORKER_JOURNAL_NEXT_TASK_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-next-task\n'
            '          HIA_WORKER_JOURNAL_NEXT_TASK_CONSUMERS_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-next-task-consumers\n'
            '          TRNM_JOURNAL_VALUE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-value\n'
            '          HIA_WORKER_JOURNAL_ACK_DECODE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ack-decode\n'
            '          HIA_WORKER_JOURNAL_INGRESS_DECODE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ingress-decode\n'
            '          TRNM_JOURNAL_APPEND_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-append\n'
            '          TRNM_JOURNAL_INGRESS_ENCODE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ingress-encode\n'
            '          HIA_WORKER_SNAPSHOT_DIGEST_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-snapshot-digest\n'
            '          HIA_WORKER_JOURNAL_REPLACE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-replace\n'
            '          HIA_WORKER_JOURNAL_LINES_PLAN_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-lines-plan\n'
            '          HIA_WORKER_JOURNAL_ACK_ENCODE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ack-encode\n'
            '          HIA_WORKER_JOURNAL_LOG_ENCODE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-log-encode\n'
            '          HIA_WORKER_JOURNAL_SUBMISSION_DECODE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-submission-decode\n'
            '          TRNM_JOURNAL_TYPED_READ_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-typed-read\n'
            '          HIA_WORKER_JOURNAL_INGRESS_PACK_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ingress-pack\n'
            '          HIA_WORKER_JOURNAL_ACK_SET_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ack-set\n'
            '          HIA_WORKER_TEMPLATES_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-workflow-templates\n'
            '          TRNM_JOURNAL_ACK_LOOKUP_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ack-lookup\n'
            '          TRNM_JOURNAL_INGRESS_SNAPSHOT_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ingress-snapshot\n'
            '          HIA_WORKER_COMMITMENT_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-commitment\n'
            '          HIA_WORKER_AUTOMATIC_REPLAY_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-automatic-replay\n'
            '          HIA_WORKER_AUTOMATIC_RECORD_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-automatic-record\n'
            '          HIA_WORKER_CLOCK_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-clock\n'
            '          TRNM_PRIVATE_MANUAL_APPEND_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-private-manual-append\n'
            '          TRNM_PRIVATE_AUTOMATIC_SUBMISSION_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-private-automatic-submission\n'
            '          HIA_WORKER_JOURNAL_ACK_APPEND_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-ack-append\n'
            '          TRNM_PRIVATE_MANUAL_SUBMISSION_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-private-manual-submission\n'
            '          HIA_WORKER_TASK_LOCK_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-task-lock\n'
            '          TRNM_JOURNAL_LOG_APPEND_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-log-append\n'
            '          TRNM_JOURNAL_STRING_RUNS_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-string-runs\n'
            '          TRNM_JOURNAL_STRING_DECODE_RUNS_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-string-decode-runs\n'
            '          TRNM_JOURNAL_UTF8_RUNS_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-journal-utf8-runs\n'
            '          HIA_WORKER_AUTOMATIC_DIAGNOSTIC_V2_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-automatic-diagnostic-v2\n'
            '          HIA_WORKER_AUTOMATIC_OWNER_V2_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-private-automatic-owner-v2\n'
            '          HIA_WORKER_AUTOMATIC_OWNER_STATIC_V2_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-private-automatic-owner-static-v2\n'
            '          HIA_PRIVATE_OWNER_BRIDGE_EVIDENCE: ${{ runner.temp }}/hia-observations/private-owner-bridge\n'
            '          HIA_PRIVATE_SOURCE_V2_EVIDENCE: ${{ runner.temp }}/hia-observations/private-source-v2\n'
            '          HIA_PRIVATE_MAIN_SPLIT_V2_EVIDENCE: ${{ runner.temp }}/hia-observations/private-main-split-v2\n'
            '          HIA_WORKER_PRIVATE_OWNER_ERROR_BRIDGE_EVIDENCE: ${{ runner.temp }}/hia-observations/private-owner-error-bridge\n'
            '          HIA_WORKER_PRIVATE_OWNER_IO_ERROR_BRIDGE_EVIDENCE: ${{ runner.temp }}/hia-observations/private-owner-io-error-bridge\n'
            '          HIA_WORKER_PRIVATE_OWNER_DOMAIN_ERROR_BRIDGE_EVIDENCE: ${{ runner.temp }}/hia-observations/private-owner-domain-error-bridge\n'
            '          HIA_WORKER_PRIVATE_RESOURCE_CUSTODY_V3_EVIDENCE: ${{ runner.temp }}/hia-observations/private-resource-custody-v3\n'
            '          HIA_WORKER_PRIVATE_AUTOMATIC_CONTINUATION_V3_EVIDENCE: ${{ runner.temp }}/hia-observations/private-automatic-continuation-v3\n'
            '          HIA_WORKER_PRIVATE_PENDING_ERROR_BRIDGE_EVIDENCE: ${{ runner.temp }}/hia-observations/private-pending-error-bridge\n'
            '          HIA_WORKER_PRIVATE_MANUAL_CONTINUATION_V4_EVIDENCE: ${{ runner.temp }}/hia-observations/private-manual-continuation-v4\n'
            '          HIA_WORKER_MANUAL_PENDING_ERROR_BRIDGE_EVIDENCE: ${{ runner.temp }}/hia-observations/private-manual-pending-error-bridge\n'
            '          HIA_WORKER_PRIVATE_AUTOMATIC_CONTINUATION_V5_EVIDENCE: ${{ runner.temp }}/hia-observations/private-automatic-continuation-v5\n'
            '          HIA_AUTOMATIC_V5_POISON_ERROR_EVIDENCE: ${{ runner.temp }}/hia-observations/automatic-v5-poison-error\n'
            '          HIA_WORKER_PRIVATE_SUBMISSION_FACADE_V6_EVIDENCE: ${{ runner.temp }}/hia-observations/private-submission-facade-v6\n'
            '          HIA_WORKER_PRIVATE_SUBMISSION_STATIC_V6_EVIDENCE: ${{ runner.temp }}/hia-observations/psv6\n'
            '          TRNM_INGRESS_SNAPSHOT_V2_EVIDENCE: ${{ runner.temp }}/hia-observations/isv2\n'
            '          TRNM_INGRESS_SNAPSHOT_V2_RUST_EVIDENCE: ${{ runner.temp }}/hia-observations/isv2-rust\n'
            '          TRNM_INGRESS_FLUSH_UPDATE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-ingress-flush-update\n'
            '          HIA_WORKER_SUITE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-suite-processes\n'
        )
        worker_install_upload = (
            "      - name: Retain complete original and native subreaper install observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-worker-subreaper-install-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: |\n"
            "            ${{ runner.temp }}/hia-worker-subreaper-install/\n"
            "            !${{ runner.temp }}/hia-worker-subreaper-install/qualification/dependency-target/**\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        worker_expected = settlement.replace("general-settlement", "general-worker").replace(
            "      - name: Compile the original Rust reference policies\n",
            "      - name: Select the exact original Rust compiler binaries\n"
            "        run: source scripts/ci/install_original_linux_rust_1_95.sh\n"
            "      - name: Compile the original Rust reference policies\n", 1,
        ).replace(
            "      - name: Execute every assigned native HIA and independent reference case\n",
            "      - name: Execute every assigned native HIA and independent reference case\n" + worker_environment,
            1,
        ).replace(
            "      - name: Verify candidate sources remained unchanged\n",
            worker_cli + "      - name: Verify candidate sources remained unchanged\n", 1) + worker_cli_upload + worker_install_upload
        worker_children_upload = (
            "      - name: Retain complete original and native child-list observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-worker-proc-children-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-worker-proc-children/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        worker_snapshot_upload = (
            "      - name: Retain complete original and native child snapshot observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-worker-child-snapshot-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-worker-child-snapshot/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        self.assertEqual(worker_expected + worker_children_upload + worker_snapshot_upload, worker)
        install_id = ("hia.tests.test_worker_subreaper_install.WorkerSubreaperInstallTests."
                      "test_actual_persistent_original_install_and_late_fatal_prefixes")
        self.assertEqual([case.id() for case in unittest.defaultTestLoader.loadTestsFromName(install_id)],
                         [install_id])
        self.assertEqual(part.group_for(install_id, part.source_plan(root)), "general-worker")
        self.assertEqual(text.count(worker_environment), 1)
        self.assertEqual(text.count(worker_install_upload), 1)
        children_id = ("hia.tests.test_worker_proc_children.WorkerProcChildrenTests."
                       "test_actual_original_loop_both_emitters_and_complete_extents")
        self.assertEqual([case.id() for case in unittest.defaultTestLoader.loadTestsFromName(children_id)],
                         [children_id])
        self.assertEqual(part.group_for(children_id, part.source_plan(root)), "general-worker")
        self.assertEqual(text.count(worker_children_upload), 1)
        snapshot_id = ("hia.tests.test_worker_child_snapshot.WorkerChildSnapshotTests."
                       "test_complete_original_normal_entry_error_precedence_and_fatal_prefixes")
        self.assertEqual([case.id() for case in unittest.defaultTestLoader.loadTestsFromName(snapshot_id)],
                         [snapshot_id])
        self.assertEqual(part.group_for(snapshot_id, part.source_plan(root)), "general-worker")
        self.assertEqual(text.count(worker_snapshot_upload), 1)
        worker_script = (root / "scripts/ci/qualify_original_worker_display_cli.sh").read_text()
        self.assertIn('mkdir -p "$RUNNER_TEMP/hia-worker-cli-observations"', worker_script)
        self.assertIn('evidence="$RUNNER_TEMP/hia-worker-cli-observations/$2"', worker_script)
        self.assertNotIn('$RUNNER_TEMP/hia-observations', worker_script)
        exact_rust_step = (
            "      - name: Select the exact original Rust compiler binaries\n"
            "        run: source scripts/ci/install_original_linux_rust_1_95.sh\n"
        )
        self.assertEqual(release_sqlite.count(exact_rust_step), 1)
        release_sqlite_base = release_sqlite.replace(exact_rust_step, "", 1)
        self.assertEqual(settlement.replace("general-settlement", part.RELEASE_SQLITE_SHARD), release_sqlite_base)
        self.assertEqual(release_sqlite_base.replace(part.RELEASE_SQLITE_SHARD, part.SQLITE_HELD_NODE_SHARD),
                         jobs[expected[part.SQLITE_HELD_NODE_SHARD]])
        self.assertEqual(settlement.replace("general-settlement", part.SETTLEMENT_HELD_SHARD),
                         jobs[expected[part.SETTLEMENT_HELD_SHARD]])
        task_upload = "      - name: Retain complete Task metadata boundary observations"
        self.assertIn(task_upload, general_c)
        self.assertNotIn(task_upload, release_sqlite)
        self.assertIn("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", general_c)
        self.assertNotIn("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", release_sqlite)
        for sidecar in ("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", "TRNM_HIA_TASK_METADATA_ARTIFACT_DIR",
                        "hia-task-metadata-boundaries", "prepare_original_m06_m09_components.sh"):
            self.assertNotIn(sidecar, worker)
        # Exact same original Rust preparation and ordinary component
        # evidence as B; specialization only removes B's unrelated evidence
        # environment and sidecar uploads, still retained by unchanged B.
        body = general_b.split("      - name: Retain complete native recovery ACK observations", 1)[0]
        body = re.sub(r"(?ms)(^      - name: Execute every assigned native HIA[^\n]*\n)"
                      r"^        env:\n.*?(?=^        run:)", r"\1", body)
        self.assertEqual(body.replace("general-b", "general-da"), da)
        derive_environment = (
            "        env:\n"
            "          TRNM_HIA_STATE_IMPORT_DERIVE_OUTPUT: ${{ runner.temp }}/hia-state-import-derive\n"
        )
        derive_upload = (
            "      - name: Retain complete derive owner and independent reader observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-state-import-derive-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: ${{ runner.temp }}/hia-state-import-derive/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
        )
        self.assertEqual(text.count(derive_environment), 1)
        self.assertEqual(text.count(derive_upload), 1)
        evidence_environment = (
            "        env:\n"
            "          TRNM_HIA_MODEL_EVIDENCE_ADMISSION_ARTIFACT_DIR: ${{ runner.temp }}/hia-model-evidence-admission/qualification\n"
            "          TRNM_HIA_MODEL_CONTRIBUTION_ARTIFACT_DIR: ${{ runner.temp }}/hia-model-contribution\n"
            "          TRNM_HIA_MODEL_CONTRIBUTION_SHA_ARTIFACTS: ${{ runner.temp }}/hia-model-contribution-sha\n"
            "          TRNM_HIA_MODEL_CONTRIBUTION_VALUES_ARTIFACTS: ${{ runner.temp }}/hia-model-contribution-values\n"
            "          TRNM_HIA_MODEL_CONTRIBUTION_LITERALS_ARTIFACTS: ${{ runner.temp }}/hia-model-contribution-literals\n"
        )
        evidence_upload = (
            "      - name: Retain complete original and native model evidence admission observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-model-evidence-admission-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: |\n"
            "            ${{ runner.temp }}/hia-model-evidence-admission/\n"
            "            !${{ runner.temp }}/hia-model-evidence-admission/qualification-cargo-target/**\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n\n"
        )
        contribution_upload = (
            "      - name: Retain complete original and native contribution observations\n"
            "        if: always()\n"
            "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            "        with:\n"
            "          name: hia-model-contribution-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
            "          path: |\n"
            "            ${{ runner.temp }}/hia-model-contribution/\n"
            "            ${{ runner.temp }}/hia-model-contribution-sha/\n"
            "            ${{ runner.temp }}/hia-model-contribution-values/\n"
            "            ${{ runner.temp }}/hia-model-contribution-literals/\n"
            "          if-no-files-found: error\n"
            "          retention-days: 30\n"
            "\n"
        )
        self.assertEqual(text.count(evidence_environment), 1)
        self.assertEqual(text.count(evidence_upload), 1)
        self.assertEqual(text.count(contribution_upload), 1)
        for group in ("general-cell-model", "general-da-cell", "general-da-tensor", part.TENSOR_READBACK_SHARD,
                      part.DA_BEP52_SHARD,
                      *(new for new, _ in part.REPEAT_TIMEOUT_MOVES),
                      *(new for new, _ in part.RUNTIME_MARGIN_MOVES)):
            specialized = da.replace("general-da", group)
            if group == part.DERIVE_OWNER_SHARD:
                specialized = specialized.replace(
                    "      - name: Execute every assigned native HIA and independent reference case\n",
                    "      - name: Execute every assigned native HIA and independent reference case\n" + derive_environment,
                    1,
                ).replace(
                    "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard " + group,
                    "          for tool in strace as readelf objcopy nm; do command -v \"$tool\" >/dev/null; done\n"
                    "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard " + group,
                    1,
                ) + derive_upload
            if group == part.MODEL_EVIDENCE_ADMISSION_SHARD:
                execute = "      - name: Execute every assigned native HIA and independent reference case\n"
                specialized = specialized.replace(execute, execute + evidence_environment, 1).replace(
                    "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard " + group,
                    '          mkdir -p "$(dirname "$TRNM_HIA_MODEL_EVIDENCE_ADMISSION_ARTIFACT_DIR")"\n'
                    "          python3 -B hia/tools/qualify.py --require-rust-oracle --shard " + group,
                    1,
                ).rstrip() + "\n" + evidence_upload + contribution_upload
            self.assertEqual(specialized, jobs[expected[group]])
        self.assertIn("HIA_CONTROL_GUARD_OUTPUT", general)
        for variable in ("HIA_CONTROL_PLANE_OUTPUT", "TRNM_HIA_ESCROW_OUTPUT",
                         "TRNM_HIA_GOVERNANCE_OUTPUT", "HIA_PEER_LEASE_OUTPUT",
                         "HIA_MODEL_EVALUATION_FREEZE_EVIDENCE", "HIA_MODEL_CANDIDATE_OWNER_EVIDENCE"):
            self.assertIn(variable, general_b)
            self.assertNotIn(variable, general)
            self.assertNotIn(variable, general_c)
        freeze_id = ("hia.tests.test_model_evaluation_freeze.ModelEvaluationFreeze."
                     "test_complete_original_public_freeze_and_both_native_emitters")
        self.assertEqual([case.id() for case in unittest.defaultTestLoader.loadTestsFromName(freeze_id)],
                         [freeze_id])
        self.assertEqual(part.group_for(freeze_id, part.source_plan(root)), "general-b")
        freeze_environment = ("HIA_MODEL_EVALUATION_FREEZE_EVIDENCE: "
                              "${{ runner.temp }}/hia-model-evaluation-freeze")
        self.assertEqual(text.count(freeze_environment), 1)
        self.assertIn(freeze_environment, general_b)
        freeze_upload = re.search(
            r"(?ms)^      - name: Retain complete original and native evaluation freeze observations\n"
            r"(.*?)(?=^      - name:|\Z)", general_b)[1]
        self.assertIn("if: always()", freeze_upload)
        self.assertIn("name: hia-model-evaluation-freeze-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-"
                      "${{ github.run_id }}-${{ github.run_attempt }}", freeze_upload)
        freeze_paths = freeze_upload.split("          path: |\n", 1)[1].split(
            "          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in freeze_paths.splitlines()], [
            "${{ runner.temp }}/hia-model-evaluation-freeze/",
            "!${{ runner.temp }}/hia-model-evaluation-freeze/original/cargo-target/**",
            "!${{ runner.temp }}/hia-model-evaluation-freeze/original/original-src/**",
        ])
        self.assertIn("if-no-files-found: error", freeze_upload)
        self.assertIn("retention-days: 30", freeze_upload)
        candidate_id = ("hia.tests.test_model_candidate_owner.ModelCandidateOwner."
                        "test_complete_original_and_same_private_owner")
        self.assertEqual([case.id() for case in unittest.defaultTestLoader.loadTestsFromName(candidate_id)],
                         [candidate_id])
        self.assertEqual(part.group_for(candidate_id, part.source_plan(root)), "general-b")
        candidate_environment = ("HIA_MODEL_CANDIDATE_OWNER_EVIDENCE: "
                                 "${{ runner.temp }}/hia-model-candidate-owner")
        self.assertEqual(text.count(candidate_environment), 1)
        self.assertIn(candidate_environment, general_b)
        candidate_upload = re.search(
            r"(?ms)^      - name: Retain complete original and native candidate owner observations\n"
            r"(.*?)(?=^      - name:|\Z)", general_b)[1]
        self.assertIn("if: always()", candidate_upload)
        self.assertIn("name: hia-model-candidate-owner-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-"
                      "${{ github.run_id }}-${{ github.run_attempt }}", candidate_upload)
        candidate_paths = candidate_upload.split("          path: |\n", 1)[1].split(
            "          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in candidate_paths.splitlines()], [
            "${{ runner.temp }}/hia-model-candidate-owner/",
            "!${{ runner.temp }}/hia-model-candidate-owner/original/cargo-target/**",
            "!${{ runner.temp }}/hia-model-candidate-owner/original/original-src/**",
        ])
        self.assertIn("if-no-files-found: error", candidate_upload)
        self.assertIn("retention-days: 30", candidate_upload)
        self.assertIn("HIA_BENCH_PROFILE_OBSERVATIONS: ${{ runner.temp }}/hia-bench-observations/profile", bench)
        self.assertIn('hia-bench-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}', bench)
        self.assertIn("archive_ci_evidence.py", bench)
        self.assertNotIn("TRNM_HIA_SHA256_WORDS_ARTIFACT_DIR", bench)
        self.assertIn("HIA_RECOVERY_ACK_OUTPUT: ${{ runner.temp }}/hia-recovery-ack-observations", general_b)
        ack = re.search(r"(?ms)^      - name: Retain complete native recovery ACK observations\n(.*?)(?=^      - name:|\Z)", general_b)[1]
        self.assertIn("if: always()", ack)
        self.assertIn("path: ${{ runner.temp }}/hia-recovery-ack-observations/", ack)
        general_upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", general)[1]
        self.assertNotIn("hia-recovery-ack-observations", general_upload)
        self.assertNotIn("hia-bench-observations", general_upload)
        reader = jobs["native-components-readback"]
        needs = re.search(r"(?m)^    needs: \[(.*)\]$", reader)[1].split(", ")
        self.assertEqual(set(needs), set(expected.values()))
        self.assertEqual(len(needs), 37)
        self.assertIn('--consumer-source "$RUNNER_TEMP/component-readback/source.json"', reader)
        self.assertIn('cmp "$RUNNER_TEMP/component-readback/source.json" "$RUNNER_TEMP/component-readback/source-after.json"', reader)
        self.assertIn(" --partition-plan " + part.SNAPSHOT_PLAN + " ", reader)
        self.assertEqual(part.source_plan(root), part.SNAPSHOT_PLAN)
        self.assertEqual(jobs[expected[part.SQLITE_HELD_NODE_SHARD]].replace(
            part.SQLITE_HELD_NODE_SHARD, part.SQLITE_COLD_NODE_SHARD),
            jobs[expected[part.SQLITE_COLD_NODE_SHARD]])
        for receiver in part.FINALITY_RECEIVERS:
            execute = "      - name: Execute every assigned native HIA and independent reference case\n"
            cached = execute + (
                "        env:\n"
                "          TRNM_HIA_RELEASE_FINALITY_CARGO_TARGET: ${{ runner.temp }}/original-release-finality-target\n"
            )
            self.assertEqual(release_sqlite_base.replace(part.RELEASE_SQLITE_SHARD, receiver).replace(execute, cached),
                             jobs[expected[receiver]])
        for historical in (part.SPLIT_PLAN, part.GENERAL_PLAN, part.SETTLEMENT_PLAN,
                           part.STATE_IMPORT_PLAN, part.DA_PLAN, part.WORKER_PLAN,
                           part.HEAVY_COMPONENT_PLAN, part.TENSOR_READBACK_PLAN, part.REPEAT_TIMEOUT_PLAN,
                           part.RELEASE_SQLITE_PLAN, part.MARGIN_PLAN, part.LATE_SETTLEMENT_PLAN,
                           part.DA_CELL_CONTENT_PLAN, part.SQLITE_HELD_NODE_PLAN, part.RUNTIME_MARGIN_PLAN,
                           part.FINALITY_MARGIN_PLAN, part.SQLITE_COLD_NODE_PLAN, part.PQ_ROOT_PLAN, part.PQ_ROTATION_PLAN):
            with self.assertRaisesRegex(ValueError, "differs from tracked source"):
                part.source_bound_plan(root, historical)
        for group, producer in expected.items():
            variable = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
            self.assertIn(variable + ": ${{ needs." + producer + ".result }}", reader)
            self.assertIn("--" + group + ' "$RUNNER_TEMP/component-' + group + '-download"', reader)
            artifact = "name: hia-components-" + group + "-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}"
            self.assertIn(artifact, jobs[producer])
            self.assertIn(artifact, reader)

    def test_live_tensor_readback_moves_only_the_three_measured_whole_modules(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        plan = part.TENSOR_READBACK_PLAN
        active = {g: part.descriptor(ids, g, plan)["selected_tests"]
                  for g in part.groups_for(plan)}
        old = {g: part.descriptor(ids, g, part.HEAVY_COMPONENT_PLAN)["selected_tests"]
               for g in part.HEAVY_COMPONENT_GROUPS}
        moved = active.pop(part.TENSOR_READBACK_SHARD)
        self.assertEqual({value.split(".")[2] for value in moved}, {
            "test_da_cell_tensor_reader_readback_layout",
            "test_da_cell_tensor_reader_readback_four",
            "test_da_cell_tensor_reader_readback_selected",
        })
        self.assertEqual(moved, [value for value in old["general-da-tensor"]
                                 if value.split(".")[2] in part.DA_TENSOR_READBACK_MODULES])
        self.assertEqual(sorted(active["general-da-tensor"] + moved), old.pop("general-da-tensor"))
        self.assertTrue(active.pop("general-da-tensor"))
        self.assertEqual(active, old)

    def test_live_repeat_timeout_moves_only_the_exact_four_module_families(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        old = {g: part.descriptor(ids, g, part.TENSOR_READBACK_PLAN)["selected_tests"]
               for g in part.TENSOR_READBACK_GROUPS}
        plan = part.REPEAT_TIMEOUT_PLAN
        active = {g: part.descriptor(ids, g, plan)["selected_tests"]
                  for g in part.groups_for(plan)}
        cells = {"test_cell_model_artifact", "test_cell_model_canonical", "test_cell_policy_value",
                 "test_cell_source_snippet", "test_cell_state_optimizer", "test_cell_state_value"}
        selectors = {
            "general-checkpoint-activation": lambda name: name.startswith("test_checkpoint_tile_activation_"),
            "general-node-history": lambda name: name.startswith("test_node_history_"),
            "general-cell-values": lambda name: name in cells,
            "general-da-cell-cache": lambda name: name.startswith("test_da_cell_cache_payload_")
                                                or name == "test_da_cell_complete_version_content",
        }
        for new, former in part.REPEAT_TIMEOUT_MOVES:
            expected = [value for value in old[former] if selectors[new](value.split(".")[2])]
            moved = active.pop(new)
            self.assertTrue(moved)
            self.assertEqual(moved, expected)
            old[former] = [value for value in old[former] if value not in moved]
            self.assertTrue(old[former])
        self.assertEqual(active, old)
        self.assertEqual(sorted(ids), sorted(value for g in part.groups_for(plan)
                         for value in part.descriptor(ids, g, plan)["selected_tests"]))

    def test_live_release_sqlite_moves_only_the_measured_general_c_modules(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        old = {g: part.descriptor(ids, g, part.REPEAT_TIMEOUT_PLAN)["selected_tests"]
               for g in part.REPEAT_TIMEOUT_GROUPS}
        plan = part.RELEASE_SQLITE_PLAN
        active = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.groups_for(plan)}
        moved = active.pop(part.RELEASE_SQLITE_SHARD)
        expected = [value for value in old["general-c"]
                    if value.split(".")[2].startswith(("test_release_", "test_sqlite_"))]
        self.assertEqual(moved, expected)
        # Preserve the original measured 31 release methods while requiring the
        # subsequently added finality family to move completely in the same plan.
        # A fixed historical total otherwise rejects every new finality test.
        release = [value for value in moved if value.split(".")[2].startswith("test_release_")]
        finality = [value for value in release
                    if value.split(".")[2].startswith("test_release_finality_")]
        held_owner = [value for value in release if ".test_release_held_owner." in value]
        current_use = [value for value in release if ".test_release_pq_current." in value]
        self.assertEqual(len(release) - len(finality) - len(held_owner) - len(current_use), 31)
        self.assertEqual(current_use, [
            "hia.tests.test_release_pq_current.ReleasePqCurrentTests.test_complete_original_policy_and_compound_error_order",
            "hia.tests.test_release_pq_current.ReleasePqCurrentTests.test_every_digest_bit_and_random_original_snapshots",
            "hia.tests.test_release_pq_current.ReleasePqCurrentTests.test_typed_frame_refusals_preserve_all_borrowed_bytes",
            "hia.tests.test_release_pq_current.ReleasePqCurrentTests.test_unsigned_edges_and_exact_original_projection_semantics",
        ])
        self.assertEqual(held_owner, [
            "hia.tests.test_release_held_owner.ReleaseHeldOwner.test_actual_signed_callback_order_and_all_supplied_signatures",
            "hia.tests.test_release_held_owner.ReleaseHeldOwner.test_complete_root_including_every_unused_role_and_compound_order",
            "hia.tests.test_release_held_owner.ReleaseHeldOwner.test_existing_callback_consumes_sealed_native_owner_without_offered_state_or_pins",
            "hia.tests.test_release_held_owner.ReleaseHeldOwner.test_original_budget_and_full_independent_context_claim",
            "hia.tests.test_release_held_owner.ReleaseHeldOwner.test_real_file_identity_content_and_shared_offset",
            "hia.tests.test_release_held_owner.ReleaseHeldOwner.test_transport_refusal_has_no_partial_output"
])
        self.assertEqual(finality, sorted(value for value in ids
                         if value.split(".")[2].startswith("test_release_finality_")))
        sqlite = [value for value in moved if value.split(".")[2].startswith("test_sqlite_")]
        metadata = [value for value in sqlite if ".test_sqlite_node_metadata." in value]
        self.assertEqual(metadata, [
            "hia.tests.test_sqlite_node_metadata.SqliteNodeMetadata.test_fixed_metadata_live_and_cold_original_node"
        ])
        acquire = [value for value in sqlite if ".test_sqlite_node_lock_acquire." in value]
        self.assertEqual(acquire, [
            "hia.tests.test_sqlite_node_lock_acquire.SqliteNodeLockAcquire."
            "test_native_nonblocking_lock_and_same_original_node"
        ])
        handoff = [value for value in sqlite if ".test_sqlite_node_lock_handoff." in value]
        self.assertEqual(handoff, [
            "hia.tests.test_sqlite_node_lock_handoff.SqliteNodeLockHandoff."
            "test_original_open_description_holds_native_acquired_lock"
        ])
        reference = [value for value in sqlite if ".test_sqlite_owner_stat_reference." in value]
        self.assertEqual(reference, [
            "hia.tests.test_sqlite_owner_stat_reference.SqliteOwnerStatReferenceTests.test_original_held_stat_and_bind",
            "hia.tests.test_sqlite_owner_stat_reference.SqliteOwnerStatReferenceTests.test_pinned_native_and_original_same_inode_stat",
            "hia.tests.test_sqlite_owner_stat_reference.SqliteOwnerStatSourceGuards.test_added_missing_and_linked_crate_inputs_are_refused",
            "hia.tests.test_sqlite_owner_stat_reference.SqliteOwnerStatSourceGuards.test_archive_and_manifest_changes_are_refused_before_use",
            "hia.tests.test_sqlite_owner_stat_reference.SqliteOwnerStatSourceGuards.test_current_crate_workspace_and_lock_changes_are_refused",
            "hia.tests.test_sqlite_owner_stat_reference.SqliteOwnerStatSourceGuards.test_frozen_full_tree_and_live_dependency_are_exact",
        ])
        # Keep the measured 19 other methods and both original stat methods,
        # while requiring all four additional immutable-reference controls.
        self.assertEqual(len(sqlite) - len(metadata) - len(acquire) - len(handoff) - len(reference), 19)
        self.assertTrue(any(".test_release_file_descriptor." in value for value in active["general-b"]))
        self.assertTrue(any(".test_task_archive_" in value for value in active["general-c"]))
        self.assertTrue(any(".test_sha256_words." in value for value in active["general-c"]))
        old["general-c"] = [value for value in old["general-c"] if value not in moved]
        self.assertEqual(active, old)

    def test_live_margin_partitions_only_move_the_measured_complete_modules(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        previous = {group: part.descriptor(ids, group, part.RELEASE_SQLITE_PLAN)["selected_tests"]
                    for group in part.RELEASE_SQLITE_GROUPS}
        plan = part.MARGIN_PLAN
        current = {group: part.descriptor(ids, group, plan)["selected_tests"]
                   for group in part.groups_for(plan)}
        targets = {
            "general-da-bep52": ("general-da", 11, {
                "test_da_availability_certificate_verify", "test_da_bep52_bencode_access",
                "test_da_bep52_bencode_prefix", "test_da_bep52_binding_value",
                "test_da_bep52_chunk_proof", "test_da_bep52_magnet_value",
                "test_da_bep52_metainfo", "test_da_bep52_piece_compare",
                "test_da_chunk_bound_inclusion", "test_da_chunk_inclusion_path",
            }),
            "general-settlement-held-replay": ("general-settlement", 4, {
                "test_settlement_held_first_replay", "test_settlement_held_variable_cursor_dispatch",
                "test_settlement_held_variable_first_replay", "test_settlement_held_variable_linear_replay",
            }),
        }
        for new, (former, count, modules) in targets.items():
            with self.subTest(shard=new):
                selected = current.pop(new)
                self.assertEqual(len(selected), count)
                self.assertEqual({case.split(".")[2] for case in selected}, modules)
                self.assertEqual(selected, [case for case in previous[former]
                                            if case.split(".")[2] in modules])
                self.assertEqual(sorted(current[former] + selected), previous[former])
                self.assertTrue(current.pop(former))
                del previous[former]
        self.assertEqual(current, previous)
        self.assertEqual(sorted(ids), sorted(case for group in part.groups_for(plan)
                         for case in part.descriptor(ids, group, plan)["selected_tests"]))

    def test_live_late_settlement_transfers_only_complete_c_modules_to_existing_settlement(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        plan = part.LATE_SETTLEMENT_PLAN
        self.assertEqual(part.groups_for(plan), part.groups_for(part.MARGIN_PLAN))
        old = {g: part.descriptor(ids, g, part.MARGIN_PLAN)["selected_tests"] for g in part.MARGIN_GROUPS}
        current = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.MARGIN_GROUPS}
        # Only the frozen measured roster moved in this historical plan.
        # Future Settlement modules retain their previous owner even though
        # their names share the prefix used by the earlier alphabetic split.
        selected = [case for case in old["general-c"]
                    if case.split(".")[2] in part.LATE_SETTLEMENT_MODULES]
        future = [case for case in old["general-c"]
                  if case.split(".")[2].startswith("test_settlement_")
                  and case.split(".")[2] not in part.LATE_SETTLEMENT_MODULES]
        modules = {case.split(".")[2] for case in selected}
        self.assertEqual((len(modules), len(selected)), (17, 19))
        self.assertEqual(modules, part.LATE_SETTLEMENT_MODULES)
        self.assertEqual(set(selected), {case for case in ids if case.split(".")[2] in modules})
        old["general-c"] = [case for case in old["general-c"] if case not in selected]
        old["general-settlement"] = sorted(old["general-settlement"] + selected)
        self.assertEqual(current, old)
        self.assertTrue(all(case in current["general-c"] for case in future))
        for module in ("test_settlement_point_decode", "test_settlement_z_future"):
            case = "hia.tests." + module + ".Example.test_native"
            self.assertEqual(part.group_for(case, part.MARGIN_PLAN), "general-c")
            self.assertEqual(part.group_for(case, plan), "general-c")
        self.assertTrue(any(".test_task_archive_" in case for case in current["general-c"]))
        self.assertTrue(any(".test_sha256_words." in case for case in current["general-c"]))

        self._verify_live_da_cell_content_transfers_only_six_whole_measured_modules()

    def _verify_live_da_cell_content_transfers_only_six_whole_measured_modules(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        plan = part.DA_CELL_CONTENT_PLAN  # Replay the prior exact split unchanged.
        self.assertEqual(part.groups_for(plan), part.groups_for(part.LATE_SETTLEMENT_PLAN))
        old = {g: part.descriptor(ids, g, part.LATE_SETTLEMENT_PLAN)["selected_tests"]
               for g in part.MARGIN_GROUPS}
        now = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.MARGIN_GROUPS}
        donor, receiver = "general-da-cell", "general-da-cell-cache"
        moved = [case for case in ids if case.split(".")[2] in part.DA_CELL_CONTENT_MODULES]
        self.assertEqual((len(moved), len({case.split(".")[2] for case in moved})), (6, 6))
        self.assertEqual(set(moved), set(old[donor]) - set(now[donor]))
        self.assertEqual(set(moved), set(now[receiver]) - set(old[receiver]))
        old[donor] = [case for case in old[donor] if case not in moved]
        old[receiver] = sorted(old[receiver] + moved)
        self.assertEqual(now, old)
        self.assertTrue(any(".test_da_cell_sealed_member_copy." in case for case in now[donor]))
        self.assertEqual(sorted(ids), sorted(case for tests in now.values() for case in tests))

        self._verify_live_sqlite_held_disjoint_exact_inventory(ids, root)

    def _verify_live_sqlite_held_disjoint_exact_inventory(self, ids, root):
        plan = part.SQLITE_HELD_NODE_PLAN  # Retain the previous exact split.
        prior = part.DA_CELL_CONTENT_PLAN
        donor, held = part.RELEASE_SQLITE_SHARD, part.SQLITE_HELD_NODE_SHARD
        old = {g: part.descriptor(ids, g, prior)["selected_tests"] for g in part.groups_for(prior)}
        new = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.groups_for(plan)}
        self.assertEqual(new[held], [SQLITE_HELD_ID])
        self.assertEqual(len(old[donor]) - len(new[donor]), 1)
        self.assertEqual(set(new), set(old) | {held})
        self.assertEqual(part.descriptor(ids, "all", prior)["discovered_sha256"],
                         part.descriptor(ids, "all", plan)["discovered_sha256"])
        all_selected = [test for selected in new.values() for test in selected]
        self.assertEqual(len(all_selected), len(set(all_selected)))
        self.assertEqual(sorted(all_selected), sorted(ids))
        self.assertEqual(part.group_for("hia.tests.test_sqlite_node_lock_handoff_future.Example.test_original", plan),
                         donor)
        old[donor].remove(SQLITE_HELD_ID)
        old[held] = [SQLITE_HELD_ID]
        self.assertEqual(new, old)

    def test_live_sqlite_cold_node_moves_only_the_two_distinct_cold_overlays(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        previous = part.FINALITY_MARGIN_PLAN
        plan = part.SQLITE_COLD_NODE_PLAN
        donor, held, cold = part.RELEASE_SQLITE_SHARD, part.SQLITE_HELD_NODE_SHARD, part.SQLITE_COLD_NODE_SHARD
        old = {g: part.descriptor(ids, g, previous)["selected_tests"] for g in part.groups_for(previous)}
        current = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.groups_for(plan)}
        moved = [case for case in ids if case.split(".")[2] in part.SQLITE_COLD_NODE_MODULES]
        self.assertEqual(sorted(moved), COLD_NODE_IDS[-2:])
        self.assertTrue(set(moved) <= set(old[donor]))
        self.assertEqual(current[held], [SQLITE_HELD_ID])
        self.assertEqual(ci.qualify.rust_oracle_names(cold), ci.qualify.RUST_ORACLES)
        self.assertNotIn(cold, part.SHA_WORD_GROUPS)
        old[donor] = sorted(set(old[donor]) - set(moved))
        old[cold] = sorted(moved)
        # The current plan also assigns the newly added complete evidence owner.
        evidence = [case for case in ids if case.split(".")[2] == part.MODEL_EVIDENCE_ADMISSION_MODULE]
        self.assertEqual(len(evidence), 1)
        contribution = [case for case in ids if case.split(".")[2] in part.MODEL_CONTRIBUTION_MODULES]
        self.assertEqual(sorted(contribution), sorted([
            "hia.tests.test_model_contribution_owner.ModelContributionOwnerTests.test_complete_original_view_and_two_native_backends",
            "hia.tests.test_model_contribution_sha.ModelContributionSha.test_complete_native_sha_observations",
            "hia.tests.test_model_contribution_values.ModelContributionValues.test_complete_native_value_observations",
            "hia.tests.test_model_contribution_literals.ModelContributionLiterals.test_complete_native_literal_observations",
        ]))
        self.assertTrue(set(evidence + contribution) <= set(old["general-b"]))
        old["general-b"] = sorted(set(old["general-b"]) - set(evidence + contribution))
        receiver = part.MODEL_EVIDENCE_ADMISSION_SHARD
        old[receiver] = sorted(old[receiver] + evidence + contribution)
        self.assertEqual(current, old)
        self.assertEqual(sorted(case for cases in current.values() for case in cases), sorted(ids))
        self.assertEqual(part.group_for(
            "hia.tests.test_sqlite_node_metadata_future.Example.test_kept_with_donor", plan), donor)
        for module in part.SQLITE_COLD_NODE_MODULES:
            self.assertEqual(part.group_for("hia.tests." + module + ".Future.test_whole_module", plan), cold)

    def test_pq_root_split_preserves_all_78_methods_and_the_other_31_groups(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        previous, plan = part.SQLITE_COLD_NODE_PLAN, part.PQ_ROOT_PLAN
        before = {group: part.descriptor(ids, group, previous)["selected_tests"]
                  for group in part.groups_for(previous)}
        after = {group: part.descriptor(ids, group, plan)["selected_tests"]
                 for group in part.groups_for(plan)}
        modules = {
            "ml-dsa": {"test_ml_dsa", "test_ml_dsa_qualification", "test_slh_dsa_sha2_256s"},
            "pq-tuf": {"test_pq_content_checked", "test_pq_tuf", "test_pq_tuf_owner"},
            "pq-release": {"test_pq_release_owner", "test_pq_release_transition"},
            "root-v3": {"test_root_v3_owner", "test_root_v3_stream_readback",
                        "test_root_v3_revoke", "test_root_v3_policy"},
        }
        self.assertEqual(len(before), 32)
        self.assertEqual(len(after), 35)
        self.assertEqual(len(before["ml-dsa"]), 78)
        self.assertEqual({group: len(after[group]) for group in modules},
                         {"ml-dsa": 39, "pq-tuf": 19, "pq-release": 8, "root-v3": 12})
        self.assertEqual(sorted(identifier for group in modules for identifier in after[group]),
                         before["ml-dsa"])
        for group, expected_modules in modules.items():
            self.assertEqual({identifier.split(".")[2] for identifier in after[group]}, expected_modules)
            for module in expected_modules:
                self.assertEqual(part.group_for("hia.tests." + module + ".Future.test_whole_fixture", plan), group)
                future = "hia.tests." + module + "_future.Future.test_not_implicitly_moved"
                self.assertEqual(part.group_for(future, plan), part.group_for(future, previous))
        self.assertEqual({group: selected for group, selected in after.items() if group not in modules},
                         {group: selected for group, selected in before.items() if group != "ml-dsa"})
        union = [identifier for selected in after.values() for identifier in selected]
        self.assertEqual(sorted(union), sorted(ids))
        self.assertEqual(len(union), len(set(union)))
        for group in part.PQ_ROOT_RECEIVERS:
            self.assertEqual(ci.qualify.rust_oracle_names(group), ci.qualify.RUST_ORACLES)
            self.assertEqual(ci.qualify.pinned_rust_oracles(group, {}), {})
            self.assertNotIn(group, part.SHA_WORD_GROUPS)
        with self.assertRaisesRegex(ValueError, "Unknown component shard"):
            ci.qualify.rust_oracle_names("pq-release-future")

    def test_rotation_adds_exact_four_methods_to_the_unchanged_78_method_union(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        plan = part.PQ_ROTATION_PLAN
        before = {group: part.descriptor(ids, group, part.PQ_ROOT_PLAN)["selected_tests"]
                  for group in part.PQ_ROOT_GROUPS}
        after = {group: part.descriptor(ids, group, plan)["selected_tests"]
                 for group in part.PQ_ROTATION_GROUPS}
        actual = sorted(case.id() for case in part.flatten(unittest.defaultTestLoader.loadTestsFromName(
            "hia.tests.test_pq_release_rotation")))
        self.assertEqual({identifier.rsplit(".", 1)[1] for identifier in actual}, {
            "test_complete_original_rotation_and_full_8192_event_recovery",
            "test_full_state_atomicity_c_callers_and_recovered_owner_lifetimes",
            "test_actual_hia_compilation_and_strict_complete_retained_readback",
            "test_changed_sources_missing_executions_and_truncated_histories_refuse",
        })
        self.assertEqual(after[part.PQ_ROTATION_SHARD], actual)
        self.assertEqual(len(actual), 4)
        self.assertEqual((len(before), len(after)), (35, 36))
        for group, selected in before.items():
            self.assertEqual(after[group], [identifier for identifier in selected if identifier not in actual])
        families = ("ml-dsa", *part.PQ_ROTATION_RECEIVERS)
        self.assertEqual({group: len(after[group]) for group in families},
                         {"ml-dsa": 39, "pq-tuf": 19, "pq-release": 8, "root-v3": 12,
                          "pq-release-rotation": 4})
        union = [identifier for group in families for identifier in after[group]]
        self.assertEqual(len(union), len(set(union)))
        self.assertEqual(len(union), 82)
        self.assertEqual(sorted(identifier for selected in after.values() for identifier in selected), sorted(ids))
        future = "hia.tests.test_pq_release_rotation_future.Future.test_not_implicitly_moved"
        self.assertEqual(part.group_for(future, plan), part.group_for(future, part.PQ_ROOT_PLAN))
        self.assertEqual(ci.qualify.rust_oracle_names(part.PQ_ROTATION_SHARD), ci.qualify.RUST_ORACLES)
        self.assertNotIn(part.PQ_ROTATION_SHARD, part.SHA_WORD_GROUPS)
        self.assertEqual(part.descriptor(ids, part.PQ_ROTATION_SHARD, plan)["schema"], part.PQ_ROTATION_SCHEMA)


    def test_snapshot_split_moves_complete_dependency_modules_and_preserves_every_other_test(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        plan = part.source_bound_plan(root, part.SNAPSHOT_PLAN)
        before = {group: part.descriptor(ids, group, part.PQ_ROTATION_PLAN)["selected_tests"]
                  for group in part.PQ_ROTATION_GROUPS}
        after = {group: part.descriptor(ids, group, plan)["selected_tests"]
                 for group in part.SNAPSHOT_GROUPS}
        self.assertEqual(part.SNAPSHOT_MODULES, ("test_state_import_snapshot_owner",
            "test_state_import_sqlite_checked_digest", "test_state_import_sqlite_commit_ack"))
        actual = sorted(case.id() for case in part.flatten(unittest.defaultTestLoader.loadTestsFromNames(
            ["hia.tests." + module for module in part.SNAPSHOT_MODULES])))
        self.assertTrue(actual)
        self.assertEqual({identifier.split(".")[2] for identifier in actual}, set(part.SNAPSHOT_MODULES))
        self.assertEqual(after[part.SNAPSHOT_SHARD], actual)
        self.assertEqual((len(before), len(after)), (36, 37))
        for group, selected in before.items():
            self.assertEqual(after[group], [identifier for identifier in selected if identifier not in actual])
        union = [identifier for selected in after.values() for identifier in selected]
        self.assertEqual(sorted(union), sorted(ids))
        self.assertEqual(len(union), len(set(union)))
        for module in part.SNAPSHOT_MODULES:
            self.assertEqual(part.group_for(
                "hia.tests." + module + ".Future.test_required_control", plan), part.SNAPSHOT_SHARD)
        future = "hia.tests.test_state_import_snapshot_owner_future.Future.test_not_implicitly_moved"
        self.assertEqual(part.group_for(future, plan), part.group_for(future, part.PQ_ROTATION_PLAN))
        self.assertEqual(ci.qualify.rust_oracle_names(part.SNAPSHOT_SHARD), ci.qualify.RUST_ORACLES)
        self.assertNotIn(part.SNAPSHOT_SHARD, part.SHA_WORD_GROUPS)
        self.assertEqual(part.descriptor(ids, part.SNAPSHOT_SHARD, plan)["schema"], part.SNAPSHOT_SCHEMA)

    def test_pq_plan_is_selected_only_by_one_valid_tracked_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workflow = root / ".github/workflows/hia-native-migration.yml"
            workflow.parent.mkdir(parents=True)
            for plan in part.PLANS:
                workflow.write_text("" if plan == part.LEGACY_PLAN else
                                    f"{part.PLAN_TRACKED_PREFIX} {plan}\n")
                self.assertEqual(part.source_bound_plan(root, plan), plan)
                if plan != part.SNAPSHOT_PLAN:
                    with self.assertRaisesRegex(ValueError, "differs from tracked source"):
                        part.source_bound_plan(root, part.SNAPSHOT_PLAN)
            workflow.write_text(part.SNAPSHOT_TRACKED_LINE + "\n")
            for historical in part.PLANS[:-1]:
                with self.assertRaisesRegex(ValueError, "differs from tracked source"):
                    part.source_bound_plan(root, historical)
            for text in (part.SNAPSHOT_TRACKED_LINE + "\n" + part.SNAPSHOT_TRACKED_LINE + "\n",
                         part.SNAPSHOT_TRACKED_LINE + "\n" + part.PQ_ROTATION_TRACKED_LINE + "\n",
                         part.SNAPSHOT_TRACKED_LINE + "-unknown\n"):
                workflow.write_text(text)
                with self.assertRaisesRegex(ValueError, "Invalid component coverage plan"):
                    part.source_plan(root)

    def test_live_finality_margin_moves_all_and_only_whole_finality_modules(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        prior, plan = part.RUNTIME_MARGIN_PLAN, part.FINALITY_MARGIN_PLAN
        before = {g: part.descriptor(ids, g, prior)["selected_tests"] for g in part.groups_for(prior)}
        after = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.groups_for(plan)}
        donor = part.RELEASE_SQLITE_SHARD
        expected = {case for case in ids if case.split(".")[2].startswith(part.FINALITY_MODULE_PREFIX)}
        self.assertGreaterEqual(len(expected), 40)
        self.assertTrue(expected <= set(before[donor]))
        moved = [case for receiver in part.FINALITY_RECEIVERS for case in after[receiver]]
        self.assertEqual(set(moved), expected)
        self.assertEqual(len(moved), len(expected))
        before[donor] = sorted(set(before[donor]) - expected)
        self.assertTrue(any(".test_sqlite_" in case for case in before[donor]))
        self.assertTrue(any(".test_release_pq_" in case for case in before[donor]))
        self.assertEqual({g: after[g] for g in before}, before)
        self.assertEqual(sorted(case for cases in after.values() for case in cases), sorted(ids))
        grouped = {}
        for receiver in part.FINALITY_RECEIVERS:
            self.assertTrue(after[receiver])
            self.assertEqual(ci.qualify.rust_oracle_names(receiver), ci.qualify.RUST_ORACLES)
            self.assertNotIn(receiver, part.SHA_WORD_GROUPS)
            for case in after[receiver]:
                module = case.split(".")[2].removeprefix(part.FINALITY_MODULE_PREFIX)
                self.assertEqual(grouped.setdefault(module, receiver), receiver)
        self.assertEqual({m for m, g in grouped.items() if g == part.FINALITY_OWNER_SHARD},
                         part.FINALITY_OWNER_MODULES)
        self.assertEqual({m for m, g in grouped.items() if g == part.FINALITY_RAW_SHARD},
                         part.FINALITY_RAW_MODULES)
        self.assertEqual(grouped["public_raw_order"], part.FINALITY_RAW_SHARD)

    def test_runtime_margin_moves_only_complete_measured_modules(self):
        root = Path(__file__).resolve().parents[2]
        ids = [case.id() for case in part.flatten(unittest.defaultTestLoader.discover(
            str(root / "hia/tests"), pattern="test_*.py", top_level_dir=str(root)))]
        plan = part.RUNTIME_MARGIN_PLAN
        prior = part.SQLITE_HELD_NODE_PLAN
        before = {g: part.descriptor(ids, g, prior)["selected_tests"] for g in part.groups_for(prior)}
        after = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.groups_for(plan)}
        derive = [case for case in ids if case.split(".")[2] == part.DERIVE_OWNER_MODULE]
        self.assertEqual(derive, [DERIVE_OWNER_ID])
        self.assertEqual(len(after), len(before) + 3)
        resource_successors = {
            "node_resource_snapshot_fold_historical_current_v2",
            "test_node_resource_snapshot_fold_live_pair_current_v2",
            "test_node_resource_snapshot_historical_source_v2",
        }
        def original_module(identifier):
            module = identifier.split(".")[2]
            return "test_node_resource_snapshot_fold" if module in resource_successors else module
        for receiver, donor in part.RUNTIME_MARGIN_MOVES:
            # Compare historical ownership while retaining each actual current
            # identity in the complete before/after and execution inventories.
            moved = [case for case in ids if original_module(case) in part.RUNTIME_MARGIN_MODULES[receiver]]
            self.assertTrue(moved)
            self.assertEqual({original_module(case) for case in moved}, part.RUNTIME_MARGIN_MODULES[receiver])
            self.assertEqual(after[receiver], sorted(moved + (derive if receiver == part.DERIVE_OWNER_SHARD else [])))
            self.assertEqual(set(before[donor]) - set(after[donor]), set(moved))
            self.assertTrue(after[donor])
            before[donor] = [case for case in before[donor] if case not in moved]
            before[receiver] = sorted(moved)
            self.assertEqual(ci.qualify.rust_oracle_names(receiver), ci.qualify.RUST_ORACLES)
            self.assertNotIn(receiver, part.SHA_WORD_GROUPS)
            for module in part.RUNTIME_MARGIN_MODULES[receiver]:
                future = "hia.tests." + module + "_future.Example.test_original"
                self.assertEqual(part.group_for(future, plan), part.group_for(future, prior))
        self.assertTrue(all(case in before["general-state-import"] for case in derive))
        before["general-state-import"] = [case for case in before["general-state-import"] if case not in derive]
        before[part.DERIVE_OWNER_SHARD] = sorted(before[part.DERIVE_OWNER_SHARD] + derive)
        self.assertEqual(part.group_for(DERIVE_OWNER_ID, plan), part.DERIVE_OWNER_SHARD)
        self.assertEqual(part.group_for(
            "hia.tests.test_state_import_derive_owner.FutureCase.test_additional_method", plan), part.DERIVE_OWNER_SHARD)
        future_derive = "hia.tests.test_state_import_derive_owner_future.Example.test_original"
        self.assertEqual(part.group_for(future_derive, plan), part.group_for(future_derive, prior))
        root_state = [case for case in ids if case.split(".")[2] == "test_root_state_codec"]
        self.assertEqual(root_state, [
            "hia.tests.test_root_state_codec.RootStateCodecTests."
            "test_original_complete_encoding_checkpoint_and_bounded_windows"
        ])
        self.assertTrue(all(case in before["general-c"] for case in root_state))
        before["general-c"] = [case for case in before["general-c"] if case not in root_state]
        before[part.RELEASE_SQLITE_SHARD] = sorted(before[part.RELEASE_SQLITE_SHARD] + root_state)
        future_root_state = "hia.tests.test_root_state_codec_future.Example.test_original"
        self.assertEqual(part.group_for(future_root_state, plan), part.group_for(future_root_state, prior))
        binding = [case for case in ids if case.split(".")[2] == "test_task_operation_binding_v2"]
        self.assertEqual(len(binding), 3)
        self.assertTrue(all(case in before["general-c"] for case in binding))
        before["general-c"] = [case for case in before["general-c"] if case not in binding]
        before["general-settlement"] = sorted(before["general-settlement"] + binding)
        future_binding = "hia.tests.test_task_operation_binding_v2_future.Example.test_original"
        self.assertEqual(part.group_for(future_binding, plan), part.group_for(future_binding, prior))
        self.assertEqual(after, before)
        self.assertEqual(part.descriptor(ids, "all", prior)["discovered_sha256"],
                         part.descriptor(ids, "all", plan)["discovered_sha256"])
        observed = [case for group in after.values() for case in group]
        self.assertEqual(sorted(observed), sorted(ids))
        self.assertEqual(len(observed), len(set(observed)))

    def test_complete_derive_wrapper_requires_independent_million_reader(self):
        from hia.tests import test_state_import_derive_owner as wrapper

        # Synthetic protocol inputs only. Neither the native qualifier nor
        # the independent artifact reader executes in these wrapper controls.
        qualifier = {
            "synthetic_protocol_fixture_not_native_evidence": True,
            "status": "PASS", "primary_error": None, "source_after": {"status": "PASS"},
            "controls_total": 11, "oracle_cases": [None] * 94, "protocol_max_entries": 1_000_000,
            "controls": [{"name": "actual-million-canonical-operations-limit-plus-one-and-unchanged",
                          "target_rows": 1_000_000, "derived_operations": 1_000_000,
                          "overbound_operations": 1_000_001, "unchanged_operations": 0,
                          "full_original_digests": True, "complete_metadata_and_roots": True,
                          "child_budget_seconds": 240}],
            "source_finality_verified": False, "verified_source_checkpoint_issued": False,
            "application_root_recomputed": False, "original_authenticated_derive_success_claimed": False,
            "canonical_derived_data_only": True,
        }
        reader = {
            "synthetic_protocol_fixture_not_native_evidence": True,
            "schema": "trnm.state-import-derive-independent-artifact-reader.v1",
            "status": "PASS", "profile": "complete-million", "actual_commands_scanned": 1_000_033,
            "actual_complete_target_row_inputs_compared": 1_000_000, "actual_append_responses_checked": 1_000_000,
            "actual_original_operation_digests_recomputed": 1_000_000, "final_objects": 0, "final_blocks": 0,
            "native_child_budget_seconds": 240, "full_original_root_builder_calls": 2,
            "artifact_before_after_equal": True, "all_native_response_fields_checked": True,
            "overbound_objects_and_blocks_unchanged": True, "input_groups_released_before_clone_read": True,
            "fixture_root_mapping_only": True, "source_finality_verified": False, "verified_context_issued": False,
            "application_root_recomputed": False, "original_authenticated_derive_success_claimed": False,
        }
        for mode in ("complete", "qualifier-failure", "reader-failure", "partial-reader"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix="synthetic derive wrapper ") as tmp:
                output, calls = Path(tmp) / "qualification", []

                def run_qualifier(path):
                    self.assertEqual(path, output)
                    output.mkdir()
                    calls.append("qualifier")
                    value = copy.deepcopy(qualifier)
                    if mode == "qualifier-failure":
                        value["status"] = "FAIL"
                    return value

                def run_reader(command, *, stdout, stderr, check):
                    self.assertEqual(calls, ["qualifier"])
                    script = Path(wrapper.__file__).resolve().parents[1] / "platform/state_import_derive/artifact_reader.py"
                    self.assertEqual(command, [wrapper.sys.executable, "-B", str(script), "--root", str(output),
                                               "--output", str(output / "independent-reader.json")])
                    self.assertIs(check, False)
                    calls.append("reader")
                    stdout.write(b"synthetic reader protocol stdout\n")
                    stderr.write(b"synthetic reader protocol stderr\n")
                    if mode != "reader-failure":
                        value = dict(reader)
                        if mode == "partial-reader":
                            value["profile"] = "development-math"
                            value["actual_original_operation_digests_recomputed"] = 3
                        (output / "independent-reader.json").write_text(json.dumps(value))
                    return wrapper.subprocess.CompletedProcess(command, 17 if mode == "reader-failure" else 0)

                with mock.patch.dict(wrapper.os.environ, {"TRNM_HIA_STATE_IMPORT_DERIVE_OUTPUT": str(output)}), \
                        mock.patch.object(wrapper, "qualify", side_effect=run_qualifier), \
                        mock.patch.object(wrapper.subprocess, "run", side_effect=run_reader):
                    case = wrapper.StateImportDeriveOwner()
                    if mode == "complete":
                        case.test_complete_original_derive_million_custody_and_kernel_failure()
                    else:
                        with self.assertRaises(AssertionError):
                            case.test_complete_original_derive_million_custody_and_kernel_failure()
                if mode == "qualifier-failure":
                    self.assertEqual(calls, ["qualifier"])
                    self.assertFalse((output / "independent-reader-process.json").exists())
                else:
                    self.assertEqual(calls, ["qualifier", "reader"])
                    result = json.loads((output / "independent-reader-process.json").read_bytes())
                    self.assertEqual(result["returncode"], 17 if mode == "reader-failure" else 0)
                    self.assertEqual((output / "independent-reader.stdout.raw").read_bytes(), b"synthetic reader protocol stdout\n")
                    self.assertEqual((output / "independent-reader.stderr.raw").read_bytes(), b"synthetic reader protocol stderr\n")
                    if mode == "reader-failure":
                        self.assertFalse((output / "independent-reader.json").exists())

    def test_complete_ml_dsa_and_its_integrity_roster_have_one_explicit_partition(self):
        for identifier in ("hia.tests.test_ml_dsa.MlDsaNativeTests.test_verify",
                           "hia.tests.test_ml_dsa_qualification.MlDsaIntegrity.test_source",
                           "hia.tests.test_slh_dsa_sha2_256s.SlhDsaSha2256sTests.test_original_evp_complete_signature_and_all_native_stages",
                           "hia.tests.test_slh_dsa_sha2_256s.SlhDsaSha2256sTests.test_provider_binding_refuses_missing_changed_and_redirected_inputs",
                           "hia.tests.test_root_v3_owner.RootV3Owner.test_actual_dual_family_verification_private_budget_and_kernel_refusals",
                           "hia.tests.test_root_v3_revoke.RootV3Revoke.test_original_revoke_actual_quorum_retained_intents_and_atomic_refusal",
                           "hia.tests.test_root_v3_policy.RootV3Policy.test_original_all_successor_policies_shared_budget_and_atomic_commit"):
            self.assertEqual(part.group_for(identifier), "ml-dsa")
            self.assertEqual(part.group_for(identifier, part.RUNTIME_MARGIN_PLAN), "ml-dsa")
        self.assertEqual(part.group_for("hia.tests.test_ml_dsa_poly.PolyTests.test_vectors"), "crypto-types")
        self.assertEqual(part.descriptor(IDS, "ml-dsa")["selected_tests"], [IDS[-2]])
        self.assertEqual(ci.qualify.rust_oracle_names("general"), ci.qualify.RUST_ORACLES)
        for group in ("all", "ml-dsa"):
            self.assertEqual(ci.qualify.rust_oracle_names(group), (*ci.qualify.RUST_ORACLES, ci.qualify.ML_DSA_ORACLE))
        workflow = (Path(__file__).resolve().parents[2] / ".github/workflows/hia-native-migration.yml").read_text()
        body = workflow.split("  native-components-ml-dsa:\n", 1)[1].split("\n  native-", 1)[0]
        for line in (
            "          TRNM_HIA_SLH_PROVIDER_ENVIRONMENT: ${{ runner.temp }}/hia-ml-dsa/provider.env\n",
            "          TRNM_HIA_SLH_PROVIDER_RECEIPT: ${{ runner.temp }}/hia-ml-dsa/provider-receipts/pq-provider/provider.json\n",
        ):
            self.assertEqual(body.count(line), 1)
            self.assertEqual(workflow.count(line), 1)
            self.assertLess(body.index("bash scripts/ci/prepare_pq_provider.sh"), body.index(line))
            self.assertLess(body.index(line), body.index("--shard ml-dsa --output"))
        self.assertIn("    timeout-minutes: 20\n", body)
        self.assertNotIn("continue-on-error:", body)
        self.assertNotIn("TRNM_HIA_ROOT_V3_", body)
        self.assertIn("python3 -B hia/tools/qualify_ml_dsa.py run", body)
        self.assertIn("python3 -B hia/tools/qualify_ml_dsa.py readback", body)
        body = workflow.split("  native-components-root-v3:\n", 1)[1].split("\n  native-", 1)[0]
        required = (
            "          TRNM_HIA_SLH_PROVIDER_ENVIRONMENT: ${{ runner.temp }}/hia-root-v3-provider/provider.env\n",
            "          TRNM_HIA_SLH_PROVIDER_RECEIPT: ${{ runner.temp }}/hia-root-v3-provider/provider-receipts/pq-provider/provider.json\n",
            "          TRNM_HIA_ROOT_V3_OUTPUT: ${{ runner.temp }}/hia-root-v3-owner\n",
            "          TRNM_HIA_ROOT_V3_STATE_OUTPUT: ${{ runner.temp }}/hia-root-v3-state\n",
            "          TRNM_HIA_ROOT_V3_NORMAL_OUTPUT: ${{ runner.temp }}/hia-root-v3-normal\n",
            "          TRNM_HIA_ROOT_V3_REVOKE_OUTPUT: ${{ runner.temp }}/hia-root-v3-revoke\n",
            "          TRNM_HIA_ROOT_V3_POLICY_OUTPUT: ${{ runner.temp }}/hia-root-v3-policy\n",
        )
        for line in required:
            self.assertEqual(body.count(line), 1)
            self.assertEqual(workflow.count(line), 1)
            self.assertLess(body.index("bash scripts/ci/prepare_pq_provider.sh"), body.index(line))
            self.assertLess(body.index(line), body.index("--shard root-v3 --output"))
        self.assertIn("    timeout-minutes: 20\n", body)
        self.assertNotIn("continue-on-error:", body)
        self.assertIn('for tool in strace as readelf objcopy nm; do command -v "$tool" >/dev/null; done', body)
        root_upload = body.split("      - name: Retain complete RootV3 owner observations\n", 1)[1]
        self.assertIn("        if: always()\n", root_upload)
        self.assertIn("          name: hia-root-v3-owner-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n", root_upload)
        self.assertIn("            ${{ runner.temp }}/hia-root-v3-owner/\n", root_upload)
        self.assertIn("            !${{ runner.temp }}/hia-root-v3-owner/qualification/original-build/target/**\n", root_upload)
        self.assertIn("          if-no-files-found: error\n", root_upload)
        for label, suffix in (("RootState bootstrap", "state"),
                              ("RootState Normal", "normal"),
                              ("RootState Revoke", "revoke"),
                              ("RootState successor-policy", "policy")):
            upload = body.split(f"      - name: Retain complete {label} observations\n", 1)[1]
            upload = upload.split("\n      - name:", 1)[0]
            self.assertIn("        if: always()\n", upload)
            self.assertIn(f"          name: hia-root-v3-{suffix}-" +
                          "${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n", upload)
            self.assertIn("            ${{ runner.temp }}/hia-root-v3-" + suffix + "/\n", upload)
            self.assertIn("            !${{ runner.temp }}/hia-root-v3-" + suffix +
                          "/qualification/original-build/target/**\n", upload)
            self.assertIn("          if-no-files-found: error\n", upload)

    def test_ml_dsa_explicit_pin_reads_actual_binary_and_rejects_missing_or_changed_bytes(self):
        self.assertEqual(ci.qualify.pinned_rust_oracles("general", {}), {})
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "original-reference"
            raw = b"actual private reader fixture, not a cryptographic implementation"
            binary.write_bytes(raw)
            key = ci.qualify.ML_DSA_ORACLE
            env = {key: str(binary), key + "_SHA256": hashlib.sha256(raw).hexdigest()}
            self.assertEqual(ci.qualify.pinned_rust_oracles("ml-dsa", env), {key: env[key + "_SHA256"]})
            for wrong in ({}, {key: str(binary)}, {key + "_SHA256": env[key + "_SHA256"]},
                          {**env, key + "_SHA256": "0" * 64}, {**env, key + "_SHA256": True}):
                with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                    ci.qualify.pinned_rust_oracles("ml-dsa", wrong)
            binary.write_bytes(raw + b"changed")
            with self.assertRaisesRegex(ValueError, "differs"):
                ci.qualify.pinned_rust_oracles("ml-dsa", env)
            binary.unlink()
            target = Path(tmp) / "target"
            target.write_bytes(raw)
            binary.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "Linked"):
                ci.qualify.pinned_rust_oracles("ml-dsa", env)

    def test_actual_start_finish_rosters_cannot_be_inferred_from_count(self):
        baseline = complete_report("general")["test_partition"]
        variants = []
        for key in ("started_tests", "finished_tests"):
            for names in ([], [IDS[0], IDS[0]], [IDS[0], IDS[2]], [False, IDS[1]]):
                wrong = copy.deepcopy(baseline)
                wrong[key] = names
                variants.append(wrong)
        for key, value in (("all_selected_completed", 1), ("selected_sha256", "0" * 64),
                           ("discovered_tests", IDS[:2]), ("group", "all")):
            wrong = copy.deepcopy(baseline)
            wrong[key] = value
            variants.append(wrong)
        for wrong in variants:
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                part.validate_completion(wrong, IDS, "general", 2)
        for count in (True, 2.0, 1, 3):
            with self.subTest(count=count), self.assertRaises(ValueError):
                part.validate_completion(baseline, IDS, "general", count)

    def test_actual_lineage_has_no_partial_or_numeric_coercion(self):
        self.assertIsNone(part.lineage({}))
        self.assertEqual(part.lineage({"TRNM_EXPECTED_SOURCE_SHA": "a" * 40,
                                      "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1"}),
                         LINEAGE)
        for env in ({}, {"GITHUB_RUN_ID": "42"},
                    {"TRNM_EXPECTED_SOURCE_SHA": "a" * 40,
                     "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1.0"},
                    {"TRNM_EXPECTED_SOURCE_SHA": "a" * 40,
                     "GITHUB_RUN_ID": "0", "GITHUB_RUN_ATTEMPT": "1"}):
            with self.subTest(env=env), self.assertRaises(ValueError):
                part.lineage(env, required=True)
        for field, value in (("attempt", True), ("attempt", 1.0), ("run_id", 42),
                              ("git_head", "A" * 40)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                part.validate_lineage({**LINEAGE, field: value})


class ComponentReadback(unittest.TestCase):
    def validate(self, value):
        return ci.validate_report(value, "general", LINEAGE, SOURCES, IDS, COMPILER)

    def test_report_rejects_source_run_status_skips_and_scope_mutants(self):
        good = complete_report("general")
        self.assertEqual(self.validate(good), IDS[:2])
        variants = []
        for field, value in (("status", "PASS_WITH_SKIPS"), ("working_tree_dirty", 0),
                              ("source_unchanged_during_tests", 1),
                              ("independent_rust_oracles_required", False),
                              ("whole_chain_native", True), ("old_stack_can_be_removed", True),
                              ("production_activation", True), ("builds", []),
                              ("rust_oracles", {}), ("source_inputs", {}),
                              ("retained_compiler_binding_sha256", "0" * 64)):
            variants.append({**copy.deepcopy(good), field: value})
        for field, value in (("attempt", 2), ("run_id", "43"), ("git_head", "f" * 40)):
            wrong = copy.deepcopy(good)
            wrong["lineage"][field] = value
            variants.append(wrong)
        for field, value in (("run", 2.0), ("run", True), ("failures", ["actual failure"]),
                              ("errors", ["actual error"]), ("skipped", ["actual skip"])):
            wrong = copy.deepcopy(good)
            wrong["tests"][field] = value
            variants.append(wrong)
        wrong = copy.deepcopy(good)
        wrong["builds"][0]["compiler_sha256"] = "0" * 64
        variants.append(wrong)
        for wrong in variants:
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                self.validate(wrong)

    def test_live_reader_rejects_missing_or_changed_oracle_executable_fences(self):
        good = complete_report("general")
        def check(report):
            return ci.validate_report(report, "general", LINEAGE, SOURCES, IDS, COMPILER,
                                      require_oracle_fence=True)
        self.assertEqual(check(good), IDS[:2])
        for key, value in (
            ("schema", "trnm.hia.native-qualification.v1"), ("rust_oracles_before", {}),
            ("rust_oracles_unchanged", 1), ("rust_oracle_measurement_failure", "missing file"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check({**good, key: value})
        wrong = copy.deepcopy(good)
        wrong["rust_oracles_before"][ci.qualify.RUST_ORACLES[0]]["executable_sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "oracle executable fence"):
            check(wrong)

    def test_actual_oracle_snapshot_records_executed_file_and_atomic_same_byte_replacement(self):
        key = ci.qualify.RUST_ORACLES[0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "oracle"
            script = b"#!/bin/sh\nprintf 'original'"
            path.write_bytes(script)
            path.chmod(0o700)
            env = {key: str(path)}
            before = ci.qualify.oracle_snapshot("general", env)
            self.assertEqual(subprocess.check_output([str(path)]), b"original")
            self.assertEqual(ci.qualify.oracle_snapshot("general", env), before)
            replacement = Path(tmp) / "replacement"
            replacement.write_bytes(script)
            replacement.chmod(0o700)
            replacement.replace(path)
            after = ci.qualify.oracle_snapshot("general", env)
            self.assertEqual(ci.qualify.oracle_records(before), ci.qualify.oracle_records(after))
            self.assertNotEqual(before, after)
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                ci.qualify.oracle_snapshot("general", env)

    def test_every_actual_job_must_succeed_including_the_new_partition(self):
        environ = {"TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT": "success"
                   for group in part.GROUPS}
        ci.validate_job_results(environ)
        for key in environ:
            for status in (None, "failure", "cancelled", "skipped", True, "PASS"):
                changed = {**environ, key: status}
                with self.subTest(key=key, status=status), self.assertRaises(ValueError):
                    ci.validate_job_results(changed)
            missing = {name: value for name, value in environ.items() if name != key}
            with self.assertRaises(ValueError):
                ci.validate_job_results(missing)

    def test_ml_dsa_cannot_omit_or_substitute_the_actual_original_adapter(self):
        good = complete_report("ml-dsa")
        def validate(value):
            return ci.validate_report(value, "ml-dsa", LINEAGE, SOURCES, IDS, COMPILER)
        self.assertEqual(validate(good), [IDS[-2]])
        variants = []
        wrong = copy.deepcopy(good)
        del wrong["rust_oracles"][ci.qualify.ML_DSA_ORACLE]
        variants.append(wrong)
        for key, value in (("pinned_rust_oracles", {}), ("pinned_rust_oracles_unchanged", False),
                           ("pinned_rust_oracles_unchanged", 1),
                           ("pinned_rust_oracles", {ci.qualify.ML_DSA_ORACLE: "0" * 64})):
            variants.append({**copy.deepcopy(good), key: value})
        for wrong in variants:
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                validate(wrong)

    def test_duplicate_and_nonfinite_json_are_refused(self):
        for raw in ('{"a":1,"a":2}', '{"nested":{"x":1,"x":1}}',
                    '{"value":NaN}', '{"value":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                ci.decode(raw)

    def test_complete_raw_summary_cannot_be_missing_changed_or_skipped(self):
        value = complete_report("general")
        raw = log_for(value)
        ci.verify_log(raw, value)
        variants = [b"", raw.replace(b"Ran 2 tests", b"Ran 1 tests"),
                    raw.replace(b"\nOK\n", b"\nOK (skipped=1)\n"),
                    raw.replace(b"\nOK\n", b"\nFAILED (errors=1)\n"),
                    raw.replace(b'"tests": 2', b'"tests": 2.0'),
                    raw.replace(b'"skipped": 0', b'"skipped": false'),
                    raw.replace(b'"shard": "general"', b'"shard": "state-root"'),
                    raw + raw.splitlines()[-1] + b"\n"]
        for changed in variants:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                ci.verify_log(changed, value)

    def make_bundle(self, root, group, plan=part.LEGACY_PLAN):
        directory = root / group
        value = complete_report(group, plan)
        source = {"schema": "trnm-ci-source-v1", "kind": "head", "candidate": "a" * 40,
                  "tested_commit": "a" * 40, "base": None, "prospective_merge": None,
                  "tested_tree": "f" * 40, "tracked_worktree_verified": True,
                  "tests_executed_by_identity_check": False,
                  "tracked_entries": 3, "tracked_bytes": 99}
        files = {
            "hia-observations/source.json": json.dumps(source).encode(),
            "hia-observations/source-after.json": json.dumps(source).encode(),
            "hia-observations/qualification.json": json.dumps(value).encode(),
            "hia-observations/qualification.log": log_for(value),
            "hia-bootstrap/bootstrap.json": json.dumps({
                "status": "PASS", "compiler_sha256": COMPILER["compiler_sha256"],
                "compiler": "/tmp/fixture-compiler"}).encode(),
            "original-rust-build.jsonl": b'{"fixture":true}\n',
        }
        if group in part.SHA_WORD_GROUPS:
            captures = word_fixture.fixture()[0]
            files["hia-observations/qualification.log"] = (
                captures.pop("hia-observations/qualification.log") + log_for(value))
            files.update(captures)
        for name, raw in files.items():
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        return directory

    def test_all_complete_artifacts_cover_full_roster_and_keep_scope_finite(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundles = {group: self.make_bundle(Path(tmp), group) for group in part.GROUPS}
            result = ci.verify_all(bundles, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
            self.assertIs(result["complete_disjoint_coverage"], True)
            self.assertEqual(result["tests"], len(IDS))
            self.assertIs(result["actual_runtime_reexecuted"], False)
            self.assertIs(result["old_stack_can_be_removed"], False)
            with self.assertRaises(ValueError):
                ci.verify_all({"general": bundles["general"]}, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
            for missing in part.GROUPS:
                with self.subTest(missing=missing), self.assertRaises(ValueError):
                    ci.verify_all({key: value for key, value in bundles.items() if key != missing},
                                  LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
            with self.assertRaises(ValueError):
                ci.verify_all({**bundles, "crypto-types": bundles["general"]},
                              LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)

    def test_six_downloaded_zip_fixtures_reject_missing_overlapping_or_failed_research(self):
        # Real ZIP/regular-file transport around explicit semantic reader
        # fixtures. This is not evidence of actual component native execution.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            originals = {group: self.make_bundle(root / "producer", group) for group in part.GROUPS}
            bundles = {}
            for group, directory in originals.items():
                archive = root / (group + ".zip")
                with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as stream:
                    for path in sorted(directory.rglob("*")):
                        if path.is_file():
                            stream.write(path, path.relative_to(directory).as_posix())
                destination = root / "download" / group
                with zipfile.ZipFile(archive) as stream:
                    self.assertEqual(set(stream.namelist()), ci.artifact_files(group))
                    stream.extractall(destination)
                bundles[group] = destination
            result = ci.verify_all(bundles, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
            self.assertEqual(set(result["partitions"]), set(part.GROUPS))
            with self.assertRaisesRegex(ValueError, "Exactly all component partitions"):
                ci.verify_all({group: value for group, value in bundles.items() if group != "research"},
                              LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
            path = bundles["research"] / "hia-observations/qualification.json"
            baseline = path.read_bytes()
            good = json.loads(baseline)
            variants = []
            for names in ([IDS[0], IDS[5]], [IDS[4], IDS[4]], [IDS[4]]):
                wrong = copy.deepcopy(good)
                wrong["test_partition"].update(selected_tests=names, selected_sha256=part.object_hash(names),
                                                started_tests=names, finished_tests=names)
                wrong["tests"]["run"] = len(names)
                variants.append((wrong, "Discovered or selected component roster differs"))
            wrong = copy.deepcopy(good)
            wrong["status"] = "FAIL"
            variants.append((wrong, "Component execution did not finish"))
            wrong = copy.deepcopy(good)
            wrong["tests"]["failures"] = [[IDS[4], "retained actual failure"]]
            variants.append((wrong, "Failed or skipped component tests"))
            for value, reason in variants:
                path.write_text(json.dumps(value))
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    ci.verify_all(bundles, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
                path.write_bytes(baseline)

    def test_live_readback_rejects_legacy_or_mixed_source_even_with_six_good_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = {g:self.make_bundle(root / "legacy",g) for g in part.GROUPS}
            live = {g:self.make_bundle(root / "live",g,part.SPLIT_PLAN) for g in part.SPLIT_GROUPS}
            result = ci.verify_all(live, LINEAGE, SOURCES, SPLIT_IDS, COMPILER, "f" * 40, part.SPLIT_PLAN)
            self.assertEqual(result["schema"], ci.SPLIT_SCHEMA)
            self.assertEqual(result["tests"],len(SPLIT_IDS))
            self.assertEqual(ci.verify_all(legacy, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40,
                                           part.LEGACY_PLAN)["schema"], ci.SCHEMA)
            for bad in (legacy, {**live, "state-root": legacy["state-root"]},
                        {**live, "bench": live["general"]}):
                with self.assertRaises(ValueError):
                    ci.verify_all(bad, LINEAGE, SOURCES, SPLIT_IDS, COMPILER, "f" * 40, part.SPLIT_PLAN)
            env = {"TRNM_COMPONENT_" + g.upper().replace("-","_") + "_RESULT":"success" for g in part.GROUPS}
            with self.assertRaisesRegex(ValueError, "must succeed: bench"):
                ci.validate_job_results(env, part.SPLIT_PLAN)
            for result in ("cancelled", "skipped", "failure"):
                with self.assertRaisesRegex(ValueError, "must succeed: bench"):
                    ci.validate_job_results({**env,"TRNM_COMPONENT_BENCH_RESULT":result},part.SPLIT_PLAN)
            ci.validate_job_results({**env,"TRNM_COMPONENT_BENCH_RESULT":"success"},part.SPLIT_PLAN)
            for name, value in (("lineage", {**LINEAGE,"attempt":2}),
                                ("tests", {"run":2,"failures":[],"errors":[],"skipped":[BENCH_IDS[0]]})):
                bad = complete_report("bench", part.SPLIT_PLAN)
                bad[name]=value
                with self.assertRaises(ValueError):
                    ci.validate_report(bad, "bench", LINEAGE, SOURCES, SPLIT_IDS, COMPILER, part.SPLIT_PLAN)

    def test_live_general_splits_whole_modules_and_unchanged_non_general_ids(self):
        root = Path(__file__).resolve().parents[2]
        suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(suite)]
        old = {g: part.descriptor(ids, g, part.SPLIT_PLAN)["selected_tests"]
               for g in part.SPLIT_GROUPS}
        current = {g: part.descriptor(ids, g, part.GENERAL_PLAN)["selected_tests"]
                   for g in part.GENERAL_GROUPS}
        self.assertEqual(sorted(old["general"]),
                         sorted(i for g in part.GENERAL_SHARDS for i in current[g]))
        self.assertEqual(sorted(ids), sorted(i for selected in current.values() for i in selected))
        for group in set(part.SPLIT_GROUPS) - {"general"}:
            self.assertEqual(old[group], current[group])
        for group, modules in {
            "general-a": ("test_control_guard", "test_cell_release_snapshot_content_equality"),
            "general-b": ("test_control_plane", "test_escrow", "test_governance", "test_peer_lease",
                          "test_peer_payload_ack", "test_integer_model_sealed_descriptor",
                          "test_release_file_descriptor"),
            "general-c": ("test_sha256_words", "test_task_metadata_initializer",
                          "test_release_pq_bundle_checkpoint", "test_worker_audit_sealed_query"),
        }.items():
            for module in modules:
                self.assertIn(module, {i.split(".")[2] for i in current[group]})
        for module in {i.split(".")[2] for i in ids}:
            self.assertEqual(len({part.group_for(i, part.GENERAL_PLAN)
                                  for i in ids if i.split(".")[2] == module}), 1)

    def test_nine_way_readback_requires_actual_lane_and_word_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = part.GENERAL_PLAN
            bundles = {g: self.make_bundle(root / "current", g, plan) for g in part.GENERAL_GROUPS}
            result = ci.verify_all(bundles, LINEAGE, SOURCES, GENERAL_IDS, COMPILER, "f" * 40, plan)
            self.assertEqual(result["schema"], ci.GENERAL_SCHEMA)
            self.assertEqual(result["tests"], len(GENERAL_IDS))
            word_evidence = "sha256_word_evidence"
            self.assertIsNone(result["partitions"]["general-a"][word_evidence])
            self.assertIsNone(result["partitions"]["general-b"][word_evidence])
            self.assertIsNotNone(result["partitions"]["general-c"][word_evidence])
            old_general = self.make_bundle(root / "historical", "general", part.SPLIT_PLAN)
            for bad in ({g: d for g, d in bundles.items() if g != "general-c"},
                        {**bundles, "general-c": old_general},
                        {**bundles, "general-b": bundles["general-a"]},
                        {**bundles, "general": old_general}):
                with self.assertRaises(ValueError):
                    ci.verify_all(bad, LINEAGE, SOURCES, GENERAL_IDS, COMPILER, "f" * 40, plan)
            env = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                   for g in part.GENERAL_GROUPS}
            ci.validate_job_results(env, plan)
            for result in ("cancelled", "skipped", "failure"):
                with self.assertRaisesRegex(ValueError, "must succeed: general-b"):
                    ci.validate_job_results({**env, "TRNM_COMPONENT_GENERAL_B_RESULT": result}, plan)

    def test_settlement_split_reassigns_only_whole_costed_c_modules(self):
        root = Path(__file__).resolve().parents[2]
        raw_suite = unittest.defaultTestLoader.discover(str(root / "hia/tests"),
                    pattern="test_*.py", top_level_dir=str(root))
        ids = [case.id() for case in part.flatten(raw_suite)]
        old = {g: part.descriptor(ids, g, part.GENERAL_PLAN)["selected_tests"] for g in part.GENERAL_GROUPS}
        plan = part.SETTLEMENT_PLAN
        new = {g: part.descriptor(ids, g, plan)["selected_tests"] for g in part.SETTLEMENT_GROUPS}
        moved = new["general-settlement"]
        # The historical plan's tracked cutoff still governs new Settlement
        # modules. Read the actual old C inventory, not the launch-day roster.
        expected_settlement = sorted(x for x in old["general-c"]
                                     if x.split(".")[2].startswith("test_settlement_")
                                     and x.split(".")[2] <= "test_settlement_held_variable_stream_replay")
        self.assertEqual(moved, expected_settlement)
        self.assertTrue({
            "test_settlement_checksum_journal_read", "test_settlement_command_journal_read",
            "test_settlement_execution_context", "test_settlement_execution_journal_read",
            "test_settlement_first_native_replay", "test_settlement_held_first_replay",
            "test_settlement_held_same_block_replay", "test_settlement_held_state_shape",
            "test_settlement_held_variable_first_replay", "test_settlement_held_variable_pair_replay",
            "test_settlement_held_variable_settle_replay", "test_settlement_held_variable_stream_replay"}
            <= {x.split(".")[2] for x in moved})
        self.assertEqual(sorted(ids), sorted(i for selected in new.values() for i in selected))
        self.assertEqual(sorted(old["general-c"]), sorted(new["general-c"] + moved))
        self.assertFalse(set(new["general-c"]) & set(moved))
        for group in set(old) - {"general-c"}:
            self.assertEqual(old[group], new[group])
        for module in {i.split(".")[2] for i in ids}:
            self.assertEqual(len({part.group_for(i, plan) for i in ids if i.split(".")[2] == module}), 1)
        c_modules = {x.split(".")[2] for x in new["general-c"]}
        self.assertTrue({"test_sha256_word_evidence", "test_task_metadata_initializer",
                         "test_settlement_read_only_uri"} <= c_modules)
        from hia.tools import qualify
        self.assertEqual(qualify.rust_oracle_names("general-c"), qualify.rust_oracle_names("general-settlement"))
        live = part.STATE_IMPORT_PLAN
        final = {g: part.descriptor(ids, g, live)["selected_tests"] for g in part.STATE_IMPORT_GROUPS}
        picked = final["general-state-import"]
        self.assertTrue(picked)
        self.assertEqual(picked, sorted(x for x in ids if x.split(".")[2].startswith("test_state_import_")))
        self.assertEqual(sorted(ids), sorted(x for group in final.values() for x in group))
        self.assertEqual(sorted(final["general-c"] + picked), new["general-c"])
        for group in set(new) - {"general-c"}:
            self.assertEqual(new[group], final[group])
        for module in {i.split(".")[2] for i in ids}:
            self.assertEqual(len({part.group_for(i, live) for i in ids if i.split(".")[2] == module}), 1)
        final_c = {x.split(".")[2] for x in final["general-c"]}
        self.assertTrue({"test_sha256_word_evidence", "test_task_metadata_initializer",
                         "test_settlement_read_only_uri"} <= final_c)
        self.assertEqual(qualify.rust_oracle_names("general-c"), qualify.rust_oracle_names("general-state-import"))
        live_da = part.DA_PLAN
        after = {g: part.descriptor(ids, g, live_da)["selected_tests"] for g in part.DA_GROUPS}
        da_ids = after["general-da"]
        exact_da = sorted(i for i in ids if i.split(".")[2].startswith("test_da_"))
        self.assertEqual(da_ids, exact_da)
        self.assertEqual({i.split(".")[2] for i in da_ids},
                         {p.stem for p in (root / "hia/tests").glob("test_da_*.py")})
        self.assertIn("test_da_availability_certificate_verify", {i.split(".")[2] for i in da_ids})
        self.assertEqual(sorted(final["general-b"]), sorted(after["general-b"] + da_ids))
        self.assertEqual(sorted(ids), sorted(i for group in after.values() for i in group))
        self.assertEqual(len(ids), len({i for group in after.values() for i in group}))
        for group in set(final) - {"general-b"}:
            self.assertEqual(after[group], final[group])
        self.assertEqual(qualify.rust_oracle_names("general-b"), qualify.rust_oracle_names("general-da"))
        self.assertNotIn("general-da", part.SHA_WORD_GROUPS)
        current = part.WORKER_PLAN
        latest = {g: part.descriptor(ids, g, current)["selected_tests"] for g in part.WORKER_GROUPS}
        workers = latest["general-worker"]
        self.assertTrue(workers)
        self.assertEqual(workers, sorted(i for i in ids if i.split(".")[2].startswith("test_worker_")))
        self.assertEqual({i.split(".")[2] for i in workers},
                         {p.stem for p in (root / "hia/tests").glob("test_worker_*.py")})
        self.assertEqual(sorted(latest["general-c"] + workers), after["general-c"])
        self.assertEqual(sorted(i for group in latest.values() for i in group), sorted(ids))
        for group in set(after) - {"general-c"}:
            self.assertEqual(latest[group], after[group])
        self.assertEqual(qualify.rust_oracle_names("general-c"), qualify.rust_oracle_names("general-worker"))
        self.assertNotIn("general-worker", part.SHA_WORD_GROUPS)
        self.assertTrue({"test_task_metadata_initializer", "test_sha256_word_evidence"} <=
                        {i.split(".")[2] for i in latest["general-c"]})

        next_plan = part.HEAVY_COMPONENT_PLAN
        balanced = {g: part.descriptor(ids, g, next_plan)["selected_tests"]
                    for g in part.HEAVY_COMPONENT_GROUPS}
        moved = ("general-cell-model", "general-da-cell", "general-da-tensor")
        self.assertEqual(sorted(balanced["general-a"] + balanced[moved[0]]), latest["general-a"])
        self.assertEqual(sorted(balanced["general-da"] + balanced[moved[1]] + balanced[moved[2]]),
                         latest["general-da"])
        for group in set(latest) - {"general-a", "general-da"}:
            self.assertEqual(balanced[group], latest[group])
        for group in moved:
            self.assertTrue(balanced[group])
            self.assertEqual(qualify.rust_oracle_names(group), qualify.rust_oracle_names("general-da"))
            self.assertNotIn(group, part.SHA_WORD_GROUPS)
        self.assertEqual(sorted(i for group in balanced.values() for i in group), sorted(ids))

        # Traditional plans are still selected only by their own tracked
        # source, not a same-run artifact self-declaring a historical schema.
        with tempfile.TemporaryDirectory() as tmp:
            historical = Path(tmp)
            wf = historical / ".github/workflows/hia-native-migration.yml"
            wf.parent.mkdir(parents=True)
            for history in (part.LEGACY_PLAN, part.SPLIT_PLAN, part.GENERAL_PLAN,
                            part.SETTLEMENT_PLAN, part.STATE_IMPORT_PLAN, part.DA_PLAN, part.WORKER_PLAN,
                            part.HEAVY_COMPONENT_PLAN):
                line = "" if history == part.LEGACY_PLAN else f"{part.PLAN_TRACKED_PREFIX} {history}\n"
                wf.write_text(line)
                self.assertEqual(part.source_bound_plan(historical, history), history)
                if history != part.HEAVY_COMPONENT_PLAN:
                    with self.assertRaisesRegex(ValueError, "differs from tracked source"):
                        part.source_bound_plan(historical, part.HEAVY_COMPONENT_PLAN)

    def test_ten_way_readback_refuses_missing_duplicate_stale_and_nine_way_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = part.SETTLEMENT_PLAN
            bundles = {g: self.make_bundle(root / "current", g, plan) for g in part.SETTLEMENT_GROUPS}
            def verify(inputs):
                return ci.verify_all(inputs, LINEAGE, SOURCES, SETTLEMENT_IDS, COMPILER, "f" * 40, plan)
            result = verify(bundles)
            self.assertEqual((result["schema"], result["tests"]), (ci.SETTLEMENT_SCHEMA, len(SETTLEMENT_IDS)))
            self.assertIsNotNone(result["partitions"]["general-c"]["sha256_word_evidence"])
            self.assertIsNone(result["partitions"]["general-settlement"]["sha256_word_evidence"])
            old = self.make_bundle(root / "old-partition", "general-c", part.GENERAL_PLAN)
            stale = self.make_bundle(root / "stale", "general-settlement", plan)
            path = stale / "hia-observations/qualification.json"
            value = json.loads(path.read_text())
            value["lineage"]["attempt"] += 1
            path.write_text(json.dumps(value))
            repeated = self.make_bundle(root / "repeated", "general-settlement", plan)
            path = repeated / "hia-observations/qualification.json"
            value = json.loads(path.read_text())
            actual = value["test_partition"]["finished_tests"]
            self.assertEqual(len(actual), 2)
            actual[1] = actual[0]
            path.write_text(json.dumps(value))
            for inputs in ({g: p for g, p in bundles.items() if g != "general-settlement"},
                           {**bundles, "general-settlement": bundles["general-c"]},
                           {**bundles, "general-c": old},
                           {**bundles, "general-settlement": old}):
                with self.assertRaises(ValueError):
                    verify(inputs)
            with self.assertRaisesRegex(ValueError, "Different component head, run or attempt"):
                verify({**bundles, "general-settlement": stale})
            with self.assertRaisesRegex(ValueError, "Missing, repeated or unassigned actual component execution"):
                verify({**bundles, "general-settlement": repeated})
            env = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                   for g in part.SETTLEMENT_GROUPS}
            ci.validate_job_results(env, plan)
            key = "TRNM_COMPONENT_GENERAL_SETTLEMENT_RESULT"
            for bad in ("cancelled", "skipped", "failure", ""):
                with self.assertRaisesRegex(ValueError, "must succeed: general-settlement"):
                    ci.validate_job_results({**env, key: bad}, plan)
            with self.assertRaisesRegex(ValueError, "must succeed: general-settlement"):
                ci.validate_job_results({k: v for k, v in env.items() if k != key}, plan)

        self._assert_eleven_way_hard_negatives()
        self._assert_twelve_way_da_controls()
        self._assert_thirteen_way_worker_controls()

    def _assert_eleven_way_hard_negatives(self):
        # Extend the historical owner test; keep its stable discovered test
        # identity and the same roster size for the CI migration itself.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = part.STATE_IMPORT_PLAN
            active = "general-state-import"
            bundles = {g: self.make_bundle(root / "current", g, plan) for g in part.STATE_IMPORT_GROUPS}
            def read(inputs):
                return ci.verify_all(inputs, LINEAGE, SOURCES, STATE_IMPORT_IDS, COMPILER, "f" * 40, plan)
            result = read(bundles)
            self.assertEqual((result["schema"], result["tests"]), (ci.STATE_IMPORT_SCHEMA, len(STATE_IMPORT_IDS)))
            self.assertIsNotNone(result["partitions"]["general-c"]["sha256_word_evidence"])
            self.assertIsNone(result["partitions"][active]["sha256_word_evidence"])
            old = self.make_bundle(root / "ten-partition", "general-c", part.SETTLEMENT_PLAN)
            for inputs in ({g: p for g, p in bundles.items() if g != active},
                           {**bundles, active: bundles["general-c"]},
                           {**bundles, "general-c": old},
                           {**bundles, active: old}):
                with self.assertRaises(ValueError):
                    read(inputs)
            for control in ("next-attempt", "different-head", "duplicate-completion"):
                bad = self.make_bundle(root / control, active, plan)
                path = bad / "hia-observations/qualification.json"
                value = json.loads(path.read_text())
                reason = "Different component head, run or attempt"
                if control == "next-attempt":
                    value["lineage"]["attempt"] += 1
                elif control == "different-head":
                    value["lineage"]["git_head"] = "c" * 40
                else:
                    completed = value["test_partition"]["finished_tests"]
                    self.assertEqual(len(completed), 2)
                    completed[1] = completed[0]
                    reason = "Missing, repeated or unassigned actual component execution"
                path.write_text(json.dumps(value))
                with self.assertRaisesRegex(ValueError, reason):
                    read({**bundles, active: bad})
            env = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                   for g in part.STATE_IMPORT_GROUPS}
            ci.validate_job_results(env, plan)
            key = "TRNM_COMPONENT_GENERAL_STATE_IMPORT_RESULT"
            for bad in ("cancelled", "skipped", "failure", ""):
                with self.assertRaisesRegex(ValueError, "must succeed: general-state-import"):
                    ci.validate_job_results({**env, key: bad}, plan)
            with self.assertRaisesRegex(ValueError, "must succeed: general-state-import"):
                ci.validate_job_results({k: v for k, v in env.items() if k != key}, plan)

    def _assert_twelve_way_da_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = part.DA_PLAN
            active = "general-da"
            bundles = {g: self.make_bundle(root / "current", g, plan) for g in part.DA_GROUPS}

            def verify(inputs):
                return ci.verify_all(inputs, LINEAGE, SOURCES, DA_IDS, COMPILER, "f" * 40, plan)

            result = verify(bundles)
            self.assertEqual((result["schema"], result["tests"]), (ci.DA_SCHEMA, len(DA_IDS)))
            self.assertEqual(result["partitions"][active]["selected_tests"], sorted(DA_IDS[-2:]))
            self.assertIsNotNone(result["partitions"]["general-c"]["sha256_word_evidence"])
            self.assertIsNone(result["partitions"][active]["sha256_word_evidence"])
            previous_b = self.make_bundle(root / "eleven", "general-b", part.STATE_IMPORT_PLAN)
            previous = {g: self.make_bundle(root / "previous", g, part.STATE_IMPORT_PLAN)
                        for g in part.STATE_IMPORT_GROUPS}
            self.assertEqual(ci.verify_all(previous, LINEAGE, SOURCES, STATE_IMPORT_IDS, COMPILER,
                                           "f" * 40, part.STATE_IMPORT_PLAN)["schema"], ci.STATE_IMPORT_SCHEMA)
            for inputs in ({g: p for g, p in bundles.items() if g != active},
                           {**bundles, active: bundles["general-b"]},
                           {**bundles, "general-b": previous_b},
                           {**bundles, active: previous_b},
                           previous):
                with self.assertRaises(ValueError):
                    verify(inputs)
            mutations = (
                ("head", "Different component head, run or attempt"),
                ("run", "Different component head, run or attempt"),
                ("attempt", "Different component head, run or attempt"),
                ("incomplete", "Missing, repeated or unassigned actual component execution"),
                ("duplicate", "Missing, repeated or unassigned actual component execution"),
                ("failure", "did not finish on unchanged committed source"),
            )
            for kind, reason in mutations:
                bad = self.make_bundle(root / kind, active, plan)
                path = bad / "hia-observations/qualification.json"
                value = json.loads(path.read_text())
                if kind == "head":
                    value["lineage"]["git_head"] = "c" * 40
                elif kind == "run":
                    value["lineage"]["run_id"] = "43"
                elif kind == "attempt":
                    value["lineage"]["attempt"] += 1
                elif kind == "incomplete":
                    value["test_partition"]["finished_tests"].pop()
                elif kind == "duplicate":
                    actual = value["test_partition"]["finished_tests"]
                    actual[-1] = actual[0]
                else:
                    value["status"] = "FAIL"
                path.write_text(json.dumps(value))
                with self.assertRaisesRegex(ValueError, reason):
                    verify({**bundles, active: bad})
            env = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                   for g in part.DA_GROUPS}
            ci.validate_job_results(env, plan)
            key = "TRNM_COMPONENT_GENERAL_DA_RESULT"
            for status in ("cancelled", "skipped", "failure", ""):
                with self.assertRaisesRegex(ValueError, "must succeed: general-da"):
                    ci.validate_job_results({**env, key: status}, plan)
            with self.assertRaisesRegex(ValueError, "must succeed: general-da"):
                ci.validate_job_results({k: v for k, v in env.items() if k != key}, plan)

    def _assert_thirteen_way_worker_controls(self):
        plan, active = part.WORKER_PLAN, "general-worker"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundles = {g: self.make_bundle(root / "new", g, plan) for g in part.WORKER_GROUPS}
            prior = {g: self.make_bundle(root / "old", g, part.DA_PLAN) for g in part.DA_GROUPS}

            def verify(inputs):
                return ci.verify_all(inputs, LINEAGE, SOURCES, WORKER_IDS, COMPILER, "f" * 40, plan)

            self.assertEqual(ci.verify_all(prior, LINEAGE, SOURCES, DA_IDS, COMPILER,
                                           "f" * 40, part.DA_PLAN)["schema"], ci.DA_SCHEMA)
            result = verify(bundles)
            self.assertEqual((result["schema"], result["tests"]), (ci.WORKER_SCHEMA, len(WORKER_IDS)))
            self.assertEqual(result["partitions"][active]["selected_tests"], sorted(WORKER_IDS[-2:]))
            self.assertIsNotNone(result["partitions"]["general-c"]["sha256_word_evidence"])
            self.assertIsNone(result["partitions"][active]["sha256_word_evidence"])
            for inputs in (prior, {g: p for g, p in bundles.items() if g != active},
                           {**bundles, active: bundles["general-c"]},
                           {**bundles, "general-c": prior["general-c"]},
                           {**bundles, active: prior["general-c"]}):
                with self.assertRaises(ValueError):
                    verify(inputs)
            report = bundles[active] / "hia-observations/qualification.json"
            raw = report.read_bytes()
            for key, value in (("git_head", "c" * 40), ("run_id", "43"), ("attempt", 2)):
                bad = json.loads(raw)
                bad["lineage"][key] = value
                report.write_text(json.dumps(bad))
                with self.assertRaisesRegex(ValueError, "Different component head, run or attempt"):
                    verify(bundles)
            for field in ("started_tests", "finished_tests"):
                for duplicate in (False, True):
                    bad = json.loads(raw)
                    observed = bad["test_partition"][field]
                    if duplicate:
                        observed[1] = observed[0]
                    else:
                        observed.pop()
                    report.write_text(json.dumps(bad))
                    with self.assertRaisesRegex(ValueError, "Missing, repeated or unassigned actual component execution"):
                        verify(bundles)
            report.write_bytes(raw)
            status = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                      for g in part.WORKER_GROUPS}
            ci.validate_job_results(status, plan)
            key = "TRNM_COMPONENT_GENERAL_WORKER_RESULT"
            for bad in ("cancelled", "skipped", "failure", ""):
                with self.assertRaisesRegex(ValueError, "must succeed: general-worker"):
                    ci.validate_job_results({**status, key: bad}, plan)
            del status[key]
            with self.assertRaisesRegex(ValueError, "must succeed: general-worker"):
                ci.validate_job_results(status, plan)

    def test_sixteen_way_refuses_missing_cross_shard_and_cancelled(self):
        plan = part.HEAVY_COMPONENT_PLAN
        groups = part.groups_for(plan)
        extra = ("general-cell-model", "general-da-cell", "general-da-tensor")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundles = {g: self.make_bundle(root / "new", g, plan) for g in groups}
            mapped = {g: part.descriptor(HEAVY_COMPONENT_IDS, g, plan)["selected_tests"]
                      for g in groups}
            def verify(paths):
                return ci.verify_all(paths, LINEAGE, SOURCES, HEAVY_COMPONENT_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(bundles)
            self.assertEqual((result["schema"], result["tests"]),
                             (ci.HEAVY_COMPONENT_SCHEMA, len(HEAVY_COMPONENT_IDS)))
            self.assertEqual(result["discovered_tests"], sorted(HEAVY_COMPONENT_IDS))
            original = self.make_bundle(root / "old", "general-da", part.WORKER_PLAN)
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for group in extra:
                with self.subTest(group=group):
                    self.assertEqual(result["partitions"][group]["selected_tests"], mapped[group])
                    self.assertIsNone(result["partitions"][group]["sha256_word_evidence"])
                    for rejected in ({g: p for g, p in bundles.items() if g != group},
                                     {**bundles, group: bundles["general-da"]},
                                     {**bundles, group: original}):
                        with self.assertRaises(ValueError):
                            verify(rejected)
                    key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                    for state in ("cancelled", "failure", "skipped", ""):
                        with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                            ci.validate_job_results({**statuses, key: state}, plan)

    def test_tensor_readback_is_a_mandatory_same_run_partition(self):
        plan = part.TENSOR_READBACK_PLAN
        groups = part.groups_for(plan)
        key = part.TENSOR_READBACK_SHARD
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "new", g, plan) for g in groups}
            historical = self.make_bundle(root / "old", "general-da-tensor", part.HEAVY_COMPONENT_PLAN)
            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, TENSOR_READBACK_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(paths)
            self.assertEqual(result["schema"], ci.TENSOR_READBACK_SCHEMA)
            self.assertEqual(result["partitions"][key]["selected_tests"],
                             part.descriptor(TENSOR_READBACK_IDS, key, plan)["selected_tests"])
            for bad in ({g: p for g, p in paths.items() if g != key},
                        {**paths, key: paths["general-da-tensor"]},
                        {**paths, key: historical}):
                with self.assertRaises(ValueError):
                    verify(bad)
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            var = "TRNM_COMPONENT_GENERAL_DA_TENSOR_READBACK_RESULT"
            for status in ("cancelled", "failure", "skipped", ""):
                with self.assertRaisesRegex(ValueError, "must succeed: " + key):
                    ci.validate_job_results({**statuses, var: status}, plan)

    def test_repeat_timeout_partitions_are_all_mandatory_in_the_same_run_reader(self):
        plan = part.REPEAT_TIMEOUT_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "new", g, plan) for g in groups}
            historical = self.make_bundle(root / "old", "general-da-tensor", part.TENSOR_READBACK_PLAN)
            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, REPEAT_TIMEOUT_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(paths)
            self.assertEqual(result["schema"], ci.REPEAT_TIMEOUT_SCHEMA)
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for new, former in part.REPEAT_TIMEOUT_MOVES:
                self.assertEqual(result["partitions"][new]["selected_tests"],
                                 part.descriptor(REPEAT_TIMEOUT_IDS, new, plan)["selected_tests"])
                for bad in ({g: p for g, p in paths.items() if g != new},
                            {**paths, new: paths[former]},
                            {**paths, new: historical}):
                    with self.assertRaises(ValueError):
                        verify(bad)
                var = "TRNM_COMPONENT_" + new.upper().replace("-", "_") + "_RESULT"
                for status in ("cancelled", "failure", "skipped", ""):
                    with self.assertRaisesRegex(ValueError, "must succeed: " + new):
                        ci.validate_job_results({**statuses, var: status}, plan)

    def test_release_sqlite_requires_both_current_same_run_producer_results(self):
        plan = part.RELEASE_SQLITE_PLAN
        group = part.RELEASE_SQLITE_SHARD
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "new", g, plan) for g in groups}
            historic = self.make_bundle(root / "old", "general-c", part.REPEAT_TIMEOUT_PLAN)
            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, RELEASE_SQLITE_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(paths)
            self.assertEqual(result["schema"], ci.RELEASE_SQLITE_SCHEMA)
            self.assertEqual(result["partitions"][group]["selected_tests"],
                             part.descriptor(RELEASE_SQLITE_IDS, group, plan)["selected_tests"])
            for bad in ({g: p for g, p in paths.items() if g != group},
                        {**paths, group: paths["general-c"]}, {**paths, "general-c": historic}):
                with self.assertRaises(ValueError):
                    verify(bad)
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for expected in ("general-c", group):
                key = "TRNM_COMPONENT_" + expected.upper().replace("-", "_") + "_RESULT"
                for status in ("cancelled", "failure", "skipped", ""):
                    with self.assertRaisesRegex(ValueError, "must succeed: " + expected):
                        ci.validate_job_results({**statuses, key: status}, plan)

    def test_margin_fixtures_refuse_stale_canceled_and_substituted_shards(self):
        plan = part.MARGIN_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "current", g, plan) for g in groups}
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}

            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, MARGIN_IDS,
                                     COMPILER, "f" * 40, plan)

            result = verify(paths)
            self.assertEqual(result["schema"], ci.MARGIN_SCHEMA)
            ci.validate_job_results(statuses, plan)
            for new, former in ((part.DA_BEP52_SHARD, "general-da"),
                                (part.SETTLEMENT_HELD_SHARD, "general-settlement")):
                with self.subTest(shard=new):
                    self.assertEqual(result["partitions"][new]["selected_tests"],
                                     part.descriptor(MARGIN_IDS, new, plan)["selected_tests"])
                    historical = self.make_bundle(root / "previous", former, part.RELEASE_SQLITE_PLAN)
                    other_attempt = self.make_bundle(root / "another", new, plan)
                    report = other_attempt / "hia-observations/qualification.json"
                    value = json.loads(report.read_text())
                    value["lineage"]["attempt"] = 2
                    report.write_text(json.dumps(value))
                    for bad in ({g: p for g, p in paths.items() if g != new},
                                {**paths, new: paths[former]}, {**paths, new: historical},
                                {**paths, new: other_attempt}):
                        with self.assertRaises(ValueError):
                            verify(bad)
                    var = "TRNM_COMPONENT_" + new.upper().replace("-", "_") + "_RESULT"
                    for status in ("cancelled", "failure", "skipped", ""):
                        with self.assertRaisesRegex(ValueError, "must succeed: " + new):
                            ci.validate_job_results({**statuses, var: status}, plan)

    def test_late_settlement_requires_rebalanced_partitions_in_same_attempt(self):
        plan = part.LATE_SETTLEMENT_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "new", g, plan) for g in groups}
            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, MARGIN_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(paths)
            self.assertEqual(result["schema"], ci.LATE_SETTLEMENT_SCHEMA)
            self.assertTrue(any(".test_settlement_read_only_uri." in case
                                for case in result["partitions"]["general-settlement"]["selected_tests"]))
            self.assertFalse(any(".test_settlement_read_only_uri." in case
                                 for case in result["partitions"]["general-c"]["selected_tests"]))
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for group in ("general-c", "general-settlement"):
                historical = self.make_bundle(root / "old", group, part.MARGIN_PLAN)
                for bad in ({g: p for g, p in paths.items() if g != group}, {**paths, group: historical}):
                    with self.assertRaises(ValueError):
                        verify(bad)
                key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                for status in ("cancelled", "failure", "skipped", ""):
                    with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                        ci.validate_job_results({**statuses, key: status}, plan)

        self._verify_da_cell_content_rebalance_requires_both_shards_in_same_attempt()
        self._verify_sqlite_held_requires_exact_donor_and_receiver_same_attempt()

    def _verify_da_cell_content_rebalance_requires_both_shards_in_same_attempt(self):
        plan = part.DA_CELL_CONTENT_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "current", g, plan) for g in groups}
            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, DA_CELL_CONTENT_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(paths)
            self.assertEqual(result["schema"], ci.DA_CELL_CONTENT_SCHEMA)
            self.assertIn(DA_CELL_CONTENT_IDS[-2], result["partitions"]["general-da-cell-cache"]["selected_tests"])
            self.assertIn(DA_CELL_CONTENT_IDS[-1], result["partitions"]["general-da-cell"]["selected_tests"])
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for group, other in (("general-da-cell", "general-da-cell-cache"),
                                 ("general-da-cell-cache", "general-da-cell")):
                historical = self.make_bundle(root / "prior", group, part.LATE_SETTLEMENT_PLAN)
                another = self.make_bundle(root / "another", group, plan)
                report = another / "hia-observations/qualification.json"
                value = json.loads(report.read_text())
                value["lineage"]["attempt"] = 2
                report.write_text(json.dumps(value))
                for bad in ({g: p for g, p in paths.items() if g != group},
                            {**paths, group: historical}, {**paths, group: another},
                            {**paths, group: paths[other]}):
                    with self.assertRaises(ValueError):
                        verify(bad)
                key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                for status in ("cancelled", "failure", "skipped", ""):
                    with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                        ci.validate_job_results({**statuses, key: status}, plan)

    def _verify_sqlite_held_requires_exact_donor_and_receiver_same_attempt(self):
        plan = part.SQLITE_HELD_NODE_PLAN
        prior = part.DA_CELL_CONTENT_PLAN
        groups = part.groups_for(plan)
        donor, held = part.RELEASE_SQLITE_SHARD, part.SQLITE_HELD_NODE_SHARD
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "current", g, plan) for g in groups}
            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, SQLITE_HELD_IDS,
                                     COMPILER, "f" * 40, plan)
            result = verify(paths)
            self.assertEqual(result["schema"], ci.SQLITE_HELD_NODE_SCHEMA)
            self.assertEqual(result["partitions"][held]["selected_tests"], [SQLITE_HELD_ID])
            self.assertNotIn(SQLITE_HELD_ID, result["partitions"][donor]["selected_tests"])
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            previous = self.make_bundle(root / "prior", donor, prior)
            with self.assertRaises(ValueError):
                verify({**paths, donor: previous})
            for group, other in ((donor, held), (held, donor)):
                alternate = self.make_bundle(root / "another", group, plan)
                report = alternate / "hia-observations/qualification.json"
                value = json.loads(report.read_text())
                value["lineage"]["attempt"] = 2
                report.write_text(json.dumps(value))
                for bad in ({g: p for g, p in paths.items() if g != group},
                            {**paths, group: alternate}, {**paths, group: paths[other]}):
                    with self.assertRaises(ValueError):
                        verify(bad)
                key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                    ci.validate_job_results({k: v for k, v in statuses.items() if k != key}, plan)
                for status in ("cancelled", "failure", "skipped", ""):
                    with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                        ci.validate_job_results({**statuses, key: status}, plan)

    def test_sqlite_cold_requires_unchanged_donor_held_and_cold_in_same_attempt(self):
        plan, previous = part.SQLITE_COLD_NODE_PLAN, part.FINALITY_MARGIN_PLAN
        groups = part.groups_for(plan)
        donor, held, cold = part.RELEASE_SQLITE_SHARD, part.SQLITE_HELD_NODE_SHARD, part.SQLITE_COLD_NODE_SHARD
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = {g: self.make_bundle(root / "current", g, plan) for g in groups}

            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, COLD_NODE_IDS,
                                     COMPILER, "f" * 40, plan)

            self.assertEqual(verify(current)["schema"], ci.SQLITE_COLD_NODE_SCHEMA)
            historical = self.make_bundle(root / "prior", donor, previous)
            with self.assertRaises(ValueError):
                verify({**current, donor: historical})
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for group in (donor, held, cold):
                with self.subTest(group=group):
                    alternate = self.make_bundle(root / ("alternate-" + group), group, plan)
                    report = alternate / "hia-observations/qualification.json"
                    value = json.loads(report.read_text())
                    value["lineage"]["attempt"] += 1
                    report.write_text(json.dumps(value))
                    other = held if group == cold else cold
                    for bad in ({g: p for g, p in current.items() if g != group},
                                {**current, group: alternate}, {**current, group: current[other]}):
                        with self.assertRaises(ValueError):
                            verify(bad)
                    key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                    for status in (None, "cancelled", "failure", "skipped"):
                        modified = {**statuses, key: status} if status else {
                            k: value for k, value in statuses.items() if k != key}
                        with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                            ci.validate_job_results(modified, plan)

    def test_all_35_same_run_artifacts_and_new_receiver_job_results_are_mandatory(self):
        plan, previous = part.PQ_ROOT_PLAN, part.SQLITE_COLD_NODE_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = {group: self.make_bundle(root / "current", group, plan) for group in groups}
            consumer_source = json.loads((current["ml-dsa"] / "hia-observations/source.json").read_bytes())

            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, PQ_ROOT_IDS,
                                     COMPILER, "f" * 40, plan, consumer_source=consumer_source)

            passed = verify(current)
            self.assertEqual(passed["schema"], ci.PQ_ROOT_SCHEMA)
            self.assertEqual(set(passed["partitions"]), set(groups))
            self.assertEqual(passed["tests"], len(PQ_ROOT_IDS))
            self.assertTrue(passed["complete_disjoint_coverage"])
            self.assertFalse(passed["actual_runtime_reexecuted"])
            for missing in groups:
                with self.subTest(missing=missing), self.assertRaises(ValueError):
                    verify({group: path for group, path in current.items() if group != missing})
            old = self.make_bundle(root / "prior", "ml-dsa", previous)
            for wrong in ({**current, "ml-dsa": old}, {**current, "unregistered": old}):
                with self.assertRaises(ValueError):
                    verify(wrong)
            statuses = {"TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT": "success"
                        for group in groups}
            ci.validate_job_results(statuses, plan)
            for group in ("ml-dsa", *part.PQ_ROOT_RECEIVERS):
                with self.subTest(group=group):
                    key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                    for status in (None, "cancelled", "failure", "skipped", "", True):
                        wrong = {**statuses, key: status} if status is not None else {
                            name: value for name, value in statuses.items() if name != key}
                        with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                            ci.validate_job_results(wrong, plan)
                    other = "pq-release" if group != "pq-release" else "pq-tuf"
                    with self.assertRaises(ValueError):
                        verify({**current, group: current[other]})
                    for name in sorted(ci.artifact_files(group)):
                        path = current[group] / name
                        raw = path.read_bytes()
                        path.unlink()
                        try:
                            with self.assertRaisesRegex(ValueError, "missing or extra files"):
                                verify(current)
                        finally:
                            path.write_bytes(raw)
            self.assertEqual(verify(current)["tests"], len(PQ_ROOT_IDS))

    def test_resealed_pq_receiver_omissions_lineage_and_source_forgeries_refuse(self):
        plan = part.PQ_ROOT_PLAN
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = {group: self.make_bundle(root, group, plan) for group in part.groups_for(plan)}
            consumer_source = json.loads((current["ml-dsa"] / "hia-observations/source.json").read_bytes())

            def verify():
                return ci.verify_all(current, LINEAGE, SOURCES, PQ_ROOT_IDS,
                                     COMPILER, "f" * 40, plan, consumer_source=consumer_source)

            self.assertEqual(verify()["status"], "PASS")

            for group in ("ml-dsa", *part.PQ_ROOT_RECEIVERS):
                report_path = current[group] / "hia-observations/qualification.json"
                log_path = current[group] / "hia-observations/qualification.log"
                report_raw, log_raw = report_path.read_bytes(), log_path.read_bytes()
                good = json.loads(report_raw)
                variants = []
                for field, value in (("attempt", 2), ("run_id", "43"), ("git_head", "b" * 40)):
                    wrong = copy.deepcopy(good)
                    wrong["lineage"][field] = value
                    variants.append(("foreign-" + field, wrong))
                for mode in ("missing-method", "duplicate-method", "foreign-method"):
                    wrong = copy.deepcopy(good)
                    selected = list(wrong["test_partition"]["selected_tests"])
                    if mode == "missing-method":
                        selected = selected[:-1]
                    elif mode == "duplicate-method":
                        selected = selected[1:] + selected[:1] + selected[:1]
                    else:
                        selected = [PQ_ROOT_IDS[0], *selected[1:]]
                    wrong["test_partition"].update(selected_tests=selected,
                        selected_sha256=part.object_hash(selected), started_tests=selected,
                        finished_tests=selected, all_selected_completed=True)
                    wrong["tests"]["run"] = len(selected)
                    variants.append((mode, wrong))
                for field, value in (("status", "FAIL"), ("rust_oracles", {}),
                                     ("rust_oracles_before", {})):
                    wrong = copy.deepcopy(good)
                    wrong[field] = value
                    variants.append((field, wrong))
                wrong = copy.deepcopy(good)
                wrong["test_partition"]["schema"] = part.SQLITE_COLD_NODE_SCHEMA
                wrong["test_partition"]["groups"] = list(part.SQLITE_COLD_NODE_GROUPS)
                variants.append(("old-plan-with-self-consistent-completion", wrong))
                wrong = copy.deepcopy(good)
                wrong["source_inputs"] = {**SOURCES, "scripts/ci/omitted-helper.sh": "a" * 64}
                wrong["source_set_sha256"] = part.object_hash(wrong["source_inputs"])
                variants.append(("changed-source-closure", wrong))
                for name, wrong in variants:
                    report_path.write_text(json.dumps(wrong))
                    log_path.write_bytes(log_for(wrong))
                    try:
                        with self.subTest(group=group, mutation=name), self.assertRaises(ValueError):
                            verify()
                    finally:
                        report_path.write_bytes(report_raw)
                        log_path.write_bytes(log_raw)
                before_path = current[group] / "hia-observations/source.json"
                after_path = current[group] / "hia-observations/source-after.json"
                before_raw, after_raw = before_path.read_bytes(), after_path.read_bytes()
                changed = json.loads(before_raw)
                changed["tested_tree"] = "b" * 40
                before_path.write_text(json.dumps(changed))
                after_path.write_text(json.dumps(changed))
                try:
                    with self.assertRaisesRegex(ValueError, "consumer source fence"):
                        verify()
                finally:
                    before_path.write_bytes(before_raw)
                    after_path.write_bytes(after_raw)
            self.assertEqual(verify()["status"], "PASS")

    def test_all_36_artifacts_require_the_same_complete_rotation_execution(self):
        plan, group = part.PQ_ROTATION_PLAN, part.PQ_ROTATION_SHARD
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = {name: self.make_bundle(root / "current", name, plan) for name in part.groups_for(plan)}
            consumer = json.loads((current[group] / "hia-observations/source.json").read_bytes())

            def verify(paths=current):
                return ci.verify_all(paths, LINEAGE, SOURCES, PQ_ROTATION_IDS,
                                     COMPILER, "f" * 40, plan, consumer_source=consumer)

            good = verify()
            self.assertEqual(good["schema"], ci.PQ_ROTATION_SCHEMA)
            self.assertEqual(len(good["partitions"]), 36)
            self.assertEqual(good["tests"], len(PQ_ROTATION_IDS))
            self.assertTrue(good["complete_disjoint_coverage"])
            for missing in current:
                with self.subTest(missing=missing), self.assertRaises(ValueError):
                    verify({name: path for name, path in current.items() if name != missing})
            old = self.make_bundle(root / "old", "pq-release", part.PQ_ROOT_PLAN)
            for wrong in ({**current, group: old}, {**current, "pq-release": old},
                          {**current, group: current["pq-release"]}, {**current, "extra": old}):
                with self.assertRaises(ValueError):
                    verify(wrong)
            statuses = {"TRNM_COMPONENT_" + name.upper().replace("-", "_") + "_RESULT": "success"
                        for name in current}
            ci.validate_job_results(statuses, plan)
            key = "TRNM_COMPONENT_PQ_RELEASE_ROTATION_RESULT"
            for value in (None, "failure", "cancelled", "skipped", "", True):
                changed = {**statuses, key: value} if value is not None else {
                    name: value for name, value in statuses.items() if name != key}
                with self.subTest(result=value), self.assertRaises(ValueError):
                    ci.validate_job_results(changed, plan)
            for name in sorted(ci.artifact_files(group)):
                path = current[group] / name
                raw = path.read_bytes()
                path.unlink()
                try:
                    with self.subTest(artifact=name), self.assertRaises(ValueError):
                        verify()
                finally:
                    path.write_bytes(raw)
            report = current[group] / "hia-observations/qualification.json"
            log = current[group] / "hia-observations/qualification.log"
            raw, log_raw = report.read_bytes(), log.read_bytes()
            baseline = json.loads(raw)
            mutations = []
            for field, value in (("git_head", "b" * 40), ("run_id", "43"), ("attempt", 2)):
                changed = copy.deepcopy(baseline)
                changed["lineage"][field] = value
                mutations.append((field, changed))
            for mode in ("missing", "duplicate", "foreign"):
                changed = copy.deepcopy(baseline)
                selected = list(changed["test_partition"]["selected_tests"])
                selected = (selected[:-1] if mode == "missing" else selected + selected[:1]
                            if mode == "duplicate" else [PQ_ROTATION_IDS[0], *selected[1:]])
                changed["test_partition"].update(selected_tests=selected, selected_sha256=part.object_hash(selected),
                    started_tests=selected, finished_tests=selected, all_selected_completed=True)
                changed["tests"]["run"] = len(selected)
                mutations.append((mode, changed))
            for field, value in (("status", "FAIL"), ("rust_oracles", {}), ("rust_oracles_before", {})):
                changed = copy.deepcopy(baseline)
                changed[field] = value
                mutations.append((field, changed))
            changed = copy.deepcopy(baseline)
            changed["test_partition"].update(schema=part.PQ_ROOT_SCHEMA, groups=list(part.PQ_ROOT_GROUPS))
            mutations.append(("35-group-schema", changed))
            changed = copy.deepcopy(baseline)
            changed["source_inputs"] = {**SOURCES, "hia/platform/pq_release_rotation/omitted.py": "a" * 64}
            changed["source_set_sha256"] = part.object_hash(changed["source_inputs"])
            mutations.append(("changed-source-closure", changed))
            for name, changed in mutations:
                report.write_text(json.dumps(changed))
                log.write_bytes(log_for(changed))
                try:
                    with self.subTest(resealed=name), self.assertRaises(ValueError):
                        verify()
                finally:
                    report.write_bytes(raw)
                    log.write_bytes(log_raw)
            before = current[group] / "hia-observations/source.json"
            after = current[group] / "hia-observations/source-after.json"
            before_raw, after_raw = before.read_bytes(), after.read_bytes()
            changed = json.loads(before_raw)
            changed["tested_tree"] = "b" * 40
            before.write_text(json.dumps(changed))
            after.write_text(json.dumps(changed))
            try:
                with self.assertRaisesRegex(ValueError, "consumer source fence"):
                    verify()
            finally:
                before.write_bytes(before_raw)
                after.write_bytes(after_raw)
            self.assertEqual(verify()["status"], "PASS")

    def test_all_37_artifacts_require_the_complete_snapshot_execution(self):
        plan, group = part.SNAPSHOT_PLAN, part.SNAPSHOT_SHARD
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = {name: self.make_bundle(root / "current", name, plan) for name in part.groups_for(plan)}
            consumer = json.loads((current[group] / "hia-observations/source.json").read_bytes())

            def verify(paths=current):
                return ci.verify_all(paths, LINEAGE, SOURCES, SNAPSHOT_IDS,
                                     COMPILER, "f" * 40, plan, consumer_source=consumer)

            good = verify()
            self.assertEqual(good["schema"], ci.SNAPSHOT_SCHEMA)
            self.assertEqual(len(good["partitions"]), 37)
            self.assertEqual(good["tests"], len(SNAPSHOT_IDS))
            self.assertTrue(good["complete_disjoint_coverage"])
            for missing in current:
                with self.subTest(missing=missing), self.assertRaises(ValueError):
                    verify({name: path for name, path in current.items() if name != missing})
            old = self.make_bundle(root / "old", "general-state-import", part.PQ_ROTATION_PLAN)
            for wrong in ({**current, group: old}, {**current, "general-state-import": old},
                          {**current, group: current["general-state-import"]}, {**current, "extra": old}):
                with self.assertRaises(ValueError):
                    verify(wrong)
            statuses = {"TRNM_COMPONENT_" + name.upper().replace("-", "_") + "_RESULT": "success"
                        for name in current}
            ci.validate_job_results(statuses, plan)
            key = "TRNM_COMPONENT_GENERAL_STATE_IMPORT_SNAPSHOT_RESULT"
            for value in (None, "failure", "cancelled", "skipped", "", True):
                changed = {**statuses, key: value} if value is not None else {
                    name: value for name, value in statuses.items() if name != key}
                with self.subTest(result=value), self.assertRaises(ValueError):
                    ci.validate_job_results(changed, plan)
            for name in sorted(ci.artifact_files(group)):
                path = current[group] / name
                raw = path.read_bytes()
                path.unlink()
                try:
                    with self.subTest(artifact=name), self.assertRaises(ValueError):
                        verify()
                finally:
                    path.write_bytes(raw)
            report = current[group] / "hia-observations/qualification.json"
            log = current[group] / "hia-observations/qualification.log"
            raw, log_raw = report.read_bytes(), log.read_bytes()
            baseline = json.loads(raw)
            mutations = []
            for field, value in (("git_head", "b" * 40), ("run_id", "43"), ("attempt", 2)):
                changed = copy.deepcopy(baseline)
                changed["lineage"][field] = value
                mutations.append((field, changed))
            for mode in ("missing", "duplicate", "foreign"):
                changed = copy.deepcopy(baseline)
                selected = list(changed["test_partition"]["selected_tests"])
                selected = (selected[:-1] if mode == "missing" else selected + selected[:1]
                            if mode == "duplicate" else [SNAPSHOT_IDS[0], *selected[1:]])
                changed["test_partition"].update(selected_tests=selected, selected_sha256=part.object_hash(selected),
                    started_tests=selected, finished_tests=selected, all_selected_completed=True)
                changed["tests"]["run"] = len(selected)
                mutations.append((mode, changed))
            for field, value in (("status", "FAIL"), ("rust_oracles", {}), ("rust_oracles_before", {}),
                                 ("builds", [])):
                changed = copy.deepcopy(baseline)
                changed[field] = value
                mutations.append((field, changed))
            changed = copy.deepcopy(baseline)
            changed["test_partition"].update(schema=part.PQ_ROTATION_SCHEMA, groups=list(part.PQ_ROTATION_GROUPS))
            mutations.append(("36-group-schema", changed))
            changed = copy.deepcopy(baseline)
            changed["source_inputs"] = {**SOURCES, "hia/platform/state_import_snapshot/omitted.py": "a" * 64}
            changed["source_set_sha256"] = part.object_hash(changed["source_inputs"])
            mutations.append(("changed-source-closure", changed))
            for name, changed in mutations:
                report.write_text(json.dumps(changed))
                log.write_bytes(log_for(changed))
                try:
                    with self.subTest(resealed=name), self.assertRaises(ValueError):
                        verify()
                finally:
                    report.write_bytes(raw)
                    log.write_bytes(log_raw)
            before = current[group] / "hia-observations/source.json"
            after = current[group] / "hia-observations/source-after.json"
            before_raw, after_raw = before.read_bytes(), after.read_bytes()
            changed = json.loads(before_raw)
            changed["tested_tree"] = "b" * 40
            before.write_text(json.dumps(changed))
            after.write_text(json.dumps(changed))
            try:
                with self.assertRaisesRegex(ValueError, "consumer source fence"):
                    verify()
            finally:
                before.write_bytes(before_raw)
                after.write_bytes(after_raw)
            self.assertEqual(verify()["status"], "PASS")


    def test_new_owner_source_and_test_bytes_are_mandatory(self):
        repository = Path(__file__).resolve().parents[2]
        paths = [path.relative_to(repository).as_posix()
                 for owner in ("pq_release_rotation", "worker_subreaper_shared", "worker_journal_file")
                 for path in (repository / "hia/platform" / owner).rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts]
        paths += ["hia/tests/test_pq_release_rotation.py", "hia/tests/test_worker_subreaper_shared.py",
                  "hia/tests/test_worker_journal_file.py"]
        live = ci.qualify.sources()
        bindings = {name: hashlib.sha256((repository / name).read_bytes()).hexdigest() for name in paths}
        self.assertTrue(bindings)
        self.assertEqual({name: live[name] for name in paths}, bindings)
        source = {**SOURCES, **bindings}
        good = complete_report(part.PQ_ROTATION_SHARD, part.PQ_ROTATION_PLAN)
        good.update(source_inputs=source, source_set_sha256=part.object_hash(source))
        def validate(value):
            return ci.validate_report(value, part.PQ_ROTATION_SHARD, LINEAGE, source, PQ_ROTATION_IDS,
                                      COMPILER, part.PQ_ROTATION_PLAN, require_oracle_fence=True)
        self.assertEqual(len(validate(good)), 4)
        for name in paths:
            changed = copy.deepcopy(good)
            del changed["source_inputs"][name]
            changed["source_set_sha256"] = part.object_hash(changed["source_inputs"])
            with self.subTest(omitted=name), self.assertRaises(ValueError):
                validate(changed)

    def test_new_policy_helper_actual_bytes_are_bound_and_resealed_omissions_refuse(self):
        repository = Path(__file__).resolve().parents[2]
        names = ("scripts/ci/build_original_rust_core_policies.sh",
                 "scripts/ci/build_original_rust_state_policies.sh",
                 "scripts/ci/build_original_rust_component_policies.sh",
                 "scripts/ci/current_rust_policy_dependency_v2.py")
        live = ci.qualify.sources()
        bindings = {}
        for name in names:
            bindings[name] = hashlib.sha256((repository / name).read_bytes()).hexdigest()
            self.assertEqual(live[name], bindings[name])
        sources = {**SOURCES, **bindings}
        good = complete_report("pq-release", part.PQ_ROOT_PLAN)
        good.update(source_inputs=sources, source_set_sha256=part.object_hash(sources))

        def validate(report, current=sources):
            return ci.validate_report(report, "pq-release", LINEAGE, current, PQ_ROOT_IDS,
                                      COMPILER, part.PQ_ROOT_PLAN, require_oracle_fence=True)

        self.assertEqual(validate(good), good["test_partition"]["selected_tests"])
        with tempfile.TemporaryDirectory() as tmp:
            for name in names:
                wrong = copy.deepcopy(good)
                del wrong["source_inputs"][name]
                wrong["source_set_sha256"] = part.object_hash(wrong["source_inputs"])
                with self.subTest(omitted=name), self.assertRaises(ValueError):
                    validate(wrong)
                copied = Path(tmp) / Path(name).name
                copied.write_bytes((repository / name).read_bytes() + b"# changed isolated helper bytes\n")
                changed = {**sources, name: hashlib.sha256(copied.read_bytes()).hexdigest()}
                self.assertNotEqual(changed[name], sources[name])
                with self.subTest(replaced=name), self.assertRaises(ValueError):
                    validate(good, changed)

    def test_finality_margin_requires_every_same_run_producer_and_current_plan(self):
        plan, old = part.FINALITY_MARGIN_PLAN, part.RUNTIME_MARGIN_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "current", g, plan) for g in groups}

            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, FINALITY_MARGIN_IDS,
                                     COMPILER, "f" * 40, plan)

            self.assertEqual(verify(paths)["schema"], ci.FINALITY_MARGIN_SCHEMA)
            donor = part.RELEASE_SQLITE_SHARD
            historical = self.make_bundle(root / "prior", donor, old)
            with self.assertRaises(ValueError):
                verify({**paths, donor: historical})
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for group in (donor, *part.FINALITY_RECEIVERS):
                with self.subTest(group=group):
                    alternate = self.make_bundle(root / ("alternate-" + group), group, plan)
                    report = alternate / "hia-observations/qualification.json"
                    value = json.loads(report.read_text())
                    value["lineage"]["attempt"] += 1
                    report.write_text(json.dumps(value))
                    other = part.FINALITY_RAW_SHARD if group == donor else donor
                    for bad in ({g: p for g, p in paths.items() if g != group},
                                {**paths, group: alternate}, {**paths, group: paths[other]}):
                        with self.assertRaises(ValueError):
                            verify(bad)
                    key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                    for status in (None, "cancelled", "failure", "skipped"):
                        modified = {**statuses, key: status} if status else {
                            k: value for k, value in statuses.items() if k != key}
                        with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                            ci.validate_job_results(modified, plan)

    def test_runtime_margin_requires_all_donors_receivers_and_exact_attempt(self):
        plan = part.RUNTIME_MARGIN_PLAN
        prior = part.SQLITE_HELD_NODE_PLAN
        groups = part.groups_for(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {g: self.make_bundle(root / "current", g, plan) for g in groups}

            def verify(bundles):
                return ci.verify_all(bundles, LINEAGE, SOURCES, RUNTIME_MARGIN_IDS,
                                     COMPILER, "f" * 40, plan)

            result = verify(paths)
            self.assertEqual(result["schema"], ci.RUNTIME_MARGIN_SCHEMA)
            statuses = {"TRNM_COMPONENT_" + g.upper().replace("-", "_") + "_RESULT": "success"
                        for g in groups}
            ci.validate_job_results(statuses, plan)
            for receiver, donor in part.RUNTIME_MARGIN_MOVES:
                historical = self.make_bundle(root / "prior", donor, prior)
                with self.assertRaises(ValueError):
                    verify({**paths, donor: historical})
                for group, other in ((donor, receiver), (receiver, donor)):
                    with self.subTest(group=group):
                        alternate = self.make_bundle(root / ("alternate-" + group), group, plan)
                        report = alternate / "hia-observations/qualification.json"
                        value = json.loads(report.read_text())
                        value["lineage"]["attempt"] = 2
                        report.write_text(json.dumps(value))
                        for bad in ({g: p for g, p in paths.items() if g != group},
                                    {**paths, group: alternate}, {**paths, group: paths[other]}):
                            with self.assertRaises(ValueError):
                                verify(bad)
                        key = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
                        with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                            ci.validate_job_results({k: v for k, v in statuses.items() if k != key}, plan)
                        for status in ("cancelled", "failure", "skipped", ""):
                            with self.assertRaisesRegex(ValueError, "must succeed: " + group):
                                ci.validate_job_results({**statuses, key: status}, plan)
                        # A matching lineage cannot disguise a missing or repeated method.
                        good = json.loads((paths[group] / "hia-observations/qualification.json").read_text())
                        for key in ("started_tests", "finished_tests"):
                            for duplicate in (False, True):
                                tampered = copy.deepcopy(good)
                                rows = tampered["test_partition"][key]
                                if duplicate:
                                    rows.append(rows[0])
                                else:
                                    rows.pop()
                                report.write_text(json.dumps(tampered))
                                with self.assertRaises(ValueError):
                                    verify({**paths, group: alternate})

    def test_coherent_wrong_producer_trees_cannot_replace_consumer_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundles = {group: self.make_bundle(Path(tmp), group) for group in part.GROUPS}
            ci.verify_all(bundles, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)
            for directory in bundles.values():
                for name in ("source.json", "source-after.json"):
                    path = directory / "hia-observations" / name
                    value = json.loads(path.read_text())
                    value["tested_tree"] = "0" * 40
                    path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, "actual consumer Git tree"):
                ci.verify_all(bundles, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40)

    def test_all_producers_must_match_the_independent_whole_tracked_source_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundles = {group: self.make_bundle(Path(tmp), group) for group in part.GROUPS}
            consumer = json.loads((bundles["general"] / "hia-observations/source.json").read_text())

            def verify(source):
                return ci.verify_all(bundles, LINEAGE, SOURCES, IDS, COMPILER, "f" * 40,
                                     consumer_source=source)

            self.assertIs(verify(consumer)["whole_tracked_source_fence_matched"], True)
            for field, value in (("tested_tree", "0" * 40), ("schema", "fixture"),
                                 ("prospective_merge", "f" * 40), ("base", "b" * 40),
                                 ("tracked_entries", True)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    verify({**consumer, field: value})
            # Every producer can have internally consistent before/after receipts
            # and the right Git objects yet disagree with the actual consumer extent.
            for field, value in (("tracked_entries", 1), ("tracked_bytes", 1)):
                for path in bundles.values():
                    for filename in ("source.json", "source-after.json"):
                        (path / "hia-observations" / filename).write_text(
                            json.dumps({**consumer, field: value}))
                with self.subTest(field=field), self.assertRaisesRegex(
                        ValueError, "differs from exact consumer source fence"):
                    verify(consumer)

    def test_artifact_bytes_roster_and_source_fences_are_independently_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = self.make_bundle(Path(tmp), "general")
            def verify():
                return ci.read_bundle(directory, "general", LINEAGE, SOURCES, IDS, COMPILER)
            verify()
            extra = directory / "unbound"
            extra.write_bytes(b"x")
            with self.assertRaises(ValueError):
                verify()
            extra.unlink()
            # Hosted run 47263099821 succeeded in all producers but the Worker
            # CLI sidecars polluted its strict six-file component envelope.
            # Keep that rejection; the producer retains these in its own artifact.
            for name in ("worker-cli-display.json", "worker-cli-display.stderr",
                         "worker-cli-pull-task.json", "worker-cli-pull-task.stderr"):
                sidecar = directory / "hia-observations" / name
                sidecar.write_bytes(b"retained separate CLI observation\n")
                with self.subTest(sidecar=name), self.assertRaisesRegex(ValueError, "missing or extra files"):
                    verify()
                sidecar.unlink()
            extra.mkdir()
            with self.assertRaisesRegex(ValueError, "extra directories"):
                verify()
            extra.rmdir()
            path = directory / "hia-observations/source-after.json"
            original = path.read_bytes()
            value = json.loads(original)
            value["tested_tree"] = "0" * 40
            path.write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                verify()
            path.write_bytes(original)
            path.unlink()
            path.symlink_to(directory / "hia-observations/source.json")
            with self.assertRaises(ValueError):
                verify()


if __name__ == "__main__":
    unittest.main()
