"""Adversarial controls for the independent block-parameter projection proof."""
from __future__ import annotations
import copy
import unittest
from .block_liveness import project, transform, verify_projection


LOAD_SOURCE = b'''hia-asm.v1 hepta.hia.program.v8 trnm_projection_trap_control_v1
fn f0(wire:readbuf,out:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(wire:readbuf,out:mutbuf,scratch:mutbuf)
  zero:usize = const() {"value":0}
  loaded:u8 = buffer.load(wire,zero)
  mark:u8 = const() {"value":90}
  _ = buffer.store(out,zero,mark)
  jump done(out,loaded)
block done(unread_buffer:mutbuf,unread_byte:u8)
  result:u32 = const() {"value":1}
  ret(result)
end
'''

DIV_SOURCE = b'''hia-asm.v1 hepta.hia.program.v8 trnm_projection_division_control_v1
fn f0(wire:readbuf,out:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(wire:readbuf,out:mutbuf,scratch:mutbuf)
  size:usize = buffer.len(wire)
  divisor:u64 = int.cast(size) {"mode":"wrap"}
  one:u64 = const() {"value":1}
  checked:u64 = int.div.checked(one,divisor)
  zero:usize = const() {"value":0}
  mark:u8 = const() {"value":90}
  _ = buffer.store(out,zero,mark)
  jump done(checked)
block done(unread_quotient:u64)
  result:u32 = const() {"value":1}
  ret(result)
end
'''

BRANCH_SOURCE = b'''hia-asm.v1 hepta.hia.program.v8 trnm_projection_branch_control_v1
fn f0(wire:readbuf,out:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(wire:readbuf,out:mutbuf,scratch:mutbuf)
  one:u32 = const() {"value":1}
  two:u32 = const() {"value":2}
  condition:bool = const() {"value":true}
  branch condition yes(one,two) no(two,one)
block yes(retained:u32,unread:u32)
  ret(retained)
block no(other:u32,unused:u32)
  ret(other)
end
'''


class BlockProjection(unittest.TestCase):
    def graph(self, raw):
        from hepta.hia_agent_assembly import assemble_program
        return assemble_program(raw).as_dict()

    def test_dead_edge_arguments_keep_memory_and_checked_definitions(self):
        for source in (LOAD_SOURCE, DIV_SOURCE):
            before = self.graph(source)
            encoded, receipt = transform(source)
            after = self.graph(encoded)
            self.assertEqual(receipt['core_admission'], 'PASS')
            self.assertGreater(receipt['removed_block_parameters'], 0)
            self.assertEqual(receipt['operations_removed'], 0)
            self.assertEqual(before['functions'][0]['blocks'][0]['ops'],
                             after['functions'][0]['blocks'][0]['ops'])

    def test_dropping_a_trapping_definition_is_refused(self):
        before = self.graph(LOAD_SOURCE); after, _ = project(before)
        del after['functions'][0]['blocks'][0]['ops'][1]
        with self.assertRaisesRegex(ValueError, 'Operation bytes/order'):
            verify_projection(before, after)

    def test_changing_a_write_or_its_evaluation_order_is_refused(self):
        before = self.graph(LOAD_SOURCE); good, _ = project(before)
        changed = copy.deepcopy(good)
        changed['functions'][0]['blocks'][0]['ops'][2]['attrs']['value'] = 91
        reordered = copy.deepcopy(good)
        operations = reordered['functions'][0]['blocks'][0]['ops']
        operations[1], operations[3] = operations[3], operations[1]
        for after in (changed, reordered):
            with self.assertRaisesRegex(ValueError, 'Operation bytes/order'):
                verify_projection(before, after)

    def test_discarding_a_read_parameter_is_refused(self):
        before = self.graph(BRANCH_SOURCE); after, _ = project(before)
        after['functions'][0]['blocks'][1]['params'] = []
        after['functions'][0]['blocks'][0]['term']['then']['args'] = []
        with self.assertRaisesRegex(ValueError, 'still read'):
            verify_projection(before, after)

    def test_reordering_retained_edge_arguments_is_refused(self):
        before = self.graph(BRANCH_SOURCE); after, _ = project(before)
        after['functions'][0]['blocks'][0]['term']['then']['args'] = ['two']
        with self.assertRaisesRegex(ValueError, 'retained edge argument changed'):
            verify_projection(before, after)

    def test_changing_condition_target_or_return_is_refused(self):
        before = self.graph(BRANCH_SOURCE); good, _ = project(before)
        changed_condition = copy.deepcopy(good)
        changed_condition['functions'][0]['blocks'][0]['term']['cond'] = 'one'
        changed_target = copy.deepcopy(good)
        changed_target['functions'][0]['blocks'][0]['term']['then']['target'] = 'no'
        changed_return = copy.deepcopy(good)
        changed_return['functions'][0]['blocks'][1]['term']['values'] = ['unread']
        for after in (changed_condition, changed_target, changed_return):
            with self.assertRaises(ValueError):
                verify_projection(before, after)

    def test_function_signature_and_effects_cannot_be_relaxed(self):
        before = self.graph(LOAD_SOURCE); good, _ = project(before)
        for field, value in [('returns', ['u64']), ('effects', ['read']),
                             ('params', []), ('entry', 'done')]:
            after = copy.deepcopy(good); after['functions'][0][field] = value
            with self.assertRaisesRegex(ValueError, 'Function ABI'):
                verify_projection(before, after)


if __name__ == '__main__':
    unittest.main()
