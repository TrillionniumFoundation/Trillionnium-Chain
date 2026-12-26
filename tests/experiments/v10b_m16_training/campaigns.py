"""Replay unmodified V10b train/run as separate subprocesses, without writing in the checkout."""
from prepare import HERE,require,load,freeze,Path,json,os,sys,subprocess,digest
def execute(repo,stage):
    stage.mkdir(mode=0o700)
    owner,source=freeze(repo,stage)
    assert owner.ROOT==repo
    program=Path(owner.__file__)
    def call(name,args,seed=23,trace=False):
        cmd=[sys.executable,'-B']+([str(HERE/'traced_owner.py'),str(program),str(stage/(name+'.trace'))] if trace else [str(program)])
        with (stage/(name+'.out')).open('xb') as out,(stage/(name+'.err')).open('xb') as err:
            subprocess.run(cmd+list(map(str,args)),env=dict(os.environ,PYTHONHASHSEED=str(seed)),
                         timeout=120,cwd=stage,stdout=out,stderr=err,check=True)
    for seed in load(HERE/'PROTOCOL.json')['full_runs']:
        name='run-'+str(seed)
        call(name,['--mode','run','--source',source,'--out',stage/name],seed=seed)
    call('owner',['--mode','run','--source',source,'--out',stage/'owner'],trace=True)
    for i in range(3):
        name='node-'+str(i)
        call(name,['--mode','train','--tasks',stage/'independent'/'train.json','--node',i,
                 '--base',stage/'owner'/'base.json','--out',stage/(name+'.json')],trace=True)
    return owner
if __name__=='__main__':
    repo,stage=[Path(v).resolve() for v in sys.argv[1:]]
    execute(repo,stage)
