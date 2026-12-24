"""Exact common successor caller and retained publication source map."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
BOUNDARY="trillionnium/crates/trnm-worker-task-state-boundary/native/"
CURRENT=BOUNDARY+"current_profiles_v6/"
OLD_PROFILES=("task_lock","ack_append","log_append","ingress_flush_update")
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(root,name):
    require(isinstance(name,str) and not Path(name).is_absolute() and Path(name).as_posix()==name
            and ".." not in Path(name).parts and not name.startswith(CURRENT),"invalid/Cyclic successor caller")
    p=root/name
    before=p.lstat()
    require(p.resolve()==p and stat.S_ISREG(before.st_mode) and before.st_nlink==1,"aliased successor caller")
    data=p.read_bytes()
    after=p.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"caller interval changed")
    return data
def prior_paths():
    names=[]
    for profile in ("worker_clock","worker_decisions"):
        names.extend(BOUNDARY+profile+s for s in ("_source.json","_binding.rs","_selfhost.hex"))
    for profile in OLD_PROFILES:
        names.extend(BOUNDARY+"current_profiles_v1/"+profile+s for s in ("_source.json","_binding.rs","_selfhost.hex"))
    for profile in ("task_lock","ack_append"):
        names.append(BOUNDARY+"current_profiles_v1/"+profile+"_sections.ld")
    for profile in ("worker_clock","worker_decisions",*OLD_PROFILES):
        names.extend(BOUNDARY+"current_profiles_v2/"+profile+s for s in ("_source.json","_binding.rs","_selfhost.hex"))
    for profile in ("task_lock","ack_append"):
        names.append(BOUNDARY+"current_profiles_v2/"+profile+"_sections.ld")
    for name in ("shell_program_archive.hex","shell_program_binding.rs","shell_program_manifest.json"):
        names.append(BOUNDARY+name)
    for profile in ("worker_clock","worker_decisions",*OLD_PROFILES):
        names.extend(BOUNDARY+"current_profiles_v3/"+profile+s for s in ("_source.json","_binding.rs","_selfhost.hex"))
    for profile in ("task_lock","ack_append"):
        names.append(BOUNDARY+"current_profiles_v3/"+profile+"_sections.ld")
    for name in ("shell_program_archive.hex","shell_program_binding.rs","shell_program_manifest.json"):
        names.append(BOUNDARY+"current_profiles_v3/"+name)
    for name in ("journal_record_capacity_archive.hex","journal_record_capacity_binding.rs","journal_record_capacity_manifest.json"):
        names.append(BOUNDARY+name)
    for profile in ("worker_clock","worker_decisions",*OLD_PROFILES):
        names.extend(BOUNDARY+"current_profiles_v4/"+profile+s for s in ("_source.json","_binding.rs","_selfhost.hex"))
    for profile in ("task_lock","ack_append"):
        names.append(BOUNDARY+"current_profiles_v4/"+profile+"_sections.ld")
    for name in ("shell_program_archive.hex","shell_program_binding.rs","shell_program_manifest.json","journal_record_capacity_archive.hex","journal_record_capacity_binding.rs","journal_record_capacity_manifest.json"):
        names.append(BOUNDARY+"current_profiles_v4/"+name)
    for name in ("journal_byte_extent_archive.hex","journal_byte_extent_binding.rs","journal_byte_extent_manifest.json"):
        names.append(BOUNDARY+name)
    for profile in ("worker_clock","worker_decisions",*OLD_PROFILES):
        names.extend(BOUNDARY+"current_profiles_v5/"+profile+s for s in ("_source.json","_binding.rs","_selfhost.hex"))
    for profile in ("task_lock","ack_append"):
        names.append(BOUNDARY+"current_profiles_v5/"+profile+"_sections.ld")
    for name in ("shell_program","journal_record_capacity","journal_byte_extent"):
        names.extend(BOUNDARY+"current_profiles_v5/"+name+s for s in ("_archive.hex","_binding.rs","_manifest.json"))
    for name in ("journal_append_line_break","journal_blank_record"):
        names.extend(BOUNDARY+name+s for s in ("_archive.hex","_binding.rs","_manifest.json"))
    return tuple(sorted(names))
def additional_sources(root=ROOT):
    root=Path(root)
    require(root.resolve()==root,"canonical successor source root")
    roster_name="hia/platform/worker_profiles_successor_v6/source_inputs.json"
    names=json.loads(read(root,roster_name))
    require(isinstance(names,list) and names==sorted(set(names)),"successor explicit caller roster differs")
    directory=root/"hia/platform/worker_profiles_successor_v6"
    paths={p.relative_to(root).as_posix() for p in directory.rglob("*")
           if p.is_file() and "__pycache__" not in p.parts}
    paths.update(names);paths.update(prior_paths())
    paths.update(p.relative_to(root).as_posix() for p in (root/"hia/platform/worker_profiles_successor_v2").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.update(p.relative_to(root).as_posix() for p in (root/"hia/platform/worker_profiles_successor_v3").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.update(p.relative_to(root).as_posix() for p in (root/"hia/platform/worker_profiles_successor_v4").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.update(p.relative_to(root).as_posix() for p in (root/"hia/platform/worker_profiles_successor_v5").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {name:identity(read(root,name)) for name in sorted(paths)}
