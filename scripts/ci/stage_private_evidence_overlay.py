#!/usr/bin/env python3
"""Stage exact original evidence ONLY into an isolated, trusted private checkout.

The public source checkout remains clean. Do not run this on untrusted PR
runners. The result is an overlay qualification, not an original CI gate pass.
The caller owns cleanup of the disposable private worktree and its private logs.
"""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, stat, subprocess, tempfile
from recover_private_original_payloads import PLAN_SHA,COUNT,load_plan,need,sha,canonical,Refuse,H40
from pq_source_reader import read_regular,SourceReadError
MAX=64*1024*1024


def git(root,*args):
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0')
    p=subprocess.run(['git','--no-replace-objects','--literal-pathspecs','-c','protocol.allow=never','-C',str(root),*args],env=env,capture_output=True,check=False,timeout=120)
    need(p.returncode==0,'GIT_METADATA_UNAVAILABLE');return p.stdout


def identity(root,head,tree):
    need(H40.fullmatch(head) and H40.fullmatch(tree),'EXPECTED_SOURCE_IDENTITY')
    need(git(root,'rev-parse','--show-toplevel').decode().strip()==str(root),'WRONG_CHECKOUT_ROOT')
    need(git(root,'rev-parse','HEAD').decode().strip()==head and git(root,'rev-parse','HEAD^{tree}').decode().strip()==tree,'WRONG_CHECKOUT_IDENTITY')


def clean(root):need(not git(root,'status','--porcelain','--untracked-files=all'),'CHECKOUT_NOT_CLEAN')


def safe_roots(a,b,c):
    roots=[pathlib.Path(p).absolute() for p in (a,b,c)]
    need(all(p.resolve(strict=True)==p and p.is_dir() for p in roots),'ROOT_ALIAS_OR_MISSING')
    need(not any(x.is_relative_to(y) or y.is_relative_to(x) for i,x in enumerate(roots) for y in roots[i+1:]),'ROOT_OVERLAP')
    for p in roots[1:]:
        need(stat.S_IMODE(p.stat().st_mode)==0o700 and p.stat().st_uid==os.getuid(),'PRIVATE_ROOT_NOT_OWNED_MODE_0700')
    return roots


def blob(raw):return hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw,usedforsecurity=False).hexdigest()


def stage(public,overlay,recovered,head,tree,plan):
    a,b,c=safe_roots(public,overlay,recovered)
    identity(a,head,tree);identity(b,head,tree);clean(a);clean(b)
    # Exact current public evidence bytes and exact original recovered bytes must
    # agree with the immutable plan before any private checkout file is replaced.
    rows=[]
    for path,(old,new) in sorted(plan.items()):
        current=read_regular(a,path,MAX);copy=read_regular(b,path,MAX);original=read_regular(c,path,MAX)
        need(current==copy and sha(current)==new and sha(original)==old,'ARTIFACT_PRECHECK_MISMATCH')
        entry=git(a,'ls-tree','-z','HEAD','--',path);need(entry.count(b'\0')==1,'TRACKED_PATH_MISSING');meta,name=entry.rstrip(b'\0').split(b'\t',1);mode,kind,oid=meta.decode().split();need(name.decode()==path and mode=='100644' and kind=='blob' and oid==blob(current),'CURRENT_TRACKED_IDENTITY')
        rows.append([path,old,new,oid])
    # No operation touches public checkout a or the original recovery bundle c.
    # Each private replacement is atomic. On error the caller must discard the
    # disposable private overlay; no partial overlay can earn a success report.
    for path,old,new,_ in rows:
        original=read_regular(c,path,MAX);need(sha(original)==old,'ORIGINAL_DRIFT')
        target=b/path;need(target.resolve()==target,'OVERLAY_PATH_ALIAS')
        need(sha(read_regular(b,path,MAX))==new,'OVERLAY_PATH_DRIFT')
        with tempfile.NamedTemporaryFile('wb',dir=target.parent,prefix='.private-overlay-',delete=False) as f:
            tmp=pathlib.Path(f.name)
            try:
                f.write(original);f.flush();os.fsync(f.fileno());os.chmod(tmp,0o600)
                os.replace(tmp,target)
            finally:tmp.unlink(missing_ok=True)
        need(sha(read_regular(b,path,MAX))==old,'PRIVATE_OVERLAY_READBACK')
    identity(a,head,tree);identity(b,head,tree);clean(a)
    changed={x.decode() for x in git(b,'diff','--no-renames','--no-ext-diff','--name-only','-z','HEAD').split(b'\0') if x}
    need(changed==set(plan),'PRIVATE_OVERLAY_DIFF_NOT_EXACT')
    need(not git(b,'diff','--no-renames','--no-ext-diff','--cached','--name-only'),'PRIVATE_OVERLAY_INDEX_CHANGED')
    untracked=git(b,'ls-files','--others','--exclude-standard','-z');need(not untracked,'PRIVATE_OVERLAY_UNTRACKED')
    return {'schema':'trnm-private-original-overlay-v1','status':'PRIVATE_ORIGINAL_OVERLAY_MATCH_ONLY',
            'public_commit':head,'public_tree':tree,'private_changed_paths_count':len(changed),
            'private_exact_original_payloads_count':len(rows),'private_ledger_sha256':sha(canonical(rows)),
            'private_index_unchanged':True,'public_checkout_unchanged':True,'raw_logs_emitted':False,
            'original_verifier_executed':False,'historical_verifier_qualified':False,
            'public_required_ci_gate_passed':False,'production_activation':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('public-root','private-overlay','recovered-root','expected-head','expected-tree','plan'):p.add_argument('--'+name,required=True)
    a=p.parse_args();os.umask(0o077)
    try:r=stage(a.public_root,a.private_overlay,a.recovered_root,a.expected_head,a.expected_tree,load_plan(a.plan))
    except (Refuse,SourceReadError,OSError,ValueError,subprocess.SubprocessError):
        print(json.dumps({'status':'REFUSE_DISCARD_OWNED_PRIVATE_OVERLAY','public_required_ci_gate_passed':False,'production_activation':False}));return 2
    print(json.dumps(r,sort_keys=True));return 0

if __name__=='__main__':raise SystemExit(main())
