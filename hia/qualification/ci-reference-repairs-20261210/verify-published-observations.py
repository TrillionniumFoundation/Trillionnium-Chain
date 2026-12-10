#!/usr/bin/env python3
"""Read the published selected observation archive without extracting members."""
import hashlib,json,lzma,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def identity(path):
 with path.open('rb') as f:
  return {'bytes':path.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
receipt=json.loads((ROOT/'archive.json').read_text())
parts=json.loads((ROOT/'publication-parts.json').read_text())
index=ROOT/'raw-evidence-manifest.json.xz'
assert identity(index)==receipt['manifest']
manifest=lzma.decompress(index.read_bytes())
members=json.loads(manifest)['members']
observed={};got_manifest=False;whole_hash=hashlib.sha256();whole_bytes=0
with tempfile.TemporaryFile() as combined:
 for row in parts['parts']:
  assert Path(row['path']).name==row['path']
  path=ROOT/row['path'];assert path.is_file() and not path.is_symlink()
  assert identity(path)=={'bytes':row['bytes'],'sha256':row['sha256']}
  with path.open('rb') as source:
   for block in iter(lambda:source.read(1024*1024),b''):
    combined.write(block);whole_hash.update(block);whole_bytes+=len(block)
 archive_identity={'bytes':whole_bytes,'sha256':whole_hash.hexdigest()}
 assert archive_identity==parts['archive']=={key:receipt[key] for key in ('bytes','sha256')}
 combined.seek(0)
 with tarfile.open(fileobj=combined,mode='r|xz') as archive:
  for member in archive:
   if member.name=='MANIFEST.json':
    assert not got_manifest and member.isfile()
    assert archive.extractfile(member).read()==manifest
    got_manifest=True;continue
   assert member.name in members and member.name not in observed
   row=members[member.name]
   assert (member.mode,member.uid,member.gid)==(row['mode'],row['uid'],row['gid'])
   if row['hardlink'] is None:
    assert member.isfile() and member.size==row['bytes']
    with archive.extractfile(member) as data:
     actual={'bytes':member.size,'sha256':hashlib.file_digest(data,'sha256').hexdigest()}
   else:
    assert member.islnk() and member.linkname==row['hardlink'] and member.linkname in observed
    actual=observed[member.linkname]
   assert actual=={'bytes':row['bytes'],'sha256':row['sha256']}
   observed[member.name]=actual
assert got_manifest and set(observed)==set(members)
assert len(observed)==receipt['logical_members']==receipt['verified_members']
print(json.dumps({'status':'SELECTED_OBSERVATION_BYTES_MATCH','members':len(observed),'archive':archive_identity,'complete_qualification_tree_rehydration_claimed':False,'standalone_production_reader_replay_claimed':False},sort_keys=True))
