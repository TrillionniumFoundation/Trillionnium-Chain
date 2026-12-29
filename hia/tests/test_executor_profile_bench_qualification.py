"""Finite controls for exact ordinary Bench report validation."""
from datetime import datetime, timezone
from pathlib import Path
import unittest
from hia.platform.executor_profile_native_v1 import qualify_bench as q

def fixture(epoch=1700000000, elapsed=2, output_dir="/tmp/profile-bench-owned", changes=None):
    fields = {
        "workload": "Classic", "strategy": "Original", "txs": "1", "keys": "1",
        "read_fanout": "1", "write_every": "1", "persist_profile": "true",
        "groups": "1", "grouped": "1", "elapsed_ms": str(elapsed),
        "determinism.input_sha256": "0" * 64, "determinism.groups_sha256": "1" * 64,
        "determinism.repeats": "2", "determinism.replay_match": "true",
        "profile.report.workload": "Classic", "profile.report.strategy": "Original",
        "profile.report.txs": "1", "profile.report.keys": "1",
        "profile.report.read_fanout": "1", "profile.report.write_every": "1",
        "profile.report.persist_profile": "true", "profile.tx_count": "1",
        "profile.grouped_count": "1", "profile.group_count": "1",
        "profile.report.ungrouped_count": "0", "profile.report.grouping_complete": "true",
        "profile.report.coverage_ratio": "1.0000", "profile.report.capture_stamp_family": "epoch",
        "profile.report.capture_started_at_epoch": str(epoch),
        "profile.report.capture_started_at_iso":
            datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "profile.report.capture_stamp": str(epoch), "profile.report.capture_stamp_epoch": str(epoch),
        "profile.report.elapsed_ms": str(elapsed),
        "profile.report.artifact_basename": f"executor-profile-summary-{epoch}.txt",
        "profile.report.path": str(Path(output_dir) / f"executor-profile-summary-{epoch}.txt"),
        "profile.retry_stage_mix_entropy": "0.0000",
    }
    fields.update(changes or {})
    stdout = ("bench_parallel_grouping\n" + "".join(k + "=" + v + "\n"
                                                    for k, v in fields.items())).encode()
    return stdout, disk(stdout)

def disk(stdout):
    count = len(stdout.splitlines()) + 2
    prefix = stdout + f"profile.report.output_line_count={count}\nprofile.report.output_bytes=".encode()
    for total in range(len(prefix) + 2, len(prefix) + 64):
        value = prefix + str(total).encode() + b"\n"
        if len(value) == total:
            return value
    raise AssertionError("fixture metadata has no exact size")

def validate(stdout, persisted, epoch=1700000000, output_dir="/tmp/profile-bench-owned"):
    return q.validate_run(stdout, persisted, q.case_roster()[0], Path(output_dir),
                          epoch - 1, epoch + 1, 1000)

