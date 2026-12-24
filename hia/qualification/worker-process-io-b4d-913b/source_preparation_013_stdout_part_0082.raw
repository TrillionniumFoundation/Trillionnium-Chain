"""Strict loaded-object v5 default RoPE projection, with original legacy contract."""
import copy
import unittest
import llm_runtime_pilot as runtime
import llm_runtime_v5_contract_candidate as candidate


class LoadedArchitectureV5Tests(unittest.TestCase):
    def setUp(self):
        self.legacy = dict(
            rope_theta=100000, rope_scaling=None, rope_interleaved=False,
            rms_norm_eps=0.00001, hidden_act='silu', attention_dropout=0.0,
            attention_bias=False, mlp_bias=False, tie_word_embeddings=True,
            num_hidden_layers=30, hidden_size=576, intermediate_size=1536,
            num_attention_heads=9, num_key_value_heads=3, vocab_size=49152,
            max_position_embeddings=8192,
        )
        self.v5 = {k: v for k, v in self.legacy.items() if k not in ('rope_theta', 'rope_scaling')}
        self.v5.update(rope_parameters=dict(rope_theta=100000, rope_type='default'), head_dim=64)

    def test_legacy_unmodified_and_exact_v5_projection(self):
        original = runtime.architecture(self.legacy)
        self.assertEqual(candidate.loaded_architecture(self.legacy), original)
        before = copy.deepcopy(self.v5)
        self.assertEqual(candidate.loaded_architecture(self.v5), original)
        self.assertEqual(self.v5, before)

    def test_unknown_scaling_partial_per_layer_and_mixed_forms_refuse(self):
        for rope in (
            {'rope_theta': 100000, 'rope_type': 'linear'},
            {'rope_theta': 100000, 'rope_type': 'default', 'factor': 2},
            {'rope_theta': 100000, 'rope_type': 'default', 'partial_rotary_factor': 0.5},
            {'rope_theta': 100000}, {'rope_type': 'default'}, {},
            {'full_attention': {'rope_theta': 100000, 'rope_type': 'default'}},
        ):
            with self.subTest(rope=rope), self.assertRaisesRegex(ValueError, 'RUNTIME_V5_ROPE_PROFILE'):
                candidate.loaded_architecture(dict(self.v5, rope_parameters=rope))
        for key, value in [('rope_theta', 100000), ('rope_scaling', None)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'RUNTIME_V5_ROPE_PROFILE'):
                candidate.loaded_architecture(dict(self.v5, **{key: value}))

    def test_head_dim_missing_or_mismatch_refuse(self):
        for value in (None, 63, 65, True, 64.0):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'RUNTIME_V5_HEAD_DIM'):
                candidate.loaded_architecture(dict(self.v5, head_dim=value))
        with self.assertRaisesRegex(ValueError, 'RUNTIME_V5_HEAD_DIM'):
            candidate.loaded_architecture(dict(self.v5, hidden_size=577))

    def test_legacy_numeric_and_interleaving_checks_still_enforced(self):
        for value in (False, 0, -1, float('inf'), float('nan')):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'RUNTIME_CONFIG_PROFILE'):
                candidate.loaded_architecture(dict(self.v5, rope_parameters=dict(rope_theta=value, rope_type='default')))
        with self.assertRaisesRegex(ValueError, 'RUNTIME_CONFIG_PROFILE'):
            candidate.loaded_architecture(dict(self.v5, rope_interleaved=True))
        different = candidate.loaded_architecture(dict(self.v5, rope_parameters=dict(rope_theta=200000, rope_type='default')))
        self.assertNotEqual(different, runtime.architecture(self.legacy))


if __name__ == '__main__':
    unittest.main()
