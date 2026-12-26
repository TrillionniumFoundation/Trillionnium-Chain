#!/usr/bin/env python3
"""Exercise the real preflight in isolated Git fixtures, never against a remote.

The one-package manifests below are boundary-test inputs, not a reconstructed
workspace or native qualification. No network command, user hook or credential
is used. The same entry point is exercised in dev/audit/staged/push modes.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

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


if __name__ == '__main__':
    unittest.main(verbosity=2)
