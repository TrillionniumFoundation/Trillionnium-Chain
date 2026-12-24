"""Explicit source-exact original first-token action math on pinned public BoolQ validation subset."""
import argparse
import hashlib
import struct
import textwrap
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import llm_runtime_security_torch213_candidate_v1 as train_profile
import llm_runtime_v5_contract_candidate as candidate
import llm_python_runtime_torch213_profile as python_runtime
import llm_inherited_runtime as inherited
import llm_runtime_pilot as runtime
import llm_neural_read_worker as original_worker

SCHEMA = 'trnm-public-boolq-validation-prompts-v1'
COVERAGE = 64
require = train_profile.require
digest = train_profile.digest
WORKER_SHA = 'bd332677a78cf63d217f06b7f8acf38d69e7ba753dbcc3585006cbbb376f8f72'
BLOCK_SHA = '41570993383f573f4c013260344e49e76e521a5fd39178ffcc8c123f4984f84b'
ANALYSIS = 'trnm-public-boolq-source-exact-action-score-v1'


def original_action_math():
    # The original function is inline inside the existing worker's socket
    # loop. Only its exact source-bound math block is extracted; no worker,
    # socket owner or permission is emulated. Verify the entire file AND block
    # before compiling this already trusted project source.
    path = Path(original_worker.__file__).resolve()
    raw = python_runtime.original.read_regular(path, 2 * 1024 * 1024)
    require(hashlib.sha256(raw).hexdigest() == WORKER_SHA, 'ACTION_ORIGINAL_SOURCE')
    source = raw.decode('utf-8')
    start = source.index("                tokens = runtime.prompt_tokens(tokenizer, request, pilot['input_tokens_max'])")
    end = source.index("                response = dict(schema=SCHEMA, request_id=request['request_id']", start)
    block = textwrap.dedent(source[start:end])
    require(len(block.encode()) == 756 and hashlib.sha256(block.encode()).hexdigest() == BLOCK_SHA,
            'ACTION_ORIGINAL_BLOCK')
    code = 'def score(model, tokenizer, request, pilot, torch, device, action_tokens):\n'
    code += textwrap.indent(block, '    ') + '    return tokens, logits, scores\n'
    namespace = {'runtime': runtime}
    exec(compile(code, str(path), 'exec'), namespace)
    return namespace['score']


def rows(path, expected):
    require(digest(path) == expected, 'HELDOUT_INPUT_PIN')
    obj = runtime.read_json(path)
    require(type(obj) is dict and set(obj) == {'schema', 'scope', 'records'}
            and obj['schema'] == SCHEMA and obj['scope'] == 'public-licensed-boolq-validation'
            and type(obj['records']) is list and len(obj['records']) == COVERAGE,
            'HELDOUT_INPUT_SCHEMA')
    ids, prompts = set(), set()
    for row in obj['records']:
        require(type(row) is dict and set(row) == {'id', 'prompt'}
                and type(row['id']) is str and 1 <= len(row['id']) <= 64
                and type(row['prompt']) is str and 1 <= len(row['prompt'].encode()) <= 4096
                and row['id'] not in ids and row['prompt'] not in prompts, 'HELDOUT_INPUT_ROW')
        ids.add(row['id']); prompts.add(row['prompt'])
    return obj['records']


def plan(args):
    pins = train_profile.project_pins()
    manifest, _ = runtime.verify_materials(args.materials)
    pilot = runtime.experiment_plan(manifest, threads=4, steps=10)
    pilot['runtime_source'] = train_profile.profile(pins)
    runtime.validate_plan(pilot)
    parent = None
    if args.parent is not None:
        require(args.parent_sha256 and digest(args.parent) == args.parent_sha256, 'HELDOUT_PARENT_PIN')
        parent = inherited.validate_parent(runtime.read_json(args.parent))
        inherited.read_parent(parent)
    return dict(scope=SCHEMA, analysis=ANALYSIS, analysis_source_sha256=digest(Path(__file__).resolve()), profile=train_profile.profile(pins), source_pins=pins, pilot=pilot,
                rows=rows(args.input,args.input_sha256), input_sha256=args.input_sha256,
                parent=parent, snapshot_sha256=args.runtime_snapshot_sha256,
                install_report_sha256=args.install_report_sha256, authority=inherited.NO_AUTHORITY)


