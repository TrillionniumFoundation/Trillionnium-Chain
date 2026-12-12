"""Real shared Once contention/fork/syscalls against unchanged retained Rust."""
from pathlib import Path
import os
import json
import tempfile
import unittest
from hia.platform.worker_subreaper_shared.qualify import qualify, validate, MUTANT_NAMES
from hia.platform.worker_subreaper_shared import contract


class WorkerSharedSubreaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get('HIA_WORKER_SUBREAPER_SHARED_EVIDENCE')
        cls.output=(Path(selected)/'qualification' if selected else
                    Path(tempfile.mkdtemp(prefix='trnm-worker-shared-'))/'qualification')
        if not cls.output.is_absolute():raise ValueError('Shared Worker evidence requires a fresh absolute directory')
        cls.proof=qualify(cls.output)

    def test_actual_contended_once_has_one_initializer_and_independent_results(self):
        self.assertEqual(self.proof['status'],'PASS')
        self.assertEqual(len(self.proof['cases']),9)
        self.assertTrue(all(row['same_original_result'] for row in self.proof['cases']))
        for case in self.proof['cases']:
            native=case['native'];self.assertEqual(len(native['actual_set_pause']),1)
            self.assertTrue(all(row['observation']['set_attempts']==1 for phase in native['phases'] for row in phase['rows']))
            self.assertTrue(all(row['observation']['actual_once_waits']>=1 for row in native['phases'][0]['rows']))

    def test_cached_errno_property_recheck_fork_and_thread_local_failures(self):
        cases={row['name']:row for row in self.proof['cases']}
        failed=cases['failed-set']['native']['phases']
        self.assertTrue(all(row['observation']['cache']==2 for phase in failed for row in phase['rows']))
        disabled=cases['disabled-after-install']['native']['phases']
        self.assertEqual([phase['rows'][0]['observation']['stage'] for phase in disabled],[8,3,8])
        fork=cases['fork-after-complete']['native']
        self.assertEqual(fork['fork']['wait_status'],0)
        self.assertEqual(fork['phases'][1]['rows'][0]['observation']['stage'],3)
        self.assertTrue(self.proof['original']['original_once_lock_unchanged'])

    def test_normal_elf_c11_cxx17_and_actual_owned_release(self):
        self.assertEqual(len(self.proof['protocol']['rows']),14)
        self.assertEqual([row['name'] for row in self.proof['c_callers']['rows']],['c11','cxx17'])
        self.assertFalse(self.proof['runtime_host_business_proxy'])
        self.assertFalse(self.proof['whole_worker_native'])
        self.assertFalse(self.proof['rust_retired'])

    def test_full_readback_rejects_resealed_omissions_and_correlated_wrong_results(self):
        self.assertEqual(validate(self.output)['status'],'PASS')
        self.assertEqual([row['name'] for row in self.proof['readback_controls']['rows']],list(MUTANT_NAMES))
        self.assertTrue(self.proof['readback_controls']['baseline_unchanged'])

    def test_selected_libc_profile_keeps_both_exact_images_distinct(self):
        native=json.loads((self.output/'native/build.json').read_text())
        selected=self.proof['libc_profile']
        self.assertEqual(native['libc_profile'],selected)
        self.assertEqual(native['frozen_install']['libc_profile'],selected)
        self.assertEqual(self.proof['original']['libc_profile'],selected)
        self.assertEqual(set(native['profile_images']),set(contract.IMAGE_SHA256_BY_PROFILE))
        self.assertIn('platform/worker_subreaper_install/libc_profile.py',native['source_inputs'])
        for name,expected in contract.IMAGE_SHA256_BY_PROFILE.items():
            image=(self.output/'native'/(name+'.elf')).read_bytes()
            self.assertEqual(contract.digest(image),expected)
            contract.inspect_image(image,profile=name)
            other=next(key for key in contract.IMAGE_SHA256_BY_PROFILE if key!=name)
            with self.assertRaisesRegex(ValueError,'Complete shared native installation image differs'):
                contract.inspect_image(image,profile=other)
        with self.assertRaisesRegex(ValueError,'Unknown shared-install libc profile'):
            contract.inspect_image(image,profile='unreviewed')
        for case in self.proof['cases']:
            self.assertEqual(case['native']['libc_profile'],selected)
            self.assertEqual(case['original']['libc_profile'],selected)


if __name__=='__main__':unittest.main()
