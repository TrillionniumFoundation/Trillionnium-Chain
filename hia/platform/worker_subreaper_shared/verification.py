"""Mandatory retained construction, actual original execution and kernel observations."""
from pathlib import Path
import json
import re
import struct
import tomllib
from hia.platform.worker_subreaper_shared import contract, controls, normal
from hia.platform.worker_subreaper_shared.original import ROOT, dependencies, fixture_source, ORIGINAL_SHA256
from hia.tools import ml_dsa_original
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current, PROFILES


def require(value,message):
    if not value:raise ValueError(message)


PROFILE = {"opt_level":"0","debuginfo":2,"debug_assertions":True,"overflow_checks":True,"test":False}
LIBRARIES = {
    "anyhow": ("anyhow", "1.0.103", ["default","std"]),
    "bitflags": ("bitflags", "2.11.0", ["std"]),
    "linux_raw_sys": ("linux-raw-sys", "0.12.1", ["auxvec","elf","errno","general","ioctl","no_std","prctl"]),
    "rustix": ("rustix", "1.1.6", ["alloc","default","fs","process","std"]),
    "trnm_worker_install_oracle_deps": ("trnm-worker-install-oracle-deps","0.0.0",[]),
}


def require_original(out, original, executed_directory):
    out, executed = Path(out), Path(executed_directory)
    require_current(original['libc_profile'])
    require(original['status']=='PASS' and executed.is_absolute() and ".." not in executed.parts
            and original["executed_directory"] == str(executed)
            and original["source_root"] == str(ROOT), "Original execution boundary differs")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = (out / "rustc-version.stdout.raw").read_text()
    require(version.splitlines()[0] == original["rustc_version"]
            and version.startswith("rustc "+pin+" ") and "release: "+pin+"\n" in version
            and "host: x86_64-unknown-linux-gnu\n" in version, "Original compiler family/version changed")
    require(set(original["tool_hashes"]) == {"rustc","cargo"}, "Original tool identity roster omitted")
    for name, expected in original["tool_hashes"].items():
        raw = (out / (name+"-retained")).read_bytes()
        require(raw.startswith(b"\x7fELF\x02\x01") and contract.digest(raw) == expected
                and re.fullmatch("[0-9a-f]{64}",expected), "Original retained compiler differs: "+name)
    rustc, cargo = Path(original["rustc_path"]), Path(original["cargo_path"])
    require(rustc.is_absolute() and rustc.name == "rustc" and cargo.name == "cargo"
            and rustc.parent == cargo.parent, "Original Rust tool paths differ")
    require(original["environment_guard"]==ml_dsa_original.ENVIRONMENT_GUARD,
            "Original compilation/runtime override guard absent")
    expected_commands=([str(cargo),"metadata","--offline","--locked","--format-version=1",
                        "--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",str(executed/"dependencies/Cargo.toml")],
                       [str(cargo),"build","--offline","--locked","--lib","--manifest-path",str(executed/"dependencies/Cargo.toml"),
                        "--target-dir",str(executed/"dependency-target"),"--message-format=json"])
    require(len(original["dependency_commands"])==2, "Actual Cargo command roster omitted")
    for index,(receipt,argv) in enumerate(zip(original["dependency_commands"],expected_commands,strict=True)):
        require(receipt==json.loads((out/f"dependency-{index}.command.json").read_text())
                and receipt["argv"]==argv and receipt["cwd"]==str(ROOT) and receipt["exit_code"]==0
                and receipt["timed_out"] is False and receipt["timeout_seconds"]==60,
                "Actual original Cargo invocation differs")
        env=receipt["environment"]
        require(set(env)=={"PATH","RUSTC","CARGO_HOME","CARGO_INCREMENTAL","CARGO_BUILD_JOBS","CARGO_NET_OFFLINE"}
                and env["RUSTC"]==str(rustc) and Path(env["CARGO_HOME"]).is_absolute()
                and env["CARGO_INCREMENTAL"]=="0" and env["CARGO_BUILD_JOBS"]=="2"
                and env["CARGO_NET_OFFLINE"]=="true" and env["PATH"].split(":")[0]==str(rustc.parent),
                "Actual original Cargo build environment differs")
        for stream in ("stdout","stderr"):
            raw=(out/f"dependency-{index}.{stream}").read_bytes()
            require(contract.digest(raw)==receipt[stream+"_sha256"], "Actual Cargo raw stream absent or changed")
    full_lock, packages = dependencies.locked_packages()
    require((out / "dependencies/Cargo.toml").read_text() == dependencies.MANIFEST
            and (out / "dependencies/src/lib.rs").read_text() == "#![forbid(unsafe_code)]\n",
            "Original dependency-only source changed")
    dependencies.check_dependency_lock((out / "dependencies/Cargo.lock").read_bytes(),packages)
    dependencies.check_features((out / "dependency-0.stdout").read_bytes())
    require(original["dependency_construction"] == {
        "mode":"exact-offline-build","original_lock_sha256":contract.digest(full_lock),
        "dependency_lock_sha256":contract.digest((out / "dependencies/Cargo.lock").read_bytes())},
        "Original locked dependency construction differs")
    records = [json.loads(line) for line in (out / "dependency-1.stdout").read_bytes().splitlines()]
    finished = [row for row in records if row.get("reason") == "build-finished"]
    require(len(finished) == 1 and finished[0].get("success") is True, "Actual original Cargo build incomplete")
    libraries = [row for row in records if row.get("reason") == "compiler-artifact"
                 and row["target"]["kind"] == ["lib"]]
    require(len(libraries) == len(LIBRARIES)
            and {row["target"]["name"] for row in libraries} == set(LIBRARIES),
            "Actual original Cargo library roster omitted or duplicated")
    selected = {}
    for row in libraries:
        name = row["target"]["name"]
        package, package_version, features = LIBRARIES[name]
        package_id = ("path+file://"+str(executed / "dependencies")+"#"+package+"@"+package_version
                      if name == "trnm_worker_install_oracle_deps" else
                      "registry+https://github.com/rust-lang/crates.io-index#"+package+"@"+package_version)
        require(row["package_id"] == package_id and row["profile"] == PROFILE
                and row["features"] == features and row["target"]["crate_types"] == ["lib"],
                "Original Cargo feature/profile/package changed: "+name)
        files = list(map(Path,row["filenames"]))
        metadata = [p for p in files if p.suffix == ".rmeta"]
        binaries = [p for p in files if p.suffix == ".rlib"]
        require(len(files) == 2 and len(metadata) == len(binaries) == 1,
                "Original actual Cargo library filenames differ: "+name)
        require(metadata[0].parent == executed / "dependency-target/debug/deps"
                and metadata[0].name.startswith("lib"+name+"-"), "Original dependency location differs")
        hashed = metadata[0].with_suffix(".rlib")
        relative = hashed.relative_to(executed).as_posix()
        raw = (out / relative).read_bytes()
        require(raw.startswith(b"!<arch>\n"), "Original retained rlib bytes absent")
        require((out / binaries[0].relative_to(executed)).read_bytes() == raw,
                "Original Cargo library alias differs")
        selected[name] = hashed
    required = {path.relative_to(executed).as_posix() for path in selected.values()}
    required.update(("dependencies/Cargo.toml","dependencies/Cargo.lock"))
    require(set(original["retained_dependency_inputs"]) == required,
            "Actual mandatory original dependency closure omitted")
    require(set(original["dependency_inputs"]) == {str(executed/name) for name in required},
            "Actual original dependency identity roster changed")
    for name in required:
        expected = contract.digest((out / name).read_bytes())
        require(original["retained_dependency_inputs"][name] == expected
                and original["dependency_inputs"][str(executed/name)] == expected,
                "Actual retained original dependency hash changed: "+name)
    require((out/'rustc-version.stderr.raw').read_bytes()==b'', 'Original compiler version diagnostic changed')
    driver,declarations=fixture_source()
    require((out/'shared-reference.rs').read_bytes()==driver and original['driver_sha256']==contract.digest(driver)
            and original['declarations_sha256']==declarations and original['original_source_sha256']==ORIGINAL_SHA256
            and original['original_operation_bodies_unchanged'] is True and original['original_once_lock_unchanged'] is True
            and original['observations_are_thread_local'] is True,'Complete unchanged original Once/install source differs')
    version_argv=[str(rustc),'--version','--verbose']
    checked=execution(out,'rustc-version',version_argv,b'',0,10)
    require(checked.decode()==version,'Original compiler version execution differs')
    require(set(original['artifacts'])=={'bin','cdylib'} and len(original['compiler_commands'])==2,
            'Original actual executable/shared library roster omitted')
    for index,(kind,filename) in enumerate((('bin','shared-reference'),('cdylib','shared-reference.so'))):
        argv=[str(rustc),'--edition=2021','-Dwarnings','--crate-type='+kind,str(executed/'shared-reference.rs'),
              '-L','dependency='+str(executed/'dependency-target/debug/deps')]
        for name in ('anyhow','rustix'):argv+=['--extern',name+'='+str(selected[name])]
        argv+=['-o',str(executed/filename)]
        require(execution(out,kind,argv,b'',0,30)==b'','Original compiler wrote unexpected stdout')
        require(original['compiler_commands'][index]==json.loads((out/(kind+'.command.json')).read_text()),
                'Original compiler command summary differs')
        raw=(out/filename).read_bytes()
        require(raw.startswith(b'\x7fELF\x02\x01') and original['artifacts'][kind]=={
            'filename':filename,'bytes':len(raw),'sha256':contract.digest(raw)},'Retained original compiler artifact absent')


