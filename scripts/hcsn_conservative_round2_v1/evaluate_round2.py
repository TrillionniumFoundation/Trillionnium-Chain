"""Score sealed policies once on the preregistered unused captures; no selection."""
from datetime import datetime
import json
import os
from pathlib import Path
import resource
import time
import numpy as np
import torch
from calibrate_output_v2 import (PREDICTION_TOLERANCE, full_forecast, gated_forecast,
                                metrics, mix_cached, motion_statistic)
from correction_diagnostics_v2 import correction_diagnostics
from evaluation_aggregates_v2 import summarize_families
from evaluation_inputs_v2 import external_windows, load_sealed_models
from input_io import check_inputs, sha, write_json
from patch_models import control_prediction
from video_metrics import parameters_digest


@torch.no_grad()
def main():
    began = time.perf_counter()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    source = Path(__file__).resolve().parent
    binding = json.loads((source/'EVALUATION_BINDING.json').read_bytes())
    root = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    output = Path('artifacts');output.mkdir(mode=0o700,exist_ok=True)
    inputs = check_inputs(root)
    if any(name in inputs for name in ('train.npz','validation.npz')):
        raise ValueError('calibration arrays are forbidden in external evaluation')
    seal_raw = (root/'SEALED_POLICIES_ROUND2.json').read_bytes()
    seal = json.loads(seal_raw)
    if (sha(seal_raw) != binding['policy_seal_sha256'] or
            seal['all_six_policy_selections_complete'] is not True or
            seal['new_external_payload_acquired'] is not False or
            seal['new_external_pixels_decoded'] is not False or
            seal['model_weights_changed'] is not False):
        raise ValueError('pre-external policy seal identity/status changed')
    for name, digest in seal['source_hashes'].items():
        if sha((source/name).read_bytes()) != digest:
            raise ValueError('selected scientific source changed: '+name)
    roster_raw = (source/'HOLDOUT_ROSTER_ROUND2.json').read_bytes()
    if sha(roster_raw) != binding['roster_sha256']:
        raise ValueError('frozen external roster changed')
    roster = json.loads(roster_raw)
    manifest_raw = (root/'EXTERNAL_DATA_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    if (manifest['policy_seal_sha256'] != sha(seal_raw) or
            manifest['roster_sha256'] != binding['roster_sha256'] or
            manifest['capture_plan_sha256'] != binding['capture_plan_sha256'] or
            manifest['decoder_source_sha256'] != binding['decoder_source_sha256'] or
            manifest['acquisition_seal_verified_before_first_payload'] is not True or
            manifest['decode_start']['all_six_policies_sealed_before_first_decoder'] is not True or
            datetime.fromisoformat(manifest['decode_start']['started_at']) < datetime.fromisoformat(seal['created_at'])):
        raise ValueError('external acquisition/decode is not bound to the pre-external seal')
    x, y, captures = external_windows(root,roster,manifest)
    models = load_sealed_models(root,seal)
    scores, windows, costs, diagnostics = {}, {}, {}, {}
    for name in ('copy_last','clipped_constant_velocity'):
        started = time.perf_counter();predicted = control_prediction(name,x)
        costs[name] = {'seconds':time.perf_counter()-started,'control_windows':len(x),'neural_windows':0}
        scores[name], windows[name] = metrics(predicted,y,captures)
    copied = control_prediction('copy_last',x)
    motion_start = time.perf_counter();motion = motion_statistic(x)
    diagnostic_motion_seconds = time.perf_counter()-motion_start
    actual_neural = {'raw_baselines':0,'selected_conservative_policies':0}
    for name, model in models.items():
        selected = seal['policies'][name];policy = selected['policy']
        raw, costs['raw_'+name] = full_forecast(model,x)
        scores['raw_'+name], windows['raw_'+name] = metrics(raw,y,captures)
        actual_neural['raw_baselines'] += len(x)
        predicted, costs['conservative_'+name] = gated_forecast(model,x,policy)
        scores['conservative_'+name], windows['conservative_'+name] = metrics(predicted,y,captures)
        actual_neural['selected_conservative_policies'] += costs['conservative_'+name]['neural_windows']
        expected = mix_cached(raw,copied,motion,policy)
        delta = float((expected-predicted).abs().max())
        if delta > PREDICTION_TOLERANCE:
            raise ValueError('sealed gate and cached forecast disagree; external retuning forbidden')
        detail = correction_diagnostics(name,raw,predicted,copied,y,motion,policy,captures,delta)
        filename = 'CORRECTION_DIAGNOSTICS_'+name+'.json'
        diagnostics[name] = {'name':filename,**write_json(output/filename,detail)}
        if parameters_digest(model) != selected['base_model']['parameters_digest']:
            raise ValueError('external evaluation changed base parameters')
        print(json.dumps({'model':name,'raw_mse':scores['raw_'+name]['mse'],
            'conservative_mse':scores['conservative_'+name]['mse'],
            'active_neural_windows':costs['conservative_'+name]['neural_windows']}),flush=True)
    window_file = write_json(output/'WINDOW_SCORES_ROUND2.json',{
        'schema':'hepta.conservative-round2-window-errors.v1','capture_order':captures,
        'window_starts':list(range(17)),'horizons':[1,2,3,4],'overlapping_windows_independent':False,'scores':windows})
    families, comparisons = summarize_families(scores,captures)
    result = {'schema':'hepta.conservative-round2-external-result.v1','scientific_round':2,
        'policy_seal_sha256':sha(seal_raw),'external_data_manifest_sha256':sha(manifest_raw),
        'binding':binding,'inputs':inputs,'scores':scores,'families':families,'comparisons':comparisons,
        'actual_neural_forward_windows':actual_neural,'control_prediction_windows':2*len(x),
        'windows_per_model_or_policy':len(x),'captures':len(captures),'people_as_clusters':5,
        'model_weights_changed':False,'candidate_selection_in_this_process':False,'training_steps':0,
        'policy_update_steps':0,'source_already_revealed_in_round1':True,'new_people_and_captures':True,
        'seeds_independent_environmental_samples':False,'overlapping_windows_independent':False,
        'full_source_category_cartesian_qualification':False,'stable_cross_source_net_usefulness_claim':False,
        'production_activation':False,'single_sequential_timing_not_controlled_benchmark':True,
        'weights_already_resident':True,'weight_loading_savings_claimed':False,'costs':costs,
        'diagnostic_motion_seconds':diagnostic_motion_seconds,'correction_diagnostics':diagnostics,
        'window_scores_file':{'name':'WINDOW_SCORES_ROUND2.json',**window_file},
        'elapsed_seconds':time.perf_counter()-began,'environment':{'torch':torch.__version__,
            'numpy':np.__version__,'threads':torch.get_num_threads(),'interop_threads':torch.get_num_interop_threads(),
            'affinity':sorted(os.sched_getaffinity(0)),'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    write_json(output/'EXTERNAL_RESULT_ROUND2.json',result)
    print(json.dumps({'complete':True,'neural_windows':actual_neural,
        'family_mse':{name:row['mean_mse'] for name,row in families.items()},'seconds':result['elapsed_seconds']}),flush=True)


if __name__ == '__main__':
    main()
