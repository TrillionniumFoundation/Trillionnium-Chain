"""Declare existing private files for the original HeptaRuntime CPU600 route."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from run_round2 import required_names


def encode(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()


def identity(path):
    info=path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_mode&0o077:
        raise ValueError('each input must be an ordinary, owner-private, single-link file')
    raw=path.read_bytes()
    if not 0<len(raw)<=4*1024**2:raise ValueError('per-input CPU600 byte bound')
    return {'name':path.name,'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('select','evaluate'))
    parser.add_argument('--private-inputs',type=Path,required=True)
    parser.add_argument('--request-id',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();os.umask(0o077)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',args.request_id):raise ValueError('request identity')
    root=args.private_inputs.absolute()
    if root.resolve(strict=True)!=root or not root.is_dir():raise ValueError('absolute non-symlink input root')
    rows=[identity(root/name) for name in sorted(required_names(args.mode))]
    task=root/'TASK_INPUT_MANIFEST.json'
    with task.open('xb') as output:output.write(encode({'schema':'hepta.round2-scientific-inputs.v1','files':rows}))
    rows.append(identity(task));total=sum(row['bytes'] for row in rows)
    if len(rows)>16 or total>8*1024**2:raise ValueError('CPU600 private-file contract exceeded')
    value={'schema':'hepta-private-input-manifest-v1','owning_task':args.request_id,'is_private':True,
           'license_name':('DAVIS-NC4-private-research-and-user-models' if args.mode=='select'
                           else 'KTH-noncommercial-research-and-user-models'),
           'files':rows,'total_bytes':total}
    raw=encode(value)
    with args.output.open('xb') as output:output.write(raw)
    print(json.dumps({'files':len(rows),'bytes':total,'manifest_sha256':hashlib.sha256(raw).hexdigest()}))


if __name__=='__main__':main()