def execution(directory,stem,argv,stdin,code,timeout):
    directory=Path(directory);receipt=json.loads((directory/(stem+'.command.json')).read_text())
    require(receipt['argv']==list(map(str,argv)) and receipt['cwd']==str(ROOT)
            and receipt['exit_code']==code and receipt['timed_out'] is False
            and receipt['timeout_seconds']==timeout and 0<=receipt['seconds']<=timeout+5,
            'Actual retained execution differs: '+stem)
    raw={name:(directory/(stem+'.'+name+'.raw')).read_bytes() for name in ('stdin','stdout','stderr')}
    require(raw['stdin']==stdin and raw['stderr']==b'', 'Actual execution input/diagnostic differs: '+stem)
    require(all(receipt[name+'_sha256']==contract.digest(data) for name,data in raw.items()),
            'Actual execution stream hash differs: '+stem)
    return raw['stdout']


def require_native(out,native,qualification_inputs):
    selected_libc=current_profile();require_current(native['libc_profile'])
    selected_name=selected_libc['profile']
    out=Path(out);image=(out/'worker-subreaper-shared.elf').read_bytes()
    profile=contract.inspect_image(image,profile=selected_name)
    require(native['schema']=='trnm.worker-subreaper-shared-build.v1' and native['status']=='PASS'
            and native['artifact']=={'bytes':contract.IMAGE_BYTES,'sha256':contract.image_sha256(selected_name),'elf':profile}
            and native['entries']==contract.ENTRIES,'Complete actual native image build differs')
    profile_images={}
    for profile_name in PROFILES:
        variant=(out/(profile_name+'.elf')).read_bytes()
        variant_elf=contract.inspect_image(variant,profile=profile_name)
        profile_images[profile_name]={'bytes':len(variant),'sha256':contract.digest(variant),'elf':variant_elf}
    require(native['profile_images']==profile_images
            and native['artifact']==profile_images[selected_name],'Complete native profile image roster differs')
    require(native['source_inputs']==native['source_after'] and set(native['source_inputs'])==set(contract.BUILD_INPUTS),
            'Mandatory native source closure omitted')
    for name,expected in native['source_inputs'].items():
        require(contract.digest((out/'source'/name).read_bytes())==expected
                and qualification_inputs['hia/'+name]['sha256']==expected,'Native source does not bind qualification')
    require(set(native['build_tools_sha256'])=={'as','readelf','objcopy','objdump'},
            'Mandatory actual native inspection-tool identity roster omitted')
    for name,expected in native['build_tools_sha256'].items():
        raw=(out/'inspection-tools'/name).read_bytes()
        require(raw.startswith(b'\x7fELF\x02\x01') and re.fullmatch('[0-9a-f]{64}',expected)
                and contract.digest(raw)==expected,'Retained actual native inspection tool differs: '+name)
    for name,expected in {'emitter.o':contract.EMITTER_OBJECT_SHA256,'emitter.so':contract.EMITTER_SHARED_SHA256,
        'emitter-relinked.so':contract.EMITTER_SHARED_SHA256,'emitter.wire':contract.EMITTER_WIRE_SHA256,
        'emitter.core.json':contract.EMITTER_DOCUMENT_SHA256,'adapter.text':contract.BODY_SHA256,
        'native-compiler.elf':contract.COMPILER_SHA256}.items():
        require(contract.digest((out/name).read_bytes())==expected,'Actual native construction artifact differs: '+name)
    frozen=(out/'frozen-install/worker-install.elf').read_bytes()
    require(contract.digest(frozen)==contract.frozen_sha256(selected_name) and len(frozen)==contract.FROZEN_BYTES,
            'Complete frozen actual installation dependency changed')
    frozen_proof=json.loads((out/'frozen-install/build.json').read_text())
    reader=json.loads((out/'frozen-install/reader/build.json').read_text())
    require(native['frozen_install']==frozen_proof and frozen_proof['status']=='PASS'
            and frozen_proof['schema']=='trnm.worker-subreaper-install-build.v1'
            and frozen_proof['libc_profile']==selected_libc
            and frozen_proof['reader_build']==reader and reader['status']=='PASS'
            and frozen_proof['backend']==reader['backend']=='selfhost-only'
            and frozen_proof['build_tools_sha256']==reader['build_tools_sha256']==native['build_tools_sha256']
            and frozen_proof['artifacts']['worker-install']['sha256']==contract.frozen_sha256(selected_name),
            'Complete frozen native dependency build record omitted')
    require(set(frozen_proof['source_inputs'])==set(contract.BUILD_INPUTS)-{
                'platform/worker_subreaper_shared/'+name for name in contract.OWN_FILES}
            and all(native['source_inputs'][name]==value for name,value in frozen_proof['source_inputs'].items()),
            'Frozen installation source closure differs')
    require(contract.digest((out/'frozen-install/reader/proc-identity.elf').read_bytes())==
            reader['artifacts']['proc-identity']['sha256']=='e1fb21ee2ce1a0041e1bbbecd3f5d14a9171509dc16cd5a945d0599fc177da36',
            'Frozen complete proc reader bytes absent')
    for receipt in (frozen_proof['emitter_receipt'],reader['receipts']['emitter'],reader['receipts']['parser']):
        require(receipt['schema']=='trnm.hia.selfhost-build.v1' and receipt['ok'] is True
                and receipt['compiler_sha256']==contract.COMPILER_SHA256
                and receipt['claims']['fallback_used'] is False and receipt['claims']['python_emitter_used'] is False
                and receipt['chain_migration']['toolchain_revision']=='f33d8da316de8fdf27b504371f1a5310997ff548',
                'Frozen native dependency compiler provenance omitted')
        for row in receipt['chain_migration']['inputs']:
            require(native['source_inputs'][row['path']]==row['sha256'],'Frozen compiler source input differs')
    embedded=image[4096:4096+len(frozen)]
    require([i for i,(a,b) in enumerate(zip(frozen,embedded,strict=True)) if a!=b]==[176+0x6e8]
            and frozen[176+0x6e8]==0x41 and embedded[176+0x6e8]==0xc3
            and native['frozen_derivation']==[{'offset':176+0x6e8,'old_hex':'41','new_hex':'c3'}]
            and native['frozen_image_sha256']==contract.frozen_sha256(selected_name),'Frozen installation derivation differs')
    require([row['name'] for row in native['profile_emitter_calls']]==list(PROFILES),
            'Actual profile emitter call roster differs')
    for row,profile_name in zip(native['profile_emitter_calls'],PROFILES,strict=True):
        dependency=(out/'frozen-install'/(profile_name+'-worker-install.elf')).read_bytes()
        require(len(dependency)==contract.FROZEN_BYTES
                and contract.digest(dependency)==contract.frozen_sha256(profile_name),
                'Complete profile-specific frozen install differs')
        variant=(out/(profile_name+'.elf')).read_bytes()
        embedded_variant=variant[4096:4096+len(dependency)]
        require([i for i,(a,b) in enumerate(zip(dependency,embedded_variant,strict=True)) if a!=b]==[176+0x6e8]
                and dependency[176+0x6e8]==0x41 and embedded_variant[176+0x6e8]==0xc3,
                'Profile-specific frozen publication derivation differs')
        directory=out/'emitter-profile-calls'/profile_name
        require(row=={'name':profile_name,'status':'returned','process_exit_code':0,'abi_status':0,
                     'value':contract.IMAGE_BYTES,'stderr':''}
                and row==json.loads((directory/'receipt.json').read_text()),'Actual profile emission result differs')
        for label,expected in (('request',contract.REQUEST+dependency),('scratch',b'canary')):
            require((directory/(label+'.before.raw')).read_bytes()==expected
                    and (directory/(label+'.after.raw')).read_bytes()==expected,
                    'Actual profile emission changed borrowed inputs')
        require((directory/'output.before.raw').read_bytes()==b'\xa5'*(contract.IMAGE_BYTES+17)
                and (directory/'output.after.raw').read_bytes()==variant+b'\xa5'*17,
                'Actual profile emission image or tail differs')
    for receipt,kind in ((native['emitter'],'shared'),(native['emitter_object'],'object')):
        require(receipt['schema']=='trnm.hia.selfhost-build.v1' and receipt['ok'] is True
            and receipt['status']=='native_emitted_not_executed' and receipt['kind']==kind
            and receipt['compiler_sha256']==contract.COMPILER_SHA256
            and receipt['compiler_wire_sha256']==contract.EMITTER_WIRE_SHA256
            and receipt['object_sha256']==contract.EMITTER_OBJECT_SHA256
            and receipt['artifact_sha256']==(contract.EMITTER_SHARED_SHA256 if kind=='shared' else contract.EMITTER_OBJECT_SHA256)
            and receipt['artifact_bytes']==(out/('emitter.so' if kind=='shared' else 'emitter.o')).stat().st_size
            and receipt['exports']==['f0'] and receipt['claims']=={'direct_machine_code':True,'self_hosted':True,
                'python_emitter_used':False,'fallback_used':False,'external_linker_used':kind=='shared',
                'whole_native_delivery_qualified':False}
            and receipt['borrowed_entry_profile']=='legacy-f0-private-buffers'
            and receipt['output_profile_selection']=='selfhost_elf','Actual native compiler receipt incomplete')
        source=native['source_inputs']['platform/worker_subreaper_shared/emitter.hepta']
        require(receipt['chain_migration']=={'backend':'selfhost','toolchain_repository':'TrillionniumFoundation/Hepta',
            'toolchain_revision':'f33d8da316de8fdf27b504371f1a5310997ff548','source_sha256':source,
            'composed_source_sha256':source,'core_sha256':contract.EMITTER_CORE_SHA256,
            'inputs':[{'path':'platform/worker_subreaper_shared/emitter.hepta','sha256':source},
                      {'path':'components.json','sha256':native['source_inputs']['components.json']}],
            'hosted_build_driver':True,'whole_chain_native':False},'Actual native source graph differs')
    require(native['emitter_object']==json.loads((out/'emitter-object.receipt.json').read_text()),'Object receipt changed')
    producer=json.loads((out/'compiler.receipt.json').read_text())
    require(producer==native['compiler_invocation'] and producer['cwd']==str(ROOT)
        and producer['environment']=={'PATH':''} and producer['seals']==15
        and producer['compiler_sha256']==contract.COMPILER_SHA256 and producer['exit_code']==0
        and producer['timed_out'] is False and producer['timeout_seconds']==30
        and len(producer['pass_fds'])==1 and type(producer['pass_fds'][0]) is int and producer['pass_fds'][0]>=0
        and producer['argv']==['/proc/self/fd/'+str(producer['pass_fds'][0])], 'Held actual compiler invocation absent')
    for name,expected in (('stdin',(out/'emitter.wire').read_bytes()),('stdout',(out/'emitter.o').read_bytes()),('stderr',b'')):
        raw=(out/('compiler.'+name+'.raw')).read_bytes()
        require(raw==expected and producer[name+'_sha256']==contract.digest(raw),'Actual compiler stream differs')
    executed=Path(native['emitter_object']['output']).parent
    link=json.loads((out/'link.receipt.json').read_text())
    argv=[str(Path('/usr/bin/ld').resolve()),'-m','elf_x86_64','-shared','-z','defs','-z','noexecstack','-z','relro',
          '-z','now','--build-id=none','--hash-style=both',str(executed/'emitter.o'),'-lc','-o',str(executed/'emitter-relinked.so')]
    require(link==native['link'] and link['argv']==argv and link['exit_code']==0 and link['timed_out'] is False
            and link['timeout_seconds']==30 and (out/'link.stdout.raw').read_bytes()==b''
            and (out/'link.stderr.raw').read_bytes()==b'','Actual object link differs')
    linker=(out/'linker.elf').read_bytes()
    require(linker.startswith(b'\x7fELF\x02\x01') and re.fullmatch('[0-9a-f]{64}',link['linker_sha256'])
            and contract.digest(linker)==link['linker_sha256'],'Retained actual native linker identity absent or changed')
    payload=contract.REQUEST+frozen
    specs=[('exact',payload,contract.IMAGE_BYTES+17,b'canary',contract.IMAGE_BYTES),
           ('empty',b'',contract.IMAGE_BYTES,b'unchanged',0xfffffffe),
           ('short',payload[:-1],contract.IMAGE_BYTES,b'unchanged',0xfffffffe),
           ('long',payload+b'x',contract.IMAGE_BYTES,b'unchanged',0xfffffffe),
           ('wrong',b'wrongtag'+frozen,contract.IMAGE_BYTES,b'unchanged',0xfffffffe),
           ('empty-output',payload,0,b'unchanged',0xfffffffe),
           ('short-output',payload,contract.IMAGE_BYTES-1,b'unchanged',0xfffffffe),
           ('invalid-before-capacity',b'wrongtag'+frozen,0,b'unchanged',0xfffffffe)]
    require([row['name'] for row in native['emitter_calls']]==[row[0] for row in specs],'Actual emitter call roster differs')
    for row,(name,request,size,scratch,value) in zip(native['emitter_calls'],specs,strict=True):
        directory=out/'emitter-calls'/name
        require(row=={'name':name,'status':'returned','process_exit_code':0,'abi_status':0,'value':value,'stderr':''}
                and row==json.loads((directory/'receipt.json').read_text()),'Actual emitter result differs')
        for label,raw in (('request',request),('scratch',scratch)):
            require((directory/(label+'.before.raw')).read_bytes()==raw
                    and (directory/(label+'.after.raw')).read_bytes()==raw,'Actual emitter borrowed input changed')
        require((directory/'output.before.raw').read_bytes()==b'\xa5'*size
            and (directory/'output.after.raw').read_bytes()==(image+b'\xa5'*17 if name=='exact' else b'\xa5'*size),
            'Actual emitter output or atomic refusal differs')
    require(all(native[key] is False for key in ('runtime_host_business_proxy','runtime_host_language',
                'whole_worker_native','production_activation')),'Unqualified native runtime scope claim')


