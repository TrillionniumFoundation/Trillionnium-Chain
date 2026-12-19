"""Actual native span-dispatch controls; the original graphs supply comparison results."""
from __future__ import annotations
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from hia.platform.execution_state import rust_oracle as base
from hia.platform.model_state_owner.build import compose as original_compose
from .build import REPOSITORY, OWNED


def invoke(library, inputs, directory):
    directory.mkdir(mode=0o700)
    identity = base.file_identity(library)
    payload = {'library':str(library),'sha256':identity['sha256'],'cpu_seconds':60,
        'cases':[{'function':'f0','returns':['u32'],'byte_abi':True,
            'arguments':[{'type':kind,'bytes':base64.b64encode(raw).decode()}
                for kind,raw in zip(('readbuf','mutbuf','mutbuf'),args,strict=True)]} for args in inputs]}
    raw = base.canonical_json(payload); (directory/'stdin.raw').write_bytes(raw)
    started=time.monotonic_ns();completed=None;failure=None;stdout=stderr=b''
    try:
        completed=subprocess.run([sys.executable,'-I','-S','-B',str(REPOSITORY/'hia/tests/native_support.py'),'--worker'],
            input=raw,capture_output=True,timeout=60,check=False)
        stdout,stderr=completed.stdout,completed.stderr
        base.need(completed.returncode==0 and not stderr,'Actual native kernel worker failed')
    except BaseException as error:
        failure={'error':repr(error),'traceback':traceback.format_exc()}
        if isinstance(error,subprocess.TimeoutExpired):stdout,stderr=error.stdout or b'',error.stderr or b''
    finally:
        (directory/'stdout.raw').write_bytes(stdout);(directory/'stderr.raw').write_bytes(stderr)
        base.write_json(directory/'receipt.json',{'status':'PASS' if failure is None else 'FAIL',
            'failure':failure,'wall_limit_seconds':60,'elapsed_ns':time.monotonic_ns()-started,
            'exit_code':None if completed is None else completed.returncode,'artifact':identity,
            'streams':{n:base.file_identity(directory/n) for n in ('stdin.raw','stdout.raw','stderr.raw')}})
    base.need(failure is None,'Kernel worker failed; original streams retained')
    value=base.load_json(stdout)
    base.need(value['artifact_sha256']==identity['sha256'] and value['host_compiler_modules_loaded']==[],
              'Kernel process was not bound to its exact native library')
    base.need(len(value['cases'])==len(inputs),'Kernel observation count differs')
    result=[]
    for before,row in zip(inputs,value['cases'],strict=True):
        base.need(row['abi_status']==0 and row['function']=='f0','Kernel ABI refused')
        after=[base64.b64decode(a['bytes'],validate=True) for a in row['arguments']]
        base.need(after==list(before),'Invalid-frame/span kernel call modified caller buffers')
        result.append(row['value'])
    base.need(base.file_identity(library)==identity,'Native kernel library changed')
    return result


def qualify_kernel(output: Path) -> dict:
    from hia.tools.toolchain import build_native, compose_source
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    output.mkdir(mode=0o700); original,_,_=original_compose()
    sources={'kernel':(REPOSITORY/OWNED/'kernel.hepta').read_bytes(),
             'loader':original['loader'],'binding':original['binding']}
    paths={'kernel':REPOSITORY/OWNED/'kernel.hepta',
        'loader':REPOSITORY/'hia/src/state/integer_model_load.hepta',
        'binding':REPOSITORY/'hia/src/state/integer_evolution_binding.hepta'}
    for name,path in paths.items():
        composed,_=compose_source(path)
        base.need(render_assembly(assemble_program(composed).as_dict()).encode()==sources[name],
                  'Original/merged native kernel source composition differs')
    for name,raw in sources.items():(output/(name+'.hepta')).write_bytes(raw)
    library_rows={}; observations=[]
    loader=[[b'',b'Q'*7790,b'S'*9014],[bytes(18648),b'Q'*7790,b'S'*9014]]
    binding=[[b'',b'Q'*7886,b'S'*9200],[bytes(8168),b'Q'*7886,b'S'*9200]]
    unknown=[[b'invalid',b'Q'*size,b'S'*9200] for size in (0,1,32,7789,7791,7885,7887,9000)]
    for backend in ('direct','selfhost'):
        directory=output/backend;directory.mkdir(mode=0o700);libraries={}
        options={} if backend=='direct' else {'compiler':os.environ['HIA_NATIVE_COMPILER'],
            'compiler_sha256':os.environ['HIA_NATIVE_COMPILER_SHA256']}
        for name in sources:
            library=directory/(name+'.so')
            report,_=build_native(paths[name],library,byte_exports=('f0',),backend=backend,**options)
            libraries[name]=library
            library_rows[backend+'/'+name]={'build':report,'artifact':base.file_identity(library),
                                          'source':base.identity(sources[name])}
            base.write_json(directory/(name+'-build.json'),library_rows[backend+'/'+name])
        expected_loader=invoke(libraries['loader'],loader,directory/'original-loader')
        expected_binding=invoke(libraries['binding'],binding,directory/'original-binding')
        actual=invoke(libraries['kernel'],loader+binding+unknown,directory/'merged-kernel')
        base.need(actual==expected_loader+expected_binding+[103]*len(unknown),
                  'Private span dispatch/original graph comparison differs')
        observations.append({'backend':backend,'status':'PASS','cases':len(actual),
            'original_graph_comparisons':len(loader)+len(binding),'unknown_span_refusals':len(unknown),
            'actual_returns':actual,'all_buffers_unchanged':True})
    report={'schema':'trnm.model-candidate-kernel-controls.v1','status':'PASS',
        'libraries':library_rows,'backends':observations,'original_rust_semantics_certified_here':False}
    base.write_json(output/'report.json',report);return report
