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

    def test_one_more_version_of_an_existing_path(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_331"), read("heads_345"), read("345")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual(r["branches_added"]-r["branches_removed"], b["refs"]-a["refs"])
        self.assertEqual(r["branch_matching_distribution"], {"0":345})
        self.assertEqual(r["classified_added"], 1)
        self.assertEqual(r["classified_removed"], 0)
        self.assertEqual(a["union"]["new_paths"], b["union"]["new_paths"])
        self.assertEqual(r["against_source_and_331"]["new_blobs"], 1)
        self.assertEqual(r["against_source_and_331"]["new_paths"], 0)
        self.assertEqual(r["against_source_and_331"]["matching"], 0)
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertEqual(b["union"]["new_path_blob_distinct_upper"], 31)
        for key, field in b["official"].items():
            self.assertEqual(set(field["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(field["object_counts"].values()), [345])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_unchanged_candidate_set_despite_added_trees(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_345"), read("heads_354"), read("354")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual(r["branches_added"]-r["branches_removed"], b["refs"]-a["refs"])
        self.assertEqual(r["branch_matching_distribution"], {"0":354})
        self.assertEqual(r["classified_added"]+r["classified_removed"], 0)
        self.assertEqual(r["against_source_and_345"]["new_blobs"], 0)
        self.assertEqual(r["against_source_and_345"]["new_paths"], 0)
        self.assertEqual(r["against_source_and_345"]["matching"], 0)
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertGreater(b["crate_trees"], a["crate_trees"])
        self.assertEqual(a["union"], b["union"])
        for key, field in b["official"].items():
            self.assertEqual(set(field["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(field["object_counts"].values()), [354])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_367(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_354"), read("heads_367"), read("367")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (367, 365, 365, 210))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (13, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][-1] - r["pairs_by_snapshot"][-2], 52)
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["classified_added"]+r["classified_removed"], 0)
        for key in ("new_paths", "new_blobs", "matching", "eligible_pairs"):
            self.assertEqual(r["against_source_and_354"][key], 0)
        self.assertEqual(r["against_source"]["matching"], b["union"]["new_path_blob_distinct_upper"])
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertEqual(a["union"], b["union"])
        for key, field in b["official"].items():
            self.assertEqual(set(field["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(field["object_counts"].values()), [b["refs"]])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_403(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_387"), read("heads_403"), read("403")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (403, 401, 399, 219))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (16, 2, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [277815, 293902])
        self.assertEqual(r["classified_added"] + r["classified_removed"], 0)
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertEqual(r["against_source_and_387"]["matching"], 0)
        self.assertEqual(a["union"], b["union"])
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [403])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_421(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_403"), read("heads_421"), read("421")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (421, 419, 417, 222))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (18, 2, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [293902, 293999])
        self.assertEqual(r["classified_added"] + r["classified_removed"], 0)
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertEqual(r["against_source_and_403"]["matching"], 0)
        self.assertEqual(a["union"], b["union"])
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [421])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_427(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_421"), read("heads_427"), read("427")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (427, 425, 423, 223))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (6, 2, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [293999, 294033])
        self.assertEqual(r["classified_added"] + r["classified_removed"], 0)
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertEqual(r["against_source_and_421"]["matching"], 0)
        self.assertEqual(a["union"], b["union"])
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [427])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_427b(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_427"), read("heads_427b"), read("427b")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (427, 425, 423, 224))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [294033, 294066])
        self.assertEqual(r["classified_added"] + r["classified_removed"], 0)
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        self.assertEqual(r["against_source_and_427"]["matching"], 0)
        self.assertEqual(a["union"], b["union"])
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [427])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_428(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_427b"), read("heads_428"), read("428")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (428, 426, 424, 224))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (1, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [294066, 295756])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (1, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_427b"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 1))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [428])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_428b(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_428"), read("heads_428b"), read("428b")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (428, 426, 424, 224))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 2, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [295756, 295778])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_428"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [428])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_429(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_428b"), read("heads_429"), read("429")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (429, 427, 425, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (1, 2, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [295778, 295793])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_428b"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [429])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_429b(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_429"), read("heads_429b"), read("429b")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (429, 427, 425, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [295793, 295810])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_429"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [429])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_431(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_429b"), read("heads_431"), read("431")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (431, 429, 427, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (2, 2, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [295810, 304922])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_429b"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [431])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_431b(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_431"), read("heads_431b"), read("431b")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (431, 429, 427, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 4, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [304922, 304940])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_431"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [431])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_431c(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_431b"), read("heads_431c"), read("431c")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (431, 429, 427, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [304940, 304960])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_431b"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [431])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_431d(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())
        a, b, r = read("heads_431c"), read("heads_431d"), read("431d")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (431, 429, 427, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 4, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [304960, 304988])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual(r["against_source"]["matching"], 31)
        delta = r["against_source_and_431c"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [431])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_432(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_431d"), read("heads_432"), read("432")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (432, 430, 428, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (1, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [304988, 305020])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (31, 47))
        delta = r["against_source_and_431d"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        self.assertEqual(set(a["official"]), set(b["official"]))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [432])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_432b(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_432"), read("heads_432b"), read("432b")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (432, 430, 428, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 4, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [305020, 305100])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (31, 47))
        delta = r["against_source_and_432"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        self.assertEqual(set(a["official"]), set(b["official"]))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [432])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_432c(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_432b"), read("heads_432c"), read("432c")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (432, 430, 428, 225))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, 4, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [305100, 305144])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (31, 47))
        delta = r["against_source_and_432b"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (51, 35))
        self.assertEqual(set(a["official"]), set(b["official"]))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [432])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_434(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_432c"), read("heads_434"), read("434")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (434, 432, 430, 226))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (2, 3, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [305144, 325763])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (1, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (31, 48))
        delta = r["against_source_and_432c"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 1))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (52, 35))
        self.assertEqual(set(a["official"]), set(b["official"]))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [434])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def check_434_update(self, older, newer, advanced, sizes):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_"+older), read("heads_"+newer), read(newer)
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (434, 432, 430, 226))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0, advanced, 0))
        self.assertEqual(r["pairs_by_snapshot"][1:], sizes)
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0, 0))
        self.assertEqual(r["branch_matching_distribution"], {"0": b["refs"]})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (31, 48))
        delta = r["against_source_and_"+older]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0, 0, 0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (52, 35))
        self.assertEqual(set(a["official"]), set(b["official"]))
        for key, counts in b["official"].items():
            self.assertEqual(set(counts["object_counts"]), set(a["official"][key]["object_counts"]))
            self.assertEqual(list(counts["object_counts"].values()), [434])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_434b(self):
        self.check_434_update("434", "434b", 4, [325763, 325962])

    def test_followup_434c(self):
        self.check_434_update("434b", "434c", 3, [325962, 326107])

    def test_followup_434d(self):
        self.check_434_update("434c", "434d", 4, [326107, 326204])

    def test_followup_434e(self):
        self.check_434_update("434d", "434e", 4, [326204, 326410])

    def test_followup_434f(self):
        self.check_434_update("434e", "434f", 5, [326410, 326603])

    def test_followup_434g(self):
        self.check_434_update("434f", "434g", 3, [326603, 326722])

    def test_followup_434h(self):
        self.check_434_update("434g", "434h", 4, [326722, 326880])

    def test_followup_434i(self):
        self.check_434_update("434h", "434i", 4, [326880, 327016])

    def test_followup_434j(self):
        self.check_434_update("434i", "434j", 4, [327016, 327282])

    def test_followup_434k(self):
        self.check_434_update("434j", "434k", 4, [327282, 327513])

    def test_followup_434l(self):
        self.check_434_update("434k", "434l", 4, [327513, 327799])

    def test_followup_434m(self):
        self.check_434_update("434l", "434m", 4, [327799, 328132])

    def test_followup_434n(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_434m"), read("heads_434n"), read("434n")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (434, 432, 430, 226))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0,4,0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [328132,328636])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (1,0))
        self.assertEqual(r["counts_by_class"], {"M00":0,"M04":0,"M10":1})
        self.assertEqual(r["branch_matching_distribution"], {"0":433,"1":1})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (32,49))
        delta = r["against_source_and_434m"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (1,1,1))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (53,36))
        self.assertEqual(a["official"],b["official"])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))

    def test_followup_434o(self):
        def read(name):
            return json.loads((graph.HERE / ("public_fit_" + name + ".json")).read_bytes())

        a, b, r = read("heads_434n"), read("heads_434o"), read("434o")
        self.assertEqual((a["heads_digest"], b["heads_digest"]), (r["older"], r["newer"]))
        self.assertEqual((b["refs"], b["commits"], b["trees"], b["crate_trees"]), (434, 432, 430, 226))
        self.assertEqual((r["branches_added"], r["branches_changed"], r["branches_removed"]), (0,4,0))
        self.assertEqual(r["pairs_by_snapshot"][1:], [328636,329106])
        self.assertEqual((r["classified_added"], r["classified_removed"]), (0,0))
        self.assertEqual(r["counts_by_class"], {"M00":0,"M04":0,"M10":0})
        self.assertEqual(r["branch_matching_distribution"], {"0":434})
        self.assertEqual((r["against_source"]["matching"], r["against_source"]["eligible_pairs"]), (32,49))
        delta = r["against_source_and_434n"]
        self.assertEqual((delta["matching"], delta["new_paths"], delta["new_blobs"]), (0,0,0))
        self.assertEqual((b["union"]["new_pairs"], b["union"]["new_paths"]), (53,36))
        self.assertEqual(a["official"],b["official"])
        self.assertFalse(any(r[k] for k in ("payment", "authority", "opened_candidate_bodies",
                                             "verified_independent_files")))
