"""Complete-Ack source/outcome controls; no executable product is mutated here."""
from __future__ import annotations

import copy
import unittest
from unittest import mock

from hia.platform.worker_ingress_consumer_v8 import contract as c, package, transform
from hia.tests.test_worker_ingress_consumer_v7 import native_metadata_fixture


class CompleteAckSourceTests(unittest.TestCase):
    def test_actual_package_source_domains_preserve_all_seven_original_identities(self):
        frozen = package.c.manifest(transform.ROOT)
        original, effective, native = package.source_domains(frozen)
        preview = transform.preview()
        restored = transform.inverse(preview)
        self.assertEqual(len(effective), 22)
        self.assertEqual(set(original) & set(effective), set(transform.ORIGINALS))
        self.assertEqual(effective, {name: transform.identity(raw)
                                     for name, raw in preview.items()})
        self.assertEqual(set(restored), set(transform.ORIGINALS))
        self.assertEqual({name: transform.identity(raw) for name, raw in restored.items()},
                         {name: original[name] for name in transform.ORIGINALS})
        self.assertTrue(set(native) <= set(original))
        self.assertEqual(transform.identity(restored[package.retained_transform.ADAPTER]),
                         package.retained_transform.ADAPTER_IDENTITY)

    def test_all_seven_originals_and_forty_changed_paths_are_reversible(self):
        original = transform.originals(transform.ROOT)
        before = transform.previous.preview()
        effective = transform.preview()
        self.assertEqual(len(original), 7)
        self.assertEqual(set(original), set(transform.ORIGINALS))
        self.assertEqual(len(effective), 22)
        self.assertEqual(transform.inverse(effective), original)
        self.assertEqual(len(transform.ARTIFACT_NAMES), 18)
        self.assertFalse(set(effective) & set(transform.ARTIFACT_NAMES))
        self.assertEqual(len(set(effective) | set(transform.ARTIFACT_NAMES)), 40)
        changed = {transform.MAIN, transform.LIBRARY, transform.WORKER + "Cargo.toml",
                   transform.WORKER + "build.rs", transform.previous.BUILDER,
                   transform.previous.GENERATED_ORIGINAL, transform.GENERATED_ADAPTER}
        for name in set(before) - changed:
            self.assertEqual(effective[name], before[name], name)
        self.assertNotIn(transform.WORKER + "src/worker_journal.rs", effective)
        self.assertEqual({name: transform.read(transform.ROOT, name) for name in original}, original)

    def test_frozen_boundary_and_adapter_prefixes_are_exact(self):
        effective = transform.preview()
        self.assertEqual(
            effective[transform.GENERATED_BOUNDARY],
            transform.read(transform.ROOT, transform.previous.BOUNDARY) + transform.boundary_suffix())
        self.assertEqual(
            effective[transform.GENERATED_ADAPTER],
            transform.previous.lookup_adapter(transform.ROOT) + transform.adapter_suffix())
        for name in (transform.GENERATED_BOUNDARY, transform.GENERATED_ADAPTER):
            changed = dict(effective)
            changed[name] = b"// changed frozen prefix\n" + changed[name]
            with self.assertRaises(ValueError):
                transform.inverse(changed)
            changed = dict(effective)
            del changed[name]
            with self.assertRaises((ValueError, KeyError)):
                transform.inverse(changed)
        original_read = transform.read

        def changed_boundary(root, name):
            value = original_read(root, name)
            return value + b"// changed frozen boundary\n" if name == transform.previous.BOUNDARY else value

        with mock.patch.object(transform, "read", side_effect=changed_boundary):
            with self.assertRaisesRegex(ValueError, "Frozen Ack lookup boundary"):
                transform.lookup_boundary(transform.ROOT)

    def test_original_complete_reader_and_resolver_have_independent_lexical_scope(self):
        effective = transform.preview()
        oracle = effective[transform.GENERATED_ORIGINAL]
        self.assertEqual(oracle, transform.reference_source())
        self.assertEqual(oracle.count(transform.LOAD_ACK_RECORDS), 1)
        self.assertEqual(oracle.count(transform.PERSISTED_ORIGINAL), 1)
        self.assertTrue(all(oracle.count(body) == 1
                            for body in transform.previous.ORIGINAL_FUNCTIONS.values()))
        self.assertNotIn(b"use super::{load_ack_records", oracle)
        self.assertNotIn(b"crate::load_ack_records", oracle)
        self.assertNotIn(b"native_ack_lookup_v2", oracle)
        self.assertIn(b"    worker_journal::read(ack_log)\n", oracle)
        main = effective[transform.MAIN]
        self.assertEqual(main.count(transform.LOAD_WRAPPER), 1)
        self.assertEqual(main.count(transform.LOAD_ACK_RECORDS), 0)
        self.assertEqual(main.count(transform.PERSISTED_ORIGINAL), 1)
        self.assertIn(b"native_ack_lookup_v2::records::load_ack_records(ack_log)", main)
        changed = dict(effective)
        changed[transform.GENERATED_ORIGINAL] = oracle.replace(
            b"    worker_journal::read(ack_log)\n", b"    crate::load_ack_records(ack_log)\n", 1)
        with self.assertRaisesRegex(ValueError, "independent original complete Ack"):
            transform.inverse(changed)

    def test_altered_original_resolver_or_profile_cannot_be_recovered(self):
        effective = transform.preview()
        changed = dict(effective)
        changed[transform.MAIN] = changed[transform.MAIN].replace(
            b"for ack in load_ack_records(ack_log)?.into_iter().rev() {",
            b"for ack in load_ack_records(ack_log)?.into_iter() {", 1)
        with self.assertRaises(ValueError):
            transform.inverse(changed)
        changed = dict(effective)
        changed[transform.LIBRARY] += b"// unbound library suffix\n"
        with self.assertRaises(ValueError):
            transform.inverse(changed)
        self.assertIn((transform.FEATURE + " = []\n").encode(),
                      effective[transform.WORKER + "Cargo.toml"])
        self.assertNotIn((transform.previous.FEATURE + " = []\n").encode(),
                         effective[transform.WORKER + "Cargo.toml"])

    def test_eight_complete_record_tests_preserve_every_v7_addition(self):
        added = c.additions(transform.ROOT)
        retained = c.lookup_consumer.additions(transform.ROOT)
        self.assertEqual(len(added), len(set(added)))
        self.assertEqual(len(added), 61)
        self.assertEqual(len(retained), 53)
        self.assertEqual(set(added) - set(retained), set(c.RECORDS_TESTS))
        self.assertEqual(len(c.RECORDS_TESTS), 8)
        self.assertFalse(set(added) & set(c.RETAINED_LOG_TESTS))
        self.assertEqual(c.COUNTS["candidate"]["trnm-worker-agent"], 451)
        self.assertEqual(c.COUNTS["reference"]["trnm-worker-agent"], 390)
        read = transform.records_adapter
        with mock.patch.object(transform, "records_adapter", side_effect=lambda root:
                read(root).replace(b"    #[test]\n", b"    // missing original test\n", 1)):
            with self.assertRaises(ValueError):
                c.additions(transform.ROOT)

    def test_profile_declares_both_callers_without_changing_native_rosters_or_deadlines(self):
        effective = transform.preview()
        build = effective[transform.BUILDER]
        self.assertIn(transform.PROFILE_VALUE.encode(), build)
        self.assertIn(transform.FEATURE.encode(), build)
        self.assertIn(b"CARGO_FEATURE_WORKER_COMPOSED_NATIVE_V8_CANDIDATE", build)
        for cfg in (b"worker_ack_lookup_v2_hia", b"worker_ack_records_v1_hia"):
            self.assertIn(b"cargo::rustc-cfg=" + cfg, build)
            self.assertIn(b"cargo::rustc-check-cfg=cfg(" + cfg + b")", build)
        self.assertEqual(c.ROLES, c.lookup_consumer.ROLES)
        self.assertEqual(c.DEADLINES, c.lookup_consumer.DEADLINES)
        result = c.native_roster(native_metadata_fixture())
        self.assertEqual(result["native_objects"], 47)
        self.assertEqual(result["native_globals"], 114)
        self.assertNotIn("full_worker_accepted", result)
        qualification = transform.read(transform.ROOT, transform.OWN + "qualify.py")
        self.assertIn(b"cwd=c.ROOT, timeout=900, env=c.original.qualification_environment()", qualification)


