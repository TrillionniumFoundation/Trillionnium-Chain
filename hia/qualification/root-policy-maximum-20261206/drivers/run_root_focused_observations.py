"""Explicitly scoped fresh positive RootV3 developer observations.

This driver never calls any complete qualification main, captured-input replay,
negative corpus, tracing, syscall instrumentation, or physical-control helper.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys
import time
import traceback

from hia.platform.root_v3.build import Build, compose, digest, identity
from hia.platform.root_v3.original import Original
from hia.platform.root_v3.qualify import need, save
from hia.platform.root_v3.qualify_policy import policy_functional_cases
from hia.platform.root_v3.verify import compare_streams

parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
output=args.output.absolute();output.mkdir(mode=0o700)
helper=Path(__file__).with_name('root_maximum_normal_functional.py')
aux_paths=(Path(__file__).resolve(),helper.resolve())
aux={str(p):identity(p.read_bytes()) for p in aux_paths}
maximum_functional_cases=runpy.run_path(str(helper))['maximum_functional_cases']
started=time.monotonic_ns()
report={'schema':'trnm.hia.root-v3-focused-positive.v1','status':'RUNNING','failure':None,
 'scope':'fresh-positive-functional-only','full_qualification_status':'NOT_RUN',
 'physical_control_status':'NOT_RUN','negative_corpus_executed':False,
 'retained_input_replay_executed':False,'trace_or_syscall_instrumentation':False,
 'argv':sys.argv,'auxiliary_sources':aux,'tests':{}}

def write():save(output/'report.json',report)

def complete_sources(builder,original):
    builder.check();original.check()
    observed={str(p):identity(p.read_bytes()) for p in aux_paths}
    need(observed==aux,'Focused driver or maximum-state helper changed')
    source=dict(sorted({**compose()[1],**original.inputs}.items()))
    return {'inputs':source,'source_set_sha256':digest(source),'auxiliary_sources':observed}

write()
try:
    builder=Build(output/'native-build')
    report['native_build']=builder.build();write()
    original=Original(output/'original-build',os.environ)
    original.build();report['original_build']=original.report;write()
    for name,runner in (('policy',lambda:policy_functional_cases(builder.executable,original,output/'policy',checks=None)),
                        ('maximum',lambda:(maximum_functional_cases(builder.executable,original,output/'maximum'),None))):
        test={'schema':'trnm.hia.root-v3-focused-positive-test.v1','status':'RUNNING',
              'scope':'fresh-positive-functional-only','full_qualification_status':'NOT_RUN',
              'physical_control_status':'NOT_RUN','argv':sys.argv,'test':name,
              'source_before':complete_sources(builder,original),'auxiliary_sources':aux,
              'toolchain':builder.report['toolchain'],
              'compiler_sha256':builder.report['compiler_sha256'],
              'native_executable':builder.report['executable'],
              'original_executable':original.report['executable'],
              'original_tools':original.report['tools'],'provider':original.provider_before,
              'started_monotonic_ns':time.monotonic_ns()}
        report['tests'][name]=test;write()
        try:
            result,_=runner();test['observations']=result
            need(result['scope']=='positive-functional','Unexpected corpus scope')
            if name=='policy':need(result['boundary_cases']==0,'Focused policy ran a refusal corpus')
            test['independent_stream_readback']=compare_streams(output/name/'comparison',result['comparison'],
                builder.report['executable'],{key:original.report['executable'][key] for key in ('bytes','sha256')})
            test['status']='FOCUSED_FUNCTIONAL_PASS'
            original.report.update(status='BUILT_AND_ACTUALLY_EXECUTED',
                actual_original_root_state_policy_functional=name=='policy' or original.report.get('actual_original_root_state_policy_functional',False),
                actual_original_root_state_maximum_functional=name=='maximum' or original.report.get('actual_original_root_state_maximum_functional',False),
                production_authority_claim=False)
            original.save()
        except BaseException as error:
            test.update(status='FAIL',failure=repr(error),traceback=traceback.format_exc())
            raise
        finally:
            try:
                test['source_after']=complete_sources(builder,original)
                need(test['source_after']==test['source_before'],'Focused test source graph changed')
                test['source_after']['status']='PASS'
            except BaseException as error:
                test['source_fence_failure']=repr(error);test['status']='FAIL'
                raise
            finally:
                test['elapsed_ns']=time.monotonic_ns()-test['started_monotonic_ns']
                test['original_build']=json.loads(json.dumps(original.report))
                save(output/(name+'-focused-report.json'),test);write()
        print(json.dumps({'test':name,'status':test['status'],'source_set_sha256':test['source_before']['source_set_sha256'],
                          'cases':result['comparison']['cases'],'full_qualification_status':'NOT_RUN'},sort_keys=True),flush=True)
    report['status']='FOCUSED_FUNCTIONAL_PASS'
except BaseException as error:
    report.update(status='FAIL',failure=repr(error),traceback=traceback.format_exc())
    raise
finally:
    report['elapsed_ns']=time.monotonic_ns()-started;write()
    print(json.dumps({key:report.get(key) for key in ('status','failure','elapsed_ns','full_qualification_status')},sort_keys=True),flush=True)
