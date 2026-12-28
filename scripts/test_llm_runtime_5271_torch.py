"""Actual current CPU entry with local tiny data; no pretrained campaign.

Only fixed model declaration sizes/pins are substituted by synthetic fixture data.
The capture, ordinary loader, binding, model operators and journal are real.
The tiny family remains refused by the original full-model target contract.
"""
import copy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import llm_base_material_5271_v4 as base
import llm_runtime_pilot as runtime
import llm_runtime_trial_ledger as ledger
from test_llm_base_material_5271_v4_torch import tiny_material


class ActualCurrentCpuEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime.establish_cpu_offline_policy()
        cls.imports = runtime.runtime_import(runtime.experiment_plan({}, threads=1))
        cls.torch = cls.imports[0]

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='trnm-5271-ordinary-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.materials = self.root / 'materials'; self.materials.mkdir()
        self.pins, self.manifest, self.config = tiny_material(self.materials)
        self.plan = runtime.experiment_plan(self.manifest, threads=1)
        self.shapes = base.architecture_shapes(runtime.architecture(self.config))
        self.count = sum(math.prod(shape) for shape in self.shapes.values())

    def load(self, plan=None):
        with patch.multiple(runtime, PUBLIC_FILES=self.pins,
                            WEIGHT_SHA=self.pins['model.safetensors'][1],
                            MODEL_PARAMETER_COUNT=self.count, MODEL_VOCABULARY_SIZE=32):
            return runtime.load_model(self.materials, plan or self.plan, self.imports)

    def test_ordinary_capture_load_forward_binding_and_journal_share_current_profile(self):
        model, tokenizer, shapes, inventory = self.load()
        binding = model._trnm_base_material_5271_v4
        self.assertIs(tokenizer._trnm_base_material_5271_v4, binding)
        self.assertEqual(binding.profile, self.plan['model_runtime']['profile'])
        self.assertEqual(binding.lock_sha256, self.plan['model_runtime']['lock_sha256'])
        self.assertEqual(shapes, self.shapes)
        self.assertEqual(set(inventory), set(shapes))
        ids = self.torch.tensor([[3, 4, 5, 3, 2]], dtype=self.torch.int64)
        with self.torch.inference_mode():
            logits = model(input_ids=ids, attention_mask=self.torch.ones_like(ids), use_cache=False).logits
        self.assertEqual(tuple(logits.shape), (1, 5, 32))
        self.assertTrue(bool(self.torch.isfinite(logits).all()))
        config, index = base.readback_inventory(model, tokenizer, shapes, self.manifest)
        self.assertEqual(config, self.config)
        self.assertEqual(sum(math.prod(item['shape']) for item in index.values()), self.count)
        initial = ledger.initialize(self.root / 'journal.sqlite3', 1)
        trial = 'cd' * 32
        registered = runtime.registered_plan(self.plan, initial['policy_id'], trial)
        owner = ledger.TrialLedger(self.root / 'journal.sqlite3', initial['policy_id'])
        owner.reserve(registered, trial, initial['checkpoint'], 'synthetic-tensor-no-campaign')
        state = owner.inspect()
        retained = state['attempts'][trial]['reservation']['plan']
        self.assertEqual(retained['model_runtime'], self.plan['model_runtime'])
        self.assertEqual(retained['snapshot'], runtime.identity(self.manifest))
        self.assertEqual(state['attempts'][trial]['state'], 'reserved')
        self.assertTrue(all(retained[name] is False for name in runtime.QUALIFICATIONS))

    def test_actual_contract_entry_binds_current_profile_and_refuses_tiny_family(self):
        model, tokenizer, shapes, _ = self.load()
        with self.assertRaisesRegex(ValueError, 'RUNTIME_FAMILY_ARCHITECTURE'):
            runtime.make_contract(model, tokenizer, shapes, self.materials, self.manifest, self.plan)
        wrong = copy.deepcopy(self.plan); wrong['model_runtime']['profile'] = 'retired-v3'
        with self.assertRaisesRegex(ValueError, 'RUNTIME5271_PLAN_PROFILE'):
            runtime.make_contract(model, tokenizer, shapes, self.materials, self.manifest, wrong)

    def test_wrong_plan_refuses_before_any_material_capture(self):
        wrong = copy.deepcopy(self.plan); wrong['model_runtime']['lock_sha256'] = 'ee' * 32
        with patch.object(base, 'capture', side_effect=AssertionError('capture reached')), \
                self.assertRaisesRegex(ValueError, 'RUNTIME5271_PLAN_PROFILE'):
            self.load(wrong)

    def test_local_tiny_gpt2_safetensors_roundtrip_is_exact_and_offline(self):
        # Dependency compatibility only: GPT2 is not the admitted Llama family.
        from transformers import GPT2Config, GPT2LMHeadModel
        torch = self.torch
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(23)
            config = GPT2Config(vocab_size=32, n_positions=32,
                n_embd=8, n_layer=1, n_head=2, resid_pdrop=0, embd_pdrop=0,
                attn_pdrop=0, bos_token_id=1, eos_token_id=2, pad_token_id=2)
            # A serialization comparison must use the same numerical backend.
            # The retained v2 failure compared default sdpa against eager.
            config._attn_implementation = 'eager'
            model = GPT2LMHeadModel(config)
        model.eval()
        path = self.root / 'synthetic-gpt2'
        ids = torch.tensor([[3, 4, 5, 2]], dtype=torch.int64)
        with patch('socket.socket.connect', side_effect=AssertionError('network called')):
            model.save_pretrained(path, safe_serialization=True)
            restored = GPT2LMHeadModel.from_pretrained(path, local_files_only=True,
                trust_remote_code=False, dtype=torch.float32, attn_implementation='eager',
                use_kernels=False)
            restored.eval()
            self.assertEqual(model.config._attn_implementation, 'eager')
            self.assertEqual(restored.config._attn_implementation, 'eager')
            original_state, restored_state = model.state_dict(), restored.state_dict()
            self.assertEqual(set(original_state), set(restored_state))
            for name, tensor in original_state.items():
                self.assertTrue(torch.equal(tensor, restored_state[name]), name)
            with torch.inference_mode():
                expected = model(input_ids=ids, attention_mask=torch.ones_like(ids),
                                 use_cache=False).logits
                actual = restored(input_ids=ids, attention_mask=torch.ones_like(ids),
                                  use_cache=False).logits
        self.assertTrue((path / 'model.safetensors').is_file())
        self.assertEqual(list(path.glob('*.bin')), [])
        self.assertTrue(bool(torch.isfinite(actual).all()))
        self.assertTrue(torch.equal(expected, actual))
        self.assertFalse(hasattr(restored, '_trnm_base_material_5271_v4'))

    def test_cli_sets_offline_policy_in_fresh_subprocess_before_actual_imports(self):
        script = Path(runtime.__file__).resolve()
        for starting_policy in ({}, {'USE_HUB_KERNELS': '1', 'HF_HUB_OFFLINE': '0',
                                    'TRANSFORMERS_OFFLINE': '0'}):
            environment = dict(os.environ, HF_HOME=str(self.root / 'unused-hub-cache'))
            for key in (*runtime.CPU_OFFLINE_POLICY, 'PYTHONPATH', 'PYTHONHOME'):
                environment.pop(key, None)
            environment.update(starting_policy)
            result = subprocess.run([sys.executable, '-B', '-s', str(script), 'cpu-runtime-check'],
                                    capture_output=True, text=True, env=environment, timeout=45)
            self.assertEqual(result.returncode, 0, result.stderr)
            observed = json.loads(result.stdout)
            self.assertEqual(observed['offline_policy'], runtime.CPU_OFFLINE_POLICY)
            self.assertEqual(observed['profile'], self.plan['model_runtime'])
            self.assertFalse(observed['model_execution_performed'])
            self.assertFalse(observed['model_qualification'])
            self.assertFalse(observed['production_activation'])


if __name__ == '__main__':
    unittest.main()
