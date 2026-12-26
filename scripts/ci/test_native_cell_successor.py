"""Controls for the separately pinned successor runner."""
import copy
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest import mock

import check_native_cell_successor as replay


class SuccessorTests(unittest.TestCase):
    def test_both_exact_graph_shapes(self):
        for label, (workspace, total) in replay.GRAPH.items():
            names = ["pkg" + str(i) for i in range(total)]
            data = dict(packages=[{"id": n} for n in names], workspace_members=names[:workspace],
                        resolve=dict(nodes=[{"id": n} for n in reversed(names)]),
                        workspace_root=str(replay.ROOT / label))
            raw = json.dumps(data)
            self.assertEqual(replay.graph_counts(label, "warning\n" + raw), (workspace, total))
            variants = [raw + "\n" + raw, "", json.dumps(dict(data, workspace_root="/")),
                        json.dumps(dict(data, workspace_members=names[:workspace+1]))]
            for key in ("packages", "nodes"):
                changed = copy.deepcopy(data)
                rows = changed[key] if key == "packages" else changed["resolve"][key]
                rows[1] = rows[0]
                variants.append(json.dumps(changed))
            for variant in variants:
                with self.assertRaises(ValueError):
                    replay.graph_counts(label, variant)

    def test_counts_do_not_substitute_for_package_identity(self):
        for label in replay.GRAPH:
            packages = tomllib.loads((replay.ROOT / label / "Cargo.lock").read_text())["package"]
            default = [r for r in packages if label != "trillionnium" or
                       (r["name"], r["version"]) not in replay.OPTIONAL_NATIVE]
            raw = json.dumps({"packages": default})
            self.assertEqual(replay.check_locked_graph(label, raw), replay.GRAPH[label][1])
            for field in ("name", "version", "source"):
                edited = [dict(p) for p in default]
                edited[0][field] = "different"
                with self.assertRaisesRegex(ValueError, "resolved lock identities"):
                    replay.check_locked_graph(label, json.dumps({"packages": edited}))
            if label == "trillionnium":
                with self.assertRaisesRegex(ValueError, "resolved lock identities"):
                    replay.check_locked_graph(label, raw, all_features=True)
                complete = "warning\n" + json.dumps({"packages": packages})
                self.assertEqual(replay.check_locked_graph(label, complete, all_features=True), 187)

    def test_epoch_is_distinct_from_historical_runner(self):
        self.assertNotEqual(replay.BASE, replay.historical.SOURCE)
        self.assertNotEqual(replay.PINS["trillionnium/Cargo.lock"], replay.historical.LOCK)
        self.assertEqual([len(lane[-1]) for lane in replay.LANES], [10, 12, 12, 4])
        for value in ("", "HEAD", "x"*40, "1"*39, "A"*40):
            with self.assertRaises(ValueError):
                replay.confirm_source(value)

    def test_tree_change_rejected(self):
        for path in replay.TREES:
            with mock.patch.object(replay, "git") as read:
                read.side_effect = lambda command, *args: (
                    "" if command == "merge-base" else
                    "0"*40 if args[0].endswith(":" + path) else replay.TREES[args[0].split(":")[1]])
                with self.assertRaisesRegex(ValueError, "tree drift"):
                    replay.confirm_source("1"*40)

    def test_each_lock_and_historical_reader_is_pinned(self):
        def read(command, *args):
            return "" if command == "merge-base" else replay.TREES[args[0].split(":")[1]]
        for key in replay.PINS:
            with mock.patch.object(replay, "git", side_effect=read), mock.patch.object(replay, "digest") as digest:
                digest.side_effect = lambda path: (
                    "0"*64 if path == replay.ROOT / key else replay.PINS[str(path.relative_to(replay.ROOT))])
                with self.assertRaisesRegex(ValueError, "file drift"):
                    replay.confirm_source("1"*40)

    def test_artifacts_must_be_fresh_complete_unique_and_in_target(self):
        def encode(records):
            return "\n".join(json.dumps(d) for d in records)
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            target = base / "tests"
            target.mkdir()
            entries = []
            for name, src in replay.WANTED.items():
                path = target / name
                path.write_text("metadata control only " + name)
                source = replay.ROOT / "trillionnium/crates/trnm-pon-node" / src
                entries.append(dict(reason="compiler-artifact", target=dict(name=name, src_path=str(source)),
                                    executable=str(path), profile=dict(test=True), fresh=False))
            self.assertEqual(set(replay.artifacts(encode(entries), target)), set(replay.WANTED))
            outside = base / "elsewhere"
            outside.touch()
            for change in (dict(executable=str(outside)), dict(executable=entries[1]["executable"]),
                           dict(fresh=True), dict(profile=dict(test=False)), dict(
                               target=dict(entries[0]["target"], src_path=__file__))):
                altered = [dict(entries[0], **change), *entries[1:]]
                with self.assertRaises(ValueError):
                    replay.artifacts(encode(altered), target)
            for records in ([], entries[:-1], entries + entries[:1]):
                with self.assertRaises(ValueError):
                    replay.artifacts(encode(records), target)


if __name__ == "__main__":
    unittest.main()
