"""Frozen Git source controls only; never compile or execute Rust or HIA."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from hia.tools import executor_original_workspace as original


class ExecutorOriginalWorkspaceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='trnm-executor-source-test-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / 'candidate'
        self.root.mkdir()
        self.git('init', '--quiet')
        self.old = {}
        for ordinal, path in enumerate(original.SOURCE_PATHS):
            data = ('unexecuted source fixture ' + str(ordinal) + '\n').encode()
            self.old[path] = data
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        extra = self.root / 'trillionnium/retained/helper.rs'
        extra.parent.mkdir()
        extra.write_bytes(b'// retained full-tree source; never compiled\n')
        executable = self.root / 'trillionnium/retained/mode-only'
        executable.write_bytes(b'executable-mode source fixture; never executed\n')
        executable.chmod(0o755)
        self.commit()
        self.tree = self.git('rev-parse', 'HEAD:trillionnium').decode().strip()
        self.pins = self.base / 'pins.json'
        self.pin_document = {
            'schema': 'trnm.hia.executor-original-sources.v1',
            'library_policy': 'Test-only source fixture; no compiled observation.',
            'sources': [{'path': path, **original.identity(data)}
                        for path, data in self.old.items()],
        }
        self.pins.write_text(json.dumps(self.pin_document) + '\n')
        for path in ('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock'):
            (self.root / path).write_bytes(b'maintained current fixture\n')
        self.commit()
        self.head = self.git('rev-parse', 'HEAD').decode().strip()
        for name, value in (('PINS', self.pins), ('ORIGINAL_RUST_TREE', self.tree)):
            replacement = patch.object(original, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)

    def git(self, *args):
        return subprocess.run(['git', '--no-replace-objects', '-C', str(self.root), *args],
                              capture_output=True, check=True, timeout=30).stdout

    def commit(self):
        self.git('add', '--all')
        tree = self.git('write-tree').decode().strip()
        parents = []
        head = subprocess.run(['git', '-C', str(self.root), 'rev-parse', '--verify', 'HEAD'],
                              capture_output=True, timeout=30)
        if head.returncode == 0:
            parents = ['-p', head.stdout.decode().strip()]
        commit = self.git('-c', 'user.name=Source fixture', '-c',
                          'user.email=source-fixture@example.invalid',
                          'commit-tree', tree, *parents, '-m', 'Unexecuted source fixture')
        self.git('update-ref', 'HEAD', commit.decode().strip())

    def test_current_lock_and_manifest_are_distinct_from_frozen_sources(self):
        binding = original.inspect_original_inputs(self.root)
        self.assertEqual(binding['candidate_commit'], self.head)
        self.assertEqual(binding['frozen_rust_tree'], self.tree)
        self.assertEqual(binding['frozen_sources'],
                         {path: original.identity(data) for path, data in self.old.items()})
        for path in ('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock'):
            self.assertNotEqual(binding['candidate_sources'][path], binding['frozen_sources'][path])
        self.assertFalse(binding['current_graph_substituted'])
        self.assertTrue(binding['missing_original_is_failure'])

    def test_exact_full_tree_materializes_without_rewriting_current_or_pins(self):
        pin_bytes = self.pins.read_bytes()
        current = {path: (self.root / path).read_bytes() for path in original.SOURCE_PATHS}
        destination = self.base / 'original'
        binding = original.prepare_original_workspace(self.root, destination)
        self.assertEqual(binding['materialized_files'], len(self.old) + 2)
        for path, data in self.old.items():
            self.assertEqual((destination / path).read_bytes(), data)
            self.assertEqual((self.root / path).read_bytes(), current[path])
        self.assertEqual((destination / 'trillionnium/retained/helper.rs').read_bytes(),
                         b'// retained full-tree source; never compiled\n')
        self.assertTrue((destination / 'trillionnium/retained/mode-only').stat().st_mode & 0o111)
        self.assertEqual(self.pins.read_bytes(), pin_bytes)
        self.assertEqual(self.git('status', '--porcelain'), b'')

    def test_existing_destination_is_never_overwritten(self):
        destination = self.base / 'original'
        destination.mkdir()
        marker = destination / 'keep'
        marker.write_bytes(b'prior observation')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            original.prepare_original_workspace(self.root, destination)
        self.assertEqual(marker.read_bytes(), b'prior observation')

    def test_missing_historical_object_cannot_fall_back_to_current(self):
        destination = self.base / 'original'
        with patch.object(original, 'ORIGINAL_RUST_TREE', '0' * 40):
            with self.assertRaisesRegex(ValueError, 'unavailable'):
                original.prepare_original_workspace(self.root, destination)
        self.assertFalse(destination.exists())

    def test_modified_current_input_is_not_reported_as_committed(self):
        path = self.root / 'trillionnium/Cargo.lock'
        path.write_bytes(path.read_bytes() + b'uncommitted input\n')
        with self.assertRaisesRegex(ValueError, 'differs from its recorded commit'):
            original.inspect_original_inputs(self.root)

    def test_changed_historical_identity_is_refused(self):
        self.pin_document['sources'][0]['sha256'] = '0' * 64
        self.pins.write_text(json.dumps(self.pin_document) + '\n')
        with self.assertRaisesRegex(ValueError, 'Frozen original source pin differs'):
            original.prepare_original_workspace(self.root, self.base / 'original')
        self.assertFalse((self.base / 'original').exists())

    def test_incomplete_or_duplicate_source_roster_is_refused(self):
        original_rows = self.pin_document['sources']
        for rows in (original_rows[:-1], [original_rows[0]] * len(original_rows)):
            self.pin_document['sources'] = rows
            self.pins.write_text(json.dumps(self.pin_document) + '\n')
            with self.assertRaisesRegex(ValueError, 'roster differs'):
                original.inspect_original_inputs(self.root)

    def test_git_source_overrides_are_refused_before_source_reads(self):
        for name in original.GIT_SOURCE_OVERRIDES:
            with self.subTest(name=name), patch.dict(os.environ, {name: '/unbound-source'}):
                with self.assertRaisesRegex(ValueError, 'Unbound original Git input'):
                    original.inspect_original_inputs(self.root)

    def test_aliases_do_not_hide_current_source_or_output_provenance(self):
        linked_root = self.base / 'linked-repository'
        linked_root.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'Aliased'):
            original.inspect_original_inputs(linked_root)
        with self.assertRaisesRegex(ValueError, 'Aliased'):
            original.prepare_original_workspace(self.root, linked_root / 'output')
        path = self.root / 'trillionnium/Cargo.lock'
        replacement = self.base / 'current-lock'
        replacement.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(replacement)
        with self.assertRaisesRegex(ValueError, 'Aliased'):
            original.inspect_original_inputs(self.root)

    def test_missing_archive_members_refuse_before_source_creation(self):
        archive = self.git('archive', '--format=tar', '--prefix=trillionnium/', self.tree,
                           'Cargo.toml', 'Cargo.lock')
        actual_git = original._git

        def selected(root, *args):
            return archive if args[0] == 'archive' else actual_git(root, *args)

        with patch.object(original, '_git', side_effect=selected):
            with self.assertRaisesRegex(ValueError, 'Incomplete frozen original archive'):
                original.prepare_original_workspace(self.root, self.base / 'original')
        self.assertFalse((self.base / 'original').exists())

    def test_archive_bytes_must_match_git_blob_identity(self):
        relative = 'Cargo.toml'
        expected_data = b'original bytes\n'
        oid = hashlib.sha1(b'blob ' + str(len(expected_data)).encode() + b'\0' + expected_data).hexdigest()
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode='w') as archive:
            member = tarfile.TarInfo('trillionnium/' + relative)
            changed = b'changed bytes\n'
            member.size = len(changed)
            archive.addfile(member, io.BytesIO(changed))
        with self.assertRaisesRegex(ValueError, 'archive bytes differ'):
            original._archive_files(output.getvalue(), {relative: ('100644', oid)})

    def test_git_reader_disables_implicit_fetch_and_never_replaces_objects(self):
        result = subprocess.CompletedProcess(['git'], 0, b'fixture output', b'')
        with patch.object(original.subprocess, 'run', return_value=result) as invoked:
            self.assertEqual(original._git(self.root, 'show', 'fixture:source'), b'fixture output')
        self.assertIn('--no-replace-objects', invoked.call_args.args[0])
        self.assertEqual(invoked.call_args.kwargs['env']['GIT_NO_LAZY_FETCH'], '1')
        self.assertEqual(invoked.call_args.kwargs['env']['GIT_TERMINAL_PROMPT'], '0')


if __name__ == '__main__':
    unittest.main()
