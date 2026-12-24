#!/usr/bin/env python3
"""Exact W1 V3 lock transition controls, never cryptographic qualification."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import w1_lifetime_current_observation_v3 as current
import w1_lifetime_historical_store_fixture as historical_store
import w1_lifetime_current_observation_v5 as v5_historical


class CurrentLockTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # V3 is a frozen historical source observation. Do not repin the
        # reader or its contract when the physical checkout moves to V4.
        cls.fixture_temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.fixture_temporary.cleanup)
        cls.fixture = Path(cls.fixture_temporary.name)
        prior = current.prior_reader(ROOT)
        contract = json.loads((ROOT / prior.CONTRACT).read_bytes())
        older = ROOT / 'tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock'
        original = older.read_bytes()
        if current.identity(original) != current.CURRENT_ID:
            raise ValueError('exact V3 historical lock fixture differs')
        for relative in [current.PRIOR, current.TRANSITION, current.OLD,
                         prior.LEGACY, prior.CONTRACT, *(row['path'] for row in contract['sources'])]:
            target = cls.fixture / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if relative == historical_store.PATH:
                target.write_bytes(historical_store.read(ROOT, prior.read_regular))
            elif relative == v5_historical.CRYPTO_CARGO:
                target.write_bytes(v5_historical.historical_crypto(ROOT, prior.read_regular))
            else:
                shutil.copyfile(older if relative == current.LOCK else ROOT / relative, target)
        cls.prior, cls.legacy, cls.contract, cls.sources, cls.pins, cls.transition = current.load(cls.fixture)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for relative in [current.PRIOR, current.TRANSITION, current.OLD,
                         self.prior.LEGACY, self.prior.CONTRACT, *self.sources]:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.fixture / relative, target)

    def test_exact_current_source_and_all_unchanged_v2_pins(self):
        result = current.report(self.root)
        self.assertEqual(result['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION3')
        self.assertEqual(result['status'], 'CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD')
        self.assertEqual(len(self.sources), 20)
        actual = {x['path']: x for x in result['selected_source_survey']['sources']}
        for path, raw in self.sources.items():
            self.assertEqual(actual[path]['sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(int(actual[path]['bytes']), len(raw))
        self.assertEqual(actual[current.LOCK]['sha256'], current.CURRENT_ID['sha256'])
        self.assertEqual(result['current_lock_transition'], self.transition)
        self.assertIs(result['current_lock_transition']['prior_observation_is_current_acceptance'], False)
        self.assertEqual(result['current_source_transition'], self.prior.STORE_SOURCE_TRANSITION)
        self.assertEqual(result['lock_transition_contract'], {'path':current.TRANSITION,'sha256':current.TRANSITION_SHA})
        self.assertEqual(result['qualification'], current.QUALIFICATION)
        self.assertTrue(all(value is False or value is None for value in result['qualification'].values()))
        self.assertIsNone(result['lifetime_ledger']['conditional_union']['project_total_error_upper'])
        self.assertFalse(result['selected_source_survey']['whole_repository_build_or_behavior_verified'])

    def test_old_v2_reader_refuses_current_and_exact_old_fixture_still_observes(self):
        with self.assertRaisesRegex(ValueError, 'oversized source'):
            self.prior.load(self.root)
        (self.root / current.LOCK).write_bytes((self.root / current.OLD).read_bytes())
        legacy, contract, sources, pins = self.prior.load(self.root)
        old = self.prior.report(self.root)
        self.assertEqual(old['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION2')
        self.assertEqual(pins[current.LOCK], current.OLD_ID['sha256'])
        self.assertEqual(set(sources), set(self.sources))
        for path in sources:
            if path != current.LOCK:
                self.assertEqual(sources[path], self.sources[path])
                self.assertEqual(pins[path], self.pins[path])
        with self.assertRaisesRegex(ValueError, 'current V3 lock identity differs'):
            current.report(self.root)

    def test_ledger_arithmetic_and_qualification_unchanged(self):
        raw = self.legacy.template()
        result = current.report(self.root, raw)
        self.assertEqual(result['lifetime_ledger'], self.legacy.serializable(self.legacy.evaluate(raw)))
        self.assertEqual(result['counterexamples'], self.legacy.serializable(self.legacy.counterexamples()))
        raw['whole_chain_post_quantum_qualified'] = True
        with self.assertRaises(ValueError):
            current.report(self.root, raw)

    def test_current_and_old_lock_mutations_refused(self):
        for relative in (current.LOCK, current.OLD):
            path = self.root / relative
            original = path.read_bytes()
            for bad in (original + b'\n', bytes([original[0] ^ 1]) + original[1:]):
                with self.subTest(relative=relative), self.assertRaises(ValueError):
                    path.write_bytes(bad)
                    current.report(self.root)
            path.write_bytes(original)

    def test_transition_and_prior_reader_mutations_or_laundering_refused(self):
        path = self.root / current.TRANSITION
        prior = self.root / current.PRIOR
        map_raw, prior_raw = path.read_bytes(), prior.read_bytes()
        for target, raw in ((path, map_raw), (prior, prior_raw)):
            target.write_bytes(raw+b'\n')
            with self.subTest(target=target), self.assertRaises(ValueError):
                current.report(self.root)
            target.write_bytes(raw)
        lock = self.root / current.LOCK
        lock.write_bytes(lock.read_bytes()+b'\n')
        fake = json.loads(map_raw)
        fake['current'].update(current.identity(lock.read_bytes()))
        path.write_text(json.dumps(fake,sort_keys=True,indent=2)+'\n')
        with self.assertRaisesRegex(ValueError,'unreviewed lock transition'):
            current.report(self.root)

    def test_other_source_old_map_and_symlink_refusals(self):
        for relative in (self.prior.CONTRACT, self.prior.LEGACY, self.prior.CHANGED[0]):
            path=self.root/relative;original=path.read_bytes()
            path.write_bytes(original+b'\n')
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                current.report(self.root)
            path.write_bytes(original)
        path=self.root/current.LOCK
        path.unlink();path.symlink_to(ROOT/current.LOCK)
        with self.assertRaises(OSError):
            current.report(self.root)

    def test_cli_refuses_old_current_substitution_without_success_report(self):
        command=[sys.executable,str(ROOT/'scripts/w1_lifetime_current_observation_v3.py'),'--root',str(self.root)]
        ok=subprocess.run(command,capture_output=True,text=True,timeout=30)
        self.assertEqual(ok.returncode,0,ok.stderr)
        self.assertEqual(json.loads(ok.stdout)['schema'],current.SCHEMA)
        (self.root/current.LOCK).write_bytes((self.root/current.OLD).read_bytes())
        refusal=subprocess.run(command,capture_output=True,text=True,timeout=30)
        self.assertEqual(refusal.returncode,2,refusal.stderr)
        self.assertEqual(refusal.stdout,'')
        self.assertEqual(json.loads(refusal.stderr)['qualification'],current.QUALIFICATION)


if __name__=='__main__':
    unittest.main()
