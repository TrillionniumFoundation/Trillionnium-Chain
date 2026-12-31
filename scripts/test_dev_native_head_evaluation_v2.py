"""Restored V2 regression source, frozen after original draft recovery.

This is a new test source, not a reconstruction of the unavailable original
17-control file. Native tests require the actual Linux evaluator and original
build manifest. No protocol fixture is installed as an executable producer.
"""
from copy import deepcopy
from itertools import combinations
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import dev_native_head_evaluation as native
import dev_native_head_evaluation_v2 as v2
import dev_native_head_partitions_v2 as partitions


def head(generation, candidate=False):
    value = dict(cell_id="cell:partition-v2", generation=generation,
        encoder_digest=native.sha(b"partition-v2-fixture-encoder"),
        head_digest="1" * 64, input_width=2, action_width=2,
        action_ids=["read", "search"], weights_q24=[0, 0, native.Q24 if candidate else 0, 0, 0, 0, 0, 0],
        bias_q24=[0, 0, 0, 0], abstain_threshold_q24=0)
    value["head_digest"] = native.head_digest(value)
    return value


def row(role, index=0):
    offset = partitions.ROLES.index(role) * 10 + index
    features = [native.Q24, offset]
    return dict(task_id=f"{role}:task:{index}", cluster_id=f"{role}:cluster:{index}",
        source_event_sha256=native.sha(f"{role}:event:{index}".encode()),
        outcome_receipt_sha256=native.sha(f"{role}:outcome:{index}".encode()),
        features_q24=features, feature_digest=native.feature_digest(features),
        expected_action_id="search")


def admission(manifest):
    return dict(schema=v2.ADMISSION, operation_id="partition-v2:controlled", scope=v2.SCOPE,
        source_pair={"chain": {"commit": "8ec1f0edb1258f0a66386e58aba0ddc1a3df585c",
                              "tree": "3ffd163a4a083887192e5bd7cc45b739eb4bce95"},
                     "hepta": {"commit": "1" * 40, "tree": "2" * 40}},
        native_executable="/unavailable/actual-head-evaluator",
        native_executable_sha256=native.sha(b"declaration-only-not-an-executable"),
        native_build_manifest_sha256=native.sha(b"declaration-only-not-a-build"),
        semantic_pins={name: native.sha(name.encode()) for name in native.PINS},
        parent=head(1), candidate=head(2, True), partition_set=manifest,
        execution_limits=dict(wall_limit_ns=10**10, cpu_limit_ns=10**10,
            cleanup_grace_ms=1000, max_processes=32, max_log_bytes=1024 * 1024),
        selection_rule=dict(minimum_future_correct_gain=1, maximum_retention_regressions=0,
            candidate_max_cpu_over_parent_ns=5 * 10**9, candidate_max_wall_over_parent_ns=5 * 10**9))


class PartitionFixture:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.directory = self.root / "input-partitions"
        self.directory.mkdir(mode=0o700)
        self.rows = {role: ([] if role == "calibration" else [row(role)]) for role in partitions.ROLES}
        self.manifest = None
        self.write()

    def write(self):
        commitments = {}
        for role in partitions.ROLES:
            raw = b"".join(native.canonical(item) + b"\n" for item in self.rows[role])
            (self.directory / (role + ".jsonl")).write_bytes(raw)
            commitments[role] = dict(sha256=native.sha(raw), bytes=len(raw), rows=len(self.rows[role]))
        self.manifest = dict(schema=partitions.SCHEMA, partitions=commitments)
        return self.manifest

    def read(self):
        return partitions.read_partitions(self.directory, self.manifest, 2, ["read", "search"])

    def prepare(self):
        raw = native.canonical(admission(self.manifest)) + b"\n"
        return v2._prepare(raw, native.sha(raw), self.directory)


