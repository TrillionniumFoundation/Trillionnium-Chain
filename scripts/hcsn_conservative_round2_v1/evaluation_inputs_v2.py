"""Strict external roster arrays and the six previously sealed model identities."""
import zipfile
import numpy as np
import torch
from input_io import model_from_state, sha
from video_metrics import parameters_digest

SEEDS = (2993, 2995)
FAMILIES = ('original_hcsn', 'edited_hcsn', 'original_mlp')


def external_windows(root, roster, manifest):
    expected = [(category, subject, scenario) for category in roster['categories']
                for subject in roster['subjects'] for scenario in roster['scenarios']]
    if len(expected) != 60 or manifest['capture_order'] != [list(row) for row in expected]:
        raise ValueError('external capture roster/order changed')
    captures, inputs, targets = [], [], []
    for category in roster['categories']:
        name = 'kth_' + category + '.npz'
        raw = (root/name).read_bytes()
        record = manifest['files'][name]
        if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
            raise ValueError('external array identity changed')
        with np.load(root/name, allow_pickle=False) as archive:
            if archive.files != ['frames']:
                raise ValueError('unexpected external NPZ entries')
            array = archive['frames']
        if array.dtype != np.uint8 or array.shape != (10,24,32,32,3):
            raise ValueError('external array shape/dtype changed')
        video = torch.from_numpy(array.copy()).permute(0,1,4,2,3).float()/255
        order = [(subject, scenario) for subject in roster['subjects'] for scenario in roster['scenarios']]
        for index, (subject, scenario) in enumerate(order):
            captures.append('kth/'+category+'/'+subject+'/'+scenario)
            for start in range(17):
                inputs.append(video[index,start:start+4])
                targets.append(video[index,start+4:start+8])
    return torch.stack(inputs), torch.stack(targets), captures


def load_sealed_models(root, seal):
    expected = {f'{family}_{seed}' for family in FAMILIES for seed in SEEDS}
    if set(seal['policies']) != expected:
        raise ValueError('the complete six-model policy seal is required')
    models = {}
    for name in sorted(expected):
        selected = seal['policies'][name]
        identity = selected['base_model']
        if (selected['validation_guard_passed'] is not True or
                selected['actual_gated_implementation_verified'] is not True):
            raise ValueError('incomplete pre-external selection')
        path = root/identity['file']
        raw = path.read_bytes()
        if sha(raw) != identity['file_sha256']:
            raise ValueError('base checkpoint identity changed')
        if 'member' in identity:
            with zipfile.ZipFile(path) as archive:
                if archive.namelist().count(identity['member']) != 1:
                    raise ValueError('ambiguous checkpoint member')
                raw = archive.read(identity['member'])
        if sha(raw) != identity['state_file_sha256']:
            raise ValueError('checkpoint state identity changed')
        model = model_from_state(identity['kind'], raw)
        if parameters_digest(model) != identity['parameters_digest']:
            raise ValueError('base parameter identity changed')
        policy = selected['policy']
        if not 0 <= policy['alpha_float32'] <= 1 or not 0 <= policy['candidate_index'] < 9:
            raise ValueError('selected policy outside frozen class')
        models[name] = model
    return models
