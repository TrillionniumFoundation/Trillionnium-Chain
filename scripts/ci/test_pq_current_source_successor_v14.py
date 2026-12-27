"""Source identity fixtures confer no qualification."""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch
import check_pq_current_source_successor_v14 as s
ROOT=Path(__file__).resolve().parents[2]


class FrozenScopeRefusalTests(unittest.TestCase):
    def test_unfrozen_roster_is_always_refused(self):
        with patch.object(s, 'CURRENT_DELTA_PATHS', None):
            with self.assertRaisesRegex(s.SuccessorError, 'source binding is not frozen'):
                s.require_frozen_scope()

    def test_unfrozen_donors_are_always_refused(self):
        with patch.object(s, 'EXACT_DONOR_CURRENT_BLOBS', None):
            with self.assertRaisesRegex(s.SuccessorError, 'source binding is not frozen'):
                s.require_frozen_scope()

    def test_unfrozen_count_is_always_refused(self):
        with patch.object(s, 'MAX_ADVANCEMENTS', None):
            with self.assertRaisesRegex(s.SuccessorError, 'source binding is not frozen'):
                s.require_frozen_scope()


def fixture():
    s.require_frozen_scope()
    predecessor=s.strict_json((ROOT/s.original.REL_MANIFEST).read_bytes())
    raw=[]
    for number in range(2,13):
        module=getattr(s,'v'+str(number))
        raw.extend(((ROOT/module.MANIFEST).read_bytes(),(ROOT/module.REVIEW_LEDGER).read_bytes()))
    prior=s.strict_json(raw[-2])
    manifest,review=deepcopy(prior),s.strict_json(raw[-1])
    manifest['schema']=s.SCHEMA;manifest['previous_v12']=deepcopy(s.PREVIOUS_V12)
    review['schema']=s.REVIEW_SCHEMA
    for value in (manifest,review):
        value['reviewed_source_commit']='1'*40;value['reviewed_source_tree']='2'*40
    receipt={'kind':'manual-static-delta-review','scope':'Synthetic V14 publication metadata fixture',
             'tested_source_commit':None,'log_sha256':None,
             'observation':'Fixture uses frozen public V12 metadata and the exact finite current source blobs.',
             'limitations':'This fixture is not a Git checkpoint, native execution or qualification.'}
    receipt_id=s.sha(s.canonical(receipt));review['receipt_index'][receipt_id]=receipt
    for path in sorted(s.CURRENT_DELTA_PATHS):
        oid=s.original._git_blob((ROOT/path).read_bytes());old=predecessor['pinned_blobs'].get(path)
        row={'path':path,'old_blob':old,'new_blob':oid,'origin_commit':'1'*40,
             'source_diff_sha256':'3'*64,'review_scope':'current-source-identity-and-bounded-review',
             'review_notes':'Synthetic source identity fixture; this does not establish execution acceptance.',
             'validation_receipts':[{'scope':receipt['scope'],'sha256':receipt_id}]}
        review['rows'][path]=row
        category='source_advancements' if path in predecessor['pinned_blobs'] else 'new_coverage_paths'
        manifest[category][path]={'old_blob':old,'new_blob':oid,'review_row_sha256':s.sha(s.canonical(row))}
    used={item['sha256'] for row in review['rows'].values() for item in row['validation_receipts']}
    review['receipt_index']={k:v for k,v in review['receipt_index'].items() if k in used}
    manifest['review_ledger_sha256']=s.sha(s.canonical(review))
    manifest['current_delta_sha256']=s.sha(s.canonical(s.delta_map(prior,manifest)))
    return predecessor,raw,prior,manifest,review