class RestoredPartitionV2Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.fixture = PartitionFixture(self.root)

    def test_complete_five_role_snapshot_keeps_private_original_bytes(self):
        snapshot = self.fixture.read()
        original = dict(snapshot.body_items())["training"]
        (self.fixture.directory / "training.jsonl").write_bytes(b"changed\n")
        self.assertEqual(dict(snapshot.body_items())["training"], original)
        self.assertEqual(snapshot.rows("training"), [row("training")])
        self.assertEqual(tuple(name for name, _ in snapshot.body_items()), partitions.ROLES)

    def test_empty_calibration_still_checks_digest_bytes_and_rows(self):
        original = deepcopy(self.fixture.manifest)
        for changes in (dict(sha256="f" * 64), dict(bytes=1), dict(rows=1)):
            self.fixture.manifest = deepcopy(original)
            self.fixture.manifest["partitions"]["calibration"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.fixture.read()

    def test_nonempty_calibration_is_verified_but_not_evaluated(self):
        self.fixture.rows["calibration"] = [row("calibration")]
        self.fixture.write()
        _, projected, snapshot = self.fixture.prepare()
        self.assertEqual(snapshot.rows("calibration"), [row("calibration")])
        self.assertEqual(len(projected["evaluation_rows"]), 2)
        self.assertNotIn(row("calibration")["task_id"],
                         {item["task_id"] for item in projected["evaluation_rows"]})

    def test_all_cross_role_identities_refuse_with_distinct_task_names(self):
        original = deepcopy(self.fixture.rows)
        original["calibration"] = [row("calibration")]
        for left, right in combinations(partitions.ROLES, 2):
            for key in partitions.IDENTITIES:
                self.fixture.rows = deepcopy(original)
                a, b = self.fixture.rows[left][0], self.fixture.rows[right][0]
                b[key] = a[key]
                if key == "feature_digest":
                    b["features_q24"] = list(a["features_q24"])
                self.fixture.write()
                with self.subTest(left=left, right=right, key=key), self.assertRaisesRegex(ValueError, "overlaps"):
                    self.fixture.read()

    def test_task_reuse_within_and_across_roles_refuses(self):
        original = deepcopy(self.fixture.rows)
        for duplicate_role in ("training", "next_use"):
            self.fixture.rows = deepcopy(original)
            extra = row(duplicate_role, 1)
            extra["task_id"] = self.fixture.rows["training"][0]["task_id"]
            self.fixture.rows[duplicate_role].append(extra)
            self.fixture.write()
            with self.subTest(role=duplicate_role), self.assertRaisesRegex(ValueError, "task repeated"):
                self.fixture.read()

    def test_same_role_provenance_and_feature_reuse_is_allowed(self):
        extra = deepcopy(self.fixture.rows["training"][0])
        extra["task_id"] = "training:second-occurrence"
        self.fixture.rows["training"].append(extra)
        self.fixture.write()
        self.assertEqual(len(self.fixture.read().rows("training")), 2)

    def test_full_training_and_calibration_numeric_rows_are_validated(self):
        original = deepcopy(self.fixture.rows)
        original["calibration"] = [row("calibration")]
        for role in ("training", "calibration"):
            for mutation in ("target", "bool-feature", "digest", "missing", "extra"):
                self.fixture.rows = deepcopy(original)
                value = self.fixture.rows[role][0]
                if mutation == "target": value["expected_action_id"] = "unknown"
                elif mutation == "bool-feature": value["features_q24"][0] = True
                elif mutation == "digest": value["feature_digest"] = "f" * 64
                elif mutation == "missing": del value["features_q24"]
                else: value["undeclared"] = 1
                self.fixture.write()
                with self.subTest(role=role, mutation=mutation), self.assertRaises(ValueError):
                    self.fixture.read()

    def test_independent_admission_pin_and_exact_roster_are_required(self):
        raw = native.canonical(admission(self.fixture.manifest))
        with self.assertRaisesRegex(ValueError, "independent V2 admission pin"):
            v2._prepare(raw, "f" * 64, self.fixture.directory)
        del self.fixture.manifest["partitions"]["calibration"]
        with self.assertRaisesRegex(ValueError, "complete partition roster"):
            self.fixture.read()

    def test_body_digest_size_rows_and_global_bounds_refuse(self):
        original = deepcopy(self.fixture.manifest)
        for field, value in (("sha256", "f" * 64), ("bytes", 1), ("rows", 2), ("rows", True)):
            self.fixture.manifest = deepcopy(original)
            self.fixture.manifest["partitions"]["training"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.fixture.read()
        oversized = deepcopy(original)
        for role in ("training", "future", "retention"):
            oversized["partitions"][role]["bytes"] = partitions.MAX_BODY_BYTES
        with self.assertRaisesRegex(ValueError, "complete partition byte"):
            partitions.validate_manifest(oversized)
        oversized = deepcopy(original)
        oversized["partitions"]["future"]["rows"] = 4096
        with self.assertRaisesRegex(ValueError, "combined native evaluation row"):
            partitions.validate_manifest(oversized)

    def test_jsonl_newline_empty_line_long_line_and_duplicate_keys_refuse(self):
        path = self.fixture.directory / "training.jsonl"
        original = path.read_bytes()
        for raw in (original[:-1], original + b"\n", b"x" * (partitions.MAX_LINE_BYTES + 1) + b"\n",
                    b'{"task_id":"a","task_id":"b"}\n', b'{"score":NaN}\n'):
            path.write_bytes(raw)
            self.fixture.manifest["partitions"]["training"] = dict(
                sha256=native.sha(raw), bytes=len(raw), rows=raw.count(b"\n") or 1)
            with self.subTest(raw_length=len(raw)), self.assertRaises(ValueError):
                self.fixture.read()

    def test_symlink_and_hardlinked_partition_files_refuse(self):
        path = self.fixture.directory / "training.jsonl"
        original = path.read_bytes()
        elsewhere = self.root / "outside.jsonl"
        elsewhere.write_bytes(original)
        for kind in ("symlink", "hardlink"):
            path.unlink()
            if kind == "symlink": path.symlink_to(elsewhere)
            else: os.link(elsewhere, path)
            with self.subTest(kind=kind), self.assertRaises((ValueError, OSError)):
                self.fixture.read()
            path.unlink()
            path.write_bytes(original)

    def test_direct_directory_symlink_and_relative_path_refuse(self):
        link = self.root / "linked-directory"
        link.symlink_to(self.fixture.directory, target_is_directory=True)
        for directory in (link, Path("relative")):
            with self.subTest(directory=str(directory)), self.assertRaises((ValueError, OSError)):
                partitions.read_partitions(directory, self.fixture.manifest, 2, ["read", "search"])

    def test_actual_child_replacement_during_descriptor_read_refuses(self):
        original_read = os.read
        target = self.fixture.directory / "training.jsonl"
        replacement = self.root / "replacement.jsonl"
        replacement.write_bytes(target.read_bytes())
        fired = False
        def controlled_read(fd, count):
            nonlocal fired
            result = original_read(fd, count)
            if not fired:
                fired = True
                os.replace(replacement, target)
            return result
        with patch.object(partitions.os, "read", side_effect=controlled_read):
            with self.assertRaisesRegex(ValueError, "changed during read"):
                self.fixture.read()
        self.assertTrue(fired)

    def test_actual_inplace_write_during_descriptor_read_refuses(self):
        original_read = os.read
        target = self.fixture.directory / "training.jsonl"
        before = target.stat()
        fired = False
        def controlled_read(fd, count):
            nonlocal fired
            result = original_read(fd, count)
            if not fired:
                fired = True
                with target.open("r+b") as writer:
                    writer.write(b"x")
                    writer.flush()
                    os.fsync(writer.fileno())
                os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns + 10000000))
            return result
        with patch.object(partitions.os, "read", side_effect=controlled_read):
            with self.assertRaisesRegex(ValueError, "changed during read"):
                self.fixture.read()
        self.assertTrue(fired)

    def test_manifest_returned_to_caller_is_not_live_snapshot_storage(self):
        snapshot = self.fixture.read()
        expected = snapshot.manifest()
        self.fixture.manifest["partitions"]["training"]["sha256"] = "f" * 64
        changed = snapshot.manifest()
        changed["partitions"]["training"]["rows"] = 999
        self.assertEqual(snapshot.manifest(), expected)

    def test_parent_candidate_replay_uses_same_verified_evaluation_inputs(self):
        _, projected, snapshot = self.fixture.prepare()
        left = native.request_for(projected, projected["parent"], projected["evaluation_rows"])
        right = native.request_for(projected, projected["candidate"], projected["evaluation_rows"])
        self.assertEqual(left["queries"], right["queries"])
        self.assertNotEqual(left["head"]["generation"], right["head"]["generation"])
        self.assertEqual(snapshot.rows("training")[0]["features_q24"], row("training")["features_q24"])
        self.assertNotIn("features_q24", projected["training_rows"][0])

    def test_actual_execute_entry_rejects_overlap_before_any_child(self):
        self.fixture.rows["next_use"][0]["features_q24"] = list(self.fixture.rows["training"][0]["features_q24"])
        self.fixture.rows["next_use"][0]["feature_digest"] = self.fixture.rows["training"][0]["feature_digest"]
        self.fixture.write()
        raw = native.canonical(admission(self.fixture.manifest)) + b"\n"
        source = self.root / "admission.json"
        source.write_bytes(raw)
        with patch.object(native, "measure_arm") as child:
            with self.assertRaisesRegex(ValueError, "feature_digest overlaps"):
                v2.execute(source, self.fixture.directory, self.root / "unused-build.json",
                           self.root / "never-created", native.sha(raw))
            child.assert_not_called()
        self.assertFalse((self.root / "never-created").exists())

    def test_actual_review_entry_checks_training_body_before_archive_claims(self):
        archive = self.root / "retained"
        archive.mkdir()
        body = archive / "partitions"
        self.fixture.directory.rename(body)
        self.fixture.directory = body
        raw = native.canonical(admission(self.fixture.manifest)) + b"\n"
        (archive / "ADMISSION.json").write_bytes(raw)
        path = body / "training.jsonl"
        path.write_bytes(path.read_bytes().replace(b"search", b"xxxxxx"))
        with self.assertRaisesRegex(ValueError, "partition body digest differs"):
            v2.review(archive, native.sha(raw))


