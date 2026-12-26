import itertools
import json
import unittest

import public_fit_aliases as graph


class SnapshotAliasTests(unittest.TestCase):
    def test_direct_edges_do_not_suffice(self):
        history = {(b"old", "a")}
        new = {(b"new", "b")}
        aliases = {(b"bridge", "a"), (b"bridge", "b")}
        result = graph.measure(new, history, new | history | aliases)
        self.assertEqual(result["matching"], 1)
        self.assertEqual(result["components_clear"], 0)
        self.assertEqual(result["components_touching_prior"], 1)

    def test_bound_against_bruteforce(self):
        edges = list(itertools.product((b"x", b"y", b"z"), ("a", "b", "c")))
        for chosen in itertools.product((0, 1), repeat=len(edges)):
            graph_edges = {edge for edge, bit in zip(edges, chosen) if bit}
            best = 0
            for n in range(1, 4):
                for selected in itertools.combinations(graph_edges, n):
                    if all(len(set(column)) == n for column in zip(*selected)):
                        best = n
            self.assertEqual(graph.matching(graph_edges), best)

    def test_same_tree_in_two_places(self):
        trees = {"root": [(b"40000", b"a", "nested"), (b"40000", b"b", "nested")],
                 "nested": [(b"100644", b"file", "blob")]}
        result = {p for p, oid, mode in graph.walk(trees, {"root"})}
        self.assertEqual(result, {b"a/file", b"b/file"})

    def test_reject_missing_scope(self):
        with self.assertRaises(ValueError):
            graph.measure({(b"a", "1")}, set(), set())
        with self.assertRaises(ValueError):
            list(graph.entries(b"100644 name\0" + bytes(19)))

    def test_saved_results(self):
        data = json.loads((graph.HERE / "public_fit_aliases_results.json").read_bytes())
        for n, field in ((293, "older"), (311, "newer")):
            expected = json.loads((graph.HERE / f"public_fit_heads_{n}.json").read_bytes())
            self.assertEqual(expected["heads_digest"], data[field])
        self.assertEqual(data["against_source"]["matching"], 31)
        self.assertEqual(data["against_source_and_293"]["matching"], 2)
        self.assertEqual(data["branch_matching_distribution"], {"0": 306, "2": 5})
        self.assertEqual(data["counts_by_class"], {"M00": 0, "M04": 0, "M10": 2})
        self.assertEqual(data["verified_independent_files"], 0)
        self.assertFalse(data["opened_candidate_bodies"])
