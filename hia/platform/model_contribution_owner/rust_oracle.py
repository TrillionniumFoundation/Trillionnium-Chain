"""Complete original tag24 body on an owned actual View, with source fencing."""
from __future__ import annotations
import json, os, re, shutil, tomllib
from pathlib import Path
from hia.platform.execution_state import rust_oracle as base
from .build import REPOSITORY, OWNED, check_sources

STORE='trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs'
EVOLUTION='trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs'
TEST='pon_executor::hia_model_state_oracle::contribution_evaluate'
MATERIALS='pon_executor::hia_model_state_oracle::evidence_materials'
PRIVATE_TEST='pon_executor::hia_model_state_oracle::contribution_private_materials'
PRODUCER='pon_executor::hia_model_state_oracle::model_produce'
DECLARATIONS={
 STORE:b'\n#[cfg(test)]\n#[path = "hia_model_state_oracle.rs"]\nmod hia_model_state_oracle;\n',
 EVOLUTION:b'\n#[cfg(test)]\n#[path = "hia_model_derive_observer.rs"]\npub(crate) mod hia_model_derive_observer;\n',
}


FRAGMENT_MARKER=b'/* ORIGINAL_TAG24_COMPLETE_FRAGMENT */'
FRAGMENT_START=b'        24 => {\n'
FRAGMENT_END=b'        }\n        6 => {\n'

def complete_fragment(raw: bytes) -> bytes:
    base.need(raw.count(FRAGMENT_START)==1,'Original tag24 branch is ambiguous')
    start=raw.index(FRAGMENT_START)+len(FRAGMENT_START)
    base.need(raw.count(FRAGMENT_END)==1,'Original complete tag24 endpoint is ambiguous')
    end=raw.index(FRAGMENT_END,start);fragment=raw[start:end]
    base.need(fragment.startswith(b'            let witness =\n'),'Original tag24 start changed')
    ordered=(b's.scan("contribution:")',b'crate::model_evolution_v5::admit(',
             b'crate::model_evidence_v3::admit(',b'evaluation_exclusions(&mut s, cfg)',
             b'public_evaluation::freeze(',b'pin_evaluators(&mut s, &mut contribution, cfg)',
             b's.put(key, contribution);')
    for entry in ordered:
        base.need(fragment.count(entry)==1,'Original contiguous full handler boundary changed: '+repr(entry))
    base.need([fragment.index(entry) for entry in ordered]==sorted(fragment.index(entry) for entry in ordered),
              'Original complete branch evaluation order differs')
    base.need(fragment.endswith(b'            p.pos = p.bytes.len();\n'),'Original payload-consumption endpoint differs')
    return fragment


def parse_rows(raw:bytes,marker:str,test:str)->list[dict]:
    base.assert_test_executed(raw,test);rows=[]
    for line in raw.decode().splitlines():
        if marker in line:
            prefix,value=line.split(marker,1)
            base.need(prefix in ('','test '+test+' ... '),'Unexpected original output framing')
            rows.append(base.load_json(value))
    base.need(rows,'Original test produced no observations')
    return rows


def check_test_profile(artifact:dict,manifest:dict)->None:
    profile=artifact.get('profile',{})
    package=manifest.get('profile',{}).get('test',{}).get('package',{}).get('trnm-mvcc-fee',{})
    base.need(package.get('opt-level')==1 and package.get('debug-assertions') is True and package.get('overflow-checks') is True,'Bound original M06 test profile differs')
    base.need(profile.get('opt_level')=='1' and profile.get('debuginfo')==2 and profile.get('debug_assertions') is True and profile.get('overflow_checks') is True and profile.get('test') is True,
        'Actual original Cargo lib-test profile differs from unchanged original settings')


