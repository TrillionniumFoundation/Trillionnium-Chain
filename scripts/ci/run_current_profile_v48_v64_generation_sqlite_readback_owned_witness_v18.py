#!/usr/bin/env python3
'Execute retained generation-sqlite-readback-owned-witness-v18 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse,json,sys,traceback
from pathlib import Path
import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import run_generation_witness_request_v16 as original_lineage

ROOT=Path(__file__).resolve().parents[2]
ORIGINAL_HEAD='44741f8fbd3315f1a2abdc567d715149cbdac898'
ORIGINAL_RUST_TREE='590c080d68b458b7cfc574ed368bb7bfc271a63c'
COUNTS={'actual_native_readback_calls':14,'actual_native_readback_hia_calls':56,
    'actual_native_current_calls':20,'actual_native_advance_calls':6,
    'actual_native_witness_hia_calls':228,'actual_native_crypto_effects':52,
    'actual_native_physical_callback_calls':150,'actual_native_clock_calls':98,
    'actual_native_owner_context_closes':4,'actual_original_public_readback_calls':7,
    'actual_original_current_comparison_calls':12,'actual_original_advance_comparison_calls':6,
    'actual_service_exchanges':78,'actual_cold_witness_reopens':3}

def qualify(input_receipt,expected_head,output,original_root):
    output=Path(output).resolve()
    original_root=Path(original_root).resolve(strict=True)
    inputs.require(not output.exists() and not output.is_relative_to(ROOT),'Fresh external CI evidence required')
    inputs.require(original_lineage.ROOT==ROOT,'Actual predecessor lineage helper location differs')
    output.mkdir(parents=True)
    result={'schema':'trnm.hia-current-profile.generation-sqlite-readback-owned-witness-v18.v48-v64','status':'FAIL',
        'expected_head':expected_head,'owned_readback_normal_qualified':False,
        'old_results_reused':False,'source_unchanged':False,'full_original_constructor_retired':False,
        'whole_chain_native':False,'production_activation':False}
    before=lineage_before=None
    try:
        prepared,env=current_profile.load_inputs('generation-sqlite-readback-owned-witness-v18', input_receipt,ROOT,expected_head)
        # The preparation receipt also contains settings for its Rust build.
        # Keep those in the receipt and scope them to the unchanged original
        # builder, which explicitly sets them for its own fresh Cargo process.
        # The existing PQ owner's ordinary runtime guard remains unchanged.
        scoped={'RUSTC':prepared['tools']['rustc']['path'],'CARGO_PROFILE_DEV_DEBUG':'0'}
        inputs.require(all(prepared['env'][key]==value and env[key]==value for key,value in scoped.items()),
                       'Prepared original compilation environment changed')
        for key in scoped:del env[key]
        result['prepared_reference_only_environment']=scoped
        inputs.require(inputs.git(original_root,'rev-parse','HEAD').decode().strip()==ORIGINAL_HEAD
            and inputs.git(original_root,'rev-parse','HEAD:trillionnium').decode().strip()==ORIGINAL_RUST_TREE
            and not inputs.git(original_root,'status','--porcelain=v1','--untracked-files=all'),
            'Use the separate genuine clean original Node checkout')
        before=inputs.source_snapshot(ROOT,expected_head);inputs.save(output/'producer-before.json',before)
        lineage_before=original_lineage.lineage_snapshot()
        inputs.save(output/'original-lineage-before.json',lineage_before)
        gate=output/'qualification'
        process=inputs.run(output,'native-owned-readback-service-gate',
            [sys.executable,'-B','-m','hia.platform.generation_sqlite_readback_owned_witness_v18.qualify',
             '--original-root',original_root,'--output',gate],
            cwd=ROOT,env=env,timeout=1800,check=False)
        result['gate_exit_code']=process.returncode
        observed=json.loads((gate/'result.json').read_bytes())
        result['qualification_receipt']=inputs.identity(gate/'result.json')
        inputs.require(process.returncode==0 and observed['schema']=='trnm.generation-owned-witness-readback-normal-gate.v18'
            and observed['status']=='NORMAL_DOMAIN_PASS' and observed['source_layout']=='repository'
            and observed['git_before'][0]==expected_head and observed['git_after']==observed['git_before']
            and observed['source_commit_matches_entire_worktree'] is True
            and observed['git_worktree_before']==observed['git_worktree_after']==[],
            'Actual exact-head owned Witness/readback gate did not pass')
        inputs.require(all(observed[k]==v for k,v in COUNTS.items())
            and set(observed['builds'])==set(observed['backends'])==set(observed['comparisons'])=={'selfhost','direct'},
            'Actual native/original service case roster differs')
        for flag in ('fresh_native_builds','predecessor_hia_sources_preserved',
            'actual_native_owned_composition','all_native_readbacks_before_original_readback_oracle',
            'native_request_pair_before_its_original_comparison','complete_checkpoint_and_readback_fields_equal',
            'explicit_predecessor_normal_case_mapping_verified','raw_execution_streams_unchanged',
            'native_pq_calls_bound_inside_same_image','source_interval_unchanged',
            'original_source_interval_unchanged'):
            inputs.require(observed[flag] is True,'Missing actual observation: '+flag)
        pair=observed['source_pair'];reference=observed['original_build']
        inputs.require(pair['current_native_root']==str(ROOT)
            and pair['actual_original_root']==str(original_root)
            and pair['actual_original_git'][0]==ORIGINAL_HEAD
            and pair['actual_original_git'][2]==ORIGINAL_RUST_TREE
            and pair['original_guard_loaded_from_its_actual_root'] is True
            and pair['original_root_globals_overridden'] is False
            and reference['before']==reference['after']==observed['original_source_recheck']['after']
            and reference['before']['git_worktree']==[],
            'The actual current and original source domains differ')
        for flag in ('previous_native_images_reused','previous_results_reused',
            'original_reference_or_test_policy_modified','original_oracle_results_supplied_to_native',
            'runtime_c_carrier','host_business_decision_proxy','host_crypto_callback_used',
            'whole_chain_native','full_original_constructor_retired','production_activation',
            'external_independent_administration_qualified','all_error_equivalence',
            'inherited_deadline_profile_qualified','late_receipt_timing_experiment','production_authority_pins',
            'external_authenticated_current_provider','new_durable_successor_created_by_native_composition',
            'original_mutation_or_creation_retired','inaccessible_cloud_draft_recovered',
            'cold_historical_cas_retry_accepted'):
            inputs.require(observed[flag] is False,'Actual owned readback scope changed: '+flag)
        current_profile.load_inputs('generation-sqlite-readback-owned-witness-v18', input_receipt,ROOT,expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL',actual_counts=COUNTS,comparisons=observed['comparisons'],
            native_images={k:r['image_identity'] for k,r in observed['builds'].items()},
            predecessor_normal_case_mapping=observed['predecessor_normal_case_mapping'],source_pair=pair,
            original_source_interval_unchanged=observed['original_source_interval_unchanged'])
    except Exception as error:
        result.update(status='FAIL',failure=repr(error));(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after=inputs.source_snapshot(ROOT,expected_head);inputs.save(output/'producer-after.json',after)
                lineage_after=original_lineage.lineage_snapshot()
                inputs.save(output/'original-lineage-after.json',lineage_after)
                inputs.require(before==after and lineage_before==lineage_after,'Actual producer/lineage interval changed')
                result['source_unchanged']=True
            except Exception as error:
                result.update(status='FAIL',source_interval_failure=repr(error))
                (output/'source-interval-failure.txt').write_text(traceback.format_exc())
        if result['status']=='PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS',owned_readback_normal_qualified=True)
        inputs.save(output/'result.json',result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--expected-head',required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--original-root',type=Path,required=True)
    args=parser.parse_args();result=qualify(args.inputs,args.expected_head,args.output,args.original_root)
    print(json.dumps({k:result[k] for k in ('status','expected_head','owned_readback_normal_qualified')}))
    raise SystemExit(0 if result['status']=='PASS' else 1)

if __name__=='__main__':main()
