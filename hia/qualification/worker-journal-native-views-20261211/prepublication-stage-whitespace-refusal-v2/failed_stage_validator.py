#!/usr/bin/env python3
import hashlib, json, os, re, stat, subprocess, sys, time, traceback
from pathlib import Path
from urllib.parse import unquote, urlsplit
BASE = Path("/home/qq/trnm-chain-c70609a5")
ROOT = BASE / "source"
OUT = BASE / "fourth-batch-stage-validation-v2"
HEAD = "e0a9ffc2090f96af0496e0bc2dafaf02c228fce9"
OUT.mkdir(exist_ok=False)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1")
stages = []
def save(name, value):
    (OUT/name).write_text(json.dumps(value, indent=2, sort_keys=True)+"\n")
def run(name, argv, data=None):
    started=time.monotonic()
    p=subprocess.run(argv, cwd=ROOT, env=ENV, input=data, capture_output=True)
    (OUT/(name+".stdout.raw")).write_bytes(p.stdout)
    (OUT/(name+".stderr.raw")).write_bytes(p.stderr)
    stages.append({"stage":name,"argv":argv,"exit_code":p.returncode,"seconds":time.monotonic()-started})
    save("stages.json",stages)
    if p.returncode: raise RuntimeError(name+" failed: "+p.stderr.decode(errors="replace")[-3000:])
    return p.stdout
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def snapshot(pins):
    result={}
    for rel,wanted in pins.items():
        p=ROOT/rel
        assert stat.S_ISREG(p.lstat().st_mode) and not p.is_symlink(),rel
        result[rel]=sha(p)
        assert result[rel] == wanted, "Qualified source changed: "+rel
    return result