SCENARIOS=('success','failed-set','disabled-after-install','fork-after-complete','failed-cache-fork',
           'thread-get-fault','thread-pidfd-fault','thread-wait-fault','thread-open-fault')
FAULTS={'thread-get-fault':('get',13),'thread-pidfd-fault':('pidfd',13),
        'thread-wait-fault':('wait',4),'thread-open-fault':('open',13)}


def phase_spec(scenario):
    rows=[('contended',16)]
    if scenario=='disabled-after-install':rows += [('disabled',8),('recovered',8)]
    if scenario in ('failed-set','failed-cache-fork'):rows += [('enabled-but-cached',8)]
    if scenario in FAULTS:rows += [('fresh-unfiltered-callers',8)]
    if scenario in ('fork-after-complete','failed-cache-fork'):rows += [('fork-child',1),('parent-preserved',8)]
    return rows


def semantic_expected(scenario,phase,index):
    value={'failed':0,'stage':8,'detail':0,'cache':1,'cache_errno':0,'set_attempts':1,'property':1,
           'reader_kind':0,'reader_detail':0,'wait_return':-10}
    if scenario in ('failed-set','failed-cache-fork'):
        value.update(failed=1,stage=1,detail=13,cache=2,cache_errno=13,property=0xffffffff,
                     reader_kind=0xffffffff,wait_return=-4096)
    elif phase in ('disabled','fork-child'):
        value.update(failed=1,stage=3,property=0,reader_kind=0xffffffff,wait_return=-4096)
    elif phase=='contended' and index==0 and scenario in FAULTS:
        kind,code=FAULTS[scenario]
        value.update(failed=1,detail=code,wait_return=-4096)
        if kind=='get':value.update(stage=2,property=0xffffffff,reader_kind=0xffffffff)
        if kind=='pidfd':value.update(stage=6)
        if kind=='wait':value.update(stage=7,wait_return=-code)
        if kind=='open':value.update(stage=4,reader_kind=2,reader_detail=code)
    return value


