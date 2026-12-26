#!/usr/bin/env python3
"""Finite synthetic tests: never execute or read any real historical artifact."""
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_private_original_cost_bundle as c
from check_current_public_projection import canonical, git_blob

PACKAGES=('pon-example-a','pon-example-b','pon-example-c','pon-example-d')
COMMIT='a'*40
MEASURED_TREE='b'*40


class SyntheticControls(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='private-original-bundle-synthetic-')
        self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name)
        self.source=p/'source';self.private=p/'private'
        self.source.mkdir();self.private.mkdir()
        self.git('init','-q');self.git('config','user.email','cost-fixture@example.invalid')
        self.git('config','user.name','Finite cost fixture');self.git('config','commit.gpgsign','false')
        # Synthetic subprocess control only. This program is deliberately not
        # the original verifier; the real CLI's fixed policy must refuse it.
        fake='''import json,os,sys
assert os.environ['GIT_NO_LAZY_FETCH']=='1'
assert os.environ['GIT_CONFIG_KEY_0']=='protocol.allow'
assert os.environ['GIT_CONFIG_VALUE_0']=='never'
assert sys.argv[1]=='--verify' and sys.argv[3]=='--historical'
print(json.dumps(dict(source_commit='a'*40,retained_observations_verified=True,current_measured_inputs_match=False,experiment_reexecuted_by_verifier=False,independent_accepted=False,public_network_tested=False,honest_public_service_measured=False,work_hardness_accepted=False,production_activation=False)))
print('SYNTHETIC PRIVATE MARKER MUST NEVER BE EMITTED',file=sys.stderr)
'''.encode()
        self.write(self.source,c.VERIFIER,fake)
        self.policy_manifests=[]
        for name in PACKAGES:
            base=f'evidence/{name}/work-cost/'
            execution={'schema':'pon-native-cost-execution-v1','source_commit':COMMIT,'source_tree':MEASURED_TREE,
                       'source_files_sha256':{'fixture.py':'c'*64}}
            files={k:(canonical(execution) if k=='execution.json' else b'fictional private bytes '+k.encode()) for k in c.REQUIRED}
            manifest=canonical({'schema':'pon-native-cost-files-v1','files':{k:c.sha(v) for k,v in files.items()},
                                **{k:False for k in c.FALSE_FLAGS}})
            self.write(self.source,base+'manifest.json',manifest)
            self.write(self.private,base+'manifest.json',manifest)
            for k,v in files.items():self.write(self.private,base+k,v)
            self.policy_manifests.append((name,c.sha(manifest)))
        self.commit()
        self.policy=c.CostPolicy(tuple(self.policy_manifests),((c.VERIFIER,git_blob(fake)),))

    def git(self,*args):
        env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(['git','-C',str(self.source),*args],env=env,capture_output=True,check=True).stdout.decode().strip()

    def commit(self):
        self.git('add','-A');self.git('commit','--allow-empty','-qm','synthetic finite fixture')
        self.head=self.git('rev-parse','HEAD');self.tree=self.git('rev-parse','HEAD^{tree}')

    def write(self,root,relative,raw):
        p=root/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)

    def inspect(self,run=False):
        return c.inspect(self.source,self.private,self.head,self.tree,run_original=run,_policy=self.policy)

    def private_artifact(self,name):return self.private/f'evidence/{PACKAGES[0]}/work-cost/{name}'

    def test_preflight_exact_private_digests_do_not_call_original(self):
        with patch.object(c,'original_command',side_effect=AssertionError('not requested')):
            result=self.inspect()
        self.assertEqual(result['status'],'PRIVATE_ORIGINAL_ARTIFACT_DIGESTS_MATCH_ONLY')
        self.assertEqual(result['private_original_artifact_digest_count'],20)
        for key in ('all_four_original_cost_verifiers_pass','public_required_ci_gate_passed',
                    'full_external_evidence_contract_qualified','current_source_requalified',
                    'historical_pq_corpus_qualified','native_experiment_reexecuted','independent_accepted',
                    'production_activation','signed_attestation'):
            self.assertIs(result[key],False)

    def test_changed_projected_bytes_refuse_before_original(self):
        self.private_artifact('build.log').write_bytes(b'fictional redacted projection')
        with patch.object(c,'original_command',side_effect=AssertionError('must not execute')):
            with self.assertRaisesRegex(c.PrivateInputError,'ARTIFACT_DIGEST_MISMATCH'):self.inspect(True)

    def test_missing_artifact_refuses(self):
        self.private_artifact('build.log').unlink()
        with self.assertRaisesRegex(c.PrivateInputError,'UNAVAILABLE_OR_UNSAFE'):self.inspect()

    def test_private_manifest_repin_refuses(self):
        self.private_artifact('manifest.json').write_bytes(b'{}')
        with self.assertRaisesRegex(c.PrivateInputError,'MANIFEST_DIFFERS'):self.inspect()

    def test_matching_symlink_refuses(self):
        p=self.private_artifact('build.log');raw=p.read_bytes();p.unlink();alias=self.private/'alias';alias.write_bytes(raw);p.symlink_to(alias)
        with self.assertRaisesRegex(c.PrivateInputError,'UNAVAILABLE_OR_UNSAFE'):self.inspect()

    def test_private_root_cannot_be_public_source(self):
        with self.assertRaisesRegex(c.PrivateInputError,'DISJOINT'):c.inspect(self.source,self.source,self.head,self.tree,_policy=self.policy)
        nested=self.source/'nested';nested.mkdir()
        with self.assertRaisesRegex(c.PrivateInputError,'DISJOINT'):c.inspect(self.source,nested,self.head,self.tree,_policy=self.policy)

    def test_wrong_public_source_commit_refuses(self):
        with self.assertRaises(c.ProjectionError):c.inspect(self.source,self.private,'f'*40,self.tree,_policy=self.policy)

    def test_unreviewed_checker_commit_refuses(self):
        self.write(self.source,c.VERIFIER,b'print(1)');self.commit()
        with self.assertRaisesRegex(c.PrivateInputError,'UNREVIEWED_ORIGINAL_VERIFIER_SOURCE'):self.inspect()

    def test_synthetic_process_report_hashes_only_and_never_promotes_public_gate(self):
        r=self.inspect(True)
        self.assertTrue(r['all_four_original_cost_verifiers_pass'])
        self.assertTrue(all(x['stderr_bytes']>0 and x['raw_output_emitted'] is False for x in r['packages']))
        self.assertNotIn('SYNTHETIC PRIVATE MARKER',json.dumps(r))
        self.assertFalse(r['public_required_ci_gate_passed'])
        self.assertFalse(r['full_external_evidence_contract_qualified'])
        self.assertFalse(r['production_activation'])

    def test_nonzero_private_verifier_is_not_pass(self):
        failed={ 'original_historical_cost_command_exit':1,'original_historical_cost_verifier_pass':False,
                 'stdout_sha256':'0'*64,'stderr_sha256':'0'*64,'raw_output_emitted':False}
        with patch.object(c,'original_command',return_value=failed):r=self.inspect(True)
        self.assertEqual(r['status'],'PRIVATE_ORIGINAL_COST_VERIFIERS_REFUSE_OR_UNAVAILABLE')
        self.assertFalse(r['all_four_original_cost_verifiers_pass'])

    def test_post_run_private_input_mutation_refuses(self):
        def mutate(*args):
            self.private_artifact('build.log').write_bytes(b'changed')
            return {'original_historical_cost_verifier_pass':True}
        with patch.object(c,'original_command',side_effect=mutate):
            with self.assertRaisesRegex(c.PrivateInputError,'ARTIFACT_DIGEST_MISMATCH'):self.inspect(True)

    def test_fixed_production_policy_never_accepts_fixture(self):
        with self.assertRaisesRegex(c.PrivateInputError,'UNREVIEWED_ORIGINAL_VERIFIER_SOURCE'):
            c.inspect(self.source,self.private,self.head,self.tree,run_original=True)


if __name__=='__main__':unittest.main(verbosity=2)
