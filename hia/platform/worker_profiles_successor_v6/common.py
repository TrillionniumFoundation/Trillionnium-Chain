"""Current publication closure; historical publications are immutable inputs."""
from __future__ import annotations
import hashlib,json,os,stat
from pathlib import Path
from hia.platform.worker_profiles_successor_v5 import clock_preflight_v2 as named_audit
from .closure import additional_sources
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
OLD_HERE=ROOT/"hia/platform/worker_profiles_current_v1"
NAMESPACE="trnm.worker-six-profiles-current.v6"
BOUNDARY_REL="trillionnium/crates/trnm-worker-task-state-boundary"
CURRENT_REL=BOUNDARY_REL+"/native/current_profiles_v6"
PROFILES=("task_lock","ack_append","log_append","ingress_flush_update")
PUBLICATION={
 "task_lock":("task_lock_source.json","task_lock_binding.rs","task_lock_selfhost.hex","task_lock_sections.ld"),
 "ack_append":("ack_append_source.json","ack_append_binding.rs","ack_append_selfhost.hex","ack_append_sections.ld"),
 "log_append":("log_append_source.json","log_append_binding.rs","log_append_selfhost.hex"),
 "ingress_flush_update":("ingress_flush_update_source.json","ingress_flush_update_binding.rs","ingress_flush_update_selfhost.hex")}
def require(ok,message):
 if not ok:raise ValueError(message)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path):
 path=Path(path)
 require(path.is_absolute() and path.resolve(strict=True)==path and stat.S_ISREG(path.lstat().st_mode)
         and path.stat().st_nlink==1,"Aliased or missing current publication input: "+str(path))
 return path.read_bytes()
def write(path,raw):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
 require(read(path)==raw,"Current publication write readback differs")
def save(path,value):write(path,(json.dumps(value,sort_keys=True,indent=2)+"\n").encode())
def history():
 value=json.loads(read(OLD_HERE/"historical-publication.json"))
 require(value["schema"]=="trnm.worker-four-profiles-retained-history.v1","Historical publication schema")
 require(set(value["profiles"])==set(PROFILES),"Historical profile roster")
 for name,row in value["files"].items():
  require(identity(read(ROOT/name))==row,"Historical publication changed: "+name)
 return value
def source_union(native_sources):
 """Keep every original input and add the complete current build/selection layer."""
 result=dict(native_sources)
 retained=history()
 audit=named_audit.capture_roster(ROOT)
 for name,value in audit["source"].items():
  require(name not in result or result[name]==value,"Current/native audit source disagrees: "+name)
  result[name]=value
 paths={ROOT/name for name in retained["files"]}
 paths.update(ROOT/name for name in audit["source"])
 paths.add(ROOT/"hia/tests/test_worker_proc_identity.py")
 # The new reader is an explicit source input; the retained v2 bytes stay bound.
 paths.update(ROOT/name for name in (
  "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
  "hia/tests/worker_journal_original_v3.py","hia/tests/worker_journal_original_v2.py"))
 paths.update(path for path in OLD_HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts)
 for name in ("build.rs","Cargo.toml",*(p+"_current_build.rs" for p in PROFILES)):
  paths.add(ROOT/BOUNDARY_REL/name)
 for name in ("Cargo.toml","Cargo.lock"):
  paths.add(ROOT/"trillionnium"/name)
 paths.update((ROOT/"trillionnium/crates/trnm-worker-agent"/name for name in ("Cargo.toml","build.rs")))
 for path in sorted(paths):
  require(path.is_relative_to(ROOT),"Current source outside checkout")
  name=path.relative_to(ROOT).as_posix();value=identity(read(path))
  require(name not in result or result[name]==value,"Current/native source disagrees: "+name)
  result[name]=value
 for name,value in additional_sources(ROOT).items():
  require(name not in result or result[name]==value,"Current successor source disagrees: "+name)
  result[name]=value
 return dict(sorted(result.items()))
def native_domain(full,actual,expected):
 require(actual==expected,"Original native source domain changed")
 require(all(full.get(k)==v for k,v in actual.items()),"Current domain omitted an original native input")
def unchanged_archive(profile,path):
 """A binding refresh cannot silently change the already-reviewed machine product."""
 h=history();legacy=h["profiles"][profile]
 encoded=read(ROOT/legacy["archive_hex"])
 require(all(b in b"0123456789abcdef\n" for b in encoded),"Historical archive hex is not canonical")
 expected=bytes.fromhex(encoded.decode("ascii"));actual=read(path)
 require(identity(expected)==legacy["archive"],"Historical archive disagrees with retained manifest")
 require(actual==expected,"Actual rebuild differs from retained native archive: "+profile)
 return {"historical_archive":legacy["archive"],"actual_rebuilt_archive":identity(actual),
         "byte_identical":True,"historical_publication_files_unchanged":True}
def verify_generated(profile,directory):
 directory=Path(directory);manifest=json.loads(read(directory/PUBLICATION[profile][0]))
 require(manifest["publication_namespace"]==NAMESPACE,"Current publication namespace")
 module=__import__("hia.platform.worker_profiles_successor_v6."+profile,fromlist=["sources"])
 require(manifest["sources"]==module.sources(),"Current generated source closure is stale")
 encoded=read(directory/(profile+"_selfhost.hex"))
 require(all(b in b"0123456789abcdef\n" for b in encoded),"Current archive hex is not canonical")
 archive=bytes.fromhex(encoded.decode("ascii"))
 require(identity(archive)==manifest["archive"],"Current archive text differs")
 if profile!="ingress_flush_update":
  raw_manifest=read(directory/(profile+"_source.json"))
  require(read(directory/(profile+"_binding.rs"))==module.rust_binding(manifest,raw_manifest),
          "Current typed binding differs from its actual manifest")
 else:
  require(read(directory/(profile+"_binding.rs"))==module.binding_bytes(manifest),
          "Current ingress typed binding differs from its actual manifest")
 return manifest
