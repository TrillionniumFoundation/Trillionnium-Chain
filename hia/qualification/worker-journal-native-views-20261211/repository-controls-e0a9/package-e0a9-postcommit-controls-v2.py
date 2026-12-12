#!/usr/bin/env python3
"""Seal exact e0a9 repository/publication controls; preserve failed compression launch."""
import hashlib, importlib.util, json, os, pathlib, shutil, stat, subprocess, time
BASE=pathlib.Path('/Users/qianqi')
STAGE=BASE/'chain-c70609a5-e0a9-postcommit-controls-staging-v1'
OUT=BASE/'chain-c70609a5-e0a9-postcommit-controls-package-v2'
FAILED=BASE/'chain-c70609a5-e0a9-postcommit-packaging-failure-v1'
OLD=BASE/'chain-c70609a5-e0a9-postcommit-controls-package-v1'
HELPER=BASE/'chain-c70609a5-markdown-strict-package-helper-v1.py'
LABEL='e0a9-exact-repository-and-publication-evidence'
assert STAGE.is_dir() and OLD.is_dir() and not OUT.exists() and not FAILED.exists()
assert not STAGE.is_symlink() and not HELPER.is_symlink()
started=time.monotonic();OUT.mkdir();FAILED.mkdir()
def write(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
def ident(p):
 raw=p.read_bytes()
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def stamp(p):
 s=p.lstat();return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def inventory(root):
 result={}
 for p in sorted(root.rglob('*')):
  assert not p.is_symlink()
  if p.is_file():
   assert stat.S_ISREG(p.lstat().st_mode)
   before=stamp(p);d=ident(p);assert stamp(p)==before
   result[str(p.relative_to(root))]={'identity':d,'stat':list(before)}
 return result
before=inventory(STAGE)
roster=json.loads((STAGE/'original-observation-roster.json').read_text())
for rel,row in roster.items():
 got=ident(STAGE/rel)
 expected=row.get('identity',{'bytes':row.get('bytes'),'sha256':row.get('sha256')})
 assert got==expected,(rel,got,expected)
full=json.loads((STAGE/'full_checkout_identity/source-identity.json').read_text())
assert full['tested_commit']=='e0a9ffc2090f96af0496e0bc2dafaf02c228fce9' and full['tracked_worktree_verified'] is True
assert full['tracked_entries']==46893
failure_status=json.loads("{\"at_unix_ms\":1797012617156,\"audit_recorded\":true,\"automatic_retry\":false,\"cancelled\":false,\"exit_code\":1,\"job_id\":\"1a2664c7463-10ced-a1d8\",\"launch_nonce\":\"a388ad9d3949b90ac7a15bb2a66b7cce\",\"log_bytes\":{\"stderr\":{\"seen\":870,\"stored\":870},\"stdout\":{\"seen\":0,\"stored\":0}},\"log_errors\":{\"stderr\":null,\"stdout\":null},\"log_synced\":{\"stderr\":true,\"stdout\":true},\"log_truncated\":{\"stderr\":false,\"stdout\":false},\"output_complete\":true,\"output_durable\":true,\"state\":\"failed\",\"terminal_publication_confirmed\":true,\"terminal_publication_protocol\":1,\"timed_out\":false}")
assert failure_status['state']=='failed' and failure_status['exit_code']==1 and failure_status['terminal_publication_confirmed'] is True
write(FAILED/'runtime-terminal.json',failure_status)
(FAILED/'stdout.raw').write_text("")
(FAILED/'stderr.raw').write_text("Traceback (most recent call last):\n  File \"/Users/qianqi/package-e0a9-postcommit-controls-v1.py\", line 93, in <module>\n    manifest=helper.package(OUT,LABEL,{'exact_commit_controls':STAGE})\n  File \"/Users/qianqi/chain-c70609a5-markdown-strict-package-helper-v1.py\", line 208, in package\n    process = subprocess.Popen(commands['compression'], stdin=subprocess.PIPE,\n  File \"/Applications/Xcode.app/Contents/Developer/Library/Frameworks/Python3.framework/Versions/3.9/lib/python3.9/subprocess.py\", line 951, in __init__\n    self._execute_child(args, executable, preexec_fn, close_fds,\n  File \"/Applications/Xcode.app/Contents/Developer/Library/Frameworks/Python3.framework/Versions/3.9/lib/python3.9/subprocess.py\", line 1821, in _execute_child\n    raise child_exception_type(errno_num, err_msg, err_filename)\nFileNotFoundError: [Errno 2] No such file or directory: 'xz'\n")
write(FAILED/'original-partial-output-inventory.json',inventory(OLD))
write(FAILED/'classification.json',{'status':'FAIL','phase':'compression process launch','reason':'Runtime PATH omitted installed /opt/homebrew/bin/xz; no archive was completed','original_output_preserved':True,'original_path':str(OLD),'job_id':'1a2664c7463-10ced-a1d8','native_or_repository_failure':False})
xz=pathlib.Path('/opt/homebrew/bin/xz')
assert xz.is_file() and os.access(xz,os.X_OK)
prior_path=os.environ.get('PATH','')
os.environ['PATH']='/opt/homebrew/bin:'+prior_path
probe=subprocess.run([str(xz),'--version'],capture_output=True,check=True)
(OUT/'xz-version.stdout.raw').write_bytes(probe.stdout);(OUT/'xz-version.stderr.raw').write_bytes(probe.stderr)
write(OUT/'runtime-path.json',{'previous':prior_path,'effective':os.environ['PATH'],'xz':str(xz),'xz_identity':ident(xz),'installed_software_changed':False})
assert ident(HELPER)['sha256']=='1a01151b4d4c251f9c1a62acc44dfe8ed466c517f482a113dbac3d02288a0ecf'
shutil.copy2(HELPER,OUT/'package_evidence.py')
spec=importlib.util.spec_from_file_location('strict_evidence',HELPER)
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
manifest=helper.package(OUT,LABEL,{'exact_commit_controls':STAGE,'prior_packaging_failure':FAILED})
if not isinstance(manifest,dict):manifest=json.loads((OUT/(LABEL+'.manifest.json')).read_text())
assert inventory(STAGE)==before
write(OUT/'producer-report.json',{'status':'PASS','archive':manifest['archive'],'seconds':time.monotonic()-started,'source_snapshot_unchanged':True,'observations_originals_preserved':True,'member_file_count':len(before),'duplicate_delivery_representations':1,'independent_readback_pending':True})
print(json.dumps({'status':'PASS','archive':manifest['archive'],'seconds':time.monotonic()-started},sort_keys=True))