def phases():
    added = c.additions(transform.ROOT)
    result = {}
    for role in c.COUNTS:
        suites = {}
        for suite in c.SUITES:
            baseline = c.RETAINED_LOG_TESTS if suite == "trnm-worker-agent" else []
            old = [f"original_{index:03}" for index in
                   range(c.COUNTS["reference"][suite] - len(baseline))] + baseline
            roster = old + (added if role == "candidate" and suite == "trnm-worker-agent" else [])
            suites[suite] = {"roster": roster, "execution": {
                "status": "PASS", "exit_code": 0, "timed_out": False,
                "complete_roster_executed": True, "passed": len(roster), "failed": 0, "failed_names": [],
            }}
        result[role] = {"status": "PASS", "suites": suites}
    return result, added


class CompleteAckOutcomeTests(unittest.TestCase):
    def test_synthetic_metadata_acceptance_does_not_replace_execution(self):
        observed, added = phases()
        self.assertTrue(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])
        for phase in observed.values():
            execution = phase["suites"]["trnm-worker-agent"]["execution"]
            execution.update(status="FAIL", exit_code=101, failed=1, failed_names=["original_000"])
            execution["passed"] -= 1
        self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])

    def test_missing_failed_or_unexecuted_new_record_tests_cannot_pass(self):
        original, added = phases()
        for change in ({"timed_out": True}, {"complete_roster_executed": False}, {"exit_code": 1},
                       {"status": "FAIL", "exit_code": 101, "passed": 450,
                        "failed": 1, "failed_names": [c.RECORDS_TESTS[0]]}):
            observed = copy.deepcopy(original)
            observed["candidate"]["suites"]["trnm-worker-agent"]["execution"].update(change)
            self.assertFalse(c.compare(observed["reference"], observed["candidate"], added)["full_worker_accepted"])
        for kind in ("missing", "duplicate", "extra", "baseline"):
            observed = copy.deepcopy(original)
            roster = observed["candidate"]["suites"]["trnm-worker-agent"]["roster"]
            if kind == "missing":
                roster.remove(c.RECORDS_TESTS[0])
            elif kind == "duplicate":
                roster[roster.index(c.RECORDS_TESTS[0])] = c.RECORDS_TESTS[1]
            elif kind == "extra":
                roster.append("unreviewed_record_addition")
            else:
                for role in observed.values():
                    names = role["suites"]["trnm-worker-agent"]["roster"]
                    names[names.index(c.RETAINED_LOG_TESTS[0])] = "relabelled_original"
            with self.assertRaises(ValueError):
                c.compare(observed["reference"], observed["candidate"], added)


if __name__ == "__main__":
    unittest.main()
