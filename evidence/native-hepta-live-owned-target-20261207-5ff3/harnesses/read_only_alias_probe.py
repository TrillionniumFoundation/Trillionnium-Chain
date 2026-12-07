import pathlib,os,json,hashlib
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3')
for path in [root/'target/debug/examples/hepta_head_owned_target',pathlib.Path('/usr/bin/python3').resolve(),root/'Trillionnium-Chain/scripts/dev_hepta_head_owned.py']:
 m=path.stat();print(json.dumps({'path':str(path),'nlink':m.st_nlink,'inode':m.st_ino,'device':m.st_dev,'bytes':m.st_size,'mode':oct(m.st_mode&0o777),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}),flush=True)