class ActualPartitionV2NativeTests(unittest.TestCase):
    def setUp(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("actual owned collector requires the original Linux host")
        if not os.environ.get("TRNM_NATIVE_HEAD_EVAL") or not os.environ.get("TRNM_NATIVE_HEAD_BUILD_MANIFEST"):
            self.skipTest("actual native evaluator and original build manifest are required")
        kept = os.environ.get("TRNM_NATIVE_V2_TEST_ARTIFACTS")
        if kept:
            self.root = Path(kept).resolve() / self._testMethodName
            self.root.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            self.root = Path(temporary.name).resolve()
        self.fixture = PartitionFixture(self.root)

    def execute(self, *, noupdate=False):
        declared = admission(self.fixture.manifest)
        build_raw = native.owned.read_bytes(os.environ["TRNM_NATIVE_HEAD_BUILD_MANIFEST"])
        build = native.owned.decode(build_raw)
        executable = Path(os.environ["TRNM_NATIVE_HEAD_EVAL"]).resolve()
        declared["source_pair"]["hepta"] = build["git_anchor"]
        declared["native_executable"] = str(executable)
        declared["native_executable_sha256"] = native.sha(native.owned.read_bytes(executable, 512 * 1024 * 1024))
        declared["native_build_manifest_sha256"] = native.sha(build_raw)
        native.validate_build(build_raw, declared)
        if noupdate:
            declared["candidate"]["weights_q24"] = list(declared["parent"]["weights_q24"])
            declared["candidate"]["head_digest"] = native.head_digest(declared["candidate"])
        raw = native.canonical(declared) + b"\n"
        (self.root / "admission.json").write_bytes(raw)
        (self.root / "build.json").write_bytes(build_raw)
        result = v2.execute(self.root / "admission.json", self.fixture.directory,
                            self.root / "build.json", self.root / "run", native.sha(raw))
        self.assertEqual(v2.review(self.root / "run", native.sha(raw)), result)
        return result, native.sha(raw)

    def test_actual_three_cold_arms_and_complete_partition_readback(self):
        result, pin = self.execute()
        self.assertEqual(result["selection"]["decision"], "Selection")
        self.assertEqual(result["next_use"]["correct"], 1)
        self.assertEqual(result["partition_rows"], {"training": 1, "calibration": 0,
                          "future": 1, "retention": 1, "next_use": 1})
        self.assertGreater(result["total_owned_cpu_ns"], 0)
        for flag in native.FALSE_FLAGS:
            self.assertIs(result[flag], False)
        (self.fixture.directory / "training.jsonl").write_bytes(b"external-source-changed\n")
        self.assertEqual(v2.review(self.root / "run", pin), result)

    def test_actual_noupdate_retains_parent_for_later_use(self):
        result, _ = self.execute(noupdate=True)
        self.assertEqual(result["selection"]["decision"], "NoUpdate")
        self.assertEqual(result["next_use"]["correct"], 0)

    def test_actual_retained_training_and_calibration_tampering_refuses(self):
        self.fixture.rows["calibration"] = [row("calibration")]
        self.fixture.write()
        result, pin = self.execute()
        for role in ("training", "calibration"):
            path = self.root / "run/partitions" / (role + ".jsonl")
            original = path.read_bytes()
            path.write_bytes(original.replace(b"search", b"xxxxxx"))
            forged = deepcopy(result)
            forged["artifacts"] = native.inventory(self.root / "run")
            (self.root / "run/COMPLETION.json").write_bytes(native.canonical(forged) + b"\n")
            with self.subTest(role=role), self.assertRaises(ValueError):
                v2.review(self.root / "run", pin)
            path.write_bytes(original)
            (self.root / "run/COMPLETION.json").write_bytes(native.canonical(result) + b"\n")
        self.assertEqual(v2.review(self.root / "run", pin), result)


if __name__ == "__main__":
    unittest.main()
