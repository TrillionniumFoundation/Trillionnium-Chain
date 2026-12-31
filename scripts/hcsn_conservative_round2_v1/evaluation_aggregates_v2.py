"""Average seeds within captures, retaining people as repeated-environment clusters."""
import numpy as np
from evaluation_inputs_v2 import FAMILIES, SEEDS


def summarize_families(scores, captures):
    families = {}
    for mode in ('raw', 'conservative'):
        for family in FAMILIES:
            families[mode+'_'+family] = {
                capture: float(np.mean([scores[f'{mode}_{family}_{seed}']['capture_mse'][capture]
                                        for seed in SEEDS])) for capture in captures}
    for key in ('copy_last', 'clipped_constant_velocity'):
        families[key] = scores[key]['capture_mse']
    groups = {'category': {}, 'subject': {}, 'scenario': {}, 'category_scenario': {}}
    for capture in captures:
        _, category, subject, scenario = capture.split('/')
        for key, value in [('category', category), ('subject', subject), ('scenario', scenario),
                           ('category_scenario', category+'/'+scenario)]:
            groups[key].setdefault(value, []).append(capture)
    summary = {}
    for family, rows in families.items():
        summary[family] = {'mean_mse': float(np.mean(list(rows.values()))), 'per_capture_mse': rows,
            **{'per_'+kind+'_mse': {key: float(np.mean([rows[c] for c in members]))
                                    for key, members in mapping.items()} for kind, mapping in groups.items()}}
    comparisons = {}
    references = ['copy_last','clipped_constant_velocity','raw_original_hcsn',
                  'raw_edited_hcsn','raw_original_mlp','conservative_original_mlp']
    for family in FAMILIES:
        candidate = 'conservative_'+family
        for reference in references:
            if reference == candidate:
                continue
            differences = {capture: families[reference][capture]-families[candidate][capture]
                           for capture in captures}
            reference_mean = summary[reference]['mean_mse']
            mean = float(np.mean(list(differences.values())))
            comparisons[candidate+'__vs__'+reference] = {
                'candidate': candidate, 'reference': reference, 'mean_mse_improvement': mean,
                'relative_mse_reduction_percent': 100*mean/reference_mean if reference_mean else None,
                'per_capture_improvement': differences,
                'improved_captures': sum(v>0 for v in differences.values()),
                'worsened_captures': sum(v<0 for v in differences.values()),
                'tied_captures': sum(v==0 for v in differences.values()),
                **{'per_'+kind+'_improvement': {key: float(np.mean([differences[c] for c in members]))
                   for key, members in mapping.items()} for kind, mapping in groups.items()}}
    return summary, comparisons
