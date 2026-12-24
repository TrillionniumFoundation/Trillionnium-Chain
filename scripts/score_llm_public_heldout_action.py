"""Fixed public two-action Q32 scoring and comparison with prior greedy evidence."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct

import llm_runtime_pilot as runtime
import llm_inherited_runtime as inherited

ARMS=('initialized','confounded','balanced')
PROFILE='0a9970333edb4e539a93318b3989d751dd1e9479d4457bc24742b36215865554'
GREEDY_SHA='7861ce8e0dc2071dc741e9f80aac4c0cee1f953891463864543eab03df0dc94f'
PROMPT_SHA='f79d78004eb445bd2ddf9a385fa1c82012b8c257e8ed76efa52d628dcd2a2d3c'
ANSWER_SHA='63fbd977e4840d9b542d8d5c447d14089cb24a8b4b2f061b9932cc979df09d36'
WORKER_SHA='bd332677a78cf63d217f06b7f8acf38d69e7ba753dbcc3585006cbbb376f8f72'
BLOCK_SHA='41570993383f573f4c013260344e49e76e521a5fd39178ffcc8c123f4984f84b'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(left,right):
    wins=sum(a and not b for a,b in zip(left,right)); losses=sum(not a and b for a,b in zip(left,right))
    n=wins+losses
    p=min(Fraction(1),Fraction(2*sum(math.comb(n,k) for k in range(min(wins,losses)+1)),2**n)) if n else Fraction(1)
    return dict(wins=wins,losses=losses,ties=len(left)-n,exact_two_sided_mcnemar=[p.numerator,p.denominator])


def score(prompts,answers,greedy,observations):
    assert sha(prompts)==PROMPT_SHA and sha(answers)==ANSWER_SHA and sha(greedy)==GREEDY_SHA
    p=runtime.read_json(prompts)['records']; a=runtime.read_json(answers)['records']; prior=runtime.read_json(greedy)
    assert len(p)==len(a)==len(prior['rows'])==32
    assert [x['id'] for x in p]==[x['id'] for x in a]==[x['id'] for x in prior['rows']]
    rows=[dict(answer,prompt=query['prompt']) for answer,query in zip(a,p)]
    identities={}; tokenization=None
    for arm,d in observations.items():
        obs=d/'worker/actual-receipt.json'; sup=d/'supervisor.json'; r=runtime.read_json(obs); s=runtime.read_json(sup)
        assert s['outcome']==r['outcome']=='success' and s['exit_code']==0 and not s['stop_reason']
        assert r['authority']==inherited.NO_AUTHORITY and r['input_sha256']==PROMPT_SHA and r['profile']==PROFILE
        assert r['original_worker_sha256']==WORKER_SHA and r['original_math_block_sha256']==BLOCK_SHA
        assert r['artifact']==prior['identities'][arm]['artifact'] and r['contract']==prior['identities'][arm]['contract']
        assert [x['id'] for x in r['results']]==[x['id'] for x in a]
        assert r['actions']==[{'action_id':'no','completion':'no'},{'action_id':'yes','completion':'yes'}]
        current=dict(action_tokens=r['action_tokens'],alternate_tokenization_not_scored=r['alternate_tokenization_not_scored'])
        assert len(current['action_tokens'])==2 and all(len(t)==1 for t in current['action_tokens']) and current['action_tokens'][0]!=current['action_tokens'][1]
        if tokenization is None:tokenization=current
        assert current==tokenization
        for row,old,res in zip(rows,prior['rows'],r['results']):
            value=res['prediction']; q=value['scores_q32']; bits=value['scores_float32_le_bytes']
            assert value['token_ids']==current['action_tokens']
            decoded=[struct.unpack('<f',bytes.fromhex(x))[0] for x in bits]
            assert [x.hex() for x in decoded]==value['scores_float32_hex']
            assert [round(x*2**32) for x in decoded]==q and all(-(2**63)<=x<2**63 for x in q)
            selected='tie' if q[0]==q[1] else 'no' if q[0]>q[1] else 'yes'
            assert value['chosen']==selected
            old_id=old[arm]['generated_token_ids'][0][0]
            row[arm]=dict(value,correct=selected==row['expected_output'],prior_greedy_output=old[arm]['output'],
                          prior_greedy_correct=old[arm]['correct'],prior_greedy_first_token_id=old_id,
                          global_first_token_matches_prior_greedy=value['global_first_token_id']==old_id)
        identities[arm]=dict(artifact=r['artifact'],contract=r['contract'],profile=r['profile'],
                             receipt_sha256=sha(obs),supervisor_sha256=sha(sup),analysis_source_sha256=r['analysis_source_sha256'])
    scores={}
    for arm in ARMS:
        scores[arm]=dict(correct=sum(x[arm]['correct'] for x in rows),total=32,
            families={f:sum(x[arm]['correct'] for x in rows if x['family']==f) for f in ('numeric','uppercase')},
            output_counts=dict(Counter(x[arm]['chosen'] for x in rows)),
            same_first_token=sum(x[arm]['global_first_token_matches_prior_greedy'] for x in rows),
            action_vs_greedy=compare([x[arm]['correct'] for x in rows],[x[arm]['prior_greedy_correct'] for x in rows]))
    paired={l+'_vs_'+r:compare([x[l]['correct'] for x in rows],[x[r]['correct'] for x in rows]) for l,r in [
        ('balanced','confounded'),('balanced','initialized'),('confounded','initialized')]}
    return dict(schema='trnm-public-heldout-action-score-readback-v1',profile=PROFILE,original_worker_sha256=WORKER_SHA,
                original_math_block_sha256=BLOCK_SHA,prior_greedy_sha256=GREEDY_SHA,tokenization=tokenization,
                scores=scores,paired=paired,identities=identities,rows=rows,authority=inherited.NO_AUTHORITY)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('prompts','answers','greedy','output',*ARMS):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    result=score(args.prompts,args.answers,args.greedy,{arm:getattr(args,arm) for arm in ARMS})
    with args.output.open('x') as stream:json.dump(result,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps({k:result[k] for k in ('tokenization','scores','paired')},sort_keys=True))


if __name__=='__main__':main()
