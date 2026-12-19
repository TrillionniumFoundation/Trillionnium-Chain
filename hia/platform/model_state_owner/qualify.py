"""Actual source-bound native owner versus the complete original Rust lib-test."""
from __future__ import annotations
import argparse,json,lzma,time,traceback
from pathlib import Path
from .build import Build,check_sources,identity
from .cases import producer_inputs,genesis_input,histories,canonical_bytes
from .admission_cases import admission_histories
from .native_io import Session,execute
from .rust_oracle import Original,TEST,PRODUCER,base


def compare_expected(commands,observations)->None:
    base.need(len(commands)==len(observations),'Original command count differs')
    for index,(step,actual) in enumerate(zip(commands,observations,strict=True)):
        for key,value in step.get('expect',{'status':0}).items():
            matches=bool(actual['result'])==value if key=='result_nonzero' else actual.get(key)==value
            base.need(matches,'Source corpus expectation differs from original at command '+str(index)+', field '+key)


def qualify(output:Path,target_dir:Path|None=None)->dict:
    output=output.absolute();base.need(output.resolve()==output,'Real output path required');output.mkdir(mode=0o700)
    started=time.monotonic_ns();builder=None;build=None;original=None;original_build=None;original_execution=None
    rows=[];produced=[];cases=[];corpus=None;primary=None;source_errors=[];cleanup_errors=[]
    try:
        builder=Build(output/'native-build');build=builder.build()
        original=Original(output/'original',builder.inputs,builder.original,target_dir);original_build=original.build()
        produced=original.run_inputs('producer-release',PRODUCER,'TRNM_HIA_MODEL_STATE_PRODUCERS',producer_inputs(),'MSP_PRODUCED:')
        produced+=original.run_inputs('producer-genesis',PRODUCER,'TRNM_HIA_MODEL_STATE_PRODUCERS',genesis_input(produced),'MSP_PRODUCED:')
        base.need(len(produced)==21 and sum(row['actual_admit'] for row in produced)==20,'Original producer/admission controls were not executed')
        base.write_json(output/'original-produced.json',produced)
        query_cases=histories(produced)
        base.need(len(query_cases)==41 and sum(len(case['commands']) for case in query_cases)==2069,'Bound query history inventory differs')
        base.need(sum(step['op'].startswith('model.') for case in query_cases for step in case['commands'])==327,'Bound model query inventory differs')
        base.need(sum(case['name'].startswith('view-model-') for case in query_cases)==13,'Complete query View history inventory differs')
        base.need(sum(step.get('query_allocations')=='unchanged' for case in query_cases for step in case['commands'])==33,'Repeated-query allocation controls differ')
        admit_cases=admission_histories(produced)
        base.need(len(admit_cases)==50 and sum(len(case['commands']) for case in admit_cases)==1910,'Bound admission history inventory differs')
        base.need(sum(step['op']=='model.admit' for case in admit_cases for step in case['commands'])==171,'Bound admission operation inventory differs')
        base.need(sum(step.get('query_allocations')=='unchanged' for case in admit_cases for step in case['commands'])==100,'Admission refusal allocation controls differ')
        cases=query_cases+admit_cases;corpus=canonical_bytes(cases)
        (output/'corpus.jsonl').write_bytes(corpus);(output/'corpus.jsonl.xz').write_bytes(lzma.compress(corpus))
        observed=original.run_inputs('actual-histories',TEST,'TRNM_HIA_MODEL_STATE_CORPUS',cases,'MSP_ORIGINAL:')
        base.write_json(output/'original-observations.json',observed)
        for index,(case,expected) in enumerate(zip(cases,observed,strict=True)):
            compare_expected(case['commands'],expected['observations'])
            session=None;process=None;actual=None;error=None
            try:
                session=Session(builder.executable,output/('native-history-%03d'%index))
                actual=execute(session,case['commands'])
                base.need(base.same_json(actual,expected['observations']),'Complete native/original observations differ: '+case['name'])
            except BaseException as failure:error={'error':repr(failure),'traceback':traceback.format_exc()}
            finally:
                if session is not None:
                    try:process=session.finish(allow_failure=error is not None)
                    except BaseException as failure:
                        cleanup_errors.append({'history':case['name'],'error':repr(failure)});process=getattr(session,'receipt',None)
                    base.write_json(session.output/'observations.json',[row['actual'] for row in session.commands])
            row={'name':case['name'],'status':'PASS' if error is None and process is not None and process['exit_code']==0 else 'FAIL',
                'failure':error,'native':actual,'original':expected,'process':process}
            rows.append(row);base.write_json(output/('comparison-%03d.json'%index),row)
            base.need(row['status']=='PASS','Actual native owner history failed: '+case['name'])
            if (index+1)%5==0:print(json.dumps({'actual_histories_completed':index+1}),flush=True)
        base.need(len(cases)==91,'Complete query and admission history inventory differs')
    except BaseException as failure:primary={'error':repr(failure),'traceback':traceback.format_exc()}
    finally:
        if original is not None:
            try:original_execution=original.finish()
            except BaseException as failure:source_errors.append({'stage':'original-final-fence','error':repr(failure)})
        if builder is not None:
            for label,check in (('native-compiler',builder.pinned.check_pin),('complete-source-closure',lambda:check_sources(builder.inputs,builder.original))):
                try:check()
                except BaseException as failure:source_errors.append({'stage':label,'error':repr(failure)})
        source_after={'status':'PASS' if builder is not None and not source_errors else 'FAIL','errors':source_errors}
        status='PASS' if primary is None and not cleanup_errors and source_after['status']=='PASS' and len(rows)==91 and all(row['status']=='PASS' for row in rows) else 'FAIL'
        if build is None and builder is not None:build=builder.report
        report={'schema':'trnm.model-state-owner-qualification.v1','status':status,'native_build':build,'original_build':original_build,'original_execution':original_execution,
            'source_after':source_after,'primary_error':primary,'cleanup_errors':cleanup_errors,'elapsed_ns':time.monotonic_ns()-started,
            'producer_cases':len(produced),'producer_actual_admit_cases':sum(bool(row.get('actual_admit')) for row in produced),
            'histories':len(rows),'commands':sum(len(row['native'] or []) for row in rows),
            'model_queries':sum(record['op'] in (28,29) for row in rows for record in row['native'] or []),
            'model_statuses':sorted({record['status'] for row in rows for record in row['native'] or [] if record['op'] in (28,29)}),
            'model_admissions':sum(record['op']==30 for row in rows for record in row['native'] or []),
            'admission_statuses':sorted({record['status'] for row in rows for record in row['native'] or [] if record['op']==30}),
            'corpus':None if corpus is None else identity(corpus),
            'controls':[{'name':row['name'],'status':row['status'],'failure':row['failure'],'commands':len(row['native'] or [])} for row in rows],
            'scope':{'actual_same_process_state_value_owner':True,'actual_parent_metadata_chunks_load':True,'actual_complete_model_and_four_hashes':True,
                'test_only_original_private_derive_observer':True,'ordinary_caller_context':True,'view_model_query':True,
                'actual_view_point_reads_and_complete_prefix_snapshots':True,'view_observations_retained_on_refusal':True,
                'actual_model_admit_state_and_view':True,'actual_original_admission_result_and_stored_state':True,
                'original_candidate_round_blocks':128,'admission_refusal_preserves_state_and_view_writes':True,
                'installed_config_authority':False,'node_tag24_admission':False,'runtime_host_proxy':False,'state_mutation_by_model_query':False}}
        base.write_json(output/'report.json',report)
        print(json.dumps({key:report[key] for key in ('status','histories','commands','model_queries','model_admissions','producer_cases','model_statuses','admission_statuses','source_after','primary_error')},sort_keys=True),flush=True)
    return report


def main()->int:
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--target-dir',type=Path)
    args=parser.parse_args();return int(qualify(args.output,args.target_dir)['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())