def child(args):
    require(digest(args.plan) == args.plan_sha256, 'HELDOUT_PLAN_PIN')
    value = python_runtime.load_snapshot(args.runtime_snapshot,args.runtime_snapshot_sha256)
    python_runtime.configure(value)
    python_runtime.verify_files(value)
    p = runtime.read_json(args.plan)
    pins = train_profile.project_pins()
    require(p['source_pins'] == pins and p['profile'] == train_profile.profile(pins)
            and p['pilot']['runtime_source'] == p['profile']
            and p['snapshot_sha256'] == args.runtime_snapshot_sha256
            and p['install_report_sha256'] == args.install_report_sha256
            and p['authority'] == inherited.NO_AUTHORITY and p['analysis'] == ANALYSIS
            and p['analysis_source_sha256'] == digest(Path(__file__).resolve()), 'HELDOUT_SOURCE_PROFILE')
    runtime.validate_plan(p['pilot'])
    guard_pins=dict(pins)
    guard_pins[str(Path(__file__).resolve())]=p['analysis_source_sha256']
    guard = python_runtime.install_import_guard(value,guard_pins)
    score=original_action_math()
    directory = Path(args.output)
    observer = runtime.Observer(directory,'cpu')
    pilot = p['pilot']
    report = dict(schema=ANALYSIS,original_worker_sha256=WORKER_SHA,original_math_block_sha256=BLOCK_SHA,analysis_source_sha256=p['analysis_source_sha256'],profile=p['profile'],
                  input_sha256=p['input_sha256'],authority=inherited.NO_AUTHORITY,
                  source_pins=pins,outcome='failed',results=[])
    try:
        report['install'] = train_profile.verify_install(args.install_report,args.install_report_sha256)
        manifest,_ = observer.stage('material-verification',lambda:runtime.verify_materials(args.materials))
        require(runtime.identity(manifest)==pilot['snapshot'],'HELDOUT_MATERIAL_DRIFT')
        imports = observer.stage('runtime-import',lambda:runtime.runtime_import(pilot))
        torch,device,_,_,_,_,_ = imports
        model,tokenizer,shapes,_ = observer.stage('model-load',lambda:runtime.load_model(args.materials,pilot,imports))
        contract,raw,cid = observer.stage('complete-backbone-tokenizer-verification',
            lambda:candidate.make_contract(model,tokenizer,shapes,args.materials,manifest,pilot))
        prior = p['parent']
        if prior is not None:
            old,old_raw,factors=observer.stage('parent-material-verification',lambda:inherited.read_parent(prior))
            require({k:v for k,v in contract.items() if k!='registration'}==
                    {k:v for k,v in old.items() if k!='registration'},'HELDOUT_PARENT_CONTRACT')
            contract,raw,cid=old,old_raw,prior['contract']
        model=observer.stage('adapter-insertion',lambda:runtime.insert_lora(model,pilot,'candidate',torch))
        if prior is None:
            _,before,_=runtime.wrap_adapter(model,contract,cid)
        else:
            before=observer.stage('actual-parent-reload',lambda:inherited.load_factors(model,contract,cid,factors,prior['adapter'],torch,device))
        python_runtime.verify_loaded(value,guard_pins,guard)
        report.update(contract=cid,artifact=before,initialized_control=prior is None,
                      backbone=contract['backbone']['index_root'],tokenizer=contract['tokenizer']['files_root'])
        actions=original_worker.action_profile([dict(action_id='no',completion='no'),dict(action_id='yes',completion='yes')])
        action_tokens=[tokenizer.encode(item['completion'],add_special_tokens=False) for item in actions]
        runtime.require(all(len(tokens)==1 for tokens in action_tokens) and
                        len({tokens[0] for tokens in action_tokens})==len(actions),'NEURAL_READ_SINGLE_TOKEN_ACTIONS')
        report['actions']=actions
        report['action_tokens']=action_tokens
        report['alternate_tokenization_not_scored']={text:tokenizer.encode(text,add_special_tokens=False)
            for text in (' no',' yes','No','Yes',' NO',' YES')}
        model.eval()
        for row in p['rows']:
            request={'id':runtime.identity(row),'prompt':row['prompt']}
            tokens,logits,scores=observer.stage('heldout-original-action-math',
                lambda:score(model,tokenizer,request,pilot,torch,device,action_tokens))
            floats=[float(logits[0,t[0]].item()) for t in action_tokens]
            chosen='tie' if scores[0]==scores[1] else actions[0 if scores[0]>scores[1] else 1]['action_id']
            global_id=int(torch.argmax(logits,dim=-1).item())
            prediction=dict(input_tokens=len(tokens),token_ids=action_tokens,scores_q32=scores,
                scores_float32_hex=[value.hex() for value in floats],
                scores_float32_le_bytes=[struct.pack('<f',value).hex() for value in floats],
                chosen=chosen,global_first_token_id=global_id,
                logits_sha256=hashlib.sha256(runtime.tensor_bytes(logits)).hexdigest())
            report['results'].append(dict(id=row['id'],prediction=prediction))
        _,after,_=runtime.wrap_adapter(model,contract,cid)
        require(after==before,'HELDOUT_ADAPTER_MUTATION')
        backbone=runtime.contract_module().H('llm-tensor-index-v1',runtime.contract_module().canonical(
            {name:runtime.tensor_descriptor(t) for name,t in runtime.backbone_tensors(model,shapes).items()})).hex()
        require(backbone==contract['backbone']['index_root'],'HELDOUT_BACKBONE_MUTATION')
        python_runtime.verify_loaded(value,guard_pins,guard)
        python_runtime.verify_files(value)
        require(train_profile.project_pins()==pins and len(report['results'])==COVERAGE,'HELDOUT_COVERAGE_OR_SOURCE_CHANGE')
        report['outcome']='success'
    except BaseException as error:
        report['error_type']=type(error).__name__
        raise
    finally:
        report['cost_events']=observer.events
        runtime.save(directory/'actual-receipt.json',report)


