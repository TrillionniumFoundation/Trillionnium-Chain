"""Bounded source reads and genuine current Git admission for the ARM Profile successor."""
from __future__ import annotations
import hashlib,json,os,re,stat,subprocess
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[3]
API_SOURCE_PINS={
 "hia/tools/direct_target.py":"944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
 "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
 "hia/toolchain-targets.lock.json":"91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
}
COMPILER_COMMIT="62649f3b05e84ef1309837de52958ca6df8fb923"
COMPILER_TREE="189b18b3532ac745743e4deed2d560ec10250f27"
def require(condition, message):
    if not condition:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()

def relative(name):
    require(isinstance(name, str) and name and not PurePosixPath(name).is_absolute()
            and PurePosixPath(name).as_posix() == name and ".." not in name.split("/")
            and re.fullmatch(r"[a-zA-Z0-9_.\-/]+", name), "noncanonical relative path")
    return name

def file_state(info):
    return tuple(getattr(info, key) for key in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))

def read_file(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "noncanonical or linked source path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= 256 << 20, "source must be one bounded regular file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed before read")
        raw = stream.read()
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed during read")
    require(file_state(path.lstat()) == file_state(before), "source changed after read")
    return raw

def capture(root, names):
    root = Path(root)
    return {relative(name): identity(read_file(root / name)) for name in names}

def source_modes(root, names):
    result = {}
    for name in names:
        path = Path(root) / relative(name)
        read_file(path)
        mode = stat.S_IMODE(path.lstat().st_mode)
        require(mode in (0o644, 0o755), "noncanonical source mode: " + name)
        result[name] = format(mode, "04o")
    return result

def fresh_output(output, root=ROOT):
    path = Path(output).absolute()
    require(path.resolve() == path and not path.exists() and not path.is_symlink()
            and not path.is_relative_to(root), "fresh canonical external output directory required")
    return path


need=require
jb=encoded

def physical(info):
 return tuple(getattr(info,k)for k in("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns"))

def read(path):
 path=Path(path);before=physical(path.lstat());raw=read_file(path)
 need(physical(path.lstat())==before,"full source physical interval")
 return raw,{**identity(raw),"mode":stat.S_IMODE(before[2]),"physical":list(before)}

def git(root,*args,check=True):
 root=Path(root);need(root.is_absolute()and root.resolve()==root,"genuine canonical repository")
 env={k:v for k,v in os.environ.items()if not k.startswith("GIT_")}
 env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
 p=subprocess.run(["git","--no-replace-objects","-C",str(root),*args],env=env,capture_output=True,timeout=60)
 if check:need(p.returncode==0,"genuine Git command rejected: "+p.stderr.decode(errors="replace"))
 return p.stdout if check else p

def git_state(root):
 root=Path(root);head=git(root,"rev-parse","HEAD").decode().strip()
 ip=Path(git(root,"rev-parse","--path-format=absolute","--git-path","index").decode().strip())
 raw,pin=read(ip)
 return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),
         "index":pin,"status":git(root,"status","--porcelain=v1","--untracked-files=no").decode()}

def snapshot(root=ROOT,head=None):
 from .source_roster import SOURCES
 root=Path(root);before=git_state(root)
 need(before["status"]=="","committed current Profile source must be clean")
 need(head is None or head==before["head"],"actual current source HEAD differs")
 sources={};states={};modes={}
 for name in SOURCES:
  raw,pin=read(root/relative(name))
  entry=git(root,"ls-tree",before["head"],"--",name).decode().strip().split()
  need(len(entry)==4 and entry[1]=="blob"and entry[3]==name,"genuine source blob roster")
  blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
  need(entry[2]==blob and entry[0]in("100644","100755")and pin["mode"]==int(entry[0][-3:],8),"source Git bytes or mode differs: "+name)
  sources[name]={**identity(raw),"git_blob":blob};states[name]=pin["physical"];modes[name]=format(pin["mode"],"04o")
 need(git_state(root)==before,"current source Git interval changed")
 return {"root":str(root),"head":before["head"],"tree":before["tree"],"git":before,
         "sources":sources,"source_modes":modes,"source_states":states}

def revalidate(record):
 need(snapshot(Path(record["root"]),record["head"])==record,"complete actual source interval changed")

def require_arm():
 import platform
 need(platform.system()=="Linux"and platform.machine()in("aarch64","arm64"),"actual Linux AArch64 execution required")

def load_api():
 import builtins,importlib.util,sys,types
 rows={name:read(ROOT/name)for name in API_SOURCE_PINS}
 for name,pin in API_SOURCE_PINS.items():need(rows[name][1]["sha256"]==pin,"fixed shared direct API")
 loaded=[]
 def module(name,imports=None):
  path=ROOT/("hia/tools/"+name+".py");raw=rows["hia/tools/"+name+".py"][0]
  prefix="_trnm_profile_arm_"+hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]+"_"+name
  serial=0
  while prefix+"_"+str(serial)in sys.modules:serial+=1
  label=prefix+"_"+str(serial);value=types.ModuleType(label)
  value.__file__=str(path);value.__package__="";value.__spec__=importlib.util.spec_from_file_location(label,path)
  namespace=dict(vars(builtins))
  if imports is not None:
   original_import=builtins.__import__
   def source_import(target,globals=None,locals=None,fromlist=(),level=0):
    if level==0 and target in imports:return imports[target]
    return original_import(target,globals,locals,fromlist,level)
   namespace["__import__"]=source_import
  value.__dict__["__builtins__"]=namespace
  sys.modules[label]=value;loaded.append((label,value))
  exec(compile(raw,str(path),"exec",dont_inherit=True),value.__dict__)
  return value
 try:
  stock=module("toolchain");api=module("direct_target",{"toolchain":stock})
  need(api._stock_toolchain is stock and Path(api.__file__)==ROOT/"hia/tools/direct_target.py"
       and Path(stock.__file__)==ROOT/"hia/tools/toolchain.py"and api.HIA_ROOT==ROOT/"hia","actual shared direct API origin")
  for name,row in rows.items():need(read(ROOT/name)==row,"shared direct API physical interval")
  return api
 except BaseException:
  for label,value in reversed(loaded):
   if sys.modules.get(label)is value:del sys.modules[label]
  raise

def compiler_root(compiler):
 need(compiler is not None,"explicit compiler identity root required")
 p=Path(compiler).absolute()
 need(p.is_dir()and p.resolve()==p,"compiler identity must be a genuine directory")
 need(git(p,"rev-parse","HEAD").decode().strip()==COMPILER_COMMIT,"compiler identity commit differs")
 need(git(p,"rev-parse","HEAD^{tree}").decode().strip()==COMPILER_TREE,"compiler identity tree differs")
 need(git(p,"status","--porcelain=v1","--untracked-files=all")==b"","compiler identity is not clean")
 return p

def compiler_api(compiler,target):
 """Bootstrap the fixed direct compiler before any actual-slice emitter import."""
 root=compiler_root(compiler)
 api=load_api()
 lock,lock_state=read(ROOT/"hia/toolchain-targets.lock.json")
 pin,original_lock=api._direct_target_contract(target)
 need(original_lock==lock,"fixed direct target lock bytes")
 admitted,state=api._direct_target_checkout(pin,root)
 need(admitted==root and state=={"revision":COMPILER_COMMIT,"tree":COMPILER_TREE,"dirty":""},
      "fixed direct compiler bootstrap identity")
 need(read(ROOT/"hia/toolchain-targets.lock.json")==(lock,lock_state),
      "direct target lock changed during bootstrap")
 return api
