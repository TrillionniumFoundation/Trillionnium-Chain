"""Independent integer products, real W1 and adversarial packing controls."""
import copy
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'formal/pon-nakamoto-v1'))
from contract_wire import canonical
from qualification.decentralized_learning_20261205.cell_relation_cost import packed_dense as packed
import useful_cell_multimodal_execution_v3 as execution
import work_oracle as work
from test_useful_cell_multimodal_execution_v3 import (
    audio_part, image_part, inputs_fixture, multimodal_model, state_fixture, text_part,
)


TARGET = bytes.fromhex('ff' * 32)
CONTEXT = 'ab' * 32


def operator(name, weight, inputs):
    # Independent dense integer oracle, before any block offsets/field encoding.
    rows, inner, columns = len(weight), len(weight[0]), len(inputs)
    output = [sum(weight[row][k] * inputs[col][k] for k in range(inner))
              for col in range(columns) for row in range(rows)]
    tensor = lambda shape, values: {'dtype': 'i64', 'shape': shape, 'values': values}
    return {'id': name,
            'weight': tensor([rows, inner], [v for row in weight for v in row]),
            'input': tensor([columns, inner], [v for row in inputs for v in row]),
            'output': tensor([columns, rows], output)}


class PackedDenseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.operations = [operator('left', [[2, -3], [5, 7]], [[11, -13], [17, 19]]),
                          operator('right', [[-23, 29, 31]], [[-37, 41, -43]])]
        cls.program = packed.current_identity()
        cls.raw = packed.prove(cls.operations, CONTEXT, TARGET, expected_program=cls.program)

    def verify(self, raw=None, operations=None, context=CONTEXT, target=TARGET, program=None):
        return packed.verify(self.operations if operations is None else operations,
                             context, target, self.raw if raw is None else raw,
                             expected_program=self.program if program is None else program)

    def test_real_w1_matches_independent_signed_products_and_no_authority(self):
        result = self.verify()
        self.assertEqual(result['operator_count'], 2)
        self.assertEqual(result['complete_w1_transcripts_verified'], 1)
        self.assertTrue(result['all_operator_outputs_and_cross_padding_checked'])
        for name in ('source_origin_authenticated', 'request_consumed', 'native_node_admission',
                     'work_security_qualified', 'model_quality_qualified', 'public_reward_eligible',
                     'production_qualified', 'original_mm3_relation_replaced'):
            self.assertIs(result[name], False, name)

    def test_context_program_target_and_expected_order_are_independent(self):
        for keyword in ({'context': 'cd' * 32}, {'target': bytes.fromhex('7f' * 32)},
                        {'operations': self.operations[::-1]}, {'operations': self.operations[:1]}):
            with self.subTest(keyword=tuple(keyword)), self.assertRaisesRegex(ValueError, 'PACK_STATEMENT'):
                self.verify(**keyword)
        changed = copy.deepcopy(self.program)
        changed['namespace'] += '-forged'
        with self.assertRaisesRegex(ValueError, 'PACK_PROGRAM'):
            self.verify(program=changed)

    def test_expected_program_numeric_aliases_are_not_canonical_identity(self):
        for field in ('width', 'max_operations', 'prime'):
            alias = copy.deepcopy(self.program)
            alias['parameters'][field] = float(alias['parameters'][field])
            self.assertEqual(alias, self.program)  # Python equality aliases numeric types.
            with self.subTest(field=field, operation='verify'):
                with self.assertRaisesRegex(ValueError, 'PACK_PROGRAM'):
                    self.verify(program=alias)
            with self.subTest(field=field, operation='prove'):
                with self.assertRaisesRegex(ValueError, 'PACK_PROGRAM'):
                    packed.prove(self.operations, CONTEXT, TARGET, expected_program=alias)

    def test_duplicate_omitted_and_changed_inputs_cannot_reuse_a_proof(self):
        with self.assertRaisesRegex(ValueError, 'PACK_OPERATOR_ID'):
            self.verify(operations=self.operations + [self.operations[0]])
        for side in ('weight', 'input', 'output'):
            changed = copy.deepcopy(self.operations)
            changed[0][side]['values'][0] += 1
            with self.subTest(side=side), self.assertRaisesRegex(ValueError, 'PACK_STATEMENT'):
                self.verify(operations=changed)

    def test_closed_schemas_canonical_bytes_and_counts(self):
        for name, change in (
            ('schema', lambda v: v.__setitem__('schema', 'pon-useful-cell-multimodal-int-v3/witness')),
            ('extra', lambda v: v.__setitem__('verified', True)),
            ('count', lambda v: v.__setitem__('tiles', [])),
            ('order', lambda v: v['tiles'][0].__setitem__('ordinal', True)),
            ('nonce', lambda v: v['tiles'][0].__setitem__('nonce', True)),
        ):
            value = json.loads(self.raw)
            change(value)
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify(raw=canonical(value))
        with self.assertRaisesRegex(ValueError, 'PACK_BUNDLE_CANONICAL'):
            self.verify(raw=self.raw + b'\n')
        with self.assertRaises(ValueError):
            self.verify(raw=b'{"schema":1,"schema":2}')
        with self.assertRaisesRegex(ValueError, 'PACK_BUNDLE_LIMIT'):
            self.verify(raw=b'x' * (packed.MAX_BUNDLE_BYTES + 1))

    def test_every_dimension_limit_is_applied_before_packing(self):
        for changed in ([], self.operations * 7):
            with self.assertRaisesRegex(ValueError, 'PACK_OPERATOR_COUNT'):
                packed._operations(changed)
        for dimension in (0, 65, True, -1):
            changed = copy.deepcopy(self.operations)
            changed[0]['weight']['shape'][0] = dimension
            with self.subTest(dimension=dimension), self.assertRaisesRegex(ValueError, 'PACK_TENSOR_SHAPE'):
                packed._operations(changed)
        for value in (True, 1.0, 1 << 63):
            changed = copy.deepcopy(self.operations)
            changed[0]['weight']['values'][0] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'PACK_TENSOR_VALUES'):
                packed._operations(changed)

    def test_row_inner_and_column_caps_have_distinct_boundaries(self):
        small = operator('small', [[1]], [[1]])
        for first in (operator('row', [[1] for _ in range(64)], [[1]]),
                      operator('inner', [[1] * 64], [[1] * 64]),
                      operator('column', [[1]], [[1] for _ in range(64)])):
            groups = packed._groups(packed._operations([first, small]))
            self.assertEqual(len(groups), 2)
        exact = [operator('a', [[1] * 32 for _ in range(32)], [[1] * 32 for _ in range(32)]),
                 operator('b', [[-1] * 32 for _ in range(32)], [[1] * 32 for _ in range(32)])]
        raw = packed.prove(exact, CONTEXT, TARGET, expected_program=self.program)
        self.assertEqual(self.verify(raw=raw, operations=exact)['complete_w1_transcripts_verified'], 1)

    def test_near_half_prime_signed_values_are_unique_and_over_bound_refuses(self):
        high = (work.Q - 1) // 2
        operations = [operator('positive', [[high]], [[1]]),
                      operator('negative', [[-high]], [[1]])]
        raw = packed.prove(operations, CONTEXT, TARGET, expected_program=self.program)
        self.assertTrue(self.verify(raw=raw, operations=operations)['component_valid'])
        with self.assertRaisesRegex(ValueError, 'PACK_SIGNED_BOUND'):
            packed._operations([operator('too_wide', [[high + 1]], [[1]])])
        wide = operator('wide_intermediate', [[(1 << 63) - 1]], [[2]])
        with self.assertRaisesRegex(ValueError, 'PACK_TENSOR_VALUES'):
            packed._operations([wide])
        # Keep the claimed output in the i64 grammar so the independently
        # computed input bound, rather than that earlier grammar, rejects it.
        wide['output']['values'] = [0]
        with self.assertRaisesRegex(ValueError, 'PACK_SIGNED_BOUND'):
            packed._operations([wide])
        wide['weight']['values'] = [-(1 << 63)]
        with self.assertRaisesRegex(ValueError, 'PACK_SIGNED_BOUND'):
            packed._operations([wide])

    def test_false_current_output_cannot_be_made_valid_by_proving_again(self):
        operations = copy.deepcopy(self.operations)
        operations[0]['output']['values'][0] += 1
        with self.assertRaisesRegex(ValueError, 'PACK_PRODUCT_MISMATCH'):
            packed.prove(operations, CONTEXT, TARGET, expected_program=self.program)

    def test_full_transcript_and_product_are_verified(self):
        original = json.loads(self.raw)
        for byte_index, expected in ((work.PROOF_BYTES - 1, 'TRANSCRIPT'),
                                     (4 + 8 * work.CELLS, 'PRODUCT')):
            altered = copy.deepcopy(original)
            raw = bytearray.fromhex(altered['tiles'][0]['proof_hex'])
            raw[byte_index] ^= 1
            altered['tiles'][0]['proof_hex'] = raw.hex()
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                self.verify(raw=canonical(altered))

    def test_real_proof_of_cross_block_input_is_rejected_before_claimed_outputs(self):
        operations, groups, statement, _ = packed._prepare(self.operations, CONTEXT, TARGET, self.program)
        tile = packed._tile(operations, groups[0])
        challenge = packed._challenge(statement, 0, tile, 0)
        # Keep every declared diagonal product, but introduce a nonzero unused
        # product at (0,63). This is a real valid W1 for WRONG expected inputs.
        tile['a'][63] = 1
        tile['b'][63 * work.N + 63] = 1
        forged = work.prove(challenge, tile['a'], tile['b'])
        _, product = work.verify(challenge, work.task_id(tile['a'], tile['b']), TARGET, forged)
        self.assertEqual(product[63], 1)
        value = json.loads(self.raw)
        value['tiles'][0]['proof_hex'] = forged.hex()
        with self.assertRaisesRegex(ValueError, 'PACK_INPUT_MATERIAL'):
            self.verify(raw=canonical(value))
        with self.assertRaisesRegex(ValueError, 'PACK_PRODUCT_PADDING'):
            packed._check_product(operations, groups[0], product)

    def test_cross_blocks_and_unused_rows_are_zero_without_masked_comparison(self):
        operations, groups, _, _ = packed._prepare(self.operations, CONTEXT, TARGET, self.program)
        proof = bytes.fromhex(json.loads(self.raw)['tiles'][0]['proof_hex'])
        original = list(struct.unpack('<' + 'I' * work.CELLS, proof[4 + 8 * work.CELLS:-32]))
        for slot in (2, 2 * work.N, 63, 63 * work.N, work.CELLS - 1):
            changed = list(original)
            self.assertEqual(changed[slot], 0)
            changed[slot] = 1
            with self.subTest(slot=slot), self.assertRaisesRegex(ValueError, 'PACK_PRODUCT_PADDING'):
                packed._check_product(operations, groups[0], changed)

    def test_one_and_four_row_real_mm3_keep_all_operators_and_complete_w1(self):
        model = multimodal_model()
        for count, expected_tiles in ((1, 2), (4, 4)):
            inputs = [inputs_fixture(text_part(), image_part(), audio_part(), identity=index + 1)[0]
                      for index in range(count)]
            replay = execution.execute(model, inputs, state_fixture(model), execution.default_policy(count))
            raw = packed.prove(replay['operations'], CONTEXT, TARGET, expected_program=self.program)
            observed = self.verify(raw=raw, operations=replay['operations'])
            self.assertEqual(observed['operator_count'], 12)
            self.assertEqual(observed['complete_w1_transcripts_verified'], expected_tiles)


if __name__ == '__main__':
    unittest.main()
