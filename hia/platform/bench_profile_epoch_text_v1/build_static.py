"""Reproduce the exact existing HIA Bench public epoch decimal static archive."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'hia/src/bench/text.hepta'
COMPILER_SHA='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
PINS={
 'selfhost.original.o': (19160,'08d2b332f9342dde5000341b8d781c961e86cd1881cc28815173ee4df6e48f36'),
 'profile_epoch_text.o': (19192,'727047c3f5c56f7fa4cfb3afcd1ea44de07e90edb734f996011776adc9a0f349'),
 'libtrnm_bench_profile_epoch_text_hia.a': (19448,'5276c2a7ac7faffa0178d33ace3bc601c5c373bd2bbabef80e748083164867a0'),
}

def identity(data):return len(data),hashlib.sha256(data).hexdigest()
def check(path):
    if path.is_symlink() or identity(path.read_bytes())!=PINS[path.name]:
        raise ValueError('static artifact identity differs: '+path.name)
def command(*args):
    return subprocess.run(args,check=True,capture_output=True,timeout=30).stdout

def build(output,compiler):
    output=Path(output).absolute()
    if output.exists() or output.is_symlink() or ROOT in output.parents or output.parent.resolve()!=output.parent:
        raise ValueError('output must be new external directory')
    output.mkdir(mode=0o700)
    subprocess.run(['bash','scripts/project-preflight.sh'],cwd=ROOT,check=True)
    sys.path.insert(0,str(ROOT))
    from hia.tools.toolchain import build_native
    original=output/'selfhost.original.o'
    receipt,_=build_native(SOURCE,original,byte_exports=('f0',),kind='object',backend='selfhost',
                          compiler=compiler,compiler_sha256=COMPILER_SHA)
    check(original)
    renamed=output/'profile_epoch_text.o'
    command('objcopy','--redefine-sym','f0=trnm_bench_profile_epoch_text_hia_v1',original,renamed)
    check(renamed)
    if command('nm','-g',renamed).decode().split()!=['0000000000000000','T','trnm_bench_profile_epoch_text_hia_v1'] or command('nm','--undefined-only',renamed):
        raise ValueError('native object symbol closure differs')
    archive=output/'libtrnm_bench_profile_epoch_text_hia.a'
    command('ar','crsD',archive,renamed);check(archive)
    if command('ar','t',archive).decode().splitlines()!=[renamed.name] or command('ar','p',archive,renamed.name)!=renamed.read_bytes():
        raise ValueError('native archive member identity differs')
    expected=ROOT/'trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex'
    if expected.is_symlink() or expected.read_bytes()!=(archive.read_bytes().hex()+'\n').encode():
        raise ValueError('tracked static archive identity differs')
    public={k:receipt[k] for k in ('compiler_sha256','compiler_wire_sha256','object_sha256','chain_migration')}
    public.update(schema='trnm.bench.profile-epoch-text.static.v1',artifacts=PINS,status='emitted_not_executed',production_activation=False)
    (output/'receipt.json').write_text(json.dumps(public,sort_keys=True,indent=2)+'\n')
    print(json.dumps(public,sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);parser.add_argument('--compiler',required=True)
    args=parser.parse_args();build(args.output,args.compiler)
