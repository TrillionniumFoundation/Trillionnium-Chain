#!/usr/bin/env python3
"""Negative boundary tests. A pass is not consensus or independent acceptance."""
from __future__ import annotations
import copy,json,pathlib,shutil,tempfile,unittest
from check_repository import ROOT,Invalid,check,graph_acyclic,no_promotion,unique,check_mainline_consensus_research_claim,load,contained

class RepositoryDocumentScopeTests(unittest.TestCase):
    """Authored source-scan regression; no original raw capture exception."""

    def setUp(self):
        from check_repository import FROZEN_MAINLINE_CONSENSUS_RESEARCH
        self.temporary=tempfile.TemporaryDirectory(prefix='trnm-doc-scan-synthetic-')
        self.addCleanup(self.temporary.cleanup)
        self.root=pathlib.Path(self.temporary.name)

        # Minimal ordinary source contract through the actual repository walk.
        # The unrelated workflow/CI checks are deliberately absent afterwards,
        # so this cannot be mistaken for a complete repository PASS.
        self.put_json('config/portability-inventory-v1.json', {
            'runtime_implemented':False,'old_protocol_compatibility':False,
            'packages':[{'package':'trnm-synthetic','module':'M00',
                         'path':'trillionnium/crates/trnm-synthetic',
                         'consensus_authority':False,'production_activation':False}]})
        self.put('trillionnium/Cargo.toml','[workspace]\nmembers=["crates/trnm-synthetic"]\n')
        self.put('trillionnium/crates/trnm-synthetic/Cargo.toml',
                 '[package]\nname="trnm-synthetic"\nversion="0.1.0"\n')
        self.put('trillionnium/crates/trnm-synthetic/src/lib.rs','pub fn fixture() {}\n')
        self.put('trillionnium/Cargo.lock','[[package]]\nname="trnm-synthetic"\nversion="0.1.0"\n')
        self.put_json('config/consensus-mainline.json',FROZEN_MAINLINE_CONSENSUS_RESEARCH)
        self.put_json('config/pon-nakamoto-v1.json',{
            'selected_development_target':'pon-nakamoto-v1',
            'fork_choice':'maximum-fully-validated-cumulative-required-work',
            'validator_voting':False,'quality_weighted_chainwork':False,
            'automatic_bft_fallback':False,'automatic_hash_only_fallback':False,
            'work_profile':{
                'status':'implemented-experimental-not-security-qualified',
                'concrete_profile_id':'pon-matmul-transcript-64-v1',
                'canonical_codec_frozen':True,'codec_scope':'experimental-genesis-only',
                'cost_hardness_accepted':False,'independent_verifier':False,
                'quality_is_work':False,'historical_training_is_fresh_work':False},
            'implementation':{key:False for key in (
                'runtime_implemented','work_profile_qualified','public_model_efficacy_measured',
                'public_model_product_loop_accepted','reorg_external_effects_qualified',
                'independent_security_accepted','independent_economics_accepted')},
            'retirement':{'history_only':True,'old_protocol_decoders_present':False},
            'module_targets':[{'id':f'M{i:02d}','technical_spec':'docs/fixture.md'}
                              for i in range(18)]})
        self.put('docs/fixture.md','# Ordinary synthetic source fixture\n')
        (self.root/'docs/protocol').mkdir()

    def put(self,relative,body):
        path=self.root/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(body,encoding='utf-8')
        return path

    def put_json(self,relative,value):
        return self.put(relative,json.dumps(value))

    def test_similarly_named_checker_or_inventory_is_not_exempt(self):
        # Establish that the synthetic baseline reaches the later, deliberately
        # absent workflow, without faking any downstream repository result.
        with self.assertRaises(FileNotFoundError) as absent:
            check(self.root)
        self.assertTrue(str(absent.exception.filename).endswith('trnm-required-baseline.yml'))
        for relative in ('scripts/ci/check_repository_injected.json',
                         'scripts/ci/test_repository_injected.json',
                         'config/portability-inventory-injected.json'):
            with self.subTest(relative=relative):
                path=self.put(relative,'')
                try:
                    with self.assertRaises(Invalid) as raised:
                        check(self.root)
                    self.assertIn('invalid JSON '+str(path),str(raised.exception))
                finally:
                    path.unlink()

    def test_unregistered_stdout_json_is_strict_with_path_diagnostics(self):
        path=self.root/'unregistered.stdout.json'
        for raw in (b'',b'{"value":NaN}',b'{"value":1,"value":2}',b'{"value":1e309}',b'\xff'):
            with self.subTest(raw=raw):
                path.write_bytes(raw)
                with self.assertRaises(Invalid) as raised:load(path)
                self.assertIn('invalid JSON '+str(path),str(raised.exception))
        path.write_bytes(b'{"runtime_implemented":false}')
        self.assertIs(load(path)['runtime_implemented'],False)

