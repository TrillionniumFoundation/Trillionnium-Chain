"""Actual benign public JSON Value leaf differential for two owner-facing phases.

No append, transaction, process identity, file ownership, runtime lock, or
selected owner code is invoked. Phase labels are only source-scope labels.
"""
from pathlib import Path
import argparse,json,os,struct,subprocess
from .admission import verify,identity,require,HOLD,ROOT
from hia.tests import test_worker_journal_value_validate as retained
from hia.tests.test_worker_journal_value_validate_current_v2 import current_projection
from hia.platform.worker_journal_value_validate_current_v2.compose import verified_source
from hia.tests.native_support import NativeModule

def fixtures():
    # Fixed inert JSON records, no process names, filesystem or owner commands.
    bs=bytes((92,));bad=bytes((255,))
    valid=(b'{"value":0}',b'{"value":[1,true,null]}',b'{"value":{"a":1,"a":2}}',
           b'{"value":"'+bs+b'u00e9"}',b'{"value":"'+bs+b'uD834'+bs+b'uDD1E"}',
           b'{"value":"plain text","sequence":3}',b' {"value":-0.0} ',b'null')
    invalid=(b'{"value":}',b'{"value":1,}',b'{"value":true} extra',b'{"value":01}',
             b'{"value":"'+bs+b'uD800"}',b'{"value":"'+bs+b'x"}',b'{"value":"'+bad+b'"}',
             b'{"value":"'+bs+b'n'+bad+b'z'+bs+b'u0041"}',b'{"value":[1,]}',b'{"value":"unfinished')
    history_valid=(b'{"sequence":1,"value":"alpha"}',b'{"sequence":2,"value":{"nested":[]}}',
                   b'{"sequence":3,"value":"'+bs+b'u4e2d"}',b'{"sequence":4,"value":false}',b'[]')
    history_invalid=(b'{"sequence":1,"value":]',b'{"sequence":2,"value":"'+bs+b'u0x00"}',
                     b'{"sequence":3,"value":"'+bad+bs+b'u00e9"}',b'{"sequence":4,"value":null,}',b'["unterminated')
    return {"proposed_line_value":(valid,invalid),"history_line_value":(history_valid,history_invalid)}

def original_rows(binary,cases):
    data=b"".join(struct.pack("<Q",len(raw))+raw for raw in cases)
    answer=subprocess.run([str(binary)],input=data,capture_output=True,timeout=60)
    require(answer.returncode==0,"Actual current ordinary Rust Value oracle failed")
    rows=json.loads(answer.stdout)
    require(len(rows)==len(cases),"Current ordinary Rust Value result extent differs")
    return rows

def qualify(output):
    output=Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists(),"Fresh external pure qualification output required")
    before=verify();output.mkdir(parents=True)
    oracle=current_projection(output/"rust-oracle")
    fixture=fixtures();result={}
    for role,(valid,invalid) in fixture.items():
        cases=[*valid,*invalid];rows=original_rows(oracle,cases)
        expect=[]
        for index,(raw,row) in enumerate(zip(cases,rows,strict=True)):
            reason,category,line,column=row
            require((reason==0)==(index<len(valid)),"Public Value fixture classification differs")
            expect.append([retained.MAGIC,len(raw),reason,category,retained.location_offset(raw,line,column),line,column,0])
        result[role]={"fixture_count":len(cases),"valid":len(valid),"invalid":len(invalid),
            "fixture_identity":identity(b"".join(struct.pack("<Q",len(raw))+raw for raw in cases)),
            "actual_rust_results_identity":identity(json.dumps(rows,separators=(",",":")).encode()),
            "backends":{}}
        for backend in ("direct","selfhost"):
            with NativeModule(verified_source(),backend=backend,byte_exports=("f0",)) as module:
                workspace=bytes((17,))*2080
                calls=module.call_many([("f0",[raw,retained.FILL*80,workspace]) for raw in cases],timeout=60)
                observed=[]
                for raw,call,wanted in zip(cases,calls,expect,strict=True):
                    call.require_returned()
                    row=list(retained.RESULT.unpack(call.arguments[1][:64]))
                    require(call.value==wanted[2] and row==wanted,
                            "Current ordinary pure Value parity differs")
                    require(call.arguments[1][64:]==retained.FILL*16 and call.arguments[2][2048:]==workspace[2048:],
                            "Current ordinary pure Value caller padding changed")
                    observed.append(row)
                result[role]["backends"][backend]={"passed":len(observed),"result_identity":identity(json.dumps(observed,separators=(",",":")).encode()),
                   "actual_native_library":identity(module.library.read_bytes())}
    after=verify();require(before==after,"Current pure role source interval changed")
    observation={"schema":"trnm.worker-owner-value-current-pure-leaf-observation.v1",
        "status":"PASS_CURRENT_PURE_OWNER_FACING_VALUE_LEAF_ONLY","authority":HOLD,
        "current_source_scope":before,"actual_roles":result,"source_readback":True,
        "selected_owner_executed":False,"selected_owner_qualified":False,"ordinary_cli_current_qualified":False,
        "transaction_or_ownership_semantics_changed":False,"production_activation":False,"retirement_accepted":False}
    (output/"public-observation.json").write_text(json.dumps(observation,sort_keys=True,indent=2)+"\n")
    return observation

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True);a=p.parse_args()
    result=qualify(a.output);print(json.dumps({"status":result["status"],"roles":result["actual_roles"]},sort_keys=True))
