"""Local round-2 entry: existing declared private inputs and a fresh output root."""
import argparse
import json
import os
from pathlib import Path
import runpy


def required_names(mode):
    names={f'{kind}_{seed}.zip' for kind in ('hcsn','mlp') for seed in (2993,2995)}
    names.update(f'selected_hcsn_{seed}.pt' for seed in (2993,2995))
    if mode=='select':
        names.update(('DATA_MANIFEST.json','train.npz','validation.npz',
                      'R1_SELECTION_RESULT.json','R1_SEALED_MODELS.json'))
    else:
        names.update(('SEALED_POLICIES_ROUND2.json','EXTERNAL_DATA_MANIFEST.json'))
        names.update('kth_'+category+'.npz' for category in
                     ('boxing','handclapping','handwaving','jogging','running','walking'))
    return names


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('select','evaluate'))
    parser.add_argument('--private-inputs',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();os.umask(0o077)
    inputs=args.private_inputs.resolve(strict=True)
    declaration=json.loads((inputs/'TASK_INPUT_MANIFEST.json').read_bytes())
    if {row['name'] for row in declaration['files']}!=required_names(args.mode):
        raise ValueError('all required inputs must be declared, with no other scientific inputs')
    output=args.output.resolve();output.mkdir(mode=0o700,parents=True,exist_ok=False)
    source=Path(__file__).resolve().parent
    os.environ['HEPTA_PRIVATE_INPUT_ROOT']=str(inputs);os.chdir(output)
    script='calibrate_output_v2.py' if args.mode=='select' else 'evaluate_round2.py'
    runpy.run_path(str(source/script),run_name='__main__')


if __name__=='__main__':main()
