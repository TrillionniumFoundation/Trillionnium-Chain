"""Fresh original OnceLock/install shared caller and ordinary executable."""
from pathlib import Path
import json
import os
import re
import shutil
import tomllib
from hia.platform.worker_subreaper_install import original as dependencies
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current
from hia.platform.worker_pipe_drain.original import build_dependencies
from hia.platform.worker_subreaper_shared import contract
from hia.platform.worker_subreaper_shared.build import save_json
from hia.platform.worker_subreaper_shared.normal import execute
from hia.tools import ml_dsa_original

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ORIGINAL=dependencies.ORIGINAL
ORIGINAL_SHA256=dependencies.ORIGINAL_SHA256


def require(value,message):
    if not value:raise ValueError(message)


def fixture_source():
    raw=ORIGINAL.read_bytes();require(contract.digest(raw)==ORIGINAL_SHA256,"Complete retained Worker source changed")
    patterns={
        'maximum':rb'(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n',
        'installed':rb'(?m)^        static INSTALLED: OnceLock<[^\n]+;\n',
        'identity_type':rb'(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n',
        'read_bounded':rb'(?ms)^        fn read_bounded\(path: &Path\) -> Result<Vec<u8>> \{\n.*?^        \}\n',
        'parse_identity':rb'(?ms)^        fn parse_identity\(bytes: &\[u8\]\) -> Result<Identity> \{\n.*?^        \}\n',
        'identity':rb'(?ms)^        fn identity\(pid: u32\) -> Result<Option<Identity>> \{\n.*?^        \}\n',
        'install':rb'(?ms)^        pub\(super\) fn install\(\) -> Result<\(\)> \{\n.*?^        \}\n',
    }
    driver=(HERE/'rust_reference.rs').read_bytes();declarations={}
    for name,pattern in patterns.items():
        found=re.findall(pattern,raw);marker=('include_original_'+name+'!();').encode()
        require(len(found)==1 and driver.count(marker)==1,'Ambiguous complete original declaration: '+name)
        driver=driver.replace(marker,found[0]);declarations[name]=contract.digest(found[0])
    return driver,declarations


def compile_original(directory):
    directory=Path(directory);guard=ml_dsa_original.check_environment(ROOT,os.environ)
    selected_libc=current_profile()
    driver,declarations=fixture_source();source=directory/'shared-reference.rs';source.write_bytes(driver)
    rustc_name=os.environ.get('RUSTC','rustc');rustc=Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
    cargo=Path(shutil.which(os.environ.get('CARGO','cargo')) or '').resolve(strict=True)
    require(cargo.parent==rustc.parent,'Original Rust and Cargo families differ')
    pin=tomllib.loads((ROOT/'rust-toolchain.toml').read_text())['toolchain']['channel']
    version,stdout,stderr=execute([str(rustc),'--version','--verbose'],directory,'rustc-version',timeout=10)
    text=stdout.decode()
    require(version['exit_code']==0 and not version['timed_out'] and not stderr and text.startswith('rustc '+pin+' ')
            and 'release: '+pin+'\n' in text and 'host: x86_64-unknown-linux-gnu\n' in text,'Exact original compiler required')
    tool_hashes={name:contract.digest(path.read_bytes()) for name,path in (('rustc',rustc),('cargo',cargo))}
    for name,path in (('rustc',rustc),('cargo',cargo)):shutil.copyfile(path,directory/(name+'-retained'))
    full_lock,packages=dependencies.locked_packages()
    deps,closure,construction,cargo_commands=build_dependencies(directory,rustc,cargo,full_lock,packages)
    externs=[]
    for name in ('anyhow','rustix'):
        candidates=list(deps.glob('lib'+name+'-*.rlib'));require(len(candidates)==1,'Ambiguous exact original library: '+name)
        externs+=['--extern',name+'='+str(candidates[0])]
    commands=[];artifacts={}
    for kind,filename in (('bin','shared-reference'),('cdylib','shared-reference.so')):
        output=directory/filename
        argv=[str(rustc),'--edition=2021','-Dwarnings','--crate-type='+kind,str(source),
              '-L','dependency='+str(deps),*externs,'-o',str(output)]
        receipt,stdout,stderr=execute(argv,directory,kind,timeout=30);commands.append(receipt)
        require(receipt['exit_code']==0 and not receipt['timed_out'] and not stdout and not stderr,
                'Unchanged original compilation failed: '+kind)
        raw=output.read_bytes();require(raw.startswith(b'\x7fELF\x02\x01'),'Original compiler did not produce an actual ELF')
        artifacts[kind]={'filename':filename,'bytes':len(raw),'sha256':contract.digest(raw)}
    require(contract.digest(ORIGINAL.read_bytes())==ORIGINAL_SHA256,'Original Worker source changed during compilation')
    require(all(contract.digest(p.read_bytes())==value for p,value in closure.items()),'Original dependency changed during compilation')
    require(all(contract.digest(path.read_bytes())==tool_hashes[name] for name,path in (('rustc',rustc),('cargo',cargo))),
            'Original compiler changed during build')
    require_current(selected_libc)
    proof={'status':'PASS','executed_directory':str(directory),'source_root':str(ROOT),'environment_guard':guard,
           'libc_profile':selected_libc,
           'original_source_sha256':ORIGINAL_SHA256,'declarations_sha256':declarations,'driver_sha256':contract.digest(driver),
           'rustc_path':str(rustc),'cargo_path':str(cargo),'rustc_version':text.splitlines()[0],'tool_hashes':tool_hashes,
           'dependency_construction':construction,'dependency_commands':cargo_commands,
           'dependency_inputs':{str(p):value for p,value in closure.items()},
           'retained_dependency_inputs':{p.relative_to(directory).as_posix():value for p,value in closure.items()},
           'compiler_commands':commands,'artifacts':artifacts,'original_operation_bodies_unchanged':True,
           'original_once_lock_unchanged':True,'observations_are_thread_local':True}
    save_json(directory/'original-build.json',proof)
    return {kind:directory/row['filename'] for kind,row in artifacts.items()},proof
