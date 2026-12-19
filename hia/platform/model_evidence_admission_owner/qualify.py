"""Full original Rust and two native backends for same-heap evidence admission."""
from __future__ import annotations
import argparse,json,lzma,struct,time,traceback
from pathlib import Path
from .build import Build,check_sources,identity,bind_executable,IMAGE_ORDER
from .cases import producer_inputs,genesis_input,evidence_producer_inputs,evidence_histories,histories,admission_histories,candidate_histories,canonical_bytes
from .native_io import Session,execute
from .rust_oracle import Original,TEST,PRODUCER,MATERIALS,base
from .compressor_controls import qualify_compressor
from .kernel_controls import qualify_kernel
from hia.platform.model_evidence_owner.projection_controls import qualify as qualify_projection_controls
from hia.platform.model_candidate_owner.qualify import compare_expected

EXPECTED_HISTORIES=396
EXPECTED_EVIDENCE_STAGES=238
EXPECTED_EVIDENCE_PRODUCERS=26

def integrity_controls(output):
    import io,unittest
    from . import test_integrity
    output.mkdir(mode=0o700);stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromModule(test_integrity))
    (output/'unittest.raw').write_text(stream.getvalue())
    report={'status':'PASS' if result.wasSuccessful() else 'FAIL','tests':result.testsRun,
            'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped)}
    base.write_json(output/'report.json',report)
    base.need(result.wasSuccessful() and result.testsRun==5 and not result.skipped,'Evidence source integrity controls failed')
    return report


def image_controls(builder,output):
    from hia.platform.build import run_native
    output.mkdir(mode=0o700);n=len(builder.table)
    cases=[('short',bytes(39)),
      ('zero-code',struct.pack('<5Q',0,1,1,1,n)+bytes(3+n)),
      ('zero-table',struct.pack('<5Q',1,1,1,1,0)+bytes(4)),
      ('wrong-table-size',struct.pack('<5Q',1,1,1,1,n+1)+bytes(5+n)),
      ('short-body',struct.pack('<5Q',1,1,1,1,n)+bytes(3+n)),
      ('overflow-size',struct.pack('<5Q',(1<<64)-1,1,1,1,n)+bytes(3+n)),
      ('original-cap-plus-one',struct.pack('<5Q',1,1,1,1044481-n-3,n)+bytes(1044481)),
      ('appended-body',struct.pack('<5Q',1,1,1,1,n)+bytes(5+n))]
    rows=[]
    for name,payload in cases:
        raw,receipt=run_native(builder.images['emitter'],payload,output,name)
        base.need(receipt['exit_code']==3 and not receipt['timed_out'] and not raw and receipt['stderr_hex']=='',
                  'Native original-cap/table-shape refusal differs: '+name)
        rows.append({'name':name,'status':'PASS','receipt':receipt})
    bound=bind_executable(builder.executable,builder.images,builder.table,builder.literal)
    base.need(struct.unpack_from('<I',builder.executable,68)[0]==5,'Code/policy load segment is not read/execute only')
    offsets=[96,104,1552,1560,1568,1576,1584,1592,1800,2009];position=4096
    for name in IMAGE_ORDER:
        offsets.extend([position,position+len(builder.images[name])-1]);position+=len(builder.images[name])
    offsets.extend([position,len(builder.executable)-1]);mutations=[]
    for at in sorted(set(offsets)):
        raw=bytearray(builder.executable);raw[at]^=1;mutations.append(('byte-'+str(at),bytes(raw)))
    mutations.extend([('truncated',builder.executable[:-1]),('appended',builder.executable+b'\0')])
    checks=[]
    for name,elf in mutations:
        try:bind_executable(elf,builder.images,builder.table,builder.literal)
        except (ValueError,RuntimeError,struct.error):checks.append({'name':name,'status':'PASS','changed_artifact':identity(elf)})
        else:raise ValueError('Changed complete owner/table/header accepted: '+name)
    base.need(len(rows)==8 and len(checks)==22,'Bound image control inventory differs')
    proof=builder.adapter
    base.need(proof['code_images']==4 and proof['immutable_data_images']==1 and proof['data_size']==n
      and proof['copy_destination']==4096 and proof['copy_bytes']==n and proof['minimum_private_scratch_bytes']==131072,
      'Private immutable adapter copy layout differs')
    base.need(4096+n<=24576 and 24576+len((builder.output/'policy-table.raw').read_bytes())<=81920,
              'Private immutable table overlaps HIA write regions')
    report={'status':'PASS','native_refusals':rows,'bound_artifact_mutations':checks,'binding':bound,
            'native_refusal_count':8,'binding_refusal_count':22,'readonly_source_table':True}
    base.write_json(output/'report.json',report);return report

def qualify(output:Path,target_dir:Path|None=None):
    output=output.absolute();base.need(output.resolve()==output,'Real qualification output required');output.mkdir(mode=0o700)
    started=time.monotonic_ns();builder=None;original=None;build=None;original_build=None;original_execution=None
    records=[];produced=[];extra=[];materials=[];cases=[];corpus=None;primary=None;errors=[];cleanups=[]
    image_results=None;compressor_results=None;kernel_results=None;integrity_results=None;projection_results=None
    try:
        builder=Build(output/'native-build');build=builder.build()
        integrity_results=integrity_controls(output/'integrity-controls')
        projection_results=qualify_projection_controls(builder,output/'projection-controls')
        image_results=image_controls(builder,output/'image-controls')
        compressor_results=qualify_compressor(output/'compressor-controls')
        original=Original(output/'original',builder.all_inputs,builder.original,target_dir);original_build=original.build()
        produced=original.run_inputs('producer-release',PRODUCER,'TRNM_HIA_MODEL_STATE_PRODUCERS',producer_inputs(),'MSP_PRODUCED:')
        produced+=original.run_inputs('producer-genesis',PRODUCER,'TRNM_HIA_MODEL_STATE_PRODUCERS',genesis_input(produced),'MSP_PRODUCED:')
        base.need(len(produced)==21 and sum(row['actual_admit'] for row in produced)==20,'Complete legacy original producer inventory differs')
        extra=original.run_inputs('evidence-producer',PRODUCER,'TRNM_HIA_MODEL_STATE_PRODUCERS',evidence_producer_inputs(),'MSP_PRODUCED:')
        materials=original.run_inputs('evidence-materials',MATERIALS,'TRNM_HIA_MODEL_EVIDENCE_MATERIALS',extra,'MEA_MATERIAL:')
        base.need(len(extra)==len(materials)==EXPECTED_EVIDENCE_PRODUCERS,'Fresh evidence producer inventory differs')
        base.need(sum(row['evidence']['score']>0 for row in materials)==5,'Actual original positive-gain producer branch missing')
        positive=[row for row in materials if row['name'].startswith('evidence-positive-gain-')]
        base.need(len(positive)==5 and len({row['source'] for row in positive})==1
          and len({row['contribution']['owner'] for row in positive})==2
          and len({row['contribution']['function_update_id'] for row in positive})==5,
          'Shared-source distinct real updates were not produced')
        base.write_json(output/'original-produced.json',produced);base.write_json(output/'evidence-produced.json',extra)
        base.write_json(output/'evidence-materials.json',materials)
        kernel_results=qualify_kernel(builder,materials,output/'kernel-controls')
        base.need(kernel_results['cases_per_backend']==232 and kernel_results['shape_or_refusal_cases']==24,'Private native control inventory differs')
        query=histories(produced);admit=admission_histories(produced);candidate=candidate_histories(produced)
        evidence=evidence_histories(materials,produced)
        base.need([len(query),len(admit),len(candidate),len(evidence)]==[41,50,189,116],'Bound history partition differs')
        base.need(sum(len(x['commands']) for x in query+admit+candidate)==10530,'Legacy command inventory differs')
        cases=query+admit+candidate+evidence;corpus=canonical_bytes(cases)
        (output/'corpus.jsonl').write_bytes(corpus);(output/'corpus.jsonl.xz').write_bytes(lzma.compress(corpus))
        observed=original.run_inputs('actual-histories',TEST,'TRNM_HIA_MODEL_EVIDENCE_CORPUS',cases,'MEA_ORIGINAL:')
        base.write_json(output/'original-observations.json',observed)
        for index,(case,expected) in enumerate(zip(cases,observed,strict=True)):
            compare_expected(case['commands'],expected['observations'])
            session=None;process=None;actual=None;failure=None
            try:
                session=Session(builder.executable,output/('native-history-%03d'%index))
                actual=execute(session,case['commands'])
                base.need(base.same_json(actual,expected['observations']),'Complete native/original observations differ: '+case['name'])
            except BaseException as error:failure={'error':repr(error),'traceback':traceback.format_exc()}
            finally:
                if session is not None:
                    try:process=session.finish(allow_failure=failure is not None)
                    except BaseException as error:cleanups.append({'name':case['name'],'error':repr(error)})
                    base.write_json(session.output/'observations.json',[row['actual'] for row in session.commands])
            row={'name':case['name'],'status':'PASS' if failure is None and process is not None and process['exit_code']==0 else 'FAIL',
                 'failure':failure,'native':actual,'original':expected,'process':process}
            records.append(row);base.write_json(output/('comparison-%03d.json'%index),row)
            base.need(row['status']=='PASS','Actual sameheap evidence owner failed: '+case['name'])
            if (index+1)%5==0:print(json.dumps({'actual_histories_completed':index+1}),flush=True)
        base.need(len(records)==EXPECTED_HISTORIES,'Complete history inventory missing')
        base.need(sum(x['op']==32 for row in records for x in row['native'])==EXPECTED_EVIDENCE_STAGES,'Evidence-stage operation inventory differs')
    except BaseException as failure:primary={'error':repr(failure),'traceback':traceback.format_exc()}
    finally:
        if original is not None:
            try:original_execution=original.finish()
            except BaseException as error:errors.append({'stage':'original-final-fence','error':repr(error)})
        if builder is not None:
            for name,check in [('compiler',builder.pinned.check_pin),('complete-source',lambda:check_sources(builder.all_inputs,builder.original))]:
                try:check()
                except BaseException as error:errors.append({'stage':name,'error':repr(error)})
        source_after={'status':'PASS' if builder is not None and not errors else 'FAIL','errors':errors}
        passed=primary is None and not cleanups and source_after['status']=='PASS' and len(records)==EXPECTED_HISTORIES and all(row['status']=='PASS' for row in records)
        if build is None and builder is not None:build=builder.report
        count=lambda op:sum(x['op']==op for row in records for x in row['native'] or [])
        report={'schema':'trnm.model-evidence-admission-owner-qualification.v1','status':'PASS' if passed else 'FAIL',
          'native_build':build,'original_build':original_build,'original_execution':original_execution,
          'integrity_controls':integrity_results,'projection_controls':projection_results,'image_controls':image_results,'compressor_controls':compressor_results,'kernel_controls':kernel_results,
          'source_after':source_after,'primary_error':primary,'cleanup_errors':cleanups,'elapsed_ns':time.monotonic_ns()-started,
          'producer_cases':len(produced),'evidence_producer_cases':len(extra),'positive_gain_producers':sum(row['evidence']['score']>0 for row in materials),
          'histories':len(records),'commands':sum(len(row['native'] or []) for row in records),
          'model_queries':count(28)+count(29),'model_admissions':count(30),'candidate_stages':count(31),'evidence_stages':count(32),
          'evidence_statuses':sorted({x['status'] for row in records for x in row['native'] or [] if x['op']==32}),
          'corpus':None if corpus is None else identity(corpus),
          'controls':[{'name':row['name'],'status':row['status'],'failure':row['failure'],'commands':len(row['native'] or [])} for row in records],
          'scope':{'same_process_private_state_and_view':True,'original_tag24_contiguous_prefix':True,
             'actual_model_evolution_admit':True,'actual_model_evidence_admit':True,
             'actual_source_quota_and_evidence_record_mutation':True,'complete_control_model_inference':True,
             'actual_view_point_reads_and_complete_prefixes':True,'post_admit_refusal_retains_original_partial_writes':True,
             'fixed_source_development_policy':True,'caller_hashes_are_authority':False,
             'ordinary_typed_context_and_diagnostic_limits':True,'final_contribution_inserted':False,
             'public_evaluation_freeze_executed':False,'pq_evaluator_pinning_executed':False,
             'outer_transactional_atomicity':False,'full_tag24_accepted':False,'installed_configuration_authority':False,
             'whole_node_replacement':False,'whole_ci_pass':False,'runtime_host_model_or_score_proxy':False}}
        base.write_json(output/'report.json',report)
        print(json.dumps({k:report[k] for k in ('status','histories','commands','model_queries','model_admissions','candidate_stages','evidence_stages',
              'evidence_producer_cases','positive_gain_producers','evidence_statuses','source_after','primary_error')},sort_keys=True),flush=True)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--target-dir',type=Path)
    args=parser.parse_args();return int(qualify(args.output,args.target_dir)['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())