class Original:
    def __init__(self,output:Path,source_inputs:dict,original_sources:dict,target_dir:Path|None):
        self.output=output.absolute()
        base.need(self.output.resolve()==self.output and REPOSITORY not in self.output.parents,'Real isolated original output required')
        self.output.mkdir(mode=0o700)
        self.inputs=source_inputs;self.original=original_sources;self.environment=None
        self.target=base.safe_target(target_dir,self.output,REPOSITORY,self.output.parent/'native-build',self.output/'original-src')
        self.isolated=self.output/'original-src';self.expected=None;self.overlays={}
        self.stages=[];self.fences=[];self.tools=None;self.serde=None;self.serde_capture=None
        self.binary=None;self.binary_identity=None;self.artifact=None;self.retained=[];self.report=None
    def fence(self,label:str)->dict:
        errors=[]
        def check(name,fn):
            try:fn()
            except BaseException as failure:errors.append({'source':name,'error':repr(failure)})
        check('complete-source-closure',lambda:check_sources(self.inputs,self.original))
        if self.expected is not None:
            def isolated():
                actual={}
                for path in sorted(self.isolated.rglob('*')):
                    base.need(not path.is_symlink(),'Symbolic isolated source')
                    if path.is_file():actual[path.relative_to(self.isolated).as_posix()]=base.file_identity(path)
                    else:base.need(path.is_dir(),'Nonregular isolated source')
                base.need(actual==self.expected,'Copied complete original source changed')
            check('isolated-original',isolated)
        if self.tools is not None:
            for name,row in self.tools.items():check('actual-tool-'+name,lambda row=row:base.need(base.file_identity(Path(row['path']))=={k:row[k] for k in ('bytes','sha256')},'Bound Rust tool changed'))
        if self.serde_capture is not None:check('locked-serde-source',lambda:base.need(self.serde_capture()==self.serde['crate_sources'],'Locked serde source changed'))
        if self.binary is not None:check('actual-original-binary',lambda:base.need(base.file_identity(self.binary)==self.binary_identity,'Retained original test binary changed'))
        for stage in self.stages:
            for stream in ('stdout','stderr'):
                check(stage['stage']+'/'+stream,lambda stage=stage,stream=stream:base.need(base.file_identity(self.output/stage['stage']/(stream+'.raw'))==stage[stream],'Actual subprocess stream changed'))
        row={'label':label,'status':'PASS' if not errors else 'FAIL','errors':errors}
        self.fences.append(row);base.write_json(self.output/(label+'.json'),row)
        base.need(not errors,'Original source/binary fence failed: '+repr(errors));return row
    def build(self)->dict:
        error=None;after=None;compiler_version=None;serde_artifact=None
        try:
            self.environment=base.clean_build_environment()
            self.fence('source-before')
            self.isolated.mkdir(mode=0o700)
            for name,expected in self.original.items():
                destination=self.isolated/name;destination.parent.mkdir(parents=True,exist_ok=True)
                with base.canonical_path(REPOSITORY,name).open('rb') as source,destination.open('xb') as target:
                    shutil.copyfileobj(source,target,1<<20)
                base.need(base.file_identity(destination)==expected,'Original copy changed: '+name)
            old_reference=base.canonical_path(REPOSITORY,'hia/platform/execution_state/rust_reference.rs').read_bytes()
            model_extension=base.canonical_path(REPOSITORY,'hia/platform/model_state_owner/rust_reference.rs').read_bytes()
            extension=base.canonical_path(REPOSITORY,OWNED+'rust_reference.rs').read_bytes()
            fragment=complete_fragment(base.canonical_path(REPOSITORY,STORE).read_bytes())
            base.need(extension.count(FRAGMENT_MARKER)==1,'Candidate observer marker differs')
            from hia.platform.model_candidate_owner.rust_oracle import candidate_fragment
            candidate=base.canonical_path(REPOSITORY,'hia/platform/model_candidate_owner/rust_reference.rs').read_bytes()
            # The inherited observer stops before the original handler mutates
            # contribution further. Preserve the captured fragment byte for byte;
            # move its result through the existing mutable binding at the boundary.
            candidate_return=b'/* ORIGINAL_TAG24_CANDIDATE_FRAGMENT */\n    Ok(contribution)\n'
            base.need(candidate.count(candidate_return)==1,'Frozen candidate observer return boundary differs')
            candidate=candidate.replace(candidate_return,b'/* ORIGINAL_TAG24_CANDIDATE_FRAGMENT */\n    Ok(std::mem::take(&mut contribution))\n')
            candidate=candidate.replace(b'/* ORIGINAL_TAG24_CANDIDATE_FRAGMENT */',candidate_fragment(base.canonical_path(REPOSITORY,STORE).read_bytes()))
            from hia.platform.model_evidence_admission_owner.rust_oracle import evidence_fragment
            evidence=base.canonical_path(REPOSITORY,'hia/platform/model_evidence_admission_owner/rust_reference.rs').read_bytes()
            evidence_marker=b'/* ORIGINAL_TAG24_EVIDENCE_FRAGMENT */'
            base.need(evidence.count(evidence_marker)==1,'Frozen evidence observer marker differs')
            evidence=evidence.replace(evidence_marker,evidence_fragment(base.canonical_path(REPOSITORY,STORE).read_bytes()))
            extension=model_extension+b'\n'+candidate+b'\n'+evidence+b'\n'+extension.replace(FRAGMENT_MARKER,fragment)
            base.write_json(self.output/'complete-tag24-original-fragment.json',{'source':STORE,'identity':base.identity(fragment),'fragment_hex':fragment.hex(),'production_body_changed':False,'complete_tag24_body_executed':True,'outer_authenticated_transaction_executed':False})
            observer=base.canonical_path(REPOSITORY,'hia/platform/model_state_owner/derive_observer.rs').read_bytes()
            hooks={STORE:('hia_model_state_oracle.rs',old_reference+b'\n'+extension),EVOLUTION:('hia_model_derive_observer.rs',observer)}
            expected=dict(self.original)
            for name,(leaf,hook) in hooks.items():
                target=self.isolated/name;original=target.read_bytes();declaration=DECLARATIONS[name]
                base.need(leaf.encode() not in original,'Original already contains test hook')
                with target.open('ab') as stream:stream.write(declaration)
                hook_path=target.parent/leaf
                with hook_path.open('xb') as stream:stream.write(hook)
                expected[name]=base.identity(original+declaration);expected[hook_path.relative_to(self.isolated).as_posix()]=base.identity(hook)
                self.overlays[name]={'original':base.identity(original),'declaration_hex':declaration.hex(),'modified':expected[name],
                    'hook':hook_path.relative_to(self.isolated).as_posix(),'hook_identity':base.identity(hook)}
            self.expected=expected;base.write_json(self.output/'isolated-source-expected.json',expected)
            base.write_json(self.output/'test-only-overlays.json',self.overlays)
            self.fence('isolated-source-before')
            version,_=base.run_command(['rustc','-Vv'],self.isolated,self.output,'rustc-version',self.stages,timeout=15,environment=self.environment)
            compiler_version=version.decode();pin=tomllib.loads((REPOSITORY/'rust-toolchain.toml').read_text())['toolchain']['channel']
            base.need(compiler_version.split()[:2]==['rustc',pin] and re.search(r'(?m)^host: x86_64-unknown-linux-gnu$',compiler_version) is not None,'Actual original Rust pin/target differs')
            raw,_=base.run_command(['rustc','--print','sysroot'],self.isolated,self.output,'rustc-sysroot',self.stages,timeout=15,environment=self.environment)
            sysroot=Path(raw.decode().strip()).resolve(strict=True)
            self.tools={name:{'path':str((sysroot/'bin'/name).resolve(strict=True)),**base.file_identity((sysroot/'bin'/name).resolve(strict=True))} for name in ('rustc','cargo','rustdoc','cargo-clippy','clippy-driver')}
            exact,_=base.run_command([self.tools['rustc']['path'],'-Vv'],self.isolated,self.output,'selected-rustc-version',self.stages,timeout=15,environment=self.environment)
            base.need(exact==version,'Discovered and bound original compiler differ')
            self.environment.update(RUSTC=self.tools['rustc']['path'],RUSTDOC=self.tools['rustdoc']['path'],CARGO=self.tools['cargo']['path'],RUSTC_WRAPPER='',RUSTC_WORKSPACE_WRAPPER='')
            metadata,_=base.run_command([self.tools['cargo']['path'],'metadata','--locked','--format-version=1','--filter-platform','x86_64-unknown-linux-gnu','--manifest-path',str(self.isolated/'trillionnium/Cargo.toml')],self.isolated,self.output,'cargo-original-metadata',self.stages,timeout=180,environment=self.environment)
            self.serde,self.serde_capture=base.capture_serde_graph(base.load_json(metadata),self.isolated,self.output)
            raw,_=base.run_command([self.tools['cargo']['path'],'test','--locked','--manifest-path',str(self.isolated/'trillionnium/Cargo.toml'),'-p','trnm-mvcc-fee','--lib','--no-run','--message-format=json','--target-dir',str(self.target)],self.isolated,self.output,'cargo-original-lib-test-build',self.stages,timeout=1800,environment=self.environment)
            base.run_command([self.tools['cargo-clippy']['path'],'--version'],self.isolated,self.output,
                'selected-clippy-version',self.stages,timeout=30,environment=self.environment)
            # Cargo may discover a different cargo-home subcommand despite its own
            # absolute path. Execute the bound Clippy family for the actual check.
            base.run_command([self.tools['cargo-clippy']['path'],'clippy','--locked','--offline',
                '--manifest-path',str(self.isolated/'trillionnium/Cargo.toml'),'-p','trnm-mvcc-fee',
                '--lib','--tests','--target-dir',str(self.target),'--','-D','warnings'],
                self.isolated,self.output,'cargo-original-strict-clippy',self.stages,timeout=1200,
                environment=self.environment)
            events=[base.load_json(line) for line in raw.splitlines() if line.startswith(b'{')]
            artifacts=[row for row in events if row.get('reason')=='compiler-artifact']
            serde,binaries=base.original_artifacts(artifacts)
            base.need(len(serde)==len(binaries)==1,'Actual original Cargo artifact missing/ambiguous')
            serde_artifact=serde[0];self.artifact=binaries[0]
            base.need(serde_artifact['package_id']==self.serde['package']['id'] and set(serde_artifact.get('features',[]))=={'default','std'},'Actual serde package/features differ')
            check_test_profile(self.artifact,tomllib.loads((self.isolated/'trillionnium/Cargo.toml').read_text()))
            compiled=Path(self.artifact['executable']).absolute()
            base.need(compiled.resolve(strict=True)==compiled and self.target in compiled.parents,'Cargo executable outside admitted target')
            retained=self.output/'original-test-binary';expected_binary=base.file_identity(compiled)
            with compiled.open('rb') as source,retained.open('xb') as target:shutil.copyfileobj(source,target,1<<20)
            retained.chmod(0o500)
            base.need(base.file_identity(retained)==base.file_identity(compiled)==expected_binary,'Independent original binary copy changed')
            self.binary=retained;self.binary_identity=expected_binary
            listed,_=base.run_command([str(self.binary),'--list'],self.isolated,self.output,'list-original-tests',self.stages,timeout=30,environment=self.environment)
            tests={line.removesuffix(': test') for line in listed.decode().splitlines() if line.endswith(': test')}
            base.need({TEST,PRODUCER,MATERIALS,PRIVATE_TEST,*base.ORIGINAL_TESTS}<=tests,'Original retained tests missing')
            for index,name in enumerate(base.ORIGINAL_TESTS):
                raw,_=base.run_command([str(self.binary),'--exact',name,'--nocapture','--test-threads=1'],self.isolated,self.output,'retained-original-'+str(index),self.stages,timeout=240,environment=self.environment)
                base.assert_test_executed(raw,name);self.retained.append(name)
        except BaseException as failure:error=repr(failure)
        finally:
            try:after=self.fence('build-source-after')
            except BaseException as failure:error=error or repr(failure)
            self.report={'schema':'trnm.model-contribution-original-build.v1','status':'PASS' if error is None and self.binary is not None else 'FAIL','failure':error,
                'original_sources':self.original,'source_inputs':self.inputs,'source_after':after,'compiler_version':compiler_version,
                'actual_rust_tools':self.tools,'actual_cargo_artifact':self.artifact,'serde_json_source':self.serde,'serde_json_artifact':serde_artifact,
                'test_only_overlays':self.overlays,'original_test_binary':None if self.binary is None else {'path':str(self.binary),**self.binary_identity},
                'original_production_bodies_changed':False,'original_rust_profile_overridden':False,'retained_tests':self.retained,'stages':self.stages}
            base.write_json(self.output/'build.json',self.report)
        base.need(self.report['status']=='PASS','Complete original lib-test failed; raw evidence preserved');return self.report
    def run_inputs(self,label:str,test:str,environment_key:str,rows:list[dict],marker:str)->list[dict]:
        from .cases import canonical_bytes
        base.need(self.binary is not None and self.report['status']=='PASS','Original binary not built')
        path=self.output/(label+'.jsonl');raw=canonical_bytes(rows)
        with path.open('xb') as stream:stream.write(raw)
        stdout,_=base.run_command([str(self.binary),'--exact',test,'--nocapture','--test-threads=1'],self.isolated,self.output,label,self.stages,timeout=600,
            environment=dict(self.environment,**{environment_key:str(path)}))
        base.need(path.read_bytes()==raw,'Original corpus changed during execution')
        result=parse_rows(stdout,marker,test)
        base.need([row.get('name') for row in result]==[row['name'] for row in rows],'Original rows missing, extra, duplicate or reordered')
        return result
    def finish(self)->dict:
        error=None;after=None
        try:after=self.fence('execution-source-after')
        except BaseException as failure:error=repr(failure)
        report={'schema':'trnm.model-contribution-original-execution.v1','status':'PASS' if error is None else 'FAIL','failure':error,'source_after':after,
            'original_test_binary':None if self.binary is None else {'path':str(self.binary),**self.binary_identity},'stages':self.stages,'fences':self.fences}
        base.write_json(self.output/'execution.json',report);base.need(error is None,'Final original fence failed');return report
