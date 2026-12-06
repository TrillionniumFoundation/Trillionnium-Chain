"""Controls for full MM3 replay surrounding the experimental packed component."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'formal/pon-nakamoto-v1'))
from contract_wire import canonical
from qualification.decentralized_learning_20261205.cell_relation_cost import compare_packing as comparison
from qualification.decentralized_learning_20261205.cell_relation_cost import packed_dense as packed
import useful_cell_multimodal_execution_v3 as execution
import useful_cell_multimodal_relation_v3 as relation
from test_useful_cell_multimodal_execution_v3 import (
    audio_part, image_part, inputs_fixture, multimodal_model, state_fixture,
    text_part, training_fixture,
)


class CompleteReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = multimodal_model()
        cls.inputs = inputs_fixture(text_part(), image_part(), audio_part())
        cls.before = state_fixture(cls.model)
        cls.policy = execution.default_policy(1)
        cls.policy['training'] = training_fixture('head_bias', denominator=32)
        parent = {'network': '31' * 32, 'parent_id': '32' * 32,
                  'parent_state_root': '33' * 32, 'block_height': 41,
                  'consensus_time_ms': 1500}
        identity = relation.current_identity()
        cls.raw = relation.freeze_contract(cls.model, cls.inputs, cls.before,
            policy=cls.policy, consumer='arithmetic-comparison-control', allowed_use='research/control',
            request_id='44' * 32, issued_at_ms=1000, deadline_ms=2000, parent_context=parent, target='ff' * 32)
        cls.expected = {'contract_id': relation.contract_id(cls.raw),
            'program_sha256': identity['program_sha256'], 'parameters_sha256': identity['parameters_sha256'],
            'before_state': copy.deepcopy(cls.before), 'consumer': 'arithmetic-comparison-control',
            'allowed_use': 'research/control', 'request_id': '44' * 32,
            'candidate_artifact': execution.artifact(cls.model),
            'inputs_sha256': hashlib.sha256(canonical(cls.inputs)).hexdigest(), 'parent_context': parent}
        cls.program = packed.current_identity()
        cls.proof = comparison.prove_packed(cls.raw, cls.model, cls.inputs, cls.before, cls.expected, cls.program)

    def verify(self, proof):
        return comparison.verify_packed(self.raw, self.before, proof, self.expected, self.program)

    def test_full_training_state_and_outputs_match_actual_direct_execution(self):
        checked = self.verify(self.proof)
        direct = execution.execute(self.model, self.inputs, self.before, self.policy)
        self.assertEqual(self.proof['after_state'], direct['after_state'])
        self.assertEqual(self.proof['after_model'], direct['after_model'])
        self.assertEqual(direct['after_model']['parameters']['head_bias'], [-1, 4, 0])
        self.assertTrue(checked['original_full_model_and_segments_replayed'])
        self.assertTrue(checked['training_step_replayed'])
        self.assertFalse(checked['public_reward_eligible'])

    def test_complete_state_model_output_and_segments_cannot_be_changed(self):
        for field in ('after_state', 'after_model', 'output', 'segments'):
            proof = copy.deepcopy(self.proof)
            if field == 'after_state':
                proof[field]['generation'] += 1
            elif field == 'after_model':
                proof[field]['parameters']['router'][0] += 1
            elif field == 'output':
                proof[field]['execution']['logits'][0][0] += 1
            else:
                witness = json.loads(proof['witness'])
                witness['segments'][-1]['outputs']['unexecuted'] = True
                proof['witness'] = canonical(witness)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'COMPARE_COMPLETE_MM3_REPLAY'):
                self.verify(proof)

    def test_source_input_binding_and_original_namespace_remain_separate(self):
        proof = copy.deepcopy(self.proof)
        witness = json.loads(proof['witness'])
        witness['model']['parameters']['base_up'][0] += 1
        proof['witness'] = canonical(witness)
        with self.assertRaisesRegex(ValueError, 'MM3_EXECUTED_CONTRACT_MISMATCH'):
            self.verify(proof)
        with self.assertRaisesRegex(ValueError, 'MM3_WITNESS_FIELDS'):
            relation.verify_historical_relation(self.raw, self.before, self.proof['output'],
                self.proof['after_state'], self.proof['witness'], expected=self.expected)


if __name__ == '__main__':
    unittest.main()