class EvidenceBoundaryTests(unittest.TestCase):
    def test_current_claims_are_unactivated(self):
        no_promotion(json.loads((ROOT/'config/consensus-mainline.json').read_text()))
        no_promotion(json.loads((ROOT/'config/pon-nakamoto-v1.json').read_text()))
    def test_mainline_consensus_is_a_frozen_nonproduction_declaration(self):
        truth=json.loads((ROOT/'config/consensus-mainline.json').read_text())
        check_mainline_consensus_research_claim(truth)
        cases=[
            ('activation_alias',lambda d:d.update(whole_chain_post_quantum=True)),
            ('scope_drift',lambda d:d.update(native_application_scope='production-active')),
            ('stage_drift',lambda d:d.update(stage='production-mainline')),
            ('missing_scope',lambda d:d.pop('native_application_scope')),
            ('missing_flag',lambda d:d.pop('work_profile_qualified')),
            ('coerced_false',lambda d:d.update(production_candidate=0)),
            ('string_null',lambda d:d.update(active_consensus_implementation='null')),
            ('new_unknown_field',lambda d:d.update(new_policy_revision='unreviewed')),
        ]
        for name,mutate in cases:
            with self.subTest(case=name):
                changed=dict(truth)
                mutate(changed)
                with self.assertRaises(Invalid):
                    check_mainline_consensus_research_claim(changed)
    def test_no_runtime_claim(self):
        with self.assertRaises(Invalid):no_promotion({'runtime_implemented':True})
    def test_no_release_from_nested_report(self):
        with self.assertRaises(Invalid):no_promotion({'reports':[{'release_ready':True}]})
    def test_no_work_qualification_from_reference(self):
        with self.assertRaises(Invalid):no_promotion({'work_profile_qualified':True})
    def test_false_is_not_integer_zero(self):
        with self.assertRaises(Invalid):no_promotion({'production_consensus_activation':0})
    def test_duplicate_json_claims(self):
        with self.assertRaises(Invalid):json.loads('{"runtime_implemented":false,"runtime_implemented":true}',object_pairs_hook=unique)
    def test_nonfinite_json_is_not_valid_policy_data(self):
        with tempfile.TemporaryDirectory(prefix='trnm-pq-json-') as temporary:
            path=pathlib.Path(temporary)/'policy.json'
            for value in ('NaN','Infinity','-Infinity'):
                with self.subTest(value=value):
                    path.write_text('{"quantum_security_bits":'+value+'}')
                    with self.assertRaises(Invalid):load(path)
    def test_unregistered_raw_like_json_names_do_not_bypass_strict_intake(self):
        # Retain the ordinary refusal/positive controls of the old
        # historical-capture scanner without admitting any old raw exception.
        # A filename resembling a capture cannot grant parsing authority.
        with tempfile.TemporaryDirectory(prefix='trnm-strict-json-names-') as temporary:
            root=pathlib.Path(temporary)
            for name in ('policy.json','host-source-after.json','host-source-after-copy.json'):
                path=root/name
                for raw in ('','{"source":','{"value":NaN}'):
                    with self.subTest(name=name,raw=raw):
                        path.write_text(raw)
                        with self.assertRaises((Invalid,json.JSONDecodeError)):
                            load(path)
                path.write_text('{"runtime_implemented":false,"release_ready":false}')
                data=load(path)
                self.assertIs(data['runtime_implemented'],False)
                self.assertIs(data['release_ready'],False)
                no_promotion(data)
    def test_extreme_json_exponents_are_not_policy_numbers(self):
        with tempfile.TemporaryDirectory(prefix='trnm-pq-exponent-') as temporary:
            path=pathlib.Path(temporary)/'policy.json'
            # parse_constant does NOT see these syntactically valid JSON
            # exponent tokens. They overflow to infinities or underflow to
            # zero in binary64, changing the asserted policy value.
            for token in ('1e309','-1e309','1e-99999','-1e-99999'):
                with self.subTest(token=token):
                    path.write_text('{"quantum_assumption":{"value":'+token+'}}')
                    with self.assertRaises(Invalid):load(path)
            # Preserve accepted ordinary finite decimals, signed zero and
            # the smallest positive representable subnormal.
            for token in ('1.25','1e-8','0e-99999','-0.0','5e-324'):
                with self.subTest(token=token):
                    path.write_text('{"risk":'+token+'}')
                    self.assertIsInstance(load(path)['risk'],float)
    def test_extreme_json_exponents_refused_by_repository_intake(self):
        # The repository checks ALL JSON documents with the same strict
        # loader; non-critical extra keys must not bypass numeric checks.
        with tempfile.TemporaryDirectory(prefix='trnm-pq-intake-') as temporary:
            path=pathlib.Path(temporary)/'source.json'
            for token in ('1e309','1e-99999'):
                with self.subTest(token=token):
                    path.write_text('{"limits":[{"research":'+token+'}]}')
                    with self.assertRaises(Invalid):load(path)
    def test_policy_path_alias_is_not_trusted_even_inside_root(self):
        with tempfile.TemporaryDirectory(prefix='trnm-pq-source-') as temporary:
            root=pathlib.Path(temporary)
            policy=root/'policy'
            policy.mkdir()
            canonical=policy/'canonical.json'
            canonical.write_text('{"production_consensus_activation":false}')
            alias=policy/'alias.json'
            alias.symlink_to(canonical.name)
            with self.assertRaises(Invalid):load(alias)
            with self.assertRaises(Invalid):contained(root,'policy/alias.json')
            (root/'directory-alias').symlink_to('policy',target_is_directory=True)
            with self.assertRaises(Invalid):contained(root,'directory-alias/canonical.json')
            self.assertEqual(contained(root,'policy/canonical.json'),canonical)
    def test_mainline_consensus_policy_is_regular_file(self):
        policy=contained(ROOT,'config/consensus-mainline.json')
        self.assertIs(load(policy)['production_consensus_activation'],False)
    def test_explicit_missing_native_core(self):
        inventory=json.loads((ROOT/'config/portability-inventory-v1.json').read_text())
        self.assertFalse(inventory['runtime_implemented'])
        self.assertFalse(any(row['module']=='M02' for row in inventory['packages']))
    def test_old_protocol_is_not_supported(self):
        inventory=json.loads((ROOT/'config/portability-inventory-v1.json').read_text())
        self.assertIs(inventory['old_protocol_compatibility'],False)

