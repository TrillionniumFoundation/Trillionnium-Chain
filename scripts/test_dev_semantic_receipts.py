"""Reject rehashed receipts that contradict the original semantic producer."""
from copy import deepcopy
from pathlib import Path
import unittest

import dev_circuit_evaluation as evaluation


CAPTURE = Path(__file__).resolve().parents[1] / "evidence" / "cell-circuit-funded-evaluation-20261123"


class SemanticReceiptBindingsTests(unittest.TestCase):
    def setUp(self):
        self.listing = evaluation.read(CAPTURE / "SOURCE.json")
        self.sources = evaluation.semantic_sources(self.listing)
        self.task = evaluation.read(CAPTURE / "evaluation/REQUEST.json")["future"][0]
        self.row = evaluation.read(CAPTURE / "evaluation/candidate/0000.json")

    def rehash(self, outcome):
        outcome["receipt_sha256"] = evaluation.digest({
            key: value for key, value in outcome.items()
            if key not in ("success", "receipt_sha256")})
        return outcome

    def score(self, outcome=None, sources=None):
        return evaluation.score_receipt(
            self.task, self.row["prediction"],
            self.row["outcome"] if outcome is None else outcome,
            self.sources if sources is None else sources)

    def test_original_retained_answer_keeps_its_exact_source_and_score(self):
        self.assertEqual(self.sources["data.py"], self.row["outcome"]["verifier_source_sha256"])
        self.assertEqual(self.score(), (True, True))
        self.assertEqual(evaluation.semantic_sources({"package": self.listing, "catalog": {}}), self.sources)

    def test_other_package_modules_cannot_replace_the_registered_json_verifier(self):
        for path in ("paired_cold.py", "test_data.py"):
            with self.subTest(path=path):
                outcome = deepcopy(self.row["outcome"])
                wrong = self.sources[path]
                self.assertNotEqual(wrong, self.sources["data.py"])
                outcome["verifier_source_sha256"] = wrong
                self.rehash(outcome)
                with self.assertRaisesRegex(ValueError, "registered implementation"):
                    self.score(outcome)

    def test_scope_flags_cannot_be_upgraded_even_with_a_recomputed_receipt(self):
        for field in ("student_execution_claimed", "production_eligible"):
            for value in (True, 0, 1, None):
                with self.subTest(field=field, value=value):
                    outcome = deepcopy(self.row["outcome"])
                    outcome[field] = value
                    self.rehash(outcome)
                    with self.assertRaisesRegex(ValueError, "fields or scope"):
                        self.score(outcome)

    def test_additional_authority_claims_and_omitted_scope_are_refused(self):
        for field in ("consensus_credit_authorized", "settlement_authorized", "execution_authority"):
            outcome = deepcopy(self.row["outcome"])
            outcome[field] = True
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "fields or scope"):
                self.score(self.rehash(outcome))
        for field in ("student_execution_claimed", "production_eligible"):
            outcome = deepcopy(self.row["outcome"])
            del outcome[field]
            with self.subTest(omitted=field), self.assertRaisesRegex(ValueError, "fields or scope"):
                self.score(self.rehash(outcome))

    def test_duplicate_source_paths_cannot_be_collapsed_into_a_mapping(self):
        for replacement in (self.sources["data.py"], self.sources["paired_cold.py"]):
            listing = deepcopy(self.listing)
            listing.append({"path": "data.py", "sha256": replacement})
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, "source entry"):
                evaluation.semantic_sources(listing)

    def test_missing_source_or_an_unordered_hash_set_cannot_claim_bound_regrading(self):
        sources = dict(self.sources)
        del sources["data.py"]
        with self.assertRaisesRegex(ValueError, "original task"):
            self.score(sources=sources)
        # Keep the correct hash under a different path: membership still does
        # not establish the registered implementation's path.
        sources["unrelated.py"] = self.sources["data.py"]
        with self.assertRaisesRegex(ValueError, "registered implementation"):
            self.score(sources=sources)
        with self.assertRaisesRegex(ValueError, "source mapping"):
            self.score(sources=set(self.sources.values()))

    def test_custom_receipt_is_never_reported_as_independently_regraded(self):
        # Historical custom verifiers retain their original reported outcome;
        # only the supported JSON relation can return independently regraded.
        self.task["task"]["verifier"]["name"] = "authored-custom-engineering-verifier"
        outcome = deepcopy(self.row["outcome"])
        outcome["verifier"][0] = self.task["task"]["verifier"]["name"]
        self.assertEqual(self.score(self.rehash(outcome)), (True, False))


if __name__ == "__main__":
    unittest.main()