def control_argv(python,backend,artifact,original_hash,scenario,output):
    return [str(python),'-m','hia.platform.worker_subreaper_shared.controls','--backend',backend,
            '--artifact',str(artifact),'--original-sha256',original_hash,'--scenario',scenario,'--output',str(output)]


def require_thread_report(directory,report,backend,scenario):
    directory=Path(directory)
    require_current(report['libc_profile'])
    require(report['status']=='PASS' and report['backend']==backend and report['scenario']==scenario
            and report['before_fds']==report['after_fds'] and len(set(report['before_fds']))==len(report['before_fds'])
            and report['owned_result_lifetimes_checked']==(backend=='native')
            and report['business_outcomes_supplied_by_host'] is False and report['kernel_success_injected'] is False
            and report['external_operation_timeout_seconds']==20,'Actual concurrent installation scope differs')
    pid=report['pid'];require(type(pid) is int and 0<pid<=0x7fffffff,'Owned process identity absent or unrepresentable')
    specs=phase_spec(scenario)
    require([(p['name'],len(p['rows'])) for p in report['phases']]==specs,'Complete original concurrency/fork phases omitted')
    mapping=report['mapping']
    if backend=='native':
        base=mapping['base'];require(type(base) is int and base>0 and base%4096==0
            and mapping['once_address']==base+contract.STATE and mapping['seals']==15 and len(mapping['maps'])==2,
            'Actual shared native mapping identity differs')
        for raw,start,end,flags in zip(mapping['maps'],(base,base+contract.STATE),
                (base+contract.STATE,base+contract.IMAGE_BYTES),('r-xp','rw-p'),strict=True):
            words=raw.split();bounds=[int(value,16) for value in words[0].split('-')]
            require(bounds==[start,end] and words[1]==flags
                    and 'memfd:trnm-shared-install-'+contract.image_sha256(report['libc_profile']['profile']) in raw,
                    'Actual native W^X split changed')
    else:require(mapping is None,'Original result invented native memory ownership')
    ordinal=1
    for phase,count in specs:
        rows=next(row['rows'] for row in report['phases'] if row['name']==phase)
        require([row['index'] for row in rows]==list(range(count)) and len({row['tid'] for row in rows})==count,
                'Actual owned thread roster differs')
        require(all(type(row['tid']) is int and 0<row['tid']<=0x7fffffff and row['tid']!=pid for row in rows),
                'Actual owned kernel thread identity absent or unrepresentable')
        observations=[];handles=[]
        for row in rows:
            require(row['raw']==f'{phase}-{row["index"]:02d}.raw','Actual thread raw record name differs')
            raw=(directory/row['raw']).read_bytes();observed=controls.fields(raw);observations.append(observed)
            require(row['observation']==observed,'Actual thread observation summary differs')
            expected=semantic_expected(scenario,phase,row['index'])
            require({key:observed[key] for key in expected}==expected,'Original installation stage/cache/result differs')
            fault=FAULTS.get(scenario) if phase=='contended' and row['index']==0 else None
            raw_filter=b''.join(struct.pack('<HBBI',*instruction) for instruction in controls.fault_filter(*fault)) if fault else None
            require(row['fault_hex']==(raw_filter.hex() if raw_filter is not None else None),'Actual per-thread fault filter changed')
            if backend=='native':
                require(observed['actual_once_waits']>=1,'Initial native Once never actually contended')
                lifetime=row['lifetime'];handle=lifetime['handle'];handles.append(handle)
                require(type(handle) is int and 4096<=handle<2**64-4095 and handle%4096==0
                    and lifetime['snapshot_after_hex']==raw.hex() and lifetime['mincore_before']==[0,0]
                    and lifetime['release']==0 and lifetime['mincore_after']==[-1,12],
                    'Owned per-call result persistence or actual release proof changed')
            else:require(observed['actual_once_waits']==0 and row['lifetime'] is None,'Original observation invented a native lifetime')
        require(sorted(row['ordinal'] for row in observations)==list(range(ordinal,ordinal+count)),
                'Concurrent request ordinals are not unique/exact')
        if phase!='fork-child':ordinal+=count
        if backend=='native':require(len(set(handles))==len(handles),'Simultaneously live native results alias')
    events=report['actual_set_pause'];require(len(events)==1,'Actual first SET notification omitted or duplicated')
    event=events[0];raw=bytes.fromhex(event['request_hex']);require(len(raw)==80,'Incomplete actual kernel request')
    identifier,tid,flags,nr,arch,ip,*args=struct.unpack('<QIIiIQ6Q',raw)
    require(flags==0 and nr==157 and arch==0xc000003e and ip>0 and args[:2]==[36,pid]
            and event['initializer_tid']==tid and event['syscall']==nr and event['arguments']==args,
            'Actual initial SET kernel observation differs')
    error=13 if scenario in ('failed-set','failed-cache-fork') else 0
    require(event['response_hex']==struct.pack('<QqiI',identifier,0,-error,0 if error else 1).hex()
            and event['action']==('ERRNO' if error else 'CONTINUE') and event['errno']==error,
            'Actual kernel failure/CONTINUE response differs')
    tids={row['tid'] for row in report['phases'][0]['rows']}
    blocked=event['blocked_worker'];words=blocked['syscall_raw'].split()
    require(tid in tids and blocked['tid'] in tids and tid!=blocked['tid'] and len(words)==9 and words[0]=='202',
            'Kernel contention was not observed in an owned competing thread')
    address,operation,expected=map(lambda value:int(value,0),words[1:4])
    stat=bytes.fromhex(blocked['stat_raw_hex'])
    require(int(stat.split(b' ',1)[0])==blocked['tid'] and stat.rsplit(b')',1)[1].split()[0]==b'S'
            and blocked['address']==address and blocked['operation']==operation==137
            and blocked['expected']==expected==5 and blocked['state']=='S', 'Actual kernel sleeping futex evidence differs')
    if backend=='native':require(address==mapping['once_address'],'Observed futex did not belong to native shared Once')
    initial=[(0x20,0,0,0),(0x15,0,5,157),(0x20,0,0,16),(0x15,0,3,36),
             (0x20,0,0,24),(0x15,0,1,pid),(6,0,0,0x7fc00000),(6,0,0,0x7fff0000)]
    require(report['initial_filter_hex']==b''.join(struct.pack('<HBBI',*row) for row in initial).hex(),
            'Actual initial SET filter differs')
    if scenario in ('fork-after-complete','failed-cache-fork'):
        fork=report['fork'];child=json.loads((directory/'fork-child.stdout.raw').read_text())
        require(fork['waited_pid']==fork['pid']==next(p['rows'][0]['tid'] for p in report['phases'] if p['name']=='fork-child')
                and fork['wait_status']==0 and fork['child_watchdog_seconds']==10
                and fork['child']==child and child['before_fds']==child['after_fds']
                and child['raw_hex']==(directory/'fork-child-00.raw').read_bytes().hex()
                and child['lifetime']==next(p['rows'][0]['lifetime'] for p in report['phases'] if p['name']=='fork-child'),
                'Actual owned fork child execution/lifetime/reap proof differs')
    else:require(report['fork'] is None,'Unexpected fork result')


