#!/usr/bin/env python3
"""Exercise the real preflight in isolated Git fixtures, never against a remote.

The one-package manifests below are boundary-test inputs, not a reconstructed
workspace or native qualification. No network command, user hook or credential
is used. The same entry point is exercised in dev/audit/staged/push modes.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
BRANCH = 'fix/chain-boundary-regression'
HTTPS = 'https://github.com/TrillionniumFoundation/Trillionnium-Chain'
ORIGINS = (HTTPS, HTTPS + '.git', 'git@github.com:TrillionniumFoundation/Trillionnium-Chain.git')


PQ_CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
PQ_SOURCE = 'fixture-pq-source'
PQ_SUCCESSOR = 'config/pon/pq-current-source-successor-v2.json'
PQ_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V2.json'


class ProjectBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pon-boundary-regression-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith('GIT_')}
        self.env.update(HOME=str(self.root), GIT_CONFIG_NOSYSTEM='1',
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0',
                        PYTHONDONTWRITEBYTECODE='1')
        for name in ('scripts/project-preflight.sh', 'scripts/ci/project_boundary.py'):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        self.policy = {
            'canonical_repository': 'TrillionniumFoundation/Trillionnium-Chain',
            'lane': 'chain-consensus',
            'consensus': {'production_consensus_activation': False,
                          'development_target': 'pon-nakamoto-v1'},
            'repository': {'required_pull_request_reviews': 0,
                           'require_code_owner_review': False,
                           'require_last_push_approval': False,
                           'block_force_push': True, 'block_branch_deletion': True},
            'branch': {'protected': ['main'],
                       'development_regex': r'^(feature|fix|chore|docs|test)/chain-[a-z0-9][a-z0-9._-]*$'},
        }
        self.write_policy()
        self.write('PROJECT_ID', 'trillionnium-chain\n')
        self.write('trillionnium/Cargo.toml', '[workspace]\nmembers = ["crates/fixture"]\n')
        self.write('trillionnium/crates/fixture/Cargo.toml',
                   '[package]\nname = "fixture"\nversion = "0.0.0"\n')
        self.write('config/portability-inventory-v1.json',
                   json.dumps({'packages': [{'package': 'fixture'}]}))
        self.write(PQ_SOURCE, 'reviewed fixture source\n')
        self.write_pq_manifest()
        self.git('init', '-b', BRANCH)
        self.git('config', 'user.name', 'Boundary regression fixture')
        self.git('config', 'user.email', 'boundary-regression@example.invalid')
        self.git('config', 'commit.gpgsign', 'false')
        self.git('config', 'core.hooksPath', os.devnull)
        self.git('remote', 'add', 'origin', HTTPS)
        self.git('add', '.')
        self.git('commit', '-m', 'Boundary fixture base')
        self.old = self.git('rev-parse', 'HEAD')
        self.write('fixture-marker', 'second commit\n')
        self.git('add', 'fixture-marker')
        self.git('commit', '-m', 'Boundary fixture next')
        self.head = self.git('rev-parse', 'HEAD')

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')

    def write_policy(self):
        self.write('PROJECT_BOUNDARY.json', json.dumps(self.policy))

    def write_pq_manifest(self):
        raw = (self.root / PQ_SOURCE).read_bytes()
        oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        self.write(PQ_CORPUS, json.dumps({
            'schema': 'trnm-pq-cross-branch-corpus-v1',
            'pinned_blobs': {PQ_SOURCE: oid},
        }))

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.root, env=self.env,
                              text=True, capture_output=True, check=True,
                              timeout=10).stdout.strip()

    def update(self, *, old=None, sha=None, remote=None):
        return (f'refs/heads/{BRANCH} {sha or self.head} '
                f'{remote or "refs/heads/" + BRANCH} {self.old if old is None else old}\n')

    def preflight(self, mode='--audit', *, target=HTTPS, remote='origin', updates=''):
        return subprocess.run(['bash', 'scripts/project-preflight.sh', mode, remote, target],
                              cwd=self.root, env=self.env, text=True, input=updates,
                              capture_output=True, timeout=10)

    def passed(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['result'], 'PASS')
        self.assertIs(report['remote_policy_mutated'], False)

    def rejected(self, result, reason):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(reason, result.stderr)
        self.assertNotIn('"result": "PASS"', result.stdout)

    def test_pq_pins_use_index_and_pushed_commit_not_worktree_repair(self):
        self.write(PQ_SOURCE, 'changed current source\n')
        self.write_pq_manifest()
        self.passed(self.preflight('--staged'))
        self.passed(self.preflight('--push', updates=self.update()))
        self.git('add', PQ_SOURCE)
        self.rejected(self.preflight('--staged'), 'stale source ' + PQ_SOURCE)
        self.passed(self.preflight('--push', updates=self.update()))
        self.git('commit', '-m', 'Fixture with stale current-source manifest')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), 'stale source ' + PQ_SOURCE)
        self.git('add', PQ_CORPUS)
        self.passed(self.preflight('--staged'))
        self.rejected(self.preflight('--push', updates=self.update()), 'stale source ' + PQ_SOURCE)
        self.git('commit', '-m', 'Rebind reviewed current-source fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.passed(self.preflight('--push', updates=self.update()))

    def test_pq_missing_linked_and_unmerged_sources_are_rejected(self):
        for path in (PQ_SOURCE, PQ_CORPUS):
            with self.subTest(path=path):
                oid = self.git('rev-parse', 'HEAD:' + path)
                self.git('rm', path)
                self.rejected(self.preflight('--staged'), 'missing, linked or unmerged source ' + path)
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                (self.root / path).symlink_to('missing-target')
                self.git('add', path)
                self.rejected(self.preflight('--staged'), 'missing, linked or unmerged source ' + path)
                self.git('update-index', '--force-remove', path)
                subprocess.run(['git', 'update-index', '--index-info'], cwd=self.root,
                               env=self.env, text=True, input=f'100644 {oid} 2\t{path}\n',
                               capture_output=True, check=True, timeout=10)
                self.rejected(self.preflight('--staged'), 'missing, linked or unmerged source ' + path)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('reset', 'HEAD', '--', path)
                (self.root / path).unlink()
                self.git('checkout', '--', path)

    def test_pq_push_rejects_missing_and_linked_committed_sources(self):
        self.git('rm', PQ_SOURCE)
        self.git('commit', '-m', 'Missing pinned fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.write(PQ_SOURCE, 'reviewed fixture source\n')
        why = 'missing, linked or unmerged source ' + PQ_SOURCE
        self.rejected(self.preflight('--push', updates=self.update()), why)
        (self.root / PQ_SOURCE).unlink()
        (self.root / PQ_SOURCE).symlink_to(PQ_CORPUS)
        self.git('add', PQ_SOURCE)
        self.git('commit', '-m', 'Linked pinned fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), why)

    def test_pq_manifest_rejects_ambiguous_and_invalid_source_pins(self):
        original = (self.root / PQ_CORPUS).read_text()
        manifest = json.loads(original)
        oid = manifest['pinned_blobs'][PQ_SOURCE]
        duplicate = original[:-1] + ', "pinned_blobs": {"' + PQ_SOURCE + '": "' + oid + '"}}'
        for payload, why in (
            (duplicate, 'duplicate corpus field'),
            ('{"schema":"foreign","pinned_blobs":{}}', 'unexpected corpus schema'),
            (json.dumps(dict(manifest, pinned_blobs={})), 'empty or malformed pinned source roster'),
            (json.dumps(dict(manifest, pinned_blobs={PQ_SOURCE: 'not-an-object-id'})), 'malformed source identity'),
            (json.dumps(dict(manifest, pinned_blobs={'../' + PQ_SOURCE: oid})), 'noncanonical pinned source path'),
            (json.dumps(dict(manifest, pinned_blobs={'./' + PQ_SOURCE: oid})), 'noncanonical pinned source path'),
            (json.dumps(dict(manifest, pinned_blobs={PQ_CORPUS: oid})), 'noncanonical pinned source path'),
        ):
            with self.subTest(reason=why):
                self.write(PQ_CORPUS, payload)
                self.git('add', PQ_CORPUS)
                self.write(PQ_CORPUS, original)
                self.rejected(self.preflight('--staged'), why)
                self.passed(self.preflight('--push', updates=self.update()))

    def test_successor_for_staged_and_push_source_pins(self):
        old = self.git('rev-parse', 'HEAD:' + PQ_SOURCE)
        base = self.git('rev-parse', 'HEAD:' + PQ_CORPUS)
        self.write(PQ_SOURCE, 'reviewed new fixture source\n')
        new = self.git('hash-object', PQ_SOURCE)
        row = {'path': PQ_SOURCE, 'old_blob': old, 'new_blob': new}
        canonical = lambda v: json.dumps(v, sort_keys=True, separators=(',', ':'),
                                         ensure_ascii=False).encode()
        scope = {'reviewed_source_commit': self.head, 'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}')}
        ledger = {'schema': 'trnm-pq-current-source-successor-review-v2', **scope, 'rows': {PQ_SOURCE: row}}
        raw = canonical(ledger)
        self.write(PQ_REVIEW, raw.decode())
        manifest = {'schema': 'trnm-pq-current-source-successor-v2', 'status': 'research-only-hold-no-go',
                    'predecessor_corpus_blob': base, **scope, 'review_ledger_sha256': hashlib.sha256(raw).hexdigest(),
                    'source_advancements': {PQ_SOURCE: {'old_blob': old, 'new_blob': new,
                        'review_row_sha256': hashlib.sha256(canonical(row)).hexdigest()}}, 'new_coverage_paths': {}}
        self.write(PQ_SUCCESSOR, canonical(manifest).decode())
        self.git('add', PQ_SOURCE, PQ_SUCCESSOR, PQ_REVIEW)
        self.passed(self.preflight('--staged'))
        self.git('commit', '-m', 'Reviewed successor fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.passed(self.preflight('--push', updates=self.update()))
        self.write(PQ_SOURCE, 'unreviewed source\n')
        self.git('add', PQ_SOURCE)
        self.rejected(self.preflight('--staged'), 'stale source ' + PQ_SOURCE)
        self.passed(self.preflight('--push', updates=self.update()))
        self.git('reset', 'HEAD', '--', PQ_SOURCE)
        self.write(PQ_REVIEW, '{}')
        self.git('add', PQ_REVIEW)
        self.rejected(self.preflight('--staged'), 'successor review ledger differs')
        self.passed(self.preflight('--push', updates=self.update()))

    def test_current_v3_partial_marker_cannot_fallback_to_v2(self):
        markers = ('config/pon/pq-current-source-successor-v3.json',
                   'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                   'scripts/ci/check_pq_current_source_successor_v3.py',
                   'scripts/ci/test_pq_current_source_successor_v3.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v3 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0])
        self.git('commit','-m','Incomplete v3 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v3 publication paths')

    def test_current_v3_all_markers_without_exact_previous_v2_refused(self):
        paths = (PQ_SUCCESSOR, PQ_REVIEW,
                 'config/pon/pq-current-source-successor-v3.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                 'scripts/ci/check_pq_current_source_successor_v3.py',
                 'scripts/ci/test_pq_current_source_successor_v3.py')
        for path in paths:
            self.write(path,'{}')
        self.git('add',*paths)
        self.rejected(self.preflight('--staged'),'v3 frozen previous v2 manifest/review differs')
        self.git('commit','-m','V3 marker and wrong prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v3 frozen previous v2 manifest/review differs')

    def test_current_v4_partial_marker_cannot_fallback_to_v3_or_v2(self):
        markers=('config/pon/pq-current-source-successor-v4.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                 'scripts/ci/check_pq_current_source_successor_v4.py',
                 'scripts/ci/test_pq_current_source_successor_v4.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v4 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0]);self.git('commit','-m','Incomplete v4 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v4 publication paths')

    def test_current_v4_all_markers_without_exact_previous_v3_refused(self):
        # Use only exact prior published V2 metadata, not private payload.
        for path in (PQ_SUCCESSOR,PQ_REVIEW):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        paths=('config/pon/pq-current-source-successor-v3.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
               'scripts/ci/check_pq_current_source_successor_v3.py',
               'scripts/ci/test_pq_current_source_successor_v3.py',
               'config/pon/pq-current-source-successor-v4.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
               'scripts/ci/check_pq_current_source_successor_v4.py',
               'scripts/ci/test_pq_current_source_successor_v4.py')
        for path in paths:self.write(path,'{}')
        self.git('add',PQ_SUCCESSOR,PQ_REVIEW,*paths)
        self.rejected(self.preflight('--staged'),'v4 frozen previous v3 manifest/review differs')
        self.git('commit','-m','V4 marker and wrong V3 prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v4 frozen previous v3 manifest/review differs')

    def test_current_v5_partial_marker_cannot_fallback_to_v4_v3_or_v2(self):
        markers=('config/pon/pq-current-source-successor-v5.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
                 'scripts/ci/check_pq_current_source_successor_v5.py',
                 'scripts/ci/test_pq_current_source_successor_v5.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v5 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0]);self.git('commit','-m','Incomplete v5 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v5 publication paths')

    def test_current_v5_all_markers_without_exact_previous_v4_refused(self):
        for path in (PQ_SUCCESSOR,PQ_REVIEW,
                     'config/pon/pq-current-source-successor-v3.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json'):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        paths=('scripts/ci/check_pq_current_source_successor_v3.py',
               'scripts/ci/test_pq_current_source_successor_v3.py',
               'config/pon/pq-current-source-successor-v4.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
               'scripts/ci/check_pq_current_source_successor_v4.py',
               'scripts/ci/test_pq_current_source_successor_v4.py',
               'config/pon/pq-current-source-successor-v5.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
               'scripts/ci/check_pq_current_source_successor_v5.py',
               'scripts/ci/test_pq_current_source_successor_v5.py')
        for path in paths:self.write(path,'{}')
        self.git('add',PQ_SUCCESSOR,PQ_REVIEW,*paths,
                 'config/pon/pq-current-source-successor-v3.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json')
        self.rejected(self.preflight('--staged'),'v5 frozen previous v4 manifest/review differs')
        self.git('commit','-m','V5 marker and wrong V4 prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v5 frozen previous v4 manifest/review differs')

    def test_current_v6_partial_marker_cannot_fallback_to_v5_v3_or_v2(self):
        markers=('config/pon/pq-current-source-successor-v6.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json',
                 'scripts/ci/check_pq_current_source_successor_v6.py',
                 'scripts/ci/test_pq_current_source_successor_v6.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v6 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0]);self.git('commit','-m','Incomplete v6 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v6 publication paths')

    def test_current_v6_all_markers_without_exact_previous_v5_refused(self):
        for path in (PQ_SUCCESSOR,PQ_REVIEW,
                     'config/pon/pq-current-source-successor-v3.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                     'config/pon/pq-current-source-successor-v4.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json'):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        paths=('scripts/ci/check_pq_current_source_successor_v3.py',
               'scripts/ci/test_pq_current_source_successor_v3.py',
               'scripts/ci/check_pq_current_source_successor_v4.py',
               'scripts/ci/test_pq_current_source_successor_v4.py',
               'config/pon/pq-current-source-successor-v5.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
               'scripts/ci/check_pq_current_source_successor_v5.py',
               'scripts/ci/test_pq_current_source_successor_v5.py',
               'config/pon/pq-current-source-successor-v6.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json',
               'scripts/ci/check_pq_current_source_successor_v6.py',
               'scripts/ci/test_pq_current_source_successor_v6.py')
        for path in paths:self.write(path,'{}')
        self.git('add',PQ_SUCCESSOR,PQ_REVIEW,*paths,
                 'config/pon/pq-current-source-successor-v3.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                 'config/pon/pq-current-source-successor-v4.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json')
        self.rejected(self.preflight('--staged'),'v6 frozen previous v5 manifest/review differs')
        self.git('commit','-m','V6 marker and wrong V5 prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v6 frozen previous v5 manifest/review differs')

    def test_current_v7_partial_marker_cannot_fallback_to_v6_v3_or_v2(self):
        markers=('config/pon/pq-current-source-successor-v7.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V7.json',
                 'scripts/ci/check_pq_current_source_successor_v7.py',
                 'scripts/ci/test_pq_current_source_successor_v7.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v7 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0]);self.git('commit','-m','Incomplete v7 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v7 publication paths')

    def test_current_v7_all_markers_without_exact_previous_v6_refused(self):
        for path in (PQ_SUCCESSOR,PQ_REVIEW,
                     'config/pon/pq-current-source-successor-v3.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                     'config/pon/pq-current-source-successor-v4.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                     'config/pon/pq-current-source-successor-v5.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json'):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        paths=('scripts/ci/check_pq_current_source_successor_v3.py',
               'scripts/ci/test_pq_current_source_successor_v3.py',
               'scripts/ci/check_pq_current_source_successor_v4.py',
               'scripts/ci/test_pq_current_source_successor_v4.py',
               'scripts/ci/check_pq_current_source_successor_v5.py',
               'scripts/ci/test_pq_current_source_successor_v5.py',
               'config/pon/pq-current-source-successor-v6.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json',
               'scripts/ci/check_pq_current_source_successor_v6.py',
               'scripts/ci/test_pq_current_source_successor_v6.py',
               'config/pon/pq-current-source-successor-v7.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V7.json',
               'scripts/ci/check_pq_current_source_successor_v7.py',
               'scripts/ci/test_pq_current_source_successor_v7.py')
        for path in paths:self.write(path,'{}')
        self.git('add',PQ_SUCCESSOR,PQ_REVIEW,*paths,
                 'config/pon/pq-current-source-successor-v3.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                 'config/pon/pq-current-source-successor-v4.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                 'config/pon/pq-current-source-successor-v5.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json')
        self.rejected(self.preflight('--staged'),'v7 frozen previous v6 manifest/review differs')
        self.git('commit','-m','V7 marker and wrong V6 prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v7 frozen previous v6 manifest/review differs')

    def test_current_v8_partial_marker_cannot_fallback_to_v7_v3_or_v2(self):
        markers=('config/pon/pq-current-source-successor-v8.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V8.json',
                 'scripts/ci/check_pq_current_source_successor_v8.py',
                 'scripts/ci/test_pq_current_source_successor_v8.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v8 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0]);self.git('commit','-m','Incomplete v8 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v8 publication paths')

    def test_current_v8_all_markers_without_exact_previous_v7_refused(self):
        for path in (PQ_SUCCESSOR,PQ_REVIEW,
                     'config/pon/pq-current-source-successor-v3.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                     'config/pon/pq-current-source-successor-v4.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                     'config/pon/pq-current-source-successor-v5.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
                     'config/pon/pq-current-source-successor-v6.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json'):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        paths=('scripts/ci/check_pq_current_source_successor_v3.py',
               'scripts/ci/test_pq_current_source_successor_v3.py',
               'scripts/ci/check_pq_current_source_successor_v4.py',
               'scripts/ci/test_pq_current_source_successor_v4.py',
               'scripts/ci/check_pq_current_source_successor_v5.py',
               'scripts/ci/test_pq_current_source_successor_v5.py',
               'scripts/ci/check_pq_current_source_successor_v6.py',
               'scripts/ci/test_pq_current_source_successor_v6.py',
               'config/pon/pq-current-source-successor-v7.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V7.json',
               'scripts/ci/check_pq_current_source_successor_v7.py',
               'scripts/ci/test_pq_current_source_successor_v7.py',
               'config/pon/pq-current-source-successor-v8.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V8.json',
               'scripts/ci/check_pq_current_source_successor_v8.py',
               'scripts/ci/test_pq_current_source_successor_v8.py')
        for path in paths:self.write(path,'{}')
        self.git('add',PQ_SUCCESSOR,PQ_REVIEW,*paths,
                 'config/pon/pq-current-source-successor-v3.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                 'config/pon/pq-current-source-successor-v4.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                 'config/pon/pq-current-source-successor-v5.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
                 'config/pon/pq-current-source-successor-v6.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json')
        self.rejected(self.preflight('--staged'),'v8 frozen previous v7 manifest/review differs')
        self.git('commit','-m','V8 marker and wrong V7 prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v8 frozen previous v7 manifest/review differs')

    def test_current_v9_partial_marker_cannot_fallback_to_v8_v3_or_v2(self):
        markers=('config/pon/pq-current-source-successor-v9.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V9.json',
                 'scripts/ci/check_pq_current_source_successor_v9.py',
                 'scripts/ci/test_pq_current_source_successor_v9.py')
        for marker in markers:
            with self.subTest(marker=marker):
                self.write(marker,'{}')
                self.git('add',marker)
                self.rejected(self.preflight('--staged'),'incomplete explicit v9 publication paths')
                self.passed(self.preflight('--push',updates=self.update()))
                self.git('reset','HEAD','--',marker)
                (self.root/marker).unlink()
        self.write(markers[0],'{}')
        self.git('add',markers[0]);self.git('commit','-m','Incomplete v9 marker fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'incomplete explicit v9 publication paths')

    def test_current_v9_all_markers_without_exact_previous_v8_refused(self):
        for path in (PQ_SUCCESSOR,PQ_REVIEW,
                     'config/pon/pq-current-source-successor-v3.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                     'config/pon/pq-current-source-successor-v4.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                     'config/pon/pq-current-source-successor-v5.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
                     'config/pon/pq-current-source-successor-v6.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json',
                     'config/pon/pq-current-source-successor-v7.json',
                     'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V7.json'):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        paths=('scripts/ci/check_pq_current_source_successor_v3.py',
               'scripts/ci/test_pq_current_source_successor_v3.py',
               'scripts/ci/check_pq_current_source_successor_v4.py',
               'scripts/ci/test_pq_current_source_successor_v4.py',
               'scripts/ci/check_pq_current_source_successor_v5.py',
               'scripts/ci/test_pq_current_source_successor_v5.py',
               'scripts/ci/check_pq_current_source_successor_v6.py',
               'scripts/ci/test_pq_current_source_successor_v6.py',
               'scripts/ci/check_pq_current_source_successor_v7.py',
               'scripts/ci/test_pq_current_source_successor_v7.py',
               'config/pon/pq-current-source-successor-v8.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V8.json',
               'scripts/ci/check_pq_current_source_successor_v8.py',
               'scripts/ci/test_pq_current_source_successor_v8.py',
               'config/pon/pq-current-source-successor-v9.json',
               'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V9.json',
               'scripts/ci/check_pq_current_source_successor_v9.py',
               'scripts/ci/test_pq_current_source_successor_v9.py')
        for path in paths:self.write(path,'{}')
        self.git('add',PQ_SUCCESSOR,PQ_REVIEW,*paths,
                 'config/pon/pq-current-source-successor-v3.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json',
                 'config/pon/pq-current-source-successor-v4.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json',
                 'config/pon/pq-current-source-successor-v5.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json',
                 'config/pon/pq-current-source-successor-v6.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json',
                 'config/pon/pq-current-source-successor-v7.json',
                 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V7.json')
        self.rejected(self.preflight('--staged'),'v9 frozen previous v8 manifest/review differs')
        self.git('commit','-m','V9 marker and wrong V8 prior fixture')
        self.head=self.git('rev-parse','HEAD')
        self.rejected(self.preflight('--push',updates=self.update()),'v9 frozen previous v8 manifest/review differs')

    def test_checkout_https_without_suffix_audits_detached_head(self):
        self.git('checkout', '--detach', self.head)
        self.passed(self.preflight())

    def test_exact_repository_spellings_allow_audit_and_dev(self):
        for origin in ORIGINS:
            for mode in ('--audit', '--dev'):
                with self.subTest(origin=origin, mode=mode):
                    self.git('remote', 'set-url', 'origin', origin)
                    self.passed(self.preflight(mode))

    def test_foreign_or_decorated_origins_are_not_normalized(self):
        for origin in (
            HTTPS.replace('github.com', 'github.com.evil.invalid'),
            HTTPS.replace('TrillionniumFoundation', 'OtherOwner'),
            HTTPS + '-fork.git', HTTPS + '.git/extra', HTTPS + '?ref=main',
            HTTPS + '#main', HTTPS + '/', HTTPS.replace('https:', 'http:'),
            HTTPS.replace('github.com', 'github.com@evil.invalid'),
            'ssh://git@github.com/TrillionniumFoundation/Trillionnium-Chain.git',
            '/tmp/Trillionnium-Chain.git',
        ):
            with self.subTest(origin=origin):
                self.git('remote', 'set-url', 'origin', origin)
                self.rejected(self.preflight(), 'origin mismatch')

    def test_push_hook_accepts_only_canonical_repository_spellings(self):
        for origin in ORIGINS:
            self.git('remote', 'set-url', 'origin', origin)
            for target in ORIGINS:
                with self.subTest(origin=origin, target=target):
                    self.passed(self.preflight('--push', target=target, updates=self.update()))

    def test_push_remote_name_and_destination_still_reject(self):
        self.rejected(self.preflight('--push', remote='other', updates=self.update()),
                      'push target mismatch')
        for target in (HTTPS + '-fork.git', HTTPS + '?ref=main', 'file:///tmp/repo'):
            with self.subTest(target=target):
                self.rejected(self.preflight('--push', target=target, updates=self.update()),
                              'push target mismatch')

    def test_canonical_push_target_does_not_rescue_foreign_origin(self):
        self.git('remote', 'set-url', 'origin', HTTPS + '-fork.git')
        self.rejected(self.preflight('--push', updates=self.update()), 'origin mismatch')

    def test_detached_source_is_audit_only(self):
        self.git('checkout', '--detach', self.head)
        for mode in ('--dev', '--staged', '--push'):
            with self.subTest(mode=mode):
                self.rejected(self.preflight(mode, updates=self.update()),
                              'not an allowed development branch')

    def test_protected_branch_cannot_become_a_development_branch(self):
        self.git('branch', '-m', 'main')
        for mode in ('--dev', '--staged', '--push'):
            with self.subTest(mode=mode):
                self.rejected(self.preflight(mode, updates=self.update()),
                              'not an allowed development branch')

    def test_activation_and_preservation_policy_are_not_relaxed(self):
        self.policy['consensus']['production_consensus_activation'] = True
        self.write_policy()
        self.rejected(self.preflight(), 'activation changed')
        self.policy['consensus']['production_consensus_activation'] = False
        self.policy['repository']['block_force_push'] = False
        self.write_policy()
        self.rejected(self.preflight(), 'remote preservation contract changed')

    def test_staged_and_push_modes_read_their_own_source(self):
        self.policy['consensus']['production_consensus_activation'] = True
        self.write_policy()
        self.rejected(self.preflight('--dev'), 'activation changed')
        self.passed(self.preflight('--staged'))
        self.passed(self.preflight('--push', updates=self.update()))
        self.git('add', 'PROJECT_BOUNDARY.json')
        self.rejected(self.preflight('--staged'), 'activation changed')
        self.passed(self.preflight('--push', updates=self.update()))

    def test_non_fast_forward_update_is_rejected(self):
        unrelated = self.git('commit-tree', self.git('rev-parse', 'HEAD^{tree}'),
                             '-m', 'Unrelated fixture history')
        self.rejected(self.preflight('--push', updates=self.update(old=unrelated)),
                      'non-fast-forward push rejected')

    def test_missing_updates_deletion_and_unchecked_sha_reject(self):
        self.rejected(self.preflight('--push'), 'no exact push updates supplied')
        for sha in ('0' * 40, self.old):
            with self.subTest(sha=sha):
                self.rejected(self.preflight('--push', updates=self.update(sha=sha)),
                              'only checked-out HEAD can be pushed')

    def test_new_branch_must_be_the_checked_out_continuation(self):
        self.passed(self.preflight('--push', updates=self.update(old='0' * 40)))
        self.rejected(self.preflight('--push', updates=self.update(
            old='0' * 40, remote='refs/heads/fix/chain-unrelated')),
            'new continuation must be the checked-out branch')

    def test_protected_remote_branch_and_mixed_updates_reject(self):
        protected = self.update(remote='refs/heads/main')
        self.rejected(self.preflight('--push', updates=protected),
                      'protected/invalid remote branch')
        self.rejected(self.preflight('--push', updates=self.update() + protected),
                      'protected/invalid remote branch')

    def test_source_inventory_and_external_path_dependency_still_reject(self):
        self.write('config/portability-inventory-v1.json', '{"packages":[]}')
        self.rejected(self.preflight(), 'workspace/source inventory mismatch')
        self.write('config/portability-inventory-v1.json',
                   json.dumps({'packages': [{'package': 'fixture'}]}))
        self.write('trillionnium/crates/fixture/Cargo.toml',
                   '[package]\nname="fixture"\nversion="0.0.0"\n'
                   '[dependencies]\nforeign={path="../../../outside"}\n')
        self.rejected(self.preflight(), 'external path dependency')

    def test_checker_does_not_modify_refs_config_or_tracked_files(self):
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.passed(self.preflight())
        self.rejected(self.preflight('--push', updates=self.update(sha='0' * 40)),
                      'only checked-out HEAD can be pushed')
        after = (self.git('show-ref'), self.git('config', '--local', '--list'),
                 self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertEqual(before, after)


    @staticmethod
    def _publication_markers(version):
        return (f'config/pon/pq-current-source-successor-v{version}.json',
                f'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V{version}.json',
                f'scripts/ci/check_pq_current_source_successor_v{version}.py',
                f'scripts/ci/test_pq_current_source_successor_v{version}.py')

    def test_latest_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        for version in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
            markers = self._publication_markers(version)
            # All 14 nonempty proper subsets, including missing either metadata file.
            for mask in range(1, 15):
                selected = [path for i, path in enumerate(markers) if mask & (1 << i)]
                with self.subTest(version=version, mask=mask):
                    for path in selected:
                        self.write(path, '{}\n')
                    self.git('add', *selected)
                    expected = f'incomplete explicit v{version} publication paths'
                    self.rejected(self.preflight('--staged'), expected)
                    self.passed(self.preflight('--push', updates=self.update()))
                    self.git('commit', '-m', 'Partial publication marker fixture')
                    self.head = self.git('rev-parse', 'HEAD')
                    self.rejected(self.preflight('--push', updates=self.update()), expected)
                    self.git('reset', '--hard', original_head)
                    self.head = original_head

    def test_latest_complete_markers_require_previous_version_markers(self):
        original_head = self.head
        for version in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
            with self.subTest(version=version):
                markers = self._publication_markers(version)
                for path in markers:
                    self.write(path, '{}\n')
                self.git('add', *markers)
                expected = f'v{version} previous v{version - 1} publication paths absent'
                self.rejected(self.preflight('--staged'), expected)
                self.git('commit', '-m', 'Missing previous publication fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), expected)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_latest_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for version in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
            for altered_slot in (0, 1):
                with self.subTest(version=version, altered_slot=altered_slot):
                    for prior in range(2, version):
                        markers = self._publication_markers(prior)
                        for path in markers[:2]:
                            target = self.root / path
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_bytes((ROOT / path).read_bytes())
                        if prior >= 3:
                            for path in markers[2:]:
                                self.write(path, '# Frozen-version marker fixture\n')
                    for path in self._publication_markers(version):
                        self.write(path, '{}\n')
                    altered = self.root / self._publication_markers(version - 1)[altered_slot]
                    altered.write_bytes(altered.read_bytes() + b'\n')
                    self.git('add', '.')
                    expected = f'v{version} frozen previous v{version - 1} manifest/review differs'
                    self.rejected(self.preflight('--staged'), expected)
                    self.git('commit', '-m', 'Frozen metadata whitespace mutation fixture')
                    self.head = self.git('rev-parse', 'HEAD')
                    self.rejected(self.preflight('--push', updates=self.update()), expected)
                    self.git('reset', '--hard', original_head)
                    self.head = original_head

    def test_latest_markers_do_not_relax_detached_or_protected_branch_rule(self):
        marker = self._publication_markers(15)[2]
        self.write(marker, '# Partial latest marker fixture\n')
        self.git('add', marker)
        self.git('checkout', '--detach', self.head)
        for mode in ('--dev', '--staged', '--push'):
            with self.subTest(branch='detached', mode=mode):
                self.rejected(self.preflight(mode, updates=self.update()),
                              'not an allowed development branch')
        self.git('checkout', BRANCH)
        self.git('branch', '-m', 'main')
        for mode in ('--dev', '--staged', '--push'):
            with self.subTest(branch='main', mode=mode):
                self.rejected(self.preflight(mode, updates=self.update()),
                              'not an allowed development branch')

    def test_unknown_future_publication_markers_cannot_fallback(self):
        original_head = self.head
        for marker in self._publication_markers(33):
            with self.subTest(marker=marker):
                self.write(marker, '{}\n')
                self.git('add', marker)
                self.rejected(self.preflight('--staged'), 'unsupported future publication marker')
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Unsupported future marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()),
                              'unsupported future publication marker')
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def _checkpoint_git_bytes(self, *args):
        return subprocess.run(
            ['git', '--no-replace-objects', '-c', 'protocol.allow=never', *args],
            cwd=self.root, env={**self.env, 'GIT_NO_LAZY_FETCH': '1'},
            capture_output=True, check=True, timeout=10).stdout

    @staticmethod
    def _checkpoint_inventory_text(paths):
        # Valid fixture input for the existing native inventory format.
        lines = ['// Embedded exact bytes. Regenerate inventory when adding native source files.',
                 'pub const FILES: &[(&str, &[u8])] = &[']
        for path in sorted(paths):
            lines.extend(('    (', f'        "{path}",',
                          '        include_bytes!(concat!(',
                          '            env!("CARGO_MANIFEST_DIR"),',
                          f'            "/../../../{path}"', '        )),', '    ),'))
        return '\n'.join([*lines, '];']) + '\n'

    def _checkpoint_fixture(self, *, omit_inventory_path=None, version=11):
        """Real local Git S/M objects; only the source-checkpoint helper is exercised.

        These small synthetic source bytes are not the 645-row corpus, an actual
        candidate publication, a native build, or a private evidence qualification.
        The existing fixture-only hook isolation in setUp remains unchanged.
        """
        spec = importlib.util.spec_from_file_location(
            'boundary_checkpoint_contract', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        inventory = 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'
        source_paths = frozenset({
            'README.md', 'scripts/ci/project_boundary.py', 'scripts/ci/test_project_boundary.py',
            'scripts/ci/check_pq_current_source_successor_v11.py',
            'scripts/ci/test_pq_current_source_successor_v11.py', inventory,
            'trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation.rs',
            'trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation_snapshot_tests.rs',
        })
        if version == 12:
            source_paths = frozenset({
                'docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md',
                'scripts/dev_circuit_usefulness_readback.py',
                'scripts/test_dev_circuit_usefulness_readback.py',
                'scripts/ci/project_boundary.py', 'scripts/ci/test_project_boundary.py',
                'scripts/ci/check_pq_current_source_successor_v12.py',
                'scripts/ci/test_pq_current_source_successor_v12.py', inventory,
            })
        if version == 13:
            source_paths = frozenset(['docs/development/specs/pon/NATIVE_HEAD_EVALUATION_V1.md', 'docs/development/specs/pon/examples/native_head_admission_v1.json', 'docs/development/specs/pon/examples/native_head_request_v1.json', 'scripts/ci/check_pq_current_source_successor_v13.py', 'scripts/ci/project_boundary.py', 'scripts/ci/test_pq_current_source_successor_v13.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_evaluation.py', 'scripts/test_dev_native_head_evaluation.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
        if version == 14:
            source_paths = frozenset(['docs/development/specs/pon/NATIVE_HEAD_PROVENANCE_CLUSTER_REVIEW_V1.md', 'scripts/ci/check_pq_current_source_successor_v14.py', 'scripts/ci/project_boundary.py', 'scripts/ci/test_pq_current_source_successor_v14.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_cluster_review.py', 'scripts/test_dev_native_head_cluster_review.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
        if version == 15:
            source_paths = frozenset([".github/workflows/cell-learning-business-readback.yml","README.md","docs/development/specs/pon/CELL_LEARNING_COMPLETION_REDACTED_VIEW_V1.md","scripts/cell_learning_completion_redacted_view.py","scripts/ci/check_pq_current_source_successor_v15.py","scripts/ci/project_boundary.py","scripts/ci/run_cell_learning_business_readback.py","scripts/ci/test_pq_current_source_successor_v15.py","scripts/ci/test_project_boundary.py","scripts/test_cell_learning_completion_join.py","scripts/test_cell_learning_completion_redacted_view.py","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
        if version == 16:
            source_paths = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md', 'scripts/ci/check_pq_current_source_successor_v16.py', 'scripts/ci/project_boundary.py', 'scripts/ci/run_cell_learning_business_readback.py', 'scripts/ci/test_cell_learning_business_collector_roster.py', 'scripts/ci/test_pq_current_source_successor_v16.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_next_use_pair.py', 'scripts/test_dev_native_head_next_use_pair.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
        if version == 17:
            source_paths = frozenset(["docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","scripts/ci/check_pq_current_source_successor_v17.py","scripts/ci/project_boundary.py","scripts/ci/test_pq_current_source_successor_v17.py","scripts/ci/test_project_boundary.py","scripts/ci/test_w1_factorial_native_gate.py","scripts/ci/w1_native_controls.py","scripts/ci/w1_native_rosters_v1.json","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
        if version == 18:
            source_paths = frozenset([".github/workflows/pon-confirmation-process-cost-diagnostic.yml","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","docs/development/specs/pon/CONFIRMATION_PROCESS_COST_DIAGNOSTIC_V1.md","scripts/ci/check_pq_current_source_successor_v18.py","scripts/ci/project_boundary.py","scripts/ci/run_from_zero_host.py","scripts/ci/test_from_zero_host_ci.py","scripts/ci/test_pq_current_source_successor_v18.py","scripts/ci/test_project_boundary.py","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
        if version == 19:
            source_paths = frozenset([".github/workflows/pon-confirmation-process-cost-diagnostic.yml","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","scripts/ci/check_pq_current_source_successor_v19.py","scripts/ci/project_boundary.py","scripts/ci/test_from_zero_host_ci.py","scripts/ci/test_pq_current_source_successor_v19.py","scripts/ci/test_project_boundary.py","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
        if version == 20:
            source_paths = boundary.PQ_V20_DELTA_PATHS
        metadata_paths = frozenset(self._publication_markers(version)[:2])
        self.assertEqual(source_paths, getattr(boundary, f'PQ_V{version}_DELTA_PATHS'))
        new_coverage = ({'README.md'} if version == 11 else {
            'docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md',
            'scripts/dev_circuit_usefulness_readback.py',
            'scripts/test_dev_circuit_usefulness_readback.py',
        }) | set(self._publication_markers(version)[2:])
        if version == 13:
            new_coverage = set(['docs/development/specs/pon/NATIVE_HEAD_EVALUATION_V1.md', 'docs/development/specs/pon/examples/native_head_admission_v1.json', 'docs/development/specs/pon/examples/native_head_request_v1.json', 'scripts/ci/check_pq_current_source_successor_v13.py', 'scripts/ci/test_pq_current_source_successor_v13.py', 'scripts/dev_native_head_evaluation.py', 'scripts/test_dev_native_head_evaluation.py'])
        if version == 14:
            new_coverage = set(['docs/development/specs/pon/NATIVE_HEAD_PROVENANCE_CLUSTER_REVIEW_V1.md', 'scripts/ci/check_pq_current_source_successor_v14.py', 'scripts/ci/test_pq_current_source_successor_v14.py', 'scripts/dev_native_head_cluster_review.py', 'scripts/test_dev_native_head_cluster_review.py'])
        if version == 15:
            new_coverage = set(["docs/development/specs/pon/CELL_LEARNING_COMPLETION_REDACTED_VIEW_V1.md","scripts/cell_learning_completion_redacted_view.py","scripts/ci/check_pq_current_source_successor_v15.py","scripts/ci/run_cell_learning_business_readback.py","scripts/ci/test_pq_current_source_successor_v15.py","scripts/test_cell_learning_completion_join.py","scripts/test_cell_learning_completion_redacted_view.py"])
        if version == 16:
            new_coverage = set(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md', 'scripts/ci/check_pq_current_source_successor_v16.py', 'scripts/ci/test_cell_learning_business_collector_roster.py', 'scripts/ci/test_pq_current_source_successor_v16.py', 'scripts/dev_native_head_next_use_pair.py', 'scripts/test_dev_native_head_next_use_pair.py'])
        if version == 17:
            new_coverage = set(self._publication_markers(17)[2:])
        if version == 18:
            new_coverage = set([".github/workflows/pon-confirmation-process-cost-diagnostic.yml","docs/development/specs/pon/CONFIRMATION_PROCESS_COST_DIAGNOSTIC_V1.md","scripts/ci/check_pq_current_source_successor_v18.py","scripts/ci/test_from_zero_host_ci.py","scripts/ci/test_pq_current_source_successor_v18.py"])
        if version == 19:
            new_coverage = set(self._publication_markers(19)[2:])
        if version == 20:
            new_coverage = set(boundary.PQ_V20_ADDED_SOURCE_PATHS)
        for path in source_paths - set(self._publication_markers(version)[2:]):
            self.write(path, ('previous fixture README\n' if version == 15 else '')
                       if path == 'README.md' else f'previous fixture source: {path}\n')
        self.write('trillionnium/Cargo.lock', '# Fixture lock identity\n')
        self.git('add', '.')
        self.git('commit', '-m', 'Source-checkpoint fixture predecessor')
        previous = {'commit': self.git('rev-parse', 'HEAD'),
                    'tree': self.git('rev-parse', 'HEAD^{tree}')}
        historical_previous, bridge = previous, None
        if version == 20:
            added = {}
            for path in sorted(boundary.PQ_V20_SOURCE_BASE_BRIDGE['added_paths']):
                self.write(path, 'isolated bridge fixture: '+path+'\n')
                self.git('add', path)
                added[path] = {'mode':'100644','blob':self.git('rev-parse', ':'+path)}
            self.git('commit', '-m', 'Exact docs-only source-base fixture')
            previous = {'commit':self.git('rev-parse','HEAD'),
                        'tree':self.git('rev-parse','HEAD^{tree}')}
            bridge = {'previous_commit':historical_previous['commit'],
                      'previous_tree':historical_previous['tree'],
                      'commit':previous['commit'],'tree':previous['tree'],
                      'parent':historical_previous['commit'],'added_paths':added}
        for path in source_paths - {inventory}:
            self.write(path, '' if version == 15 and path == 'README.md'
                       else f'reviewed fixture source: {path}\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {path for path in names
                           if path.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(path).suffix in {'.rs', '.json', '.der'}
                                or Path(path).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable source-checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {}}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            target = 'new_coverage_paths' if path in new_coverage else 'source_advancements'
            successor[target][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        if bridge is not None:
            successor['source_base_bridge'] = bridge
        self.write(self._publication_markers(version)[0], json.dumps(successor))
        self.write(self._publication_markers(version)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical_previous, 'bridge': bridge}

    def _checkpoint_check(self, state, mode, *, supplied_head=None):
        head = self.git('rev-parse', 'HEAD')
        boundary = state['boundary']

        def regular_oid(path):
            if mode == '--staged':
                raw = self._checkpoint_git_bytes('ls-files', '--stage', '-z', '--', path)
            else:
                raw = self._checkpoint_git_bytes('ls-tree', '-z', head, '--', path)
            entries = [row for row in raw.split(b'\0') if row]
            boundary.require(len(entries) == 1, 'fixture source is missing or unmerged: ' + path)
            header, selected_path = entries[0].split(b'\t', 1)
            fields = header.split()
            boundary.require(selected_path.decode() == path and len(fields) == 3
                             and fields[0] in (b'100644', b'100755'),
                             'fixture source is not regular: ' + path)
            if mode == '--staged':
                boundary.require(fields[2] == b'0', 'fixture source is unmerged: ' + path)
                return fields[1].decode()
            boundary.require(fields[1] == b'blob', 'fixture source is not a blob: ' + path)
            return fields[2].decode()

        if state.get('bridge') is not None:
            boundary.require(state['successor']['source_base_bridge']==state['bridge'],
                             'fixture bridge descriptor differs')
            observed_base=boundary.require_source_base_bridge(
                state['historical_previous'],state['bridge'],
                self._checkpoint_git_bytes,boundary.require)
            boundary.require(observed_base==state['previous'],'fixture source base differs')
        return boundary.require_source_checkpoint(
            mode, supplied_head or head, state['successor'], state['ledger'],
            self._checkpoint_git_bytes, regular_oid, boundary.require,
            state['previous'], state['source_paths'], state['metadata_paths'])

    def _checkpoint_commit_metadata(self):
        self.git('commit', '-m', 'Exact metadata-child fixture')
        self.head = self.git('rev-parse', 'HEAD')
        return self.head

    def test_checkpoint_exact_metadata_index_and_direct_child_succeed(self):
        state = self._checkpoint_fixture()
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        self._checkpoint_commit_metadata()
        self.assertEqual(self.git('rev-list', '--parents', '-n', '1', 'HEAD').split(),
                         [self.head, state['checkpoint']])
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                self.assertIsNone(self._checkpoint_check(state, mode))

    def test_v12_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=12)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/dev_circuit_usefulness_readback.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged composition change\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')

    def test_v13_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=13)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/dev_native_head_evaluation.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged composition change\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')

    def test_v14_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=14)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/dev_native_head_cluster_review.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged composition change\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')

    def test_v15_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=15)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/cell_learning_completion_redacted_view.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged composition change\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')


    def test_v16_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=16)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/dev_native_head_next_use_pair.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged composition change\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')

    def test_partial_v16_publication_markers_cannot_fallback(self):
        original_head = self.head
        for marker in self._publication_markers(16):
            with self.subTest(marker=marker):
                self.write(marker, '{}\n')
                self.git('add', marker)
                self.rejected(self.preflight('--staged'), 'incomplete explicit v16 publication paths')
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Incomplete V16 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()),
                              'incomplete explicit v16 publication paths')
                self.git('reset', '--hard', original_head)
                self.head = original_head


    def test_v17_contract_matches_reviewed_source_successor(self):
        import check_pq_current_source_successor_v17 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v17_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V17_PREVIOUS, successor.PREVIOUS_V16)
        self.assertEqual(boundary.PQ_V17_ENTRY_COUNT, 677)
        self.assertEqual(boundary.PQ_V17_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V17_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V17_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(len(boundary.PQ_V17_DELTA_PATHS), 9)

    def test_v17_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=17)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/ci/w1_native_controls.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged native roster replacement\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')

    def test_v18_contract_matches_reviewed_source_successor(self):
        import check_pq_current_source_successor_v18 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v18_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V18_PREVIOUS, successor.PREVIOUS_V17)
        self.assertEqual(boundary.PQ_V18_ENTRY_COUNT, 683)
        self.assertEqual(boundary.PQ_V18_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V18_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V18_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(len(boundary.PQ_V18_DELTA_PATHS), 10)

    def test_v18_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=18)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/ci/run_from_zero_host.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged process-cost replacement\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')

    def test_v19_contract_matches_reviewed_source_successor(self):
        import check_pq_current_source_successor_v19 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v19_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V19_PREVIOUS, successor.PREVIOUS_V18)
        self.assertEqual(boundary.PQ_V19_ENTRY_COUNT, 685)
        self.assertEqual(boundary.PQ_V19_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V19_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V19_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(len(boundary.PQ_V19_DELTA_PATHS), 8)

    def test_v19_checkpoint_exact_metadata_child_and_refusal_controls(self):
        state = self._checkpoint_fixture(version=19)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                self.assertIsNone(self._checkpoint_check(state, mode))
        path = 'scripts/ci/test_from_zero_host_ci.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'Unreviewed staged source-handoff replacement\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')


    def test_v20_contract_matches_reviewed_source_successor(self):
        import check_pq_current_source_successor_v20 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v20_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V20_PREVIOUS, successor.PREVIOUS_V19)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertEqual(boundary.PQ_V20_ENTRY_COUNT, 703)
        self.assertEqual(boundary.PQ_V20_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V20_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V20_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(len(boundary.PQ_V20_DELTA_PATHS), 25)
        self.assertEqual(len(boundary.PQ_V20_ADDED_SOURCE_PATHS), 18)
        self.assertTrue(boundary.PQ_V20_EXACT_SOURCE_BLOBS)

    def _v20_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v20 as successor
        # Replace only independently supplied fixture trust identities. All
        # source/Git readers, checkpoint checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V19', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs':{
                path:row['new_blob'] for path,row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()}}
            return successor.verify_source_checkpoint(
                self.root.resolve(),self.git('rev-parse','HEAD'),self.git('rev-parse','HEAD^{tree}'),
                state['successor'],state['ledger'],effective)

    def test_v20_exact_bridge_source_checkpoint_and_metadata_child(self):
        state = self._checkpoint_fixture(version=20)
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        self.assertIsNone(self._checkpoint_check(state, '--push'))
        self.assertGreater(self._v20_checker_checkpoint(state), 0)

    def test_v20_wrong_actual_source_parent_is_rejected_by_both_checks(self):
        import check_pq_current_source_successor_v20 as successor
        state = self._checkpoint_fixture(version=20)
        self._checkpoint_commit_metadata()
        wrong_source = self.git(
            'commit-tree',state['successor']['reviewed_source_tree'],
            '-p',state['historical_previous']['commit'],'-m','Wrong source-base parent fixture')
        state['successor']['reviewed_source_commit'] = wrong_source
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v20_checker_checkpoint(state)

    def test_v20_metadata_child_with_extra_file_is_rejected_by_both_checks(self):
        import check_pq_current_source_successor_v20 as successor
        state = self._checkpoint_fixture(version=20)
        self.write('unreviewed-child.txt','not a V20 metadata file\n')
        self.git('add','unreviewed-child.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,'unexpected metadata-child source change'):
            self._v20_checker_checkpoint(state)

    def test_v20_bridge_with_wrong_actual_parent_is_rejected_before_checkpoint(self):
        state = self._checkpoint_fixture(version=20)
        bridge = state['bridge']
        bridge['commit'] = self.git('commit-tree',bridge['tree'],
                                   '-p',state['checkpoint'],'-m','Wrong bridge parent fixture')
        with self.assertRaisesRegex(ValueError,'source base bridge is not the exact direct child'):
            self._checkpoint_check(state, '--staged')


    def test_v21_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(21)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v21 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V21 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v21_complete_markers_require_frozen_v20_markers(self):
        markers = self._publication_markers(21)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v21 previous v20 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V20 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v21_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 21):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(21):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(20)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v21 frozen previous v20 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V20 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v21_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v21 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v21_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V21_PREVIOUS, successor.PREVIOUS_V20)
        self.assertEqual(boundary.PQ_V21_PREVIOUS['commit'],
                         '121e975a631f57f26fae733a11f3610d17c2e389')
        self.assertEqual(boundary.PQ_V21_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V21_ENTRY_COUNT, 726)
        self.assertEqual(boundary.PQ_V21_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V21_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V21_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V21_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V21_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V21_DELTA_PATHS - boundary.PQ_V21_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V21_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v21_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._checkpoint_fixture(version=20)
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V21_DELTA_PATHS
        metadata_paths = frozenset(self._publication_markers(21)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V21 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V21 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('new_coverage_paths' if path in boundary.PQ_V21_ADDED_SOURCE_PATHS
                        else 'source_advancements')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(21)[0], json.dumps(successor))
        self.write(self._publication_markers(21)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'bridge': historical['bridge']}

    def _v21_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v21_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v21_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v21 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V20', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': {
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()}}
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v21_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v21_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v21_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v21_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v21_checkpoint_check(state, mode))
        self.assertGreater(self._v21_checker_checkpoint(state), 0)

    def test_v21_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v21_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v21_checker_checkpoint(state)

    def test_v21_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v21_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v21_checker_checkpoint(state)

    def test_v21_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture(omit_inventory_path=self._publication_markers(21)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v21_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v21_checker_checkpoint(state)

    def test_v21_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v21 as successor
        path = 'trillionnium/crates/trnm-checkpoint-types/src/cell_adoption_floor_v1.rs'
        state = self._v21_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v21_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v21_checker_checkpoint(state)

    def test_v21_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture()
        self.write('unreviewed-v21.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v21.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v21_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v21_checker_checkpoint(state)

    def test_v21_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v21_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v21_checker_checkpoint(state)

    def test_v21_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v21_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v21_checker_checkpoint(state)

    def test_v21_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v21 as successor
        state = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v21_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v21_checker_checkpoint(state)

    def test_v21_checkpoint_checks_are_read_only(self):
        state = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v21_checkpoint_check(state, '--push'))
        self.assertGreater(self._v21_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v22_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(22)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v22 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V22 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v22_complete_markers_require_frozen_v21_markers(self):
        markers = self._publication_markers(22)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v22 previous v21 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V21 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v22_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 22):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(22):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(21)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v22 frozen previous v21 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V21 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v22_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v22 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v22_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V22_PREVIOUS, successor.PREVIOUS_V21)
        self.assertEqual(boundary.PQ_V22_PREVIOUS['commit'],
                         '7bcb488fbf7971a3d8571ea2fa5987e30a42ca23')
        self.assertEqual(boundary.PQ_V22_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V22_ENTRY_COUNT, 730)
        self.assertEqual(boundary.PQ_V22_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V22_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V22_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V22_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V22_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V22_DELTA_PATHS - boundary.PQ_V22_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V22_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v22_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v21_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V22_DELTA_PATHS
        metadata_paths = frozenset(self._publication_markers(22)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V22 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V22 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('new_coverage_paths' if path in boundary.PQ_V22_ADDED_SOURCE_PATHS
                        else 'source_advancements')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(22)[0], json.dumps(successor))
        self.write(self._publication_markers(22)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {path: row['new_blob'] for path, row in {
                    **historical['successor']['source_advancements'],
                    **historical['successor']['new_coverage_paths']}.items()},
                'bridge': historical['bridge']}

    def _v22_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v22_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v22_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v22 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V21', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v22_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v22_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v22_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v22_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v22_checkpoint_check(state, mode))
        self.assertGreater(self._v22_checker_checkpoint(state), 0)

    def test_v22_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v22_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v22_checker_checkpoint(state)

    def test_v22_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v22_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v22_checker_checkpoint(state)

    def test_v22_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture(omit_inventory_path=self._publication_markers(22)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v22_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v22_checker_checkpoint(state)

    def test_v22_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v22 as successor
        path = 'trillionnium/crates/trnm-data-availability/src/cell/version/network/tests/process.rs'
        state = self._v22_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v22_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v22_checker_checkpoint(state)

    def test_v22_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self.write('unreviewed-v22.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v22.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v22_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v22_checker_checkpoint(state)

    def test_v22_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v22_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v22_checker_checkpoint(state)

    def test_v22_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v22_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v22_checker_checkpoint(state)

    def test_v22_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v22_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v22_checker_checkpoint(state)

    def test_v22_checkpoint_checks_are_read_only(self):
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v22_checkpoint_check(state, '--push'))
        self.assertGreater(self._v22_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v22_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v22 as successor
        state = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v22_checker_checkpoint(state)

    def test_v23_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(23)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v23 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V23 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v23_complete_markers_require_frozen_v22_markers(self):
        markers = self._publication_markers(23)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v23 previous v22 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V22 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v23_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 23):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(23):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(22)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v23 frozen previous v22 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V22 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v23_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v23 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v23_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V23_PREVIOUS, successor.PREVIOUS_V22)
        self.assertEqual(boundary.PQ_V23_PREVIOUS['commit'],
                         '0073ecd7a54b91f8135fdf4f25be1e5a9dcd134a')
        self.assertEqual(boundary.PQ_V23_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V23_ENTRY_COUNT, 738)
        self.assertEqual(boundary.PQ_V23_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V23_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V23_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V23_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V23_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V23_DELTA_PATHS - boundary.PQ_V23_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V23_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v23_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v22_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V23_DELTA_PATHS
        metadata_paths = frozenset(self._publication_markers(23)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V23 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V23 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('new_coverage_paths' if path in boundary.PQ_V23_ADDED_SOURCE_PATHS
                        else 'source_advancements')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(23)[0], json.dumps(successor))
        self.write(self._publication_markers(23)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v23_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v23_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v23_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v23 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V22', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v23_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v23_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v23_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v23_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v23_checkpoint_check(state, mode))
        self.assertGreater(self._v23_checker_checkpoint(state), 0)

    def test_v23_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v23_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v23_checker_checkpoint(state)

    def test_v23_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v23_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v23_checker_checkpoint(state)

    def test_v23_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture(omit_inventory_path=self._publication_markers(23)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v23_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v23_checker_checkpoint(state)

    def test_v23_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v23 as successor
        path = 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history/process.rs'
        state = self._v23_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v23_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v23_checker_checkpoint(state)

    def test_v23_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self.write('unreviewed-v23.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v23.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v23_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v23_checker_checkpoint(state)

    def test_v23_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v23_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v23_checker_checkpoint(state)

    def test_v23_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v23_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v23_checker_checkpoint(state)

    def test_v23_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v23_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v23_checker_checkpoint(state)

    def test_v23_checkpoint_checks_are_read_only(self):
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v23_checkpoint_check(state, '--push'))
        self.assertGreater(self._v23_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v23_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v23 as successor
        state = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v23_checker_checkpoint(state)

    def test_v24_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(24)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v24 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V24 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v24_complete_markers_require_frozen_v23_markers(self):
        markers = self._publication_markers(24)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v24 previous v23 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V23 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v24_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 24):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(24):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(23)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v24 frozen previous v23 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V23 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v24_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v24 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v24_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V24_PREVIOUS, successor.PREVIOUS_V23)
        self.assertEqual(boundary.PQ_V24_PREVIOUS['commit'],
                         '115d6d21ed4e047a4558652e279da16e9a588ed6')
        self.assertEqual(boundary.PQ_V24_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V24_ENTRY_COUNT, 751)
        self.assertEqual(boundary.PQ_V24_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V24_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V24_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V24_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V24_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V24_DELTA_PATHS - boundary.PQ_V24_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V24_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v24_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v23_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V24_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(24)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V24 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V24 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(24)[0], json.dumps(successor))
        self.write(self._publication_markers(24)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v24_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v24_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v24_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v24 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V23', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v24_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v24_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v24_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v24_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v24_checkpoint_check(state, mode))
        self.assertGreater(self._v24_checker_checkpoint(state), 0)

    def test_v24_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v24_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v24_checker_checkpoint(state)

    def test_v24_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v24_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v24_checker_checkpoint(state)

    def test_v24_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture(omit_inventory_path=self._publication_markers(24)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v24_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v24_checker_checkpoint(state)

    def test_v24_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v24 as successor
        path = 'trillionnium/crates/trnm-data-availability/src/cell/retention/tests/layout_cost.rs'
        state = self._v24_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v24_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v24_checker_checkpoint(state)

    def test_v24_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self.write('unreviewed-v24.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v24.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v24_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v24_checker_checkpoint(state)

    def test_v24_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v24_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v24_checker_checkpoint(state)

    def test_v24_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v24_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v24_checker_checkpoint(state)

    def test_v24_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v24_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v24_checker_checkpoint(state)

    def test_v24_checkpoint_checks_are_read_only(self):
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v24_checkpoint_check(state, '--push'))
        self.assertGreater(self._v24_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v24_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v24 as successor
        state = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v24_checker_checkpoint(state)

    def test_v25_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(25)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v25 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V25 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v25_complete_markers_require_frozen_v24_markers(self):
        markers = self._publication_markers(25)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v25 previous v24 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V24 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v25_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 25):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(25):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(24)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v25 frozen previous v24 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V24 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v25_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v25 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v25_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V25_PREVIOUS, successor.PREVIOUS_V24)
        self.assertEqual(boundary.PQ_V25_PREVIOUS['commit'],
                         '0b7b9d045542d104f83cbe05db9a0fbc49696448')
        self.assertEqual(boundary.PQ_V25_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V25_ENTRY_COUNT, 785)
        self.assertEqual(boundary.PQ_V25_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V25_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V25_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V25_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V25_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V25_DELTA_PATHS - boundary.PQ_V25_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V25_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v25_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v24_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V25_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(25)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V25 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V25 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(25)[0], json.dumps(successor))
        self.write(self._publication_markers(25)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v25_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v25_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v25_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v25 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V24', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v25_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v25_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v25_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v25_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v25_checkpoint_check(state, mode))
        self.assertGreater(self._v25_checker_checkpoint(state), 0)

    def test_v25_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v25_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v25_checker_checkpoint(state)

    def test_v25_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v25_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v25_checker_checkpoint(state)

    def test_v25_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture(omit_inventory_path=self._publication_markers(25)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v25_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v25_checker_checkpoint(state)

    def test_v25_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v25 as successor
        path = 'trillionnium/crates/trnm-data-availability/src/cell/residency/eviction_cost_tests.rs'
        state = self._v25_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v25_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v25_checker_checkpoint(state)

    def test_v25_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self.write('unreviewed-v25.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v25.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v25_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v25_checker_checkpoint(state)

    def test_v25_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v25_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v25_checker_checkpoint(state)

    def test_v25_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v25_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v25_checker_checkpoint(state)

    def test_v25_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v25_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v25_checker_checkpoint(state)

    def test_v25_checkpoint_checks_are_read_only(self):
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v25_checkpoint_check(state, '--push'))
        self.assertGreater(self._v25_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v25_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v25 as successor
        state = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v25_checker_checkpoint(state)

    def test_v26_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(26)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v26 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V26 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v26_complete_markers_require_frozen_v25_markers(self):
        markers = self._publication_markers(26)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v26 previous v25 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V25 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v26_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 26):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(26):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(25)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v26 frozen previous v25 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V25 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v26_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v26 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v26_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V26_PREVIOUS, successor.PREVIOUS_V25)
        self.assertEqual(boundary.PQ_V26_PREVIOUS['commit'],
                         'b2c9d0204d3f5cfd1f2a9e9d5d4f27adaba01180')
        self.assertEqual(boundary.PQ_V26_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V26_ENTRY_COUNT, 818)
        self.assertEqual(boundary.PQ_V26_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V26_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V26_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V26_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V26_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V26_DELTA_PATHS - boundary.PQ_V26_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V26_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v26_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v25_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V26_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(26)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V26 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V26 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(26)[0], json.dumps(successor))
        self.write(self._publication_markers(26)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v26_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v26_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v26_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v26 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V25', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v26_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v26_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v26_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v26_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v26_checkpoint_check(state, mode))
        self.assertGreater(self._v26_checker_checkpoint(state), 0)

    def test_v26_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v26_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v26_checker_checkpoint(state)

    def test_v26_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v26_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v26_checker_checkpoint(state)

    def test_v26_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture(omit_inventory_path=self._publication_markers(26)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v26_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v26_checker_checkpoint(state)

    def test_v26_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v26 as successor
        path = 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs'
        state = self._v26_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v26_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v26_checker_checkpoint(state)

    def test_v26_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self.write('unreviewed-v26.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v26.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v26_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v26_checker_checkpoint(state)

    def test_v26_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v26_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v26_checker_checkpoint(state)

    def test_v26_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v26_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v26_checker_checkpoint(state)

    def test_v26_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v26_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v26_checker_checkpoint(state)

    def test_v26_checkpoint_checks_are_read_only(self):
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v26_checkpoint_check(state, '--push'))
        self.assertGreater(self._v26_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v26_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v26 as successor
        state = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v26_checker_checkpoint(state)


    def test_v27_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(27)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v27 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V27 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v27_complete_markers_require_frozen_v26_markers(self):
        markers = self._publication_markers(27)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v27 previous v26 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V26 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v27_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 27):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(27):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(26)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v27 frozen previous v26 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V26 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v27_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v27 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v27_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V27_PREVIOUS, successor.PREVIOUS_V26)
        self.assertEqual(boundary.PQ_V27_PREVIOUS['commit'],
                         '8ec1f0edb1258f0a66386e58aba0ddc1a3df585c')
        self.assertEqual(boundary.PQ_V27_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V27_ENTRY_COUNT, 832)
        self.assertEqual(boundary.PQ_V27_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V27_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V27_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V27_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V27_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V27_DELTA_PATHS - boundary.PQ_V27_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V27_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v27_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v26_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V27_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(27)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V27 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V27 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(27)[0], json.dumps(successor))
        self.write(self._publication_markers(27)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v27_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v27_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v27_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v27 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V26', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v27_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v27_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v27_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v27_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v27_checkpoint_check(state, mode))
        self.assertGreater(self._v27_checker_checkpoint(state), 0)

    def test_v27_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v27_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v27_checker_checkpoint(state)

    def test_v27_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v27_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v27_checker_checkpoint(state)

    def test_v27_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture(omit_inventory_path=self._publication_markers(27)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v27_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v27_checker_checkpoint(state)

    def test_v27_missing_new_native_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v27 as successor
        path = 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs'
        state = self._v27_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v27_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v27_checker_checkpoint(state)

    def test_v27_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self.write('unreviewed-v27.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v27.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v27_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v27_checker_checkpoint(state)

    def test_v27_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v27_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v27_checker_checkpoint(state)

    def test_v27_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v27_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v27_checker_checkpoint(state)

    def test_v27_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v27_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v27_checker_checkpoint(state)

    def test_v27_checkpoint_checks_are_read_only(self):
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v27_checkpoint_check(state, '--push'))
        self.assertGreater(self._v27_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v27_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v27 as successor
        state = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v27_checker_checkpoint(state)


    def test_v28_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(28)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v28 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V28 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v28_complete_markers_require_frozen_v27_markers(self):
        markers = self._publication_markers(28)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v28 previous v27 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V27 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v28_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 28):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(28):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(27)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v28 frozen previous v27 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V27 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v28_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v28 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v28_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V28_PREVIOUS, successor.PREVIOUS_V27)
        self.assertEqual(boundary.PQ_V28_PREVIOUS['commit'],
                         '789696240ca79e80c703f76a939fa8a83385c29a')
        self.assertEqual(boundary.PQ_V28_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V28_ENTRY_COUNT, 835)
        self.assertEqual(boundary.PQ_V28_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V28_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V28_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V28_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V28_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V28_DELTA_PATHS - boundary.PQ_V28_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V28_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v28_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v27_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V28_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(28)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V28 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V28 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(28)[0], json.dumps(successor))
        self.write(self._publication_markers(28)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v28_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v28_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v28_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v28 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V27', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v28_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v28_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v28_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v28_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v28_checkpoint_check(state, mode))
        self.assertGreater(self._v28_checker_checkpoint(state), 0)

    def test_v28_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v28_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v28_checker_checkpoint(state)

    def test_v28_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v28_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v28_checker_checkpoint(state)

    def test_v28_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture(omit_inventory_path=self._publication_markers(28)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v28_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v28_checker_checkpoint(state)

    def test_v28_missing_new_fork_source_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v28 as successor
        path = 'trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs'
        state = self._v28_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v28_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v28_checker_checkpoint(state)

    def test_v28_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self.write('unreviewed-v28.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v28.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v28_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v28_checker_checkpoint(state)

    def test_v28_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v28_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v28_checker_checkpoint(state)

    def test_v28_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v28_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v28_checker_checkpoint(state)

    def test_v28_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v28_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v28_checker_checkpoint(state)

    def test_v28_checkpoint_checks_are_read_only(self):
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v28_checkpoint_check(state, '--push'))
        self.assertGreater(self._v28_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v28_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v28 as successor
        state = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v28_checker_checkpoint(state)


    def test_v29_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(29)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v29 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V29 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v29_complete_markers_require_frozen_v28_markers(self):
        markers = self._publication_markers(29)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v29 previous v28 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V28 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v29_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 29):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(29):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(28)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v29 frozen previous v28 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V28 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v29_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v29 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v29_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V29_PREVIOUS, successor.PREVIOUS_V28)
        self.assertEqual(boundary.PQ_V29_PREVIOUS['commit'],
                         'ee99419a7c773f9d1ca1d940faf5bd7b0031915a')
        self.assertEqual(boundary.PQ_V29_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V29_ENTRY_COUNT, 842)
        self.assertEqual(boundary.PQ_V29_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V29_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V29_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V29_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V29_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V29_DELTA_PATHS - boundary.PQ_V29_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V29_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])

    def _v29_checkpoint_fixture(self, *, omit_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v28_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V29_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(29)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V29 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V29 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(29)[0], json.dumps(successor))
        self.write(self._publication_markers(29)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v29_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v29_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v29_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v29 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V28', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v29_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v29_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v29_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v29_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v29_checkpoint_check(state, mode))
        self.assertGreater(self._v29_checker_checkpoint(state), 0)

    def test_v29_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v29_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v29_checker_checkpoint(state)

    def test_v29_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v29_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v29_checker_checkpoint(state)

    def test_v29_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture(omit_inventory_path=self._publication_markers(29)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v29_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v29_checker_checkpoint(state)

    def test_v29_missing_new_input_contract_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v29 as successor
        path = 'config/pon/w1-qrom-implementation-current-v2-source-continuation-20261231.json'
        state = self._v29_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v29_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v29_checker_checkpoint(state)

    def test_v29_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self.write('unreviewed-v29.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v29.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v29_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v29_checker_checkpoint(state)

    def test_v29_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v29_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v29_checker_checkpoint(state)

    def test_v29_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v29_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v29_checker_checkpoint(state)

    def test_v29_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v29_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v29_checker_checkpoint(state)

    def test_v29_checkpoint_checks_are_read_only(self):
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v29_checkpoint_check(state, '--push'))
        self.assertGreater(self._v29_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v29_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v29 as successor
        state = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v29_checker_checkpoint(state)


    def test_v30_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(30)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v30 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V30 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v30_complete_markers_require_frozen_v29_markers(self):
        markers = self._publication_markers(30)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v30 previous v29 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V29 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v30_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 30):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(30):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(29)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v30 frozen previous v29 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V29 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v30_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v30 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v30_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V30_PREVIOUS, successor.PREVIOUS_V29)
        self.assertEqual(boundary.PQ_V30_PREVIOUS['commit'],
                         'f47dd87a23cb8ab9793c5afcb94f21e2d468a70f')
        self.assertEqual(boundary.PQ_V30_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V30_ENTRY_COUNT, 846)
        self.assertEqual(boundary.PQ_V30_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V30_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V30_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V30_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V30_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V30_DELTA_PATHS - boundary.PQ_V30_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V30_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])


    def _v30_real_dispatch_fixture(self, mode, *, wrong_previous=False):
        """Exercise the real dispatcher with deliberately incomplete coverage.

        All old envelopes are exact. The 842-row fixture must reach and fail
        the next 846-row gate; it can never qualify a source publication.
        The temporary Git object alternate is read-only with respect to ROOT.
        """
        import check_pq_current_source_successor_v30 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v30_real_dispatch', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        env = {**self.env, 'GIT_NO_LAZY_FETCH': '1'}

        def execute(where, *args, data=None):
            return subprocess.run(
                ['git', '--no-replace-objects', '-c', 'protocol.allow=never', *args],
                cwd=where, env=env, input=data, capture_output=True,
                check=True, timeout=15).stdout

        current = execute(ROOT, 'rev-parse', 'HEAD').decode().strip()
        if execute(ROOT, 'ls-tree', current, '--', successor.MANIFEST):
            committed = json.loads(execute(ROOT, 'show', current + ':' + successor.MANIFEST))
            current = committed['reviewed_source_commit']
        source_tree = execute(ROOT, 'rev-parse', current + '^{tree}').decode().strip()
        common = Path(execute(ROOT, 'rev-parse', '--git-common-dir').decode().strip())
        common = common if common.is_absolute() else ROOT / common
        objects = (common / 'objects').resolve()
        temporary = tempfile.TemporaryDirectory(prefix='v30-real-dispatch-', dir=self.root)
        self.addCleanup(temporary.cleanup)
        fixture = Path(temporary.name)
        execute(fixture, 'init', '-b', 'fix/chain-v30-dispatch-fixture')
        (fixture / '.git/objects/info/alternates').write_text(str(objects) + '\n')
        execute(fixture, 'config', 'user.name', 'Boundary dispatcher fixture')
        execute(fixture, 'config', 'user.email', 'boundary-dispatch@example.invalid')
        execute(fixture, 'config', 'commit.gpgsign', 'false')
        execute(fixture, 'config', 'core.hooksPath', os.devnull)
        execute(fixture, 'update-ref', 'HEAD', current)
        execute(fixture, 'read-tree', current)
        parent = successor.PREVIOUS_V29['commit']
        manifest = json.loads(execute(ROOT, 'show', parent + ':' + successor.v29.MANIFEST))
        review = json.loads(execute(ROOT, 'show', parent + ':' + successor.v29.REVIEW_LEDGER))
        manifest['schema'] = successor.SCHEMA
        manifest['previous_v29'] = dict(successor.PREVIOUS_V29)
        if wrong_previous:
            manifest['previous_v29']['commit'] = '0' * 40
        review['schema'] = successor.REVIEW_SCHEMA
        for record in (manifest, review):
            record['reviewed_source_commit'] = current
            record['reviewed_source_tree'] = source_tree
        review_raw = successor.canonical(review)
        manifest['review_ledger_sha256'] = hashlib.sha256(review_raw).hexdigest()
        self.assertEqual(len(manifest['source_advancements'])
                         + len(manifest['new_coverage_paths']), 842)
        for path, raw in ((successor.MANIFEST, successor.canonical(manifest)),
                          (successor.REVIEW_LEDGER, review_raw)):
            oid = execute(fixture, 'hash-object', '-w', '--stdin', data=raw).decode().strip()
            execute(fixture, 'update-index', '--add', '--cacheinfo', '100644', oid, path)
        head = current
        if mode == '--push':
            # Unchanged parent entries can remain promisor-only in sparse checkouts.
            tree = execute(fixture, 'write-tree', '--missing-ok').decode().strip()
            head = execute(fixture, 'commit-tree', tree, '-p', current,
                           data=b'Non-publishable dispatcher fixture\n').decode().strip()
            execute(fixture, 'update-ref', 'HEAD', head, current)
        boundary.ROOT = fixture
        return boundary, head

    def test_v30_real_dispatch_checks_complete_frozen_envelopes(self):
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                boundary, head = self._v30_real_dispatch_fixture(mode)
                with self.assertRaisesRegex(ValueError, 'v30 exact current entry count differs'):
                    boundary.require_pq_source_pins(mode, head)

    def test_v30_real_dispatch_refuses_wrong_latest_previous_descriptor(self):
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                boundary, head = self._v30_real_dispatch_fixture(mode, wrong_previous=True)
                with self.assertRaisesRegex(ValueError, 'v30 previous frozen envelope identity differs'):
                    boundary.require_pq_source_pins(mode, head)

    def _v30_checkpoint_fixture(self, *, omit_inventory_path=None, substitute_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v29_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V30_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(30)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V30 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        if substitute_inventory_path is not None:
            self.assertIsNotNone(omit_inventory_path)
            self.assertNotIn(substitute_inventory_path, names)
            inventory_paths.add(substitute_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V30 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(30)[0], json.dumps(successor))
        self.write(self._publication_markers(30)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v30_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v30_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v30_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v30 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V29', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v30_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v30_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v30_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v30_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v30_checkpoint_check(state, mode))
        self.assertGreater(self._v30_checker_checkpoint(state), 0)

    def test_v30_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v30_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v30_checker_checkpoint(state)

    def test_v30_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v30_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v30_checker_checkpoint(state)

    def test_v30_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v30 as successor
        # V30 adds only this config entry. Pure omission restores the parent
        # inventory bytes and is rejected even earlier by the exact source path set.
        state = self._v30_checkpoint_fixture(omit_inventory_path=self._publication_markers(30)[0])
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint path set differs'):
            self._v30_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source checkpoint path set differs'):
            self._v30_checker_checkpoint(state)

    def test_v30_same_count_inventory_substitution_cannot_hide_future_manifest(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture(
            omit_inventory_path=self._publication_markers(30)[0],
            substitute_inventory_path='config/pon/unreviewed-v30-inventory-substitute.json')
        # A same-count wrong entry preserves a real inventory source delta, so
        # the content guard must reject it independently of the source path set.
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v30_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v30_checker_checkpoint(state)

    def test_v30_missing_retained_prior_configuration_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v30 as successor
        path = 'config/pon/pq-current-source-successor-v29.json'
        state = self._v30_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v30_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v30_checker_checkpoint(state)

    def test_v30_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self.write('unreviewed-v30.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v30.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v30_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v30_checker_checkpoint(state)

    def test_v30_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v30_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v30_checker_checkpoint(state)

    def test_v30_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v30_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v30_checker_checkpoint(state)

    def test_v30_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v30_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v30_checker_checkpoint(state)

    def test_v30_checkpoint_checks_are_read_only(self):
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v30_checkpoint_check(state, '--push'))
        self.assertGreater(self._v30_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v30_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v30 as successor
        state = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v30_checker_checkpoint(state)



    def test_v31_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(31)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v31 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V31 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v31_complete_markers_require_frozen_v30_markers(self):
        markers = self._publication_markers(31)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v31 previous v30 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V30 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v31_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 31):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(31):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(30)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v31 frozen previous v30 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V30 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v31_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v31 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v31_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V31_PREVIOUS, successor.PREVIOUS_V30)
        self.assertEqual(boundary.PQ_V31_PREVIOUS['commit'],
                         '720d318ed183b0fd8cc5da7d19731a9f8021a954')
        self.assertEqual(boundary.PQ_V31_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V31_ENTRY_COUNT, 874)
        self.assertEqual(boundary.PQ_V31_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V31_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V31_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V31_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V31_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V31_DELTA_PATHS - boundary.PQ_V31_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V31_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])


    def _v31_real_dispatch_fixture(self, mode, *, wrong_previous=False):
        """Exercise the real dispatcher with deliberately incomplete coverage.

        All old envelopes are exact. The 846-row fixture must reach and fail
        the next 874-row gate; it can never qualify a source publication.
        The temporary Git object alternate is read-only with respect to ROOT.
        """
        import check_pq_current_source_successor_v31 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v31_real_dispatch', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        env = {**self.env, 'GIT_NO_LAZY_FETCH': '1'}

        def execute(where, *args, data=None):
            return subprocess.run(
                ['git', '--no-replace-objects', '-c', 'protocol.allow=never', *args],
                cwd=where, env=env, input=data, capture_output=True,
                check=True, timeout=15).stdout

        current = execute(ROOT, 'rev-parse', 'HEAD').decode().strip()
        if execute(ROOT, 'ls-tree', current, '--', successor.MANIFEST):
            committed = json.loads(execute(ROOT, 'show', current + ':' + successor.MANIFEST))
            current = committed['reviewed_source_commit']
        source_tree = execute(ROOT, 'rev-parse', current + '^{tree}').decode().strip()
        common = Path(execute(ROOT, 'rev-parse', '--git-common-dir').decode().strip())
        common = common if common.is_absolute() else ROOT / common
        objects = (common / 'objects').resolve()
        temporary = tempfile.TemporaryDirectory(prefix='v31-real-dispatch-', dir=self.root)
        self.addCleanup(temporary.cleanup)
        fixture = Path(temporary.name)
        execute(fixture, 'init', '-b', 'fix/chain-v31-dispatch-fixture')
        (fixture / '.git/objects/info/alternates').write_text(str(objects) + '\n')
        execute(fixture, 'config', 'user.name', 'Boundary dispatcher fixture')
        execute(fixture, 'config', 'user.email', 'boundary-dispatch@example.invalid')
        execute(fixture, 'config', 'commit.gpgsign', 'false')
        execute(fixture, 'config', 'core.hooksPath', os.devnull)
        execute(fixture, 'update-ref', 'HEAD', current)
        execute(fixture, 'read-tree', current)
        parent = successor.PREVIOUS_V30['commit']
        manifest = json.loads(execute(ROOT, 'show', parent + ':' + successor.v30.MANIFEST))
        review = json.loads(execute(ROOT, 'show', parent + ':' + successor.v30.REVIEW_LEDGER))
        manifest['schema'] = successor.SCHEMA
        manifest['previous_v30'] = dict(successor.PREVIOUS_V30)
        if wrong_previous:
            manifest['previous_v30']['commit'] = '0' * 40
        review['schema'] = successor.REVIEW_SCHEMA
        for record in (manifest, review):
            record['reviewed_source_commit'] = current
            record['reviewed_source_tree'] = source_tree
        review_raw = successor.canonical(review)
        manifest['review_ledger_sha256'] = hashlib.sha256(review_raw).hexdigest()
        self.assertEqual(len(manifest['source_advancements'])
                         + len(manifest['new_coverage_paths']), 846)
        for path, raw in ((successor.MANIFEST, successor.canonical(manifest)),
                          (successor.REVIEW_LEDGER, review_raw)):
            oid = execute(fixture, 'hash-object', '-w', '--stdin', data=raw).decode().strip()
            execute(fixture, 'update-index', '--add', '--cacheinfo', '100644', oid, path)
        # Before source commit C exists, HEAD still lacks the new checker/test.
        # Stage their actual reviewed working bytes only in this negative fixture.
        # The deliberately incomplete 846-row envelope remains non-publishable.
        for path in (boundary.PQ_V31_CHECK, boundary.PQ_V31_TEST):
            self.assertFalse((ROOT / path).is_symlink())
            raw = (ROOT / path).read_bytes()
            oid = execute(fixture, 'hash-object', '-w', '--stdin', data=raw).decode().strip()
            execute(fixture, 'update-index', '--add', '--cacheinfo', '100644', oid, path)
        marker_paths = execute(fixture, 'ls-files', '--error-unmatch', '--',
                               *boundary.PQ_V31_PATHS).decode().splitlines()
        self.assertEqual(set(marker_paths), set(boundary.PQ_V31_PATHS))
        head = current
        if mode == '--push':
            # Unchanged parent entries can remain promisor-only in sparse checkouts.
            tree = execute(fixture, 'write-tree', '--missing-ok').decode().strip()
            head = execute(fixture, 'commit-tree', tree, '-p', current,
                           data=b'Non-publishable dispatcher fixture\n').decode().strip()
            execute(fixture, 'update-ref', 'HEAD', head, current)
        boundary.ROOT = fixture
        return boundary, head

    def test_v31_real_dispatch_checks_complete_frozen_envelopes(self):
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                boundary, head = self._v31_real_dispatch_fixture(mode)
                with self.assertRaisesRegex(ValueError, 'v31 exact current entry count differs'):
                    boundary.require_pq_source_pins(mode, head)

    def test_v31_real_dispatch_refuses_wrong_latest_previous_descriptor(self):
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                boundary, head = self._v31_real_dispatch_fixture(mode, wrong_previous=True)
                with self.assertRaisesRegex(ValueError, 'v31 previous frozen envelope identity differs'):
                    boundary.require_pq_source_pins(mode, head)

    def _v31_checkpoint_fixture(self, *, omit_inventory_path=None, substitute_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v30_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V31_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(31)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V31 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        if substitute_inventory_path is not None:
            self.assertIsNotNone(omit_inventory_path)
            self.assertNotIn(substitute_inventory_path, names)
            inventory_paths.add(substitute_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V31 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(31)[0], json.dumps(successor))
        self.write(self._publication_markers(31)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v31_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v31_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v31_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v31 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V30', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v31_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v31_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v31_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v31_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v31_checkpoint_check(state, mode))
        self.assertGreater(self._v31_checker_checkpoint(state), 0)

    def test_v31_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v31_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v31_checker_checkpoint(state)

    def test_v31_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v31_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v31_checker_checkpoint(state)

    def test_v31_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v31 as successor
        # This successor also adds two native files. Removing its future manifest
        # leaves a source delta, so both owners must reject the exact inventory.
        state = self._v31_checkpoint_fixture(omit_inventory_path=self._publication_markers(31)[0])
        with self.assertRaisesRegex(ValueError,
                                    '^native source inventory path roster differs from publication$'):
            self._v31_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError,
                                    '^native source inventory path roster differs from exact committed tree$'):
            self._v31_checker_checkpoint(state)

    def test_v31_same_count_inventory_substitution_cannot_hide_future_manifest(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture(
            omit_inventory_path=self._publication_markers(31)[0],
            substitute_inventory_path='config/pon/unreviewed-v31-inventory-substitute.json')
        # A same-count wrong entry preserves a real inventory source delta, so
        # the content guard must reject it independently of the source path set.
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v31_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v31_checker_checkpoint(state)

    def test_v31_missing_retained_prior_configuration_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v31 as successor
        path = 'config/pon/pq-current-source-successor-v30.json'
        state = self._v31_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v31_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v31_checker_checkpoint(state)

    def test_v31_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self.write('unreviewed-v31.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v31.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v31_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v31_checker_checkpoint(state)

    def test_v31_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v31_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v31_checker_checkpoint(state)

    def test_v31_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v31_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v31_checker_checkpoint(state)

    def test_v31_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v31_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v31_checker_checkpoint(state)

    def test_v31_checkpoint_checks_are_read_only(self):
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v31_checkpoint_check(state, '--push'))
        self.assertGreater(self._v31_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v31_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v31 as successor
        state = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v31_checker_checkpoint(state)



    def test_v32_all_nonempty_partial_marker_subsets_refuse_staged_and_push(self):
        original_head = self.head
        markers = self._publication_markers(32)
        for mask in range(1, 15):
            selected = [p for i, p in enumerate(markers) if mask & (1 << i)]
            with self.subTest(mask=mask):
                for path in selected:
                    self.write(path, '{}\n')
                self.git('add', *selected)
                reason = 'incomplete explicit v32 publication paths'
                self.rejected(self.preflight('--staged'), reason)
                self.passed(self.preflight('--push', updates=self.update()))
                self.git('commit', '-m', 'Partial V32 marker fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v32_complete_markers_require_frozen_v31_markers(self):
        markers = self._publication_markers(32)
        for path in markers:
            self.write(path, '{}\n')
        self.git('add', *markers)
        reason = 'v32 previous v31 publication paths absent'
        self.rejected(self.preflight('--staged'), reason)
        self.git('commit', '-m', 'Missing V31 predecessor marker fixture')
        self.head = self.git('rev-parse', 'HEAD')
        self.rejected(self.preflight('--push', updates=self.update()), reason)

    def test_v32_frozen_previous_raw_metadata_cannot_change_whitespace(self):
        original_head = self.head
        for altered_slot in (0, 1):
            with self.subTest(altered_slot=altered_slot):
                for prior in range(2, 32):
                    markers = self._publication_markers(prior)
                    for path in markers[:2]:
                        target = self.root / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes((ROOT / path).read_bytes())
                    if prior >= 3:
                        for path in markers[2:]:
                            self.write(path, '# Frozen-version marker fixture\n')
                for path in self._publication_markers(32):
                    self.write(path, '{}\n')
                altered = self.root / self._publication_markers(31)[altered_slot]
                altered.write_bytes(altered.read_bytes() + b'\n')
                self.git('add', '.')
                reason = 'v32 frozen previous v31 manifest/review differs'
                self.rejected(self.preflight('--staged'), reason)
                self.git('commit', '-m', 'Frozen V31 raw metadata mutation fixture')
                self.head = self.git('rev-parse', 'HEAD')
                self.rejected(self.preflight('--push', updates=self.update()), reason)
                self.git('reset', '--hard', original_head)
                self.head = original_head

    def test_v32_contract_matches_exact_source_successor(self):
        import check_pq_current_source_successor_v32 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v32_constants', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        self.assertEqual(boundary.PQ_V32_PREVIOUS, successor.PREVIOUS_V31)
        self.assertEqual(boundary.PQ_V32_PREVIOUS['commit'],
                         '403c99e82d97fe160eaedcfb5a496bac3ca16605')
        self.assertEqual(boundary.PQ_V32_ENTRY_COUNT, successor.MAX_ADVANCEMENTS)
        self.assertEqual(boundary.PQ_V32_ENTRY_COUNT, 898)
        self.assertEqual(boundary.PQ_V32_DELTA_PATHS, successor.CURRENT_DELTA_PATHS)
        self.assertEqual(boundary.PQ_V32_ADDED_SOURCE_PATHS, successor.ADDED_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V32_CYCLIC_SOURCE_PATHS, successor.CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V32_EXACT_SOURCE_BLOBS, successor.EXACT_DONOR_CURRENT_BLOBS)
        self.assertEqual(set(boundary.PQ_V32_EXACT_SOURCE_BLOBS),
                         boundary.PQ_V32_DELTA_PATHS - boundary.PQ_V32_CYCLIC_SOURCE_PATHS)
        self.assertEqual(boundary.PQ_V20_SOURCE_BASE_BRIDGE, successor.SOURCE_BASE_BRIDGE)
        self.assertNotEqual(boundary.PQ_V32_PREVIOUS['commit'],
                            boundary.PQ_V20_SOURCE_BASE_BRIDGE['commit'])


    def _v32_real_dispatch_fixture(self, mode, *, wrong_previous=False):
        """Exercise the real dispatcher with deliberately incomplete coverage.

        All old envelopes are exact. The 874-row fixture must reach and fail
        the next 898-row gate; it can never qualify a source publication.
        The temporary Git object alternate is read-only with respect to ROOT.
        """
        import check_pq_current_source_successor_v32 as successor
        spec = importlib.util.spec_from_file_location(
            'boundary_v32_real_dispatch', ROOT / 'scripts/ci/project_boundary.py')
        boundary = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(boundary)
        env = {**self.env, 'GIT_NO_LAZY_FETCH': '1'}

        def execute(where, *args, data=None):
            return subprocess.run(
                ['git', '--no-replace-objects', '-c', 'protocol.allow=never', *args],
                cwd=where, env=env, input=data, capture_output=True,
                check=True, timeout=15).stdout

        current = execute(ROOT, 'rev-parse', 'HEAD').decode().strip()
        if execute(ROOT, 'ls-tree', current, '--', successor.MANIFEST):
            committed = json.loads(execute(ROOT, 'show', current + ':' + successor.MANIFEST))
            current = committed['reviewed_source_commit']
        source_tree = execute(ROOT, 'rev-parse', current + '^{tree}').decode().strip()
        common = Path(execute(ROOT, 'rev-parse', '--git-common-dir').decode().strip())
        common = common if common.is_absolute() else ROOT / common
        objects = (common / 'objects').resolve()
        temporary = tempfile.TemporaryDirectory(prefix='v32-real-dispatch-', dir=self.root)
        self.addCleanup(temporary.cleanup)
        fixture = Path(temporary.name)
        execute(fixture, 'init', '-b', 'fix/chain-v32-dispatch-fixture')
        (fixture / '.git/objects/info/alternates').write_text(str(objects) + '\n')
        execute(fixture, 'config', 'user.name', 'Boundary dispatcher fixture')
        execute(fixture, 'config', 'user.email', 'boundary-dispatch@example.invalid')
        execute(fixture, 'config', 'commit.gpgsign', 'false')
        execute(fixture, 'config', 'core.hooksPath', os.devnull)
        execute(fixture, 'update-ref', 'HEAD', current)
        execute(fixture, 'read-tree', current)
        parent = successor.PREVIOUS_V31['commit']
        manifest = json.loads(execute(ROOT, 'show', parent + ':' + successor.v31.MANIFEST))
        review = json.loads(execute(ROOT, 'show', parent + ':' + successor.v31.REVIEW_LEDGER))
        manifest['schema'] = successor.SCHEMA
        manifest['previous_v31'] = dict(successor.PREVIOUS_V31)
        if wrong_previous:
            manifest['previous_v31']['commit'] = '0' * 40
        review['schema'] = successor.REVIEW_SCHEMA
        for record in (manifest, review):
            record['reviewed_source_commit'] = current
            record['reviewed_source_tree'] = source_tree
        review_raw = successor.canonical(review)
        manifest['review_ledger_sha256'] = hashlib.sha256(review_raw).hexdigest()
        self.assertEqual(len(manifest['source_advancements'])
                         + len(manifest['new_coverage_paths']), 874)
        for path, raw in ((successor.MANIFEST, successor.canonical(manifest)),
                          (successor.REVIEW_LEDGER, review_raw)):
            oid = execute(fixture, 'hash-object', '-w', '--stdin', data=raw).decode().strip()
            execute(fixture, 'update-index', '--add', '--cacheinfo', '100644', oid, path)
        # Before source commit C exists, HEAD still lacks the new checker/test.
        # Stage their actual reviewed working bytes only in this negative fixture.
        # The deliberately incomplete 874-row envelope remains non-publishable.
        for path in (boundary.PQ_V32_CHECK, boundary.PQ_V32_TEST):
            self.assertFalse((ROOT / path).is_symlink())
            raw = (ROOT / path).read_bytes()
            oid = execute(fixture, 'hash-object', '-w', '--stdin', data=raw).decode().strip()
            execute(fixture, 'update-index', '--add', '--cacheinfo', '100644', oid, path)
        marker_paths = execute(fixture, 'ls-files', '--error-unmatch', '--',
                               *boundary.PQ_V32_PATHS).decode().splitlines()
        self.assertEqual(set(marker_paths), set(boundary.PQ_V32_PATHS))
        head = current
        if mode == '--push':
            # Unchanged parent entries can remain promisor-only in sparse checkouts.
            tree = execute(fixture, 'write-tree', '--missing-ok').decode().strip()
            head = execute(fixture, 'commit-tree', tree, '-p', current,
                           data=b'Non-publishable dispatcher fixture\n').decode().strip()
            execute(fixture, 'update-ref', 'HEAD', head, current)
        boundary.ROOT = fixture
        return boundary, head

    def test_v32_real_dispatch_checks_complete_frozen_envelopes(self):
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                boundary, head = self._v32_real_dispatch_fixture(mode)
                with self.assertRaisesRegex(ValueError, 'v32 exact current entry count differs'):
                    boundary.require_pq_source_pins(mode, head)

    def test_v32_real_dispatch_refuses_wrong_latest_previous_descriptor(self):
        for mode in ('--staged', '--push'):
            with self.subTest(mode=mode):
                boundary, head = self._v32_real_dispatch_fixture(mode, wrong_previous=True)
                with self.assertRaisesRegex(ValueError, 'v32 previous frozen envelope identity differs'):
                    boundary.require_pq_source_pins(mode, head)

    def _v32_checkpoint_fixture(self, *, omit_inventory_path=None, substitute_inventory_path=None):
        """Real local objects for two distinct ancestry checks, not publication evidence."""
        historical = self._v31_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        boundary = historical['boundary']
        previous = {'commit': self.head, 'tree': self.git('rev-parse', 'HEAD^{tree}')}
        source_paths = boundary.PQ_V32_DELTA_PATHS
        # First-reviewed original pins remain advancements, not new-only coverage.
        original_pins = json.loads((ROOT / boundary.PQ_CORPUS).read_text())['pinned_blobs']
        metadata_paths = frozenset(self._publication_markers(32)[:2])
        inventory = historical['inventory']
        for path in source_paths - {inventory}:
            self.write(path, 'reviewed V32 source fixture: ' + path + '\n')
        names = set(self.git('ls-files').splitlines()) | source_paths | metadata_paths
        inventory_paths = {p for p in names if p.startswith(('trillionnium/crates/', 'config/'))
                           and (Path(p).suffix in {'.rs', '.json', '.der'}
                                or Path(p).name == 'Cargo.toml')}
        inventory_paths.update(('trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', inventory))
        if omit_inventory_path is not None:
            self.assertIn(omit_inventory_path, inventory_paths)
            inventory_paths.remove(omit_inventory_path)
        if substitute_inventory_path is not None:
            self.assertIsNotNone(omit_inventory_path)
            self.assertNotIn(substitute_inventory_path, names)
            inventory_paths.add(substitute_inventory_path)
        self.write(inventory, self._checkpoint_inventory_text(inventory_paths))
        self.git('add', *sorted(source_paths))
        self.git('commit', '-m', 'Non-publishable V32 source checkpoint fixture')
        checkpoint = self.git('rev-parse', 'HEAD')
        successor = {'reviewed_source_commit': checkpoint,
                     'reviewed_source_tree': self.git('rev-parse', 'HEAD^{tree}'),
                     'source_advancements': {}, 'new_coverage_paths': {},
                     'source_base_bridge': historical['bridge']}
        ledger = {'rows': {}}
        for path in sorted(source_paths):
            category = ('source_advancements' if path in original_pins
                        else 'new_coverage_paths')
            successor[category][path] = {'new_blob': self.git('rev-parse', checkpoint + ':' + path)}
            raw = self._checkpoint_git_bytes(
                'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff',
                '--no-textconv', '--no-renames', previous['commit'], checkpoint, '--', path)
            ledger['rows'][path] = {'origin_commit': checkpoint,
                                    'source_diff_sha256': hashlib.sha256(raw).hexdigest()}
        self.write(self._publication_markers(32)[0], json.dumps(successor))
        self.write(self._publication_markers(32)[1], json.dumps(ledger))
        self.git('add', *sorted(metadata_paths))
        self.head = checkpoint
        return {'boundary': boundary, 'previous': previous, 'successor': successor,
                'ledger': ledger, 'source_paths': source_paths, 'metadata_paths': metadata_paths,
                'checkpoint': checkpoint, 'inventory': inventory,
                'historical_previous': historical['historical_previous'],
                'inherited_pins': {**historical.get('inherited_pins', {}), **{
                    path: row['new_blob'] for path, row in {
                        **historical['successor']['source_advancements'],
                        **historical['successor']['new_coverage_paths']}.items()}},
                'bridge': historical['bridge']}

    def _v32_checkpoint_check(self, state, mode):
        boundary = state['boundary']
        observed = boundary.require_v32_source_base(
            state['previous'], state['historical_previous'], state['bridge'],
            self._checkpoint_git_bytes, boundary.require)
        self.assertEqual(observed, state['previous'])
        return self._checkpoint_check({**state, 'bridge': None}, mode)

    def _v32_checker_checkpoint(self, state):
        import check_pq_current_source_successor_v32 as successor
        # Only the independently supplied fixture identities are substituted.
        # Readers, history, source-parent checks and inventory rendering are real.
        with mock.patch.object(successor, 'PREVIOUS_V31', state['previous']), \
                mock.patch.object(successor, 'HISTORICAL_BRIDGE_PREVIOUS', state['historical_previous']), \
                mock.patch.object(successor, 'SOURCE_BASE_BRIDGE', state['bridge']):
            effective = {'pinned_blobs': dict(state['inherited_pins'])}
            effective['pinned_blobs'].update({
                path: row['new_blob'] for path, row in {
                    **state['successor']['source_advancements'],
                    **state['successor']['new_coverage_paths']}.items()})
            return successor.verify_source_checkpoint(
                self.root.resolve(), self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'HEAD^{tree}'),
                state['successor'], state['ledger'], effective)

    def test_v32_exact_current_parent_and_metadata_child_preserve_historical_bridge(self):
        state = self._v32_checkpoint_fixture()
        self.assertNotEqual(state['previous']['commit'], state['bridge']['commit'])
        self.assertIsNone(self._v32_checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._v32_checkpoint_check(state, '--push')
        self._checkpoint_commit_metadata()
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._v32_checkpoint_check(state, mode))
        self.assertGreater(self._v32_checker_checkpoint(state), 0)

    def test_v32_historical_bridge_cannot_replace_current_source_parent(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', state['bridge']['commit'], '-m', 'Wrong historical parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._v32_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'reviewed source checkpoint is not direct source-base child'):
            self._v32_checker_checkpoint(state)

    def test_v32_source_diff_is_relative_to_current_parent_not_historical_bridge(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/ci/project_boundary.py'
        raw = self._checkpoint_git_bytes(
            'diff', '--binary', '--full-index', '--no-color', '--no-ext-diff', '--no-textconv',
            '--no-renames', state['bridge']['commit'], state['checkpoint'], '--', path)
        wrong = hashlib.sha256(raw).hexdigest()
        self.assertNotEqual(wrong, state['ledger']['rows'][path]['source_diff_sha256'])
        state['ledger']['rows'][path]['source_diff_sha256'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._v32_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'reviewed source delta bytes differ'):
            self._v32_checker_checkpoint(state)

    def test_v32_missing_future_manifest_from_native_inventory_is_rejected(self):
        import check_pq_current_source_successor_v32 as successor
        # This successor adds only its future manifest to the native inventory.
        # Omitting it removes the entire required inventory source delta.
        state = self._v32_checkpoint_fixture(omit_inventory_path=self._publication_markers(32)[0])
        with self.assertRaisesRegex(ValueError,
                                    '^reviewed source checkpoint path set differs$'):
            self._v32_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError,
                                    '^reviewed source checkpoint path set differs$'):
            self._v32_checker_checkpoint(state)

    def test_v32_same_count_inventory_substitution_cannot_hide_future_manifest(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture(
            omit_inventory_path=self._publication_markers(32)[0],
            substitute_inventory_path='config/pon/unreviewed-v32-inventory-substitute.json')
        # A same-count wrong entry preserves a real inventory source delta, so
        # the content guard must reject it independently of the source path set.
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v32_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v32_checker_checkpoint(state)

    def test_v32_missing_retained_prior_configuration_from_inventory_is_rejected(self):
        import check_pq_current_source_successor_v32 as successor
        path = 'config/pon/pq-current-source-successor-v31.json'
        state = self._v32_checkpoint_fixture(omit_inventory_path=path)
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._v32_checkpoint_check(state, '--staged')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(successor.SuccessorError, 'inventory'):
            self._v32_checker_checkpoint(state)

    def test_v32_metadata_child_cannot_add_source_or_an_extra_path(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self.write('unreviewed-v32.txt', 'not a metadata path\n')
        self.git('add', 'unreviewed-v32.txt')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._v32_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'unexpected metadata-child source change'):
            self._v32_checker_checkpoint(state)

    def test_v32_wrong_frozen_current_parent_tree_is_rejected(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['tree'] = state['bridge']['tree']
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._v32_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'frozen previous source tree differs'):
            self._v32_checker_checkpoint(state)

    def test_v32_actual_historical_bridge_parent_is_still_checked(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['bridge']['commit'] = self.git(
            'commit-tree', state['bridge']['tree'], '-p', state['previous']['commit'],
            '-m', 'Invalid historical bridge parent fixture')
        with self.assertRaisesRegex(ValueError, 'source base bridge is not the exact direct child'):
            self._v32_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'source base bridge is not the exact direct child'):
            self._v32_checker_checkpoint(state)

    def test_v32_unrelated_current_parent_cannot_claim_the_historical_bridge(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        state['previous']['commit'] = self.git(
            'commit-tree', state['previous']['tree'], '-m', 'Unrelated same-tree predecessor fixture')
        with self.assertRaises(subprocess.CalledProcessError):
            self._v32_checkpoint_check(state, '--push')
        with self.assertRaisesRegex(successor.SuccessorError, 'Git source identity unavailable or oversized'):
            self._v32_checker_checkpoint(state)

    def test_v32_checkpoint_checks_are_read_only(self):
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('status', '--porcelain'), self.git('diff', 'HEAD'))
        self.assertIsNone(self._v32_checkpoint_check(state, '--push'))
        self.assertGreater(self._v32_checker_checkpoint(state), 0)
        self.assertEqual(before, (self.git('show-ref'), self.git('config', '--local', '--list'),
                                 self.git('status', '--porcelain'), self.git('diff', 'HEAD')))

    def test_v32_retained_prior_owner_source_must_stay_in_effective_pins(self):
        import check_pq_current_source_successor_v32 as successor
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs'
        self.assertNotIn(path, state['source_paths'])
        self.assertIn(path, state['inherited_pins'])
        del state['inherited_pins'][path]
        with self.assertRaisesRegex(successor.SuccessorError,
                                    'unreviewed committed current PQ coverage path'):
            self._v32_checker_checkpoint(state)



    def test_v32_committed_child_keeps_original_clean_index_refusal(self):
        state = self._v32_checkpoint_fixture()
        self._checkpoint_commit_metadata()
        path = 'scripts/dev_retained_panel_ledger.py'
        exact = self._checkpoint_git_bytes('show', 'HEAD:' + path)
        self.write(path, 'unreviewed staged source fixture\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._v32_checkpoint_check(state, '--staged')
        self.assertIsNone(self._v32_checkpoint_check(state, '--push'))

    def test_v32_extra_source_path_is_rejected(self):
        state = self._v32_checkpoint_fixture()
        self.git('reset', '--hard', state['checkpoint'])
        self.write('unreviewed-v32-extra-source.py', '# extra fixture source\n')
        self.git('add', 'unreviewed-v32-extra-source.py')
        self.git('commit', '--amend', '--no-edit')
        state['successor']['reviewed_source_commit'] = self.git('rev-parse', 'HEAD')
        state['successor']['reviewed_source_tree'] = self.git('rev-parse', 'HEAD^{tree}')
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint path set differs'):
            self._v32_checkpoint_check(state, '--staged')

    def test_v32_missing_source_path_is_rejected(self):
        state = self._v32_checkpoint_fixture()
        self.git('reset', '--hard', state['checkpoint'])
        path = 'scripts/ci/project_boundary.py'
        self.git('checkout', state['previous']['commit'], '--', path)
        self.git('commit', '--amend', '--no-edit')
        state['successor']['reviewed_source_commit'] = self.git('rev-parse', 'HEAD')
        state['successor']['reviewed_source_tree'] = self.git('rev-parse', 'HEAD^{tree}')
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint path set differs'):
            self._v32_checkpoint_check(state, '--staged')

    def test_checkpoint_source_only_head_never_passes_push(self):
        state = self._checkpoint_fixture()
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')

    def test_checkpoint_missing_metadata_index_is_rejected(self):
        state = self._checkpoint_fixture()
        path = self._publication_markers(11)[1]
        self.git('reset', 'HEAD', '--', path)
        with self.assertRaisesRegex(ValueError, 'exact complete metadata index'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_staged_source_change_cannot_be_rescued_by_worktree_repair(self):
        state = self._checkpoint_fixture()
        path = 'README.md'
        exact = self._checkpoint_git_bytes('show', state['checkpoint'] + ':' + path)
        self.write(path, 'Unreviewed staged source\n')
        self.git('add', path)
        (self.root / path).write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'exact complete metadata index'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_committed_child_uses_head_and_requires_clean_staged_index(self):
        state = self._checkpoint_fixture()
        self._checkpoint_commit_metadata()
        exact = self._checkpoint_git_bytes('show', 'HEAD:README.md')
        self.write('README.md', 'Unpublished worktree edit\n')
        for mode in ('--staged', '--push'):
            self.assertIsNone(self._checkpoint_check(state, mode))
        self.git('add', 'README.md')
        (self.root / 'README.md').write_bytes(exact)
        with self.assertRaisesRegex(ValueError, 'committed metadata child requires a clean index'):
            self._checkpoint_check(state, '--staged')
        self.assertIsNone(self._checkpoint_check(state, '--push'))

    def test_checkpoint_wrong_head_and_tree_identities_are_rejected(self):
        state = self._checkpoint_fixture()
        with self.assertRaisesRegex(ValueError, 'HEAD changed during publication check'):
            self._checkpoint_check(state, '--staged', supplied_head=state['previous']['commit'])
        state['previous']['tree'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'frozen previous source tree differs'):
            self._checkpoint_check(state, '--staged')
        state['previous']['tree'] = self.git('rev-parse', state['previous']['commit'] + '^{tree}')
        state['successor']['reviewed_source_tree'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint tree mismatch'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_wrong_source_parent_is_rejected(self):
        state = self._checkpoint_fixture()
        wrong = self.git('commit-tree', state['successor']['reviewed_source_tree'],
                         '-p', self.old, '-m', 'Wrong source parent fixture')
        state['successor']['reviewed_source_commit'] = wrong
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint is not direct previous child'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_extra_source_path_is_rejected(self):
        state = self._checkpoint_fixture()
        self.git('reset', '--hard', state['checkpoint'])
        self.write('unreviewed-extra-source.rs', 'Extra source fixture\n')
        self.git('add', 'unreviewed-extra-source.rs')
        self.git('commit', '--amend', '--no-edit')
        state['successor']['reviewed_source_commit'] = self.git('rev-parse', 'HEAD')
        state['successor']['reviewed_source_tree'] = self.git('rev-parse', 'HEAD^{tree}')
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint path set differs'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_missing_source_path_is_rejected(self):
        state = self._checkpoint_fixture()
        self.git('reset', '--hard', state['checkpoint'])
        self.git('checkout', state['previous']['commit'], '--', 'README.md')
        self.git('commit', '--amend', '--no-edit')
        state['successor']['reviewed_source_commit'] = self.git('rev-parse', 'HEAD')
        state['successor']['reviewed_source_tree'] = self.git('rev-parse', 'HEAD^{tree}')
        with self.assertRaisesRegex(ValueError, 'reviewed source checkpoint path set differs'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_metadata_child_cannot_change_source(self):
        state = self._checkpoint_fixture()
        self.write('README.md', 'Unexpected metadata-child source edit\n')
        self.git('add', 'README.md')
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._checkpoint_check(state, '--push')

    def test_checkpoint_metadata_child_cannot_omit_a_metadata_file(self):
        state = self._checkpoint_fixture()
        path = self._publication_markers(11)[1]
        self.git('reset', 'HEAD', '--', path)
        self._checkpoint_commit_metadata()
        with self.assertRaisesRegex(ValueError, 'unexpected metadata-child source change'):
            self._checkpoint_check(state, '--push')

    def test_checkpoint_grandchild_and_merge_child_are_rejected(self):
        state = self._checkpoint_fixture()
        valid = self._checkpoint_commit_metadata()
        self.git('commit', '--allow-empty', '-m', 'Unexpected metadata grandchild fixture')
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        merge = self.git('commit-tree', self.git('rev-parse', valid + '^{tree}'),
                         '-p', state['checkpoint'], '-p', state['previous']['commit'],
                         '-m', 'Unexpected metadata merge-parent fixture')
        self.git('reset', '--hard', merge)
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')

    def test_checkpoint_origin_diff_and_source_blob_are_exact(self):
        state = self._checkpoint_fixture()
        path = 'README.md'
        exact = copy.deepcopy(state['ledger']['rows'][path])
        state['ledger']['rows'][path]['origin_commit'] = state['previous']['commit']
        with self.assertRaisesRegex(ValueError, 'current delta origin checkpoint differs'):
            self._checkpoint_check(state, '--staged')
        state['ledger']['rows'][path] = copy.deepcopy(exact)
        state['ledger']['rows'][path]['source_diff_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'reviewed source delta bytes differ'):
            self._checkpoint_check(state, '--staged')
        state['ledger']['rows'][path] = exact
        state['successor']['new_coverage_paths'][path]['new_blob'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'current delta published source differs'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_inventory_must_include_future_metadata_config(self):
        state = self._checkpoint_fixture(omit_inventory_path=self._publication_markers(11)[0])
        with self.assertRaisesRegex(ValueError, 'native source inventory path roster differs'):
            self._checkpoint_check(state, '--staged')

    def test_checkpoint_helper_does_not_mutate_refs_config_or_index(self):
        state = self._checkpoint_fixture()
        before = (self.git('show-ref'), self.git('config', '--local', '--list'),
                  self.git('ls-files', '--stage'), self.git('status', '--porcelain'))
        self.assertIsNone(self._checkpoint_check(state, '--staged'))
        with self.assertRaisesRegex(ValueError, 'current metadata commit is not direct reviewed source child'):
            self._checkpoint_check(state, '--push')
        after = (self.git('show-ref'), self.git('config', '--local', '--list'),
                 self.git('ls-files', '--stage'), self.git('status', '--porcelain'))
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main(verbosity=2)
