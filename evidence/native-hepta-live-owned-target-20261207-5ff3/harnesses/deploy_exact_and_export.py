import pathlib,json,hashlib,os,subprocess,stat
root=pathlib.Path('/home/qq/hepta-chain-join-5ff3');repo=root/'Trillionnium-Chain';stage=root/'stage6'/'live';head='1a51f678f476e42da9dfd2628f9bb45bef0d79a5'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==head
original=json.loads((stage/'ELF_IDENTITY.json').read_text());source=pathlib.Path(original['path']);before=source.stat();raw=source.read_bytes();after=source.stat()
assert before.st_ino==after.st_ino and before.st_dev==after.st_dev and before.st_mtime_ns==after.st_mtime_ns and before.st_ctime_ns==after.st_ctime_ns and before.st_nlink==2 and len(raw)==before.st_size and hashlib.sha256(raw).hexdigest()==original['sha256']
dest=stage/'deployment-attempt-01';assert not dest.exists();dest.mkdir(mode=0o700);binary=dest/'hepta-head-owned-target'
fd=os.open(binary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o700)
with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
def sync(path):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
 try:os.fsync(fd)
 finally:os.close(fd)
sync(dest);sync(stage)
m=binary.stat();assert m.st_nlink==1 and (m.st_mode&0o777)==0o700 and hashlib.sha256(binary.read_bytes()).hexdigest()==original['sha256']
record=dict(original,path=str(binary),source_build_artifact=str(source),source_build_nlink=2,deployed_nlink=1,same_exact_elf_bytes=True,no_source_or_gate_change=True)
(dest/'ELF_IDENTITY.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
export=stage/'source-export-1a51';assert not export.exists();export.mkdir();manifest=json.loads((stage/'source-fix-02/SOURCE_MANIFEST.json').read_text());entries=[]
for item in manifest:
 path=item['path'];raw=subprocess.check_output(['git','show',head+':'+path],cwd=repo)
 assert hashlib.sha256(raw).hexdigest()==item['sha256']
 actual=export/'source'/path;actual.parent.mkdir(parents=True,exist_ok=True);actual.write_bytes(raw);actual.chmod(0o444)
 diff=subprocess.check_output(['git','diff','b008799dfd1ee37239439498274dd18f229856e3',head,'--',path],cwd=repo)
 diff_path=export/'diff'/(path+'.diff');diff_path.parent.mkdir(parents=True,exist_ok=True);diff_path.write_bytes(diff);diff_path.chmod(0o444)
 entries.append(dict(item,exported_path=str(actual),diff_path=str(diff_path),diff_bytes=len(diff),diff_sha256=hashlib.sha256(diff).hexdigest()))
index={'source_head':head,'source_tree':original['source_tree'],'comparison_base':'b008799dfd1ee37239439498274dd18f229856e3','export_method':'git show exact immutable commit for every source; git diff exact commits; no working-tree contents','scope':'native unit tests, strict Clippy and actual ELF build passed; external live execution pending after original hardlink refusal','files':entries}
(export/'INDEX.json').write_text(json.dumps(index,sort_keys=True,indent=2)+'\n');(export/'INDEX.json').chmod(0o444)
print(json.dumps({'deployment':record,'immutable_source_index':str(export/'INDEX.json'),'index_sha256':hashlib.sha256((export/'INDEX.json').read_bytes()).hexdigest(),'source_files':len(entries)}),flush=True)
