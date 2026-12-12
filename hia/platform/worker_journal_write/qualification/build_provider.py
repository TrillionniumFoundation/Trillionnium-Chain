"""Build a qualification-only real-kernel getrandom forwarding provider."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import time


def sha(raw):return hashlib.sha256(raw).hexdigest()


def build(source,out):
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    raw=source.read_bytes();assert sha(raw)=='8b90364bc2be75ec57cedb486df541542dc52b095612e3c9481967fe8ada3e88'
    (out/'entropy_provider.c').write_bytes(raw)
    tools={name:Path('/usr/bin',name).resolve(strict=True) for name in ('cc','ld','nm','readelf','objdump')}
    identities={name:{'path':str(path),'sha256':sha(path.read_bytes())} for name,path in tools.items()}
    (out/'tools').mkdir()
    for name,path in tools.items():(out/'tools'/name).write_bytes(path.read_bytes())
    commands=[]
    def run(name,args):
        started=time.monotonic()
        try:
            p=subprocess.run(list(map(str,args)),capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
            stdout,stderr,code,timed=p.stdout,p.stderr,p.returncode,False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,code,timed=error.stdout or b'',error.stderr or b'',None,True
        (out/(name+'.stdout.raw')).write_bytes(stdout);(out/(name+'.stderr.raw')).write_bytes(stderr)
        receipt={'label':name,'argv':list(map(str,args)),'exit_code':code,'timed_out':timed,
                 'timeout_seconds':30,'seconds':time.monotonic()-started,
                 'environment':{'PATH':'/usr/bin:/bin','LC_ALL':'C'},
                 'stdout_sha256':sha(stdout),'stderr_sha256':sha(stderr)}
        (out/(name+'.command.json')).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
        commands.append(receipt)
        assert code==0 and not timed and not stderr,(name,stderr)
        return stdout
    run('compile',[tools['cc'],'-c','-fPIC','-O2','-Wall','-Wextra','-Werror',out/'entropy_provider.c','-o',out/'provider.o'])
    traced=run('link',[tools['ld'],'-m','elf_x86_64','-shared','-z','defs','-z','noexecstack','-z','relro','-z','now','--build-id=none','-t',out/'provider.o','-lc','-o',out/'entropy-provider.so']).decode().splitlines()
    assert traced[0]==str(out/'provider.o')
    (out/'platform-inputs').mkdir();platform={}
    for index,name in enumerate(traced[1:]):
        path=Path(name);assert path.is_absolute() and path.is_file()
        raw_input=path.read_bytes()
        if name in platform:
            assert platform[name]['sha256']==sha(raw_input),'Provider platform input changed while linking'
            continue
        target=out/'platform-inputs'/str(index);target.write_bytes(raw_input)
        platform[name]={'retained':str(target.relative_to(out)),'bytes':len(raw_input),'sha256':sha(raw_input)}
    symbols=run('symbols',[tools['nm'],'-D',out/'entropy-provider.so']).decode().splitlines()
    assert [r.split()[-1] for r in symbols if ' T ' in r]==['getrandom'],symbols
    assert [r.split()[-1].split('@')[0]for r in symbols if ' U ' in r]==['syscall'],symbols
    run('instructions',[tools['objdump'],'-dr','-Mintel',out/'provider.o'])
    run('headers',[tools['readelf'],'-lWd',out/'entropy-provider.so'])
    assert all(sha(path.read_bytes())==identities[name]['sha256']for name,path in tools.items())
    proof={'status':'PASS','purpose':'qualification-only transparent real SYS_getrandom forwarding',
        'runtime_product_dependency':False,'successful_values_fabricated':False,'source_sha256':sha(raw),
        'object_sha256':sha((out/'provider.o').read_bytes()),'image_sha256':sha((out/'entropy-provider.so').read_bytes()),
        'tools':identities,'commands':commands,'platform_inputs':platform}
    (out/'build.json').write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
    return out/'entropy-provider.so',proof


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();_,result=build(a.source,a.output);print(json.dumps(result,sort_keys=True))
