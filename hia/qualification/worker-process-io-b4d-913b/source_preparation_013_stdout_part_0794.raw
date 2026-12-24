"""Score the pinned public BoolQ subset; publish row hashes, not passage text."""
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
ARTIFACTS={'initialized':'9c0a398b30163bd48c4e8fb1e02f7b77c6bd3239e5084453ce292ea4fd85f7e1',
'confounded':'a746fd8dca7ff0e8550563a49367239d2be79186c834d917784927a7f43b908a',
'balanced':'66c51167b137de14cbde2060bd30057dd00a0e0658326d6b7243d6e7f914d556'}
CONTRACTS={'initialized':'72624967da63761b58267edee01640921daeb8a6a2aa15b41da6ec35a0fc9f33',
'confounded':'b38e704a709e29c499b27cb20a2a79e14ee66b262cab9f2d6fb74264dc054f74',
'balanced':'a0e755ebb07d27983aeeebea5db3c9fd0856371f6743b76ae4b01aab65a085aa'}
WORKER_SHA='bd332677a78cf63d217f06b7f8acf38d69e7ba753dbcc3585006cbbb376f8f72'
BLOCK_SHA='41570993383f573f4c013260344e49e76e521a5fd39178ffcc8c123f4984f84b'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def wilson(correct,total):
    z=1.959963984540054
    p=correct/total
    denom=1+z*z/total
    center=(p+z*z/(2*total))/denom
    radius=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/denom
    return [center-radius,center+radius]


def compare(left,right):
    wins=sum(a and not b for a,b in zip(left,right));losses=sum(not a and b for a,b in zip(left,right))
    n=wins+losses
    p=min(Fraction(1),Fraction(2*sum(math.comb(n,k) for k in range(min(wins,losses)+1)),2**n)) if n else Fraction(1)
    return dict(wins=wins,losses=losses,ties=len(left)-n,exact_two_sided_mcnemar=[p.numerator,p.denominator])


def score(prompts,answers,selection,protocol,observations):
    sel=runtime.read_json(selection);prereg=runtime.read_json(protocol)
    assert sha(selection)==prereg['selection_sha256']
    assert sha(prompts)==sel['prompt_roster_sha256']==prereg['prompts_sha256']
    assert sha(answers)==sel['answer_roster_sha256']==prereg['answers_sha256']
    p=runtime.read_json(prompts)['records'];a=runtime.read_json(answers)['records'];m=sel['rows']
    assert len(p)==len(a)==len(m)==64 and [x['id'] for x in p]==[x['id'] for x in a]
    assert [x['rank_sha256'] for x in m]==sorted(x['rank_sha256'] for x in m)
    rows=[]
    for query,answer,src in zip(p,a,m):
        assert query['id']==f'boolq-dev-row-{src["index"]:04d}' and answer['expected_output']==src['answer']
        assert hashlib.sha256(query['prompt'].encode()).hexdigest()==src['prompt_sha256']
        rows.append(dict(src,id=query['id']))
    identities={};tokenization=None
    for arm,d in observations.items():
        obs=d/'worker/actual-receipt.json';sup=d/'supervisor.json';r=runtime.read_json(obs);s=runtime.read_json(sup)
        assert s['outcome']==r['outcome']=='success' and s['exit_code']==0 and not s['stop_reason']
        assert r['authority']==inherited.NO_AUTHORITY and r['input_sha256']==sha(prompts) and r['profile']==PROFILE
        assert r['original_worker_sha256']==WORKER_SHA and r['original_math_block_sha256']==BLOCK_SHA
        assert r['artifact']==ARTIFACTS[arm] and r['contract']==CONTRACTS[arm]
        assert [x['id'] for x in r['results']]==[x['id'] for x in a]
        assert r['actions']==[dict(action_id='no',completion='no'),dict(action_id='yes',completion='yes')]
        current=dict(action_tokens=r['action_tokens'],alternate_tokenization_not_scored=r['alternate_tokenization_not_scored'])
        assert current['action_tokens']==[[4607],[10407]]
        if tokenization is None:tokenization=current
        assert current==tokenization
        for row,res in zip(rows,r['results']):
            value=res['prediction'];q=value['scores_q32'];bits=value['scores_float32_le_bytes']
            assert value['input_tokens']==row['prompt_tokens'] and value['token_ids']==current['action_tokens']
            decoded=[struct.unpack('<f',bytes.fromhex(x))[0] for x in bits]
            assert [x.hex() for x in decoded]==value['scores_float32_hex']
            assert [round(x*2**32) for x in decoded]==q
            selected='tie' if q[0]==q[1] else 'no' if q[0]>q[1] else 'yes'
            assert value['chosen']==selected
            row[arm]=dict(value,correct=selected==row['answer'])
        identities[arm]=dict(profile=r['profile'],contract=r['contract'],artifact=r['artifact'],receipt_sha256=sha(obs),supervisor_sha256=sha(sup),analysis_source_sha256=r['analysis_source_sha256'])
    labels=Counter(x['answer'] for x in rows)
    majority=max(labels.values())
    scores={}
    for arm in ARMS:
        correct=sum(x[arm]['correct'] for x in rows)
        per_label={k:sum(x[arm]['correct'] for x in rows if x['answer']==k) for k in ('yes','no')}
        scores[arm]=dict(correct=correct,total=64,accuracy=correct/64,wilson95=wilson(correct,64),
            total_by_label=dict(labels),correct_by_label=per_label,
            balanced_accuracy=sum(per_label[k]/labels[k] for k in ('yes','no'))/2,
            chosen=dict(Counter(x[arm]['chosen'] for x in rows)),
            global_argmax_is_bare_action=sum(x[arm]['global_first_token_id'] in (4607,10407) for x in rows))
    paired={l+'_vs_'+r:compare([x[l]['correct'] for x in rows],[x[r]['correct'] for x in rows]) for l,r in [('balanced','confounded'),('balanced','initialized'),('confounded','initialized')]}
    return dict(schema='trnm-public-boolq-action-score-readback-v1',profile=PROFILE,selection_sha256=sha(selection),
        protocol_sha256=sha(protocol),tokenization=tokenization,labels=dict(labels),majority_baseline_correct=majority,
        majority_baseline_accuracy=majority/64,majority_baseline_wilson95=wilson(majority,64),
        scores=scores,paired=paired,identities=identities,rows=rows,authority=inherited.NO_AUTHORITY)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('prompts','answers','selection','protocol','output',*ARMS):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    value=score(args.prompts,args.answers,args.selection,args.protocol,{arm:getattr(args,arm) for arm in ARMS})
    with args.output.open('x') as f:json.dump(value,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({k:value[k] for k in ('labels','majority_baseline_correct','scores','paired','tokenization')},sort_keys=True))
if __name__=='__main__':main()
