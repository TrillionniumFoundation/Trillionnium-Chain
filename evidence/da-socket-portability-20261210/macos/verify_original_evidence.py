#!/usr/bin/env python3
"""Check and optionally restore every retained original file, without execution."""
import argparse,hashlib,json,lzma,tarfile
from pathlib import Path,PurePosixPath
SHA='fe92c41de999184598ebdf07bc12bbead1c472b8ead925d89eeffcf93f37935c'
INDEX='fee0b83037bc3b5444ee5e6e030250277cae26c61bff2d4ca2d652e9cbd68692'
TAR='ac7aba8366efcc571fcfb9f1f496e23c22659e985892b8e5276fecef47f9c4ec'
COMMIT='3950844bab5c0347de0d456c03476f895a7c266f';TREE='0d31204f26c7810f06dfc91f52516f773040f7bb'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ck(value,message):
 if not value:raise ValueError(message)
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('archive',type=Path);parser.add_argument('--restore',type=Path);args=parser.parse_args()
raw=args.archive.read_bytes();ck(len(raw)==1604016 and sha(raw)==SHA,'archive differs')
with lzma.open(args.archive,'rb') as stream:raw=stream.read(128*1024**2+1)
ck(len(raw)==35051520 and sha(raw)==TAR,'tar stream differs');members={}
with tarfile.open(args.archive,'r:xz') as archive:
 for member in archive:
  ck(member.isfile() and member.size<=16*1024**2 and member.name not in members,'invalid member')
  raw=archive.extractfile(member).read();ck(len(raw)==member.size,'short member');members[member.name]=raw
ck('INDEX.json' in members and sha(members['INDEX.json'])==INDEX,'index differs');index=json.loads(members.pop('INDEX.json'))
ck(index['file_count']==len(index['files'])==294 and index['unique_objects']==len(members)==163,'denominator differs')
ck(index['source_commit']==COMMIT and index['source_tree']==TREE and index['qualification'] is False and index['production_activation'] is False,'source identity/qualification differs')
objects={};files={}
for name,raw in members.items():
 ck(name=='objects/sha256/'+sha(raw),'object differs');objects[sha(raw)]=raw
for row in index['files']:
 name=row['path'];ck(not PurePosixPath(name).is_absolute() and all(part not in ('','.','..') for part in name.split('/')),'restore path differs')
 ck(name not in files and row['sha256'] in objects,'duplicate/missing file');raw=objects[row['sha256']];ck(len(raw)==row['bytes'],'file bytes differ');files[name]=raw
ck({row['sha256'] for row in index['files']}==set(objects),'unreferenced object')
omitted=[];receipts=0
for name,raw in files.items():
 if not name.endswith('.receipt.json'):continue
 receipt=json.loads(raw);prefix=name[:-len('.receipt.json')]
 for stream in ('stdout','stderr'):
  key=stream+'_sha256'
  if key not in receipt:continue
  target=prefix+'.'+stream
  if stream=='stdout' and receipt.get('stdout_retained',True) is False:
   ck(target not in files,'original nonretention boundary differs');omitted.append({'receipt':name,'sha256':receipt[key],'bytes':receipt.get('stdout_bytes')});continue
  ck(target in files and sha(files[target])==receipt[key],'retained stream differs: '+target)
  if stream+'_bytes' in receipt:ck(len(files[target])==receipt[stream+'_bytes'],'stream size differs')
 receipts+=1
status=json.loads(files['native03/status.json']);ck(status['commit']==COMMIT and status['tree']==TREE and status['status']=='PASS_MACOS_SOCKET_CANDIDATE_ONLY' and status['tests_executed']==3,'observed native scope differs')
for label in ('cargo-check-four','cargo-clippy-four','cargo-fmt-all','cargo-test-compile','cargo-metadata'):
 row=json.loads(files['native03/'+label+'.receipt.json']);ck(row['exit_code']==0 and row['source_commit']==COMMIT and row['source_tree']==TREE and not row['timed_out'],'observed command differs')
outcomes=json.loads(files['native03/test-outcomes.json']);ck(len(outcomes)==len({row['test'] for row in outcomes})==3,'test denominator differs')
for number,row in enumerate(outcomes,1):
 raw=files['native03/normal-test-'+str(number)+'.stdout'].decode();ck(row['result']=='PASS' and ('test '+row['test']+' ... ok') in raw and '1 passed; 0 failed; 0 ignored' in raw,'raw normal test output differs')
before=json.loads(files['native03/actual-committed-build-inputs.json']);after=json.loads(files['native03/terminal-source.json'])
ck(before==after and before['commit']==COMMIT and before['count']==len(before['files'])==1926 and len({row['path'] for row in before['files']})==1926,'observed source maps differ')
old=json.loads(files['preparation01-failed/status.json']);ck(old['status']=='FAILED' and old['tests_executed']==0 and json.loads(files['preparation01-failed/commit.receipt.json'])['exit_code']==1,'original failure differs')
restored=None
if args.restore is not None:
 restored=args.restore.resolve();restored.mkdir(parents=True,exist_ok=False)
 for name,raw in files.items():
  target=restored/name;target.parent.mkdir(parents=True,exist_ok=True)
  with target.open('xb') as output:output.write(raw)
  ck(target.read_bytes()==raw,'restored byte readback differs')
print(json.dumps({'schema':'da-original-evidence-verification-v1','result':'PASS_RETAINED_BYTES_RECEIPTS_AND_OPTIONAL_RESTORE_ONLY','archive_sha256':SHA,'index_sha256':INDEX,'retained_original_files':len(files),'unique_byte_objects':len(objects),'receipt_stream_bindings_checked':receipts,'original_unretained_batch_stdout':omitted,'source_map_before_after_paths':1926,'observed_normal_controls':3,'restore_root':None if restored is None else str(restored),'target_code_executed':False,'network_used':False,'git_source_independently_read':False,'independent_execution_attestation':False,'qualification':False,'production_activation':False},indent=2))
