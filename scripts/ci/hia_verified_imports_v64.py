"""Fresh actual-Git imports retained from the verified V63 implementation."""
from __future__ import annotations
import contextlib,hashlib,importlib,importlib.abc,importlib.machinery,json,os,re,stat,subprocess,sys,sysconfig,threading,types
from pathlib import Path
_IMPORT_LOCK=threading.RLock()

def require(ok,message):
    if not ok: raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def same(left,right):
    return canonical(left)==canonical(right)

def read_regular(root,name):
    require(type(name) is str and name and not Path(name).is_absolute()
            and Path(name).as_posix()==name and ".." not in Path(name).parts,"Noncanonical Cargo source")
    path=Path(root)/name;before=path.lstat()
    require(path.resolve(strict=True)==path and stat.S_ISREG(before.st_mode)
            and before.st_nlink==1 and before.st_size<=32<<20,"Expected one bounded regular source")
    raw=path.read_bytes();after=path.lstat()
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(stamp(before)==stamp(after) and len(raw)==before.st_size,"Source changed during read")
    return raw

def git(root,*args):
    env={"PATH":"/usr/bin:/bin","LC_ALL":"C","LANG":"C","GIT_NO_REPLACE_OBJECTS":"1",
         "GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0","GIT_TERMINAL_PROMPT":"0"}
    return subprocess.check_output(["/usr/bin/git","--no-replace-objects",*args],cwd=root,env=env,
                                   stderr=subprocess.PIPE,timeout=60)

def tracked_source(root,head,name):
    raw=read_regular(root,name)
    entries=[row for row in git(root,"ls-tree","-z",head,"--",name).split(b"\0") if row]
    require(len(entries)==1,"Missing committed admission source: "+name)
    header,filename=entries[0].split(b"\t",1);mode,kind,oid=header.decode().split()
    observed=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,usedforsecurity=False).hexdigest()
    require(filename.decode()==name and mode in ("100644","100755") and kind=="blob"
            and observed==oid and bool((Path(root)/name).stat().st_mode&0o111)==(mode=="100755"),
            "Admission source bytes or executable mode differ from the real commit: "+name)
    return raw

