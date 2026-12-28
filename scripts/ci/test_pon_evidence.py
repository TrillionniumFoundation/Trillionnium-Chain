#!/usr/bin/env python3
import hashlib,json,shutil,tempfile,unittest
from pathlib import Path
from check_pon_evidence import PUBLISHED, PUBLIC_PATH, validate, verify_projection
ROOT=Path(__file__).resolve().parents[2]
class EvidenceRejectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='pon-evidence-mutant-');self.e=Path(self.tmp.name)/'evidence';shutil.copytree(ROOT/'evidence/pon-v1',self.e)
    def tearDown(self):self.tmp.cleanup()
    def mutate(self,file,action):
        p=self.e/file;d=json.loads(p.read_text());action(d);p.write_text(json.dumps(d)+'\n')
        if file!='manifest.json':
            p=self.e/'manifest.json';m=json.loads(p.read_text());m['files'][file]=hashlib.sha256((self.e/file).read_bytes()).hexdigest();p.write_text(json.dumps(m)+'\n')
    def reject(self):
        with self.assertRaises(ValueError):validate(ROOT,self.e)
    def test_current_local_evidence(self):self.assertFalse(validate(ROOT,self.e)['independent_accepted'])
    def test_independent_acceptance_cannot_be_fabricated(self):self.mutate('manifest.json',lambda d:d.update(independent_accepted=True));self.reject()
    def test_failed_experiment_cannot_be_omitted(self):self.mutate('manifest.json',lambda d:d['files'].pop('exploratory-failure/report.json'));self.reject()
    def test_raw_artifact_cannot_be_swapped(self):
        with(self.e/'artifacts/model.json').open('ab')as f:f.write(b' ')
        self.reject()
    def test_future_window_claim_rejected_even_after_rehash(self):self.mutate('summary.json',lambda d:d['model'].update(future_window_accepted=True));self.reject()
    def test_best_expert_control_cannot_be_hidden(self):self.mutate('summary.json',lambda d:d['model'].update(best_single_correct=0));self.reject()
    def test_skipped_campaign_cannot_be_a_pass(self):self.mutate('campaign.json',lambda d:d['commands'].pop());self.reject()
    def test_source_digest_cannot_be_stale(self):self.mutate('manifest.json',lambda d:d['source_files_sha256'].update({'formal/pon-nakamoto-v1/ledger.py':'0'*64}));self.reject()
    def test_evidence_path_cannot_escape(self):self.mutate('manifest.json',lambda d:d['files'].update({'../outside':'0'*64}));self.reject()
    def test_dual_binding_includes_all_replacements(self):
        r = validate(ROOT, self.e)
        self.assertEqual((r['evidence_files'], r['source_bindings']), (43, 704))
        self.assertEqual((r['redacted_files'], r['redacted_paths']), (6, 289))
        self.assertFalse(r['production_activation'])
        self.assertFalse(r['matches_current_source'])

    def test_every_published_file_is_pinned(self):
        for name in PUBLISHED:
            with self.subTest(name=name):
                target = self.e / name
                data = target.read_bytes()
                test = PUBLIC_PATH.sub(b'/redacted/host-path-99999999', data, count=1)
                self.assertNotEqual(data, test)
                target.write_bytes(test)
                self.reject()
                target.write_bytes(data)

    def test_projection_preserves_every_non_path_byte(self):
        name = 'campaign-logs/native-probes.log'
        published = (self.e / name).read_bytes()
        sample = PUBLIC_PATH.sub(b'/home/example/input', published)
        self.assertEqual(verify_projection(name, sample, published), 1)
        for altered in (sample + b' ', sample.replace(b'/home/', b'/other/'), published):
            with self.assertRaises(ValueError):
                verify_projection(name, altered, published)
        with self.assertRaises(ValueError):
            verify_projection(name, sample, sample)

    def test_cannot_rebind_manifest_to_public_digest(self):
        self.mutate('manifest.json', lambda d: d['files'].update(PUBLISHED))
        self.reject()

    def test_source_omission_cannot_shortcut_historical_checks(self):
        self.mutate('manifest.json', lambda d: d['source_files_sha256'].clear())
        self.reject()

    def test_missing_archive_is_not_accepted(self):
        with self.assertRaises(ValueError):
            validate(Path(self.tmp.name), self.e)

    def test_missing_log_entry_cannot_hide_behind_mandatory_files(self):
        self.mutate('manifest.json', lambda d: d['files'].pop('campaign-logs/native-probes.log'))
        self.reject()

if __name__=='__main__':unittest.main(verbosity=2)
