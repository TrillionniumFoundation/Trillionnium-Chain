"""Exercise unchanged local public evaluation code on explicitly synthetic feature vectors."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1',
                  GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='', GIT_OPTIONAL_LOCKS='0',
                  GIT_NO_REPLACE_OBJECTS='1', PYTHONDONTWRITEBYTECODE='1')
import argparse
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
from frontier import check_plan, require, OLD, fair_cutoffs, LIMIT

PANELS = ('evaluation_a', 'evaluation_b', 'consumer')
SIZES = dict(doubleton=(63, 43, 73), disjoint=(64, 44, 74),
             shared=(64, 44, 74), all_singletons=(64, 44, 83))


def digest(text):
    return sha256(text.encode()).hexdigest()


def preflight(repo):
    plan = check_plan()
    rev = plan['revision']
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args])
    require(git('rev-parse', 'HEAD').decode().strip() == rev)
    src = repo/'formal/pon-nakamoto-v1'
    files = ['evaluation.py', 'evaluation_bundle.py', 'model_contract.py', 'ledger.py',
             'contract_wire.py', 'experiments/model_loop.py', 'experiments/settle_model.py',
             'strict_signature.py', 'work_backend.py']
    pins = {}
    paths = [src/p for p in files]
    paths.extend(repo/'config/pon'/p for p in ('ledger-v1.json', 'work-profile-v1.json',
                                               'model-family-v1.json'))
    paths.append(repo/'config/portability-inventory-v1.json')
    for file in paths:
        name = file.relative_to(repo).as_posix()
        raw = git('show', rev+':'+name)
        require(file.read_bytes() == raw)
        pins[name] = sha256(raw).hexdigest()
    corpus = git('ls-tree', '-r', '--name-only', rev).decode().splitlines()
    manifest = json.loads(paths[-1].read_bytes())
    by = {k: [] for k in ('M00', 'M04', 'M10')}
    for p in manifest['packages']:
        if p['module'] in by:
            by[p['module']].extend(x for x in corpus if x.startswith(p['path']+'/src/')
                and x.endswith('.rs') and '/tests/' not in x and not x.endswith('/tests.rs'))
    require(tuple(map(len, by.values())) == OLD)
    require(len(set(sum(by.values(), []))) == sum(OLD))
    sys.path.insert(0, str(src))
    return dict(revision=rev, inputs=pins, exposed_paths=list(OLD))


def assess_checks():
    from evaluation import assess, CONTROL_ORDER, select_reference, MAX_ROWS, MAX_GROUPS
    t, _ = fair_cutoffs()
    require(MAX_ROWS == 32768 and MAX_GROUPS == 4096)
    def assess_counts(w, l, n):
        r = [{'file': str(i), 'id': str(i), 'label': 1} for i in range(n)]
        a = assess(r, [1]*w+[0]*(n-w), [0]*w+[1]*l+[0]*(n-w-l))
        expect = n >= 20 and w >= t[w+l]
        require(a['cluster_gate'] == expect)
        require(a['exploratory_score'] == ((w-l)*1000000//n if expect else 0))
        require(not a['public_reward_eligible'] and not a['future_window_observed'])
        return int(expect)
    total = 0
    passed = 0
    for w in range(21):
        for l in range(21-w):
            passed += assess_counts(w, l, 20)
            total += 1
    require(not assess_counts(19, 0, 19))
    thresholds = 0
    for d in range(7, LIMIT+1):
        for w in [t[d]-1, t[d]]:
            assess_counts(w, d-w, max(d, 20))
            thresholds += 1
    tiny = {}
    for first in (251, 250, 249, 248):
        rows, pred, control = [], [], []
        for g, size in enumerate([first]+[250]*9+[25]+[1]*9):
            for j in range(size):
                rows.append({'file': str(g), 'id': f'{g}-{j}', 'label': 1})
                pred.append(int(g < 10 and j == 0))
                control.append(int(g == 10 and j == 0))
        r = assess(rows, pred, control)
        m = (F(1, first) - F(1, 250))/20
        require(F(r['mean_gain_numerator'], r['mean_gain_denominator']) == m)
        require(r['cluster_gate'] == (m > 0) and r['exploratory_score'] == int(max(0, m)*10**6))
        tiny[str(first)] = dict(mean=str(m), gate=r['cluster_gate'], score=r['exploratory_score'])
    rows = [{'file': 'cal', 'id': 'x', 'label': 0}]
    control = {k: [0] for k in CONTROL_ORDER}
    name, _ = select_reference(rows, control)
    require(name == 'current')
    return dict(triangle_cases=total, triangle_passes=passed, cutoff_boundary_checks=thresholds,
                all_control_tie=name, tiny_gain=tiny, nineteen_unanimous_pass=False)


def synthetic_models():
    from ledger import FAMILY
    def matrix():
        return [[0]*257 for _ in range(3)]
    current = dict(schema='hepta-source-owner-linear-256-v1', family=FAMILY.hex(), scale=1024,
                   source='synthetic-evaluator-fixture-no-training', base=matrix(), router=matrix(),
                   deltas=[matrix() for _ in range(3)], classes=['M00', 'M04', 'M10'],
                   feature='signed-token-hash-256-clipped8-plus-bias-v1')
    for j in range(12):
        current['base'][(j+1) % 3][j] = 1
    cand = deepcopy(current)
    for j in range(12):
        label = j % 3
        expert = j//3 if j < 9 else label
        cand['router'][expert][j] = 1
        if j < 9:
            for e in range(3):
                target = label if expert == e else (label+1) % 3
                cand['deltas'][e][target][j] = 3
        else:
            cand['deltas'][expert][label][j] = 9
    return current, cand, [[2*x for x in row] for row in current['base']]


def partitions(mode):
    # Synthetic slot names and class/route indicators. No Git files and no real examples.
    parts = {p: [] for p in (*PANELS, 'train', 'calibration')}
    assignments = {0: 'consumer', 1: 'evaluation_a', 2: 'evaluation_b', 3: 'calibration'}
    for label, size in enumerate(SIZES[mode]):
        paths = [f'synthetic-{mode}-{label}-{k}' for k in range(size)]
        for rank, name in enumerate(sorted(paths, key=digest)):
            parts[assignments.get(rank % 10, 'train')].append((label, name))
    index = 0
    rows = {}
    for phase, items in parts.items():
        if phase == 'calibration' and len(items) < 20:
            items += items[:20-len(items)]
        if phase in PANELS:
            if mode == 'doubleton':
                items.insert(0, items[0])
            if len(items) == 21:
                routes = [0, 1, 2]*7
            else:
                favored = PANELS.index(phase) if mode == 'disjoint' else int(phase == 'consumer')*2
                routes = [favored]*8+[(favored+1) % 3]*6+[(favored+2) % 3]*6
        else:
            routes = [0]*len(items)
        out = []
        for (label, name), route in zip(items, routes, strict=True):
            x = [0]*257
            x[3*route+label if phase in PANELS else 9+label] = 1
            x[12:21] = [(index >> b) & 1 for b in range(9)]
            x[-1] = 8
            text = json.dumps([mode, phase, label, x])
            out.append(dict(file=name, split=phase, label=label, x=x,
                            id=digest(f'fixture-{mode}-{index}'), source_content_sha256=digest(text)))
            index += 1
        rows[phase] = out
    require(all(len(part) >= 20 for part in rows.values()))
    require(index == len({tuple(t['x']) for r in rows.values() for t in r}))
    return rows


def witness(mode):
    from evaluation_bundle import control_models, freeze_bundle, verify_bundle, evaluate_bundle, artifact_id
    parts = partitions(mode)
    current, cand, pooled = synthetic_models()
    controls = control_models(current, cand, parts['calibration'], pooled)
    # This 40-character identifier is a synthetic descriptor digest, never a source commit.
    raw, token = freeze_bundle(source_commit=digest('synthetic-'+mode)[:40],
        round_number=1, parent_release='0'*64, current=current, candidate=cand,
        controls=controls, partitions=parts)
    b = verify_bundle(raw, token, expected_parent=artifact_id(current))
    require(b['selected'] == 'mean_merge')
    require(b['control_macro_scores']['mean_merge'] == ['1', '1'])
    require(all(n != d for k, (n, d) in b['control_macro_scores'].items() if k != 'mean_merge'))
    rows = {k: len(v) for k, v in parts.items()}
    files = {k: len({x['file'] for x in v}) for k, v in parts.items()}
    require(sum(files.values()) == sum(SIZES[mode]))
    details = {}
    eligible = []
    predictions = 0
    for phase in PANELS:
        r = evaluate_bundle(raw, token, parts[phase], phase,
                            calibration_rows=parts['calibration'], expected_parent=artifact_id(current))
        require(r['predictions'] == [row['label'] for row in parts[phase]])
        require(not (r['public_reward_eligible'] or r['ordinary_hepta_entry'] or r['independent_accepted']))
        require(r['control_correct']['mean_merge'] == 0)
        assessments = [r['primary']]+r['marginal']
        require(all(not (a['future_window_observed'] or a['public_reward_eligible']) for a in assessments))
        stats = [[a['wins'], a['losses'], a['exploratory_score']] for a in assessments]
        require(stats[0] == [files[phase], 0, 1000000])
        eligible.append({i for i, (_, _, score) in enumerate(stats[1:]) if score > 0})
        details[phase] = stats
        work = r['value_claim']['verification']
        require(work['evaluation_prediction_rows'] == 8*rows[phase])
        require(work['calibration_prediction_rows'] == 4*rows['calibration'])
        predictions += work['evaluation_prediction_rows']+work['calibration_prediction_rows']
    shared = sorted(eligible[0] & eligible[1])
    expected = {'disjoint': [], 'shared': [0], 'doubleton': [0, 1, 2], 'all_singletons': [0, 1, 2]}
    require(shared == expected[mode])
    require((len(set.intersection(*eligible)) == 3) == (mode in ('doubleton', 'all_singletons')))
    return dict(sizes=SIZES[mode], files=files, rows=rows, evaluation_model_rows=predictions,
                synthetic_bundle_sha256=sha256(raw).hexdigest(), controls=b['control_macro_scores'],
                selected=b['selected'], wins_losses_scores=details, common_positive_marginals_AB=shared,
                all_twelve_positive=all(len(x) == 3 for x in eligible), authorized=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, required=True)
    source = preflight(p.parse_args().repo.resolve(strict=True))
    data = dict(source=source, comparison=assess_checks(),
                synthetic={k: witness(k) for k in SIZES}, actual_new_independent_observations=0)
    print(json.dumps(data, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
