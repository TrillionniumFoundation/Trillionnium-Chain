#!/usr/bin/env python3
"""Finite adversarial controls for the additive projection-only diagnostic."""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_current_public_projection as c

P1='evidence/current-projection.json'
P2='formal/other-projection.json'
HELD='evidence/held-exact.json'
SOURCE='src/changed.rs'
BATCH=c.BATCH_PREFIX+'001.json'
SOURCE_REF='a'*40
OLD=b'fictional historical content for finite test only\n'
NEW=b'fictional current redacted content\n'
OTHER=b'fictional other redacted content\n'


class Controls(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='projection-integrity-controls-')
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.git('init','-q')
        self.git('config','user.name','Projection test')
        self.git('config','user.email','projection-test@example.invalid')
        self.git('config','commit.gpgsign','false')
        self.write(P1,NEW)
        self.write(P2,OTHER)
        self.write(HELD,b'fictional hold fixture')
        self.write(SOURCE,b'fn current() {}\n')
        self.rows=[{'path':P1,'source_sha256':c.sha256(OLD),
                    'redacted_sha256':c.sha256(NEW),'redactions':1},
                   {'path':P2,'source_sha256':c.sha256(b'fictional original other'),
                    'redacted_sha256':c.sha256(OTHER),'redactions':2}]
        self.corpus={'schema':'trnm-pq-cross-branch-corpus-v1',
                     'status':'research-only-hold-no-go','parent_profile':'pon-nakamoto-v1',
                     'assertions':{k:False for k in c.ASSERTIONS},
                     'pinned_blobs':{P1:c.git_blob(OLD),SOURCE:c.git_blob(b'fn old(){}')},
                     'required_paths':[P1,SOURCE]}
        self.rebuild()

    def git(self,*args):
        env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull)
        p=subprocess.run(['git','-C',str(self.root),*args],env=env,capture_output=True,check=True)
        return p.stdout.decode().strip()

    def write(self,p,raw):
        target=self.root/p
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)

    def write_json(self,p,value):
        self.write(p,c.canonical(value)+b'\n')

    def commit(self):
        self.git('add','-A'); self.git('commit','--allow-empty','-qm','finite fixture')
        self.head=self.git('rev-parse','HEAD');self.tree=self.git('rev-parse','HEAD^{tree}')

    def rebuild(self):
        self.write_json(c.CORPUS,self.corpus)
        self.batch={'schema':'public-evidence-redaction.v2','source_ref':SOURCE_REF,
                    'source_backup_sha256':'b'*64,'batch':1,'held_active_exact_paths':1,
                    'paths':self.rows}
        self.write_json(BATCH,self.batch)
        self.summary={'schema':'public-evidence-redaction.v2.summary','source_ref':SOURCE_REF,
                      'source_original_bundle_sha256':'b'*64,'total_redacted_paths':2,
                      'batches':[{'path':BATCH,'blob':c.git_blob((self.root/BATCH).read_bytes()),'paths':len(self.rows)}],
                      'held_exact_validation_paths':[HELD]}
        self.write_json(c.SUMMARY,self.summary);self.commit()
        self.policy=c.Policy(frozenset((c.git_blob((self.root/c.CORPUS).read_bytes()),)),
                            c.git_blob((self.root/c.SUMMARY).read_bytes()),
                            c.sha256(c.canonical([[p,'100644','blob',c.git_blob((self.root/p).read_bytes())]
                                                 for p in sorted((P1,P2))])),
                            2,1,2,1,1,SOURCE_REF)

    def inspect(self):
        return c.inspect(self.root,self.head,self.tree,_policy=self.policy)

    def test_current_pass_never_confers_historical_or_current_source_qualification(self):
        with patch.object(c,'read_regular',wraps=c.read_regular) as reader:
            r=self.inspect()
        paths=[call.args[1] for call in reader.call_args_list]
        self.assertEqual(paths,[c.CORPUS,c.SUMMARY,BATCH,P1])
        self.assertEqual(r['public_projection_actual_bytes_verified_count'],1)
        self.assertEqual(r['public_projection_committed_metadata_count'],2)
        self.assertFalse(r['all_public_projection_bytes_verified'])
        self.assertFalse(r['held_exact_validation_bytes_verified'])
        self.assertEqual(r['nonprojection_historical_pin_mismatch_count'],1)
        self.assertEqual(r['historical_status'],'HOLD_ORIGINAL_BYTES_NOT_REQUALIFIED')
        for key in ('historical_original_bytes_verified','historical_corpus_qualified',
                    'current_source_requalified','native_execution_qualified','production_activation',
                    'whole_chain_pq_qualified','historical_original_blob_fetch_or_read_attempted',
                    'full_worktree_bytes_verified'):
            self.assertIs(r[key],False)

    def test_missing_nonselected_and_held_worktree_bytes_not_read(self):
        (self.root/P2).unlink();(self.root/HELD).unlink();(self.root/SOURCE).unlink()
        self.assertEqual(self.inspect()['public_projection_actual_bytes_verified_count'],1)

    def test_selected_dirty_or_missing_or_original_bytes_refuse(self):
        for value in (b'wrong bytes',OLD,None):
            with self.subTest(value_is_none=value is None):
                path=self.root/P1
                if value is None:path.unlink()
                else:path.write_bytes(value)
                with self.assertRaises(c.ProjectionError):self.inspect()
                path.write_bytes(NEW)

    def test_selected_symlink_refuses_even_identical_target(self):
        path=self.root/P1; path.unlink(); target=self.root/'alias-target';target.write_bytes(NEW);path.symlink_to(target)
        with self.assertRaisesRegex(c.ProjectionError,'symlink'):self.inspect()

    def test_alias_repository_root_refuses(self):
        alias=self.root/'self-root';alias.symlink_to(self.root,target_is_directory=True)
        with self.assertRaisesRegex(c.ProjectionError,'aliased'):c.inspect(alias,self.head,self.tree,_policy=self.policy)

    def test_wrong_head_or_tree_refuses(self):
        for h,t in (('f'*40,self.tree),(self.head,'f'*40)):
            with self.assertRaisesRegex(c.ProjectionError,'actual .* differs'):
                c.inspect(self.root,h,t,_policy=self.policy)

    def test_committed_nonselected_projection_drift_refuses_without_payload_read(self):
        self.write(P2,b'changed other');self.commit()
        with patch.object(c,'read_regular',wraps=c.read_regular) as reader:
            with self.assertRaisesRegex(c.ProjectionError,'roster drift'):self.inspect()
        self.assertNotIn(P2,[call.args[1] for call in reader.call_args_list])

    def test_unreviewed_historical_or_projection_manifest_refuses(self):
        for rel in (c.CORPUS,c.SUMMARY):
            with self.subTest(rel=rel):
                path=self.root/rel;original=path.read_bytes();path.write_bytes(original+b' ');self.commit()
                with self.assertRaisesRegex(c.ProjectionError,'unreviewed'):self.inspect()
                path.write_bytes(original);self.commit()

    def test_duplicate_projection_row_refuses_even_if_new_manifest_identity_supplied(self):
        self.rows[1]=dict(self.rows[0]);self.rebuild()
        with self.assertRaisesRegex(c.ProjectionError,'duplicate or invalid projection'):self.inspect()

    def test_original_digest_or_unsafe_projection_path_refuses(self):
        for key,value in (('redacted_sha256',c.sha256(OLD)),('path','../escape')):
            with self.subTest(key=key):
                original=dict(self.rows[0]);self.rows[0][key]=value;self.rebuild()
                with self.assertRaisesRegex(c.ProjectionError,'duplicate or invalid projection'):self.inspect()
                self.rows[0]=original

    def test_historical_promotion_refuses_even_reviewed_manifest_identity(self):
        self.corpus['assertions']['production_activation']=True;self.rebuild()
        with self.assertRaisesRegex(c.ProjectionError,'assertion promotion'):self.inspect()

    def test_held_overlap_refuses_even_reviewed_summary(self):
        self.summary['held_exact_validation_paths']=[P1]
        self.write_json(c.SUMMARY,self.summary);self.commit()
        self.policy=replace(self.policy,summary_blob=c.git_blob((self.root/c.SUMMARY).read_bytes()))
        with self.assertRaisesRegex(c.ProjectionError,'overlap'):self.inspect()

    def test_held_committed_removal_refuses(self):
        (self.root/HELD).unlink();self.commit()
        with self.assertRaisesRegex(c.ProjectionError,'missing/nonregular'):self.inspect()

    def test_current_projection_digest_wrong_despite_correct_git_blob_refuses(self):
        self.rows[0]['redacted_sha256']='c'*64;self.rebuild()
        with self.assertRaisesRegex(c.ProjectionError,'digest mismatch'):self.inspect()

    def test_production_fixed_policy_refuses_synthetic_manifest(self):
        with self.assertRaisesRegex(c.ProjectionError,'unreviewed historical'):
            c.inspect(self.root,self.head,self.tree)


if __name__=='__main__':
    unittest.main(verbosity=2)
