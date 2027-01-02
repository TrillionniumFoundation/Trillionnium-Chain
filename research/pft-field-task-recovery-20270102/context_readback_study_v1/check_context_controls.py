"""Unchanged mathematical controls plus per-call context lifecycle checks."""
import importlib.util
import json
from pathlib import Path
import sys
import time
import unittest
import numpy as np

HERE=Path(__file__).resolve().parent
RESEARCH=HERE.parent
CHAIN=HERE.parents[2]
sys.path[:0]=[str(CHAIN/'scripts'),str(RESEARCH/'vector_readback_study_v1'),str(HERE)]
import pft_field_contract_v1 as contract
import vector_readback_v1 as original
import context_readback_v1 as context

spec=importlib.util.spec_from_file_location('frozen_context_fixture_source',RESEARCH/'vector_readback_study_v1/check_fixtures.py')
fixtures=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
counts={key:dict(attempted=0,accepted=0,refused=0) for key in ('scalar','original_vector','context')}
svd_count=0
original_svd=np.linalg.svd
original_scalar=fixtures.scalar.verify_result
decode_identity,validate_identity=contract.decode,contract.validate_task


def counted(reader,name,task,raw):
    counts[name]['attempted']+=1
    try:
        result=reader(task,raw)
    except ValueError:
        counts[name]['refused']+=1
        raise
    counts[name]['accepted']+=1
    return result


def compare_readers(task,raw):
    try:
        before=counted(original.verify_result_vector,'original_vector',task,raw)
    except ValueError as first:
        try:
            counted(context.verify_result_vector,'context',task,raw)
        except ValueError as second:
            if str(first)!=str(second):
                raise AssertionError('Different refusal code') from second
            raise first
        raise AssertionError('Context reader accepted an original-reader refusal')
    after=counted(context.verify_result_vector,'context',task,raw)
    if before['scientific_result']['metrics']!=after['scientific_result']['metrics']:
        raise AssertionError('Scientific metrics changed')
    if before['execution_accounting']!=after['execution_accounting']:
        raise AssertionError('Numerical operation accounting changed')
    return after


def counted_scalar(task,raw):
    return counted(original_scalar,'scalar',task,raw)


def counted_svd(*args,**kwargs):
    global svd_count
    svd_count+=1
    return original_svd(*args,**kwargs)


class ContextLifecycleTests(unittest.TestCase):
    def test_context_is_fresh_and_cleared_each_call(self):
        task=fixtures.bound('FieldEvaluate',fixtures.base(True))
        raw=fixtures.result(task)
        first=counted(context.verify_result_vector,'context',task,raw)
        self.assertIsNone(context._CALL_CONTEXT.get())
        second=counted(context.verify_result_vector,'context',task,raw)
        self.assertEqual(first['decoded_context_reuse'],second['decoded_context_reuse'])
        info=first['decoded_context_reuse']
        self.assertEqual((info['requested_decode_calls'],info['actual_json_parses'],info['post_validation_cache_hits']), (7,4,3))
        self.assertEqual(info['strict_validation_calls'],1)
        self.assertFalse(info['cross_request_cache'])
        self.assertIsNone(context._CALL_CONTEXT.get())

    def test_refusal_clears_context_and_preserves_public_modules(self):
        task=fixtures.bound('FieldEvaluate',fixtures.base())
        raw=fixtures.result(task)
        bad=contract.decode(raw)
        bad['native_payment']={'status':'paid'}
        with self.assertRaisesRegex(ValueError,'FIELDS'):
            counted(context.verify_result_vector,'context',task,contract.canonical(bad))
        self.assertIsNone(context._CALL_CONTEXT.get())
        report=counted(context.verify_result_vector,'context',task,raw)
        self.assertEqual(report['decoded_context_reuse']['actual_json_parses'],4)
        self.assertIs(contract.decode,decode_identity)
        self.assertIs(contract.validate_task,validate_identity)
        self.assertIsNone(context._CALL_CONTEXT.get())


if __name__=='__main__':
    fixtures.verify_result_vector=compare_readers
    fixtures.RESEARCH_SCHEMA=context.RESEARCH_SCHEMA
    fixtures.scalar.verify_result=counted_scalar
    np.linalg.svd=counted_svd
    started=time.perf_counter()
    try:
        suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(fixtures),
                                 unittest.defaultTestLoader.loadTestsFromTestCase(ContextLifecycleTests)])
        result=unittest.TextTestRunner(verbosity=2).run(suite)
    finally:
        fixtures.scalar.verify_result=original_scalar
        np.linalg.svd=original_svd
    receipt=dict(status='passed' if result.wasSuccessful() else 'failed',tests_run=result.testsRun,
        original_mathematical_groups=7,context_lifecycle_tests=2,readback_attempts=counts,
        svd_calls=svd_count,fit_calls=0,wall_seconds_excluding_imports=time.perf_counter()-started,
        public_contract_unchanged=contract.decode is decode_identity and contract.validate_task is validate_identity,
        real_data_accessed=False,model_selection_runs=0,additional_consensus_credit=0)
    with (HERE/'CONTROL_RESULT.json').open('x') as output:
        json.dump(receipt,output,sort_keys=True,indent=2)
        output.write('\n')
    print(json.dumps(receipt),flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
