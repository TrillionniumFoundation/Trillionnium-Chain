#!/usr/bin/env python3
"""Offline hash-only recovery of authorized original evidence into a new private root.

No mutable branch, remote fetch, public checkout writes, or raw stdout. This is
an additive recovery diagnostic only; no public CI or historical verification
is conferred. Run on an authorized private machine with local exact Git objects.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, os, pathlib, re, stat, subprocess, tempfile

BASE='660e56ddb933c9a30740599d86ea932d07dc6f5e'
TREE='2cf04cbc100c84c59eb8c834532816dcbf116673'
PLAN_SHA='14d72c4959d1f47cac0ccfa3619a61a0fd0489fe6e61f2fd21341496ab2e6112'
COUNT=151
MAX_BLOB=64*1024*1024
H40=re.compile(r'[0-9a-f]{40}\Z'); H64=re.compile(r'[0-9a-f]{64}\Z')

class Refuse(ValueError):pass

def need(ok,msg):
    if not ok:raise Refuse(msg)

def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def valid(p):return isinstance(p,str) and p.startswith('evidence/') and '\\' not in p and '\x00' not in p and '\n' not in p and all(x not in ('','.','..') for x in p.split('/'))

def strict_json(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            need(k not in result,'DUPLICATE_JSON_FIELD');result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=unique)

def load_plan(path, expected=PLAN_SHA,count=COUNT):
    raw=pathlib.Path(path).read_bytes();need(sha(raw)==expected,'PLAN_IDENTITY');p=strict_json(raw);need(p.get('schema')=='trnm-private-original-input-metadata-plan-v1','PLAN_SCHEMA');result={}
    for package in p['packages']:
        for item in package['minimum_missing_original_payload_delta']:
            path=item['path']; old=item['original_expected_sha256']; projected=item['public_projected_sha256']
            need(valid(path) and H64.fullmatch(old) and H64.fullmatch(projected) and old!=projected,'PLAN_ROW')
            need(path not in result or result[path]==(old,projected),'CONFLICTING_PLAN_ROW');result[path]=(old,projected)
    need(len(result)==count,'PLAN_DISTINCT_COUNT'); return result

class Reader:
    def __init__(self,repo,base=BASE,tree=TREE):
        self.repo=pathlib.Path(repo).absolute();self.base=base;self.tree=tree
        need(self.repo.resolve(strict=True)==self.repo,'ALIASED_REPO');need(H40.fullmatch(base) and H40.fullmatch(tree),'BASE_IDENTITY')
        self.env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0',GIT_OPTIONAL_LOCKS='0')
        self.cmd=['git','--no-replace-objects','--literal-pathspecs','-c','protocol.allow=never','-C',str(self.repo)]
        self.check_base()
    def git(self,*args):
        p=subprocess.run([*self.cmd,*args],env=self.env,capture_output=True,check=False,timeout=120)
        need(p.returncode==0,'GIT_METADATA_UNAVAILABLE');return p.stdout
    def check_base(self):
        need(self.git('rev-parse','--is-shallow-repository').strip()==b'false','SHALLOW_HISTORY')
        need(self.git('cat-file','-t',self.base).strip()==b'commit','BASE_NOT_COMMIT')
        need(self.git('rev-parse',self.base+'^{tree}').decode().strip()==self.tree,'BASE_TREE_MISMATCH')
    def versions(self,path):
        commits=self.git('log','--full-history','--format=%H',self.base,'--',path).decode().splitlines();need(all(H40.fullmatch(c) for c in commits),'INVALID_COMMIT_HISTORY')
        objects=collections.defaultdict(list)
        for commit in sorted(set(commits+[self.base])):
            row=self.git('ls-tree','-z',commit,'--',path)
            if not row:continue
            need(row.count(b'\0')==1,'AMBIGUOUS_TREE_PATH');meta,p=row.rstrip(b'\0').split(b'\t',1); mode,kind,oid=meta.decode().split()
            need(p.decode()==path and mode in ('100644','100755') and kind=='blob' and H40.fullmatch(oid),'NONREGULAR_OR_ALIASED_TREE_PATH')
            objects[oid].append(commit)
        return objects
    def digest(self,oid, target=None):
        check=subprocess.run([*self.cmd,'cat-file','-s',oid],env=self.env,capture_output=True,timeout=120)
        if check.returncode!=0:return None
        size=int(check.stdout.strip());need(0<=size<=MAX_BLOB,'BLOB_SIZE_LIMIT')
        gitsha=hashlib.sha1(('blob '+str(size)+'\0').encode(),usedforsecurity=False); rawsha=hashlib.sha256();seen=0
        process=subprocess.Popen([*self.cmd,'cat-file','blob',oid],env=self.env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            while chunk:=process.stdout.read(65536):
                seen+=len(chunk);need(seen<=size,'BLOB_LENGTH_DRIFT');gitsha.update(chunk);rawsha.update(chunk)
                if target is not None:target.write(chunk)
            need(process.wait()==0 and seen==size and gitsha.hexdigest()==oid,'BLOB_IDENTITY_MISMATCH')
        finally:
            if process.poll() is None:process.kill();process.wait()
            process.stdout.close()
        return rawsha.hexdigest(),size

def recover(reader,plan,parent):
    parent=pathlib.Path(parent).absolute();need(parent.resolve(strict=True)==parent and parent.is_dir(),'PRIVATE_OUTPUT_PARENT')
    need(not parent.is_relative_to(reader.repo),'PRIVATE_ROOT_OVERLAP')
    root=pathlib.Path(tempfile.mkdtemp(prefix='chain-original-private-151-',dir=parent));need(not(root.is_relative_to(reader.repo) or reader.repo.is_relative_to(root)),'PRIVATE_ROOT_OVERLAP');need(stat.S_IMODE(root.stat().st_mode)==0o700,'PRIVATE_ROOT_MODE')
    records=[]; cache={}
    for path,(old,projected) in sorted(plan.items()):
        try:
            versions=reader.versions(path); matches=[]; missing=[]
            for oid in sorted(versions):
                if oid not in cache:cache[oid]=reader.digest(oid)
                found=cache[oid]
                if found is None:missing.append(oid)
                elif found[0]==old:matches.append(oid)
            row={'path':path,'expected_original_sha256':old,'current_projected_sha256':projected,'candidate_oid_count':len(versions),'missing_oid_count':len(missing),'matched_oid_count':len(matches),'missing_oids':missing}
            if missing or len(matches)!=1:
                row['status']='REFUSE_INCOMPLETE_LOCAL_HISTORY' if missing else 'REFUSE_NO_UNIQUE_HASH_MATCH';records.append(row);continue
            oid=matches[0]; target=root/path;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True);need(target.resolve()==target,'PRIVATE_TARGET_ALIAS')
            flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW
            fd=os.open(target,flags,0o600)
            try:
                with os.fdopen(fd,'wb') as stream:
                    val=reader.digest(oid,stream);need(val is not None and val[0]==old,'COPY_DIGEST_MISMATCH');stream.flush();os.fsync(stream.fileno())
                # Independent readback from the newly owned private file.
                with target.open('rb') as stream:got=hashlib.file_digest(stream,'sha256').hexdigest()
                need(got==old and stat.S_IMODE(target.stat().st_mode)==0o600,'PRIVATE_READBACK_MISMATCH')
            except BaseException:
                target.unlink(missing_ok=True);raise
            row.update(status='RECOVERED_EXACT_ORIGINAL_PRIVATE_ONLY',matched_oid=oid,matched_ancestor_commits=versions[oid],readback_sha256=got,bytes=val[1]);records.append(row)
        except (Refuse,OSError,subprocess.SubprocessError,ValueError):
            records.append({'path':path,'status':'REFUSE_METADATA_OR_COPY_INTEGRITY'})
    reader.check_base(); result={'schema':'trnm-private-original-recovery-v1','base':reader.base,'tree':reader.tree,'requested_count':len(plan),'recovered_count':sum(r['status']=='RECOVERED_EXACT_ORIGINAL_PRIVATE_ONLY' for r in records),'records':records,'history_fetch_attempted':False,'public_checkout_written':False,'historical_verifier_qualified':False,'public_required_ci_gate_passed':False,'production_activation':False}
    report=root/'recovery-ledger.json';report.write_bytes(canonical(result)+b'\n');report.chmod(0o600)
    return root,result,sha(report.read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True);p.add_argument('--plan',required=True);p.add_argument('--output-parent',default='/tmp');a=p.parse_args();os.umask(0o077)
    try:
        root,result,digest=recover(Reader(a.repo),load_plan(a.plan),a.output_parent)
    except (Refuse,OSError,ValueError,subprocess.SubprocessError):
        print(json.dumps({'status':'REFUSE_PRIVATE_RECOVERY_INPUT','public_required_ci_gate_passed':False}));return 2
    summary={'status':'EXACT_PRIVATE_RECOVERY_ONLY' if result['requested_count']==result['recovered_count'] else 'PARTIAL_FAIL_CLOSED','requested_count':result['requested_count'],'recovered_count':result['recovered_count'],'refusal_counts':dict(collections.Counter(r['status'] for r in result['records'] if r['status']!='RECOVERED_EXACT_ORIGINAL_PRIVATE_ONLY')),'private_root':str(root),'metadata_ledger_sha256':digest,'public_required_ci_gate_passed':False,'production_activation':False}
    print(json.dumps(summary,sort_keys=True));return 0 if result['requested_count']==result['recovered_count'] else 2

if __name__=='__main__':raise SystemExit(main())
