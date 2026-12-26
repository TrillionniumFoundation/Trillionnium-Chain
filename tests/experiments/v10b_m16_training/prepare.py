from pathlib import Path
import hashlib,os,sys,subprocess,json
HERE=Path(__file__).resolve().parent
def require(ok,what='source identity'):
    if not ok: raise ValueError(what)
def digest(b): return hashlib.sha256(b).hexdigest()
def load(d):return json.loads(d.read_bytes())
def freeze(repo,stage):
    plan=HERE/'PROTOCOL.json'
    require(digest(plan.read_bytes())=='28b4ad2cb0256a1a315974d483abb9fb0144241c9803f1c34e9c0ead53a76a76')
    revision=load(plan)['source']
    def git(*cmd): return subprocess.check_output(['git','-C',repo,*cmd])
    require(git('rev-parse','HEAD').decode().strip()==revision)
    prefix='formal/pon-nakamoto-v1/'
    src=repo/prefix
    inputs={}
    for path in ['config/portability-inventory-v1.json','config/pon/module-maturity-v1.json','config/pon/module-contracts-v1.json']+[prefix+n for n in ['experiments/model_loop.py','model_contract.py','evaluation.py','evaluation_bundle.py','contract_wire.py','ledger.py']]:
        b=git('show',revision+':'+path); require(b==(repo/path).read_bytes()); inputs[path]=digest(b)
    sys.path.insert(0,str(src/'experiments'))
    import model_loop as owner
    require(owner.ROOT==repo)
    rows=owner.corpus(revision)
    train=stage/'independent'
    train.mkdir()
    for role in ['train','calibration']:
        path=train/(role+'.json')
        path.write_text(json.dumps([r for r in rows if r['split']==role])+'\n')
        path.chmod(0o400)
    require(len(set(p.name for p in train.iterdir()))==2)
    fitted=subprocess.check_output([sys.executable,'-B',HERE/'reference_fit.py'],cwd=train,timeout=60)
    with (stage/'independent.json').open('xb') as f:f.write(fitted)
    (stage/'sources.json').write_text(json.dumps(dict(source_sha256=inputs,independent_sha256=digest(fitted),revision=revision),sort_keys=True))
    return owner,revision
if __name__=='__main__':
    p=Path(sys.argv[2]).resolve();p.mkdir(mode=0o700);freeze(Path(sys.argv[1]).resolve(),p)
