"""Captured native snapshot build; a build alone is not runtime qualification."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if not (ROOT/'AGENTS.md').is_file(): ROOT = Path.cwd().absolute()
if not (ROOT/'AGENTS.md').is_file(): raise ValueError('Run staging builds from the actual repository')
sys.path.insert(0, str(ROOT))
from hia.platform.build import Build as PinnedBuild, INPUTS as PINNED_INPUTS
from hia.platform.execution_state.build import declarations
from hia.platform.task_kernel.build_boundary import SourceBuild, CALLEE
from hia.platform.task_kernel.build_provider import identity, need
from hia.platform.task_kernel.readback_provider import elf_object

PREFIX = 'platform/state_import_snapshot/'
EXPORTS = {name: 'trnm_snapshot_driver_'+name for name in ('new', 'invoke', 'result_free', 'free')}
EXPLICIT = (
    'hia/components.json', 'hia/tools/toolchain.py', 'hia/platform/build.py',
    'hia/platform/execution_state/build.py', 'hia/platform/task_kernel/build_boundary.py',
    'hia/platform/task_kernel/build_provider.py', 'hia/platform/task_kernel/build_witness.py',
    'hia/platform/task_kernel/readback_provider.py', 'hia/platform/task_kernel/provider_native.hepta',
    'hia/platform/task_kernel/provider_abi.json', 'hia/platform/task_kernel/witness_emitter.hepta',
    'hia/platform/task_kernel/qualification/emit_observer.py',
    'hia/platform/state_import_sqlite/checked_digest_scan.hepta',
    'hia/platform/state_import_row_stream/includes.json',
    'hia/platform/state_import_rows/build.py', 'hia/platform/state_import_rows/qualify.py',
    'hia/platform/state_import_rows/rust_reference.rs',
    'hia/platform/execution_state/native_io.py', 'hia/platform/execution_state/physical.py',
    'hia/platform/execution_state/cases.py', 'hia/platform/execution_state/rust_oracle.py',
    'hia/tests/native_support.py', 'hia/tests/test_state_import_snapshot_shadow.py',
    'hia/tests/rust_state_import_snapshot_shadow_reference.rs',
    'scripts/project-preflight.sh', 'scripts/ci/project_boundary.py',
    'trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', 'rust-toolchain.toml',
    'trillionnium/crates/trnm-state-import/Cargo.toml', 'trillionnium/crates/trnm-state-import/src/lib.rs',
)

class Build(SourceBuild):
    def __init__(self, output, provider, driver=None):
        super().__init__(Path(output))
        self.provider = Path(provider).resolve(strict=True)
        self.driver = Path(driver or HERE/'driver').resolve(strict=True)

    def owned_inventory(self):
        result = []
        for path in sorted(HERE.rglob('*')):
            need(not path.is_symlink(), 'Symlinked owned snapshot source')
            if path.is_dir():
                need(path.name != '__pycache__', 'Bytecode cache is not source')
                continue
            need(path.suffix in {'.py', '.hepta', '.json', '.md', '.map', '.S', '.h'}, 'Unexpected snapshot source')
            result.append(path.relative_to(HERE).as_posix())
        return result

    def fence(self):
        super().fence()
        if hasattr(self, 'owned_names'):
            need(self.owned_inventory() == self.owned_names, 'Owned source inventory changed')

    def named_image(self, path, manifest):
        source = HERE/'coordinator.hepta' if path.startswith(PREFIX) else ROOT/'hia'/path
        self.capture(source); raw = source.read_bytes(); functions = declarations(raw)
        pieces = [b'hia-asm.v1 hepta.hia.program.v8 selfhost_elf\n', raw.split(b'\n', 1)[1].rstrip()+b'\n']
        owners = {n: {'source': str(source), 'sha256': hashlib.sha256(b).hexdigest()} for n, b in functions.items()}
        for row in manifest['includes'][path]:
            need(set(row) == {'source', 'functions'} and row['functions'], 'Malformed named include')
            name = row['source']
            need(name.startswith(('platform/', 'src/')) and name.endswith('.hepta') and '..' not in Path(name).parts, 'Noncanonical HIA source')
            dependency = HERE/Path(name).name if name.startswith(PREFIX) else ROOT/'hia'/name
            self.capture(dependency); available = declarations(dependency.read_bytes())
            for function in row['functions']:
                need(function in available and function not in functions, 'Missing or duplicate HIA function')
                body = available[function]; functions[function] = body; pieces.append(body.rstrip()+b'\n')
                owners[function] = {'source': str(dependency), 'sha256': hashlib.sha256(body).hexdigest()}
        combined = b''.join(pieces)
        need({c.decode() for c in CALLEE.findall(combined)} <= set(functions), 'Unresolved named call')
        core = self.assemble(combined).as_dict()
        need(len(core['functions']) == len(functions) and core['functions'][0]['name'] == 'f0', 'Changed native entry/closure')
        return combined, dict(sorted(owners.items()))

    def bind_checked_entry(self):
        path = ROOT/'hia/platform/state_import_sqlite/checked_digest_scan.hepta'
        old = path.read_bytes(); mark = json.loads((HERE/'checked_scan_binding.json').read_text())
        need(identity(path) == {'bytes': mark['original_bytes'], 'sha256': mark['original_sha256']}, 'Original checked SQLite entry changed')
        copied = (HERE/'checked_scan.hepta').read_bytes().split(b'\n', 1)[1]
        expected = old[old.index(b'fn f0('):].replace(b'fn f0(', b'fn sp_checked_scan(', 1)
        need(copied == expected, 'Checked SQLite body differs beyond helper declaration')

    def run(self):
        self.report.update(schema='trnm.hia.state-import-native-snapshot-build.v1',
            scope='Held SQLite snapshot and complete private target rows in one native process',
            source_location='canonical' if HERE == ROOT/'hia/platform/state_import_snapshot' else 'staging',
            business_qualification_executed=False, original_rust_executed=False,
            physical_controls_qualified=False, full_state_import_owner_qualified=False)
        self.write()
        try:
            need(__debug__, 'Optimized source capture refused')
            self.stage('preflight', ['bash', 'scripts/project-preflight.sh', '--audit'])
            self.pinned = PinnedBuild(self.output/'pinned-native')
            sys.path.insert(0, str(self.pinned.toolchain))
            from hepta.hia_agent_assembly import assemble_program
            self.assemble = assemble_program
            for name in PINNED_INPUTS: self.capture(ROOT/'hia'/name)
            for name in EXPLICIT: self.capture(ROOT/name)
            unit = (ROOT/'hia/tests/test_state_import_snapshot_owner.py' if HERE == ROOT/'hia/platform/state_import_snapshot'
                    else HERE.parent/'test_state_import_snapshot_owner.py')
            self.capture(unit)
            self.owned_names = self.owned_inventory()
            for name in self.owned_names: self.capture(HERE/name)
            self.bind_checked_entry()
            manifest = json.loads((HERE/'includes.json').read_text())
            need(set(manifest) == {'schema', 'includes'} and manifest['schema'] == 'trnm.hia.state-import-snapshot-includes.v1', 'Wrong import schema')
            need(set(manifest['includes']) == {PREFIX+'coordinator.hepta'}, 'Unexpected snapshot source entry')
            global_includes = json.loads((ROOT/'hia/components.json').read_text())['includes']
            if HERE == ROOT/'hia/platform/state_import_snapshot':
                need(global_includes.get(PREFIX+'coordinator.hepta') == manifest['includes'][PREFIX+'coordinator.hepta'],
                     'Canonical global snapshot import graph differs from local captured graph')
            original = global_includes['platform/state_import_sqlite/checked_digest_scan.hepta']
            need(manifest['includes'][PREFIX+'coordinator.hepta'][1:] == original, 'Checked scan dependency graph changed')
            rows = json.loads((ROOT/'hia/platform/state_import_row_stream/includes.json').read_text())
            self.report['function_sources'] = {}; objects = []
            for name, path, graph, private in (
                ('coordinator', PREFIX+'coordinator.hepta', manifest, 'trnm_snapshot_coordinator_step'),
                ('rows', 'platform/state_import_row_stream/owner.hepta', rows, 'trnm_snapshot_rows_step'),
            ):
                combined, functions = self.named_image(path, graph)
                self.report['function_sources'][name] = functions
                (self.output/(name+'.hepta')).write_bytes(combined)
                image = self.pinned.stage(self.pinned.compiler, combined, 'compile-'+name)
                need(image.startswith(b'\x7fELF\x02\x01'), 'Compiler did not emit native ELF64LE')
                source, target = self.output/(name+'.o'), self.output/(name+'-named.o')
                source.write_bytes(image)
                self.stage('rename-'+name, ['objcopy', '--redefine-sym', 'f0='+private, source, target])
                objects.append(target); self.fence()
            helper = self.driver/'build_driver.py'; self.capture(helper)
            spec = importlib.util.spec_from_file_location('trnm_snapshot_captured_driver_build', helper)
            need(spec is not None and spec.loader is not None, 'Missing driver builder')
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            driver, record = module.compile_driver(self, self.driver, self.provider)
            self.report['mechanical_driver'] = record
            provider = json.loads((self.provider/'build.json').read_text())
            shutil.copyfile(self.provider/'provider.so', self.output/'provider.so')
            need(identity(self.output/'provider.so') == identity(self.provider/'provider.so'), 'Provider copy changed')
            # Exact section-relative function aliases keep the private carrier
            # and its HIA callees alive under gc-sections. They add no machine
            # instructions and do not inherit the private symbols' visibility.
            before_alias = elf_object(driver.read_bytes())
            aliases = []
            for name, target in EXPORTS.items():
                offset, _ = before_alias['exports'][target]
                aliases.extend(['--add-symbol', 'trnm_state_import_snapshot_v1_'+name+'=.text:'+str(offset)+',global,function'])
            public_driver = self.output/'snapshot-driver-public.o'
            self.stage('bind-public-functions', ['objcopy', *aliases, driver, public_driver])
            after_alias = elf_object(public_driver.read_bytes())
            need(after_alias['text'] == before_alias['text'] and after_alias['relocations'] == before_alias['relocations'] and after_alias['imports'] == before_alias['imports'],
                 'Public binding changed machine code, relocations or imports')
            need(set(after_alias['exports']) == set(before_alias['exports']) | {'trnm_state_import_snapshot_v1_'+n for n in EXPORTS}, 'Unexpected symbol alias')
            for name, target in EXPORTS.items():
                need(after_alias['exports']['trnm_state_import_snapshot_v1_'+name] == (before_alias['exports'][target][0], 0), 'Public function alias moved')
                need(after_alias['exports'][target] == before_alias['exports'][target], 'Original private function changed')
            self.report['public_bindings'] = {name: {'target': target, 'text_offset': before_alias['exports'][target][0]} for name, target in EXPORTS.items()}
            library = self.output/'state-import-snapshot.so'
            self.stage('link-snapshot', [provider['compiler']['path'], '-shared',
                '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections',
                '-Wl,--version-script='+str(HERE/'exports.map'), public_driver, *objects,
                '-L'+str(self.output), '-Wl,-rpath,$ORIGIN', '-l:provider.so', '-lm', '-ldl', '-lpthread', '-o', library])
            symbols = self.stage('inspect-public-symbols', ['nm', '-D', '--defined-only', library]).decode().splitlines()
            actual = {line.split()[-1] for line in symbols if line.strip()}
            need(actual == {'trnm_state_import_snapshot_v1_'+n for n in EXPORTS}, 'Unexpected exported private API')
            self.stage('inspect-dependencies', ['readelf', '-d', library])
            self.capture(self.pinned.compiler_path); self.bind_checked_entry(); self.fence()
            self.report.update(status='PASS', finalized=True, public_symbols=sorted(actual),
                source_before=self.sources, source_after={p: identity(p) for p in self.sources},
                native_stages=self.pinned.stages, provider_build=str(self.provider/'build.json'),
                artifacts={p.name: identity(p) for p in self.output.iterdir() if p.is_file() and p.suffix in {'.o', '.so', '.hepta'}})
            self.write(); return self.report
        except BaseException as error:
            self.report.update(status='FAIL', finalized=False, failure=repr(error), source_before=self.sources)
            if hasattr(self, 'pinned'): self.report['native_stages'] = self.pinned.stages
            self.write(); raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--provider', required=True, type=Path)
    parser.add_argument('--driver', type=Path)
    args = parser.parse_args(); result = Build(args.output, args.provider, args.driver).run()
    print(json.dumps({n: result[n] for n in ('status', 'source_location', 'public_symbols', 'business_qualification_executed')}, sort_keys=True))

if __name__ == '__main__': main()
