"""Reproduce the exact existing HIA PQ frame key-ID static archive."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'hia/src/crypto/pq_frame.hepta'
COMPILER_SHA='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
PINS={
 'selfhost.original.o': (185912,'4704a5ca2ddd791d28b38c8e4fac1891a6b49565ab809e88785b638af86cdc6f'),
 'pq_frame_keyid.o': (185936,'138a7d9e74b4cfa67e20511638915375048ad95241c9853048a1a61cfd473a0d'),
 'libtrnm_pq_public_spki_id_hia.a': (186180,'e4fbee7fb578cf9a120b20280f1c28dd135356ea6abc9035425bdd8200c4d1a3'),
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
    renamed=output/'pq_frame_keyid.o'
    command('objcopy','--redefine-sym','f0=trnm_pq_public_spki_id_hia_v1',original,renamed)
    check(renamed)
    if command('nm','-g',renamed).decode().split()!=['0000000000000000','T','trnm_pq_public_spki_id_hia_v1'] or command('nm','--undefined-only',renamed):
        raise ValueError('native object symbol closure differs')
    archive=output/'libtrnm_pq_public_spki_id_hia.a'
    command('ar','crsD',archive,renamed);check(archive)
    if command('ar','t',archive).decode().splitlines()!=[renamed.name] or command('ar','p',archive,renamed.name)!=renamed.read_bytes():
        raise ValueError('native archive member identity differs')
    expected=ROOT/'trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex'
    if expected.is_symlink() or expected.read_bytes()!=(archive.read_bytes().hex()+'\n').encode():
        raise ValueError('tracked static archive identity differs')
    public={k:receipt[k] for k in ('compiler_sha256','compiler_wire_sha256','object_sha256','chain_migration')}
    public.update(schema='trnm.pq.public-spki-id.static.v1',artifacts=PINS,status='emitted_not_executed',production_activation=False)
    (output/'receipt.json').write_text(json.dumps(public,sort_keys=True,indent=2)+'\n')
    print(json.dumps(public,sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);parser.add_argument('--compiler',required=True)
    args=parser.parse_args();build(args.output,args.compiler)
