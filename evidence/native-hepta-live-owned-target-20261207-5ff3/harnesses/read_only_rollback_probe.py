import pathlib,json,hashlib,sqlite3
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3/stage6/live/owned-attempt-02');case=root/'cases/rollback'
def tree(path):
 return {str(f.relative_to(path)):{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(path.rglob('*')) if f.is_file()}
actual=tree(case/'target');print(json.dumps({'target_top_files':{k:v for k,v in actual.items() if '/' not in k},'node_equals_before':tree(case/'node')==tree(case/'before-node'),'m12_equals_before':(case/'operation.sqlite').read_bytes()==(case/'before-operation.sqlite').read_bytes(),'fresh_checkpoint':json.loads((root/'15-rollback-fresh.stdout').read_bytes())['checkpoint'],'current_receipts':len(json.loads((root/'receipts.json').read_text()))}),flush=True)
