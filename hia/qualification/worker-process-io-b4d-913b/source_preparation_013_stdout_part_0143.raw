"""Reproduce the exact existing HIA PQ public signature verifier static archive."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'hia/src/crypto/pq_auth_verify.hepta'
COMPILER_SHA='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
PINS={
 'selfhost.original.o': (124904,'f6694853a160c32a04369256c20834c89a2d5afe38c0d5c11ebae653899bc814'),
 'pq_public_signature.o': (124944,'419b10b61f074338e4fcbae9b58e56f99b34c7efcc9811a13bba95676725e21e'),
 'libtrnm_pq_public_signature_verify_hia.a': (125204,'b4311a673d47ca6b6383dec282d086172a74a1ee2498a778029a6f5b1641a7e4'),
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
    renamed=output/'pq_public_signature.o'
    command('objcopy','--redefine-sym','f0=trnm_pq_public_signature_verify_hia_v1',original,renamed)
    check(renamed)
    if command('nm','-g',renamed).decode().split()!=['0000000000000000','T','trnm_pq_public_signature_verify_hia_v1'] or command('nm','--undefined-only',renamed):
        raise ValueError('native object symbol closure differs')
    archive=output/'libtrnm_pq_public_signature_verify_hia.a'
    command('ar','crsD',archive,renamed);check(archive)
    if command('ar','t',archive).decode().splitlines()!=[renamed.name] or command('ar','p',archive,renamed.name)!=renamed.read_bytes():
        raise ValueError('native archive member identity differs')
    expected=ROOT/'trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex'
    if expected.is_symlink() or expected.read_bytes()!=(archive.read_bytes().hex()+'\n').encode():
        raise ValueError('tracked static archive identity differs')
    public={k:receipt[k] for k in ('compiler_sha256','compiler_wire_sha256','object_sha256','chain_migration')}
    public.update(schema='trnm.pq.public-signature-verify.static.v1',artifacts=PINS,status='emitted_not_executed',production_activation=False)
    (output/'receipt.json').write_text(json.dumps(public,sort_keys=True,indent=2)+'\n')
    print(json.dumps(public,sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);parser.add_argument('--compiler',required=True)
    args=parser.parse_args();build(args.output,args.compiler)
