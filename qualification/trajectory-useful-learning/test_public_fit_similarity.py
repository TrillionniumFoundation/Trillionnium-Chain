import itertools
import json
from pathlib import Path
import unittest

from public_fit_similarity import compare, intersections, shingles, PARTS


class RetrospectiveOverlap(unittest.TestCase):
    def test_repetitions_and_short_inputs(self):
        self.assertEqual(shingles("aaaaaa"), {("a",)*5})
        self.assertEqual(shingles("abcd"), set())
        self.assertEqual(list(intersections([set()], [set()])), [])
        self.assertNotEqual(shingles("abcde"), shingles("edcba"))

    def test_inverted_index_agrees_with_full_product(self):
        docs = [shingles(s) for s in itertools.product("ab", repeat=7)]
        expected = [(i, j, len(a & b), len(a | b))
                    for i, a in enumerate(docs) for j, b in enumerate(docs) if a & b]
        self.assertEqual(sorted(intersections(docs, docs)), expected)

    def test_threshold_is_inclusive(self):
        a, b = tuple("abcdefghi"), tuple("abcdefgh")
        self.assertEqual(len(shingles(a)), 5)
        self.assertEqual(len(shingles(b)), 4)
        observed = compare([("p", a, 1)], [("q", b, 2), ("r", b, 2)])
        self.assertEqual(observed["shingle_sets"]["80"]["rows"], 1)
        self.assertEqual(observed["shingle_sets"]["80"]["pairs"], 2)
        self.assertEqual(observed["shingle_sets"]["95"]["rows"], 0)

    def test_separate_exact_feature_marker(self):
        observed = compare([("p", ("a",), 1)], [("q", ("b",), 1)])
        self.assertEqual(observed["exact_features"], 1)
        self.assertEqual(observed["exact_words"], 0)
        self.assertEqual(observed["shingle_sets"]["80"]["rows"], 0)
        self.assertEqual(observed["shingle_sets"]["80"]["union_with_exact_features"], 1)

    def test_all_frozen_groups(self):
        path = Path(__file__).with_name("public_fit_similarity_results.json")
        observed = json.loads(path.read_bytes())["observations"]
        counts = [sum(observed[key]["shingle_sets"][cut]["rows"] for key in PARTS)
                  for cut in ("50", "80", "95")]
        self.assertEqual(counts, [92, 50, 28])
        self.assertEqual([observed[key]["exact_features"] for key in PARTS], [9, 6, 6])
        self.assertEqual(sum(item["rows"] for item in observed.values()), 1103)
