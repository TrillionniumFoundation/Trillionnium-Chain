"""Refusal and whole-file identity tests for exact Rust formatting admission."""
from __future__ import annotations

import copy
import unittest

from hia.platform.rustfmt_source_successor_v1 import source_history as history


class CurrentFormatHistory(unittest.TestCase):
    def test_all_six_current_files_restore_exact_complete_predecessors(self):
        value = history.contract()
        for name, row in value["formats"].items():
            raw, pin = history.read(history.ROOT, name)
            self.assertEqual(pin, row["after"])
            previous = history.inverse(name, raw, value)
            self.assertEqual(history.identity(previous),
                             {key: row["before"][key] for key in ("bytes", "sha256")})

    def test_unrelated_source_change_is_refused_before_projection(self):
        value = history.contract()
        for name in value["projected_sources"]:
            raw = history.read(history.ROOT, name)[0]
            with self.assertRaisesRegex(ValueError, "exact formatted source differs"):
                history.inverse(name, raw + b"\n", value)

    def test_region_or_whole_predecessor_corruption_is_refused(self):
        value = history.contract()
        name = value["projected_sources"][0]
        raw = history.read(history.ROOT, name)[0]
        changed = copy.deepcopy(value)
        changed["formats"][name]["regions"][0]["after"] += "not a source region"
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            history.inverse(name, raw, changed)
        changed = copy.deepcopy(value)
        changed["formats"][name]["before"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "complete retained source"):
            history.inverse(name, raw, changed)


if __name__ == "__main__":
    unittest.main()
