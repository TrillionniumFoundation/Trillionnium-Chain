#!/usr/bin/env python3
"""Source-only custody controls; no metadata/native execution claim."""
from __future__ import annotations

from contextlib import contextmanager
import copy
import hashlib
from pathlib import Path
import unittest
from unittest import mock

import hia_current_v61_history_v1 as history

ROOT = Path(__file__).resolve().parents[2]
SCOPE = "scripts/ci/hia_current_execution_scope_v48.py"
ALIAS = history.ALIASES[SCOPE]

@contextmanager
def changed_read(relative, transform):
    original = history.predecessor.read_regular
    selected = ROOT / relative
    def altered(path, limit=4 << 20):
        raw = original(path, limit)
        return transform(raw) if Path(path) == selected else raw
    with mock.patch.object(history.predecessor, "read_regular", side_effect=altered):
        yield

class V61HistoricalCustody(unittest.TestCase):
    def test_original_v61_authority_accepts_genuine_git_view(self):
        current = (ROOT / SCOPE).read_bytes()
        before, _ = history.snapshot(ROOT)
        document, graphs = history.authority(ROOT)
        self.assertEqual(document["schema"], "trnm.current-cargo-graph-authority.v61")
        self.assertFalse(document["native_execution_qualified"])
        self.assertEqual(len(graphs), 8)
        self.assertFalse(before["historical_execution_qualifies_current"])
        self.assertFalse(before["full_checkout_claimed"])
        self.assertEqual(history.snapshot(ROOT)[0], before)
        self.assertEqual((ROOT / SCOPE).read_bytes(), current)
        self.assertNotEqual(hashlib.sha256(current).hexdigest(),
                            history.SOURCES[SCOPE]["sha256"])

    def test_altered_archived_scope_refuses(self):
        with changed_read(ALIAS, lambda raw: raw + b"\n"), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_current_scope_cannot_substitute_historical_data(self):
        with changed_read(ALIAS, lambda raw: (ROOT / SCOPE).read_bytes()), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_changed_normalized_graph_bytes_refuse(self):
        with changed_read(history.predecessor.GRAPHS, lambda raw: raw + b"\0"), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_unknown_alias_roster_refuses(self):
        aliases = dict(history.ALIASES, unexpected="scripts/ci/hia_exact_ci_graph_v61.py")
        with mock.patch.object(history, "ALIASES", aliases), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_omitted_historical_source_refuses(self):
        records = copy.deepcopy(history.SOURCES)
        records.pop(history.predecessor.GRAPHS)
        with mock.patch.object(history, "SOURCES", records), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_historical_git_mode_change_refuses(self):
        records = copy.deepcopy(history.SOURCES)
        records[SCOPE]["mode"] = "100755"
        with mock.patch.object(history, "SOURCES", records), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_foreign_historical_commit_refuses(self):
        with mock.patch.object(history, "HISTORICAL_HEAD", history.predecessor.OLD), self.assertRaises(ValueError):
            history.authority(ROOT)

    def test_foreign_source_reader_refuses(self):
        with self.assertRaises(ValueError):
            history.authority(ROOT.parent)

if __name__ == "__main__":
    unittest.main()
