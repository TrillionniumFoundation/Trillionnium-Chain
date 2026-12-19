"""Persisted-value source and outcome controls, without native image mutation."""
from __future__ import annotations

import copy
import unittest

from hia.platform.worker_ingress_consumer_v9 import contract as c, package, transform
from hia.tests.test_worker_ingress_consumer_v7 import native_metadata_fixture as retained_metadata


class PersistedValueSourceTests(unittest.TestCase):
    def test_package_preserves_all_seven_original_source_identities(self):
        frozen = package.c.manifest(transform.ROOT)
        original, effective, native = package.source_domains(frozen)
        candidate = transform.preview()
        restored = transform.inverse(candidate)
        self.assertEqual(len(effective), 23)
        self.assertEqual(effective, {name: transform.identity(raw) for name, raw in candidate.items()})
        self.assertEqual(set(original) & set(effective), set(transform.ORIGINALS))
        self.assertEqual(set(restored), set(transform.ORIGINALS))
        self.assertEqual({name: transform.identity(raw) for name, raw in restored.items()},
                         {name: original[name] for name in transform.ORIGINALS})
        self.assertTrue(set(native) <= set(original))
        self.assertEqual(len(transform.ARTIFACT_NAMES), 20)
        self.assertEqual(len(set(effective) | set(transform.ARTIFACT_NAMES)), 43)

    def test_complete_records_owner_is_extended_only_in_a_generated_copy(self):
        candidate = transform.preview()
        before = transform.previous.preview()
        self.assertEqual(transform.inverse(candidate), transform.originals(transform.ROOT))
        self.assertEqual(candidate[transform.GENERATED_RECORDS],
                         transform.read(transform.ROOT, transform.previous.BOUNDARY) + b"\n"
                         + transform.read(transform.ROOT, transform.RECORDS_EXTENSION))
        self.assertEqual(candidate[transform.previous.GENERATED_ORIGINAL],
                         before[transform.previous.GENERATED_ORIGINAL])
        self.assertEqual(candidate[transform.GENERATED_BOUNDARY], transform.boundary_source(transform.ROOT))
        self.assertEqual(candidate[transform.GENERATED_ADAPTER], transform.adapter_source(transform.ROOT))
        self.assertNotIn(transform.previous.BOUNDARY, candidate)
        self.assertNotIn(transform.WORKER + "src/worker_journal.rs", candidate)

    def test_selected_resolver_calls_hia_and_retains_an_independent_original_oracle(self):
        candidate = transform.preview()
        main = candidate[transform.MAIN]
        oracle = candidate[transform.previous.GENERATED_ORIGINAL]
        body = transform.normalizer(transform.originals(transform.ROOT)[transform.MAIN])
        self.assertEqual(main.count(transform.PERSISTED_ROUTED), 1)
        self.assertEqual(main.count(transform.ORACLE_CFG + body), 1)
        self.assertEqual(main.count(transform.ORACLE_CFG + transform.previous.LOAD_WRAPPER), 1)
        self.assertEqual(main.count(transform.GUARDS), 1)
        self.assertEqual(oracle, transform.previous.reference_source())
        self.assertEqual(oracle.count(transform.previous.PERSISTED_ORIGINAL), 1)
        self.assertNotIn(b"native_ack_lookup_v2", oracle)
        self.assertNotIn(b"crate::load_ack_records", oracle)

    def test_missing_changed_or_reordered_new_bindings_cannot_be_inverted(self):
        original = transform.preview()
        for name in (transform.GENERATED_RECORDS, transform.GENERATED_BOUNDARY, transform.GENERATED_ADAPTER):
            changed = dict(original)
            changed[name] += b"// unbound source\n"
            with self.assertRaises(ValueError):
                transform.inverse(changed)
            changed = dict(original)
            del changed[name]
            with self.assertRaises((ValueError, KeyError)):
                transform.inverse(changed)
        changed = dict(original)
        changed[transform.MAIN] = changed[transform.MAIN].replace(transform.GUARDS, b"", 1)
        with self.assertRaises(ValueError):
            transform.inverse(changed)
        changed = dict(original)
        name = transform.previous.GENERATED_ORIGINAL
        changed[name] = changed[name].replace(b"    worker_journal::read(ack_log)\n",
                                             b"    crate::load_ack_records(ack_log)\n", 1)
        with self.assertRaises(ValueError):
            transform.inverse(changed)

    def test_new_profile_keeps_deadlines_and_enables_all_required_owners(self):
        candidate = transform.preview()
        build = candidate[transform.BUILDER]
        self.assertIn(transform.PROFILE_VALUE.encode(), build)
        self.assertIn(transform.FEATURE.encode(), build)
        self.assertIn(b"CARGO_FEATURE_WORKER_COMPOSED_NATIVE_V9_CANDIDATE", build)
        for cfg in (b"worker_ack_lookup_v2_hia", b"worker_ack_records_v1_hia",
                    b"worker_persisted_ack_values_v2_hia"):
            self.assertIn(b"cargo::rustc-cfg=" + cfg, build)
            self.assertIn(b"cargo::rustc-check-cfg=cfg(" + cfg + b")", build)
        self.assertEqual(c.DEADLINES, c.previous.DEADLINES)
        self.assertEqual(c.COUNTS["reference"], c.previous.COUNTS["reference"])
        self.assertEqual(c.COUNTS["candidate"]["trnm-worker-agent"], 458)
        self.assertNotIn(transform.previous.BUILDER, candidate)

    def test_seven_real_persisted_tests_extend_every_retained_test(self):
        old, new = c.previous.additions(transform.ROOT), c.additions(transform.ROOT)
        self.assertEqual(len(old), 61)
        self.assertEqual(len(new), 68)
        self.assertEqual(set(new) - set(old), set(c.PERSISTED_TESTS))
        self.assertFalse(set(new) & set(c.RETAINED_LOG_TESTS))


