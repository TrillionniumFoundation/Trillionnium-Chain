"""Independent structural negatives and actual preservation of native traps."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
from hia.tools.toolchain import pinned_toolchain

# Bind and load the official parser before use, including clean CI environments.
TOOLCHAIN_ROOT, _ = pinned_toolchain()
from hepta.hia_agent_assembly import assemble_program, render_assembly
from hia.platform.build import run_native
from hia.platform.execution_state.rust_oracle import need, write_json
from .projection_build import REPOSITORY
from .authoring.block_liveness import transform, verify_projection
from .authoring.test_block_liveness import LOAD_SOURCE, DIV_SOURCE


def qualify(builder, output: Path) -> dict:
    output.mkdir(mode=0o700); rows=[]; error=None; completed=None
    try:
        completed=subprocess.run([sys.executable,'-B','-m','unittest',
            'hia.platform.model_evidence_owner.authoring.test_block_liveness'],
            cwd=REPOSITORY,capture_output=True,timeout=120,check=False,
            env=dict(os.environ, PYTHONPATH=os.pathsep.join((str(REPOSITORY), str(TOOLCHAIN_ROOT)))))
        (output/'unittest.stdout.raw').write_bytes(completed.stdout)
        (output/'unittest.stderr.raw').write_bytes(completed.stderr)
        need(completed.returncode==0 and b'Ran 7 tests' in completed.stderr
             and completed.stderr.endswith(b'\nOK\n'),'Independent proof controls failed')
        for name,raw,opcode in (('memory',LOAD_SOURCE,'buffer.load'),
                                ('division',DIV_SOURCE,'int.div.checked')):
            graph=assemble_program(raw).as_dict();graph['module']='selfhost_exec'
            source=render_assembly(graph).encode();projected,proof=transform(source)
            before=assemble_program(source).as_dict();unsafe=assemble_program(projected).as_dict()
            operations=unsafe['functions'][0]['blocks'][0]['ops']
            index=next(i for i,row in enumerate(operations) if row['op']==opcode)
            del operations[index]
            refused=False
            try:verify_projection(before,unsafe)
            except ValueError:refused=True
            need(refused,'Verifier accepted a removed trapping definition')
            unsafe_source=render_assembly(unsafe).encode();assemble_program(unsafe_source)
            images={}
            for version,body in (('original',source),('projected',projected),('unsafe-negative',unsafe_source)):
                (output/(name+'-'+version+'.hepta')).write_bytes(body)
                images[version]=builder.pinned.stage(builder.pinned.compiler,body,'projection-control-'+name+'-'+version)
                need(images[version].startswith(b'\x7fELF'),'Pinned executable fixture ABI differs')
            write_json(output/(name+'-proof.json'),proof)
            for wire in (b'',b'x',bytes(64)):
                observed={}
                for version,image in images.items():
                    result,receipt=run_native(image,wire,output,'run-'+name+'-'+version+'-'+str(len(wire)))
                    observed[version]={key:receipt[key] for key in ('exit_code','timed_out','stderr_hex')}
                    observed[version]['stdout_hex']=result.hex()
                need(observed['original']==observed['projected'],'Projected native trap/result differs')
                good={'exit_code':0,'timed_out':False,'stdout_hex':'5a','stderr_hex':''}
                need(observed['unsafe-negative']==good,'Unsafe definition-removal counterexample did not execute')
                if wire:need(observed['projected']==good,'Native successful result differs')
                else:need(observed['projected']['exit_code']!=0 and not observed['projected']['timed_out']
                          and not observed['projected']['stdout_hex'],'Native trapping definition was not retained')
                rows.append({'kind':name,'wire_bytes':len(wire),'observations':observed,
                             'proof_refused_definition_removal':refused})
    except BaseException as failure:
        error={'error':repr(failure),'traceback':traceback.format_exc()}
    result={'schema':'trnm.block-projection-controls.v1','status':'PASS' if error is None and len(rows)==6 else 'FAIL',
        'failure':error,'unittest_count':7,'native_executions':len(rows)*3,
        'unittest_exit_code':None if completed is None else completed.returncode,'rows':rows}
    write_json(output/'report.json',result)
    need(result['status']=='PASS','Block-projection controls failed; raw observations retained')
    return result
