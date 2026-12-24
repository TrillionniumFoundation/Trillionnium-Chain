"""Actual six-profile Worker successor publication, with retained prior carriers."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import traceback

from . import derive,closure,common,clock_producer,decisions_producer,build,shell_producer,record_capacity_producer,byte_extent_producer,line_break_producer,blank_record_producer

ROOT=closure.ROOT
PARENT=derive.PARENT
TREE='d9743d50be87aa06b8e4609e66c207fecc7deb04'
SCHEMA="trnm.worker-six-profiles-successor-installation.v6"
REVIEW_SCHEMA="trnm.worker-six-profiles-successor-review.v6"
NATIVE=ROOT/closure.BOUNDARY
DEST=ROOT/closure.CURRENT
PROFILES={"worker_clock":("worker_clock","clock"),
          "worker_decisions":("worker_decisions","decisions"),
          **{name:(name,"four") for name in closure.OLD_PROFILES}}
require,identity=closure.require,closure.identity

def git(*args):
    env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
    result=subprocess.run(["git","-c","gc.auto=0",*args],cwd=ROOT,env=env,
                          capture_output=True,timeout=120)
    require(result.returncode==0 and not result.stderr,"exact Git parent verification failed")
    return result.stdout

def parent():
    require(git("rev-parse","HEAD").decode().strip()==PARENT
            and git("rev-parse","HEAD^{tree}").decode().strip()==TREE,
            "actual worker successor parent differs")
    return {"commit":PARENT,"tree":TREE}

def prior_capture():
    rows={}
    for name in closure.prior_paths():
        raw=closure.read(ROOT,name)
        require(raw==git("show",PARENT+":"+name),"prior active publication bytes changed: "+name)
        entry=git("ls-tree",PARENT,"--",name).decode().rstrip("\n").split("\t")
        require(len(entry)==2 and entry[1]==name,"prior active publication Git tree differs")
        mode,kind,blob=entry[0].split()
        require(mode=="100644" and kind=="blob" and
                hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==blob,
                "prior publication Git blob differs")
        rows[name]={**identity(raw),"blob":blob}
    return rows

def review_capture(path,sha):
    path=Path(path).absolute()
    require(path.resolve()==path and not path.is_relative_to(ROOT)
            and path.is_file() and path.stat().st_nlink==1,"external exact reviewed source transition required")
    raw=path.read_bytes()
    require(identity(raw)["sha256"]==sha,"reviewed source transition SHA256 differs")
    value=json.loads(raw)
    require(set(value)=={"schema","base_commit","modified","added"}
            and value["schema"]==REVIEW_SCHEMA and value["base_commit"]==PARENT,
            "reviewed source transition schema differs")
    return value,raw

def source_delta(review):
    modified,added=review["modified"],review["added"]
    require(isinstance(modified,dict) and isinstance(added,dict)
            and modified and added and not set(modified).intersection(added),"reviewed delta is malformed")
    status=git("status","--porcelain","--untracked-files=all","-z").decode().split("\0")
    actual=set()
    for line in status:
        if not line:continue
        flags,name=line[:2],line[3:]
        require(all(c in " MA?" for c in flags),"unreviewed delete/rename/merge status")
        require(not name.startswith(closure.CURRENT),"new publication already exists")
        actual.add(name)
    require(actual==set(modified)|set(added),"actual changed source roster differs from explicit review")
    for name,row in modified.items():
        require(set(row)=={"before","after"} and row["before"]!=row["after"],
                "modified reviewed source transition differs")
        before=git("show",PARENT+":"+name)
        require(identity(before)==row["before"] and identity(closure.read(ROOT,name))==row["after"],
                "modified reviewed source bytes differ: "+name)
    for name,row in added.items():
        require(git("ls-tree",PARENT,"--",name)==b""
                and identity(closure.read(ROOT,name))==row,"added reviewed source differs: "+name)
    return {name:identity(closure.read(ROOT,name)) for name in sorted(actual)}

def source_maps():
    from hia.tools.toolchain import pinned_toolchain
    pinned_toolchain()
    return {"worker_clock":clock_producer.source_map(),
            "worker_decisions":decisions_producer.source_map(),
            **{name:module.sources() for name,module in build.MODULES.items()},
            "shell_program":shell_producer.source_map(),
            "journal_record_capacity":record_capacity_producer.source_map(),
            "journal_byte_extent":byte_extent_producer.source_map(),
            "journal_append_line_break":line_break_producer.source_map(),
            "journal_blank_record":blank_record_producer.source_map()}

def exact_maps(maps):
    for name,rows in maps.items():
        require(rows and all(identity(closure.read(ROOT,p))==row for p,row in rows.items()),
                "actual profile source map drift: "+name)
    return True

def save(path,value):
    common.save(path,value)

def run(output, name, module):
    command=[sys.executable,"-B","-m",module,"--output",str(output/name)]
    env=dict(os.environ,PYTHONPATH=str(ROOT),PYTHONDONTWRITEBYTECODE="1",LC_ALL="C")
    completed=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,timeout=2400)
    common.write(output/(name+".stdout.raw"),completed.stdout)
    common.write(output/(name+".stderr.raw"),completed.stderr)
    receipt={"argv":command,"returncode":completed.returncode,"stdout":identity(completed.stdout),
             "stderr":identity(completed.stderr)}
    save(output/(name+".command.json"),receipt)
    require(completed.returncode==0,"actual producer failed; original streams retained: "+name)
    return receipt

def old_profile_paths(profile):
    base=NATIVE/"current_profiles_v5"
    return tuple(base/(profile+s) for s in ("_source.json","_binding.rs","_selfhost.hex"))

def profile_output(output,profile,kind):
    return output/(kind if kind!="four" else kind+"/"+profile)

def validate_outputs(output,maps):
    files={}; manifests={}
    for profile,(stem,kind) in PROFILES.items():
        directory=profile_output(output,profile,kind)
        paths=tuple(directory/(stem+s) for s in ("_source.json","_binding.rs","_selfhost.hex"))
        raw,binding,encoded=map(common.read,paths)
        manifest=json.loads(raw); old_manifest,_,old_hex=map(common.read,old_profile_paths(profile))
        prior=json.loads(old_manifest)
        require(manifest["sources"]==maps[profile],"actual generated binding source map differs")
        require(encoded==old_hex,"actual rebuilt archive bytes differ from prior active carrier")
        require(identity(bytes.fromhex(encoded.decode()))==manifest["archive"]==prior["archive"],
                "actual archive manifest identity differs")
        require(('"' + identity(raw)["sha256"] + '"').encode() in binding,
                "typed build manifest hash differs")
        require(('"' + manifest["archive"]["sha256"] + '"').encode() in binding,
                "typed build archive hash differs")
        for identity_key in ("objects","members","original_object","renamed_object","code"):
            if identity_key in prior:
                require(manifest.get(identity_key)==prior[identity_key],"actual native member identity differs")
        if kind=="four":
            require(common.verify_generated(profile,directory)==manifest,
                    "retained complete actual typed binding verification differs")
        else:
            require(manifest["backend"]=="selfhost" and manifest["self_hosted"] is True
                    and manifest["fallback_used"] is False,"actual static backend differs")
            for n,v in manifest["sources"].items():
                token=(json.dumps(n)+", "+str(v["bytes"])+', "'+v["sha256"]+'"').encode()
                require(token in binding,"complete typed source map row missing: "+n)
        for path,data in zip(paths,(raw,binding,encoded)):
            require(b'"/home/' not in data,"new publication contains a private home path")
            files[path.name]=data
        manifests[profile]=manifest
        if profile in ("task_lock","ack_append"):
            name=profile+"_sections.ld"
            script=common.read(directory/name)
            require(script==common.read(NATIVE/"current_profiles_v5"/name),
                    "actual successor linker script changed")
            require(manifest["linker_script"]["path"]==closure.CURRENT+name
                    and {k:v for k,v in manifest["linker_script"].items() if k!="path"}==identity(script),
                    "actual successor linker path identity differs")
            files[name]=script
    shell_names=("shell_program_manifest.json","shell_program_binding.rs","shell_program_archive.hex")
    shell_raw,shell_binding,shell_hex=(common.read(output/"shell"/name) for name in shell_names)
    shell_manifest=json.loads(shell_raw)
    old_shell=json.loads(common.read(NATIVE/"current_profiles_v5"/shell_names[0]))
    require(shell_manifest["sources"]==maps["shell_program"] and shell_hex==common.read(NATIVE/"current_profiles_v5"/shell_names[2]),"actual shell archive/source differs")
    require(all(shell_manifest[key]==old_shell[key] for key in ("archive","object","code","symbol")),"actual shell native identities differ")
    require(identity(bytes.fromhex(shell_hex.decode()))==shell_manifest["archive"],"actual shell archive digest differs")
    require(identity(shell_raw)["sha256"].encode() in shell_binding,"actual shell typed manifest differs")
    for n,row in maps["shell_program"].items():
        require((json.dumps(n)+", "+str(row["bytes"])+', "'+row["sha256"]+'"').encode() in shell_binding,"actual shell typed source row differs")
    files.update(zip(shell_names,(shell_raw,shell_binding,shell_hex)))
    manifests["shell_program"]=shell_manifest
    record_names=("journal_record_capacity_manifest.json","journal_record_capacity_binding.rs","journal_record_capacity_archive.hex")
    record_raw,record_binding,record_hex=(common.read(output/"record_capacity"/name) for name in record_names)
    record_manifest=json.loads(record_raw)
    old_record=json.loads(common.read(NATIVE/"current_profiles_v5"/record_names[0]))
    require(record_manifest["sources"]==maps["journal_record_capacity"] and record_hex==common.read(NATIVE/"current_profiles_v5"/record_names[2]),"actual record capacity archive/source differs")
    require(all(record_manifest[key]==old_record[key] for key in ("archive","object","code","symbol")),"actual record native identities differ")
    require(identity(bytes.fromhex(record_hex.decode()))==record_manifest["archive"],"actual record archive digest differs")
    require(identity(record_raw)["sha256"].encode() in record_binding,"actual record typed manifest differs")
    for n,row in maps["journal_record_capacity"].items():
        require((json.dumps(n)+", "+str(row["bytes"])+', "'+row["sha256"]+'"').encode() in record_binding,"actual record typed source row differs")
    files.update(zip(record_names,(record_raw,record_binding,record_hex)))
    manifests["journal_record_capacity"]=record_manifest
    extent_names=("journal_byte_extent_manifest.json","journal_byte_extent_binding.rs","journal_byte_extent_archive.hex")
    extent_raw,extent_binding,extent_hex=(common.read(output/"byte_extent"/name) for name in extent_names)
    extent_manifest=json.loads(extent_raw)
    old_extent=json.loads(common.read(NATIVE/"current_profiles_v5"/extent_names[0]))
    require(extent_manifest["sources"]==maps["journal_byte_extent"] and extent_hex==common.read(NATIVE/"current_profiles_v5"/extent_names[2]),"actual byte extent archive/source differs")
    require(all(extent_manifest[key]==old_extent[key] for key in ("archive","object","code","symbol")),"actual extent native identities differ")
    require(identity(bytes.fromhex(extent_hex.decode()))==extent_manifest["archive"],"actual extent archive digest differs")
    require(identity(extent_raw)["sha256"].encode() in extent_binding,"actual extent typed manifest differs")
    for n,row in maps["journal_byte_extent"].items():
        require((json.dumps(n)+", "+str(row["bytes"])+', "'+row["sha256"]+'"').encode() in extent_binding,"actual extent typed source row differs")
    files.update(zip(extent_names,(extent_raw,extent_binding,extent_hex)))
    manifests["journal_byte_extent"]=extent_manifest
    for logical,folder in (("journal_append_line_break","line_break"),("journal_blank_record","blank_record")):
        names=(logical+"_manifest.json",logical+"_binding.rs",logical+"_archive.hex")
        raw,binding,encoded=(common.read(output/folder/name) for name in names)
        manifest=json.loads(raw);previous=json.loads(common.read(NATIVE/names[0]))
        require(manifest["sources"]==maps[logical] and encoded==common.read(NATIVE/names[2]),"actual successor raw record predicate source/archive differs")
        require(all(manifest[k]==previous[k] for k in ("archive","object","code","symbol")),"retained raw record predicate native identities differ")
        require(identity(bytes.fromhex(encoded.decode()))==manifest["archive"],"actual raw record predicate digest differs")
        require(identity(raw)["sha256"].encode() in binding,"actual raw record predicate binding differs")
        for n,row in maps[logical].items():
            require((json.dumps(n)+", "+str(row["bytes"])+', "'+row["sha256"]+'"').encode() in binding,"actual raw record predicate typed source differs")
        files.update(zip(names,(raw,binding,encoded)));manifests[logical]=manifest
    four=json.loads(common.read(output/"four/result.json"))
    require(four["status"]=="PASS" and four["source_unchanged"]
            and four["standalone_and_log_shared_ack_byte_equal"] is True,
            "actual shared Ack/Log owner qualification differs")
    return files,manifests

def install(files):
    require(not DEST.exists() and not DEST.is_symlink(),"fresh successor carrier required")
    stage=Path(tempfile.mkdtemp(prefix=".worker-v6-",dir=NATIVE))
    try:
        for n,raw in sorted(files.items()):
            common.write(stage/n,raw)
            os.chmod(stage/n,0o644)
        require({n:common.read(stage/n) for n in files}==files,"successor staged readback differs")
        fd=os.open(stage,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        require(not DEST.exists(),"successor carrier appeared concurrently")
        os.rename(stage,DEST)
        fd=os.open(NATIVE,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        require({n:common.read(DEST/n) for n in files}==files,"successor installed readback differs")
    finally:
        if stage.exists():shutil.rmtree(stage)
    return {n:identity(raw) for n,raw in sorted(files.items())}

def prepare(output,review_path,sha,do_install=False):
    output=Path(output).absolute()
    require(output.resolve()==output and not output.exists() and not output.is_relative_to(ROOT),
            "fresh external actual producer output required")
    actual_parent=parent()
    derive.verify()
    old=prior_capture()
    review,review_raw=review_capture(review_path,sha)
    delta=source_delta(review)
    maps=source_maps()
    require(exact_maps(maps),"initial source map validation failed")
    output.mkdir(mode=0o700)
    save(output/"source-before.json",maps)
    result={"schema":SCHEMA,"status":"FAIL","actual_parent":actual_parent,
            "review_sha256":sha,"review":review,"prior_active_publication":old,
            "ordinary_worker_executed":False,"whole_worker_native":False,
            "whole_chain_native":False,"production_activation":False,"retirement_accepted":False}
    try:
        commands=[]
        for name,module in (("clock","hia.platform.worker_profiles_successor_v6.clock_producer"),
                            ("decisions","hia.platform.worker_profiles_successor_v6.decisions_producer"),
                            ("four","hia.platform.worker_profiles_successor_v6.build"),
                            ("shell","hia.platform.worker_profiles_successor_v6.shell_producer"),
                            ("record_capacity","hia.platform.worker_profiles_successor_v6.record_capacity_producer"),
                            ("byte_extent","hia.platform.worker_profiles_successor_v6.byte_extent_producer"),
                            ("line_break","hia.platform.worker_profiles_successor_v6.line_break_producer"),
                            ("blank_record","hia.platform.worker_profiles_successor_v6.blank_record_producer")):
            require(parent()==actual_parent and prior_capture()==old and source_delta(review)==delta
                    and exact_maps(maps)
                    and Path(review_path).read_bytes()==review_raw,
                    "actual source or prior interval changed before producer")
            commands.append(run(output,name,module))
        require(source_maps()==maps and exact_maps(maps),"actual source map changed after producers")
        files,manifests=validate_outputs(output,maps)
        require(source_delta(review)==delta and prior_capture()==old and parent()==actual_parent
                and Path(review_path).read_bytes()==review_raw,"final source/prior transition differs")
        prepared=output/"prepared"
        prepared.mkdir()
        for n,raw in sorted(files.items()):common.write(prepared/n,raw)
        require({n:common.read(prepared/n) for n in files}==files,"successor prepared readback differs")
        publication=install(files) if do_install else {n:identity(raw) for n,raw in sorted(files.items())}
        require(prior_capture()==old and source_maps()==maps and exact_maps(maps)
                and parent()==actual_parent,"source/retained archive changed during publication")
        result.update(status="INSTALLED_STATIC_NOT_ORDINARY_EXECUTED" if do_install else
                      "PREPARED_STATIC_NOT_ORDINARY_EXECUTED",commands=commands,
                      all_eleven_archives_byte_identical=True,prior_active_publications_unchanged=True,
                      source_counts={n:len(v) for n,v in maps.items()},
                      publication=publication,archive={n:m["archive"] for n,m in manifests.items()},
                      generated_four_static_consumers_executed=True)
    except BaseException as e:
        result["error"]=type(e).__name__+": "+str(e)
        common.write(output/"failure.txt",traceback.format_exc().encode())
        raise
    finally:
        save(output/"result.json",result)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("output","reviewed-delta"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--reviewed-delta-sha256",required=True)
    p.add_argument("--install",action="store_true")
    args=p.parse_args()
    r=prepare(args.output,args.reviewed_delta,args.reviewed_delta_sha256,args.install)
    print(json.dumps({k:r[k] for k in ("status","source_counts","archive","publication")},sort_keys=True))
