"""Independent raw-row relations, retained PFT semantics and adversarial inputs."""
from copy import deepcopy
from fractions import Fraction
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pft_candidate_readback as identity
import pft_normal_equation_readback as normal
import pft_raw_statistics_readback as raw_reader


def digest(value):
    return identity.sha(identity.canonical(value))


def fraction_solve(a, b):
    """Exact-rational synthetic oracle, independent of production float solves."""
    n, m = len(a), len(b[0])
    rows = [[Fraction(value) for value in row + target] for row, target in zip(a, b)]
    for col in range(n):
        pivot = next(row for row in range(col, n) if rows[row][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [value / divisor for value in rows[col]]
        for row in range(n):
            if row != col:
                factor = rows[row][col]
                rows[row] = [left - factor * right for left, right in zip(rows[row], rows[col])]
    return [[float(value) for value in row[n:n + m]] for row in rows]


def fixture(datasets=None):
    datasets = datasets or [([[1., 0.], [0., 2.], [1., 1.]], [[2., 1.], [4., -1.], [3., 0.]]),
                            ([[2., 1.], [-1., 1.]], [[1., 2.], [-2., 3.]])]
    d, m = len(datasets[0][0][0]), len(datasets[0][1][0])
    contract = dict(schema="pft-online-statistics-v1", model_family=identity.MODEL_FAMILY, epoch=0,
                    dimension=d, outputs=m, regularizer=1.0, dtype="float64",
                    aggregation="sum-f64-canonical-batch-id", statistics_validation="augmented-psd-rtol-1e-10-v1",
                    **{field: identity.sha(field.encode()) for field in identity.DIGEST_FIELDS})
    contract_pin = digest(contract)
    packets, shards = [], []
    for number, (features, targets) in enumerate(datasets):
        labels = [identity.sha(f"batch-{number}-row-{row}".encode()) for row in range(len(features))]
        ordered = sorted(zip(labels, features, targets))
        labels, features, targets = map(list, zip(*ordered))
        x, y = list(zip(*features)), list(zip(*targets))
        # Exact real products and sums, rounded only at the serialized boundary.
        def gram(left, right):
            return [[float(sum((Fraction(a) * Fraction(b) for a, b in zip(i, j)), Fraction()))
                     for j in right] for i in left]
        source = identity.sha(f"synthetic-source-{number}".encode())
        body = dict(contract_sha256=contract_pin, batch_id=f"batch-{number}", source_sha256=source,
                    sample_ids=labels, count=len(labels), gram=gram(x, x), rhs=gram(x, y), yty=gram(y, y))
        packets.append(dict(body=body, payload_sha256=digest(body)))
        shards.append(dict(batch_id=body["batch_id"], source_sha256=source,
                           sample_ids=labels, features=features, targets=targets))
    a = [[sum(Fraction(p["body"]["gram"][i][j]) for p in packets) + int(i == j) for j in range(d)] for i in range(d)]
    b = [[sum(Fraction(p["body"]["rhs"][i][j]) for p in packets) for j in range(m)] for i in range(d)]
    weights = fraction_solve(a, b)
    candidate = dict(schema="pft-online-candidate-v1", contract=contract,
                     contract_sha256=contract_pin, contract_canonical_json=identity.canonical(contract).decode(),
                     count=sum(len(s["sample_ids"]) for s in shards), revision=len(shards),
                     weight_shape=[d, m], weight=weights, weight_encoding="float64-le-c-rowmajor")
    raw = dict(schema=raw_reader.RAW_SCHEMA, contract_sha256=contract_pin,
               **{key: contract[key] for key in ("feature_program_sha256", "normalization_sha256", "time_semantics_sha256")},
               shards=shards)
    return candidate, packets, raw


def encode(candidate, packets, raw):
    candidate, packets, raw = deepcopy((candidate, packets, raw))
    for packet in packets:
        packet["payload_sha256"] = digest(packet["body"])
    head = dict(contract_sha256=candidate["contract_sha256"],
                batches=sorted([p["body"]["batch_id"], p["payload_sha256"]] for p in packets))
    candidate.update(head=digest(head), head_material_canonical_json=identity.canonical(head).decode(),
                     revision=len(packets), weight_sha256=identity.sha(b"".join(
                         struct.pack("<d", value) for row in candidate["weight"] for value in row)))
    candidate_bytes, packets_bytes, raw_bytes = map(identity.canonical, (candidate, packets, raw))
    expected_candidate = dict(schema=identity.EXPECTED_SCHEMA, model_family=identity.MODEL_FAMILY,
                              candidate_sha256=identity.sha(candidate_bytes),
                              parent_model_sha256=candidate["contract"]["parent_model_sha256"],
                              **{key: candidate[key] for key in ("contract_sha256", "head", "weight_sha256")})
    expected = dict(schema=raw_reader.EXPECTED_SCHEMA, protocol_sha256=raw_reader.PROTOCOL_SHA256,
                    normal_equations=dict(schema=normal.EXPECTED_SCHEMA, protocol_sha256=normal.PROTOCOL_SHA256,
                                          candidate=expected_candidate, contributions_sha256=identity.sha(packets_bytes)),
                    raw_shards_sha256=identity.sha(raw_bytes))
    return candidate_bytes, packets_bytes, raw_bytes, expected


class RawStatisticsTests(unittest.TestCase):
    def setUp(self):
        self.candidate, self.packets, self.raw = fixture()

    def check(self):
        return raw_reader.verify_raw_statistics(*encode(self.candidate, self.packets, self.raw))

    def test_exact_rational_rows_link_all_statistics_and_same_candidate(self):
        report = self.check()
        self.assertTrue(report["same_candidate_relation_and_normal_equations_verified"])
        self.assertEqual(report["supplied_samples"], 5)
        self.assertEqual(report["supplied_numeric_elements"], 20)
        self.assertEqual(report["multiply_terms"], 50)
        self.assertEqual(report["dot_products_computed"], 20)
        for matrix in report["matrix_comparisons"].values():
            self.assertEqual(matrix["entries_checked"], 8)
            self.assertEqual(matrix["mismatched_entries"], 0)
        for field in normal.FALSE_CLAIMS:
            self.assertIs(report[field], False)
            self.assertIs(report["normal_equations"][field], False)

    def test_frozen_profile_identity_matches_constants(self):
        profile = Path(raw_reader.__file__).resolve().parents[1] / "config/pon/pft-raw-statistics-profile-v1.json"
        self.assertEqual(identity.sha(profile.read_bytes()), raw_reader.PROTOCOL_SHA256)
        self.assertEqual(profile.read_bytes(), identity.canonical(raw_reader.PROTOCOL))

    def test_consistent_fabricated_equations_do_not_match_real_rows(self):
        self.candidate, self.packets, self.raw = fixture([([[1.]], [[1.]])])
        self.packets[0]["body"]["gram"] = [[-2.]]
        self.candidate["weight"] = [[-1.]]
        report = self.check()
        self.assertTrue(report["normal_equations"]["normal_equations_consistent_with_supplied_bound_statistics"])
        self.assertFalse(report["numerical_statistics_match_supplied_rows"])
        self.assertFalse(report["same_candidate_relation_and_normal_equations_verified"])
        self.assertEqual(report["matrix_comparisons"]["gram"]["mismatched_entries"], 1)

    def test_every_gram_rhs_and_yty_entry_is_independently_checked(self):
        for name in ("gram", "rhs", "yty"):
            original = deepcopy(self.packets)
            self.packets[0]["body"][name][0][0] += 1.0
            with self.subTest(name=name):
                report = self.check()
                self.assertFalse(report["numerical_statistics_match_supplied_rows"])
                self.assertEqual(report["matrix_comparisons"][name]["mismatched_entries"], 1)
            self.packets = original

    def test_unchanged_raw_relation_cannot_hide_a_wrong_solver_output(self):
        self.candidate["weight"][0][0] += 1.0
        report = self.check()
        self.assertTrue(report["numerical_statistics_match_supplied_rows"])
        self.assertFalse(report["same_candidate_relation_and_normal_equations_verified"])

    def test_rehashing_feature_or_target_does_not_repair_stale_statistics(self):
        original = deepcopy(self.raw)
        for field in ("features", "targets"):
            self.raw["shards"][0][field][0][0] += 0.5
            with self.subTest(field=field):
                self.assertFalse(self.check()["numerical_statistics_match_supplied_rows"])
            self.raw = deepcopy(original)

    def test_sample_order_and_labels_are_bound_to_contributions(self):
        for change in (lambda s: s["sample_ids"].reverse(),
                       lambda s: s.__setitem__("source_sha256", "f" * 64),
                       lambda s: s.__setitem__("batch_id", "missing-batch")):
            original = deepcopy(self.raw)
            change(self.raw["shards"][0])
            with self.assertRaises(ValueError):
                self.check()
            self.raw = original

    def test_target_pairing_is_checked_even_when_yty_is_identical(self):
        self.raw["shards"][0]["targets"].reverse()
        report = self.check()
        self.assertEqual(report["matrix_comparisons"]["yty"]["mismatched_entries"], 0)
        self.assertGreater(report["matrix_comparisons"]["rhs"]["mismatched_entries"], 0)

    def test_missing_extra_duplicate_and_foreign_shards_refuse(self):
        original = deepcopy(self.raw)
        for shards in (original["shards"][:1], original["shards"] + [original["shards"][0]],
                       [original["shards"][0], original["shards"][0]]):
            self.raw["shards"] = shards
            with self.assertRaises(ValueError):
                self.check()

    def test_feature_contract_labels_and_raw_pin_cannot_be_substituted(self):
        for key in ("contract_sha256", "feature_program_sha256", "normalization_sha256", "time_semantics_sha256"):
            original = self.raw[key]
            self.raw[key] = "f" * 64
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check()
            self.raw[key] = original
        candidate, packets, rows, expected = encode(self.candidate, self.packets, self.raw)
        expected["raw_shards_sha256"] = "e" * 64
        with self.assertRaisesRegex(ValueError, "BUNDLE_PIN"):
            raw_reader.verify_raw_statistics(candidate, packets, rows, expected)

    def test_duplicate_json_nonfinite_and_underflow_literals_refuse(self):
        for bad in (b'{"x":1,"x":2}', b'{"x":{"a":1,"a":2}}', b'{"x":NaN}',
                    b'{"x":Infinity}', b'{"x":-Infinity}', b'{"x":1e999}', b'{"x":1e-999}'):
            with self.subTest(raw=bad), self.assertRaises(ValueError):
                raw_reader.decode(bad, 4096)
        self.assertEqual(raw_reader.decode(b'{"x":-0e-999}', 4096), {"x": -0.0})

    def test_boolean_numeric_rows_and_wrong_dimensions_refuse(self):
        for field, value in (("features", True), ("targets", False)):
            original = self.raw["shards"][0][field][0][0]
            self.raw["shards"][0][field][0][0] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check()
            self.raw["shards"][0][field][0][0] = original
        self.raw["shards"][0]["features"][0].append(1.)
        with self.assertRaisesRegex(ValueError, "MATRIX_COLUMNS"):
            self.check()

    def test_zero_norm_has_no_absolute_tolerance_floor(self):
        self.candidate, self.packets, self.raw = fixture([([[0.], [0.]], [[0.], [0.]])])
        self.packets[0]["body"]["yty"] = [[1e-200]]
        report = self.check()
        self.assertTrue(report["normal_equations"]["normal_equations_consistent_with_supplied_bound_statistics"])
        self.assertFalse(report["numerical_statistics_match_supplied_rows"])
        self.assertTrue(report["matrix_comparisons"]["yty"]["zero_reference_mismatch"])

    def test_fixed_rounding_allowance_accepts_one_ulp_but_refuses_larger_change(self):
        original = self.packets[0]["body"]["yty"][0][0]
        self.packets[0]["body"]["yty"][0][0] = math.nextafter(original, math.inf)
        self.assertTrue(self.check()["numerical_statistics_match_supplied_rows"])
        self.packets[0]["body"]["yty"][0][0] = original * (1 + 1e-10)
        self.assertFalse(self.check()["numerical_statistics_match_supplied_rows"])

    def test_product_range_and_cancellation_are_explicit(self):
        value, _, _ = raw_reader._dot([1e16, 1., -1e16], [1., 1., 1.])
        self.assertEqual(value, 1.)
        for left, right in (([1e308], [2.]), ([1e-200], [1e-200]), ([5e-324], [1.])):
            with self.subTest(left=left), self.assertRaises(ValueError):
                raw_reader._dot(left, right)

    def test_limits_refuse_before_dot_work(self):
        args = encode(self.candidate, self.packets, self.raw)
        with patch.object(raw_reader, "MAX_MULTIPLY_TERMS", 49), patch.object(raw_reader, "_dot") as dot:
            # Preserve the original independently frozen profile check; only the
            # resource implementation is shrunk to reach the admission guard.
            with self.assertRaisesRegex(ValueError, "MULTIPLY_TERM_LIMIT"):
                raw_reader.verify_raw_statistics(*args)
            dot.assert_not_called()
        with patch.object(raw_reader, "MAX_RAW_NUMERIC_ELEMENTS", 19), patch.object(raw_reader, "_dot") as dot:
            with self.assertRaisesRegex(ValueError, "NUMERIC_ELEMENT_LIMIT"):
                raw_reader.verify_raw_statistics(*args)
            dot.assert_not_called()

    def test_cli_keeps_refusal_and_preserves_existing_receipt(self):
        candidate, packets, rows, expected = encode(self.candidate, self.packets, self.raw)
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ("candidate", "packets", "rows", "expected", "receipt")]
            for path, content in zip(paths, (candidate, packets, rows, identity.canonical(expected))):
                path.write_bytes(content)
            command = [sys.executable, "-B", raw_reader.__file__, *map(str, paths)]
            done = subprocess.run(command, capture_output=True, timeout=15)
            self.assertEqual(done.returncode, 0, done.stderr)
            receipt = paths[-1].read_bytes()
            collision = subprocess.run(command, capture_output=True, timeout=15)
            self.assertNotEqual(collision.returncode, 0)
            self.assertEqual(paths[-1].read_bytes(), receipt)
            paths[2].write_bytes(b'{"x":1,"x":2}')
            paths[-1] = Path(directory) / "refusal"
            failed = subprocess.run([sys.executable, "-B", raw_reader.__file__, *map(str, paths)],
                                    capture_output=True, timeout=15)
            self.assertEqual(failed.returncode, 2)
            report = identity.decode(paths[-1].read_bytes())
            self.assertFalse(report["same_candidate_relation_and_normal_equations_verified"])
            self.assertEqual(report["error_code"], "PFT_RAW_BUNDLE_PIN")


if __name__ == "__main__":
    unittest.main()
