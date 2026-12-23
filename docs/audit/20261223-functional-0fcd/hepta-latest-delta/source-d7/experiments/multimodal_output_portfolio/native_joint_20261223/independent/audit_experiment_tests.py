import copy
import csv
import gzip
import io
import json
import math
import stat
import sys
import tempfile
import unittest
import warnings
import zipfile

import audit_experiment as auditor


def differences():
    return {"numeric_comparisons": 0, "maximum_absolute_difference": 0.0, "maximum_difference_location": None}


def count_fixture():
    config = dict(auditor.CONFIG, replications=2)
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(auditor.COUNTS_HEADER)
    for sample_index, sample_size in enumerate((8, 32, 128, 512)):
        for replicate_index in range(2):
            for context_index in range(41):
                if context_index == 0 or replicate_index == 0 and context_index < 40:
                    counts = [0, sample_size, 0, 0]
                elif replicate_index == 0:
                    counts = [0, 0, 0, sample_size]
                else:
                    counts = [sample_size, 0, 0, 0]
                seed = (20261223 + 104729 * replicate_index) * 10000 + sample_index * 1000 + context_index
                writer.writerow([replicate_index, sample_size, context_index, seed, *counts])
    return stream.getvalue().encode(), config


def archive_fixture():
    payloads = {name: b"{}" for name in auditor.MEMBER_LIMITS if name != "run_manifest.json"}
    payloads["experiment.py"] = (auditor.BASE_DIRECTORY.parent / "cloud" / "experiment.py").read_bytes()
    manifest = {
        "schema": "synthetic-joint-run-manifest-v1",
        "started_at_utc": "2026-12-23T00:00:00+00:00", "finished_at_utc": "2026-12-23T00:00:01+00:00",
        "wall_seconds": 1.0, "cpu_seconds": 1.0, "python_version": "3.12.16",
        "system": "qualification", "machine": "qualification", "logical_cpu_count": 1,
        "source_sha256": auditor.SOURCE_SHA256, "smoke_run": False,
        "numerical_validation_passed": True, "cloud_execution_requires_separate_provider_receipt": True,
        "files": [{"path": name, "bytes": len(contents), "sha256": auditor.digest(contents)} for name, contents in payloads.items()],
    }
    payloads["run_manifest.json"] = json.dumps(manifest).encode()
    return payloads


class IndependentAuditQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_bytes, cls.config = count_fixture()
        cls.roots, cls.contexts, cls.summary, cls.root_moments = auditor.reconstruct(cls.fixture_bytes, cls.config)

    def test_closed_form_root_and_distinct_seed_mixture(self):
        continue_moment = (1 + math.cosh(1)) / 2
        mostly_stop_moment = (1 + 40 * math.exp(0.2)) / 41
        expected_values = [-math.log(continue_moment), -math.log(mostly_stop_moment)]
        expected_mixture = -math.log((continue_moment + mostly_stop_moment) / 2)
        for method in ("empirical_joint", "marginal_product", "risk_neutral"):
            records = self.roots["8"][method]
            for observed, expected in zip(records["root_ce"], expected_values):
                self.assertAlmostEqual(observed, expected, places=14)
            self.assertGreater(abs(records["root_ce"][0] - records["mean_conditional_ce"][0]), 0.001)
            statistics = self.summary["results_by_sample_size"]["8"]["methods"][method]
            self.assertAlmostEqual(statistics["training_seed_mixture_root_ce"], expected_mixture, places=14)
            self.assertGreater(abs(expected_mixture - statistics["root_ce"]["mean"]), 0.0001)

    def test_same_marginals_opposite_joint_decisions(self):
        aligned = auditor.training_scores([16, 0, 0, 16])
        opposed = auditor.training_scores([0, 16, 16, 0])
        self.assertLess(aligned["empirical_joint"], -0.2)
        self.assertGreater(opposed["empirical_joint"], -0.2)
        self.assertEqual(aligned["marginal_product"], opposed["marginal_product"])
        self.assertAlmostEqual(aligned["empirical_joint"], -math.log(math.cosh(1)), places=14)
        self.assertEqual(opposed["empirical_joint"], 0.0)

    def test_bad_counts_seed_identity_and_support_rejected(self):
        valid = ["0", "8", "0", "202612230000", "0", "4", "4", "0"]
        auditor.verify_count_row(valid, 0, auditor.CONFIG)
        changes = ((4, "-1"), (5, "5"), (3, "202612230001"), (0, "1"), (1, "32"), (4, "1"), (5, "04"))
        for field_index, replacement in changes:
            with self.subTest(field_index=field_index, replacement=replacement):
                altered = valid.copy()
                altered[field_index] = replacement
                with self.assertRaises(auditor.AuditError):
                    auditor.verify_count_row(altered, 0, auditor.CONFIG)
        with self.assertRaises(auditor.AuditError):
            auditor.verify_count_row(valid, 1, auditor.CONFIG)
        unsupported = ["0", "8", "0", "202612230000", "1", "3", "4", "0"]
        with self.assertRaisesRegex(auditor.AuditError, "support"):
            auditor.verify_count_row(unsupported, 0, auditor.CONFIG)

    def test_incomplete_duplicate_and_extra_record_sets_rejected(self):
        rows = self.fixture_bytes.splitlines(keepends=True)
        for altered in (b"".join(rows[:-1]), b"".join([*rows, rows[-1]]), b"".join([rows[0], rows[1], *rows[1:-1]])):
            with self.assertRaises(auditor.AuditError):
                auditor.reconstruct(altered, self.config)

    def test_policy_bit_and_root_conditional_swaps_rejected(self):
        altered = copy.deepcopy(self.roots)
        altered["8"]["empirical_joint"]["continue_bits"][0] = "0" * 41
        with self.assertRaises(auditor.AuditError):
            auditor.compare(altered, self.roots, "roots", differences())
        altered = copy.deepcopy(self.roots)
        altered["8"]["empirical_joint"]["root_ce"][0] = altered["8"]["empirical_joint"]["mean_conditional_ce"][0]
        with self.assertRaises(auditor.AuditError):
            auditor.compare(altered, self.roots, "roots", differences())

    def test_mixture_definition_and_summary_corruption_rejected(self):
        altered = copy.deepcopy(self.summary)
        method = altered["results_by_sample_size"]["8"]["methods"]["empirical_joint"]
        method["training_seed_mixture_root_ce"] = method["root_ce"]["mean"]
        with self.assertRaises(auditor.AuditError):
            auditor.compare(altered, self.summary, "summary", differences())
        altered = copy.deepcopy(self.contexts)
        altered[0]["continue_count"] += 1
        with self.assertRaises(auditor.AuditError):
            auditor.compare(altered, self.contexts, "contexts", differences())

    def test_seed_schedule_and_nonfinite_json_rejected(self):
        seeds = auditor.expected_seeds(auditor.CONFIG)
        altered = copy.deepcopy(seeds)
        altered["replicate_seeds"][1] += 1
        with self.assertRaises(auditor.AuditError):
            auditor.compare(altered, seeds, "seeds", differences(), tolerance=0.0)
        for contents in (b'{"duplicated": 1, "duplicated": 2}', b'{"value": NaN}'):
            with self.assertRaises(auditor.AuditError):
                auditor.load_json(contents)
        with self.assertRaises(auditor.AuditError):
            auditor.compare(float("inf"), 1.0, "numeric", differences())

    def test_manifest_hash_size_source_and_membership_rejected(self):
        payloads = archive_fixture()
        auditor.verify_manifest(payloads)
        for mutation in ("hash", "size", "duplicate", "source"):
            with self.subTest(mutation=mutation):
                altered = payloads.copy()
                manifest = json.loads(payloads["run_manifest.json"])
                if mutation == "hash":
                    manifest["files"][1]["sha256"] = "0" * 64
                elif mutation == "size":
                    manifest["files"][1]["bytes"] += 1
                elif mutation == "duplicate":
                    manifest["files"][1] = manifest["files"][0]
                else:
                    altered["experiment.py"] += b"\n"
                altered["run_manifest.json"] = json.dumps(manifest).encode()
                with self.assertRaises(auditor.AuditError):
                    auditor.verify_manifest(altered)

    def test_archive_paths_duplicates_types_and_size_rejected(self):
        payloads = archive_fixture()
        cases = {"valid": list(payloads.items())}
        cases["traversal"] = [*payloads.items(), ("../outside", b"unexpected")]
        cases["duplicate"] = [*payloads.items(), ("config.json", b"{}")]
        cases["missing"] = [(name, contents) for name, contents in payloads.items() if name != "seeds.json"]
        cases["oversize"] = [(name, b"!" * (auditor.MEMBER_LIMITS[name] + 1) if name == "config.json" else contents) for name, contents in payloads.items()]
        linked = zipfile.ZipInfo("config.json")
        linked.create_system = 3
        linked.external_attr = (stat.S_IFLNK | 0o777) << 16
        cases["symlink"] = [(linked if name == "config.json" else name, contents) for name, contents in payloads.items()]
        with tempfile.TemporaryDirectory(prefix="qualification-", dir=auditor.BASE_DIRECTORY) as directory:
            for name, entries in cases.items():
                with self.subTest(name=name):
                    archive_path = auditor.Path(directory) / (name + ".zip")
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", UserWarning)
                        with zipfile.ZipFile(archive_path, "x", zipfile.ZIP_DEFLATED) as archive:
                            for entry_name, contents in entries:
                                archive.writestr(entry_name, contents)
                    if name == "valid":
                        observed, receipt = auditor.read_archive(archive_path)
                        self.assertEqual(observed, payloads)
                        self.assertGreater(receipt["bytes"], 0)
                    else:
                        with self.assertRaises(auditor.AuditError):
                            auditor.read_archive(archive_path)

    def test_nested_gzip_expansion_bound(self):
        self.assertEqual(auditor.inflate(gzip.compress(b"abc"), 3, "fixture"), b"abc")
        with self.assertRaises(auditor.AuditError):
            auditor.inflate(gzip.compress(b"!" * 129), 128, "fixture")


if __name__ == "__main__":
    started_at = auditor.timestamp()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(IndependentAuditQualification)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {
        "scope": "deterministic local checker qualification, not an experiment run",
        "started_at_utc": started_at, "finished_at_utc": auditor.timestamp(),
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "passed": result.wasSuccessful(),
        "counterexamples": ["same marginals with different joint pairing", "negative or wrong-N counts", "wrong seed or record identity", "missing/duplicate/extra rows", "unsupported endpoint count", "wrong policy bits", "root/conditional metric substitution", "seed mixture replaced by arithmetic mean", "aggregate mutation", "manifest hash/size/source/member mismatch", "ZIP traversal/duplicate/missing/symlink/oversize", "nested gzip expansion", "duplicate JSON keys/nonfinite values"],
        "full_bundle_read": False, "producer_imported_or_executed": False,
    }
    auditor.write_json(auditor.BASE_DIRECTORY / "qualification_summary.json", report)
    print(json.dumps(report, allow_nan=False))
    sys.exit(0 if result.wasSuccessful() else 1)
