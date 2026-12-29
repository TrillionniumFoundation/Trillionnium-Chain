"""Canonical current Node Rust bindings; pure serializer and formatter controls."""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from hia.platform.worker_subreaper_merged_profile_source_v1 import node


class SubreaperMergedRustBindingControls(unittest.TestCase):
    manifest = b'{"serializer_fixture":true}\n'
    archive = b"serializer-only archive bytes; no native execution\n"
    sources = {
        "hia/platform/worker_subreaper_merged_profile_source_v1/node.py":
            {"bytes": 17, "sha256": "a" * 64, "mode": 0o644},
        "hia/tests/test_subreaper_merged_rust_binding.py":
            {"bytes": 23, "sha256": "b" * 64, "mode": 0o644},
    }

    def binding(self, group, sources=None):
        return node.rust_binding_v2(
            group, self.manifest, self.archive.hex().encode() + b"\n",
            self.sources if sources is None else sources,
        )

    def test_exact_single_constant_transition_in_all_six_groups(self):
        self.assertEqual(len(node.GROUPS), 6)
        digest = hashlib.sha256(self.archive).hexdigest()
        old = ('pub const ARCHIVE_SHA256: &str =\n    "' + digest + '";').encode()
        new = ('pub const ARCHIVE_SHA256: &str = "' + digest + '";').encode()
        for group, _, _, _ in node.GROUPS:
            with self.subTest(group=group):
                previous = node.rust_binding(
                    group, self.manifest, self.archive.hex().encode() + b"\n", self.sources
                )
                current = self.binding(group)
                self.assertEqual(previous.count(old), 1)
                self.assertEqual(current.count(new), 1)
                self.assertEqual(current, previous.replace(old, new, 1))
                self.assertEqual(current.replace(new, old, 1), previous)

    def test_all_abi_values_and_complete_source_rows_preserved(self):
        for group, _, _, _ in node.GROUPS:
            with self.subTest(group=group):
                raw = self.binding(group).decode("ascii")
                for name, body in (
                    ("MANIFEST", self.manifest),
                    ("ARCHIVE", self.archive),
                    ("ARCHIVE_HEX", self.archive.hex().encode() + b"\n"),
                ):
                    self.assertIn(f"pub const {name}_BYTES: usize = {len(body)};", raw)
                    match = re.search(
                        rf'pub const {name}_SHA256: &str =\s*"([0-9a-f]{{64}})";',
                        raw,
                    )
                    self.assertIsNotNone(match)
                    self.assertEqual(match.group(1), hashlib.sha256(body).hexdigest())
                for path, pin in self.sources.items():
                    self.assertEqual(raw.count('"' + path + '"'), 1)
                    self.assertIn('"' + pin["sha256"] + '"', raw)
                self.assertEqual("pub const TOOLCHAIN_COMMIT:" in raw, group == "initialization")

    def test_input_source_order_is_canonical(self):
        reverse = dict(reversed(tuple(self.sources.items())))
        for group, _, _, _ in node.GROUPS:
            with self.subTest(group=group):
                self.assertEqual(self.binding(group), self.binding(group, reverse))

    def test_unknown_group_is_refused(self):
        with self.assertRaises(ValueError):
            self.binding("unowned-archive")

    def test_invalid_source_path_and_identity_are_refused(self):
        group = node.GROUPS[0][0]
        for value in (
            {"../escape.rs": {"bytes": 1, "sha256": "a" * 64, "mode": 0o644}},
            {"/absolute.rs": {"bytes": 1, "sha256": "a" * 64, "mode": 0o644}},
            {"hia/tests/fixture.rs": {"bytes": True, "sha256": "a" * 64, "mode": 0o644}},
            {"hia/tests/fixture.rs": {"bytes": 1, "sha256": "A" * 64, "mode": 0o644}},
            {"hia/tests/fixture.rs": {"bytes": 1, "sha256": "a" * 64, "mode": "0644"}},
            {"hia/tests/fixture.rs": {"bytes": 1, "sha256": "a" * 64, "mode": 0o1000}},
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.binding(group, value)

    def test_original_rustfmt_accepts_all_six_current_bindings(self):
        tool = shutil.which("rustfmt")
        self.assertIsNotNone(tool, "the qualified Rust toolchain must provide rustfmt")
        version = subprocess.run(
            [tool, "--version"], check=False, capture_output=True, timeout=60
        )
        self.assertEqual(version.returncode, 0, version.stderr.decode(errors="replace"))
        with tempfile.TemporaryDirectory(prefix="trnm-node-binding-format-") as temporary:
            paths = []
            for group, _, _, _ in node.GROUPS:
                path = Path(temporary) / (group + ".rs")
                path.write_bytes(self.binding(group))
                paths.append(str(path))
            checked = subprocess.run(
                [tool, "--edition", "2021", "--config", "skip_children=true", "--check", *paths],
                check=False, capture_output=True, timeout=120,
            )
            self.assertEqual(
                checked.returncode, 0,
                (checked.stdout + checked.stderr).decode(errors="replace"),
            )


if __name__ == "__main__":
    unittest.main()
