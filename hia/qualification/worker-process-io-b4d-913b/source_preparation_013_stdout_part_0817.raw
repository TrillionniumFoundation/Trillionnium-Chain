"""Select fixed length-eligible public BoolQ validation rows without model outputs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import llm_runtime_security_torch213_candidate_v1 as profile
import llm_python_runtime_torch213_profile as python_runtime
import llm_runtime_pilot as runtime
import llm_base_material as material

SEED=b'trnm-boolq-dev-length128-public-v1'
N=64
SCHEMA='trnm-public-boolq-validation-prompts-v1'


def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def norm(text):return ' '.join(text.casefold().strip().rstrip('?').split())
def question_from_training(prompt):
    prefix='Answer with only yes or no. '
    return norm(prompt[len(prefix):] if prompt.startswith(prefix) else prompt)


def load(path,expected,count):
    b=path.read_bytes()
    assert sha(b)==expected
    rows=[json.loads(line) for line in b.splitlines()]
    assert len(rows)==count and [x['index'] for x in rows]==list(range(count))
    assert all(set(x)=={'index','question','answer','passage'} and type(x['question']) is str and type(x['answer']) is bool and type(x['passage']) is str for x in rows)
    return rows


def load_train_questions(path,expected):
    b=path.read_bytes()
    assert sha(b)==expected
    rows=[json.loads(line) for line in b.splitlines()]
    assert len(rows)==9427 and [x['index'] for x in rows]==list(range(9427))
    assert all(set(x)=={'index','question'} and type(x['question']) is str for x in rows)
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('materials','runtime-snapshot','runtime-snapshot-sha256','train','train-sha256','validation','validation-sha256','confounded','confounded-sha256','balanced','balanced-sha256','output'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    value=python_runtime.load_snapshot(args.runtime_snapshot,args.runtime_snapshot_sha256)
    python_runtime.configure(value)
    python_runtime.verify_files(value)
    pins=profile.project_pins()
    self_path=str(Path(__file__).resolve())
    guard_pins=dict(pins);guard_pins[self_path]=profile.digest(self_path)
    guard=python_runtime.install_import_guard(value,guard_pins)
    train=load_train_questions(Path(args.train),args.train_sha256)
    dev=load(Path(args.validation),args.validation_sha256,3270)
    used=[]
    for arm in ('confounded','balanced'):
        p=Path(getattr(args,arm)); assert sha(p.read_bytes())==getattr(args,arm+'_sha256')
        used+=runtime.read_json(p)['records']
    training_questions={norm(x['question']) for x in train}
    synthetic_prompts={norm(r['prompt']) for r in used}
    synthetic_questions={question_from_training(r['prompt']) for r in used}
    dev_count=Counter(norm(x['question']) for x in dev)
    verified=material.capture(args.materials,runtime.PUBLIC_FILES,runtime.MODEL,runtime.REVISION,runtime.WEIGHT_SHA)
    tok=material.tokenizer_from_material(verified)
    excluded=Counter(); eligible=[]
    for row in dev:
        q=norm(row['question'])
        if not q or not row['passage']:
            excluded['empty']+=1;continue
        if dev_count[q]>1:
            excluded['duplicate_dev_question']+=1;continue
        if q in training_questions:
            excluded['overlap_official_train_question']+=1;continue
        if q in synthetic_questions:
            excluded['overlap_actual_training_question']+=1;continue
        prompt='Use the passage to answer the question with only yes or no.\nPassage: '+row['passage']+'\nQuestion: '+row['question']
        if norm(prompt) in synthetic_prompts:
            excluded['overlap_actual_training_prompt']+=1;continue
        if not 1<=len(prompt.encode())<=4096:
            excluded['bounded_prompt_bytes']+=1;continue
        text=tok.apply_chat_template([{'role':'user','content':prompt}],tokenize=False,add_generation_prompt=True)
        tokens=tok.encode(text,add_special_tokens=False)
        if not 1<=len(tokens)<=128:
            excluded['full_context_token_cap']+=1;continue
        content_sha=sha(canonical(dict(question=row['question'],passage=row['passage'])))
        key=sha(SEED+b'\0'+row['index'].to_bytes(4,'big')+bytes.fromhex(content_sha))
        eligible.append(dict(index=row['index'],row_sha256=sha(canonical(row)),content_sha256=content_sha,
             prompt_sha256=sha(prompt.encode()),prompt_tokens=len(tokens),rank_sha256=key,answer='yes' if row['answer'] else 'no',prompt=prompt))
    assert len(eligible)+sum(excluded.values())==3270 and len(eligible)>=N
    eligible.sort(key=lambda x:(x['rank_sha256'],x['index']))
    chosen=eligible[:N]
    assert len({x['index'] for x in chosen})==N
    output=Path(args.output);output.mkdir(mode=0o700)
    def save(name,obj):
        p=output/name
        with p.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2,ensure_ascii=False);f.write('\n')
        return sha(p.read_bytes())
    prompts=[dict(id=f'boolq-dev-row-{x["index"]:04d}',prompt=x['prompt']) for x in chosen]
    answers=[dict(id=f'boolq-dev-row-{x["index"]:04d}',expected_output=x['answer']) for x in chosen]
    prompt_sha=save('prompts.json',dict(schema=SCHEMA,scope='public-licensed-boolq-validation',records=prompts))
    answer_sha=save('answers.json',dict(schema='trnm-public-boolq-validation-answers-v1',records=answers))
    public_rows=[{k:v for k,v in x.items() if k!='prompt'} for x in chosen]
    report=dict(schema='trnm-public-boolq-deterministic-selection-v1',seed=SEED.decode(),selected=N,validation_total=3270,
        eligible=len(eligible),excluded=dict(excluded),eligible_labels=dict(Counter(x['answer'] for x in eligible)),
        selected_labels=dict(Counter(x['answer'] for x in chosen)),rows=public_rows,
        prompt_roster_sha256=prompt_sha,answer_roster_sha256=answer_sha,model_profile=profile.profile(pins),
        tokenizer_files_root=runtime.verify_family(runtime.read_json(runtime.FAMILY_PATH))['material_pins']['tokenizer_files_root'],
        source_selection_sha256=profile.digest(self_path),train_question_projection_sha256=args.train_sha256,validation_projection_sha256=args.validation_sha256,
        actual_training_hashes={'confounded':args.confounded_sha256,'balanced':args.balanced_sha256},
        source_license='CC BY-SA 3.0; no passage text distributed in public selection projection')
    python_runtime.verify_loaded(value,guard_pins,guard)
    python_runtime.verify_files(value)
    selection_sha=save('selection.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},sort_keys=True))
    print('selection SHA',selection_sha)


if __name__=='__main__':main()