def main():
    require(os.environ.get('HF_HUB_OFFLINE')=='1' and os.environ.get('TRANSFORMERS_OFFLINE')=='1','HELDOUT_OFFLINE_REQUIRED')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('evaluate','_child'))
    for name in ('materials','output','runtime-snapshot','runtime-snapshot-sha256','install-report','install-report-sha256'):
        parser.add_argument('--'+name,required=True)
    for name in ('input','input-sha256','parent','parent-sha256','plan','plan-sha256'):
        parser.add_argument('--'+name)
    args=parser.parse_args()
    if args.mode=='_child':
        child(args);return
    require(args.input and args.input_sha256,'HELDOUT_INPUT_FIELDS')
    train_profile.verify_install(args.install_report,args.install_report_sha256)
    p=plan(args)
    d=Path(args.output)
    require(d.is_absolute(),'HELDOUT_OUTPUT_PATH')
    d.mkdir(mode=0o700)
    path=d/'execution-plan.json';runtime.save(path,p)
    worker=d/'worker'
    argv=[sys.executable,'-I','-S','-B','-X','pycache_prefix='+str(d/'unused-bytecode'),
        str(Path(__file__).resolve()),'_child','--materials',args.materials,'--output',str(worker),
        '--plan',str(path),'--plan-sha256',digest(path),'--runtime-snapshot',args.runtime_snapshot,
        '--runtime-snapshot-sha256',args.runtime_snapshot_sha256,'--install-report',args.install_report,
        '--install-report-sha256',args.install_report_sha256]
    result=runtime.supervise(argv,worker,p['pilot']['inference_budget'])
    runtime.save(d/'supervisor.json',result)
    require(result['outcome']=='success','HELDOUT_CHILD_FAILED')
    receipt=runtime.read_json(worker/'actual-receipt.json')
    require(receipt['outcome']=='success' and len(receipt['results'])==COVERAGE,'HELDOUT_CHILD_RECEIPT')
    print(json.dumps({'profile':receipt['profile'],'contract':receipt['contract'],'artifact':receipt['artifact'],
           'coverage':len(receipt['results']),'authority':inherited.NO_AUTHORITY,'outcome':'success'},sort_keys=True))


if __name__=='__main__':
    main()