def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            require(key not in result,"Duplicate current-input JSON field")
            result[key]=value
        return result
    def constant(value):
        raise ValueError("Non-finite current-input JSON value: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)

class VerifiedImports(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    """Fresh source execution from one real Git tree; no repository pyc loading.

    The import census includes every Python name in scripts/ci, not merely hia_.
    Qualified hia packages are derived from the same actual committed tree.
    Other third-party names cannot fall through to ambient search paths.
    """
    def __init__(self,root,head):
        self.root=Path(root).resolve(strict=True);self.head=head
        require(type(head) is str and re.fullmatch(r"[0-9a-f]{40}",head)
                and git(self.root,"rev-parse","HEAD").decode().strip()==head,
                "Verified import scope requires its immutable real Git head")
        self.modules={};self.namespaces={};self.loaded={};self.instances={};self.nonimportable_sources={}
        self.stdlib=frozenset(sys.stdlib_module_names)|frozenset(sys.builtin_module_names)
        self.standard_paths=tuple(dict.fromkeys(str(Path(sysconfig.get_path(key)).resolve(strict=True))
                                                for key in ("stdlib","platstdlib")))
        self.standard_paths+=tuple(str(Path(p)/"lib-dynload") for p in self.standard_paths
                                   if (Path(p)/"lib-dynload").is_dir())
        for entry in git(self.root,"ls-tree","-r","-z",head,"--","scripts/ci","hia").split(b"\0"):
            if not entry:continue
            header,name=entry.split(b"\t",1);mode,kind,oid=header.decode().split();name=name.decode()
            if not name.endswith(".py"):continue
            require(kind=="blob" and mode in ("100644","100755"),"Python Git entry is not regular")
            if name.startswith("scripts/ci/") and "/" not in name[len("scripts/ci/"):]:
                stem=Path(name).stem
                if not stem.isidentifier():continue
                require(stem not in self.stdlib,"Repository Python name shadows the standard library")
                module=stem;package=False
            elif name.startswith("hia/"):
                parts=Path(name).parts
                if not all(part.isidentifier() for part in (*parts[:-1],Path(parts[-1]).stem)):
                    self.nonimportable_sources[name]={"git_blob":oid,"git_mode":mode}
                    continue
                package=parts[-1]=="__init__.py"
                module=".".join(parts[:-1] if package else (*parts[:-1],Path(parts[-1]).stem))
                for end in range(1,len(parts)):
                    parent=".".join(parts[:end])
                    self.namespaces[parent]=self.root.joinpath(*parts[:end])
            else:continue
            require(module not in self.modules,"Ambiguous committed Python module")
            self.modules[module]=(name,package,mode,oid)
        for name in self.modules:self.namespaces.pop(name,None)
        self.entered=False

    def _managed(self,name):
        return name not in ("__main__","builtins") and name.split(".",1)[0] not in self.stdlib

    def _standard_spec(self,fullname,path):
        spec=importlib.machinery.BuiltinImporter.find_spec(fullname)
        if spec is None:spec=importlib.machinery.FrozenImporter.find_spec(fullname)
        if spec is not None:return spec
        if path is None:paths=list(self.standard_paths)
        else:
            paths=[]
            for value in path:
                actual=Path(value).resolve(strict=True)
                require(not any(p in ("site-packages","dist-packages") for p in actual.parts)
                        and any(actual.is_relative_to(Path(base)) for base in self.standard_paths),
                        "Standard-library package path escaped the interpreter")
                paths.append(str(actual))
        spec=importlib.machinery.PathFinder.find_spec(fullname,paths)
        if spec is None:
            raise ModuleNotFoundError("Unavailable standard-library dependency: "+fullname,name=fullname)
        return spec

    def find_spec(self,fullname,path=None,target=None):
        if fullname in self.modules:
            name,package,_,_=self.modules[fullname]
            spec=importlib.machinery.ModuleSpec(fullname,self,origin=str(self.root/name),is_package=package)
            if package:spec.submodule_search_locations=[str((self.root/name).parent)]
            return spec
        if fullname in self.namespaces:
            spec=importlib.machinery.ModuleSpec(fullname,self,origin=None,is_package=True)
            spec.submodule_search_locations=[str(self.namespaces[fullname])]
            return spec
        if fullname.split(".",1)[0] in self.stdlib:
            return self._standard_spec(fullname,path)
        raise ModuleNotFoundError("Unregistered current-source dependency: "+fullname)

    def create_module(self,spec):
        return None

    def exec_module(self,module):
        fullname=module.__name__
        require(fullname not in self.instances,"Current-source module was executed twice")
        self.instances[fullname]=module
        if fullname in self.namespaces:
            folder=self.namespaces[fullname]
            require(folder.resolve(strict=True)==folder and folder.is_dir(),
                    "Linked current-source namespace")
            module.__path__=[str(folder)]
            return
        name,package,mode,oid=self.modules[fullname]
        raw=tracked_source(self.root,self.head,name)
        require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,
                            usedforsecurity=False).hexdigest()==oid,
                "Import bytes differ from captured Git tree")
        self.loaded[name]=identity(raw)
        module.__file__=str(self.root/name)
        module.__package__=fullname if package else fullname.rpartition(".")[0]
        if package:module.__path__=[str((self.root/name).parent)]
        exec(compile(raw,module.__file__,"exec",dont_inherit=True),module.__dict__)
        require(module.__file__==str(self.root/name) and module.__loader__ is self
                and identity(tracked_source(self.root,self.head,name))==self.loaded[name],
                "Verified import changed source or loader identity")

    def check(self):
        require(git(self.root,"rev-parse","HEAD").decode().strip()==self.head,
                "Verified import source head changed")
        for name,pin in self.loaded.items():
            require(same(identity(tracked_source(self.root,self.head,name)),pin),
                    "Executed dependency source changed: "+name)
        for name,module in self.instances.items():
            require(sys.modules.get(name) is module and module.__loader__ is self,
                    "Verified dependency object was replaced")
        return dict(sorted(self.loaded.items()))

    def __enter__(self):
        _IMPORT_LOCK.acquire()
        try:
            require(not self.entered,"Verified import scope cannot be reused")
            self.entered=True
            self.saved_modules={n:m for n,m in tuple(sys.modules.items()) if self._managed(n)}
            self.saved_path=list(sys.path);self.saved_meta=list(sys.meta_path)
            for name in self.saved_modules:sys.modules.pop(name,None)
            sys.path[:]=list(self.standard_paths)
            sys.meta_path[:]=[self,*self.saved_meta]
            return self
        except BaseException:
            _IMPORT_LOCK.release();raise

    def __exit__(self,kind,value,tb):
        try:
            if kind is None:self.check()
        finally:
            for name in tuple(sys.modules):
                if self._managed(name):sys.modules.pop(name,None)
            sys.modules.update(self.saved_modules)
            sys.path[:]=self.saved_path;sys.meta_path[:]=self.saved_meta
            _IMPORT_LOCK.release()
        return False