def require_pair(directory,executed,scenario,python,original_hash):
    directory,executed=Path(directory),Path(executed);pair={}
    for backend in ('original','native'):
        artifact=executed.parent.parent/('original/shared-reference.so' if backend=='original' else 'native/worker-subreaper-shared.elf')
        argv=control_argv(python,backend,artifact,original_hash,scenario,executed/backend)
        stdout=execution(directory,backend,argv,b'',0,25)
        report=json.loads((directory/backend/'report.json').read_text())
        require(json.loads(stdout)=={'status':'PASS','backend':backend,'scenario':scenario,
                'phases':[phase for phase,_ in phase_spec(scenario)]},'Actual control driver stdout differs')
        require_thread_report(directory/backend,report,backend,scenario);pair[backend]=report
    for old,new in zip(pair['original']['phases'],pair['native']['phases'],strict=True):
        for oldrow,newrow in zip(old['rows'],new['rows'],strict=True):
            normalize=lambda row:{key:value for key,value in row['observation'].items()
                                  if key not in ('ordinal','actual_once_waits')}
            require(normalize(oldrow)==normalize(newrow),'Complete original/native concurrent observations differ')
    return {'name':scenario,'same_original_result':True,'original':pair['original'],'native':pair['native']}


def require_normal(out,executed):
    out,executed=Path(out),Path(executed)
    protocol=json.loads((out/'protocol/report.json').read_text());expected_rows=[]
    for name,stdin,args,code,count in normal.PROTOCOL:
        for backend,filename in (('original','original/shared-reference'),('native','native/worker-subreaper-shared.elf')):
            stdout=execution(out/'protocol',name+'-'+backend,[executed/filename,*args],stdin,code,10)
            require(len(stdout)==128*count,'Ordinary protocol response extent differs')
            observed=[controls.fields(stdout[index:index+128]) for index in range(0,len(stdout),128)]
            for index,row in enumerate(observed):
                require(row=={**semantic_expected('success','contended',index),'ordinal':index+1,'actual_once_waits':0},
                        'Ordinary protocol original/cache semantics differ')
            expected_rows.append({'name':name,'backend':backend,'observations':observed})
    require(protocol=={'status':'PASS','rows':expected_rows},'Ordinary original/native protocol roster differs')
    c=json.loads((out/'c-callers/report.json').read_text())
    require(c['status']=='PASS' and [row['name'] for row in c['rows']]==['c11','cxx17']
            and (out/'c-callers/caller.c').read_text()==normal.caller_source(),'Independent C caller/source roster differs')
    for row in c['rows']:
        name=row['name'];compiler=Path(row['compiler']);language='c11' if name=='c11' else 'c++17'
        require(compiler.is_absolute() and contract.digest((out/'c-callers'/(name+'.compiler')).read_bytes())==row['compiler_sha256']
                and contract.digest((out/'c-callers'/name).read_bytes())==row['binary_sha256'], 'Actual C compiler/binary omitted')
        argv=[str(compiler),'-std='+language,'-Wall','-Wextra','-Werror','-O2','-I',str(normal.HERE),
              str(executed/'c-callers/caller.c'),'-o',str(executed/'c-callers'/name)]
        if name=='cxx17':argv.insert(1,'-U_GNU_SOURCE')
        require(execution(out/'c-callers',name+'.build',argv,b'',0,30)==b'','Actual independent C compiler output differs')
        stdout=execution(out/'c-callers',name+'.run',[executed/'c-callers'/name,executed/'native/worker-subreaper-shared.elf'],b'',0,10)
        require(len(stdout)==256,'Actual independent C result bytes omitted')
        observed=[controls.fields(stdout[:128]),controls.fields(stdout[128:])]
        require(row['observations']==observed and observed==[
            {**semantic_expected('success','contended',index),'ordinal':index+1,'actual_once_waits':0} for index in range(2)],
            'Independent C caller did not preserve complete owned results')
    return protocol,c
