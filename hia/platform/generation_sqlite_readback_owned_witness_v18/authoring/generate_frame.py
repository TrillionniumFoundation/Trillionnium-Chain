"""Generate the V18 HIA constructor frame from structured authoring."""
import argparse,hashlib,json,os,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'model_state_owner/authoring'))
sys.path.insert(0,os.environ['HIA_TOOLCHAIN_ROOT'])
from structured_ssa import compile_source
from hepta.hia_agent_assembly import assemble_program
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    raw=compile_source((HERE/'frame.dsl.py').read_text(),{},
        program='trnm_generation_owned_witness_frame_v18').encode()
    program=assemble_program(raw).as_dict()
    path=HERE.parent/'frame.hepta'
    if args.check:
        if path.read_bytes()!=raw:raise ValueError('V18 frozen frame differs from actual authoring')
    else:
        with path.open('xb') as stream:stream.write(raw)
    print(json.dumps({'status':'PASS','source_bytes':len(raw),
        'source_sha256':hashlib.sha256(raw).hexdigest(),'functions':len(program['functions']),
        'cross_owner_context_comparison_in_hia':True},sort_keys=True))
if __name__=='__main__':main()
