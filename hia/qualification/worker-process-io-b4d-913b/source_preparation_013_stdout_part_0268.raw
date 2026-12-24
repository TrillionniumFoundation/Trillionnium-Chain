"""Deterministic exact-match readback for the fixed public held-out roster."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import math
import json
from pathlib import Path

import llm_inherited_runtime as inherited
import llm_runtime_pilot as runtime

PROMPTS_SHA='f79d78004eb445bd2ddf9a385fa1c82012b8c257e8ed76efa52d628dcd2a2d3c'
ANSWERS_SHA='63fbd977e4840d9b542d8d5c447d14089cb24a8b4b2f061b9932cc979df09d36'
ARMS=('initialized','confounded','balanced')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(prompts,answers,observations):
    assert sha(prompts)==PROMPTS_SHA and sha(answers)==ANSWERS_SHA
    p=runtime.read_json(prompts)['records']; a=runtime.read_json(answers)['records']
    assert len(p)==len(a)==32 and [x['id'] for x in p]==[x['id'] for x in a]
    assert Counter((x['family'],x['expected_output']) for x in a)==Counter({('numeric','yes'):8,('numeric','no'):8,('uppercase','yes'):8,('uppercase','no'):8})
    all_rows=[dict(x,prompt=y['prompt']) for x,y in zip(a,p)]
    identities={}
    for arm, d in observations.items():
        sup=d/'supervisor.json'; obs=d/'worker/actual-receipt.json'
        status=runtime.read_json(sup); receipt=runtime.read_json(obs)
        assert status['outcome']==receipt['outcome']=='success' and status['exit_code']==0 and not status['stop_reason']
        assert receipt['authority']==inherited.NO_AUTHORITY and receipt['input_sha256']==PROMPTS_SHA
        assert receipt['initialized_control']==(arm=='initialized')
        assert [x['id'] for x in receipt['results']]==[x['id'] for x in a]
        for row,query,result in zip(all_rows,p,receipt['results']):
            pred=result['prediction']
            assert pred['task']==runtime.identity(query) and pred['artifact']==receipt['artifact']
            assert pred['response']['contract']==receipt['contract'] and pred['actual_device']=='cpu'
            assert type(pred['response']['decoded_outputs']) is list and len(pred['response']['decoded_outputs'])==1
            answer=pred['response']['decoded_outputs'][0]
            row[arm]=dict(output=answer,correct=answer==row['expected_output'],logits_sha256=pred['logits_sha256'],
                          generated_token_ids=pred['response']['generated_token_ids'])
        identities[arm]=dict(profile=receipt['profile'],contract=receipt['contract'],artifact=receipt['artifact'],
                             receipt_sha256=sha(obs),supervisor_sha256=sha(sup))
    assert len({x['profile'] for x in identities.values()})==1
    scores={}
    for arm in ARMS:
        scores[arm]=dict(correct=sum(x[arm]['correct'] for x in all_rows),total=32,
                         families={f:sum(x[arm]['correct'] for x in all_rows if x['family']==f) for f in ('numeric','uppercase')},
                         output_counts=dict(Counter(x[arm]['output'] if x[arm]['output'] in ('yes','no') else 'other' for x in all_rows)))
    paired={}
    for left,right in [('balanced','confounded'),('balanced','initialized'),('confounded','initialized')]:
        wins=sum(x[left]['correct'] and not x[right]['correct'] for x in all_rows)
        losses=sum(not x[left]['correct'] and x[right]['correct'] for x in all_rows)
        n=wins+losses
        exact=min(Fraction(1),Fraction(2*sum(math.comb(n,k) for k in range(min(wins,losses)+1)),2**n)) if n else Fraction(1)
        paired[left+'_vs_'+right]=dict(wins=wins,losses=losses,ties=32-n,exact_two_sided_mcnemar=[exact.numerator,exact.denominator])
    return dict(schema='trnm-public-heldout-exact-score-v1',source_scope='fixed public deterministic fixture, not independent operator authorization',
                scores=scores,paired=paired,identities=identities,rows=all_rows,authority=inherited.NO_AUTHORITY)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prompts',type=Path,required=True)
    parser.add_argument('--answers',type=Path,required=True)
    for arm in ARMS:parser.add_argument('--'+arm,type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=score(args.prompts,args.answers,{arm:getattr(args,arm) for arm in ARMS})
    with args.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(dict(scores=report['scores'],paired=report['paired']),sort_keys=True))


if __name__=='__main__':main()