try:
    run("preflight",["bash","scripts/project-preflight.sh"])
    assert run("head-before",["git","rev-parse","HEAD"]).decode().strip()==HEAD
    global_expected=json.loads((BASE/"general-worker-ubuntu2404-v8-admission-v2/source-inputs.json").read_text())
    declared=json.loads((BASE/"general-worker-ubuntu2404-v8/declared-source-before.json").read_text())
    assert len(global_expected)==4769 and len(declared)==4774
    sys.path.insert(0,str(ROOT))
    from hia.tools.qualify import sources
    assert sources()==global_expected, "Global source roster changed"
    snapshot(declared)
    raw=run("status-before",["git","status","--porcelain=v1","-z","--untracked-files=all","--no-renames"])
    reviewed=BASE/"fourth-batch-bootstrap-apply-v1/changes-reviewed-v2.json"
    assert sha(reviewed)=="263990b527134ba679db4ee010f3b3f266174a5643d66dbf3783fb88e270f0e7"
    exact=json.loads(reviewed.read_text())
    assert len(exact)==83 and "hia/components.json" in exact
    assert all(row["action"] in ("add","modify") for path,row in exact.items() if path!="hia/components.json")
    assert exact["hia/components.json"]["action"]=="merge_6_new_includes_keys_only"
    assert len(exact["hia/components.json"]["keys"])==6 and len(set(exact["hia/components.json"]["keys"]))==6
    assert not any(path.startswith("trillionnium/") for path in exact)
    deleted=set()
    original_evidence=json.loads((ROOT/"hia/qualification/worker-journal-native-views-20261211/packets.json").read_text())
    assert len(original_evidence)==7
    for rel,row in exact.items():
        p=ROOT/rel
        if rel in deleted: assert not p.exists(),rel
        else: assert p.is_file() and p.stat().st_size==row["after"]["bytes"] and sha(p)==row["after"]["sha256"],rel
    evidence=ROOT/"hia/qualification/worker-journal-native-views-20261211"
    evidence_files=set()
    for p in evidence.rglob("*"):
        st=p.lstat()
        if stat.S_ISDIR(st.st_mode):continue
        assert stat.S_ISREG(st.st_mode) and not p.is_symlink(),str(p)
        assert st.st_size<100*1024*1024,str(p)
        evidence_files.add(p.relative_to(ROOT).as_posix())
    assert sha(evidence/"packets.json")=="282b9427173ba619350f3de91bc262314acd57d3e9e62936abafbd86441d2522"
    for packet,document in original_evidence.items():
        assert document["full_parts_read_back_by_root"] is True
        for name,row in document["files"].items():
            p=evidence/packet/name
            assert p.is_file() and p.stat().st_size==row["bytes"] and sha(p)==row["sha256"],str(p)
    installation=json.loads((BASE/"fourth-batch-evidence-install-v1/receipt.json").read_text())
    assert installation["status"]=="PASS" and installation["global_sources_unchanged"] is True
    for rel,row in installation["installed_files"].items():
        p=evidence/rel
        assert p.is_file() and p.stat().st_size==row["bytes"] and sha(p)==row["sha256"],rel

    selected=set(exact)|evidence_files
    observed=set()
    for entry in raw.split(b"\0"):
        if not entry:continue
        code=entry[:2].decode();rel=entry[3:].decode()
        assert set(code)<=set(" MAD?"),(code,rel)
        assert rel in selected,"Out-of-scope change: "+rel
        observed.add(rel)
    assert set(exact)<=observed,"Missing declared scoped change"
    selected=sorted(selected)
    save("selected-paths.json",selected)
    save("deleted-paths.json",sorted(deleted))
    links=[]; missing=[]
    evidence=ROOT/"hia/qualification/worker-journal-native-views-20261211"
    for p in sorted(evidence.rglob("*.md")):
        body=re.sub(r"\x60\x60\x60.*?\x60\x60\x60","",p.read_text(),flags=re.S)
        for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)",body):
            url=urlsplit(target)
            if url.scheme or url.netloc or not url.path: continue
            resolved=(p.parent/unquote(url.path)).resolve()
            row={"source":str(p.relative_to(ROOT)),"target":target}
            if not resolved.is_relative_to(ROOT) or not resolved.exists(): missing.append(row)
            links.append(row)
    save("markdown-local-links.json",{"scope":"new fourth-batch evidence Markdown only","links":links,"missing":missing})
    assert not missing, missing[:10]
    ignored_process=subprocess.run(["git","check-ignore","--stdin","-z"],cwd=ROOT,env=ENV,input=b"\0".join(p.encode() for p in selected)+b"\0",capture_output=True)
    assert ignored_process.returncode in (0,1),ignored_process.stderr.decode()
    ignored={p.decode() for p in ignored_process.stdout.split(b"\0") if p}
    assert ignored<=evidence_files
    save("explicit-ignored-evidence-paths.json",sorted(ignored))
    run("stage",["git","add","--sparse","--",*[p for p in selected if p not in ignored]])
    if ignored:run("stage-explicit-evidence",["git","add","--sparse","--force","--",*sorted(ignored)])
    run("staged-whitespace",["git","diff","--cached","--check"])
    staged=[x.decode() for x in run("staged-paths",["git","diff","--no-renames","--cached","--name-only","-z"]).split(b"\0") if x]
    assert set(staged)==set(selected), "Staged roster differs"
    entries={}
    for line in run("index",["git","ls-files","--stage","-z"]).split(b"\0"):
        if not line: continue
        header,path=line.split(b"\t",1)
        mode,oid,stage=header.decode().split()
        assert stage=="0","Unmerged index"
        entries[path.decode()]=(mode,oid)
    assert not deleted & set(entries)
    wanted={}
    files={}
    for rel in sorted((set(selected)|set(declared))-deleted):
        p=ROOT/rel; size=p.stat().st_size
        h1=hashlib.sha1(("blob "+str(size)+"\0").encode()); h256=hashlib.sha256()
        with p.open("rb") as stream:
            while chunk:=stream.read(1024*1024): h1.update(chunk);h256.update(chunk)
        digest=h256.hexdigest()
        assert rel in entries, "Missing index path: "+rel
        mode,oid=entries[rel]
        assert oid==h1.hexdigest(), "Git clean/filter changed exact bytes: "+rel
        if rel in declared: assert digest==declared[rel],rel
        if oid in wanted: assert wanted[oid]==(size,digest)
        wanted[oid]=(size,digest)
        files[rel]={"bytes":size,"sha256":digest,"git_blob":oid,"mode":mode}
    with (OUT/"cat-file.stderr.raw").open("wb") as err:
        proc=subprocess.Popen(["git","cat-file","--batch"],cwd=ROOT,env=ENV,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
        for oid,(size,digest) in sorted(wanted.items()):
            proc.stdin.write((oid+"\n").encode());proc.stdin.flush()
            header=proc.stdout.readline().decode().strip().split()
            assert header==[oid,"blob",str(size)],header
            h=hashlib.sha256(); remaining=size
            while remaining:
                chunk=proc.stdout.read(min(remaining,1024*1024))
                assert chunk,"Unexpected Git blob EOF"
                h.update(chunk);remaining-=len(chunk)
            assert proc.stdout.read(1)==b"\n"
            assert h.hexdigest()==digest,"Stored Git bytes differ: "+oid
        proc.stdin.close()
        assert proc.wait(timeout=30)==0
    assert sources()==global_expected
    snapshot(declared)
    assert run("head-after",["git","rev-parse","HEAD"]).decode().strip()==HEAD
    save("git-blob-bindings.json",files)
    receipt={"schema":"trnm.fourth-batch.stage-validation.v1","status":"PASS",
        "base":HEAD,"staged_file_count":len(staged),"verified_git_blob_count":len(wanted),
        "qualified_global_inputs":4769,"qualified_declared_inputs":4774,
        "all_qualified_sources_unchanged":True,"original_rust_changed":False,
        "staged_whitespace_pass":True,"new_evidence_local_links":len(links),
        "whole_repository_markdown_gate":"BASE_E0A9_10337_LINKS_58_CONTROLS_FULL_CHECKOUT_IDENTITY_PASS_CURRENT_COMMIT_PENDING",
        "deleted_paths":sorted(deleted),"explicit_ignored_evidence_paths":sorted(ignored),
        "git_blob_bindings_sha256":sha(OUT/"git-blob-bindings.json"),
        "evidence_readme_sha256":sha(evidence/"README.md")}
    save("receipt.json",receipt);print(json.dumps(receipt),flush=True)
except BaseException as exc:
    save("failure.json",{"status":"FAIL","error":str(exc),"traceback":traceback.format_exc()})
    raise
