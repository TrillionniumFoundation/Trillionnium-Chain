"""Explicit independent actual zero-update initialization identity readback."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import llm_runtime_security_torch213_candidate_v1 as profile
import llm_runtime_v5_contract_candidate as candidate
import llm_python_runtime_torch213_profile as python_runtime
import llm_inherited_runtime as inherited
import llm_runtime_pilot as runtime

require=profile.require


def main():
    require(os.environ.get('HF_HUB_OFFLINE')=='1' and os.environ.get('TRANSFORMERS_OFFLINE')=='1','INITIAL_IDENTITY_OFFLINE')
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('materials','runtime-snapshot','runtime-snapshot-sha256','install-report','install-report-sha256','left-parent','left-parent-sha256','left-receipt','left-receipt-sha256','right-parent','right-parent-sha256','right-receipt','right-receipt-sha256'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    value=python_runtime.load_snapshot(args.runtime_snapshot,args.runtime_snapshot_sha256)
    python_runtime.configure(value)
    python_runtime.verify_files(value)
    profile_pins=profile.project_pins()
    pins=dict(profile_pins)
    self_path=str(Path(__file__).resolve())
    pins[self_path]=profile.digest(self_path)
    guard=python_runtime.install_import_guard(value,pins)
    profile.verify_install(args.install_report,args.install_report_sha256)
    manifest,_=runtime.verify_materials(args.materials)
    pilot=runtime.experiment_plan(manifest,threads=4,steps=10)
    pilot['runtime_source']=profile.profile(profile_pins)
    runtime.validate_plan(pilot)
    imports=runtime.runtime_import(pilot)
    torch,device,_,_,_,_,_=imports
    model,tokenizer,shapes,_=runtime.load_model(args.materials,pilot,imports)
    current,_,cid=candidate.make_contract(model,tokenizer,shapes,args.materials,manifest,pilot)
    semantic=lambda c:{k:v for k,v in c.items() if k!='registration'}
    model=runtime.insert_lora(model,pilot,'candidate',torch)
    python_runtime.verify_loaded(value,pins,guard)
    observations=[]
    factor_root=runtime.contract_module().H('llm-tensor-index-v1',runtime.contract_module().canonical(
        {name:runtime.tensor_descriptor(t) for name,t in runtime.adapter_tensors(model,current['targets']).items()})).hex()
    for arm in ('left','right'):
        parent_path=getattr(args,arm+'_parent')
        receipt_path=getattr(args,arm+'_receipt')
        require(profile.digest(parent_path)==getattr(args,arm+'_parent_sha256')
                and profile.digest(receipt_path)==getattr(args,arm+'_receipt_sha256'),'INITIAL_IDENTITY_INPUT_PIN')
        parent=inherited.validate_parent(runtime.read_json(parent_path))
        receipt=runtime.read_json(receipt_path)
        require(receipt['profile']==pilot['runtime_source'] and receipt['outcome']=='success'
                and receipt['contract']==parent['contract'] and receipt['artifact']==parent['adapter']
                and receipt['authority']==inherited.NO_AUTHORITY,'INITIAL_IDENTITY_PARENT_RECEIPT')
        original,_,_=inherited.read_parent(parent)
        require(semantic(current)==semantic(original),'INITIAL_IDENTITY_SEMANTIC_CONTRACT')
        _,before,_=runtime.wrap_adapter(model,original,parent['contract'])
        require(before==receipt['actual_loaded_parent'],'INITIAL_IDENTITY_ACTUAL_REPLAY_MISMATCH')
        observations.append(dict(contract=parent['contract'],before=before,receipt_sha256=profile.digest(receipt_path)))
    require(observations[0]['contract']!=observations[1]['contract'],'INITIAL_IDENTITY_DISTINCT_REGISTRATION_EXPECTED')
    require(runtime.contract_module().H('llm-tensor-index-v1',runtime.contract_module().canonical(
        {name:runtime.tensor_descriptor(t) for name,t in runtime.adapter_tensors(model,current['targets']).items()})).hex()==factor_root,
        'INITIAL_IDENTITY_FACTOR_MUTATION')
    python_runtime.verify_loaded(value,pins,guard)
    python_runtime.verify_files(value)
    print(json.dumps(dict(outcome='success',profile=pilot['runtime_source'],factor_index_root=factor_root,
        exact_single_initialization_reproduced_both_training_before=True,semantic_contracts_equal=True,
        registration_ids_distinct=True,observations=observations,authority=inherited.NO_AUTHORITY),sort_keys=True))


if __name__=='__main__':
    main()
