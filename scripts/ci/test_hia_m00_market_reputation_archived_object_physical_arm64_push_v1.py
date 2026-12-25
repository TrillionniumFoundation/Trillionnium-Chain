#!/usr/bin/env python3
"""Metadata/refusal controls only; never run or claim a physical replay."""
import unittest

import hia_m00_market_reputation_archived_object_physical_arm64_push_v1 as w

HEAD = "1" * 40
BEFORE = "2" * 40
TREE = "3" * 40

def event():
    return {"ref": w.BRANCH, "before": BEFORE, "after": HEAD,
            "created": False, "deleted": False, "forced": False,
            "repository": {"full_name": w.REPOSITORY}, "head_commit": {"id": HEAD}}

def env():
    return {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux", "RUNNER_ARCH": "ARM64", "EXPECTED_RUNNER_ARCH": "ARM64",
            "GITHUB_REPOSITORY": w.REPOSITORY, "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": w.BRANCH, "GITHUB_SHA": HEAD, "GITHUB_WORKFLOW_SHA": HEAD,
            "GITHUB_WORKFLOW_REF": w.REPOSITORY + "/" + w.WORKFLOW + "@" + w.BRANCH,
            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1"}

class MetadataControls(unittest.TestCase):
    def test_push_metadata_only_not_a_physical_result(self):
        observed = w.push_identity(env(), HEAD, event())
        self.assertEqual(observed["head"], HEAD)
        self.assertEqual(observed["event"], "push")
        self.assertNotIn("archived_object_native_arm64_qualified", observed)
        self.assertNotIn("original_hosted_pr_gate_qualified", observed)

    def test_event_environment_refuses_wrong_scope(self):
        for key, bad in (("GITHUB_ACTIONS", "false"), ("RUNNER_ENVIRONMENT", "self-hosted"),
                         ("RUNNER_OS", "macOS"), ("RUNNER_ARCH", "X64"),
                         ("EXPECTED_RUNNER_ARCH", "X64"), ("GITHUB_REPOSITORY", "other/repo"),
                         ("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_REF", "refs/heads/main"),
                         ("GITHUB_SHA", BEFORE), ("GITHUB_WORKFLOW_SHA", BEFORE),
                         ("GITHUB_WORKFLOW_REF", w.REPOSITORY + "/other.yml@" + w.BRANCH),
                         ("GITHUB_RUN_ID", "0"), ("GITHUB_RUN_ATTEMPT", "01")):
            with self.subTest(key=key):
                e = env()
                e[key] = bad
                with self.assertRaises(ValueError):
                    w.push_identity(e, HEAD, event())

    def test_event_payload_refusals(self):
        for key, bad in (("ref", "refs/heads/main"), ("before", "0" * 40),
                         ("before", HEAD), ("after", BEFORE), ("created", True),
                         ("deleted", True), ("forced", True),
                         ("repository", {"full_name": "other/repo"}),
                         ("head_commit", {"id": BEFORE})):
            with self.subTest(key=key):
                value = event()
                value[key] = bad
                with self.assertRaises(ValueError):
                    w.push_identity(env(), HEAD, value)

    def test_platform_refusals_without_native_replay(self):
        for system, machine, pointer_bytes in (("Linux", "x86_64", 8),
                                               ("Darwin", "arm64", 8),
                                               ("Linux", "aarch64", 4)):
            with self.subTest(system=system, machine=machine):
                with self.assertRaises(ValueError):
                    w.platform_identity(system, machine, pointer_bytes)

    def test_incomplete_primary_report_never_promotes(self):
        for result in ({}, {"schema": "trnm.hia.experimental.m00-market-reputation-native-replay.v1",
                           "status": "finite_m00_scalar_native_replay_pass",
                           "architecture": "aarch64", "mode": "hosted"},
                       {"schema": "trnm.hia.experimental.m00-market-reputation-native-replay.v1",
                        "status": "finite_m00_scalar_native_replay_pass",
                        "architecture": "aarch64", "mode": "local"}):
            with self.assertRaises(ValueError):
                w.primary_report(result, HEAD, TREE, {}, set())

    def test_failure_summary_stays_nonqualifying(self):
        report = w.failure_summary("archived_object_local_replay", "ValueError")
        self.assertEqual(report["status"], "FAIL")
        for key in ("archived_object_native_arm64_qualified", "original_hosted_pr_gate_qualified",
                    "physical_bare_metal_asserted", "selected_ordinary_consumer_qualified",
                    "whole_m00_qualified", "whole_chain_qualified", "stock_cross_target_gate_qualified",
                    "production_activation"):
            self.assertIs(report[key], False)

if __name__ == "__main__":
    unittest.main()