def native_metadata_fixture():
    value = retained_metadata()
    value["components"]["persisted"] = {
        "defined_globals": list(c.PERSISTED_GLOBALS),
        "public": list(c.PERSISTED_GLOBALS), "runtime_imports": []}
    value["persisted_native_object_count"] = 2
    value["native_object_count"] += 2
    value["defined_globals"] = sorted(value["defined_globals"] + c.PERSISTED_GLOBALS)
    value["public"] = sorted({name for part in value["components"].values() for name in part["public"]})
    return value


class PersistedValueMetadataTests(unittest.TestCase):
    def test_two_real_module_roles_are_required_without_execution_claim(self):
        value = c.native_roster(native_metadata_fixture())
        self.assertEqual(value["native_objects"], 49)
        self.assertEqual(value["native_globals"], 116)
        self.assertEqual(value["objects_by_role"]["persisted"], 2)
        self.assertEqual(value["globals_by_role"]["persisted"], 2)
        self.assertEqual(value["roles"], list(c.ROLES))
        self.assertNotIn("full_worker_accepted", value)

    def test_missing_measurement_extra_import_and_changed_counts_are_refused(self):
        value = native_metadata_fixture()
        del value["components"]["persisted"]
        with self.assertRaises(ValueError):
            c.native_roster(value)
        for field, replacement in (("defined_globals", c.PERSISTED_GLOBALS[1:]),
                                   ("public", c.PERSISTED_GLOBALS[:1]),
                                   ("runtime_imports", ["unbound_import"])):
            value = native_metadata_fixture()
            value["components"]["persisted"][field] = replacement
            with self.assertRaises(ValueError):
                c.native_roster(value)
        for field in ("persisted_native_object_count", "native_object_count"):
            value = native_metadata_fixture()
            value[field] -= 1
            with self.assertRaises(ValueError):
                c.native_roster(value)


def phases():
    added = c.additions(transform.ROOT)
    result = {}
    for role in c.COUNTS:
        suites = {}
        for suite in c.SUITES:
            retained = c.RETAINED_LOG_TESTS if suite == "trnm-worker-agent" else []
            old = [f"original_{index:03}" for index in
                   range(c.COUNTS["reference"][suite] - len(retained))] + retained
            roster = old + (added if role == "candidate" and suite == "trnm-worker-agent" else [])
            suites[suite] = {"roster": roster, "execution": {
                "status": "PASS", "exit_code": 0, "timed_out": False,
                "complete_roster_executed": True, "passed": len(roster), "failed": 0, "failed_names": [],
            }}
        result[role] = {"status": "PASS", "suites": suites}
    return result, added


class PersistedValueOutcomeTests(unittest.TestCase):
    def test_equal_original_failures_remain_failures(self):
        observed, added = phases()
        self.assertTrue(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])
        for phase in observed.values():
            execution = phase["suites"]["trnm-worker-agent"]["execution"]
            execution.update(status="FAIL", exit_code=101, failed=1, failed_names=["original_000"])
            execution["passed"] -= 1
        self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])

    def test_missing_unexecuted_or_failed_persisted_regressions_cannot_pass(self):
        original, added = phases()
        for change in ({"timed_out": True}, {"complete_roster_executed": False}, {"exit_code": 1},
                       {"status": "FAIL", "exit_code": 101, "passed": 457,
                        "failed": 1, "failed_names": [c.PERSISTED_TESTS[0]]}):
            observed = copy.deepcopy(original)
            observed["candidate"]["suites"]["trnm-worker-agent"]["execution"].update(change)
            self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])
        for kind in ("missing", "duplicate", "extra"):
            observed = copy.deepcopy(original)
            roster = observed["candidate"]["suites"]["trnm-worker-agent"]["roster"]
            if kind == "missing":
                roster.remove(c.PERSISTED_TESTS[0])
            elif kind == "duplicate":
                roster[roster.index(c.PERSISTED_TESTS[0])] = c.PERSISTED_TESTS[1]
            else:
                roster.append("unbound_persisted_addition")
            with self.assertRaises(ValueError):
                c.compare(observed["reference"], observed["candidate"], added)


if __name__ == "__main__":
    unittest.main()
