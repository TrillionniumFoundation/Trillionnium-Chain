import json
import unittest

import public_fit_aliases as graph


class NextTests(unittest.TestCase):
    def test_joins(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_311"), read("heads_331"), read("next")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual(r["branches_added"] - r["branches_removed"], b["refs"] - a["refs"])
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["classified_added"] + r["classified_removed"], 0)
        self.assertEqual(r["against_source_and_311"]["matching"], 0)
        self.assertEqual(a["union"], b["union"])
        self.assertEqual(r["against_source"]["matching"], b["union"]["new_path_blob_distinct_upper"])
        for key, field in b["official"].items():
            self.assertEqual(set(field["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(field["object_counts"].values()), [331])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_forbid_reversed_window(self):
        with self.assertRaises(ValueError):
            graph.run(None, None, None, counts=(331, 311))