class BenchQualificationControls(unittest.TestCase):
    def test_complete_case_and_feature_roster(self):
        cases = q.case_roster()
        self.assertEqual(len(cases), 63)
        self.assertEqual(len({tuple(c.items()) for c in cases}), 63)
        self.assertEqual(q.PAIRINGS, (("default", "profile-only"), ("schedule-only", "both")))
        self.assertEqual(len(q.BENCH_METHODS), 50)
        self.assertEqual(len(set(q.BENCH_METHODS)), 50)

    def test_verified_dynamic_fields_and_derived_size_are_normalized(self):
        left = validate(*fixture())
        other_dir = "/tmp/another-longer-profile-bench-owned-directory"
        right = validate(*fixture(epoch=1700000010, elapsed=900, output_dir=other_dir),
                         epoch=1700000010, output_dir=other_dir)
        self.assertEqual(left[:2], right[:2])
        self.assertNotEqual(left[2]["actual_output_bytes"], right[2]["actual_output_bytes"])

    def test_self_describing_metadata_is_actual_file_length(self):
        stdout, persisted = fixture()
        fields, _ = q.parse_output(persisted)
        self.assertEqual(int(fields["profile.report.output_bytes"]), len(persisted))
        self.assertEqual(int(fields["profile.report.output_line_count"]), len(persisted.splitlines()))
        self.assertEqual(q.persisted_fixed_point(stdout), persisted)

    def test_wrong_iso_is_rejected_before_normalization(self):
        with self.assertRaises(ValueError):
            validate(*fixture(changes={"profile.report.capture_started_at_iso": "1970-01-01T00:00:00Z"}))

    def test_capture_outside_actual_interval_is_rejected(self):
        stdout, persisted = fixture()
        for first, last in ((1700000001, 1700000002), (1699999998, 1699999999)):
            with self.subTest(first=first), self.assertRaises(ValueError):
                q.validate_run(stdout, persisted, q.case_roster()[0],
                               Path("/tmp/profile-bench-owned"), first, last, 1000)

    def test_boolean_interval_is_rejected(self):
        stdout, persisted = fixture(epoch=0)
        with self.assertRaises(ValueError):
            q.validate_run(stdout, persisted, q.case_roster()[0],
                           Path("/tmp/profile-bench-owned"), False, 1, 1000)

    def test_elapsed_alias_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            validate(*fixture(changes={"profile.report.elapsed_ms": "3"}))

    def test_elapsed_outside_actual_duration_is_rejected(self):
        with self.assertRaises(ValueError):
            validate(*fixture(elapsed=1001))

    def test_capture_alias_mismatch_is_rejected(self):
        for key in ("profile.report.capture_stamp", "profile.report.capture_stamp_epoch"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(*fixture(changes={key: "1700000001"}))

    def test_report_path_cannot_escape_owned_output(self):
        with self.assertRaises(ValueError):
            validate(*fixture(changes={"profile.report.path": "/tmp/unowned/executor-profile-summary-1700000000.txt"}))

    def test_report_basename_must_match_actual_epoch(self):
        with self.assertRaises(ValueError):
            validate(*fixture(changes={"profile.report.artifact_basename": "executor-profile-summary-0.txt"}))

    def test_modified_persisted_counts_are_rejected(self):
        stdout, persisted = fixture()
        for old, new in ((b"profile.report.output_bytes=", b"profile.report.output_bytes=0"),
                         (b"profile.report.output_line_count=", b"profile.report.output_line_count=0")):
            with self.subTest(field=old), self.assertRaises(ValueError):
                validate(stdout, persisted.replace(old, new))

    def test_persisted_extra_line_is_rejected(self):
        stdout, persisted = fixture()
        with self.assertRaises(ValueError):
            validate(stdout, persisted + b"profile.unknown=1\n")

    def test_duplicate_stdout_field_is_rejected(self):
        stdout, _ = fixture()
        malformed = stdout + b"profile.retry_stage_mix_entropy=0.0000\n"
        with self.assertRaises(ValueError):
            validate(malformed, disk(malformed))

    def test_noncanonical_numbers_and_line_terminators_are_rejected(self):
        for value in ("01700000000", "-1", str(1 << 128)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate(*fixture(changes={"profile.report.capture_started_at_epoch": value}))
        stdout, persisted = fixture()
        for malformed in (stdout[:-1], stdout.replace(b"\n", b"\r\n")):
            with self.subTest(malformed=malformed[-32:]), self.assertRaises(ValueError):
                validate(malformed, persisted)

    def test_business_values_including_negative_zero_remain_exact(self):
        original = validate(*fixture())[:2]
        for value in ("-0.0000", "0.0001", "-1.0000"):
            with self.subTest(value=value):
                changed = validate(*fixture(changes={"profile.retry_stage_mix_entropy": value}))[:2]
                self.assertNotEqual(original, changed)

    def test_input_echo_and_coverage_are_not_normalized(self):
        for key, value in (("txs", "0"), ("profile.report.txs", "0"),
                           ("profile.group_count", "2"),
                           ("determinism.replay_match", "false"),
                           ("profile.report.grouping_complete", "false")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(*fixture(changes={key: value}))

    def test_unknown_business_field_is_preserved_and_compared(self):
        original = validate(*fixture())[:2]
        changed = validate(*fixture(changes={"profile.extra_metric": "123"}))[:2]
        self.assertNotEqual(original, changed)
        self.assertIn(b"profile.extra_metric=123\n", changed[0])

    def test_complete_output_field_order_is_preserved(self):
        stdout, _ = fixture()
        lines = stdout.splitlines(keepends=True)
        lines[1], lines[2] = lines[2], lines[1]
        reordered = b"".join(lines)
        self.assertNotEqual(validate(*fixture())[:2], validate(reordered, disk(reordered))[:2])

if __name__ == "__main__":
    unittest.main(verbosity=2)