class CurrentV14Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=fixture()
    def setUp(self):
        self.predecessor,self.raw,self.prior,self.m,self.r=deepcopy(self.base)
        self.expected=self.m['current_delta_sha256']
    def checked(self):
        return s.validate_successor(self.predecessor,*self.raw,self.m,self.r,self.expected)
    def refuse(self,reason):
        with self.assertRaisesRegex(s.SuccessorError,reason):self.checked()
    def binding(self,path):
        category='source_advancements' if path in self.m['source_advancements'] else 'new_coverage_paths'
        return self.m[category][path]
    def rebind(self,path,oid):
        self.r['rows'][path]['new_blob']=oid;self.binding(path)['new_blob']=oid
        self.binding(path)['review_row_sha256']=s.sha(s.canonical(self.r['rows'][path]))
    def rehash(self):
        self.expected=s.sha(s.canonical(s.delta_map(self.prior,self.m)))
        self.m['current_delta_sha256']=self.expected
    def replace_new(self,path,replacement):
        pin=self.m['new_coverage_paths'].pop(path);row=self.r['rows'].pop(path)
        row['path']=replacement;pin['review_row_sha256']=s.sha(s.canonical(row))
        self.m['new_coverage_paths'][replacement]=pin;self.r['rows'][replacement]=row

    def test_finite_fixture_preserves_history_and_false_qualification(self):
        effective=self.checked()
        self.assertEqual(len(s.path_blob_roster(self.m)),s.MAX_ADVANCEMENTS)
        self.assertEqual(set(s.delta_map(self.prior,self.m)),s.CURRENT_DELTA_PATHS)
        self.assertGreater(len(s.CURRENT_DELTA_PATHS),4)
        self.assertEqual(s.v12.MAX_ADVANCEMENTS,650)
        self.assertTrue(all(v is False for v in self.m['qualification'].values()))
        self.assertEqual(s.v11.MAX_ADVANCEMENTS,645);self.assertEqual(s.v10.MAX_ADVANCEMENTS,642)
        self.assertTrue(all(effective['pinned_blobs'][p]==oid for p,oid in self.predecessor['pinned_blobs'].items()
                            if p.startswith(('formal/','qualification/','evidence/'))))

    def test_each_previous_raw_manifest_and_review_is_immutable(self):
        for i in range(22):
            with self.subTest(index=i):
                self.setUp();self.raw[i]+=b' '
                self.refuse('previous v'+str(2+i//2)+' frozen')
    def test_previous_v12_envelope_cannot_be_rebound(self):
        self.m['previous_v12']['exact_entry_count']+=1
        self.refuse('previous frozen envelope identity differs')
    def test_qualification_cannot_be_promoted(self):
        for key in self.m['qualification']:
            with self.subTest(key=key):
                self.setUp();self.m['qualification'][key]=True
                self.refuse('qualification promotion')
    def test_missing_source_path_refused(self):
        del self.m['new_coverage_paths']['trillionnium/crates/trnm-control-plane/README.md'];del self.r['rows']['trillionnium/crates/trnm-control-plane/README.md']
        self.refuse('invalid successor path roster')
    def test_unknown_document_cannot_replace_audit(self):
        self.replace_new('trillionnium/crates/trnm-control-plane/README.md','UNREVIEWED.md');self.rehash()
        self.refuse('incomplete exact new-only reviewed source group|non-current-source/evidence advancement refused')
    def test_readme_exact_donor_cannot_change(self):
        self.rebind('trillionnium/crates/trnm-control-plane/README.md','f'*40);self.rehash()
        self.refuse('explicit current donor blob differs')
    def test_source_donor_cannot_change_after_rehash(self):
        path='trillionnium/crates/trnm-oracle/src/lib.rs'
        self.rebind(path,'f'*40);self.rehash();self.refuse('explicit current donor blob differs')
    def test_extra_source_cannot_replace_checker_at_same_count(self):
        self.replace_new('scripts/ci/test_pq_current_source_successor_v14.py','scripts/ci/unreviewed.py')
        self.rehash();self.refuse('partial, extra, or substituted current v14 delta roster')
    def test_self_source_rebind_requires_external_delta_digest(self):
        self.rebind('scripts/ci/check_pq_current_source_successor_v14.py','f'*40)
        self.refuse('exact current v14 path/blob delta differs')
    def test_stale_external_delta_digest_refused(self):
        self.expected='f'*64;self.refuse('external exact current v14 delta identity differs')

    def test_review_row_tamper_refused(self):
        self.r['rows']['trillionnium/crates/trnm-control-plane/README.md']['review_notes']+=' Undeclared mutation.'
        self.refuse('review row not bound')
    def test_unchanged_prior_row_cannot_be_rebound(self):
        path=next(p for p in s.path_blob_roster(self.prior) if p not in s.CURRENT_DELTA_PATHS)
        self.r['rows'][path]['review_notes']+=' Undeclared mutation.'
        self.binding(path)['review_row_sha256']=s.sha(s.canonical(self.r['rows'][path]))
        self.refuse('unchanged prior v12 review row substituted')
    def test_receipt_content_identity_refused(self):
        key=next(iter(self.r['receipt_index']))
        self.r['receipt_index'][key]['observation']+=' Undeclared mutation.'
        self.refuse('receipt contents differ from bound identity')
    def test_unbound_receipt_refused(self):
        row=self.r['rows']['trillionnium/crates/trnm-control-plane/README.md'];row['validation_receipts'][0]['sha256']='f'*64
        self.binding('trillionnium/crates/trnm-control-plane/README.md')['review_row_sha256']=s.sha(s.canonical(row))
        self.refuse('unbound or mismatched validation receipt')
    def test_previous_v12_roster_cannot_be_dropped(self):
        path=next(p for p in self.prior['new_coverage_paths'] if p.startswith('scripts/') and p not in s.CURRENT_DELTA_PATHS)
        self.replace_new(path,'scripts/ci/old_replacement.py')
        self.refuse('previous v12 reviewed path omitted')

    def test_v14_requires_public_v12_without_a_v13_envelope(self):
        self.assertEqual(s.PREVIOUS_V12['commit'], '7036395693dc3d8512d6fe15b41281c0254c8afe')
        self.assertEqual({key for key in self.m if key.startswith('previous_v')},
                         {'previous_v'+str(version) for version in range(2, 13)})
        self.m['previous_v13'] = deepcopy(s.PREVIOUS_V12)
        self.refuse('invalid fields: successor')

    def test_guard_and_checker_use_the_same_independent_scope(self):
        import project_boundary as boundary
        self.assertEqual(s.PREVIOUS_V12, boundary.PQ_V14_PREVIOUS)
        self.assertEqual(s.CURRENT_DELTA_PATHS, boundary.PQ_V14_DELTA_PATHS)
        self.assertEqual(s.EXACT_DONOR_CURRENT_BLOBS, boundary.PQ_V14_EXACT_SOURCE_BLOBS)
        self.assertEqual(s.SELF_BOUND_SOURCE_PATHS, boundary.PQ_V14_SELF_SOURCE_PATHS)
        self.assertEqual(s.MAX_ADVANCEMENTS, boundary.PQ_V14_ENTRY_COUNT)

    def test_frozen_source_scope_excludes_metadata_and_historical_paths(self):
        for path in (s.MANIFEST, s.REVIEW_LEDGER, 'evidence/unreviewed.json'):
            with self.subTest(path=path), patch.object(
                    s, 'CURRENT_DELTA_PATHS', s.CURRENT_DELTA_PATHS | {path}):
                with self.assertRaisesRegex(s.SuccessorError, 'frozen source scope is inconsistent'):
                    s.require_frozen_scope()

    def test_previous_v12_bound_cannot_be_redefined(self):
        with patch.object(s.v12, 'MAX_ADVANCEMENTS', 651):
            self.refuse('previous v12 original exact bound changed')

    def test_metadata_validation_never_executes_original_private_validator(self):
        with patch.object(s.original, '_check_manifest', side_effect=AssertionError(
                'private historical validator must not execute in metadata tests')):
            self.checked()


if __name__=='__main__':unittest.main()