class DependencyTests(unittest.TestCase):
    def test_acyclic(self):graph_acyclic({'a':{'b'},'b':set()})
    def test_cycle_rejected(self):
        with self.assertRaises(Invalid):graph_acyclic({'a':{'b'},'b':{'a'}})
    def test_self_cycle_rejected(self):
        with self.assertRaises(Invalid):graph_acyclic({'a':{'a'}})
    def test_undeclared_dependency_rejected(self):
        with self.assertRaises(Invalid):graph_acyclic({'a':{'missing'}})

class RepositoryMutants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='trnm-source-mutants-')
        cls.root=pathlib.Path(cls.temporary.name)/'source'
        shutil.copytree(ROOT,cls.root,ignore=shutil.ignore_patterns('.git','target','__pycache__','node_modules'))
    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()
    def reject_text(self,relative,transform):
        path=self.root/relative;old=path.read_bytes()
        try:
            path.write_text(transform(old.decode()))
            with self.assertRaises((Invalid,KeyError,ValueError)):check(self.root)
        finally:path.write_bytes(old)
    def reject_json(self,relative,mutate):
        def transform(text):
            data=json.loads(text);mutate(data);return json.dumps(data)
        self.reject_text(relative,transform)
    def test_actual_source(self):self.assertEqual(check(self.root)['workspace_packages'],len(json.loads((self.root/'config/portability-inventory-v1.json').read_text())['packages']))
    def test_duplicate_package(self):
        self.reject_json('config/portability-inventory-v1.json',lambda d:d['packages'].append(copy.deepcopy(d['packages'][0])))
    def test_omitted_package(self):
        self.reject_json('config/portability-inventory-v1.json',lambda d:d['packages'].pop())
    def test_owner_unknown(self):
        self.reject_json('config/portability-inventory-v1.json',lambda d:d['packages'][0].update(module='M99'))
    def test_source_authority_cannot_be_issued(self):
        self.reject_json('config/portability-inventory-v1.json',lambda d:d['packages'][0].update(consensus_authority=True))
    def test_removed_core_cannot_return_as_dependency(self):
        self.reject_text('trillionnium/crates/trnm-types/Cargo.toml',lambda t:t+'\n[target.\'cfg(unix)\'.build-dependencies]\ntrnm-consensus-core = "0.1"\n')
    def test_external_path_dependency(self):
        self.reject_text('trillionnium/crates/trnm-types/Cargo.toml',lambda t:t+'\n[target.\'cfg(unix)\'.build-dependencies]\nforeign = {path = "../../../../other-repo"}\n')
    def test_removed_vote_symbol(self):
        self.reject_text('trillionnium/crates/trnm-types/src/lib.rs',lambda t:t+'\npub struct QuorumCertificate;\n')
    def test_undeclared_crate_directory(self):
        p=self.root/'trillionnium/crates/unused-extra';p.mkdir()
        try:
            with self.assertRaises(Invalid):check(self.root)
        finally:p.rmdir()
    def test_missing_runtime_claim_is_not_false_evidence(self):
        self.reject_json('config/consensus-mainline.json',lambda d:d.pop('runtime_implemented'))
    def test_unreviewed_consensus_alias_cannot_ride_a_false_flag(self):
        self.reject_json('config/consensus-mainline.json',
                         lambda d:d.update(whole_chain_post_quantum=True))
    def test_research_scope_cannot_silently_be_renamed_production(self):
        self.reject_json('config/consensus-mainline.json',
                         lambda d:d.update(native_application_scope='production-active'))
    def test_missing_implementation_axis(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d['implementation'].pop('independent_security_accepted'))
    def test_unknown_implementation_axis(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d['implementation'].update(extra_accepted=False))
    def test_algorithm_cannot_be_replaced_with_tbd(self):
        import re
        self.reject_text('docs/modules/M02_CONSENSUS_CORE_TECHNICAL_SPEC_V1.md',lambda t:re.sub(r'(?ms)(^## PoN State machine\s*\n).*?(?=^## |\Z)',r'\1TBD\n\n',t))
    def test_missing_procedure_commit_is_rejected(self):
        self.reject_json('config/pon/module-contracts-v1.json',lambda d:d['modules'][0]['operations'][0].pop('commit'))
    def test_wrong_wire_width_is_rejected(self):
        self.reject_json('config/pon/ledger-v1.json',lambda d:d['commands'][0].update(fixed_payload_bytes=41))
    def test_candidate_profile_is_not_production_qualified(self):
        self.reject_json('config/pon/work-profile-v1.json',lambda d:d.update(production_eligible=True))
    def test_reference_does_not_imply_native_product_integration(self):
        self.reject_json('config/pon/module-maturity-v1.json',lambda d:d['modules'][2].update(native_product_integrated=True))
    def test_review_policy_matches_owner_decision(self):
        self.reject_json('PROJECT_BOUNDARY.json',lambda d:d['repository'].update(required_pull_request_reviews=2))
    def test_missing_native_contract_test_is_rejected(self):
        self.reject_json('config/pon/module-contracts-v1.json',lambda d:d['modules'][0].update(test_classes=['DoesNotExist']))
    def test_wrong_fork_choice(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d.update(fork_choice='highest-quality'))
    def test_quality_cannot_be_work(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d.update(quality_weighted_chainwork=True))
    def test_vote_cannot_return(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d.update(validator_voting=True))
    def test_no_automatic_fallback(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d.update(automatic_bft_fallback=True))
    def test_unknown_concrete_work_profile_rejected(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d['work_profile'].update(concrete_profile_id='unregistered-profile'))
    def test_fake_qualified_primitive(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d['work_profile'].update(status='qualified'))
    def test_fake_public_model_efficacy(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d['implementation'].update(public_model_efficacy_measured=True))
    def test_legacy_appendix_cannot_return(self):
        path='docs/modules/M00_FOUNDATION_PROTOCOL_TECHNICAL_SPEC_V1.md'
        self.reject_text(path,lambda t:t+'\n## Retired PoCO implementation reference\nold engine\n')
    def test_missing_module_contract(self):
        self.reject_json('config/pon-nakamoto-v1.json',lambda d:d['module_targets'].pop())
    def test_broken_navigation(self):
        self.reject_text('README.md',lambda t:t+'\n[missing](docs/deleted-protocol.md)\n')
    def test_removed_decoder_requirement_cannot_return(self):
        self.reject_text('docs/modules/M01_CRYPTO_IDENTITY_TECHNICAL_SPEC_V1.md',lambda t:t+'\nVerifyHistoricalPoCO\n')
    def test_fault_harness_isolation_remains_explicit(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('RUST_TEST_THREADS: "1"','RUST_TEST_THREADS: "8"'))
    def test_job_env_cannot_use_unallocated_runner_context(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('    steps:', '    env:\n      BAD: ${{ runner.temp }}\n    steps:',1))
    def test_every_job_has_runner_stage_cargo_isolation(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('name: Set isolated Cargo paths after runner allocation','name: Removed isolation',1))
    def test_required_job_not_dropped(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('  rust-baseline:','  renamed-job:'))
    def test_no_persistent_runner_for_untrusted_pr(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('ubuntu-24.04','self-hosted'))
    def test_no_write_permission_for_untrusted_pr(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('contents: read','contents: write'))
    def test_no_checkout_credential_persistence(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('persist-credentials: false','persist-credentials: true'))
    def test_no_privileged_pr_event(self):
        self.reject_text('.github/workflows/trnm-required-baseline.yml',lambda t:t.replace('  pull_request:','  pull_request_target:'))

if __name__=='__main__':unittest.main(verbosity=2)
